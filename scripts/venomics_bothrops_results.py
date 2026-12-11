"""Execute the frozen finite-deposit Bothrops profiles and linked benchmark.

Original bytes and existing source dictionaries are fixed. Public results are
aggregates; optional labelled working tables must stay outside the checkout.
The caller owns immutable N1 admission and the approved execution route.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Sequence
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from types import ModuleType
from typing import Any

from lysosomal_workbook_design import iter_rows, prepare

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "research/analyses/venomics-first-results-2026-12-11/bothrops"
QUALIFICATION = ROOT / "research/qualification/venomics-designs-2026-12-11"
METRICS = ("total_spectra", "exclusive_unique_spectra")
Record = dict[str, Any]


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def qualified_module(name: str) -> ModuleType:
    """Import only one of two fixed, repository-owned source dictionaries."""
    if name not in {"v02", "joint"}:
        raise ValueError("unregistered source dictionary")
    spec = importlib.util.spec_from_file_location(
        f"qualified_bothrops_{name}", QUALIFICATION / name / "qualify.py"
    )
    if spec is None or spec.loader is None:
        raise ValueError("source dictionary unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def closed(values: Sequence[Fraction]) -> list[Fraction]:
    if not values or any(x < 0 for x in values) or sum(values) <= 0:
        raise ValueError("invalid nonnegative spectral profile")
    total = sum(values)
    return [x / total for x in values]


def summary(values: Sequence[float]) -> Record:
    """Inclusive linear order-statistic quartiles (Hyndman-Fan type 7)."""
    if not values or any(not math.isfinite(x) for x in values):
        raise ValueError("empty or nonfinite descriptive family")
    ordered = sorted(values)

    def quantile(q: float) -> float:
        position = (len(ordered) - 1) * q
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        return ordered[lower] + (position - lower) * (ordered[upper] - ordered[lower])

    return {
        "n": len(ordered),
        "minimum": ordered[0],
        "q1": quantile(0.25),
        "median": quantile(0.5),
        "q3": quantile(0.75),
        "maximum": ordered[-1],
        "iqr": quantile(0.75) - quantile(0.25),
        "zero_count": ordered.count(0),
    }


def hellinger(left: Sequence[Fraction], right: Sequence[Fraction]) -> float:
    if len(left) != len(right) or not left or any(x < 0 for x in (*left, *right)):
        raise ValueError("incompatible composition axes")
    if sum(left) != 1 or sum(right) != 1:
        raise ValueError("Hellinger inputs must already be closed")
    return math.sqrt(
        math.fsum(
            (math.sqrt(float(a)) - math.sqrt(float(b))) ** 2
            for a, b in zip(left, right, strict=True)
        )
        / 2
    )


def doubled_ranks(values: Sequence[Fraction]) -> list[int]:
    """Keep exact rational ties; doubled average ranks are always integers."""
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0] * len(values)
    first = 0
    while first < len(order):
        last = first + 1
        while last < len(order) and values[order[last]] == values[order[first]]:
            last += 1
        for index in order[first:last]:
            ranks[index] = first + 1 + last
        first = last
    return ranks


def rank_test(values: Sequence[Fraction], positive: Sequence[bool]) -> Record:
    """Enumerate all fixed-size labels, including the observed allocation.

    Extremeness is absolute distance of doubled U from n_positive*n_negative.
    This definition is frozen explicitly and is not twice a smaller tail.
    """
    if len(values) != len(positive) or any(type(x) is not bool for x in positive):
        raise ValueError("invalid outcome axis")
    n1 = sum(positive)
    n0 = len(values) - n1
    if not n1 or not n0:
        raise ValueError("both outcome groups required")
    ranks = doubled_ranks(values)
    centre = n1 * n0
    offset = n1 * (n1 + 1)
    observed = sum(rank for rank, label in zip(ranks, positive, strict=True) if label) - offset
    distance = abs(observed - centre)
    extreme = allocations = 0
    for selected in combinations(range(len(values)), n1):
        candidate = sum(ranks[i] for i in selected) - offset
        extreme += abs(candidate - centre) >= distance
        allocations += 1
    return {
        "positive_n": n1,
        "negative_n": n0,
        "doubled_u": observed,
        "rank_biserial": float(Fraction(observed - centre, centre)),
        "extreme_allocations": extreme,
        "allocations": allocations,
        "p_exact": float(Fraction(extreme, allocations)),
        "ties_present": len(set(values)) < len(values),
        "status": "constant_signal_null" if len(set(values)) == 1 else "exploratory_association",
    }


def holm(probabilities: Sequence[Fraction]) -> list[Fraction]:
    if any(p < 0 or p > 1 for p in probabilities):
        raise ValueError("invalid exact probability")
    result = [Fraction(0)] * len(probabilities)
    order = sorted(range(len(result)), key=probabilities.__getitem__)
    previous = Fraction(0)
    for rank, index in enumerate(order):
        previous = max(previous, min(Fraction(1), (len(result) - rank) * probabilities[index]))
        result[index] = previous
    return result


def association_family(
    profiles: Sequence[Sequence[Fraction]], positive: Sequence[bool], groups: Sequence[str]
) -> list[Record]:
    if len(profiles) != len(positive) or any(len(profile) != len(groups) for profile in profiles):
        raise ValueError("misaligned complete association family")
    results: list[Record] = [
        {"group": group, **rank_test([profile[j] for profile in profiles], positive)}
        for j, group in enumerate(groups)
    ]
    adjusted = holm([Fraction(row["extreme_allocations"], row["allocations"]) for row in results])
    for row, probability in zip(results, adjusted, strict=True):
        row["holm_exact"] = float(probability)
        row["holm_numerator"] = probability.numerator
        row["holm_denominator"] = probability.denominator
    return results


def animal_summary(profiles: Sequence[Sequence[Fraction]], groups: Sequence[str]) -> Record:
    if not profiles or any(len(profile) != len(groups) for profile in profiles):
        raise ValueError("misaligned complete animal family")
    distances = [
        hellinger(profiles[i], profiles[j]) for i, j in combinations(range(len(profiles)), 2)
    ]
    return {
        "biological_units": len(profiles),
        "family_count": len(groups),
        "families": [
            {"group": group, **summary([float(row[j]) for row in profiles])}
            for j, group in enumerate(groups)
        ],
        "dependent_pairwise_hellinger": summary(distances),
    }


def read_source(
    source: Path,
) -> tuple[list[str], list[str], dict[str, list[list[Fraction]]], list[bool]]:
    animal, clinical = qualified_module("v02"), qualified_module("joint")
    # The received clinical audit verifies all four complete original hashes,
    # the published schema and every source-to-clinical axis before reuse.
    clinical.audit(source, None)
    keys, data = clinical.clinical_table(ET.parse(source / "PMC7302866.1.xml").getroot())
    with zipfile.ZipFile(source / "pntd.0008299.s001.xlsx") as book:
        sheets, strings = prepare(book)
        rows = dict(iter_rows(book, sheets["Planilha1"], strings))
    groups = [entry[0] for entry in animal.GROUPS]
    if [rows[i][1][1] for i in range(123, 136)] != groups:
        raise ValueError("source family labels changed")
    profiles: dict[str, list[list[Fraction]]] = {}
    for metric, start, closure in ((METRICS[0], 2, 6000), (METRICS[1], 18, 730)):
        values = [
            [Fraction(animal.numeric(rows[row].get(column))) for row in range(123, 136)]
            for column in range(start, start + 14)
        ]
        if any(abs(sum(profile) - closure) > Fraction(1, 10**9) for profile in values):
            raise ValueError("source profile closure changed")
        profiles[metric] = [closed(profile) for profile in values]
    positive = [value == "1" for value in data[clinical.FIELDS[8]]]
    if len(keys) != 14 or sum(positive) != 8:
        raise ValueError("frozen cohort differs")
    return keys, groups, profiles, positive


def collapse_svmp(profiles: Sequence[Sequence[Fraction]]) -> list[list[Fraction]]:
    if any(len(row) != 13 for row in profiles):
        raise ValueError("expected thirteen source groups")
    return [[*row[:8], sum(row[8:11], Fraction(0)), *row[11:]] for row in profiles]


def calculate(
    groups: list[str], profiles: dict[str, list[list[Fraction]]], positive: list[bool]
) -> tuple[Record, list[list[Record]]]:
    if len(groups) != 13 or set(profiles) != set(METRICS):
        raise ValueError("incomplete frozen metric or family")
    families = [*groups[:8], "SVMP", *groups[11:]]
    animal = {
        metric: {
            "primary_11_families": animal_summary(collapse_svmp(profiles[metric]), families),
            "secondary_13_groups": animal_summary(profiles[metric], groups),
        }
        for metric in METRICS
    }
    total = profiles[METRICS[0]]
    primary = association_family(total, positive, groups)
    omitted = [
        association_family(
            [row for j, row in enumerate(total) if j != i],
            [value for j, value in enumerate(positive) if j != i],
            groups,
        )
        for i in range(len(positive))
    ]
    for j, row in enumerate(primary):
        effects = [family[j]["rank_biserial"] for family in omitted]
        row["leave_one_pair"] = {
            "runs": len(omitted),
            "rank_biserial": summary(effects),
            "exact_p": summary([family[j]["p_exact"] for family in omitted]),
            "holm": summary([family[j]["holm_exact"] for family in omitted]),
            "positive_effects": sum(x > 0 for x in effects),
            "negative_effects": sum(x < 0 for x in effects),
            "zero_effects": effects.count(0),
            "holm_le_0_05_runs": sum(family[j]["holm_exact"] <= 0.05 for family in omitted),
            "interpretation": "dependent influence diagnostics; no independent validation",
        }
    return {
        "animal": animal,
        "joint": {
            "endpoint": "source-reported unclottable blood at admission",
            "positive_n": sum(positive),
            "negative_n": len(positive) - sum(positive),
            "primary_complete_family": primary,
            "primary_family_size": len(primary),
            "all_omission_families_evaluated": len(omitted),
            "full_labelled_omission_families_retained": False,
            "joint_exclusive_unique_tests": 0,
            "population_or_causal_interpretation": False,
        },
    }, omitted


def run(source_root: Path, *, n1_sha256: str, private_output: Path | None = None) -> Record:
    n1_path = BUNDLE / "n1.json"
    if digest(n1_path) != n1_sha256:
        raise ValueError("N1 differs from frozen identity")
    n1 = json.loads(n1_path.read_text())
    for relative, expected in n1["implementation_sha256"].items():
        if digest(ROOT / relative) != expected:
            raise ValueError("implementation differs from N1")
    if private_output is not None and private_output.resolve().is_relative_to(ROOT):
        raise ValueError("labelled working outputs must stay outside checkout")
    keys, groups, profiles, positive = read_source(source_root)
    public, omitted = calculate(groups, profiles, positive)
    public.update(
        {
            "schema_version": 1,
            "analysis_id": "venomics-bothrops-first-results-2026-12-11",
            "n1_sha256": n1_sha256,
            "consumer_sha256": digest(Path(__file__)),
            "source_manifest_sha256": digest(
                ROOT / "research/releases/2026-12-11-v02-animal-originals/manifest.json"
            ),
            "python_version": sys.version.split()[0],
            "control": "excluded; pooled-versus-single description remains unresolved",
            "spectral_unit": "share of source-normalised spectral signal; not mass fraction",
            "biological_n": len(keys),
            "status": "executed_pending_independent_result_review",
        }
    )
    if private_output is not None:
        private_output.mkdir(parents=True, mode=0o700, exist_ok=False)
        payload = {
            "keys": keys,
            "groups": groups,
            "source_positive": positive,
            "closed_profiles": {
                metric: [[str(value) for value in profile] for profile in matrix]
                for metric, matrix in profiles.items()
            },
            "leave_one_pair_families": [
                {"omitted_source_key": key, "family": family}
                for key, family in zip(keys, omitted, strict=True)
            ],
        }
        path = private_output / "labelled-working-tables.json"
        with path.open("x", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2)
            stream.write("\n")
        path.chmod(0o600)
        public["private_working_tables"] = {"sha256": digest(path), "bytes": path.stat().st_size}
        public["joint"]["full_labelled_omission_families_retained"] = True
    return public


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--n1-sha256", "--frozen-protocol-sha256", dest="n1_sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--private-output", type=Path)
    args = parser.parse_args()
    result = run(args.source_root, n1_sha256=args.n1_sha256, private_output=args.private_output)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
