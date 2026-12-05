"""Reconcile the existing native HM450 technical export, not cohort admission."""

from __future__ import annotations

import csv
import gzip
import re
from pathlib import Path

from qualify_limma import require
from qualify_preprocessing import beta_value, checked_file

COLUMNS = [
    "Probe_ID",
    "legacy_p",
    "corrected_p",
    "legacy_beta",
    "corrected_beta",
    "legacy_mask",
    "corrected_mask",
]


def _valid(p: str, beta: str, mask: str) -> bool:
    require(mask in {"TRUE", "FALSE"}, "invalid native mask token")
    detection = beta_value(p)
    value = beta_value(beta)
    require(mask == "FALSE" or value is None, "masked native beta is not NA")
    return (
        mask == "FALSE"
        and detection is not None
        and detection <= 0.05
        and value is not None
        and 0 < value < 1
    )


def reconcile_technical_qc(
    denominator: Path,
    export: Path,
    denominator_pin: dict[str, object],
    export_pin: dict[str, object],
    expected: dict[str, int],
) -> dict[str, object]:
    """Receive named, hash-pinned technical outputs and an independent count oracle.

    Read the existing native corrected/legacy export, not raw signals. Inputs
    must be stable materialized files. This is a technical receipt only: the
    candidate threshold is reported, not accepted or used to admit samples.
    """
    require(all(type(n) is int and n >= 0 for n in expected.values()), "invalid count oracle")
    reference_hash = checked_file(denominator, denominator_pin)
    export_hash = checked_file(export, export_pin)
    ids = denominator.read_text(encoding="utf-8").splitlines()
    require(
        bool(ids) and ids == sorted(set(ids)) and all(re.fullmatch(r"cg[0-9]{8}", p) for p in ids),
        "invalid fixed denominator",
    )
    eligible = set(ids)
    seen: set[str] = set()
    legacy_valid = corrected_valid = gained = lost = 0
    with gzip.open(export, "rt", encoding="utf-8", newline="") as stream:
        rows = csv.reader(stream, delimiter="\t", strict=True)
        require(next(rows, None) == COLUMNS, "native QC export schema differs")
        for row in rows:
            require(len(row) == len(COLUMNS), "malformed native QC row")
            probe, lp, cp, lb, cb, lm, cm = row
            require(
                bool(probe) and probe == probe.strip() and probe not in seen, "invalid probe ID"
            )
            seen.add(probe)
            old = _valid(lp, lb, lm)
            new = _valid(cp, cb, cm)
            if probe in eligible:
                legacy_valid += int(old)
                corrected_valid += int(new)
                gained += int(new and not old)
                lost += int(old and not new)
    require(eligible <= seen, "fixed denominator is incomplete in export")
    checked_file(denominator, denominator_pin)
    checked_file(export, export_pin)
    counts = {
        "manifest_probes": len(seen),
        "fixed_denominator": len(ids),
        "legacy_valid": legacy_valid,
        "corrected_valid": corrected_valid,
        "eligible_gained": gained,
        "eligible_lost": lost,
    }
    require(counts == expected, "native QC counts differ from independent receipt")
    return {
        "scope": "native_technical_export_only",
        "denominator_sha256": reference_hash,
        "export_sha256": export_hash,
        "counts": counts,
        "corrected_valid_fraction": corrected_valid / len(ids),
        "candidate_95pct_met": 100 * corrected_valid >= 95 * len(ids),
        "sample_policy_accepted": False,
        "scientific_admitted": False,
    }
