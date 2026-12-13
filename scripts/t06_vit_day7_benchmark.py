#!/usr/bin/env python3
"""Synthetic-only Day7 arithmetic and CSV-contract controls; no real-source admission."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
from collections.abc import Sequence
from decimal import (
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DecimalException,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    Underflow,
    localcontext,
)
from pathlib import Path
from typing import Any, Never


def _verified_rows(path: Path, expected_sha256: object) -> tuple[list[str], list[list[str]]]:
    """Parse exactly the bytes verified against a required synthetic fixture pin."""
    if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        raise ValueError("A lowercase SHA-256 fixture pin is required")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected_sha256:
        raise ValueError("Synthetic fixture digest mismatch")
    rows = list(csv.reader(io.StringIO(content.decode("utf-8")), strict=True))
    if not rows:
        raise ValueError("CSV header is missing")
    header, body = rows[0], rows[1:]
    if any(not name or name != name.strip() for name in header) or len(set(header)) != len(header):
        raise ValueError("CSV headers must be nonblank and unique, without surrounding whitespace")
    if any(len(row) != len(header) for row in body):
        raise ValueError("CSV row width does not match header")
    return header, body


def _parse_decimal(raw: str, context: str) -> Decimal:
    text = raw.strip()
    if not text:
        raise ValueError(f"Missing numeric value at {context}")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal value at {context}: {text}") from exc
    if not value.is_finite():
        raise ValueError(f"Non-finite decimal value at {context}: {text}")
    return value


def _decimal_median(values: Sequence[Decimal]) -> Decimal:
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / Decimal(2)


def run_day7_benchmark(*_args: object, **_kwargs: object) -> Never:
    """Retain an explicit rejection for the former apparent real-input entry."""
    raise ValueError(
        "Real-source Day7 analysis is not admitted: source-to-export qualification, "
        "an additional validation target and an accepted analysis freeze are required. "
        "Use --verify-controls only for synthetic engineering controls."
    )


def summarize_synthetic_csv(
    sample_table_csv: Path,
    matrix_csv: Path,
    *,
    expected_sample_sha256: str,
    expected_matrix_sha256: str,
    expected_pairs: int,
    expected_genes: Sequence[object],
) -> dict[str, Any]:
    """Summarize declared synthetic fixtures under complete, pinned CSV contracts.

    This callable contract does not authenticate data origin or qualify a real
    workbook export. All supported callers generate invented local fixtures.
    Decimal calculations use a fresh precision-28 ROUND_HALF_EVEN context with
    Emin=-999999 and Emax=999999. Overflow and underflow reject the fixture;
    this is not an assertion of unlimited exact precision for arbitrary inputs.
    """
    if type(expected_pairs) is not int or expected_pairs < 1:
        raise ValueError("Expected pair count must be a positive integer")
    genes = list(expected_genes)
    if (
        isinstance(expected_genes, str)
        or not genes
        or any(not isinstance(g, str) or not g or g != g.strip() for g in genes)
        or len(set(genes)) != len(genes)
    ):
        raise ValueError("Expected gene axis must be nonempty, unique and ordered")
    sample_header, sample_rows = _verified_rows(sample_table_csv, expected_sample_sha256)
    if set(sample_header) != {"assay_id", "person_id", "visit"}:
        raise ValueError("Sample CSV must contain exactly assay_id, person_id and visit")
    pair_map: dict[str, dict[str, str]] = {}
    assays: set[str] = set()
    for cells in sample_rows:
        row = dict(zip(sample_header, cells, strict=True))
        assay_id, person_id, visit = (row[k] for k in ("assay_id", "person_id", "visit"))
        if (
            not assay_id
            or not person_id
            or assay_id != assay_id.strip()
            or person_id != person_id.strip()
            or visit not in {"baseline", "Day7"}
        ):
            raise ValueError("Invalid sample metadata row")
        if assay_id in assays:
            raise ValueError("Duplicate assay_id in sample metadata")
        assays.add(assay_id)
        visits = pair_map.setdefault(person_id, {})
        if visit in visits:
            raise ValueError(f"Duplicate {visit} assay for person")
        visits[visit] = assay_id
    if any(set(visits) != {"baseline", "Day7"} for visits in pair_map.values()):
        raise ValueError("Every declared person must have exactly baseline and Day7")
    if len(pair_map) != expected_pairs:
        raise ValueError(f"Expected {expected_pairs} complete pairs, found {len(pair_map)}")
    pairs = [(v["baseline"], v["Day7"]) for _, v in sorted(pair_map.items())]

    matrix_header, matrix_rows = _verified_rows(matrix_csv, expected_matrix_sha256)
    if set(matrix_header) != {"gene_symbol", *assays} or len(matrix_header) != len(assays) + 1:
        raise ValueError("Matrix columns must equal gene_symbol and the exact sample assay set")
    gene_column = matrix_header.index("gene_symbol")
    if [row[gene_column] for row in matrix_rows] != genes:
        raise ValueError("Observed gene axis does not match expected ordered gene axis")
    summaries: list[dict[str, Any]] = []
    arithmetic = Context(
        prec=28,
        rounding=ROUND_HALF_EVEN,
        Emin=-999999,
        Emax=999999,
        capitals=1,
        clamp=0,
        traps=[InvalidOperation, DivisionByZero, Overflow, Underflow],
    )
    try:
        with localcontext(arithmetic):
            for cells in matrix_rows:
                row = dict(zip(matrix_header, cells, strict=True))
                gene = row["gene_symbol"]
                diffs = [
                    _parse_decimal(row[day7], f"{gene}:{day7}")
                    - _parse_decimal(row[baseline], f"{gene}:{baseline}")
                    for baseline, day7 in pairs
                ]
                median = _decimal_median(diffs)
                mean = sum(diffs, Decimal(0)) / Decimal(len(diffs))
                if not all(value.is_finite() for value in [*diffs, median, mean]):
                    raise ValueError("Non-finite synthetic arithmetic result")
                summaries.append(
                    {
                        "gene_symbol": gene,
                        "n_pairs": len(diffs),
                        "median_diff": str(median.normalize()),
                        "mean_diff": str(mean.normalize()),
                        "n_positive": sum(d > 0 for d in diffs),
                        "n_negative": sum(d < 0 for d in diffs),
                        "n_zero": sum(d == 0 for d in diffs),
                    }
                )
    except DecimalException as exc:
        raise ValueError("Synthetic decimal arithmetic exceeded declared bounds") from exc
    return {
        "schema_version": 2,
        "scope": "caller_declared_synthetic_fixture",
        "real_source_run": False,
        "source_export_qualified": False,
        "unit_label": "difference in invented fixture units",
        "decimal_precision": 28,
        "decimal_rounding": "ROUND_HALF_EVEN",
        "decimal_Emin": -999999,
        "decimal_Emax": 999999,
        "overflow_and_underflow_rejected": True,
        "complete_pairs": len(pairs),
        "gene_count": len(summaries),
        "matrix_csv_sha256": expected_matrix_sha256,
        "sample_table_sha256": expected_sample_sha256,
        "genes": summaries,
    }


def verify_synthetic_controls(work_dir: Path) -> dict[str, Any]:
    """Execute invented fixtures; preserve the three existing caller receipt keys."""
    work_dir.mkdir(parents=True, exist_ok=True)
    samples = "assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,Day7\nB1,P2,baseline\nB2,P2,Day7\n"
    swapped = "assay_id,person_id,visit\nA1,P1,Day7\nA2,P1,baseline\nB1,P2,Day7\nB2,P2,baseline\n"
    asymmetric = "gene_symbol,A1,A2,B1,B2\nG1,10.0,12.5,5.0,4.0\nG2,1.0,1.0,2.0,3.0\n"

    def run(name: str, sample_text: str, matrix_text: str, genes: list[str]) -> dict[str, Any]:
        sample_bytes, matrix_bytes = sample_text.encode(), matrix_text.encode()
        sample_path, matrix_path = work_dir / f"{name}-samples.csv", work_dir / f"{name}-matrix.csv"
        sample_path.write_bytes(sample_bytes)
        matrix_path.write_bytes(matrix_bytes)
        return summarize_synthetic_csv(
            sample_path,
            matrix_path,
            expected_sample_sha256=hashlib.sha256(sample_bytes).hexdigest(),
            expected_matrix_sha256=hashlib.sha256(matrix_bytes).hexdigest(),
            expected_pairs=2,
            expected_genes=genes,
        )

    equal = run("equal", samples, "gene_symbol,A1,A2,B1,B2\nG1,10.5,10.5,3.0,3.0\n", ["G1"])
    forward = run("forward", samples, asymmetric, ["G1", "G2"])
    reverse = run("reverse", swapped, asymmetric, ["G1", "G2"])
    permuted = run(
        "permuted",
        samples,
        "gene_symbol,B2,A1,B1,A2\nG1,4.0,10.0,5.0,12.5\nG2,3.0,1.0,2.0,1.0\n",
        ["G1", "G2"],
    )
    expected = [
        {
            "gene_symbol": "G1",
            "n_pairs": 2,
            "median_diff": "0.75",
            "mean_diff": "0.75",
            "n_positive": 1,
            "n_negative": 1,
            "n_zero": 0,
        },
        {
            "gene_symbol": "G2",
            "n_pairs": 2,
            "median_diff": "0.5",
            "mean_diff": "0.5",
            "n_positive": 1,
            "n_negative": 0,
            "n_zero": 1,
        },
    ]
    controls = {
        "known_nonzero_arithmetic_passed": forward["genes"] == expected,
        "equal_visits_zero_passed": equal["genes"][0]["n_zero"] == 2
        and equal["genes"][0]["median_diff"] == "0"
        and equal["genes"][0]["mean_diff"] == "0",
        "visit_swap_sign_reversal_passed": all(
            Decimal(fwd[k]) == Decimal(rev[k]).copy_negate()
            for fwd, rev in zip(forward["genes"], reverse["genes"], strict=True)
            for k in ("mean_diff", "median_diff")
        ),
        "column_permutation_invariance_passed": permuted["genes"] == forward["genes"],
    }
    if not all(controls.values()):
        raise ValueError("Synthetic arithmetic control failed")
    return {
        "schema_version": 2,
        "scope": "synthetic_arithmetic_and_csv_contract_controls",
        "real_source_run": False,
        "source_export_qualified": False,
        **controls,
        "expected_forward_genes": expected,
        "fixtures": {"equal": equal, "forward": forward, "reverse": reverse, "permuted": permuted},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-controls", action="store_true")
    parser.add_argument("--work-dir", type=Path)
    args = parser.parse_args(argv)
    if args.verify_controls:
        import tempfile

        if args.work_dir is not None:
            receipt = verify_synthetic_controls(args.work_dir)
        else:
            with tempfile.TemporaryDirectory() as folder:
                receipt = verify_synthetic_controls(Path(folder))
        print(json.dumps(receipt, indent=2))
        return 0
    parser.error("Use --verify-controls; real-source Day7 execution is not admitted")


if __name__ == "__main__":
    raise SystemExit(main())
