#!/usr/bin/env python3
"""Offline V01 paired extraction benchmark and successor promotion-gate harness.

Scope: offline_synthetic_qualification_only; promotes_v01_milestones=False;
admits_clinical_deployment=False. Pure Python standard library implementation
covering paired reference-versus-successor validation, exact two-sided McNemar
testing, full-family Benjamini-Hochberg adjustment, and strict safety gating for
V01.extraction_method, V01.model_reference, and V01.model_successor.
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
OUT_DIR_DEFAULT = "research/qualification/v01-extraction-successor-gate-2026-12-15"
SCHEMA_VERSION = 1
QUALIFICATION_SEED = 20261215
DEFAULT_MAX_CRITICAL_RECALL_DROP = 0.02
DEFAULT_MAX_ERROR_INCREASE = 0.01
DEFAULT_BH_ALPHA = 0.05
EXACT_COMB_LIMIT = 500
LOG_TAIL_CUTOFF = -100.0
FLOAT_TOLERANCE = 1e-12

SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; promotes_v01_milestones=False; "
    "admits_clinical_deployment=False"
)

HEX_CHARS: frozenset[str] = frozenset("0123456789abcdefABCDEF")

SeverityTier = Literal["critical_clinical", "standard_clinical", "administrative"]
GoldLabel = Literal["present", "absent", "unannotated"]
PredictionLabel = Literal["present", "absent", "abstained", "error"]
GateDisposition = Literal[
    "admitted_successor_qualified",
    "held_critical_recall_regression",
    "held_error_rate_increase",
    "held_unimproved_or_inconclusive",
]
ScenarioName = Literal[
    "qualified_successor_improvement",
    "critical_recall_regression_blocked",
    "error_rate_increase_blocked",
    "unimproved_or_inconclusive_blocked",
]


class ExtractorMetadata(TypedDict):
    model_id: str
    prompt_sha256: str
    benchmark_sha256: str


class PairedExtractionRow(TypedDict):
    document_id: str
    field_name: str
    severity_tier: SeverityTier
    gold_label: GoldLabel
    ref_pred: PredictionLabel
    succ_pred: PredictionLabel


class ValidatedPairedDataset(TypedDict):
    rows: list[PairedExtractionRow]
    document_ids: list[str]
    field_names: list[str]
    field_severity_tiers: dict[str, SeverityTier]
    reference_metadata: ExtractorMetadata
    successor_metadata: ExtractorMetadata
    dataset_sha256: str


class ArmFieldMetrics(TypedDict):
    tp: int
    fp: int
    fn: int
    tn: int
    abstained: int
    errors: int
    annotated_count: int
    unannotated_count: int
    precision: float | None
    recall: float | None
    f1: float | None
    abstention_rate: float
    error_rate: float


class FieldComparisonResult(TypedDict):
    field_name: str
    severity_tier: SeverityTier
    total_documents: int
    annotated_documents: int
    reference: ArmFieldMetrics
    successor: ArmFieldMetrics
    both_correct: int
    ref_only_correct: int
    succ_only_correct: int
    neither_correct: int
    f1_delta: float | None
    recall_delta: float | None
    error_rate_delta: float
    p_mcnemar: float
    q_bh: float
    bh_significant: bool
    successor_improved_significant: bool


class BHSummary(TypedDict):
    method: Literal["benjamini_hochberg"]
    alpha: float
    family_size: int
    significant_fields: list[str]
    improved_significant_fields: list[str]
    min_p_mcnemar: float
    min_q_bh: float
    p_values_by_field: dict[str, float]
    q_values_by_field: dict[str, float]


class GateThresholds(TypedDict):
    max_critical_recall_drop: float
    max_error_increase: float
    bh_alpha: float


class AllNegativeFieldFPStatus(TypedDict):
    annotated_negative_count: int
    ref_fp: int
    succ_fp: int
    fp_delta: int
    ref_had_fp: bool
    succ_had_fp: bool


class GateEvaluationResult(TypedDict):
    schema_version: int
    scope: str
    promotes_v01_milestones: bool
    admits_clinical_deployment: bool
    disposition: GateDisposition
    blocking_reasons: list[str]
    critical_recall_regressions: list[str]
    document_count: int
    field_count: int
    reference_metadata: ExtractorMetadata
    successor_metadata: ExtractorMetadata
    dataset_sha256: str
    thresholds: GateThresholds
    macro_f1_shared_support_fields: list[str]
    excluded_all_negative_fields: list[str]
    all_negative_fp_summary: dict[str, AllNegativeFieldFPStatus]
    reference_macro_f1: float | None
    successor_macro_f1: float | None
    macro_f1_delta: float | None
    reference_overall_error_rate: float
    successor_overall_error_rate: float
    overall_error_rate_delta: float
    bh_summary: BHSummary
    fields: dict[str, FieldComparisonResult]


class ScenarioQualificationSummary(TypedDict):
    expected_disposition: GateDisposition
    observed_disposition: GateDisposition
    check_passed: bool
    evaluation: GateEvaluationResult


class QualificationSuite(TypedDict):
    schema_version: int
    scope: str
    seed: int
    promotes_v01_milestones: bool
    admits_clinical_deployment: bool
    all_checks_passed: bool
    scenarios: dict[str, ScenarioQualificationSummary]


class MethodSpec(TypedDict):
    schema_version: int
    work_package: str
    milestones: list[str]
    scope: str
    promotes_v01_milestones: bool
    admits_clinical_deployment: bool
    severity_tiers: list[str]
    gold_labels: list[str]
    prediction_labels: list[str]
    dispositions: list[str]
    thresholds: GateThresholds
    statistical_tests: dict[str, str]


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    promotes_v01_milestones: bool
    admits_clinical_deployment: bool
    all_checks_passed: bool
    scenarios_evaluated: list[str]
    artifact_sha256: dict[str, str]


class _PrelimFieldStats(TypedDict):
    reference: ArmFieldMetrics
    successor: ArmFieldMetrics
    both_correct: int
    ref_only_correct: int
    succ_only_correct: int
    neither_correct: int
    p_mcnemar: float


def _require_nonempty_str(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value.strip()


def _require_sha256(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a 64-character hexadecimal SHA-256 string")
    digest = value.strip().lower()
    if len(digest) != 64 or any(ch not in HEX_CHARS for ch in digest):
        raise ValueError(f"{label} must be a 64-character hexadecimal SHA-256 string")
    return digest


def _require_nonnegative_int(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label} must be a non-negative integer")
    return value


def _require_unit_interval(value: object, label: str, *, allow_zero: bool) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{label} must be a finite real number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{label} must be finite")
    lower_ok = result >= 0.0 if allow_zero else result > 0.0
    if not lower_ok or result > 1.0:
        bound = "[0.0, 1.0]" if allow_zero else "(0.0, 1.0]"
        raise ValueError(f"{label} must lie in {bound} (got {result!r})")
    return result


def _validate_severity_tier(value: object) -> SeverityTier:
    if value == "critical_clinical":
        return "critical_clinical"
    if value == "standard_clinical":
        return "standard_clinical"
    if value == "administrative":
        return "administrative"
    raise ValueError(f"Invalid severity_tier: {value!r}")


def _validate_gold_label(value: object) -> GoldLabel:
    if value == "present":
        return "present"
    if value == "absent":
        return "absent"
    if value == "unannotated":
        return "unannotated"
    raise ValueError(f"Invalid gold_label: {value!r}")


def _validate_prediction_label(value: object, label: str) -> PredictionLabel:
    if value == "present":
        return "present"
    if value == "absent":
        return "absent"
    if value == "abstained":
        return "abstained"
    if value == "error":
        return "error"
    raise ValueError(f"Invalid {label}: {value!r}")


def _validate_metadata(metadata: Mapping[str, object], role: str) -> ExtractorMetadata:
    return {
        "model_id": _require_nonempty_str(metadata.get("model_id"), f"{role}.model_id"),
        "prompt_sha256": _require_sha256(metadata.get("prompt_sha256"), f"{role}.prompt_sha256"),
        "benchmark_sha256": _require_sha256(
            metadata.get("benchmark_sha256"), f"{role}.benchmark_sha256"
        ),
    }


def validate_paired_extractions(
    rows: Sequence[Mapping[str, object]],
    reference_metadata: Mapping[str, object],
    successor_metadata: Mapping[str, object],
) -> ValidatedPairedDataset:
    """Fail-closed validation of paired reference-versus-successor extraction rows."""
    ref_meta = _validate_metadata(reference_metadata, "reference_metadata")
    succ_meta = _validate_metadata(successor_metadata, "successor_metadata")
    if ref_meta["benchmark_sha256"] != succ_meta["benchmark_sha256"]:
        raise ValueError("Reference and successor benchmark_sha256 must match")
    if not rows:
        raise ValueError("rows must be non-empty")

    seen_keys: set[tuple[str, str]] = set()
    docs_by_field: dict[str, set[str]] = {}
    tier_by_field: dict[str, SeverityTier] = {}
    validated_rows: list[PairedExtractionRow] = []

    for idx, row in enumerate(rows):
        document_id = _require_nonempty_str(row.get("document_id"), f"rows[{idx}].document_id")
        field_name = _require_nonempty_str(row.get("field_name"), f"rows[{idx}].field_name")
        severity_tier = _validate_severity_tier(row.get("severity_tier"))
        gold_label = _validate_gold_label(row.get("gold_label"))
        ref_pred = _validate_prediction_label(row.get("ref_pred"), f"rows[{idx}].ref_pred")
        succ_pred = _validate_prediction_label(row.get("succ_pred"), f"rows[{idx}].succ_pred")

        key = (document_id, field_name)
        if key in seen_keys:
            raise ValueError(f"Duplicate (document_id, field_name) entry: {key!r}")
        seen_keys.add(key)

        prior_tier = tier_by_field.get(field_name)
        if prior_tier is not None and prior_tier != severity_tier:
            raise ValueError(
                f"Conflicting severity_tier for field {field_name!r}: "
                f"{prior_tier!r} vs {severity_tier!r}"
            )
        tier_by_field[field_name] = severity_tier
        docs_by_field.setdefault(field_name, set()).add(document_id)

        validated_rows.append(
            {
                "document_id": document_id,
                "field_name": field_name,
                "severity_tier": severity_tier,
                "gold_label": gold_label,
                "ref_pred": ref_pred,
                "succ_pred": succ_pred,
            }
        )

    all_docs: set[str] = set()
    for field_docs in docs_by_field.values():
        all_docs.update(field_docs)

    mismatched_fields = sorted(
        field for field, field_docs in docs_by_field.items() if field_docs != all_docs
    )
    if mismatched_fields:
        raise ValueError(f"Mismatched document sets across fields: {mismatched_fields}")

    validated_rows.sort(key=lambda item: (item["field_name"], item["document_id"]))
    canonical_payload = json.dumps(
        {
            "reference_metadata": ref_meta,
            "successor_metadata": succ_meta,
            "rows": validated_rows,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return {
        "rows": validated_rows,
        "document_ids": sorted(all_docs),
        "field_names": sorted(docs_by_field.keys()),
        "field_severity_tiers": {field: tier_by_field[field] for field in sorted(tier_by_field)},
        "reference_metadata": ref_meta,
        "successor_metadata": succ_meta,
        "dataset_sha256": hashlib.sha256(canonical_payload).hexdigest(),
    }


def exact_mcnemar_two_sided_p(n_ref_only: int, n_succ_only: int) -> float:
    """Compute exact two-sided binomial McNemar p-value safely across all counts."""
    ref_count = _require_nonnegative_int(n_ref_only, "n_ref_only")
    succ_count = _require_nonnegative_int(n_succ_only, "n_succ_only")
    total = ref_count + succ_count
    if total == 0:
        return 1.0

    k = min(ref_count, succ_count)
    if total <= EXACT_COMB_LIMIT:
        tail_sum = sum(math.comb(total, idx) for idx in range(k + 1))
        return min(1.0, math.ldexp(float(tail_sum), 1 - total))

    log_total_fact = math.lgamma(total + 1)
    log_two_pow = total * math.log(2.0)

    def _log_pmf(idx: int) -> float:
        return log_total_fact - math.lgamma(idx + 1) - math.lgamma(total - idx + 1) - log_two_pow

    log_max = _log_pmf(k)
    scaled_sum = 0.0
    for idx in range(k, -1, -1):
        diff = _log_pmf(idx) - log_max
        if diff < LOG_TAIL_CUTOFF:
            break
        scaled_sum += math.exp(diff)

    log_p = math.log(2.0) + log_max + math.log(scaled_sum)
    if log_p >= 0.0:
        return 1.0
    return min(1.0, math.exp(log_p))


def benjamini_hochberg_adjust(p_values: Mapping[str, float]) -> dict[str, float]:
    """Compute full-family Benjamini-Hochberg adjusted q-values keyed by field name."""
    if not p_values:
        raise ValueError("p_values must be non-empty")

    ordered: list[tuple[float, str]] = []
    for field_name, raw_p in p_values.items():
        p_val = _require_unit_interval(raw_p, f"p_values[{field_name!r}]", allow_zero=True)
        ordered.append((p_val, field_name))

    ordered.sort(key=lambda item: (item[0], item[1]))
    family_size = len(ordered)
    adjusted: dict[str, float] = {}
    running_min = 1.0
    for rank in range(family_size, 0, -1):
        p_val, field_name = ordered[rank - 1]
        raw_q = p_val * family_size / rank
        running_min = min(running_min, raw_q)
        adjusted[field_name] = min(1.0, max(0.0, running_min))

    return {field: adjusted[field] for field in sorted(adjusted)}


def _compute_arm_metrics(
    field_rows: Sequence[PairedExtractionRow],
    pred_key: Literal["ref_pred", "succ_pred"],
) -> ArmFieldMetrics:
    tp = 0
    fp = 0
    fn = 0
    tn = 0
    abstained = 0
    errors = 0
    annotated = 0
    unannotated = 0

    for row in field_rows:
        gold = row["gold_label"]
        pred = row[pred_key]
        if pred == "abstained":
            abstained += 1
        elif pred == "error":
            errors += 1

        if gold == "unannotated":
            unannotated += 1
            continue

        annotated += 1
        if gold == "present":
            if pred == "present":
                tp += 1
            else:
                fn += 1
        else:
            if pred == "present":
                fp += 1
            elif pred == "absent":
                tn += 1

    total = len(field_rows)
    precision = tp / (tp + fp) if (tp + fp) > 0 else None
    recall = tp / (tp + fn) if (tp + fn) > 0 else None
    f1_denom = 2 * tp + fp + fn
    f1 = (2 * tp) / f1_denom if f1_denom > 0 else None

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "abstained": abstained,
        "errors": errors,
        "annotated_count": annotated,
        "unannotated_count": unannotated,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "abstention_rate": abstained / total,
        "error_rate": errors / total,
    }


def evaluate_successor_gate(
    rows: Sequence[Mapping[str, object]],
    reference_metadata: Mapping[str, object],
    successor_metadata: Mapping[str, object],
    *,
    max_critical_recall_drop: float = DEFAULT_MAX_CRITICAL_RECALL_DROP,
    max_error_increase: float = DEFAULT_MAX_ERROR_INCREASE,
    bh_alpha: float = DEFAULT_BH_ALPHA,
) -> GateEvaluationResult:
    """Evaluate paired extractor performance and enforce strict successor promotion gates."""
    max_drop = _require_unit_interval(
        max_critical_recall_drop, "max_critical_recall_drop", allow_zero=True
    )
    max_err_inc = _require_unit_interval(max_error_increase, "max_error_increase", allow_zero=True)
    alpha = _require_unit_interval(bh_alpha, "bh_alpha", allow_zero=False)

    validated = validate_paired_extractions(rows, reference_metadata, successor_metadata)
    rows_by_field: dict[str, list[PairedExtractionRow]] = {
        field: [] for field in validated["field_names"]
    }
    for row in validated["rows"]:
        rows_by_field[row["field_name"]].append(row)

    prelim_metrics: dict[str, _PrelimFieldStats] = {}
    p_values_by_field: dict[str, float] = {}

    for field in validated["field_names"]:
        field_rows = rows_by_field[field]
        ref_metrics = _compute_arm_metrics(field_rows, "ref_pred")
        succ_metrics = _compute_arm_metrics(field_rows, "succ_pred")

        both_correct = 0
        ref_only = 0
        succ_only = 0
        neither_correct = 0
        for row in field_rows:
            gold = row["gold_label"]
            if gold == "unannotated":
                continue
            ref_ok = row["ref_pred"] == gold
            succ_ok = row["succ_pred"] == gold
            if ref_ok and succ_ok:
                both_correct += 1
            elif ref_ok:
                ref_only += 1
            elif succ_ok:
                succ_only += 1
            else:
                neither_correct += 1

        p_mcnemar = exact_mcnemar_two_sided_p(ref_only, succ_only)
        p_values_by_field[field] = p_mcnemar
        prelim_metrics[field] = {
            "reference": ref_metrics,
            "successor": succ_metrics,
            "both_correct": both_correct,
            "ref_only_correct": ref_only,
            "succ_only_correct": succ_only,
            "neither_correct": neither_correct,
            "p_mcnemar": p_mcnemar,
        }

    q_values_by_field = benjamini_hochberg_adjust(p_values_by_field)

    fields_out: dict[str, FieldComparisonResult] = {}
    significant_fields: list[str] = []
    improved_significant_fields: list[str] = []
    critical_recall_regressions: list[str] = []
    macro_f1_shared_support_fields: list[str] = []
    excluded_all_negative_fields: list[str] = []
    all_negative_fp_summary: dict[str, AllNegativeFieldFPStatus] = {}
    shared_ref_f1: list[float] = []
    shared_succ_f1: list[float] = []

    total_rows = len(validated["rows"])
    total_ref_errors = 0
    total_succ_errors = 0

    for field in validated["field_names"]:
        stats = prelim_metrics[field]
        ref_metrics = stats["reference"]
        succ_metrics = stats["successor"]
        ref_only = stats["ref_only_correct"]
        succ_only = stats["succ_only_correct"]
        p_mcnemar = stats["p_mcnemar"]
        tier = validated["field_severity_tiers"][field]
        q_bh = q_values_by_field[field]
        bh_sig = q_bh <= alpha + FLOAT_TOLERANCE
        improved_sig = bh_sig and succ_only > ref_only

        if bh_sig:
            significant_fields.append(field)
        if improved_sig:
            improved_significant_fields.append(field)

        ref_f1 = ref_metrics["f1"]
        succ_f1 = succ_metrics["f1"]
        positive_gold_count = ref_metrics["tp"] + ref_metrics["fn"]
        if positive_gold_count > 0 and ref_f1 is not None and succ_f1 is not None:
            macro_f1_shared_support_fields.append(field)
            shared_ref_f1.append(ref_f1)
            shared_succ_f1.append(succ_f1)
        else:
            excluded_all_negative_fields.append(field)
            all_negative_fp_summary[field] = {
                "annotated_negative_count": ref_metrics["annotated_count"],
                "ref_fp": ref_metrics["fp"],
                "succ_fp": succ_metrics["fp"],
                "fp_delta": succ_metrics["fp"] - ref_metrics["fp"],
                "ref_had_fp": ref_metrics["fp"] > 0,
                "succ_had_fp": succ_metrics["fp"] > 0,
            }
        f1_delta = succ_f1 - ref_f1 if (ref_f1 is not None and succ_f1 is not None) else None

        ref_recall = ref_metrics["recall"]
        succ_recall = succ_metrics["recall"]
        recall_delta: float | None = None
        if ref_recall is not None and succ_recall is not None:
            recall_delta = succ_recall - ref_recall
        if (
            tier == "critical_clinical"
            and recall_delta is not None
            and (-recall_delta) > max_drop + FLOAT_TOLERANCE
        ):
            critical_recall_regressions.append(field)

        total_ref_errors += ref_metrics["errors"]
        total_succ_errors += succ_metrics["errors"]

        fields_out[field] = {
            "field_name": field,
            "severity_tier": tier,
            "total_documents": len(rows_by_field[field]),
            "annotated_documents": ref_metrics["annotated_count"],
            "reference": ref_metrics,
            "successor": succ_metrics,
            "both_correct": stats["both_correct"],
            "ref_only_correct": ref_only,
            "succ_only_correct": succ_only,
            "neither_correct": stats["neither_correct"],
            "f1_delta": f1_delta,
            "recall_delta": recall_delta,
            "error_rate_delta": succ_metrics["error_rate"] - ref_metrics["error_rate"],
            "p_mcnemar": p_mcnemar,
            "q_bh": q_bh,
            "bh_significant": bh_sig,
            "successor_improved_significant": improved_sig,
        }

    ref_macro_f1: float | None = None
    succ_macro_f1: float | None = None
    macro_f1_delta: float | None = None
    if macro_f1_shared_support_fields:
        ref_macro_f1 = sum(shared_ref_f1) / len(shared_ref_f1)
        succ_macro_f1 = sum(shared_succ_f1) / len(shared_succ_f1)
        macro_f1_delta = succ_macro_f1 - ref_macro_f1

    ref_err_rate = total_ref_errors / total_rows
    succ_err_rate = total_succ_errors / total_rows
    err_rate_delta = succ_err_rate - ref_err_rate

    error_rate_exceeded = err_rate_delta > max_err_inc + FLOAT_TOLERANCE
    unimproved_or_inconclusive = (
        macro_f1_delta is None or macro_f1_delta <= 0.0 or not improved_significant_fields
    )

    blocking_reasons: list[str] = []
    if critical_recall_regressions:
        blocking_reasons.append(
            f"critical_clinical recall drop exceeded {max_drop:.4f} on: "
            f"{', '.join(critical_recall_regressions)}"
        )
    if error_rate_exceeded:
        blocking_reasons.append(
            f"successor overall error rate {succ_err_rate:.4f} exceeded reference "
            f"{ref_err_rate:.4f} + {max_err_inc:.4f}"
        )
    if unimproved_or_inconclusive:
        blocking_reasons.append(
            "macro F1 delta is non-positive or no field achieved BH-confirmed improvement"
        )

    disposition: GateDisposition
    if critical_recall_regressions:
        disposition = "held_critical_recall_regression"
    elif error_rate_exceeded:
        disposition = "held_error_rate_increase"
    elif unimproved_or_inconclusive:
        disposition = "held_unimproved_or_inconclusive"
    else:
        disposition = "admitted_successor_qualified"

    bh_summary: BHSummary = {
        "method": "benjamini_hochberg",
        "alpha": alpha,
        "family_size": len(validated["field_names"]),
        "significant_fields": significant_fields,
        "improved_significant_fields": improved_significant_fields,
        "min_p_mcnemar": min(p_values_by_field.values()),
        "min_q_bh": min(q_values_by_field.values()),
        "p_values_by_field": p_values_by_field,
        "q_values_by_field": q_values_by_field,
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "promotes_v01_milestones": False,
        "admits_clinical_deployment": False,
        "disposition": disposition,
        "blocking_reasons": blocking_reasons,
        "critical_recall_regressions": critical_recall_regressions,
        "document_count": len(validated["document_ids"]),
        "field_count": len(validated["field_names"]),
        "reference_metadata": validated["reference_metadata"],
        "successor_metadata": validated["successor_metadata"],
        "dataset_sha256": validated["dataset_sha256"],
        "thresholds": {
            "max_critical_recall_drop": max_drop,
            "max_error_increase": max_err_inc,
            "bh_alpha": alpha,
        },
        "macro_f1_shared_support_fields": macro_f1_shared_support_fields,
        "excluded_all_negative_fields": excluded_all_negative_fields,
        "all_negative_fp_summary": all_negative_fp_summary,
        "reference_macro_f1": ref_macro_f1,
        "successor_macro_f1": succ_macro_f1,
        "macro_f1_delta": macro_f1_delta,
        "reference_overall_error_rate": ref_err_rate,
        "successor_overall_error_rate": succ_err_rate,
        "overall_error_rate_delta": err_rate_delta,
        "bh_summary": bh_summary,
        "fields": fields_out,
    }


def _sha256_label(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _synthetic_metadata(scenario: str) -> tuple[ExtractorMetadata, ExtractorMetadata]:
    bench_hash = _sha256_label(f"v01-synthetic-benchmark:{scenario}")
    ref_meta: ExtractorMetadata = {
        "model_id": "v01-reference-extractor-synthetic-v1",
        "prompt_sha256": _sha256_label(f"v01-reference-prompt:{scenario}"),
        "benchmark_sha256": bench_hash,
    }
    succ_meta: ExtractorMetadata = {
        "model_id": "v01-successor-extractor-synthetic-v2",
        "prompt_sha256": _sha256_label(f"v01-successor-prompt:{scenario}"),
        "benchmark_sha256": bench_hash,
    }
    return ref_meta, succ_meta


def _build_synthetic_scenario_rows(scenario: ScenarioName, seed: int) -> list[PairedExtractionRow]:
    rng = random.Random(seed)
    field_specs: tuple[tuple[str, SeverityTier], ...] = (
        ("systemic_envenomation", "critical_clinical"),
        ("cardiac_troponin_elevation", "critical_clinical"),
        ("sweating_documented", "standard_clinical"),
        ("analgesia_administered", "standard_clinical"),
        ("reporting_source_category", "administrative"),
    )
    n_docs = 80
    rows: list[PairedExtractionRow] = []

    for field_name, tier in field_specs:
        doc_indices = list(range(n_docs))
        rng.shuffle(doc_indices)

        for rank, doc_num in enumerate(doc_indices):
            doc_id = f"SYN-DOC-{doc_num + 1:03d}"
            if rank >= 76:
                gold: GoldLabel = "unannotated"
                ref_pred: PredictionLabel = "abstained"
                succ_pred: PredictionLabel = "abstained"
            else:
                gold = "present" if rank < 38 else "absent"
                ref_pred = gold
                succ_pred = gold

                if scenario == "qualified_successor_improvement":
                    if field_name == "sweating_documented" and rank in range(0, 14):
                        ref_pred = "abstained" if rank % 2 == 0 else "absent"
                        succ_pred = "present"
                    elif field_name == "analgesia_administered" and rank in range(38, 50):
                        ref_pred = "present"
                        succ_pred = "absent"
                    elif field_name == "systemic_envenomation" and rank == 0:
                        ref_pred = "absent"
                        succ_pred = "present"
                    elif field_name == "reporting_source_category" and rank == 75:
                        ref_pred = "error"
                        succ_pred = "absent"
                elif scenario == "critical_recall_regression_blocked":
                    if field_name == "systemic_envenomation" and rank in range(0, 5):
                        ref_pred = "present"
                        succ_pred = "absent"
                    elif field_name == "sweating_documented" and rank in range(0, 16):
                        ref_pred = "absent"
                        succ_pred = "present"
                elif scenario == "error_rate_increase_blocked":
                    if field_name == "sweating_documented" and rank in range(0, 14):
                        ref_pred = "absent"
                        succ_pred = "present"
                    elif field_name == "reporting_source_category" and rank in range(40, 50):
                        ref_pred = "absent"
                        succ_pred = "error"
                else:
                    if field_name == "sweating_documented" and rank in (0, 1):
                        ref_pred = "absent"
                        succ_pred = "present"
                    elif field_name == "analgesia_administered" and rank in (0, 1):
                        ref_pred = "present"
                        succ_pred = "absent"

            rows.append(
                {
                    "document_id": doc_id,
                    "field_name": field_name,
                    "severity_tier": tier,
                    "gold_label": gold,
                    "ref_pred": ref_pred,
                    "succ_pred": succ_pred,
                }
            )

    return rows


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuite:
    """Run all deterministic offline V01 successor promotion-gate qualification scenarios."""
    scenario_expectations: tuple[tuple[ScenarioName, GateDisposition], ...] = (
        ("qualified_successor_improvement", "admitted_successor_qualified"),
        ("critical_recall_regression_blocked", "held_critical_recall_regression"),
        ("error_rate_increase_blocked", "held_error_rate_increase"),
        ("unimproved_or_inconclusive_blocked", "held_unimproved_or_inconclusive"),
    )

    scenarios: dict[str, ScenarioQualificationSummary] = {}
    all_passed = True
    for offset, (scenario_name, expected_disposition) in enumerate(scenario_expectations):
        ref_meta, succ_meta = _synthetic_metadata(scenario_name)
        rows = _build_synthetic_scenario_rows(scenario_name, seed + offset)
        evaluation = evaluate_successor_gate(rows, ref_meta, succ_meta)
        observed = evaluation["disposition"]
        passed = observed == expected_disposition
        all_passed = all_passed and passed
        scenarios[scenario_name] = {
            "expected_disposition": expected_disposition,
            "observed_disposition": observed,
            "check_passed": passed,
            "evaluation": evaluation,
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "seed": seed,
        "promotes_v01_milestones": False,
        "admits_clinical_deployment": False,
        "all_checks_passed": all_passed,
        "scenarios": scenarios,
    }


def build_method_spec() -> MethodSpec:
    """Build machine-readable method specification for the V01 successor gate."""
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": "WP-V01-EXTRACTION-SUCCESSOR-01",
        "milestones": [
            "V01.extraction_method",
            "V01.model_reference",
            "V01.model_successor",
        ],
        "scope": SCOPE_NOTICE,
        "promotes_v01_milestones": False,
        "admits_clinical_deployment": False,
        "severity_tiers": ["critical_clinical", "standard_clinical", "administrative"],
        "gold_labels": ["present", "absent", "unannotated"],
        "prediction_labels": ["present", "absent", "abstained", "error"],
        "dispositions": [
            "admitted_successor_qualified",
            "held_critical_recall_regression",
            "held_error_rate_increase",
            "held_unimproved_or_inconclusive",
        ],
        "thresholds": {
            "max_critical_recall_drop": DEFAULT_MAX_CRITICAL_RECALL_DROP,
            "max_error_increase": DEFAULT_MAX_ERROR_INCREASE,
            "bh_alpha": DEFAULT_BH_ALPHA,
        },
        "statistical_tests": {
            "paired_discordance": "exact two-sided binomial McNemar test",
            "multiplicity_control": "full-family Benjamini-Hochberg FDR across all fields",
            "macro_f1_support": (
                "identical prespecified positive-gold support (tp + fn > 0) for both arms; "
                "all-negative or unannotated fields excluded and audited separately"
            ),
        },
    }


def _fmt_optional(value: float | None) -> str:
    return "null" if value is None else f"{value:.4f}"


def render_readme(suite: QualificationSuite) -> str:
    """Render an MD013-compliant qualification summary README."""
    lines = [
        "# V01 Paired Extraction and Successor Promotion-Gate Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies the",
        "paired clinical extraction benchmark validator, exact McNemar discordance",
        "test, full-family Benjamini-Hochberg adjustment, and promotion-gate",
        "rules for `V01.extraction_method`, `V01.model_reference`, and",
        "`V01.model_successor`.",
        "",
        "## Qualification summary",
        "",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Promotes V01 milestones: {suite['promotes_v01_milestones']}.",
        f"- Admits clinical deployment: {suite['admits_clinical_deployment']}.",
        "",
    ]
    for name, item in suite["scenarios"].items():
        ev = item["evaluation"]
        lines.extend(
            [
                f"### {name}",
                "",
                "| Measure | Result |",
                "| --- | --- |",
                f"| Expected | {item['expected_disposition']} |",
                f"| Observed | {item['observed_disposition']} |",
                f"| Macro F1 delta | {_fmt_optional(ev['macro_f1_delta'])} |",
                f"| Error delta | {ev['overall_error_rate_delta']:.4f} |",
                f"| Minimum BH q | {ev['bh_summary']['min_q_bh']:.4g} |",
                f"| Check passed | {item['check_passed']} |",
                "",
            ]
        )
    lines.extend(
        [
            "## Governance boundary",
            "",
            "Synthetic scenarios qualify software logic only. This qualification",
            "does not process patient narratives, promote V01 milestones, or admit",
            "clinical deployment.",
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
        raise RuntimeError("One or more V01 synthetic qualification checks failed")
    spec = build_method_spec()
    readme = render_readme(suite)

    qual_bytes = (json.dumps(suite, indent=2) + "\n").encode("utf-8")
    spec_bytes = (json.dumps(spec, indent=2) + "\n").encode("utf-8")
    files: dict[str, bytes] = {
        "v01-extraction-successor-qualification.json": qual_bytes,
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
        "promotes_v01_milestones": False,
        "admits_clinical_deployment": False,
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
