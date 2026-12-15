#!/usr/bin/env python3
"""T06 shared aggregate PGx reference replay and GSE240503 early-VIT QC gate.

Scope: offline synthetic qualification implementing (1) deterministic aggregate
native replay over pinned simple CPIC/PGx reference rows while segregating
literal-only records, and (2) GSE240503 longitudinal sorted-Th2 assay QC
checking person denominators, missingness, duplicates, and batch-by-timepoint
confounding. Strictly preserves Issue #117 safety boundaries.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict

CALIBRATION_SEED = 20261214


class PgxReferenceRow(TypedDict):
    """Pinned CPIC/PGx reference row contract."""

    source_id: str
    source_version: str
    gene_symbol: str
    drug_name: str
    evidence_level: str
    row_kind: Literal["simple_reference", "literal_only_guidance"]
    contains_personal_genotype: bool
    contains_clinical_advice: bool
    contains_toxin_activity_prediction: bool


class GeneAggregateRow(TypedDict):
    gene_symbol: str
    source_ids: list[str]
    simple_row_count: int
    unique_drug_count: int
    evidence_level_counts: dict[str, int]


class PgxAggregateReplayResult(TypedDict):
    total_rows_screened: int
    replayable_simple_rows: int
    literal_only_held_rows: int
    source_versions: dict[str, list[str]]
    canonical_digest_sha256: str
    genes: list[GeneAggregateRow]
    safety_boundaries_preserved: bool


class VitAssayRecord(TypedDict):
    """Longitudinal early-VIT assay metadata row (GSE240503 QC contract)."""

    assay_id: str
    subject_id: str
    timepoint: str
    batch_id: str
    library_size: int
    missing_fraction: float


class VitQcQualificationResult(TypedDict):
    total_assays: int
    unique_subjects: int
    unique_timepoints: list[str]
    unique_batches: list[str]
    duplicate_subject_timepoints: list[str]
    low_library_assays: list[str]
    high_missingness_assays: list[str]
    cramers_v_batch_timepoint: float
    complete_batch_separation: bool
    subject_adjusted_batch_confounded: bool
    disposition: Literal[
        "admitted_qc_clean",
        "held_duplicate_subject_timepoint",
        "held_missingness_or_depth_exceeded",
        "held_batch_confounded",
    ]


class VitScenarioSummary(TypedDict):
    scenario: str
    qc_result: VitQcQualificationResult


class T06QualificationReport(TypedDict):
    schema_version: int
    scope: str
    promotes_t06_milestones: bool
    safety_boundaries_preserved: bool
    pgx_replay: PgxAggregateReplayResult
    vit_qc_scenarios: list[VitScenarioSummary]


def _require_nonempty_str(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string; got {value!r}")
    return value.strip()


def _require_bool(value: object, label: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{label} must be a bool; got {value!r}")
    return value


def _require_finite_float(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite real number; got {value!r}")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{label} must be finite; got {value!r}")
    return numeric


def validate_pgx_rows(rows: Sequence[Mapping[str, object]]) -> list[PgxReferenceRow]:
    """Validate pinned PGx rows and fail closed on Issue #117 safety violations."""
    if not rows:
        raise ValueError("At least one PGx reference row is required")
    validated: list[PgxReferenceRow] = []
    for idx, row in enumerate(rows):
        source_id = _require_nonempty_str(row.get("source_id"), f"rows[{idx}].source_id")
        source_version = _require_nonempty_str(
            row.get("source_version"), f"rows[{idx}].source_version"
        )
        gene_symbol = _require_nonempty_str(row.get("gene_symbol"), f"rows[{idx}].gene_symbol")
        drug_name = _require_nonempty_str(row.get("drug_name"), f"rows[{idx}].drug_name")
        evidence_level = _require_nonempty_str(
            row.get("evidence_level"), f"rows[{idx}].evidence_level"
        )
        row_kind_raw = row.get("row_kind")
        if row_kind_raw not in ("simple_reference", "literal_only_guidance"):
            raise ValueError(f"rows[{idx}].row_kind invalid: {row_kind_raw!r}")
        row_kind: Literal["simple_reference", "literal_only_guidance"] = (
            "simple_reference" if row_kind_raw == "simple_reference" else "literal_only_guidance"
        )

        has_geno = _require_bool(
            row.get("contains_personal_genotype", False),
            f"rows[{idx}].contains_personal_genotype",
        )
        has_advice = _require_bool(
            row.get("contains_clinical_advice", False),
            f"rows[{idx}].contains_clinical_advice",
        )
        has_toxin_pred = _require_bool(
            row.get("contains_toxin_activity_prediction", False),
            f"rows[{idx}].contains_toxin_activity_prediction",
        )
        if has_geno or has_advice or has_toxin_pred:
            raise ValueError(
                f"rows[{idx}] violates Issue #117 safety boundary "
                "(personal genotype, clinical advice, or toxin activity prediction prohibited)"
            )
        validated.append(
            {
                "source_id": source_id,
                "source_version": source_version,
                "gene_symbol": gene_symbol,
                "drug_name": drug_name,
                "evidence_level": evidence_level,
                "row_kind": row_kind,
                "contains_personal_genotype": has_geno,
                "contains_clinical_advice": has_advice,
                "contains_toxin_activity_prediction": has_toxin_pred,
            }
        )
    return validated


def replay_pgx_aggregate(rows: Sequence[Mapping[str, object]]) -> PgxAggregateReplayResult:
    """Deterministically aggregate simple PGx rows while holding literal-only records."""
    clean = validate_pgx_rows(rows)
    simple_rows = [r for r in clean if r["row_kind"] == "simple_reference"]
    literal_rows = [r for r in clean if r["row_kind"] == "literal_only_guidance"]

    sources: dict[str, set[str]] = {}
    for row in clean:
        sources.setdefault(row["source_id"], set()).add(row["source_version"])

    by_gene: dict[str, list[PgxReferenceRow]] = {}
    for row in simple_rows:
        by_gene.setdefault(row["gene_symbol"], []).append(row)

    genes_out: list[GeneAggregateRow] = []
    for gene in sorted(by_gene):
        entries = by_gene[gene]
        level_counts: dict[str, int] = {}
        for item in entries:
            lvl = item["evidence_level"]
            level_counts[lvl] = level_counts.get(lvl, 0) + 1
        genes_out.append(
            {
                "gene_symbol": gene,
                "source_ids": sorted({item["source_id"] for item in entries}),
                "simple_row_count": len(entries),
                "unique_drug_count": len({item["drug_name"].lower() for item in entries}),
                "evidence_level_counts": dict(sorted(level_counts.items())),
            }
        )

    sorted_rows = sorted(
        clean,
        key=lambda r: (
            r["row_kind"],
            r["source_id"],
            r["source_version"],
            r["gene_symbol"],
            r["drug_name"].lower(),
            r["drug_name"],
            r["evidence_level"],
        ),
    )
    canonical_payload = {
        "source_versions": {k: sorted(v) for k, v in sorted(sources.items())},
        "validated_rows": sorted_rows,
        "genes": genes_out,
        "literal_only_held_rows": len(literal_rows),
    }
    digest = hashlib.sha256(
        json.dumps(canonical_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()
    return {
        "total_rows_screened": len(clean),
        "replayable_simple_rows": len(simple_rows),
        "literal_only_held_rows": len(literal_rows),
        "source_versions": {k: sorted(v) for k, v in sorted(sources.items())},
        "canonical_digest_sha256": digest,
        "genes": genes_out,
        "safety_boundaries_preserved": True,
    }


def validate_vit_assays(records: Sequence[Mapping[str, object]]) -> list[VitAssayRecord]:
    """Validate longitudinal early-VIT assay rows and reject duplicate assay IDs."""
    if not records:
        raise ValueError("At least one early-VIT assay record is required")
    clean: list[VitAssayRecord] = []
    seen_assays: set[str] = set()
    for idx, row in enumerate(records):
        assay_id = _require_nonempty_str(row.get("assay_id"), f"records[{idx}].assay_id")
        if assay_id in seen_assays:
            raise ValueError(f"Duplicate assay_id: {assay_id}")
        seen_assays.add(assay_id)
        subject_id = _require_nonempty_str(row.get("subject_id"), f"records[{idx}].subject_id")
        timepoint = _require_nonempty_str(row.get("timepoint"), f"records[{idx}].timepoint")
        batch_id = _require_nonempty_str(row.get("batch_id"), f"records[{idx}].batch_id")
        raw_lib = row.get("library_size")
        if isinstance(raw_lib, bool) or not isinstance(raw_lib, int) or raw_lib < 0:
            raise ValueError(f"records[{idx}].library_size must be an int >= 0; got {raw_lib!r}")
        miss = _require_finite_float(
            row.get("missing_fraction"), f"records[{idx}].missing_fraction"
        )
        if miss < 0.0 or miss > 1.0:
            raise ValueError(f"records[{idx}].missing_fraction must be in [0, 1]; got {miss}")
        clean.append(
            {
                "assay_id": assay_id,
                "subject_id": subject_id,
                "timepoint": timepoint,
                "batch_id": batch_id,
                "library_size": raw_lib,
                "missing_fraction": miss,
            }
        )
    return clean


def _cramers_v_and_separation(
    batches: Sequence[str],
    timepoints: Sequence[str],
) -> tuple[float, bool]:
    u_batches = sorted(set(batches))
    u_times = sorted(set(timepoints))
    r_count = len(u_batches)
    c_count = len(u_times)
    if r_count < 2 or c_count < 2:
        return 0.0, False

    table: dict[tuple[str, str], int] = {}
    row_totals: dict[str, int] = {b: 0 for b in u_batches}
    col_totals: dict[str, int] = {t: 0 for t in u_times}
    n_total = len(batches)
    for b, t in zip(batches, timepoints, strict=True):
        table[(b, t)] = table.get((b, t), 0) + 1
        row_totals[b] += 1
        col_totals[t] += 1

    chi2 = 0.0
    for b in u_batches:
        for t in u_times:
            obs = table.get((b, t), 0)
            exp = (row_totals[b] * col_totals[t]) / n_total
            chi2 += ((obs - exp) ** 2) / exp

    denom = n_total * min(r_count - 1, c_count - 1)
    cramers_v = math.sqrt(chi2 / denom)
    # Complete separation: every batch occurs in only a single timepoint
    complete_sep = all(sum(1 for t in u_times if table.get((b, t), 0) > 0) == 1 for b in u_batches)
    return cramers_v, complete_sep


def _is_subject_adjusted_confounded(
    subjects: Sequence[str],
    batches: Sequence[str],
    timepoints: Sequence[str],
) -> bool:
    """Check whether any non-baseline timepoint contrast is collinear with subject + batch."""
    u_times = sorted(set(timepoints))
    if len(u_times) < 2:
        return False
    n = len(timepoints)
    u_subjects = sorted(set(subjects))
    u_batches = sorted(set(batches))

    cols: list[list[float]] = []
    for subj in u_subjects:
        cols.append([1.0 if s == subj else 0.0 for s in subjects])
    for batch in u_batches:
        cols.append([1.0 if b == batch else 0.0 for b in batches])

    basis: list[list[float]] = []
    for col in cols:
        vec = list(col)
        for q in basis:
            dot = sum(a * b for a, b in zip(q, vec, strict=True))
            vec = [v - dot * qi for v, qi in zip(vec, q, strict=True)]
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 1e-9:
            basis.append([v / norm for v in vec])

    for tp in u_times[1:]:
        vec = [1.0 if t == tp else 0.0 for t in timepoints]
        mean_v = sum(vec) / n
        var_v = sum((v - mean_v) ** 2 for v in vec)
        rem = list(vec)
        for q in basis:
            dot = sum(a * b for a, b in zip(q, rem, strict=True))
            rem = [v - dot * qi for v, qi in zip(rem, q, strict=True)]
        res_sq = sum(v * v for v in rem)
        if res_sq <= 1e-9 * var_v:
            return True
        res_norm = math.sqrt(res_sq)
        basis.append([v / res_norm for v in rem])
    return False


def evaluate_vit_qc(
    records: Sequence[Mapping[str, object]],
    *,
    min_library_size: int = 100_000,
    max_missing_fraction: float = 0.15,
    max_cramers_v: float = 0.35,
) -> VitQcQualificationResult:
    """Evaluate early-VIT (GSE240503) denominators, missingness, and batch confounding."""
    if min_library_size < 0:
        raise ValueError(f"min_library_size must be >= 0; got {min_library_size}")
    if not math.isfinite(max_missing_fraction) or not (0.0 <= max_missing_fraction <= 1.0):
        raise ValueError(f"max_missing_fraction must be in [0, 1]; got {max_missing_fraction}")
    if not math.isfinite(max_cramers_v) or not (0.0 <= max_cramers_v <= 1.0):
        raise ValueError(f"max_cramers_v must be in [0, 1]; got {max_cramers_v}")

    clean = validate_vit_assays(records)
    subjects = {r["subject_id"] for r in clean}
    timepoints = sorted({r["timepoint"] for r in clean})
    batches = sorted({r["batch_id"] for r in clean})

    st_counts: dict[tuple[str, str], int] = {}
    for row in clean:
        key = (row["subject_id"], row["timepoint"])
        st_counts[key] = st_counts.get(key, 0) + 1
    dup_st = sorted(f"{s}:{t}" for (s, t), cnt in st_counts.items() if cnt > 1)
    low_lib = sorted(r["assay_id"] for r in clean if r["library_size"] < min_library_size)
    high_miss = sorted(r["assay_id"] for r in clean if r["missing_fraction"] > max_missing_fraction)

    cramers_v, complete_sep = _cramers_v_and_separation(
        [r["batch_id"] for r in clean],
        [r["timepoint"] for r in clean],
    )
    subj_adj_confounded = _is_subject_adjusted_confounded(
        [r["subject_id"] for r in clean],
        [r["batch_id"] for r in clean],
        [r["timepoint"] for r in clean],
    )

    if dup_st:
        disposition: Literal[
            "admitted_qc_clean",
            "held_duplicate_subject_timepoint",
            "held_missingness_or_depth_exceeded",
            "held_batch_confounded",
        ] = "held_duplicate_subject_timepoint"
    elif low_lib or high_miss:
        disposition = "held_missingness_or_depth_exceeded"
    elif complete_sep or cramers_v > max_cramers_v or subj_adj_confounded:
        disposition = "held_batch_confounded"
    else:
        disposition = "admitted_qc_clean"

    return {
        "total_assays": len(clean),
        "unique_subjects": len(subjects),
        "unique_timepoints": timepoints,
        "unique_batches": batches,
        "duplicate_subject_timepoints": dup_st,
        "low_library_assays": low_lib,
        "high_missingness_assays": high_miss,
        "cramers_v_batch_timepoint": cramers_v,
        "complete_batch_separation": complete_sep,
        "subject_adjusted_batch_confounded": subj_adj_confounded,
        "disposition": disposition,
    }


def _build_synthetic_pgx_rows() -> list[PgxReferenceRow]:
    return [
        {
            "source_id": "cpic_gene_drug_v1",
            "source_version": "2026-12-13-pinned",
            "gene_symbol": "CYP2C19",
            "drug_name": "clopidogrel",
            "evidence_level": "A",
            "row_kind": "simple_reference",
            "contains_personal_genotype": False,
            "contains_clinical_advice": False,
            "contains_toxin_activity_prediction": False,
        },
        {
            "source_id": "cpic_gene_drug_v1",
            "source_version": "2026-12-13-pinned",
            "gene_symbol": "CYP2C19",
            "drug_name": "voriconazole",
            "evidence_level": "A",
            "row_kind": "simple_reference",
            "contains_personal_genotype": False,
            "contains_clinical_advice": False,
            "contains_toxin_activity_prediction": False,
        },
        {
            "source_id": "cpic_gene_drug_v1",
            "source_version": "2026-12-13-pinned",
            "gene_symbol": "CYP3A5",
            "drug_name": "tacrolimus",
            "evidence_level": "A",
            "row_kind": "simple_reference",
            "contains_personal_genotype": False,
            "contains_clinical_advice": False,
            "contains_toxin_activity_prediction": False,
        },
        {
            "source_id": "cpic_guideline_prose_v1",
            "source_version": "2026-12-13-pinned",
            "gene_symbol": "CYP2D6",
            "drug_name": "codeine",
            "evidence_level": "A",
            "row_kind": "literal_only_guidance",
            "contains_personal_genotype": False,
            "contains_clinical_advice": False,
            "contains_toxin_activity_prediction": False,
        },
    ]


def _build_synthetic_vit_scenarios() -> list[tuple[str, list[VitAssayRecord]]]:
    clean_rows: list[VitAssayRecord] = []
    for subj in range(1, 7):
        batch = "B1" if subj <= 3 else "B2"
        for tp in ("day0", "day7"):
            clean_rows.append(
                {
                    "assay_id": f"A_clean_{subj}_{tp}",
                    "subject_id": f"P{subj:02d}",
                    "timepoint": tp,
                    "batch_id": batch,
                    "library_size": 500_000,
                    "missing_fraction": 0.03,
                }
            )

    confounded_rows: list[VitAssayRecord] = []
    for subj in range(1, 7):
        for tp in ("day0", "day7"):
            confounded_rows.append(
                {
                    "assay_id": f"A_conf_{subj}_{tp}",
                    "subject_id": f"P{subj:02d}",
                    "timepoint": tp,
                    "batch_id": "B1" if tp == "day0" else "B2",
                    "library_size": 500_000,
                    "missing_fraction": 0.03,
                }
            )

    missing_rows: list[VitAssayRecord] = [
        {
            "assay_id": r["assay_id"],
            "subject_id": r["subject_id"],
            "timepoint": r["timepoint"],
            "batch_id": r["batch_id"],
            "library_size": r["library_size"],
            "missing_fraction": r["missing_fraction"],
        }
        for r in clean_rows
    ]
    missing_rows[0]["missing_fraction"] = 0.42
    missing_rows[1]["library_size"] = 12_000

    dup_rows: list[VitAssayRecord] = [
        {
            "assay_id": r["assay_id"],
            "subject_id": r["subject_id"],
            "timepoint": r["timepoint"],
            "batch_id": r["batch_id"],
            "library_size": r["library_size"],
            "missing_fraction": r["missing_fraction"],
        }
        for r in clean_rows
    ]
    dup_rows.append(
        {
            "assay_id": "A_dup_extra",
            "subject_id": "P01",
            "timepoint": "day0",
            "batch_id": "B1",
            "library_size": 500_000,
            "missing_fraction": 0.02,
        }
    )

    return [
        ("balanced_longitudinal_clean", clean_rows),
        ("batch_timepoint_confounded", confounded_rows),
        ("missingness_and_depth_breach", missing_rows),
        ("duplicate_subject_timepoint", dup_rows),
    ]


def run_qualification_suite() -> T06QualificationReport:
    """Run deterministic offline PGx aggregate replay and early-VIT QC suite."""
    pgx = replay_pgx_aggregate(_build_synthetic_pgx_rows())
    vit_results: list[VitScenarioSummary] = [
        {"scenario": name, "qc_result": evaluate_vit_qc(rows)}
        for name, rows in _build_synthetic_vit_scenarios()
    ]
    return {
        "schema_version": 1,
        "scope": "T06 offline PGx aggregate replay and GSE240503 early-VIT QC qualification",
        "promotes_t06_milestones": False,
        "safety_boundaries_preserved": True,
        "pgx_replay": pgx,
        "vit_qc_scenarios": vit_results,
    }


def render_readme(report: T06QualificationReport) -> str:
    """Render an MD013-compliant summary README for T06 qualification outputs."""
    pgx = report["pgx_replay"]
    lines = [
        "# T06 PGx Aggregate Replay and Early-VIT QC Qualification",
        "",
        "Scope: Offline synthetic qualification under Issue #117 boundaries.",
        "Does not promote T06.pgx_reference or T06.toxicology_sources.",
        f"PGx rows screened: {pgx['total_rows_screened']} "
        f"(simple={pgx['replayable_simple_rows']}, "
        f"literal_held={pgx['literal_only_held_rows']}).",
        f"PGx digest SHA-256: `{pgx['canonical_digest_sha256']}`.",
        "",
        "## Early-VIT QC Scenarios",
        "",
        "| Scenario | Assays | Subjects | Cramer V | Complete Sep | Disposition |",
        "| --- | ---: | ---: | ---: | --- | --- |",
    ]
    for item in report["vit_qc_scenarios"]:
        qc = item["qc_result"]
        lines.append(
            f"| {item['scenario']} | {qc['total_assays']} | {qc['unique_subjects']} "
            f"| {qc['cramers_v_batch_timepoint']:.3f} | {qc['complete_batch_separation']} "
            f"| {qc['disposition']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True, help="Fresh output directory")
    args = parser.parse_args(argv)

    if args.out_dir.exists() or args.out_dir.is_symlink():
        raise FileExistsError(f"Use a fresh --out-dir; refusing to replace {args.out_dir}")

    report = run_qualification_suite()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "pgx-vit-qualification.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    spec = {
        "schema_version": 1,
        "scope": "T06 aggregate PGx reference replay and early-VIT QC qualification",
        "issue_117_safety_boundaries": {
            "personal_genotype_upload": False,
            "clinical_treatment_advice": False,
            "toxin_activity_or_binding_prediction": False,
        },
        "promotes_t06_milestones": False,
    }
    (args.out_dir / "method-spec.json").write_text(
        json.dumps(spec, indent=2) + "\n", encoding="utf-8"
    )
    (args.out_dir / "README.md").write_text(render_readme(report), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(args.out_dir),
                "status": "qualification_complete",
                "vit_scenarios": len(report["vit_qc_scenarios"]),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
