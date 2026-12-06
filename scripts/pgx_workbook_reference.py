"""Project the selected dated CPIC reference worksheet's literal values only."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping

HEADER = {
    1: "CYP3A5 Diplotype",
    2: "Activity Score",
    3: "Coded Diplotype/Phenotype Summary",
    4: "EHR Priority Notation",
}


def project_diplotypes(
    rows: Iterable[tuple[int, Mapping[int, str | None]]],
) -> dict[str, object]:
    """Preserve source labels; reject unknown shapes and duplicate unordered pairs."""
    iterator = iter(rows)
    if next(iterator, None) != (1, HEADER):
        raise ValueError("unexpected diplotype worksheet header")
    records: list[dict[str, object]] = []
    seen: set[str] = set()
    for expected, (number, row) in enumerate(iterator, 2):
        pair, label = row.get(1), row.get(3)
        if (
            number != expected
            or not row.keys() <= HEADER.keys()
            or pair is None
            or re.fullmatch(r"\*[0-9]+/\*[0-9]+", pair) is None
            or label is None
            or not label.startswith("CYP3A5 ")
            or not label.removeprefix("CYP3A5 ").strip()
        ):
            raise ValueError("invalid diplotype worksheet row")
        alleles = pair.split("/")
        key = "/".join(sorted(alleles))
        if key in seen:
            raise ValueError("duplicate diplotype worksheet key")
        seen.add(key)
        records.append(
            {
                "diplotype": pair,
                "diplotypekey": dict(Counter(alleles)),
                "phenotype": label.removeprefix("CYP3A5 "),
                "source_label": label,
            }
        )
    if not records:
        raise ValueError("empty diplotype worksheet")
    return {"gene": "CYP3A5", "version": "2026-10-26", "diplotypes": records}


def profile_diplotypes(
    rows: Iterable[tuple[int, Mapping[int, str | None]]], gene: str
) -> dict[str, object]:
    """Count literal source shapes, without emitting reference keys or labels."""
    if re.fullmatch(r"[A-Z][A-Z0-9]{0,19}", gene) is None:
        raise ValueError("invalid reference gene symbol")
    iterator = iter(rows)
    header = {**HEADER, 1: f"{gene} Diplotype"}
    if next(iterator, None) != (1, header):
        raise ValueError("unexpected diplotype worksheet header")
    counts = dict.fromkeys(
        (
            "rows",
            "simple_pairs",
            "non_simple_or_missing_pairs",
            "missing_pairs",
            "non_simple_two_token_pairs",
            "non_simple_other_pairs",
            "duplicate_simple_pairs",
            "invalid_label_rows",
            "unexpected_column_rows",
            "noncontiguous_rows",
            "activity_score_present_rows",
        ),
        0,
    )
    seen: set[str] = set()
    prefix = f"{gene} "
    previous = 1
    for number, row in iterator:
        counts["rows"] += 1
        counts["noncontiguous_rows"] += int(number != previous + 1)
        previous = number
        counts["unexpected_column_rows"] += int(not row.keys() <= HEADER.keys())
        counts["activity_score_present_rows"] += int(row.get(2) not in (None, ""))
        pair, label = row.get(1), row.get(3)
        counts["invalid_label_rows"] += int(
            label is None or not label.startswith(prefix) or not label.removeprefix(prefix).strip()
        )
        if pair is None or re.fullmatch(r"\*[0-9]+/\*[0-9]+", pair) is None:
            counts["non_simple_or_missing_pairs"] += 1
            if pair is None or not pair.strip():
                counts["missing_pairs"] += 1
            elif len(pair.split("/")) == 2:
                counts["non_simple_two_token_pairs"] += 1
            else:
                counts["non_simple_other_pairs"] += 1
            continue
        counts["simple_pairs"] += 1
        key = "/".join(sorted(pair.split("/")))
        counts["duplicate_simple_pairs"] += int(key in seen)
        seen.add(key)
    if not counts["rows"]:
        raise ValueError("empty diplotype worksheet")
    invalid = any(
        counts[field]
        for field in (
            "non_simple_or_missing_pairs",
            "duplicate_simple_pairs",
            "invalid_label_rows",
            "unexpected_column_rows",
            "noncontiguous_rows",
        )
    )
    return {
        "gene": gene,
        **counts,
        "status": (
            "held_non_simple_or_invalid_shape" if invalid else "simple_literal_shape_observed"
        ),
        "native_support_admitted": False,
        "scientific_acceptance": False,
    }
