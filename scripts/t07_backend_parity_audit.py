#!/usr/bin/env python3
"""Offline T07.04 blinded cross-backend summary parity and BH concordance audit.

Scope: offline_synthetic_qualification_only; promotes_t07_results=False;
admits_real_cohorts=False. Pure Python standard library implementation covering
fail-closed validation of paired reference-versus-candidate backend summary
tables, global empirical-Bayes moderation parity, full-family Benjamini-Hochberg
consistency and significance-set concordance, tie-aware Spearman rank
correlation, effect sign concordance, and explicit fail-closed disposition
classification for WP-T07-BACKEND-PARITY-01 (T07.selected_backend,
T00.strict_code).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t07-backend-parity-2026-12-15"
SCHEMA_VERSION = 1
WORK_PACKAGE_ID = "WP-T07-BACKEND-PARITY-01"
TRACK_ID = "T07.04"
QUALIFICATION_SEED = 20261215

DEFAULT_ALPHA = 0.05
DEFAULT_REL_FLOOR = 1e-12
DEFAULT_ABS_TOL_EFFECT = 1e-6
DEFAULT_ABS_TOL_SE = 1e-6
DEFAULT_ABS_TOL_DF = 1e-6
DEFAULT_ABS_TOL_PROB = 1e-6
DEFAULT_REL_TOL_EFFECT = 1e-5
DEFAULT_REL_TOL_SE = 1e-5
DEFAULT_REL_TOL_DF = 1e-6
DEFAULT_REL_TOL_PROB = 1e-4
DEFAULT_MODERATION_RATIO_ABS_TOL = 1e-6
DEFAULT_MODERATION_RATIO_REL_TOL = 1e-5
DEFAULT_BH_INTERNAL_ABS_TOL = 1e-9
DEFAULT_MIN_SPEARMAN = 0.9999
DEFAULT_MIN_SIGN_CONCORDANCE = 1.0
DEFAULT_MIN_BH_JACCARD = 1.0
DEFAULT_MAX_BH_MISMATCH_COUNT = 0

SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; promotes_t07_results=False; admits_real_cohorts=False"
)

HEX_CHARS: frozenset[str] = frozenset("0123456789abcdefABCDEF")

BackendRole = Literal["reference", "candidate"]
MetricField = Literal[
    "effect",
    "ordinary_se",
    "moderated_se",
    "df_total",
    "p_value",
    "q_bh",
]
ParityDisposition = Literal[
    "parity_qualified",
    "held_tolerance_exceeded",
    "held_fdr_boundary_discordance",
    "held_universe_mismatch",
]
ScenarioName = Literal[
    "qualified_cross_backend_parity",
    "tolerance_exceeded_moderation_drift_blocked",
    "fdr_boundary_discordance_blocked",
    "feature_universe_mismatch_blocked",
]

METRIC_FIELDS: tuple[MetricField, ...] = (
    "effect",
    "ordinary_se",
    "moderated_se",
    "df_total",
    "p_value",
    "q_bh",
)
REQUIRED_ROW_FIELDS: frozenset[str] = frozenset(("feature_id", *METRIC_FIELDS))
REQUIRED_METADATA_FIELDS: frozenset[str] = frozenset(
    (
        "backend_id",
        "backend_role",
        "protocol_sha256",
        "matrix_sha256",
        "blinded_comparison",
    )
)


class BackendMetadata(TypedDict):
    backend_id: str
    backend_role: BackendRole
    protocol_sha256: str
    matrix_sha256: str
    blinded_comparison: bool


class BackendSummaryRow(TypedDict):
    feature_id: str
    effect: float
    ordinary_se: float
    moderated_se: float
    df_total: float
    p_value: float
    q_bh: float


class _RawSyntheticRow(TypedDict):
    feature_id: str
    effect: float
    ordinary_se: float
    moderated_se: float
    df_total: float
    p_value: float


class ValidatedSummaryTable(TypedDict):
    rows: list[BackendSummaryRow]
    by_feature: dict[str, BackendSummaryRow]
    feature_order: list[str]
    table_sha256: str


class MetricTolerances(TypedDict):
    effect: float
    ordinary_se: float
    moderated_se: float
    df_total: float
    p_value: float
    q_bh: float


class ParityThresholds(TypedDict):
    alpha: float
    rel_floor: float
    abs_tol: MetricTolerances
    rel_tol: MetricTolerances
    max_moderation_ratio_abs_diff: float
    max_moderation_ratio_rel_diff: float
    max_bh_internal_abs_diff: float
    min_spearman_p_value: float
    min_spearman_effect: float
    min_sign_concordance: float
    min_bh_jaccard: float
    max_bh_mismatch_count: int


class MetricParitySummary(TypedDict):
    metric: MetricField
    max_abs_diff: float
    max_abs_feature: str
    max_rel_diff: float
    max_rel_feature: str
    abs_tol: float
    rel_tol: float
    abs_within_tol: bool
    rel_within_tol: bool
    passed: bool


class GlobalModerationAudit(TypedDict):
    max_ratio_abs_diff: float
    max_ratio_abs_feature: str
    max_ratio_rel_diff: float
    max_ratio_rel_feature: str
    ref_mean_shrinkage_ratio: float
    cand_mean_shrinkage_ratio: float
    ref_df_total_min: float
    ref_df_total_max: float
    cand_df_total_min: float
    cand_df_total_max: float
    df_total_max_abs_diff: float
    df_total_max_rel_diff: float
    ratio_within_tol: bool
    df_total_within_tol: bool
    passed: bool


class RankAndSignConcordance(TypedDict):
    spearman_p_value: float | None
    spearman_effect: float | None
    p_value_tied_elements_reference: int
    p_value_tied_elements_candidate: int
    effect_tied_elements_reference: int
    effect_tied_elements_candidate: int
    sign_concordance_fraction: float
    sign_mismatch_count: int
    sign_mismatch_features: list[str]
    spearman_p_passed: bool
    spearman_effect_passed: bool
    sign_concordance_passed: bool
    passed: bool


class BHConcordanceAudit(TypedDict):
    alpha: float
    family_size: int
    reference_significant_count: int
    candidate_significant_count: int
    intersection_count: int
    union_count: int
    mismatch_count: int
    jaccard: float
    gained_in_candidate: list[str]
    lost_in_candidate: list[str]
    recomputed_reference_significant_count: int
    recomputed_candidate_significant_count: int
    recomputed_intersection_count: int
    recomputed_union_count: int
    recomputed_mismatch_count: int
    recomputed_jaccard: float
    recomputed_gained_in_candidate: list[str]
    recomputed_lost_in_candidate: list[str]
    reference_exported_vs_recomputed_mismatch_features: list[str]
    candidate_exported_vs_recomputed_mismatch_features: list[str]
    reference_global_bh_max_abs_diff: float
    candidate_global_bh_max_abs_diff: float
    reference_global_bh_consistent: bool
    candidate_global_bh_consistent: bool
    exported_significance_concordance_passed: bool
    recomputed_significance_concordance_passed: bool
    exported_vs_recomputed_classification_consistent: bool
    significance_concordance_passed: bool
    global_bh_consistency_passed: bool


class UniverseAudit(TypedDict):
    reference_feature_count: int
    candidate_feature_count: int
    shared_feature_count: int
    universe_exact_match: bool
    row_order_identical: bool
    missing_in_candidate: list[str]
    extra_in_candidate: list[str]


class ParityAuditResult(TypedDict):
    schema_version: int
    work_package: str
    track: str
    scope: str
    promotes_t07_results: bool
    admits_real_cohorts: bool
    disposition: ParityDisposition
    candidate_admitted: bool
    fallback_to_candidate_permitted: bool
    active_backend_recommendation: str
    blocking_reasons: list[str]
    reference_metadata: BackendMetadata
    candidate_metadata: BackendMetadata
    reference_table_sha256: str
    candidate_table_sha256: str
    thresholds: ParityThresholds
    universe_audit: UniverseAudit
    metric_summaries: dict[MetricField, MetricParitySummary] | None
    global_moderation_audit: GlobalModerationAudit | None
    rank_and_sign_concordance: RankAndSignConcordance | None
    bh_concordance: BHConcordanceAudit | None


class ScenarioQualificationRecord(TypedDict):
    scenario: ScenarioName
    description: str
    expected_disposition: ParityDisposition
    observed_disposition: ParityDisposition
    check_passed: bool
    audit: ParityAuditResult


class QualificationSuite(TypedDict):
    schema_version: int
    work_package: str
    track: str
    milestones: list[str]
    scope: str
    promotes_t07_results: bool
    admits_real_cohorts: bool
    seed: int
    all_checks_passed: bool
    scenarios: dict[ScenarioName, ScenarioQualificationRecord]


class MethodSpec(TypedDict):
    schema_version: int
    work_package: str
    track: str
    milestones: list[str]
    scope: str
    promotes_t07_results: bool
    admits_real_cohorts: bool
    required_summary_columns: list[str]
    dispositions: list[ParityDisposition]
    default_thresholds: ParityThresholds
    validation_invariants: dict[str, str]
    statistical_methods: dict[str, str]


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    promotes_t07_results: bool
    admits_real_cohorts: bool
    all_checks_passed: bool
    scenarios_evaluated: list[ScenarioName]
    artifact_sha256: dict[str, str]


def default_thresholds() -> ParityThresholds:
    """Return prespecified T07.04 parity tolerances and concordance thresholds."""
    return {
        "alpha": DEFAULT_ALPHA,
        "rel_floor": DEFAULT_REL_FLOOR,
        "abs_tol": {
            "effect": DEFAULT_ABS_TOL_EFFECT,
            "ordinary_se": DEFAULT_ABS_TOL_SE,
            "moderated_se": DEFAULT_ABS_TOL_SE,
            "df_total": DEFAULT_ABS_TOL_DF,
            "p_value": DEFAULT_ABS_TOL_PROB,
            "q_bh": DEFAULT_ABS_TOL_PROB,
        },
        "rel_tol": {
            "effect": DEFAULT_REL_TOL_EFFECT,
            "ordinary_se": DEFAULT_REL_TOL_SE,
            "moderated_se": DEFAULT_REL_TOL_SE,
            "df_total": DEFAULT_REL_TOL_DF,
            "p_value": DEFAULT_REL_TOL_PROB,
            "q_bh": DEFAULT_REL_TOL_PROB,
        },
        "max_moderation_ratio_abs_diff": DEFAULT_MODERATION_RATIO_ABS_TOL,
        "max_moderation_ratio_rel_diff": DEFAULT_MODERATION_RATIO_REL_TOL,
        "max_bh_internal_abs_diff": DEFAULT_BH_INTERNAL_ABS_TOL,
        "min_spearman_p_value": DEFAULT_MIN_SPEARMAN,
        "min_spearman_effect": DEFAULT_MIN_SPEARMAN,
        "min_sign_concordance": DEFAULT_MIN_SIGN_CONCORDANCE,
        "min_bh_jaccard": DEFAULT_MIN_BH_JACCARD,
        "max_bh_mismatch_count": DEFAULT_MAX_BH_MISMATCH_COUNT,
    }


def _require_nonempty_str(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"{field_name} must be a non-empty trimmed string")
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or len(value) != 64 or any(ch not in HEX_CHARS for ch in value):
        raise ValueError(f"{field_name} must be a 64-character hexadecimal SHA-256 digest")
    return value.lower()


def _require_finite_float(value: object, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{field_name} must be a finite real number")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{field_name} must be finite (NaN/Inf rejected)")
    return numeric


def _require_positive_float(value: object, field_name: str) -> float:
    numeric = _require_finite_float(value, field_name)
    if numeric <= 0.0:
        raise ValueError(f"{field_name} must be strictly positive (> 0)")
    return numeric


def _require_nonnegative_float(value: object, field_name: str) -> float:
    numeric = _require_finite_float(value, field_name)
    if numeric < 0.0:
        raise ValueError(f"{field_name} must be non-negative (>= 0)")
    return numeric


def _require_probability(value: object, field_name: str) -> float:
    numeric = _require_finite_float(value, field_name)
    if not 0.0 <= numeric <= 1.0:
        raise ValueError(f"{field_name} must lie within [0.0, 1.0]")
    return numeric


def _require_nonnegative_int(value: object, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer")
    return value


def validate_backend_metadata(
    metadata: Mapping[str, object],
    *,
    expected_role: BackendRole,
) -> BackendMetadata:
    """Validate backend provenance metadata fail-closed."""
    keys = frozenset(metadata.keys())
    if keys != REQUIRED_METADATA_FIELDS:
        missing = sorted(REQUIRED_METADATA_FIELDS - keys)
        extra = sorted(keys - REQUIRED_METADATA_FIELDS)
        raise ValueError(
            f"{expected_role} metadata schema mismatch: missing={missing}, extra={extra}"
        )
    backend_id = _require_nonempty_str(metadata["backend_id"], f"{expected_role}.backend_id")
    role_raw = metadata["backend_role"]
    if role_raw != expected_role:
        raise ValueError(
            f"{expected_role} metadata backend_role must be {expected_role!r}, got {role_raw!r}"
        )
    protocol_sha256 = _require_sha256(
        metadata["protocol_sha256"],
        f"{expected_role}.protocol_sha256",
    )
    matrix_sha256 = _require_sha256(
        metadata["matrix_sha256"],
        f"{expected_role}.matrix_sha256",
    )
    blinded = metadata["blinded_comparison"]
    if not isinstance(blinded, bool) or not blinded:
        raise ValueError(f"{expected_role}.blinded_comparison must be True for blinded T07.04")
    return {
        "backend_id": backend_id,
        "backend_role": expected_role,
        "protocol_sha256": protocol_sha256,
        "matrix_sha256": matrix_sha256,
        "blinded_comparison": True,
    }


def _validate_metric_tolerances(
    raw: Mapping[str, object],
    label: str,
) -> MetricTolerances:
    expected_keys = set(METRIC_FIELDS)
    if set(raw.keys()) != expected_keys:
        raise ValueError(f"{label} must define tolerances for exact metric fields {METRIC_FIELDS}")
    return {
        "effect": _require_nonnegative_float(raw["effect"], f"{label}.effect"),
        "ordinary_se": _require_nonnegative_float(raw["ordinary_se"], f"{label}.ordinary_se"),
        "moderated_se": _require_nonnegative_float(raw["moderated_se"], f"{label}.moderated_se"),
        "df_total": _require_nonnegative_float(raw["df_total"], f"{label}.df_total"),
        "p_value": _require_nonnegative_float(raw["p_value"], f"{label}.p_value"),
        "q_bh": _require_nonnegative_float(raw["q_bh"], f"{label}.q_bh"),
    }


def validate_thresholds(thresholds: ParityThresholds) -> ParityThresholds:
    """Validate parity threshold configuration fail-closed."""
    alpha = _require_probability(thresholds["alpha"], "thresholds.alpha")
    if alpha <= 0.0:
        raise ValueError("thresholds.alpha must be strictly positive in (0.0, 1.0]")
    rel_floor = _require_positive_float(thresholds["rel_floor"], "thresholds.rel_floor")
    abs_tol = _validate_metric_tolerances(thresholds["abs_tol"], "thresholds.abs_tol")
    rel_tol = _validate_metric_tolerances(thresholds["rel_tol"], "thresholds.rel_tol")
    mod_abs = _require_nonnegative_float(
        thresholds["max_moderation_ratio_abs_diff"],
        "thresholds.max_moderation_ratio_abs_diff",
    )
    mod_rel = _require_nonnegative_float(
        thresholds["max_moderation_ratio_rel_diff"],
        "thresholds.max_moderation_ratio_rel_diff",
    )
    bh_int = _require_nonnegative_float(
        thresholds["max_bh_internal_abs_diff"],
        "thresholds.max_bh_internal_abs_diff",
    )
    min_sp_p = _require_finite_float(
        thresholds["min_spearman_p_value"],
        "thresholds.min_spearman_p_value",
    )
    if not -1.0 <= min_sp_p <= 1.0:
        raise ValueError("thresholds.min_spearman_p_value must lie within [-1.0, 1.0]")
    min_sp_e = _require_finite_float(
        thresholds["min_spearman_effect"],
        "thresholds.min_spearman_effect",
    )
    if not -1.0 <= min_sp_e <= 1.0:
        raise ValueError("thresholds.min_spearman_effect must lie within [-1.0, 1.0]")
    min_sign = _require_probability(
        thresholds["min_sign_concordance"],
        "thresholds.min_sign_concordance",
    )
    min_jacc = _require_probability(
        thresholds["min_bh_jaccard"],
        "thresholds.min_bh_jaccard",
    )
    max_mismatch = _require_nonnegative_int(
        thresholds["max_bh_mismatch_count"],
        "thresholds.max_bh_mismatch_count",
    )
    return {
        "alpha": alpha,
        "rel_floor": rel_floor,
        "abs_tol": abs_tol,
        "rel_tol": rel_tol,
        "max_moderation_ratio_abs_diff": mod_abs,
        "max_moderation_ratio_rel_diff": mod_rel,
        "max_bh_internal_abs_diff": bh_int,
        "min_spearman_p_value": min_sp_p,
        "min_spearman_effect": min_sp_e,
        "min_sign_concordance": min_sign,
        "min_bh_jaccard": min_jacc,
        "max_bh_mismatch_count": max_mismatch,
    }


def validate_summary_table(
    rows: Sequence[Mapping[str, object]],
    *,
    table_label: str,
) -> ValidatedSummaryTable:
    """Validate one backend summary table fail-closed without coercing values."""
    if not rows:
        raise ValueError(f"{table_label} summary table must be non-empty")

    validated_rows: list[BackendSummaryRow] = []
    by_feature: dict[str, BackendSummaryRow] = {}
    feature_order: list[str] = []

    for index, raw_row in enumerate(rows):
        keys = frozenset(raw_row.keys())
        if keys != REQUIRED_ROW_FIELDS:
            missing = sorted(REQUIRED_ROW_FIELDS - keys)
            extra = sorted(keys - REQUIRED_ROW_FIELDS)
            raise ValueError(
                f"{table_label} row {index} schema mismatch: missing={missing}, extra={extra}"
            )
        prefix = f"{table_label}[{index}]"
        feature_id = _require_nonempty_str(raw_row["feature_id"], f"{prefix}.feature_id")
        if feature_id in by_feature:
            raise ValueError(f"{table_label} contains duplicate feature_id: {feature_id!r}")

        row: BackendSummaryRow = {
            "feature_id": feature_id,
            "effect": _require_finite_float(raw_row["effect"], f"{prefix}.effect"),
            "ordinary_se": _require_positive_float(
                raw_row["ordinary_se"],
                f"{prefix}.ordinary_se",
            ),
            "moderated_se": _require_positive_float(
                raw_row["moderated_se"],
                f"{prefix}.moderated_se",
            ),
            "df_total": _require_positive_float(raw_row["df_total"], f"{prefix}.df_total"),
            "p_value": _require_probability(raw_row["p_value"], f"{prefix}.p_value"),
            "q_bh": _require_probability(raw_row["q_bh"], f"{prefix}.q_bh"),
        }
        validated_rows.append(row)
        by_feature[feature_id] = row
        feature_order.append(feature_id)

    canonical_rows = [by_feature[fid] for fid in sorted(by_feature)]
    canonical_payload = json.dumps(
        canonical_rows,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    table_sha256 = hashlib.sha256(canonical_payload).hexdigest()

    return {
        "rows": validated_rows,
        "by_feature": by_feature,
        "feature_order": feature_order,
        "table_sha256": table_sha256,
    }


def benjamini_hochberg(p_values: Sequence[float]) -> list[float]:
    """Compute exact full-family Benjamini-Hochberg adjusted q-values."""
    n = len(p_values)
    if n == 0:
        raise ValueError("benjamini_hochberg requires at least one p-value")
    validated = [_require_probability(val, f"p_values[{idx}]") for idx, val in enumerate(p_values)]
    order = sorted(range(n), key=lambda idx: (validated[idx], idx))
    adjusted = [0.0] * n
    running_min = 1.0
    for rank_desc in range(n, 0, -1):
        idx = order[rank_desc - 1]
        raw_q = validated[idx] * n / rank_desc
        running_min = min(running_min, raw_q, 1.0)
        adjusted[idx] = running_min
    return adjusted


def average_ranks_with_ties(values: Sequence[float]) -> tuple[list[float], int]:
    """Return 1-based midranks for tied values and count of tied elements."""
    n = len(values)
    order = sorted(range(n), key=lambda idx: (values[idx], idx))
    ranks = [0.0] * n
    tied_elements = 0
    pos = 0
    while pos < n:
        end = pos + 1
        val = values[order[pos]]
        while end < n and values[order[end]] == val:
            end += 1
        group_size = end - pos
        midrank = 0.5 * (pos + 1 + end)
        for cursor in range(pos, end):
            ranks[order[cursor]] = midrank
        if group_size > 1:
            tied_elements += group_size
        pos = end
    return ranks, tied_elements


def spearman_rank_correlation(
    xs: Sequence[float],
    ys: Sequence[float],
) -> tuple[float | None, int, int]:
    """Compute tie-aware Spearman rank correlation and tie counts."""
    if len(xs) != len(ys):
        raise ValueError("spearman_rank_correlation requires equal-length inputs")
    n = len(xs)
    if n < 2:
        return None, 0, 0
    rx, ties_x = average_ranks_with_ties(xs)
    ry, ties_y = average_ranks_with_ties(ys)
    mean_x = sum(rx) / n
    mean_y = sum(ry) / n
    numerator = sum((a - mean_x) * (b - mean_y) for a, b in zip(rx, ry, strict=True))
    denom_x = sum((a - mean_x) ** 2 for a in rx)
    denom_y = sum((b - mean_y) ** 2 for b in ry)
    if denom_x == 0.0 or denom_y == 0.0:
        return None, ties_x, ties_y
    rho = numerator / math.sqrt(denom_x * denom_y)
    return max(-1.0, min(1.0, rho)), ties_x, ties_y


def _relative_diff(reference: float, candidate: float, rel_floor: float) -> float:
    if candidate == reference:
        return 0.0
    return abs(candidate - reference) / max(abs(reference), rel_floor)


def _sign(value: float) -> int:
    if value > 0.0:
        return 1
    if value < 0.0:
        return -1
    return 0


def _compute_metric_summaries(
    ordered_ids: Sequence[str],
    ref_map: Mapping[str, BackendSummaryRow],
    cand_map: Mapping[str, BackendSummaryRow],
    thresholds: ParityThresholds,
) -> dict[MetricField, MetricParitySummary]:
    summaries: dict[MetricField, MetricParitySummary] = {}
    rel_floor = thresholds["rel_floor"]
    for field in METRIC_FIELDS:
        max_abs = -1.0
        max_abs_fid = ordered_ids[0]
        max_rel = -1.0
        max_rel_fid = ordered_ids[0]
        for fid in ordered_ids:
            ref_val = ref_map[fid][field]
            cand_val = cand_map[fid][field]
            abs_d = abs(cand_val - ref_val)
            rel_d = _relative_diff(ref_val, cand_val, rel_floor)
            if abs_d > max_abs:
                max_abs = abs_d
                max_abs_fid = fid
            if rel_d > max_rel:
                max_rel = rel_d
                max_rel_fid = fid
        abs_tol = thresholds["abs_tol"][field]
        rel_tol = thresholds["rel_tol"][field]
        abs_ok = max_abs <= abs_tol
        rel_ok = max_rel <= rel_tol
        summaries[field] = {
            "metric": field,
            "max_abs_diff": max_abs,
            "max_abs_feature": max_abs_fid,
            "max_rel_diff": max_rel,
            "max_rel_feature": max_rel_fid,
            "abs_tol": abs_tol,
            "rel_tol": rel_tol,
            "abs_within_tol": abs_ok,
            "rel_within_tol": rel_ok,
            "passed": abs_ok and rel_ok,
        }
    return summaries


def _compute_global_moderation_audit(
    ordered_ids: Sequence[str],
    ref_map: Mapping[str, BackendSummaryRow],
    cand_map: Mapping[str, BackendSummaryRow],
    thresholds: ParityThresholds,
) -> GlobalModerationAudit:
    rel_floor = thresholds["rel_floor"]
    max_ratio_abs = -1.0
    max_ratio_abs_fid = ordered_ids[0]
    max_ratio_rel = -1.0
    max_ratio_rel_fid = ordered_ids[0]
    ref_ratios: list[float] = []
    cand_ratios: list[float] = []
    ref_dfs: list[float] = []
    cand_dfs: list[float] = []
    df_max_abs = 0.0
    df_max_rel = 0.0

    for fid in ordered_ids:
        ref_row = ref_map[fid]
        cand_row = cand_map[fid]
        ref_ratio = ref_row["moderated_se"] / ref_row["ordinary_se"]
        cand_ratio = cand_row["moderated_se"] / cand_row["ordinary_se"]
        ref_ratios.append(ref_ratio)
        cand_ratios.append(cand_ratio)
        ratio_abs = abs(cand_ratio - ref_ratio)
        ratio_rel = _relative_diff(ref_ratio, cand_ratio, rel_floor)
        if ratio_abs > max_ratio_abs:
            max_ratio_abs = ratio_abs
            max_ratio_abs_fid = fid
        if ratio_rel > max_ratio_rel:
            max_ratio_rel = ratio_rel
            max_ratio_rel_fid = fid
        ref_df = ref_row["df_total"]
        cand_df = cand_row["df_total"]
        ref_dfs.append(ref_df)
        cand_dfs.append(cand_df)
        df_max_abs = max(df_max_abs, abs(cand_df - ref_df))
        df_max_rel = max(df_max_rel, _relative_diff(ref_df, cand_df, rel_floor))

    ratio_ok = (
        max_ratio_abs <= thresholds["max_moderation_ratio_abs_diff"]
        and max_ratio_rel <= thresholds["max_moderation_ratio_rel_diff"]
    )
    df_ok = (
        df_max_abs <= thresholds["abs_tol"]["df_total"]
        and df_max_rel <= thresholds["rel_tol"]["df_total"]
    )
    return {
        "max_ratio_abs_diff": max_ratio_abs,
        "max_ratio_abs_feature": max_ratio_abs_fid,
        "max_ratio_rel_diff": max_ratio_rel,
        "max_ratio_rel_feature": max_ratio_rel_fid,
        "ref_mean_shrinkage_ratio": sum(ref_ratios) / len(ref_ratios),
        "cand_mean_shrinkage_ratio": sum(cand_ratios) / len(cand_ratios),
        "ref_df_total_min": min(ref_dfs),
        "ref_df_total_max": max(ref_dfs),
        "cand_df_total_min": min(cand_dfs),
        "cand_df_total_max": max(cand_dfs),
        "df_total_max_abs_diff": df_max_abs,
        "df_total_max_rel_diff": df_max_rel,
        "ratio_within_tol": ratio_ok,
        "df_total_within_tol": df_ok,
        "passed": ratio_ok and df_ok,
    }


def _compute_rank_and_sign_concordance(
    ordered_ids: Sequence[str],
    ref_map: Mapping[str, BackendSummaryRow],
    cand_map: Mapping[str, BackendSummaryRow],
    thresholds: ParityThresholds,
) -> RankAndSignConcordance:
    ref_p = [ref_map[fid]["p_value"] for fid in ordered_ids]
    cand_p = [cand_map[fid]["p_value"] for fid in ordered_ids]
    ref_eff = [ref_map[fid]["effect"] for fid in ordered_ids]
    cand_eff = [cand_map[fid]["effect"] for fid in ordered_ids]

    rho_p, p_ties_ref, p_ties_cand = spearman_rank_correlation(ref_p, cand_p)
    rho_eff, e_ties_ref, e_ties_cand = spearman_rank_correlation(ref_eff, cand_eff)

    mismatch_features = [
        fid
        for fid, ref_val, cand_val in zip(ordered_ids, ref_eff, cand_eff, strict=True)
        if _sign(ref_val) != _sign(cand_val)
    ]
    n = len(ordered_ids)
    sign_fraction = (n - len(mismatch_features)) / n

    sp_p_ok = rho_p is not None and rho_p >= thresholds["min_spearman_p_value"]
    sp_e_ok = rho_eff is not None and rho_eff >= thresholds["min_spearman_effect"]
    sign_ok = sign_fraction >= thresholds["min_sign_concordance"]

    return {
        "spearman_p_value": rho_p,
        "spearman_effect": rho_eff,
        "p_value_tied_elements_reference": p_ties_ref,
        "p_value_tied_elements_candidate": p_ties_cand,
        "effect_tied_elements_reference": e_ties_ref,
        "effect_tied_elements_candidate": e_ties_cand,
        "sign_concordance_fraction": sign_fraction,
        "sign_mismatch_count": len(mismatch_features),
        "sign_mismatch_features": mismatch_features,
        "spearman_p_passed": sp_p_ok,
        "spearman_effect_passed": sp_e_ok,
        "sign_concordance_passed": sign_ok,
        "passed": sp_p_ok and sp_e_ok and sign_ok,
    }


def _compute_bh_concordance(
    ordered_ids: Sequence[str],
    ref_map: Mapping[str, BackendSummaryRow],
    cand_map: Mapping[str, BackendSummaryRow],
    thresholds: ParityThresholds,
) -> BHConcordanceAudit:
    alpha = thresholds["alpha"]
    ref_p = [ref_map[fid]["p_value"] for fid in ordered_ids]
    cand_p = [cand_map[fid]["p_value"] for fid in ordered_ids]
    ref_q_expected = benjamini_hochberg(ref_p)
    cand_q_expected = benjamini_hochberg(cand_p)

    ref_bh_diff = max(
        abs(ref_map[fid]["q_bh"] - expected_q)
        for fid, expected_q in zip(ordered_ids, ref_q_expected, strict=True)
    )
    cand_bh_diff = max(
        abs(cand_map[fid]["q_bh"] - expected_q)
        for fid, expected_q in zip(ordered_ids, cand_q_expected, strict=True)
    )
    bh_tol = thresholds["max_bh_internal_abs_diff"]
    ref_bh_ok = ref_bh_diff <= bh_tol
    cand_bh_ok = cand_bh_diff <= bh_tol

    ref_sig = {fid for fid in ordered_ids if ref_map[fid]["q_bh"] <= alpha}
    cand_sig = {fid for fid in ordered_ids if cand_map[fid]["q_bh"] <= alpha}
    intersection = ref_sig & cand_sig
    union = ref_sig | cand_sig
    gained = sorted(cand_sig - ref_sig)
    lost = sorted(ref_sig - cand_sig)
    mismatch_count = len(gained) + len(lost)
    jaccard = 1.0 if not union else len(intersection) / len(union)

    ref_recomputed_sig = {
        fid
        for fid, expected_q in zip(ordered_ids, ref_q_expected, strict=True)
        if expected_q <= alpha
    }
    cand_recomputed_sig = {
        fid
        for fid, expected_q in zip(ordered_ids, cand_q_expected, strict=True)
        if expected_q <= alpha
    }
    recomputed_intersection = ref_recomputed_sig & cand_recomputed_sig
    recomputed_union = ref_recomputed_sig | cand_recomputed_sig
    recomputed_gained = sorted(cand_recomputed_sig - ref_recomputed_sig)
    recomputed_lost = sorted(ref_recomputed_sig - cand_recomputed_sig)
    recomputed_mismatch_count = len(recomputed_gained) + len(recomputed_lost)
    recomputed_jaccard = (
        1.0 if not recomputed_union else len(recomputed_intersection) / len(recomputed_union)
    )

    ref_classification_mismatches = sorted(ref_sig ^ ref_recomputed_sig)
    cand_classification_mismatches = sorted(cand_sig ^ cand_recomputed_sig)
    classification_consistent = (
        not ref_classification_mismatches and not cand_classification_mismatches
    )

    exported_sig_ok = (
        jaccard >= thresholds["min_bh_jaccard"]
        and mismatch_count <= thresholds["max_bh_mismatch_count"]
    )
    recomputed_sig_ok = (
        recomputed_jaccard >= thresholds["min_bh_jaccard"]
        and recomputed_mismatch_count <= thresholds["max_bh_mismatch_count"]
    )
    sig_ok = exported_sig_ok and recomputed_sig_ok and classification_consistent
    return {
        "alpha": alpha,
        "family_size": len(ordered_ids),
        "reference_significant_count": len(ref_sig),
        "candidate_significant_count": len(cand_sig),
        "intersection_count": len(intersection),
        "union_count": len(union),
        "mismatch_count": mismatch_count,
        "jaccard": jaccard,
        "gained_in_candidate": gained,
        "lost_in_candidate": lost,
        "recomputed_reference_significant_count": len(ref_recomputed_sig),
        "recomputed_candidate_significant_count": len(cand_recomputed_sig),
        "recomputed_intersection_count": len(recomputed_intersection),
        "recomputed_union_count": len(recomputed_union),
        "recomputed_mismatch_count": recomputed_mismatch_count,
        "recomputed_jaccard": recomputed_jaccard,
        "recomputed_gained_in_candidate": recomputed_gained,
        "recomputed_lost_in_candidate": recomputed_lost,
        "reference_exported_vs_recomputed_mismatch_features": ref_classification_mismatches,
        "candidate_exported_vs_recomputed_mismatch_features": cand_classification_mismatches,
        "reference_global_bh_max_abs_diff": ref_bh_diff,
        "candidate_global_bh_max_abs_diff": cand_bh_diff,
        "reference_global_bh_consistent": ref_bh_ok,
        "candidate_global_bh_consistent": cand_bh_ok,
        "exported_significance_concordance_passed": exported_sig_ok,
        "recomputed_significance_concordance_passed": recomputed_sig_ok,
        "exported_vs_recomputed_classification_consistent": classification_consistent,
        "significance_concordance_passed": sig_ok,
        "global_bh_consistency_passed": ref_bh_ok and cand_bh_ok,
    }


def audit_backend_parity(
    reference_rows: Sequence[Mapping[str, object]],
    candidate_rows: Sequence[Mapping[str, object]],
    *,
    reference_metadata: Mapping[str, object],
    candidate_metadata: Mapping[str, object],
    thresholds: ParityThresholds | None = None,
) -> ParityAuditResult:
    """Run fail-closed T07.04 parity, global moderation, and BH concordance audit."""
    ref_meta = validate_backend_metadata(reference_metadata, expected_role="reference")
    cand_meta = validate_backend_metadata(candidate_metadata, expected_role="candidate")
    if ref_meta["protocol_sha256"] != cand_meta["protocol_sha256"]:
        raise ValueError("reference and candidate protocol_sha256 digests must match")
    if ref_meta["matrix_sha256"] != cand_meta["matrix_sha256"]:
        raise ValueError("reference and candidate matrix_sha256 digests must match")

    checked_thresholds = validate_thresholds(
        default_thresholds() if thresholds is None else thresholds
    )
    ref_table = validate_summary_table(reference_rows, table_label="reference")
    cand_table = validate_summary_table(candidate_rows, table_label="candidate")

    ref_ids = set(ref_table["by_feature"])
    cand_ids = set(cand_table["by_feature"])
    missing_in_candidate = sorted(ref_ids - cand_ids)
    extra_in_candidate = sorted(cand_ids - ref_ids)
    shared_count = len(ref_ids & cand_ids)
    universe_exact = not missing_in_candidate and not extra_in_candidate
    order_identical = ref_table["feature_order"] == cand_table["feature_order"]

    universe_audit: UniverseAudit = {
        "reference_feature_count": len(ref_ids),
        "candidate_feature_count": len(cand_ids),
        "shared_feature_count": shared_count,
        "universe_exact_match": universe_exact,
        "row_order_identical": order_identical,
        "missing_in_candidate": missing_in_candidate,
        "extra_in_candidate": extra_in_candidate,
    }

    if not universe_exact:
        reasons: list[str] = []
        if missing_in_candidate:
            reasons.append(
                f"feature universe mismatch: {len(missing_in_candidate)} reference feature(s) "
                "missing in candidate"
            )
        if extra_in_candidate:
            reasons.append(
                f"feature universe mismatch: {len(extra_in_candidate)} extra feature(s) "
                "present in candidate"
            )
        return {
            "schema_version": SCHEMA_VERSION,
            "work_package": WORK_PACKAGE_ID,
            "track": TRACK_ID,
            "scope": SCOPE_NOTICE,
            "promotes_t07_results": False,
            "admits_real_cohorts": False,
            "disposition": "held_universe_mismatch",
            "candidate_admitted": False,
            "fallback_to_candidate_permitted": False,
            "active_backend_recommendation": "retain_reference_backend_only",
            "blocking_reasons": reasons,
            "reference_metadata": ref_meta,
            "candidate_metadata": cand_meta,
            "reference_table_sha256": ref_table["table_sha256"],
            "candidate_table_sha256": cand_table["table_sha256"],
            "thresholds": checked_thresholds,
            "universe_audit": universe_audit,
            "metric_summaries": None,
            "global_moderation_audit": None,
            "rank_and_sign_concordance": None,
            "bh_concordance": None,
        }

    ordered_ids = sorted(ref_ids)
    metric_summaries = _compute_metric_summaries(
        ordered_ids,
        ref_table["by_feature"],
        cand_table["by_feature"],
        checked_thresholds,
    )
    moderation_audit = _compute_global_moderation_audit(
        ordered_ids,
        ref_table["by_feature"],
        cand_table["by_feature"],
        checked_thresholds,
    )
    rank_sign = _compute_rank_and_sign_concordance(
        ordered_ids,
        ref_table["by_feature"],
        cand_table["by_feature"],
        checked_thresholds,
    )
    bh_audit = _compute_bh_concordance(
        ordered_ids,
        ref_table["by_feature"],
        cand_table["by_feature"],
        checked_thresholds,
    )

    tolerance_reasons: list[str] = []
    for field in METRIC_FIELDS:
        item = metric_summaries[field]
        if not item["passed"]:
            tolerance_reasons.append(
                f"{field} exceeded tolerance (max_abs={item['max_abs_diff']:.3e}, "
                f"max_rel={item['max_rel_diff']:.3e})"
            )
    if not moderation_audit["passed"]:
        tolerance_reasons.append(
            "global moderation parity failed "
            f"(ratio_abs={moderation_audit['max_ratio_abs_diff']:.3e}, "
            f"df_abs={moderation_audit['df_total_max_abs_diff']:.3e})"
        )
    if not bh_audit["global_bh_consistency_passed"]:
        tolerance_reasons.append(
            "full-family global BH consistency failed "
            f"(ref_diff={bh_audit['reference_global_bh_max_abs_diff']:.3e}, "
            f"cand_diff={bh_audit['candidate_global_bh_max_abs_diff']:.3e})"
        )
    if not rank_sign["spearman_p_passed"]:
        tolerance_reasons.append(
            f"p_value Spearman rank concordance failed (rho={rank_sign['spearman_p_value']})"
        )
    if not rank_sign["spearman_effect_passed"]:
        tolerance_reasons.append(
            f"effect Spearman rank concordance failed (rho={rank_sign['spearman_effect']})"
        )
    if not rank_sign["sign_concordance_passed"]:
        tolerance_reasons.append(
            "effect sign concordance failed "
            f"(fraction={rank_sign['sign_concordance_fraction']:.6f}, "
            f"mismatches={rank_sign['sign_mismatch_count']})"
        )

    fdr_reasons: list[str] = []
    if not bh_audit["exported_significance_concordance_passed"]:
        fdr_reasons.append(
            "BH significance-set boundary discordance at "
            f"alpha={bh_audit['alpha']} (exported jaccard={bh_audit['jaccard']:.6f}, "
            f"mismatches={bh_audit['mismatch_count']})"
        )
    if not bh_audit["recomputed_significance_concordance_passed"]:
        fdr_reasons.append(
            "BH recomputed significance-set boundary discordance at "
            f"alpha={bh_audit['alpha']} "
            f"(recomputed jaccard={bh_audit['recomputed_jaccard']:.6f}, "
            f"mismatches={bh_audit['recomputed_mismatch_count']})"
        )
    if not bh_audit["exported_vs_recomputed_classification_consistent"]:
        ref_flips = len(bh_audit["reference_exported_vs_recomputed_mismatch_features"])
        cand_flips = len(bh_audit["candidate_exported_vs_recomputed_mismatch_features"])
        fdr_reasons.append(
            "BH exported-versus-recomputed significance classification discordance at "
            f"alpha={bh_audit['alpha']} (ref_flips={ref_flips}, cand_flips={cand_flips})"
        )

    blocking_reasons = [*tolerance_reasons, *fdr_reasons]
    disposition: ParityDisposition
    if tolerance_reasons:
        disposition = "held_tolerance_exceeded"
        candidate_admitted = False
        recommendation = "retain_reference_backend_only"
    elif fdr_reasons:
        disposition = "held_fdr_boundary_discordance"
        candidate_admitted = False
        recommendation = "retain_reference_backend_only"
    else:
        disposition = "parity_qualified"
        candidate_admitted = True
        recommendation = "parity_qualified_for_offline_synthetic_comparison_only"

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "track": TRACK_ID,
        "scope": SCOPE_NOTICE,
        "promotes_t07_results": False,
        "admits_real_cohorts": False,
        "disposition": disposition,
        "candidate_admitted": candidate_admitted,
        "fallback_to_candidate_permitted": False,
        "active_backend_recommendation": recommendation,
        "blocking_reasons": blocking_reasons,
        "reference_metadata": ref_meta,
        "candidate_metadata": cand_meta,
        "reference_table_sha256": ref_table["table_sha256"],
        "candidate_table_sha256": cand_table["table_sha256"],
        "thresholds": checked_thresholds,
        "universe_audit": universe_audit,
        "metric_summaries": metric_summaries,
        "global_moderation_audit": moderation_audit,
        "rank_and_sign_concordance": rank_sign,
        "bh_concordance": bh_audit,
    }


def _two_sided_normal_p(z_score: float) -> float:
    return min(1.0, max(1e-300, math.erfc(abs(z_score) / math.sqrt(2.0))))


def _build_synthetic_reference_table(
    rng: random.Random,
    *,
    n_features: int = 40,
    include_boundary_probe: bool = False,
) -> list[BackendSummaryRow]:
    df_residual = 18.0
    df_prior = 4.5
    df_total = df_residual + df_prior
    s0_sq = 0.04

    raw_rows: list[_RawSyntheticRow] = []
    for idx in range(n_features):
        feature_id = f"cg_syn_{idx:04d}"
        ordinary_se = 0.14 + 0.12 * rng.random()
        s2_post = (df_residual * (ordinary_se**2) + df_prior * s0_sq) / df_total
        moderated_se = math.sqrt(s2_post)
        if idx < 8:
            sign = 1.0 if idx % 2 == 0 else -1.0
            effect = sign * (0.65 + 0.35 * rng.random())
        elif idx == 8 and include_boundary_probe:
            effect = 0.45
        else:
            effect = rng.uniform(-0.18, 0.18)
        p_val = _two_sided_normal_p(effect / moderated_se)
        if idx == 8 and include_boundary_probe:
            p_val = 0.0499997 * 9.0 / n_features
        elif idx >= 9 and include_boundary_probe:
            p_val = max(p_val, 0.12)
        raw_rows.append(
            {
                "feature_id": feature_id,
                "effect": effect,
                "ordinary_se": ordinary_se,
                "moderated_se": moderated_se,
                "df_total": df_total,
                "p_value": p_val,
            }
        )

    # Inject one explicit tie pair among null features to exercise tie-aware Spearman.
    if n_features >= 12:
        raw_rows[11]["effect"] = raw_rows[10]["effect"]
        raw_rows[11]["ordinary_se"] = raw_rows[10]["ordinary_se"]
        raw_rows[11]["moderated_se"] = raw_rows[10]["moderated_se"]
        raw_rows[11]["p_value"] = raw_rows[10]["p_value"]

    p_vals = [item["p_value"] for item in raw_rows]
    q_vals = benjamini_hochberg(p_vals)
    rows: list[BackendSummaryRow] = []
    for item, q_val in zip(raw_rows, q_vals, strict=True):
        rows.append(
            {
                "feature_id": item["feature_id"],
                "effect": item["effect"],
                "ordinary_se": item["ordinary_se"],
                "moderated_se": item["moderated_se"],
                "df_total": item["df_total"],
                "p_value": item["p_value"],
                "q_bh": q_val,
            }
        )
    return rows


def _scenario_metadata(
    scenario: ScenarioName,
    seed: int,
) -> tuple[BackendMetadata, BackendMetadata]:
    protocol_sha = hashlib.sha256(f"t07.04-protocol:{scenario}:{seed}".encode()).hexdigest()
    matrix_sha = hashlib.sha256(f"t07.04-matrix:{scenario}:{seed}".encode()).hexdigest()
    ref_meta: BackendMetadata = {
        "backend_id": "reference_r_limma_3_66_0_synthetic",
        "backend_role": "reference",
        "protocol_sha256": protocol_sha,
        "matrix_sha256": matrix_sha,
        "blinded_comparison": True,
    }
    cand_meta: BackendMetadata = {
        "backend_id": "candidate_rust_limma_core_synthetic",
        "backend_role": "candidate",
        "protocol_sha256": protocol_sha,
        "matrix_sha256": matrix_sha,
        "blinded_comparison": True,
    }
    return ref_meta, cand_meta


def _clone_with_bh(rows: Sequence[BackendSummaryRow]) -> list[BackendSummaryRow]:
    q_vals = benjamini_hochberg([row["p_value"] for row in rows])
    return [
        {
            "feature_id": row["feature_id"],
            "effect": row["effect"],
            "ordinary_se": row["ordinary_se"],
            "moderated_se": row["moderated_se"],
            "df_total": row["df_total"],
            "p_value": row["p_value"],
            "q_bh": q_val,
        }
        for row, q_val in zip(rows, q_vals, strict=True)
    ]


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuite:
    """Execute four deterministic T07.04 synthetic parity qualification scenarios."""
    rng = random.Random(seed)
    thresholds = default_thresholds()

    # 1. Qualified cross-backend parity (tiny FP64 noise, ties preserved).
    s1_name: ScenarioName = "qualified_cross_backend_parity"
    s1_ref = _build_synthetic_reference_table(rng, n_features=40)
    s1_cand_raw: list[BackendSummaryRow] = []
    for row in s1_ref:
        eps = rng.uniform(-5e-11, 5e-11)
        s1_cand_raw.append(
            {
                "feature_id": row["feature_id"],
                "effect": row["effect"] * (1.0 + eps),
                "ordinary_se": row["ordinary_se"] * (1.0 + eps),
                "moderated_se": row["moderated_se"] * (1.0 + eps),
                "df_total": row["df_total"],
                "p_value": min(1.0, max(0.0, row["p_value"] * (1.0 + eps))),
                "q_bh": row["q_bh"],
            }
        )
    s1_cand = _clone_with_bh(s1_cand_raw)
    s1_ref_meta, s1_cand_meta = _scenario_metadata(s1_name, seed)
    s1_audit = audit_backend_parity(
        s1_ref,
        s1_cand,
        reference_metadata=s1_ref_meta,
        candidate_metadata=s1_cand_meta,
        thresholds=thresholds,
    )

    # 2. Tolerance exceeded via chunk-drifted empirical-Bayes moderation.
    s2_name: ScenarioName = "tolerance_exceeded_moderation_drift_blocked"
    s2_ref = _build_synthetic_reference_table(rng, n_features=40)
    s2_cand_raw: list[BackendSummaryRow] = []
    for idx, row in enumerate(s2_ref):
        if idx >= 20:
            mod_se = row["moderated_se"] * 1.04
            df_tot = row["df_total"] - 2.0
            p_val = _two_sided_normal_p(row["effect"] / mod_se)
        else:
            mod_se = row["moderated_se"]
            df_tot = row["df_total"]
            p_val = row["p_value"]
        s2_cand_raw.append(
            {
                "feature_id": row["feature_id"],
                "effect": row["effect"],
                "ordinary_se": row["ordinary_se"],
                "moderated_se": mod_se,
                "df_total": df_tot,
                "p_value": p_val,
                "q_bh": row["q_bh"],
            }
        )
    s2_cand = _clone_with_bh(s2_cand_raw)
    s2_ref_meta, s2_cand_meta = _scenario_metadata(s2_name, seed)
    s2_audit = audit_backend_parity(
        s2_ref,
        s2_cand,
        reference_metadata=s2_ref_meta,
        candidate_metadata=s2_cand_meta,
        thresholds=thresholds,
    )

    # 3. Within numerical tolerances, but BH boundary flips at alpha=0.05.
    s3_name: ScenarioName = "fdr_boundary_discordance_blocked"
    s3_ref = _build_synthetic_reference_table(rng, n_features=40, include_boundary_probe=True)
    s3_cand_raw: list[BackendSummaryRow] = []
    for idx, row in enumerate(s3_ref):
        p_val = row["p_value"] + (1.35e-7 if idx == 8 else 0.0)
        s3_cand_raw.append(
            {
                "feature_id": row["feature_id"],
                "effect": row["effect"],
                "ordinary_se": row["ordinary_se"],
                "moderated_se": row["moderated_se"],
                "df_total": row["df_total"],
                "p_value": p_val,
                "q_bh": row["q_bh"],
            }
        )
    s3_cand = _clone_with_bh(s3_cand_raw)
    s3_ref_meta, s3_cand_meta = _scenario_metadata(s3_name, seed)
    s3_audit = audit_backend_parity(
        s3_ref,
        s3_cand,
        reference_metadata=s3_ref_meta,
        candidate_metadata=s3_cand_meta,
        thresholds=thresholds,
    )

    # 4. Feature universe mismatch (same row count, one dropped and one extra ID).
    s4_name: ScenarioName = "feature_universe_mismatch_blocked"
    s4_ref = _build_synthetic_reference_table(rng, n_features=40)
    s4_cand: list[BackendSummaryRow] = list(s4_ref[:-1])
    extra_row: BackendSummaryRow = {
        "feature_id": "cg_syn_extra_0001",
        "effect": s4_ref[-1]["effect"],
        "ordinary_se": s4_ref[-1]["ordinary_se"],
        "moderated_se": s4_ref[-1]["moderated_se"],
        "df_total": s4_ref[-1]["df_total"],
        "p_value": s4_ref[-1]["p_value"],
        "q_bh": s4_ref[-1]["q_bh"],
    }
    s4_cand.append(extra_row)
    s4_ref_meta, s4_cand_meta = _scenario_metadata(s4_name, seed)
    s4_audit = audit_backend_parity(
        s4_ref,
        s4_cand,
        reference_metadata=s4_ref_meta,
        candidate_metadata=s4_cand_meta,
        thresholds=thresholds,
    )

    specs: list[tuple[ScenarioName, str, ParityDisposition, ParityAuditResult]] = [
        (
            s1_name,
            "FP64 cross-backend parity within tolerances with tied ranks and identical BH calls.",
            "parity_qualified",
            s1_audit,
        ),
        (
            s2_name,
            "Chunk-drifted moderation inflating moderated_se and shifting df_total beyond limits.",
            "held_tolerance_exceeded",
            s2_audit,
        ),
        (
            s3_name,
            "Numerical differences inside tolerances causing a BH significance flip at alpha=0.05.",
            "held_fdr_boundary_discordance",
            s3_audit,
        ),
        (
            s4_name,
            "Same-size candidate table missing one reference feature and adding one unexpected ID.",
            "held_universe_mismatch",
            s4_audit,
        ),
    ]

    scenarios: dict[ScenarioName, ScenarioQualificationRecord] = {}
    all_passed = True
    for name, desc, expected, audit in specs:
        passed = (
            audit["disposition"] == expected
            and audit["fallback_to_candidate_permitted"] is False
            and audit["promotes_t07_results"] is False
            and audit["admits_real_cohorts"] is False
            and audit["candidate_admitted"] is (expected == "parity_qualified")
        )
        all_passed = all_passed and passed
        scenarios[name] = {
            "scenario": name,
            "description": desc,
            "expected_disposition": expected,
            "observed_disposition": audit["disposition"],
            "check_passed": passed,
            "audit": audit,
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "track": TRACK_ID,
        "milestones": ["T07.selected_backend", "T00.strict_code"],
        "scope": SCOPE_NOTICE,
        "promotes_t07_results": False,
        "admits_real_cohorts": False,
        "seed": seed,
        "all_checks_passed": all_passed,
        "scenarios": scenarios,
    }


def build_method_spec() -> MethodSpec:
    """Build machine-readable method specification for the T07.04 parity audit."""
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "track": TRACK_ID,
        "milestones": ["T07.selected_backend", "T00.strict_code"],
        "scope": SCOPE_NOTICE,
        "promotes_t07_results": False,
        "admits_real_cohorts": False,
        "required_summary_columns": ["feature_id", *METRIC_FIELDS],
        "dispositions": [
            "parity_qualified",
            "held_tolerance_exceeded",
            "held_fdr_boundary_discordance",
            "held_universe_mismatch",
        ],
        "default_thresholds": default_thresholds(),
        "validation_invariants": {
            "feature_universe": (
                "Identical unique feature_id sets required; mismatched universes fail closed "
                "as held_universe_mismatch with zero silent feature dropping."
            ),
            "numeric_hygiene": (
                "Finite real numbers only (booleans, NaN, and Inf rejected); strict positive "
                "ordinary_se, moderated_se, and df_total; probabilities p_value and q_bh in [0, 1]."
            ),
            "blinded_provenance": (
                "Both backends must declare blinded_comparison=True and matching "
                "protocol_sha256 and matrix_sha256 digests."
            ),
            "no_hidden_fallback": (
                "fallback_to_candidate_permitted is always False; any held disposition "
                "retains the reference backend only."
            ),
        },
        "statistical_methods": {
            "per_metric_diffs": (
                "Exact max_abs_diff and floor-stabilized max_rel_diff across all six summary "
                "columns (effect, ordinary_se, moderated_se, df_total, p_value, q_bh)."
            ),
            "global_moderation": (
                "Pairwise shrinkage ratio moderated_se/ordinary_se parity and df_total parity "
                "detecting per-chunk moderation drift."
            ),
            "rank_and_sign": (
                "Tie-aware midrank Spearman rank correlation across p_value and effect vectors "
                "plus exact effect sign-concordance fraction."
            ),
            "bh_concordance": (
                "Full-family Benjamini-Hochberg recomputation check, exported and "
                "recomputed significance-set Jaccard index and symmetric-difference "
                "mismatch count at prespecified alpha, plus per-backend exported-versus-"
                "recomputed classification agreement at alpha."
            ),
        },
    }


def _fmt_float(value: float | None, fmt: str = ".3e") -> str:
    return "null" if value is None else format(value, fmt)


def render_readme(suite: QualificationSuite) -> str:
    """Render an MD013-compliant (<= 80 chars) qualification summary README."""
    lines = [
        "# T07.04 Blinded Cross-Backend Summary Parity Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies the",
        "fail-closed T07.04 cross-backend summary parity, global empirical-Bayes",
        "moderation, tie-aware Spearman rank, effect sign concordance, and",
        "full-family Benjamini-Hochberg significance concordance audit for",
        "`T07.selected_backend` and `T00.strict_code`.",
        "",
        "## Qualification summary",
        "",
        f"- Work package: `{suite['work_package']}`.",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Promotes T07 results: {suite['promotes_t07_results']}.",
        f"- Admits real cohorts: {suite['admits_real_cohorts']}.",
        "",
    ]
    for name, item in suite["scenarios"].items():
        audit = item["audit"]
        metrics = audit["metric_summaries"]
        bh = audit["bh_concordance"]
        rank_sign = audit["rank_and_sign_concordance"]
        q_abs = None if metrics is None else metrics["q_bh"]["max_abs_diff"]
        mod_abs = (
            None
            if audit["global_moderation_audit"] is None
            else audit["global_moderation_audit"]["max_ratio_abs_diff"]
        )
        sp_p = None if rank_sign is None else rank_sign["spearman_p_value"]
        sign_f = None if rank_sign is None else rank_sign["sign_concordance_fraction"]
        jacc = None if bh is None else bh["jaccard"]
        mism = "null" if bh is None else str(bh["mismatch_count"])
        lines.extend(
            [
                f"### {name}",
                "",
                "| Measure | Result |",
                "| --- | --- |",
                f"| Expected | {item['expected_disposition']} |",
                f"| Observed | {item['observed_disposition']} |",
                f"| Candidate admitted | {audit['candidate_admitted']} |",
                f"| Fallback permitted | {audit['fallback_to_candidate_permitted']} |",
                f"| Max q_bh abs diff | {_fmt_float(q_abs)} |",
                f"| Max mod ratio diff | {_fmt_float(mod_abs)} |",
                f"| Spearman p_value | {_fmt_float(sp_p, '.6f')} |",
                f"| Sign concordance | {_fmt_float(sign_f, '.6f')} |",
                f"| BH Jaccard | {_fmt_float(jacc, '.6f')} |",
                f"| BH mismatch count | {mism} |",
                f"| Check passed | {item['check_passed']} |",
                "",
            ]
        )
    lines.extend(
        [
            "## Governance boundary",
            "",
            "Synthetic scenarios qualify audit software logic only. This bundle",
            "does not process clinical cohorts, promote T07 milestones, or admit",
            "a candidate backend for real-cohort execution.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_artifacts(
    out_dir: Path,
    *,
    seed: int = QUALIFICATION_SEED,
) -> ArtifactReceipt:
    """Write deterministic qualification JSON, method-spec JSON, and README."""
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Output path already exists or is a symlink: {out_dir}")

    suite = run_qualification_suite(seed=seed)
    if not suite["all_checks_passed"]:
        raise RuntimeError("One or more T07.04 synthetic qualification checks failed")
    spec = build_method_spec()
    readme = render_readme(suite)

    qual_bytes = (json.dumps(suite, indent=2, allow_nan=False) + "\n").encode("utf-8")
    spec_bytes = (json.dumps(spec, indent=2, allow_nan=False) + "\n").encode("utf-8")
    files: dict[str, bytes] = {
        "t07-backend-parity-qualification.json": qual_bytes,
        "method-spec.json": spec_bytes,
        "README.md": readme.encode("utf-8"),
    }

    out_dir.mkdir(parents=True, exist_ok=False)
    hashes: dict[str, str] = {}
    for filename, content in files.items():
        with (out_dir / filename).open("xb") as stream:
            stream.write(content)
        hashes[filename] = hashlib.sha256(content).hexdigest()

    return {
        "scope": SCOPE_NOTICE,
        "out_dir": str(out_dir),
        "promotes_t07_results": False,
        "admits_real_cohorts": False,
        "all_checks_passed": suite["all_checks_passed"],
        "scenarios_evaluated": list(suite["scenarios"].keys()),
        "artifact_sha256": hashes,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT / OUT_DIR_DEFAULT,
        help="Fresh non-existent directory for deterministic qualification artifacts",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=QUALIFICATION_SEED,
        help="Deterministic random seed for synthetic qualification scenarios",
    )
    args = parser.parse_args(argv)
    out_dir = Path(args.out_dir)
    seed = int(args.seed)
    receipt = write_qualification_artifacts(out_dir, seed=seed)
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
