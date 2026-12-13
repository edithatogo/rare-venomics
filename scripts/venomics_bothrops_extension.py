"""Complete four-endpoint exploratory extension of the qualified 14 pairs.

Reuse the received source reader and exact binary method. The new ordinal
method enumerates distinct fixed-count assignments. No clinical source rows
or labelled omission results are written to public outputs.
"""

from __future__ import annotations

import argparse
import json
import math
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from typing import Any

from venomics_bothrops_results import (
    METRICS,
    ROOT,
    association_family,
    digest,
    doubled_ranks,
    holm,
    qualified_module,
    rank_test,
    read_source,
    summary,
)

Record = dict[str, Any]
BUNDLE = ROOT / "research/analyses/venomics-clinical-completion-2026-12-13"
ENDPOINTS = {
    "local_bleeding": "Local bleeding§",
    "local_ecchymosis": "Local ecchymosis§",
    "edema": "Edema*",
    "recorded_complication_48h_row": "Complications after 48 hs",
}
IMPLEMENTATION = (
    "scripts/venomics_bothrops_extension.py",
    "scripts/venomics_bothrops_results.py",
    "scripts/lysosomal_workbook_design.py",
    "scripts/lysosomal_workbook_structure.py",
    "research/qualification/venomics-designs-2026-12-11/v02/qualify.py",
    "research/qualification/venomics-designs-2026-12-11/joint/qualify.py",
    "research/releases/2026-12-11-v02-animal-originals/manifest.json",
)


def ordinal_components(
    values: Sequence[Fraction], levels: Sequence[int]
) -> tuple[list[int], list[int], int, int]:
    """Return centered doubled ranks, exact covariance and variance product."""
    if (
        len(values) != len(levels)
        or not values
        or any(type(x) is not int for x in levels)
        or set(levels) != {1, 2, 3}
    ):
        raise ValueError("three populated ordinal levels and aligned values required")
    centre = len(values) + 1
    x = [rank - centre for rank in doubled_ranks(values)]
    y = [rank - centre for rank in doubled_ranks([Fraction(v) for v in levels])]
    covariance = sum(a * b for a, b in zip(x, y, strict=True))
    variance = sum(a * a for a in x) * sum(b * b for b in y)
    return x, y, covariance, variance


def ordinal_test(values: Sequence[Fraction], levels: Sequence[int]) -> Record:
    """Enumerate the three-level multiset exactly, including observed ties."""
    x, y, observed, variance = ordinal_components(values, levels)
    rank_by_level = dict(zip(levels, y, strict=True))
    counts = Counter(levels)
    base = rank_by_level[2] * sum(x)
    low_delta = rank_by_level[1] - rank_by_level[2]
    high_delta = rank_by_level[3] - rank_by_level[2]
    extreme = allocations = 0
    for low in combinations(range(len(x)), counts[1]):
        remaining = [i for i in range(len(x)) if i not in low]
        low_sum = sum(x[i] for i in low)
        for high in combinations(remaining, counts[3]):
            candidate = base + low_delta * low_sum + high_delta * sum(x[i] for i in high)
            extreme += abs(candidate) >= abs(observed)
            allocations += 1
    return {
        "effect": observed / math.sqrt(variance) if variance else None,
        "effect_type": "spearman",
        "exact_rank_covariance": observed,
        "exact_variance_product": variance,
        "extreme_allocations": extreme,
        "allocations": allocations,
        "p_exact": float(Fraction(extreme, allocations)),
        "status": "exploratory_association" if variance else "constant_signal_undefined_effect",
    }


def effect(values: Sequence[Fraction], levels: Sequence[int], *, ordinal: bool) -> float | None:
    """Effects only for all prespecified representation/omission diagnostics."""
    if ordinal:
        _, _, covariance, variance = ordinal_components(values, levels)
        return covariance / math.sqrt(variance) if variance else None
    if len(values) != len(levels) or set(levels) != {0, 1}:
        raise ValueError("both binary levels and aligned values required")
    n1 = sum(levels)
    centre = n1 * (len(levels) - n1)
    u2 = sum(r for r, level in zip(doubled_ranks(values), levels, strict=True) if level)
    return float(Fraction(u2 - n1 * (n1 + 1) - centre, centre))


def read_clinical_literals(source: Path, keys: list[str]) -> dict[str, list[str]]:
    """Keep the original source categories, including heterogeneous complications."""
    clinical = qualified_module("joint")
    received_keys, table = clinical.clinical_table(ET.parse(source / "PMC7302866.1.xml").getroot())
    if received_keys != keys:
        raise ValueError("extension clinical axis differs")
    return {name: table[field] for name, field in ENDPOINTS.items()}


def read_endpoints(source: Path, keys: list[str]) -> dict[str, list[int]]:
    literals = read_clinical_literals(source, keys)
    result = {
        name: [int(v != "0") if name.endswith("48h_row") else int(v) for v in values]
        for name, values in literals.items()
    }
    expected = ({0: 8, 1: 6}, {0: 11, 1: 3}, {1: 3, 2: 9, 3: 2}, {0: 9, 1: 5})
    if any(Counter(result[name]) != count for name, count in zip(ENDPOINTS, expected, strict=True)):
        raise ValueError("frozen endpoint counts differ")
    return result


def calculate(
    groups: list[str],
    profiles: dict[str, list[list[Fraction]]],
    endpoints: dict[str, list[int]],
    original_positive: list[bool],
) -> tuple[Record, list[Record]]:
    if (
        len(groups) != 13
        or len(set(groups)) != 13
        or set(profiles) != set(METRICS)
        or tuple(endpoints) != tuple(ENDPOINTS)
        or len(original_positive) != 14
        or any(len(v) != 14 for v in endpoints.values())
        or any(len(m) != 14 or any(len(r) != 13 for r in m) for m in profiles.values())
    ):
        raise ValueError("complete frozen 14 by 13 by 4 design required")
    total, alternate = (profiles[name] for name in METRICS)
    primary: list[Record] = []
    omissions: list[Record] = []
    for endpoint, levels in endpoints.items():
        ordinal = endpoint == "edema"
        for j, group in enumerate(groups):
            values = [profile[j] for profile in total]
            if ordinal:
                row = ordinal_test(values, levels)
            else:
                row = rank_test(values, [bool(v) for v in levels])
                row.update(effect=row["rank_biserial"], effect_type="rank_biserial")
            row.update(endpoint=endpoint, group=group)
            row["alternate_effect"] = effect(
                [profile[j] for profile in alternate], levels, ordinal=ordinal
            )
            omitted = [
                effect(values[:i] + values[i + 1 :], levels[:i] + levels[i + 1 :], ordinal=ordinal)
                for i in range(14)
            ]
            defined = [v for v in omitted if v is not None]
            row["leave_one_pair"] = {
                "runs": 14,
                "undefined": 14 - len(defined),
                "effect_summary": summary(defined) if defined else None,
                "opposite_sign": sum(
                    v * row["effect"] < 0 for v in defined if row["effect"] is not None
                ),
                "maximum_absolute_change": (
                    max(abs(v - row["effect"]) for v in defined)
                    if defined and row["effect"] is not None
                    else None
                ),
            }
            primary.append(row)
            omissions.append({"endpoint": endpoint, "group": group, "effects": omitted})
    probabilities = [Fraction(r["extreme_allocations"], r["allocations"]) for r in primary]
    original = association_family(total, original_positive, groups)
    old_probabilities = [Fraction(r["extreme_allocations"], r["allocations"]) for r in original]
    combined = holm(old_probabilities + probabilities)
    for i, (row, adjusted) in enumerate(zip(primary, holm(probabilities), strict=True)):
        row.update(
            holm52=float(adjusted),
            holm52_numerator=adjusted.numerator,
            holm52_denominator=adjusted.denominator,
            combined_holm65=float(combined[13 + i]),
        )
    overlap = [
        {
            "left": left,
            "right": right,
            "counts": [
                {"left_level": a, "right_level": b, "n": n}
                for (a, b), n in sorted(Counter(zip(lv, rv, strict=True)).items())
            ],
        }
        for (left, lv), (right, rv) in combinations(endpoints.items(), 2)
    ]
    return {
        "biological_pairs": 14,
        "family_size": 52,
        "primary": primary,
        "original13_combined_sensitivity": [
            {"group": r["group"], "combined_holm65": float(p)}
            for r, p in zip(original, combined[:13], strict=True)
        ],
        "endpoint_overlap": overlap,
        "holm52_le_0_05": sum(r["holm52"] <= 0.05 for r in primary),
        "combined_holm65_le_0_05": sum(p <= Fraction(1, 20) for p in combined),
        "alternate_effects": 52,
        "omission_effects": 728,
        "causal_or_clinical_prediction": False,
    }, omissions


def run(source: Path, n1_path: Path, expected_sha256: str, private_out: Path) -> Record:
    if digest(n1_path) != expected_sha256:
        raise ValueError("N1 identity mismatch")
    n1 = json.loads(n1_path.read_text())
    if n1["status"] != "N1_frozen" or n1["specification_sha256"] != digest(
        BUNDLE / "bothrops-specification.json"
    ):
        raise ValueError("unfrozen or changed specification")
    if set(n1["implementation_sha256"]) != set(IMPLEMENTATION):
        raise ValueError("incomplete implementation pins")
    for relative, expected in n1["implementation_sha256"].items():
        if digest(ROOT / relative) != expected:
            raise ValueError("implementation changed")
    specification = json.loads((BUNDLE / "bothrops-specification.json").read_text())
    source_objects = specification["source_objects"]
    if len(source_objects) != 4 or len({v["local_path"] for v in source_objects}) != 4:
        raise ValueError("complete frozen source inventory required")
    for item in source_objects:
        path = source / Path(item["local_path"]).name
        if (
            path.is_symlink()
            or path.stat().st_size != item["size_bytes"]
            or digest(path) != item["sha256"]
        ):
            raise ValueError("source differs from frozen specification")
    if private_out.absolute() != private_out.resolve() or any(
        (p / ".git").exists() for p in (private_out, *private_out.parents)
    ):
        raise ValueError("private directory must be outside Git without linked parents")
    started = datetime.now(UTC).isoformat()
    keys, groups, profiles, positive = read_source(source)
    endpoints = read_endpoints(source, keys)
    public, omissions = calculate(groups, profiles, endpoints, positive)
    private_out.mkdir(mode=0o700, parents=True, exist_ok=False)
    private_path = private_out / "working.json"
    private_path.write_text(
        json.dumps(
            {
                "keys": keys,
                "endpoints": endpoints,
                "source_endpoint_literals": read_clinical_literals(source, keys),
                "omission_effects": omissions,
            },
            indent=2,
        )
        + "\n"
    )
    private_path.chmod(0o600)
    public.update(
        schema="bothrops-four-endpoint-results-v1",
        n1_sha256=expected_sha256,
        started_at_utc=started,
        completed_at_utc=datetime.now(UTC).isoformat(),
        private_working_sha256=digest(private_path),
        status="executed_pending_independent_review",
    )
    return public


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--n1", type=Path, required=True)
    parser.add_argument("--n1-sha256", required=True)
    parser.add_argument("--private-out", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.source, args.n1, args.n1_sha256, args.private_out)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
