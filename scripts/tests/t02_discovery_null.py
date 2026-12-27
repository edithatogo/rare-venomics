"""Gaussian null diagnostics for the synthetic T02 discovery lock. No study inputs."""

from __future__ import annotations

import hashlib
import json
import math
import random
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import NormalDist
from typing import Any, NamedTuple

import t02_dmr_pathway_harness as harness
import t02_regional_pathway_runner as runner

SEED = 20261227
PAIRS = 4096
ALPHA = 0.05
DESIGN = "research/qualification/t02-discovery-null-2026-12-27/design.md"
DESIGN_SHA256 = "eca39fc8bb376598615d404537c80bbaae44a6a0ec5e989b0efc32ae7e1370a7"


class Scenario(NamedTuple):
    name: str
    discovery: tuple[float, float]
    replication: tuple[float, float]
    two_sided: bool = True
    residuals: bool = True


STABLE = (0.55, 0.20)
GRID = (
    Scenario("independent", (0.0, 0.0), (0.0, 0.0)),
    Scenario("stable", STABLE, STABLE),
    Scenario("one_sided", STABLE, STABLE, two_sided=False),
    Scenario("statistic_only", STABLE, STABLE, residuals=False),
    Scenario("drift", (0.15, 0.05), (0.75, 0.35)),
)
PATHWAYS: list[runner.ValidatedPathway] = [
    {"pathway_id": f"S{i}", "pathway_name": f"block {i}", "gene_ids": [f"G{j}" for j in members]}
    for i, members in enumerate([range(4 * i, 4 * i + 4) for i in range(4)] + [range(26, 28)])
]


def gene_draw(rng: random.Random, rho: float) -> list[float]:
    values: list[float] = []
    for _ in range(4):
        common = math.sqrt(rho) * rng.gauss()
        values.extend(common + math.sqrt(1 - rho) * rng.gauss() for _ in range(4))
    values.extend(rng.gauss() for _ in range(12))
    return values


def draw(rng: random.Random, scenario: Scenario, *, replication: bool) -> runner.ValidatedCohort:
    ar, icc = scenario.replication if replication else scenario.discovery
    probes: list[runner.ValidatedProbe] = []
    for i, length in enumerate((5, 5, 5, 5, 2)):
        for j, z in enumerate(harness._simulate_ar1_normal(rng, length, ar)):
            p = (
                math.erfc(abs(z) / math.sqrt(2))
                if scenario.two_sided
                else harness._normal_one_sided_p(z)
            )
            probes.append(
                {
                    "probe_id": f"P{i}_{j}",
                    "chrom": "1",
                    "pos": 5000 * (i + 1) + 100 * j,
                    "effect": z,
                    "masked": False,
                    "pval": p,
                }
            )
    stats = gene_draw(rng, icc)
    # Preserve pairing across rows even when these vectors are discarded.
    residuals = [] if replication else [gene_draw(rng, icc) for _ in range(16)]
    genes: list[runner.ValidatedGene] = [
        {
            "gene_id": f"G{i}",
            "stat": v,
            "residuals": [row[i] for row in residuals]
            if residuals and scenario.residuals
            else None,
        }
        for i, v in enumerate(stats)
    ]
    return {
        "cohort_id": "synthetic_replication" if replication else "synthetic_discovery",
        "cases": 0,
        "controls": 0,
        "probes": probes,
        "genes": genes,
    }


def wilson(k: int, n: int) -> dict[str, Any]:
    """Interval for an event with one indicator per independent pair."""
    z = NormalDist().inv_cdf(0.975)
    centre = (k + z * z / 2) / (n + z * z)
    width = z * math.sqrt(k * (n - k) / n + z * z / 4) / (n + z * z)
    return {
        "events": k,
        "pairs": n,
        "proportion": k / n,
        "wilson_95": [0.0 if k == 0 else centre - width, 1.0 if k == n else centre + width],
    }


def check_family(family: harness.BHResultSummary) -> Counter[str]:
    """Check BH via the threshold definition, counting the held fifth test."""
    rows = family["results"]
    observed = [x["p_raw"] for x in rows if x["p_raw"] is not None]
    if (
        family["family_size"],
        family["tested_count"],
        family["missing_count"],
        len(rows),
        len(observed),
    ) != (5, 4, 1, 5, 4):
        raise ValueError("Incomplete synthetic family")
    for i, row in enumerate(rows):
        p = row["p_raw"]
        if row["index"] != i or (p is None) != (i == 4):
            raise ValueError("Unexpected family order or hold")
        if p is None:
            if row["q_bh"] is not None or row["disposition"] != "missing_none":
                raise ValueError("Lost hold")
        else:
            if not 0 <= p <= 1 or row["disposition"] != "tested":
                raise ValueError("Unexpected nominal value")
            expected = min(
                [1.0] + [len(rows) * v / sum(t <= v for t in observed) for v in observed if v >= p]
            )
            if row["q_bh"] is None or not math.isclose(row["q_bh"], expected, rel_tol=1e-12):
                raise ValueError("Full-family adjustment mismatch")
    hits = sum(r["q_bh"] is not None and r["q_bh"] < ALPHA for r in rows)
    return Counter(
        planned=len(rows),
        tested=len(observed),
        held=1,
        raw=sum(p < ALPHA for p in observed),
        adjusted=hits,
        any_adjusted=int(hits > 0),
    )


def known(
    config: runner.FrozenDiscoveryConfig, correlation: tuple[float, float]
) -> runner.FrozenDiscoveryConfig:
    ar, icc = correlation
    return {
        **config,
        "regional": {**config["regional"], "ar1_rho": ar},
        "pathway": {**config["pathway"], "mean_inter_gene_corr": icc},
    }


def paired(first: int, second: int, n: int) -> dict[str, Any]:
    difference = (first - second) / n
    variance = ((first + second) - n * difference * difference) / (n - 1)
    return {
        "pairs": n,
        "first_only": first,
        "second_only": second,
        "difference": difference,
        "paired_mcse": math.sqrt(max(0.0, variance / n)),
    }


def observe(
    left: runner.CohortInferenceOutput,
    right: runner.CohortInferenceOutput,
    tally: dict[str, Counter[str]],
) -> dict[str, int]:
    transfer = runner.build_transfer_receipt(left, right, bh_alpha=ALPHA)
    events: dict[str, int] = {}
    for kind, bh, key in (
        ("regions", "regional_bh", "regional_transfer"),
        ("pathways", "pathway_bh", "pathway_transfer"),
    ):
        for role, report in (("discovery", left), ("replication", right)):
            hits = check_family(report[bh])
            tally[f"{role}_{kind}"].update(hits)
            if role == "replication":
                events[kind] = hits["any_adjusted"]
        summary = transfer["summary"]
        if summary[f"matched_tested_{kind}"] != 4 or len(transfer[key]) != 5:
            raise ValueError("Missing joint tests")
        for level in ("nominal", "bh"):
            count = summary[f"{level}_replicated_{kind}"]
            if count != sum(row[f"replicated_{level}"] for row in transfer[key]):
                raise ValueError("Inconsistent transfer")
            tally[f"joint_{kind}"].update({level: count, "any_" + level: int(count > 0)})
    return events


def simulate(scenario: Scenario, pairs: int) -> dict[str, Any]:
    """Use common random numbers across settings, paired draws and separate counts."""
    rng = random.Random(SEED)
    labels = ["discovery_estimate", "generating"]
    if scenario.name == "drift":
        labels.append("discovery_generating")
    counts: dict[str, dict[str, Counter[str]]] = {
        method: {
            f"{role}_{kind}": Counter()
            for role in ("discovery", "replication", "joint")
            for kind in ("regions", "pathways")
        }
        for method in labels
    }
    contrasts: dict[tuple[str, str, str], Counter[int]] = {
        (first, second, kind): Counter()
        for first, second in combinations(labels, 2)
        for kind in ("regions", "pathways")
    }
    estimates: dict[str, list[float]] = {"ar1": [], "set_correlation": []}
    estimator = (
        "discovery_pathway_residual_pairwise_pearson"
        if scenario.residuals
        else "discovery_pathway_stat_icc"
    )
    for _ in range(pairs):
        left = draw(rng, scenario, replication=False)
        config = runner.freeze_discovery_config(left, PATHWAYS)
        if config["inter_gene_corr_estimation_method"] != estimator:
            raise ValueError("Estimator drift")
        estimates["ar1"].append(config["regional"]["ar1_rho"])
        estimates["set_correlation"].append(config["pathway"]["mean_inter_gene_corr"])
        right = draw(rng, scenario, replication=True)
        generating = known(config, scenario.discovery)
        events: dict[str, dict[str, int]] = {}
        for label in labels:
            discovery = config if label == "discovery_estimate" else generating
            replication = (
                known(config, scenario.replication) if label == "generating" else discovery
            )
            first = runner._execute_cohort_inference(left, discovery, is_replication=False)
            second = runner._execute_cohort_inference(right, replication, is_replication=True)
            events[label] = observe(first, second, counts[label])
        for (a, b, kind), counter in contrasts.items():
            counter[events[a][kind] - events[b][kind]] += 1
    totals = {
        method: {
            family: {k: (wilson(v, pairs) if k.startswith("any_") else v) for k, v in tally.items()}
            for family, tally in buckets.items()
        }
        for method, buckets in counts.items()
    }
    return {
        "scenario": scenario._asdict(),
        "estimator": estimator,
        "discovery_estimates": {
            k: {
                "mean": math.fsum(v) / pairs,
                "at_zero": v.count(0.0),
                "at_ceiling": v.count(0.99),
                "pairs": pairs,
            }
            for k, v in estimates.items()
        },
        "results": totals,
        "replication_any_adjusted_contrasts": [
            {"first": a, "second": b, "family": kind, **paired(t[1], t[-1], pairs)}
            for (a, b, kind), t in contrasts.items()
        ],
    }


def report(pairs: int = PAIRS) -> dict[str, Any]:
    if type(pairs) is not int or not 2 <= pairs <= PAIRS:
        raise ValueError("Invalid simulation size")
    root = Path(__file__).resolve().parents[2]
    paths = (
        DESIGN,
        "scripts/tests/t02_discovery_null.py",
        "scripts/t02_regional_pathway_runner.py",
        "scripts/t02_regional_pathway_inference.py",
        "scripts/t02_dmr_pathway_harness.py",
    )
    sources = {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in paths}
    if sources[DESIGN] != DESIGN_SHA256:
        raise ValueError("Changed null design")
    return {
        "schema_version": 1,
        "scope": "synthetic_complete_null",
        "promotes_t02_results": False,
        "scientific_admission": False,
        "real_clinical_data": False,
        "source_sha256": sources,
        "seed": SEED,
        "pairs_per_row": pairs,
        "full_design": pairs == PAIRS,
        "python": sys.version.split()[0],
        "alpha": ALPHA,
        "independent_uniform_reference": ALPHA * 4 / 5,
        "rows": [simulate(s, pairs) for s in GRID],
    }


if __name__ == "__main__":
    print(json.dumps(report(), allow_nan=False, indent=2, sort_keys=True))
