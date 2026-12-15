#!/usr/bin/env python3
"""Offline T06 PGx replay harness and GSE240503 early-VIT QC qualification.

Implements deterministic synthetic replay of pinned simple CPIC/PGx reference rows
with explicit source_id, source_version, and SHA-256 content digests. Segregates
literal_only_held guidance records from replayable simple rows.

Implements GSE240503 early-VIT assay/subject QC contract: distinct person vs
repeated-assay denominators, unique sample-ID validation, duplicate
subject-timepoint detection keyed on validated timepoint hours, per-assay and
matrix missingness threshold breaches, and batch-by-timepoint confounding via
Cramer's V, complete-separation, and subject-adjusted estimability checks.

Enforces Issue #117 safety boundaries: no personal genotype upload, no clinical
recommendation, no toxin activity/binding prediction. Python standard library only.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypedDict, cast

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t06-pgx-replay-qc-2026-12-14"

SAFETY_BOUNDARIES = (
    "Rejects any personal genotype upload marker.",
    "Rejects any clinical recommendation payload.",
    "Rejects any toxin activity/binding prediction flag.",
    "No network access, no external data acquisition.",
    "Python standard library only; zero third-party dependencies.",
)

# Column contracts for PGx replay
PGX_SIMPLE_ROW_FIELDS = (
    "source_id",
    "source_version",
    "sha256",
    "gene",
    "allele",
    "diplotype",
    "phenotype",
    "function",
    "activity_score",
    "evidence_level",
)
PGX_LITERAL_HELD_FIELDS = (
    "source_id",
    "source_version",
    "sha256",
    "gene",
    "guidance_text",
    "clinical_recommendation",
    "disposition",
)

# GSE240503 early-VIT QC contracts
VIT_SAMPLE_FIELDS = (
    "sample_id",
    "person_id",
    "visit",
    "batch",
    "timepoint_hours",
    "assay_type",
)
VIT_EXPRESSION_FIELDS_REQUIRED = ("gene_symbol",)


class PGxSimpleRow(TypedDict):
    source_id: str
    source_version: str
    sha256: str
    gene: str
    allele: str
    diplotype: str
    phenotype: str
    function: str
    activity_score: str
    evidence_level: str


class PGxLiteralHeldRow(TypedDict):
    source_id: str
    source_version: str
    sha256: str
    gene: str
    guidance_text: str
    clinical_recommendation: str
    disposition: str


class VITSampleRow(TypedDict):
    sample_id: str
    person_id: str
    visit: str
    batch: str
    timepoint_hours: str
    assay_type: str


@dataclass(frozen=True, slots=True)
class PGxReplayResult:
    """Result of PGx simple row replay aggregation."""

    total_rows: int
    simple_rows: int
    literal_held_rows: int
    unique_sources: int
    sha256_digests: dict[str, int]
    source_versions: dict[str, int]
    genes: dict[str, int]
    evidence_levels: dict[str, int]
    activity_scores: dict[str, int]
    errors: list[str]


@dataclass(frozen=True, slots=True)
class VITQCResult:
    """Result of GSE240503 early-VIT QC checks."""

    total_samples: int
    unique_persons: int
    unique_batches: int
    visits: dict[str, int]
    timepoints: dict[str, int]
    assay_types: dict[str, int]
    duplicate_subject_timepoint: list[tuple[str, str]]
    missingness_per_field: dict[str, float]
    missingness_per_sample: dict[str, float]
    high_missingness_assays: list[str]
    missingness_threshold_breaches: list[str]
    cramers_v_batch_timepoint: float
    subject_adjusted_batch_confounded: bool
    complete_separation_flags: list[str]
    errors: list[str]


@dataclass(frozen=True, slots=True)
class SafetyViolation(Exception):
    """Raised when Issue #117 safety boundary is violated."""

    boundary: str
    detail: str


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _verify_sha256(row: Mapping[str, Any], sha256_field: str) -> None:
    """Verify that the sha256 field matches the SHA-256 of the row content (excluding sha256 field)."""
    # Create a copy without the sha256 field
    content = {k: v for k, v in row.items() if k != sha256_field}
    # Canonical JSON representation
    content_bytes = json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
    expected = _sha256_bytes(content_bytes)
    actual = row[sha256_field]
    if expected != actual:
        raise ValueError(f"SHA-256 digest mismatch: expected {expected}, got {actual}")


def _check_safety_boundaries(row: Mapping[str, Any], row_type: str) -> None:
    """Enforce Issue #117 safety boundaries on input rows."""
    # Check only values, not keys
    values_text = " ".join(str(v).lower() for v in row.values())
    forbidden_markers = (
        "personal_genotype",
        "genotype_upload",
        "treatment_advice",
        "dosing_recommendation",
        "therapy_recommendation",
        "toxin_activity",
        "toxin_binding",
        "sequence_function_prediction",
        "activity_prediction",
        "binding_prediction",
        "target_prediction",
    )
    for marker in forbidden_markers:
        if marker in values_text:
            raise SafetyViolation(
                boundary=f"Forbidden marker: {marker}",
                detail=f"{row_type} row contains prohibited content",
            )
    # For simple_reference rows, also check for clinical_recommendation in values
    if row_type == "pgx_simple":
        if "clinical_recommendation" in values_text:
            raise SafetyViolation(
                boundary="Clinical recommendation in simple reference row",
                detail="Simple reference row contains clinical recommendation",
            )
    # For literal_held rows, the guidance_text is expected to contain clinical language
    # but we still check for the structural safety flags above


def _read_csv_strict(
    path: Path, expected_fields: Sequence[str]
) -> tuple[list[str], list[list[str]]]:
    """Read CSV with strict validation: headers match exactly, no duplicates, no blanks."""
    content = path.read_bytes()
    text = content.decode("utf-8")
    rows = list(csv.reader(io.StringIO(text), strict=True))
    if not rows:
        raise ValueError("CSV is empty: missing header")
    header = rows[0]
    if any(not h or h != h.strip() for h in header):
        raise ValueError("Headers must be non-blank and without surrounding whitespace")
    if len(set(header)) != len(header):
        raise ValueError("Duplicate headers found")
    if list(header) != list(expected_fields):
        raise ValueError(f"Header mismatch: expected {list(expected_fields)}, got {header}")
    body = rows[1:]
    for i, row in enumerate(body):
        if len(row) != len(header):
            raise ValueError(f"Row {i + 2} width {len(row)} != header width {len(header)}")
    return header, body


def _load_pgx_simple_rows(csv_path: Path) -> list[PGxSimpleRow]:
    """Load and validate PGx simple rows from CSV."""
    header, body = _read_csv_strict(csv_path, PGX_SIMPLE_ROW_FIELDS)
    rows: list[PGxSimpleRow] = []
    for cells in body:
        row = dict(zip(header, cells, strict=True))
        _check_safety_boundaries(row, "pgx_simple")
        _verify_sha256(row, "sha256")
        rows.append(cast(PGxSimpleRow, row))
    return rows


def _load_pgx_literal_held_rows(csv_path: Path) -> list[PGxLiteralHeldRow]:
    """Load and validate PGx literal-held guidance rows from CSV."""
    header, body = _read_csv_strict(csv_path, PGX_LITERAL_HELD_FIELDS)
    rows: list[PGxLiteralHeldRow] = []
    for cells in body:
        row = dict(zip(header, cells, strict=True))
        _check_safety_boundaries(row, "pgx_literal_held")
        _verify_sha256(row, "sha256")
        rows.append(cast(PGxLiteralHeldRow, row))
    return rows


def _load_vit_samples(csv_path: Path) -> list[VITSampleRow]:
    """Load and validate GSE240503 early-VIT sample metadata from CSV."""
    header, body = _read_csv_strict(csv_path, VIT_SAMPLE_FIELDS)
    rows: list[VITSampleRow] = []
    seen_sample_ids: set[str] = set()
    for cells in body:
        row = dict(zip(header, cells, strict=True))
        _check_safety_boundaries(row, "vit_sample")
        sample_id = row["sample_id"].strip()
        if sample_id in seen_sample_ids:
            raise ValueError(f"Duplicate sample_id in sample metadata: {row['sample_id']!r}")
        seen_sample_ids.add(sample_id)
        rows.append(cast(VITSampleRow, row))
    return rows


def _load_vit_expression(csv_path: Path, sample_ids: set[str]) -> tuple[list[str], list[list[str]]]:
    """Load and validate GSE240503 early-VIT expression matrix with sample column order."""
    content = csv_path.read_bytes()
    text = content.decode("utf-8")
    rows = list(csv.reader(io.StringIO(text), strict=True))
    if not rows:
        raise ValueError("Expression CSV is empty")
    header = rows[0]
    if header[0] != "gene_symbol":
        raise ValueError("First column must be 'gene_symbol'")
    sample_cols = header[1:]
    if set(sample_cols) != sample_ids:
        raise ValueError("Expression sample columns must match sample metadata sample_ids")
    if len(set(header)) != len(header):
        raise ValueError("Duplicate columns in expression matrix")
    body = rows[1:]
    for i, row in enumerate(body):
        if len(row) != len(header):
            raise ValueError(f"Expression row {i + 2} width mismatch")
    genes = [row[0] for row in body]
    if len(set(genes)) != len(genes):
        raise ValueError("Duplicate gene_symbol in expression matrix")
    return sample_cols, body


def _is_missing_expression_value(val: str) -> bool:
    """Return True when an expression matrix entry represents a missing measurement."""
    stripped = val.strip()
    return not stripped or stripped.lower() in {"na", "nan", "null"}


def _canonicalize_timepoint_hours(raw_value: str, sample_id: str) -> str:
    """Validate and canonicalize numeric timepoint_hours (blank preserved for missingness)."""
    stripped = raw_value.strip()
    if not stripped:
        return ""
    try:
        numeric = float(stripped)
    except ValueError as exc:
        raise ValueError(
            f"Invalid timepoint_hours for sample {sample_id!r}: {raw_value!r}"
        ) from exc
    if not math.isfinite(numeric):
        raise ValueError(f"Non-finite timepoint_hours for sample {sample_id!r}: {raw_value!r}")
    if numeric.is_integer():
        return str(int(numeric))
    return format(numeric, "g")


def _cramers_v(contingency: list[list[int]]) -> float:
    """Compute Cramér's V for batch x timepoint contingency table."""
    if not contingency or not contingency[0]:
        return 0.0
    rows = len(contingency)
    cols = len(contingency[0])
    if rows < 2 or cols < 2:
        return 0.0
    n = sum(sum(row) for row in contingency)
    if n == 0:
        return 0.0
    chi2 = 0.0
    row_sums = [sum(row) for row in contingency]
    col_sums = [sum(contingency[r][c] for r in range(rows)) for c in range(cols)]
    for r in range(rows):
        for c in range(cols):
            expected = row_sums[r] * col_sums[c] / n
            if expected > 0:
                diff = contingency[r][c] - expected
                chi2 += diff * diff / expected
    phi2 = chi2 / n
    r_minus_1 = rows - 1
    c_minus_1 = cols - 1
    if r_minus_1 == 0 or c_minus_1 == 0:
        return 0.0
    v_squared = phi2 / min(r_minus_1, c_minus_1)
    return math.sqrt(max(0.0, v_squared))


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


def run_pgx_replay(
    simple_csv: Path,
    literal_csv: Path,
    *,
    out_dir: Path,
    overwrite: bool = False,
) -> PGxReplayResult:
    """Execute deterministic PGx simple row replay aggregation."""
    if out_dir.exists():
        if not overwrite:
            raise FileExistsError(f"Output directory exists (use --overwrite): {out_dir}")
    else:
        out_dir.mkdir(parents=True, exist_ok=False)

    simple_rows = _load_pgx_simple_rows(simple_csv)
    literal_rows = _load_pgx_literal_held_rows(literal_csv)

    sha256_counts: dict[str, int] = {}
    source_version_counts: dict[str, int] = {}
    gene_counts: dict[str, int] = {}
    evidence_level_counts: dict[str, int] = {}
    activity_score_counts: dict[str, int] = {}
    source_ids: set[str] = set()

    for row in simple_rows:
        sha256_counts[row["sha256"]] = sha256_counts.get(row["sha256"], 0) + 1
        source_version_counts[row["source_version"]] = (
            source_version_counts.get(row["source_version"], 0) + 1
        )
        gene_counts[row["gene"]] = gene_counts.get(row["gene"], 0) + 1
        evidence_level_counts[row["evidence_level"]] = (
            evidence_level_counts.get(row["evidence_level"], 0) + 1
        )
        activity_score_counts[row["activity_score"]] = (
            activity_score_counts.get(row["activity_score"], 0) + 1
        )
        source_ids.add(row["source_id"])

    for row in literal_rows:
        sha256_counts[row["sha256"]] = sha256_counts.get(row["sha256"], 0) + 1
        source_version_counts[row["source_version"]] = (
            source_version_counts.get(row["source_version"], 0) + 1
        )
        gene_counts[row["gene"]] = gene_counts.get(row["gene"], 0) + 1
        source_ids.add(row["source_id"])

    result = PGxReplayResult(
        total_rows=len(simple_rows) + len(literal_rows),
        simple_rows=len(simple_rows),
        literal_held_rows=len(literal_rows),
        unique_sources=len(source_ids),
        sha256_digests=sha256_counts,
        source_versions=source_version_counts,
        genes=gene_counts,
        evidence_levels=evidence_level_counts,
        activity_scores=activity_score_counts,
        errors=[],
    )

    out_path = out_dir / "pgx-replay.json"
    out_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "scope": "offline_synthetic_pgx_replay",
                "safety_boundaries": SAFETY_BOUNDARIES,
                "real_source_run": False,
                "source_export_qualified": False,
                "simple_rows": result.simple_rows,
                "literal_held_rows": result.literal_held_rows,
                "unique_sources": result.unique_sources,
                "sha256_digests": result.sha256_digests,
                "source_versions": result.source_versions,
                "genes": result.genes,
                "evidence_levels": result.evidence_levels,
                "activity_scores": result.activity_scores,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return result


def run_vit_qc(
    samples_csv: Path,
    expression_csv: Path,
    *,
    out_dir: Path,
    overwrite: bool = False,
    missingness_threshold: float = 0.05,
) -> VITQCResult:
    """Execute GSE240503 early-VIT QC checks."""
    if not math.isfinite(missingness_threshold) or not (0.0 <= missingness_threshold <= 1.0):
        raise ValueError(f"missingness_threshold must be in [0, 1]; got {missingness_threshold}")
    if out_dir.exists():
        if not overwrite:
            raise FileExistsError(f"Output directory exists (use --overwrite): {out_dir}")
    else:
        out_dir.mkdir(parents=True, exist_ok=False)

    samples = _load_vit_samples(samples_csv)
    sample_ids = [s["sample_id"] for s in samples]
    sample_id_set = set(sample_ids)
    expr_sample_cols, expr_rows = _load_vit_expression(expression_csv, sample_id_set)

    person_ids = [s["person_id"] for s in samples]
    visits = [s["visit"] for s in samples]
    batches = [s["batch"] for s in samples]
    timepoints = [
        _canonicalize_timepoint_hours(s["timepoint_hours"], s["sample_id"]) for s in samples
    ]
    assay_types = [s["assay_type"] for s in samples]

    # Duplicate subject-timepoint detection keyed on (person_id, validated timepoint_hours)
    person_timepoint_pairs: dict[tuple[str, str], list[str]] = {}
    for s, tp in zip(samples, timepoints, strict=True):
        pid = s["person_id"].strip()
        if not pid or not tp:
            continue
        key = (pid, tp)
        person_timepoint_pairs.setdefault(key, []).append(s["sample_id"])
    duplicates = sorted(
        (pid, tp) for (pid, tp), sids in person_timepoint_pairs.items() if len(sids) > 1
    )

    # Missingness per field
    missingness: dict[str, float] = {}
    fields_to_check: list[str] = [
        "sample_id",
        "person_id",
        "visit",
        "batch",
        "timepoint_hours",
        "assay_type",
    ]
    for field_name in fields_to_check:
        missing = sum(1 for s in samples if not s[field_name] or s[field_name].strip() == "")  # type: ignore[union-attr]
        missingness[field_name] = missing / len(samples) if samples else 0.0

    # Expression missingness (pooled matrix and per-assay)
    expr_missing_by_sample: dict[str, int] = {sid: 0 for sid in expr_sample_cols}
    expr_gene_count = len(expr_rows)
    expr_missing = 0
    expr_total = 0
    for row in expr_rows:
        for sid, val in zip(expr_sample_cols, row[1:], strict=True):
            expr_total += 1
            if _is_missing_expression_value(val):
                expr_missing += 1
                expr_missing_by_sample[sid] += 1
    missingness["expression_matrix"] = expr_missing / expr_total if expr_total else 0.0
    missingness_per_sample: dict[str, float] = {
        sid: (expr_missing_by_sample[sid] / expr_gene_count if expr_gene_count else 0.0)
        for sid in sample_ids
    }
    high_missingness_assays = sorted(
        sid for sid, frac in missingness_per_sample.items() if frac > missingness_threshold
    )

    breaches = [f for f, m in missingness.items() if m > missingness_threshold]
    breaches.extend(f"sample:{sid}" for sid in high_missingness_assays)

    # Cramér's V for batch x timepoint
    batch_set = sorted(set(batches))
    timepoint_set = sorted(set(timepoints))
    batch_idx = {b: i for i, b in enumerate(batch_set)}
    time_idx = {t: i for i, t in enumerate(timepoint_set)}
    contingency = [[0 for _ in timepoint_set] for _ in batch_set]
    for s, tp in zip(samples, timepoints, strict=True):
        contingency[batch_idx[s["batch"]]][time_idx[tp]] += 1
    cramers_v = _cramers_v(contingency)

    subject_adjusted_confounded = _is_subject_adjusted_confounded(person_ids, batches, timepoints)

    # Complete separation and subject-adjusted confounding flags
    separation_flags: list[str] = []
    if cramers_v > 0.9:
        separation_flags.append(f"High batch-timepoint association (Cramér's V = {cramers_v:.4f})")
    for b_idx, b in enumerate(batch_set):
        active_timepoints = sum(
            1 for t_idx in range(len(timepoint_set)) if contingency[b_idx][t_idx] > 0
        )
        if active_timepoints == 1 and len(timepoint_set) > 1:
            separation_flags.append(f"Complete separation: batch '{b}' only in one timepoint")
    if subject_adjusted_confounded:
        separation_flags.append(
            "Subject-adjusted confounding: timepoint contrast collinear with person + batch"
        )

    result = VITQCResult(
        total_samples=len(samples),
        unique_persons=len(set(person_ids)),
        unique_batches=len(batch_set),
        visits={v: visits.count(v) for v in set(visits)},
        timepoints={t: timepoints.count(t) for t in set(timepoints)},
        assay_types={a: assay_types.count(a) for a in set(assay_types)},
        duplicate_subject_timepoint=duplicates,
        missingness_per_field=missingness,
        missingness_per_sample=missingness_per_sample,
        high_missingness_assays=high_missingness_assays,
        missingness_threshold_breaches=breaches,
        cramers_v_batch_timepoint=cramers_v,
        subject_adjusted_batch_confounded=subject_adjusted_confounded,
        complete_separation_flags=separation_flags,
        errors=[],
    )

    out_path = out_dir / "vit-qc.json"
    out_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "scope": "gse240503_early_vit_qc",
                "safety_boundaries": SAFETY_BOUNDARIES,
                "real_source_run": False,
                "source_export_qualified": False,
                "total_samples": result.total_samples,
                "unique_persons": result.unique_persons,
                "unique_batches": result.unique_batches,
                "visits": result.visits,
                "timepoints": result.timepoints,
                "assay_types": result.assay_types,
                "duplicate_subject_timepoint": result.duplicate_subject_timepoint,
                "missingness_per_field": result.missingness_per_field,
                "missingness_per_sample": result.missingness_per_sample,
                "high_missingness_assays": result.high_missingness_assays,
                "missingness_threshold_breaches": result.missingness_threshold_breaches,
                "cramers_v_batch_timepoint": result.cramers_v_batch_timepoint,
                "subject_adjusted_batch_confounded": result.subject_adjusted_batch_confounded,
                "complete_separation_flags": result.complete_separation_flags,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return result


def generate_synthetic_pgx_fixtures(out_dir: Path, *, overwrite: bool = False) -> tuple[Path, Path]:
    """Generate deterministic synthetic PGx CSV fixtures for testing."""
    simple_path = out_dir / "pgx-simple-rows.csv"
    literal_path = out_dir / "pgx-literal-held.csv"
    if (simple_path.exists() or literal_path.exists()) and not overwrite:
        raise FileExistsError(
            f"Output files exist (use --overwrite): {simple_path}, {literal_path}"
        )
    out_dir.mkdir(parents=True, exist_ok=True)

    simple_rows_base = [
        {
            "source_id": "cpic",
            "source_version": "2026-10-26",
            "gene": "CYP2D6",
            "allele": "*1",
            "diplotype": "*1/*1",
            "phenotype": "Normal Metabolizer",
            "function": "normal",
            "activity_score": "1.0",
            "evidence_level": "A",
        },
        {
            "source_id": "cpic",
            "source_version": "2026-10-26",
            "gene": "CYP2D6",
            "allele": "*4",
            "diplotype": "*4/*4",
            "phenotype": "Poor Metabolizer",
            "function": "decreased",
            "activity_score": "0.0",
            "evidence_level": "A",
        },
        {
            "source_id": "clinpgx",
            "source_version": "2026-11-15",
            "gene": "DPYD",
            "allele": "*2A",
            "diplotype": "*1/*2A",
            "phenotype": "Intermediate Metabolizer",
            "function": "decreased",
            "activity_score": "0.5",
            "evidence_level": "B",
        },
    ]

    literal_rows_base = [
        {
            "source_id": "cpic",
            "source_version": "2026-10-26",
            "gene": "CYP2C19",
            "guidance_text": "Consider alternative therapy for poor metabolizers",
            "clinical_recommendation": "true",
            "disposition": "literal_only_held",
        },
        {
            "source_id": "cpic",
            "source_version": "2026-10-26",
            "gene": "TPMT",
            "guidance_text": "Reduce dose for intermediate metabolizers",
            "clinical_recommendation": "true",
            "disposition": "literal_only_held",
        },
    ]

    # Compute SHA-256 for each row
    simple_rows: list[dict[str, str]] = []
    for row in simple_rows_base:
        row_copy = row.copy()
        row_copy["sha256"] = _sha256_of_row_for_fixture(row_copy)
        simple_rows.append(row_copy)

    literal_rows: list[dict[str, str]] = []
    for row in literal_rows_base:
        row_copy = row.copy()
        row_copy["sha256"] = _sha256_of_row_for_fixture(row_copy)
        literal_rows.append(row_copy)

    simple_path = out_dir / "pgx-simple-rows.csv"
    literal_path = out_dir / "pgx-literal-held.csv"

    with simple_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=PGX_SIMPLE_ROW_FIELDS)
        writer.writeheader()
        writer.writerows(simple_rows)  # type: ignore[arg-type]

    with literal_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=PGX_LITERAL_HELD_FIELDS)
        writer.writeheader()
        writer.writerows(literal_rows)  # type: ignore[arg-type]

    return simple_path, literal_path


def _sha256_of_row_for_fixture(row: dict[str, Any]) -> str:
    """Compute SHA-256 of row content for fixture generation."""
    content_bytes = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(content_bytes).hexdigest()


def generate_synthetic_vit_fixtures(out_dir: Path, *, overwrite: bool = False) -> tuple[Path, Path]:
    """Generate deterministic synthetic GSE240503 early-VIT fixtures for testing."""
    sample_path = out_dir / "vit-samples.csv"
    expr_path = out_dir / "vit-expression.csv"
    if (sample_path.exists() or expr_path.exists()) and not overwrite:
        raise FileExistsError(f"Output files exist (use --overwrite): {sample_path}, {expr_path}")
    out_dir.mkdir(parents=True, exist_ok=True)

    samples: list[dict[str, str]] = [
        {
            "sample_id": "S1",
            "person_id": "P1",
            "visit": "baseline",
            "batch": "B1",
            "timepoint_hours": "0",
            "assay_type": "RNA-seq",
        },
        {
            "sample_id": "S2",
            "person_id": "P1",
            "visit": "Day7",
            "batch": "B1",
            "timepoint_hours": "168",
            "assay_type": "RNA-seq",
        },
        {
            "sample_id": "S3",
            "person_id": "P2",
            "visit": "baseline",
            "batch": "B1",
            "timepoint_hours": "0",
            "assay_type": "RNA-seq",
        },
        {
            "sample_id": "S4",
            "person_id": "P2",
            "visit": "Day7",
            "batch": "B2",
            "timepoint_hours": "168",
            "assay_type": "RNA-seq",
        },
        {
            "sample_id": "S5",
            "person_id": "P3",
            "visit": "baseline",
            "batch": "B2",
            "timepoint_hours": "0",
            "assay_type": "RNA-seq",
        },
        {
            "sample_id": "S6",
            "person_id": "P3",
            "visit": "Day7",
            "batch": "B2",
            "timepoint_hours": "168",
            "assay_type": "RNA-seq",
        },
    ]

    genes = ["GENE1", "GENE2", "GENE3"]
    sample_ids = [s["sample_id"] for s in samples]

    sample_path = out_dir / "vit-samples.csv"
    expr_path = out_dir / "vit-expression.csv"

    with sample_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=VIT_SAMPLE_FIELDS)
        writer.writeheader()
        writer.writerows(samples)  # type: ignore[arg-type]

    with expr_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["gene_symbol", *sample_ids])
        for gene in genes:
            row = [gene]
            for _ in sample_ids:
                row.append("10.5")
            writer.writerow(row)

    return sample_path, expr_path


def verify_controls(work_dir: Path) -> dict[str, Any]:
    """Run synthetic control verification for both PGx replay and VIT QC."""
    pgx_simple, pgx_literal = generate_synthetic_pgx_fixtures(work_dir / "pgx", overwrite=True)
    vit_samples, vit_expr = generate_synthetic_vit_fixtures(work_dir / "vit", overwrite=True)

    pgx_result = run_pgx_replay(
        pgx_simple, pgx_literal, out_dir=work_dir / "pgx_out", overwrite=True
    )
    vit_result = run_vit_qc(vit_samples, vit_expr, out_dir=work_dir / "vit_out", overwrite=True)

    pgx_checks = {
        "simple_rows_count": pgx_result.simple_rows == 3,
        "literal_held_rows_count": pgx_result.literal_held_rows == 2,
        "unique_sources": pgx_result.unique_sources == 2,
        "sha256_digests_present": len(pgx_result.sha256_digests) == 5,
        "genes_tracked": set(pgx_result.genes.keys()) == {"CYP2D6", "DPYD", "CYP2C19", "TPMT"},
    }

    vit_checks = {
        "total_samples": vit_result.total_samples == 6,
        "unique_persons": vit_result.unique_persons == 3,
        "unique_batches": vit_result.unique_batches == 2,
        "no_duplicates": len(vit_result.duplicate_subject_timepoint) == 0,
        "no_missingness_breaches": len(vit_result.missingness_threshold_breaches) == 0,
        "cramers_v_computed": vit_result.cramers_v_batch_timepoint >= 0.0,
        "no_subject_adjusted_confounding": not vit_result.subject_adjusted_batch_confounded,
        "no_complete_separation": len(vit_result.complete_separation_flags) == 0,
    }

    all_passed = all(pgx_checks.values()) and all(vit_checks.values())
    if not all_passed:
        raise ValueError(f"Control checks failed: PGx={pgx_checks}, VIT={vit_checks}")

    return {
        "schema_version": 1,
        "scope": "synthetic_controls_verification",
        "pgx_checks": pgx_checks,
        "vit_checks": vit_checks,
        "all_passed": all_passed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    pgx_parser = subparsers.add_parser("pgx-replay", help="Run PGx simple row replay aggregation")
    pgx_parser.add_argument("--simple-csv", type=Path, required=True)
    pgx_parser.add_argument("--literal-csv", type=Path, required=True)
    pgx_parser.add_argument("--out-dir", type=Path, required=True)
    pgx_parser.add_argument("--overwrite", action="store_true")

    vit_parser = subparsers.add_parser("vit-qc", help="Run GSE240503 early-VIT QC checks")
    vit_parser.add_argument("--samples-csv", type=Path, required=True)
    vit_parser.add_argument("--expression-csv", type=Path, required=True)
    vit_parser.add_argument("--out-dir", type=Path, required=True)
    vit_parser.add_argument("--overwrite", action="store_true")
    vit_parser.add_argument("--missingness-threshold", type=float, default=0.05)

    gen_parser = subparsers.add_parser("generate-fixtures", help="Generate synthetic test fixtures")
    gen_parser.add_argument("--out-dir", type=Path, required=True)
    gen_parser.add_argument("--overwrite", action="store_true")

    verify_parser = subparsers.add_parser(
        "verify-controls", help="Run synthetic control verification"
    )
    verify_parser.add_argument("--work-dir", type=Path, required=True)

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code
        if isinstance(code, int):
            return code
        return 1

    try:
        if args.command == "pgx-replay":
            run_pgx_replay(
                args.simple_csv, args.literal_csv, out_dir=args.out_dir, overwrite=args.overwrite
            )
        elif args.command == "vit-qc":
            run_vit_qc(
                args.samples_csv,
                args.expression_csv,
                out_dir=args.out_dir,
                overwrite=args.overwrite,
                missingness_threshold=args.missingness_threshold,
            )
        elif args.command == "generate-fixtures":
            generate_synthetic_pgx_fixtures(args.out_dir / "pgx", overwrite=args.overwrite)
            generate_synthetic_vit_fixtures(args.out_dir / "vit", overwrite=args.overwrite)
        elif args.command == "verify-controls":
            import tempfile

            if args.work_dir is not None:
                receipt = verify_controls(args.work_dir)
            else:
                with tempfile.TemporaryDirectory() as folder:
                    receipt = verify_controls(Path(folder))
            print(json.dumps(receipt, indent=2))
        return 0
    except SafetyViolation as exc:
        print(f"SAFETY VIOLATION: {exc.boundary}: {exc.detail}", file=sys.stderr)
        return 2
    except (ValueError, FileExistsError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"UNEXPECTED ERROR: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
