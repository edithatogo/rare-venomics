#!/usr/bin/env python3
"""Fail-closed Alternative A Day7-minus-baseline benchmark for GSE240503."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

EXPECTED_WORKBOOK_SHA256 = "26ed4e564a8530e7dd6de3c7fdd6725f20d8913468693b77eaa5fb3a00605c92"
EXPECTED_GENE_COUNT = 18763


def verify_source_digest(path: Path, expected_sha256: str | None) -> str:
    """Verify exact input file SHA-256 when a pin is supplied."""
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError(f"Source digest mismatch: got {digest}, expected {expected_sha256}")
    return digest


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
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / Decimal(2)


def run_day7_benchmark(
    sample_table_csv: Path,
    matrix_csv: Path,
    *,
    expected_pairs: int = 12,
    expected_gene_count: int | None = EXPECTED_GENE_COUNT,
    expected_genes: Sequence[str] | None = None,
    expected_matrix_csv_sha256: str | None = None,
    source_workbook: Path | None = None,
    expected_workbook_sha256: str | None = EXPECTED_WORKBOOK_SHA256,
) -> dict[str, Any]:
    """Compute exact Decimal Day7-minus-baseline aggregate summaries per gene."""
    workbook_sha: str | None = None
    if source_workbook is not None:
        workbook_sha = verify_source_digest(source_workbook, expected_workbook_sha256)
    elif expected_workbook_sha256 is not None:
        raise ValueError("source_workbook is required when expected_workbook_sha256 pin is active")
    matrix_sha = verify_source_digest(matrix_csv, expected_matrix_csv_sha256)
    samples_sha = verify_source_digest(sample_table_csv, None)

    pair_map: dict[str, dict[str, str]] = {}
    assay_seen: set[str] = set()
    with sample_table_csv.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            assay_id = (row.get("assay_id") or "").strip()
            person_id = (row.get("person_id") or "").strip()
            visit = (row.get("visit") or "").strip()
            if not assay_id or not person_id or visit not in {"baseline", "Day7"}:
                raise ValueError(f"Invalid sample metadata row: {row}")
            if assay_id in assay_seen:
                raise ValueError(f"Duplicate assay_id in sample metadata: {assay_id}")
            assay_seen.add(assay_id)
            visits = pair_map.setdefault(person_id, {})
            if visit in visits:
                raise ValueError(f"Duplicate {visit} assay for person {person_id}")
            visits[visit] = assay_id

    complete_pairs = [
        (person_id, visits["baseline"], visits["Day7"])
        for person_id, visits in sorted(pair_map.items())
        if "baseline" in visits and "Day7" in visits
    ]
    if len(complete_pairs) != expected_pairs:
        raise ValueError(
            f"Expected {expected_pairs} complete baseline/Day7 pairs, found {len(complete_pairs)}"
        )

    gene_summaries: list[dict[str, Any]] = []
    seen_genes: set[str] = set()
    with matrix_csv.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or "gene_symbol" not in reader.fieldnames:
            raise ValueError("Matrix CSV must contain gene_symbol column")
        for _, base_id, d7_id in complete_pairs:
            if base_id not in reader.fieldnames or d7_id not in reader.fieldnames:
                raise ValueError(f"Missing paired assay column: {base_id} / {d7_id}")
        for row in reader:
            gene = (row.get("gene_symbol") or "").strip()
            if not gene or gene in seen_genes:
                raise ValueError(f"Invalid or duplicate gene_symbol: {gene!r}")
            seen_genes.add(gene)
            diffs: list[Decimal] = []
            for _, base_id, d7_id in complete_pairs:
                base_val = _parse_decimal(row.get(base_id) or "", f"{gene}:{base_id}")
                d7_val = _parse_decimal(row.get(d7_id) or "", f"{gene}:{d7_id}")
                diffs.append(d7_val - base_val)
            mean_val = sum(diffs, Decimal(0)) / Decimal(len(diffs))
            median_val = _decimal_median(diffs)
            gene_summaries.append(
                {
                    "gene_symbol": gene,
                    "n_pairs": len(diffs),
                    "median_diff": str(median_val.normalize()),
                    "mean_diff": str(mean_val.normalize()),
                    "n_positive": sum(1 for d in diffs if d > 0),
                    "n_negative": sum(1 for d in diffs if d < 0),
                    "n_zero": sum(1 for d in diffs if d == 0),
                }
            )

    if not gene_summaries:
        raise ValueError("Matrix contains zero gene rows")
    if expected_gene_count is not None and len(gene_summaries) != expected_gene_count:
        raise ValueError(f"Expected {expected_gene_count} gene rows, found {len(gene_summaries)}")
    if expected_genes is not None and [g["gene_symbol"] for g in gene_summaries] != list(
        expected_genes
    ):
        raise ValueError("Observed gene axis does not match expected ordered gene axis")

    return {
        "schema_version": 1,
        "unit_label": "difference in uninterpreted deposited source units",
        "complete_pairs": len(complete_pairs),
        "gene_count": len(gene_summaries),
        "source_workbook_sha256": workbook_sha,
        "matrix_csv_sha256": matrix_sha,
        "sample_table_sha256": samples_sha,
        "genes": gene_summaries,
    }


def verify_synthetic_controls(work_dir: Path) -> dict[str, Any]:
    """Execute the prospective-protocol synthetic and fail-closed controls."""
    work_dir.mkdir(parents=True, exist_ok=True)
    samples_p = work_dir / "samples.csv"
    samples_p.write_text(
        "assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,Day7\nB1,P2,baseline\nB2,P2,Day7\n",
        encoding="utf-8",
    )

    eq_p = work_dir / "equal.csv"
    eq_p.write_text("gene_symbol,A1,A2,B1,B2\nG1,10.5,10.5,3.0,3.0\n", encoding="utf-8")
    eq_res = run_day7_benchmark(
        samples_p,
        eq_p,
        expected_pairs=2,
        expected_gene_count=1,
        expected_genes=["G1"],
        expected_workbook_sha256=None,
    )
    assert eq_res["genes"][0]["n_zero"] == 2
    assert eq_res["genes"][0]["median_diff"] == "0"

    asym_p = work_dir / "asym.csv"
    asym_p.write_text(
        "gene_symbol,A1,A2,B1,B2\nG1,10.0,12.5,5.0,4.0\nG2,1.0,1.0,2.0,3.0\n", encoding="utf-8"
    )
    fwd = run_day7_benchmark(
        samples_p,
        asym_p,
        expected_pairs=2,
        expected_gene_count=2,
        expected_genes=["G1", "G2"],
        expected_workbook_sha256=None,
    )

    swapped_samples = work_dir / "samples_swap.csv"
    swapped_samples.write_text(
        "assay_id,person_id,visit\nA1,P1,Day7\nA2,P1,baseline\nB1,P2,Day7\nB2,P2,baseline\n",
        encoding="utf-8",
    )
    rev = run_day7_benchmark(
        swapped_samples,
        asym_p,
        expected_pairs=2,
        expected_gene_count=2,
        expected_genes=["G1", "G2"],
        expected_workbook_sha256=None,
    )
    for g_fwd, g_rev in zip(fwd["genes"], rev["genes"], strict=True):
        assert Decimal(g_fwd["mean_diff"]) == -Decimal(g_rev["mean_diff"])
        assert Decimal(g_fwd["median_diff"]) == -Decimal(g_rev["median_diff"])

    perm_p = work_dir / "perm.csv"
    perm_p.write_text(
        "gene_symbol,B2,A1,B1,A2\nG1,4.0,10.0,5.0,12.5\nG2,3.0,1.0,2.0,1.0\n", encoding="utf-8"
    )
    perm = run_day7_benchmark(
        samples_p,
        perm_p,
        expected_pairs=2,
        expected_gene_count=2,
        expected_genes=["G1", "G2"],
        expected_workbook_sha256=None,
    )
    assert perm["genes"] == fwd["genes"]

    return {
        "schema_version": 1,
        "equal_visits_zero_passed": True,
        "visit_swap_sign_reversal_passed": True,
        "column_permutation_invariance_passed": True,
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
    parser.error("Specify --verify-controls")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
