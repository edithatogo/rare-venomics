#!/usr/bin/env python3
"""Offline V01 therapeutic-evidence calibration and model synthesis qualification harness.

Scope: offline_synthetic_qualification_only; does not promote V01 milestones or
admit clinical deployment. Pure Python standard library implementation covering
fail-closed record validation, cross-corpus overlap denominator auditing,
abstention-aware calibration against a prevalence baseline, and deterministic
multi-extractor therapeutic-evidence consensus synthesis.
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
OUT_DIR_DEFAULT = "research/qualification/v01-model-synthesis-2026-12-15"
SCHEMA_VERSION = 1
QUALIFICATION_SEED = 20261215
DEFAULT_CALIBRATION_BINS = 5
DEFAULT_MIN_LABELED_RECORDS = 10
DEFAULT_DECISION_THRESHOLD = 0.5
WILSON_Z_95 = 1.959963984540054
VARIANCE_EPSILON = 1e-12

SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; does not promote V01.therapeutic_evidence_model "
    "or V01.model_synthesis and does not admit clinical deployment"
)

FieldOrigin = Literal["observed", "extracted", "abstained", "missing"]
OutcomeStatus = Literal["beneficial", "neutral", "harmful", "indeterminate"]
ObservedOutcome = Literal[0, 1] | None
CalibrationDisposition = Literal[
    "held_insufficient_labeled_records",
    "held_corpus_overlap",
    "admitted_calibration_qualified",
]

VALID_FIELD_ORIGINS: frozenset[str] = frozenset({"observed", "extracted", "abstained", "missing"})
ANSWERED_ORIGINS: frozenset[str] = frozenset({"observed", "extracted"})
UNANSWERED_ORIGINS: frozenset[str] = frozenset({"abstained", "missing"})
VALID_OUTCOME_STATUSES: frozenset[str] = frozenset(
    {"beneficial", "neutral", "harmful", "indeterminate"}
)
OUTCOME_STATUS_ORDER: tuple[OutcomeStatus, ...] = (
    "beneficial",
    "neutral",
    "harmful",
    "indeterminate",
)
REQUIRED_RECORD_KEYS: tuple[str, ...] = (
    "report_id",
    "corpus_id",
    "overlap_cluster_id",
    "extractor_id",
    "intervention",
    "field_origin",
    "outcome_status",
    "predicted_prob",
    "observed_outcome",
    "contains_patient_identifier",
    "contains_clinical_dosing_advice",
)


class GovernanceViolationError(ValueError):
    """Raised when a record violates V01 privacy or clinical safety boundaries."""


class EvidenceRecord(TypedDict):
    report_id: str
    corpus_id: str
    overlap_cluster_id: str
    extractor_id: str
    intervention: str
    field_origin: FieldOrigin
    outcome_status: OutcomeStatus
    predicted_prob: float | None
    observed_outcome: ObservedOutcome
    contains_patient_identifier: bool
    contains_clinical_dosing_advice: bool


class OriginCounts(TypedDict):
    observed: int
    extracted: int
    abstained: int
    missing: int


class CorpusOverlapAudit(TypedDict):
    raw_report_count: int
    distinct_report_count: int
    distinct_cluster_count: int
    distinct_corpus_count: int
    corpus_report_counts: dict[str, int]
    duplicate_report_ids: list[str]
    cross_corpus_overlap_clusters: list[str]
    within_corpus_overlap_clusters: list[str]
    label_collisions_detected: bool
    overlap_detected: bool
    qualified_patient_identity_evidence_supplied: bool
    unique_patient_count_admitted: bool
    denominator_policy: str


class CalibrationBin(TypedDict):
    bin_index: int
    lower_bound: float
    upper_bound: float
    count: int
    mean_predicted_prob: float | None
    empirical_outcome_rate: float | None
    calibration_gap: float | None


class CalibrationReport(TypedDict):
    schema_version: int
    scope: str
    disposition: CalibrationDisposition
    n_bins: int
    min_labeled_records: int
    decision_threshold: float
    total_records: int
    origin_counts: OriginCounts
    answered_count: int
    selective_coverage: float
    abstention_rate: float
    missingness_rate: float
    labeled_total_count: int
    labeled_answered_count: int
    labeled_abstained_count: int
    labeled_missing_count: int
    overlap_audit: CorpusOverlapAudit
    empirical_prevalence: float | None
    selective_brier_score: float | None
    prevalence_baseline_brier: float | None
    brier_skill_vs_prevalence_baseline: float | None
    expected_calibration_error: float | None
    selective_accuracy: float | None
    accuracy_wilson_ci95_low: float | None
    accuracy_wilson_ci95_high: float | None
    calibration_bins: list[CalibrationBin]
    promotes_v01_milestones: bool
    admits_clinical_deployment: bool


class InterventionSynthesis(TypedDict):
    intervention: str
    total_records: int
    observed: int
    extracted: int
    abstained: int
    missing: int
    answered_count: int
    selective_coverage: float
    abstention_rate: float
    missingness_rate: float
    distinct_corpora: list[str]
    distinct_clusters: list[str]
    distinct_extractors: list[str]
    status_counts: dict[str, int]
    mean_predicted_prob: float | None
    consensus_status: OutcomeStatus
    answered_agreement: float | None
    abstention_aware_consensus_support: float
    cross_extractor_disagreement: bool
    disagreement_flagged: bool
    dependence_detected: bool
    uncertainty_flagged: bool
    uncertainty_reasons: list[str]


class EvidenceSynthesisReport(TypedDict):
    schema_version: int
    scope: str
    input_sha256: str
    total_records: int
    origin_counts: OriginCounts
    intervention_count: int
    interventions: dict[str, InterventionSynthesis]
    any_disagreement_flagged: bool
    any_uncertainty_flagged: bool
    promotes_v01_milestones: bool
    admits_clinical_deployment: bool


class ScenarioSummary(TypedDict):
    scenario_name: str
    disposition: CalibrationDisposition
    overlap_audit: CorpusOverlapAudit
    calibration: CalibrationReport
    synthesis: EvidenceSynthesisReport


class QualificationSuiteReport(TypedDict):
    schema_version: int
    scope: str
    seed: int
    promotes_v01_milestones: bool
    admits_clinical_deployment: bool
    all_checks_passed: bool
    checks: dict[str, bool]
    scenarios: dict[str, ScenarioSummary]


class MethodSpecReport(TypedDict):
    schema_version: int
    scope: str
    promotes_v01_milestones: bool
    admits_clinical_deployment: bool
    field_origins: list[str]
    outcome_statuses: list[str]
    safety_rejection_flags: list[str]
    calibration_dispositions: list[str]
    defaults: dict[str, float | int]
    governance_boundaries: list[str]


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    promotes_v01_milestones: bool
    admits_clinical_deployment: bool
    all_checks_passed: bool
    scenarios_evaluated: list[str]
    artifact_sha256: dict[str, str]


def _require_nonempty_str(value: object, field_name: str, index: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Record {index} field {field_name!r} must be a non-empty string")
    return value.strip()


def _require_strict_bool(value: object, field_name: str, index: int) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"Record {index} field {field_name!r} must be a bool")
    return value


def _require_strict_bool_arg(value: object, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a bool")
    return value


def _require_positive_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive non-bool integer")
    return value


def _require_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be a non-bool integer")
    return value


def _require_unit_interval_open_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite float strictly between 0 and 1")
    numeric = float(value)
    if not math.isfinite(numeric) or not (0.0 < numeric < 1.0):
        raise ValueError(f"{name} must be a finite float strictly between 0 and 1")
    return numeric


def _parse_field_origin(value: object, index: int) -> FieldOrigin:
    if isinstance(value, str):
        if value == "observed":
            return "observed"
        if value == "extracted":
            return "extracted"
        if value == "abstained":
            return "abstained"
        if value == "missing":
            return "missing"
    raise ValueError(
        f"Record {index} field 'field_origin' must be one of {sorted(VALID_FIELD_ORIGINS)}"
    )


def _parse_outcome_status(value: object, index: int) -> OutcomeStatus:
    if isinstance(value, str):
        if value == "beneficial":
            return "beneficial"
        if value == "neutral":
            return "neutral"
        if value == "harmful":
            return "harmful"
        if value == "indeterminate":
            return "indeterminate"
    raise ValueError(
        f"Record {index} field 'outcome_status' must be one of {sorted(VALID_OUTCOME_STATUSES)}"
    )


def _parse_predicted_prob(value: object, field_origin: FieldOrigin, index: int) -> float | None:
    if field_origin in UNANSWERED_ORIGINS:
        if value is not None:
            raise ValueError(
                f"Record {index} with field_origin={field_origin!r} must have predicted_prob=None"
            )
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Record {index} field 'predicted_prob' must be a finite float in [0, 1]")
    numeric = float(value)
    if not math.isfinite(numeric) or not (0.0 <= numeric <= 1.0):
        raise ValueError(f"Record {index} field 'predicted_prob' must be a finite float in [0, 1]")
    return numeric


def _parse_observed_outcome(value: object, index: int) -> ObservedOutcome:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Record {index} field 'observed_outcome' must be 0, 1, or None")
    if value == 0:
        return 0
    if value == 1:
        return 1
    raise ValueError(f"Record {index} field 'observed_outcome' must be 0, 1, or None")


def validate_evidence_records(
    records: Sequence[Mapping[str, object]],
) -> list[EvidenceRecord]:
    """Fail-closed validation of V01 therapeutic-evidence records."""
    if len(records) == 0:
        raise ValueError("At least one evidence record is required")

    validated: list[EvidenceRecord] = []
    for index, record in enumerate(records):
        for key in REQUIRED_RECORD_KEYS:
            if key not in record:
                raise ValueError(f"Record {index} is missing required field {key!r}")

        has_identifier = _require_strict_bool(
            record["contains_patient_identifier"], "contains_patient_identifier", index
        )
        if has_identifier:
            raise GovernanceViolationError(
                f"Record {index} rejected: contains_patient_identifier is True"
            )

        has_dosing_advice = _require_strict_bool(
            record["contains_clinical_dosing_advice"],
            "contains_clinical_dosing_advice",
            index,
        )
        if has_dosing_advice:
            raise GovernanceViolationError(
                f"Record {index} rejected: contains_clinical_dosing_advice is True"
            )

        report_id = _require_nonempty_str(record["report_id"], "report_id", index)
        corpus_id = _require_nonempty_str(record["corpus_id"], "corpus_id", index)
        overlap_cluster_id = _require_nonempty_str(
            record["overlap_cluster_id"], "overlap_cluster_id", index
        )
        extractor_id = _require_nonempty_str(record["extractor_id"], "extractor_id", index)
        intervention = _require_nonempty_str(record["intervention"], "intervention", index)
        field_origin = _parse_field_origin(record["field_origin"], index)
        outcome_status = _parse_outcome_status(record["outcome_status"], index)
        if field_origin in UNANSWERED_ORIGINS and outcome_status != "indeterminate":
            raise ValueError(
                f"Record {index} with field_origin={field_origin!r} "
                "must set outcome_status='indeterminate'"
            )
        predicted_prob = _parse_predicted_prob(record["predicted_prob"], field_origin, index)
        observed_outcome = _parse_observed_outcome(record["observed_outcome"], index)

        validated.append(
            {
                "report_id": report_id,
                "corpus_id": corpus_id,
                "overlap_cluster_id": overlap_cluster_id,
                "extractor_id": extractor_id,
                "intervention": intervention,
                "field_origin": field_origin,
                "outcome_status": outcome_status,
                "predicted_prob": predicted_prob,
                "observed_outcome": observed_outcome,
                "contains_patient_identifier": False,
                "contains_clinical_dosing_advice": False,
            }
        )
    return validated


def _count_origins(records: Sequence[EvidenceRecord]) -> OriginCounts:
    observed = 0
    extracted = 0
    abstained = 0
    missing = 0
    for record in records:
        origin = record["field_origin"]
        if origin == "observed":
            observed += 1
        elif origin == "extracted":
            extracted += 1
        elif origin == "abstained":
            abstained += 1
        else:
            missing += 1
    return {
        "observed": observed,
        "extracted": extracted,
        "abstained": abstained,
        "missing": missing,
    }


def audit_corpus_overlap_and_denominators(
    records: Sequence[Mapping[str, object]],
    *,
    qualified_patient_identity_evidence: bool = False,
) -> CorpusOverlapAudit:
    """Detect cross-corpus and duplicate-report overlap and separate denominators."""
    identity_qualified = _require_strict_bool_arg(
        qualified_patient_identity_evidence,
        "qualified_patient_identity_evidence",
    )
    validated = validate_evidence_records(records)

    report_counts: dict[str, int] = {}
    corpus_counts: dict[str, int] = {}
    cluster_corpora: dict[str, set[str]] = {}
    cluster_occurrences: dict[str, int] = {}

    for record in validated:
        report_id = record["report_id"]
        corpus_id = record["corpus_id"]
        cluster_id = record["overlap_cluster_id"]

        report_counts[report_id] = report_counts.get(report_id, 0) + 1
        corpus_counts[corpus_id] = corpus_counts.get(corpus_id, 0) + 1
        cluster_occurrences[cluster_id] = cluster_occurrences.get(cluster_id, 0) + 1
        if cluster_id not in cluster_corpora:
            cluster_corpora[cluster_id] = set()
        cluster_corpora[cluster_id].add(corpus_id)

    duplicate_report_ids = sorted(rid for rid, count in report_counts.items() if count > 1)
    cross_corpus_clusters = sorted(
        cid for cid, corpora in cluster_corpora.items() if len(corpora) > 1
    )
    cross_corpus_set = set(cross_corpus_clusters)
    within_corpus_clusters = sorted(
        cid
        for cid, count in cluster_occurrences.items()
        if count > 1 and cid not in cross_corpus_set
    )

    overlap_detected = bool(duplicate_report_ids or cross_corpus_clusters or within_corpus_clusters)
    unique_patient_count_admitted = (not overlap_detected) and identity_qualified
    if overlap_detected:
        policy = "overlap_detected_pooled_unique_patient_count_blocked_denominators_separated"
    elif identity_qualified:
        policy = "qualified_identity_verified_no_label_collisions_denominators_separated"
    else:
        policy = (
            "no_label_collisions_detected_unique_patient_count_unadmitted_without_identity_evidence"
        )

    return {
        "raw_report_count": len(validated),
        "distinct_report_count": len(report_counts),
        "distinct_cluster_count": len(cluster_corpora),
        "distinct_corpus_count": len(corpus_counts),
        "corpus_report_counts": {k: corpus_counts[k] for k in sorted(corpus_counts)},
        "duplicate_report_ids": duplicate_report_ids,
        "cross_corpus_overlap_clusters": cross_corpus_clusters,
        "within_corpus_overlap_clusters": within_corpus_clusters,
        "label_collisions_detected": overlap_detected,
        "overlap_detected": overlap_detected,
        "qualified_patient_identity_evidence_supplied": identity_qualified,
        "unique_patient_count_admitted": unique_patient_count_admitted,
        "denominator_policy": policy,
    }


def _wilson_ci95(successes: int, total: int) -> tuple[float, float]:
    proportion = successes / total
    z_sq = WILSON_Z_95 * WILSON_Z_95
    denominator = 1.0 + z_sq / total
    center = (proportion + z_sq / (2.0 * total)) / denominator
    margin = (
        WILSON_Z_95
        * math.sqrt((proportion * (1.0 - proportion)) / total + z_sq / (4.0 * total * total))
        / denominator
    )
    return (max(0.0, center - margin), min(1.0, center + margin))


def evaluate_abstention_aware_calibration(
    records: Sequence[Mapping[str, object]],
    *,
    n_bins: int = DEFAULT_CALIBRATION_BINS,
    min_labeled_records: int = DEFAULT_MIN_LABELED_RECORDS,
    decision_threshold: float = DEFAULT_DECISION_THRESHOLD,
) -> CalibrationReport:
    """Compute abstention-aware selective calibration metrics with overlap gating."""
    bins_validated = _require_positive_int(n_bins, "n_bins")
    min_labeled_validated = _require_positive_int(min_labeled_records, "min_labeled_records")
    threshold_validated = _require_unit_interval_open_float(
        decision_threshold, "decision_threshold"
    )

    validated = validate_evidence_records(records)
    overlap_audit = audit_corpus_overlap_and_denominators(validated)
    origin_counts = _count_origins(validated)

    total_records = len(validated)
    answered_count = origin_counts["observed"] + origin_counts["extracted"]
    selective_coverage = answered_count / total_records
    abstention_rate = origin_counts["abstained"] / total_records
    missingness_rate = origin_counts["missing"] / total_records

    labeled_records = [rec for rec in validated if rec["observed_outcome"] is not None]
    labeled_answered = [rec for rec in labeled_records if rec["field_origin"] in ANSWERED_ORIGINS]
    labeled_abstained_count = sum(
        1 for rec in labeled_records if rec["field_origin"] == "abstained"
    )
    labeled_missing_count = sum(1 for rec in labeled_records if rec["field_origin"] == "missing")
    labeled_answered_count = len(labeled_answered)

    disposition: CalibrationDisposition
    if overlap_audit["overlap_detected"]:
        disposition = "held_corpus_overlap"
    elif labeled_answered_count < min_labeled_validated:
        disposition = "held_insufficient_labeled_records"
    else:
        disposition = "admitted_calibration_qualified"

    if disposition != "admitted_calibration_qualified":
        return {
            "schema_version": SCHEMA_VERSION,
            "scope": SCOPE_NOTICE,
            "disposition": disposition,
            "n_bins": bins_validated,
            "min_labeled_records": min_labeled_validated,
            "decision_threshold": threshold_validated,
            "total_records": total_records,
            "origin_counts": origin_counts,
            "answered_count": answered_count,
            "selective_coverage": selective_coverage,
            "abstention_rate": abstention_rate,
            "missingness_rate": missingness_rate,
            "labeled_total_count": len(labeled_records),
            "labeled_answered_count": labeled_answered_count,
            "labeled_abstained_count": labeled_abstained_count,
            "labeled_missing_count": labeled_missing_count,
            "overlap_audit": overlap_audit,
            "empirical_prevalence": None,
            "selective_brier_score": None,
            "prevalence_baseline_brier": None,
            "brier_skill_vs_prevalence_baseline": None,
            "expected_calibration_error": None,
            "selective_accuracy": None,
            "accuracy_wilson_ci95_low": None,
            "accuracy_wilson_ci95_high": None,
            "calibration_bins": [],
            "promotes_v01_milestones": False,
            "admits_clinical_deployment": False,
        }

    probs: list[float] = []
    outcomes: list[int] = []
    for rec in labeled_answered:
        prob = rec["predicted_prob"]
        outcome = rec["observed_outcome"]
        if prob is not None and outcome is not None:
            probs.append(prob)
            outcomes.append(outcome)

    count_evaluated = len(probs)
    prevalence = sum(outcomes) / count_evaluated
    selective_brier = (
        sum((prob - outcome) ** 2 for prob, outcome in zip(probs, outcomes, strict=True))
        / count_evaluated
    )
    baseline_brier = prevalence * (1.0 - prevalence)
    brier_skill: float | None = (
        1.0 - (selective_brier / baseline_brier) if baseline_brier > VARIANCE_EPSILON else None
    )

    bin_probs: list[list[float]] = [[] for _ in range(bins_validated)]
    bin_outcomes: list[list[int]] = [[] for _ in range(bins_validated)]
    for prob, outcome in zip(probs, outcomes, strict=True):
        bin_index = min(int(prob * bins_validated), bins_validated - 1)
        bin_probs[bin_index].append(prob)
        bin_outcomes[bin_index].append(outcome)

    calibration_bins: list[CalibrationBin] = []
    ece_total = 0.0
    for idx in range(bins_validated):
        lower = idx / bins_validated
        upper = (idx + 1) / bins_validated
        bin_count = len(bin_probs[idx])
        if bin_count > 0:
            mean_prob = sum(bin_probs[idx]) / bin_count
            emp_rate = sum(bin_outcomes[idx]) / bin_count
            gap = abs(mean_prob - emp_rate)
            ece_total += (bin_count / count_evaluated) * gap
            calibration_bins.append(
                {
                    "bin_index": idx,
                    "lower_bound": lower,
                    "upper_bound": upper,
                    "count": bin_count,
                    "mean_predicted_prob": mean_prob,
                    "empirical_outcome_rate": emp_rate,
                    "calibration_gap": gap,
                }
            )
        else:
            calibration_bins.append(
                {
                    "bin_index": idx,
                    "lower_bound": lower,
                    "upper_bound": upper,
                    "count": 0,
                    "mean_predicted_prob": None,
                    "empirical_outcome_rate": None,
                    "calibration_gap": None,
                }
            )

    correct_count = sum(
        1
        for prob, outcome in zip(probs, outcomes, strict=True)
        if (1 if prob >= threshold_validated else 0) == outcome
    )
    selective_accuracy = correct_count / count_evaluated
    ci_low, ci_high = _wilson_ci95(correct_count, count_evaluated)

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "disposition": disposition,
        "n_bins": bins_validated,
        "min_labeled_records": min_labeled_validated,
        "decision_threshold": threshold_validated,
        "total_records": total_records,
        "origin_counts": origin_counts,
        "answered_count": answered_count,
        "selective_coverage": selective_coverage,
        "abstention_rate": abstention_rate,
        "missingness_rate": missingness_rate,
        "labeled_total_count": len(labeled_records),
        "labeled_answered_count": labeled_answered_count,
        "labeled_abstained_count": labeled_abstained_count,
        "labeled_missing_count": labeled_missing_count,
        "overlap_audit": overlap_audit,
        "empirical_prevalence": prevalence,
        "selective_brier_score": selective_brier,
        "prevalence_baseline_brier": baseline_brier,
        "brier_skill_vs_prevalence_baseline": brier_skill,
        "expected_calibration_error": ece_total,
        "selective_accuracy": selective_accuracy,
        "accuracy_wilson_ci95_low": ci_low,
        "accuracy_wilson_ci95_high": ci_high,
        "calibration_bins": calibration_bins,
        "promotes_v01_milestones": False,
        "admits_clinical_deployment": False,
    }


def _canonical_record_sort_key(
    record: EvidenceRecord,
) -> tuple[str, str, str, str, str, str, str, float, int]:
    prob_val = -1.0 if record["predicted_prob"] is None else record["predicted_prob"]
    outcome_val = -1 if record["observed_outcome"] is None else record["observed_outcome"]
    return (
        record["corpus_id"],
        record["overlap_cluster_id"],
        record["report_id"],
        record["extractor_id"],
        record["intervention"],
        record["field_origin"],
        record["outcome_status"],
        prob_val,
        outcome_val,
    )


def _compute_canonical_digest(records: Sequence[EvidenceRecord]) -> str:
    canonical = sorted(records, key=_canonical_record_sort_key)
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def synthesize_therapeutic_evidence(
    records: Sequence[Mapping[str, object]],
) -> EvidenceSynthesisReport:
    """Deterministic multi-extractor therapeutic-evidence consensus synthesis."""
    validated = validate_evidence_records(records)
    input_sha256 = _compute_canonical_digest(validated)
    global_origins = _count_origins(validated)

    grouped: dict[str, list[EvidenceRecord]] = {}
    for rec in validated:
        key = rec["intervention"]
        if key not in grouped:
            grouped[key] = []
        grouped[key].append(rec)

    interventions: dict[str, InterventionSynthesis] = {}
    any_disagreement = False
    any_uncertainty = False

    for intervention in sorted(grouped):
        group = grouped[intervention]
        origins = _count_origins(group)
        total = len(group)
        answered = [rec for rec in group if rec["field_origin"] in ANSWERED_ORIGINS]
        answered_count = len(answered)

        distinct_corpora = sorted({rec["corpus_id"] for rec in group})
        distinct_clusters = sorted({rec["overlap_cluster_id"] for rec in group})
        distinct_extractors = sorted({rec["extractor_id"] for rec in group})

        intervention_overlap = audit_corpus_overlap_and_denominators(group)

        status_counts: dict[str, int] = {status: 0 for status in OUTCOME_STATUS_ORDER}
        report_statuses: dict[str, set[str]] = {}
        answered_probs: list[float] = []
        for rec in answered:
            status_counts[rec["outcome_status"]] += 1
            rid = rec["report_id"]
            if rid not in report_statuses:
                report_statuses[rid] = set()
            report_statuses[rid].add(rec["outcome_status"])
            if rec["predicted_prob"] is not None:
                answered_probs.append(rec["predicted_prob"])

        cross_extractor_disagreement = any(
            len(statuses) > 1 for statuses in report_statuses.values()
        )
        mean_prob = sum(answered_probs) / len(answered_probs) if answered_probs else None

        uncertainty_reasons: list[str] = []
        consensus_status: OutcomeStatus
        answered_agreement: float | None
        abstention_aware_support: float
        disagreement_flagged: bool

        if answered_count == 0:
            consensus_status = "indeterminate"
            answered_agreement = None
            abstention_aware_support = 0.0
            disagreement_flagged = False
            uncertainty_reasons.append("no_answered_evidence")
        else:
            nonzero_statuses: list[OutcomeStatus] = [
                status for status in OUTCOME_STATUS_ORDER if status_counts[status] > 0
            ]
            max_count = max(status_counts[status] for status in nonzero_statuses)
            top_statuses: list[OutcomeStatus] = [
                status for status in nonzero_statuses if status_counts[status] == max_count
            ]
            disagreement_flagged = len(nonzero_statuses) > 1 or cross_extractor_disagreement
            answered_agreement = max_count / answered_count
            if len(top_statuses) == 1:
                consensus_status = top_statuses[0]
                abstention_aware_support = max_count / total
            else:
                consensus_status = "indeterminate"
                abstention_aware_support = 0.0
                uncertainty_reasons.append("exact_status_tie")

            if disagreement_flagged:
                uncertainty_reasons.append("status_disagreement")
            if (
                consensus_status == "indeterminate"
                and "exact_status_tie" not in uncertainty_reasons
            ):
                uncertainty_reasons.append("indeterminate_consensus")

        selective_coverage = answered_count / total
        abstention_rate = origins["abstained"] / total
        missingness_rate = origins["missing"] / total
        if selective_coverage < 0.5:
            uncertainty_reasons.append("low_selective_coverage")
        if len(distinct_clusters) < 2:
            uncertainty_reasons.append("single_cluster_only")
        if intervention_overlap["cross_corpus_overlap_clusters"]:
            uncertainty_reasons.append("cross_corpus_overlap_present")
        if intervention_overlap["duplicate_report_ids"]:
            uncertainty_reasons.append("duplicate_report_ids_detected")
        if intervention_overlap["within_corpus_overlap_clusters"]:
            uncertainty_reasons.append("within_corpus_overlap_clusters_detected")

        uncertainty_flagged = bool(uncertainty_reasons)
        any_disagreement = any_disagreement or disagreement_flagged
        any_uncertainty = any_uncertainty or uncertainty_flagged

        interventions[intervention] = {
            "intervention": intervention,
            "total_records": total,
            "observed": origins["observed"],
            "extracted": origins["extracted"],
            "abstained": origins["abstained"],
            "missing": origins["missing"],
            "answered_count": answered_count,
            "selective_coverage": selective_coverage,
            "abstention_rate": abstention_rate,
            "missingness_rate": missingness_rate,
            "distinct_corpora": distinct_corpora,
            "distinct_clusters": distinct_clusters,
            "distinct_extractors": distinct_extractors,
            "status_counts": status_counts,
            "mean_predicted_prob": mean_prob,
            "consensus_status": consensus_status,
            "answered_agreement": answered_agreement,
            "abstention_aware_consensus_support": abstention_aware_support,
            "cross_extractor_disagreement": cross_extractor_disagreement,
            "disagreement_flagged": disagreement_flagged,
            "dependence_detected": intervention_overlap["overlap_detected"],
            "uncertainty_flagged": uncertainty_flagged,
            "uncertainty_reasons": uncertainty_reasons,
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "input_sha256": input_sha256,
        "total_records": len(validated),
        "origin_counts": global_origins,
        "intervention_count": len(interventions),
        "interventions": interventions,
        "any_disagreement_flagged": any_disagreement,
        "any_uncertainty_flagged": any_uncertainty,
        "promotes_v01_milestones": False,
        "admits_clinical_deployment": False,
    }


def _make_synthetic_record(
    report_id: str,
    corpus_id: str,
    overlap_cluster_id: str,
    extractor_id: str,
    intervention: str,
    field_origin: FieldOrigin,
    outcome_status: OutcomeStatus,
    predicted_prob: float | None,
    observed_outcome: ObservedOutcome,
) -> EvidenceRecord:
    return {
        "report_id": report_id,
        "corpus_id": corpus_id,
        "overlap_cluster_id": overlap_cluster_id,
        "extractor_id": extractor_id,
        "intervention": intervention,
        "field_origin": field_origin,
        "outcome_status": outcome_status,
        "predicted_prob": predicted_prob,
        "observed_outcome": observed_outcome,
        "contains_patient_identifier": False,
        "contains_clinical_dosing_advice": False,
    }


def _build_well_calibrated_scenario(rng: random.Random) -> list[EvidenceRecord]:
    records: list[EvidenceRecord] = []
    calibrated_pairs: list[tuple[float, Literal[0, 1]]] = [
        *[(0.125, 0) for _ in range(7)],
        (0.125, 1),
        *[(0.25, 0) for _ in range(3)],
        (0.25, 1),
        *[(0.75, 1) for _ in range(3)],
        (0.75, 0),
        *[(0.875, 1) for _ in range(7)],
        (0.875, 0),
    ]
    for idx, (base_prob, outcome) in enumerate(calibrated_pairs):
        jitter = rng.uniform(-0.015, 0.015)
        prob = min(0.98, max(0.02, round(base_prob + jitter, 4)))
        origin: FieldOrigin = "observed" if idx % 2 == 0 else "extracted"
        status: OutcomeStatus = "beneficial" if prob >= 0.5 else "neutral"
        corpus = "synthetic_corpus_alpha" if idx < 12 else "synthetic_corpus_beta"
        records.append(
            _make_synthetic_record(
                report_id=f"CAL-RPT-{idx:03d}",
                corpus_id=corpus,
                overlap_cluster_id=f"CAL-CLU-{idx:03d}",
                extractor_id="extractor_v1",
                intervention="supportive_analgesia_bundle",
                field_origin=origin,
                outcome_status=status,
                predicted_prob=prob,
                observed_outcome=outcome,
            )
        )
    for idx in range(24, 27):
        records.append(
            _make_synthetic_record(
                report_id=f"CAL-RPT-{idx:03d}",
                corpus_id="synthetic_corpus_alpha",
                overlap_cluster_id=f"CAL-CLU-{idx:03d}",
                extractor_id="extractor_v1",
                intervention="supportive_analgesia_bundle",
                field_origin="abstained",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=1 if idx % 2 == 0 else 0,
            )
        )
    for idx in range(27, 30):
        records.append(
            _make_synthetic_record(
                report_id=f"CAL-RPT-{idx:03d}",
                corpus_id="synthetic_corpus_beta",
                overlap_cluster_id=f"CAL-CLU-{idx:03d}",
                extractor_id="extractor_v1",
                intervention="supportive_analgesia_bundle",
                field_origin="missing",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=None,
            )
        )
    return records


def _build_overlap_scenario() -> list[EvidenceRecord]:
    records: list[EvidenceRecord] = []
    for idx in range(12):
        prob = 0.85 if idx % 2 == 0 else 0.15
        outcome: Literal[0, 1] = 1 if idx % 2 == 0 else 0
        status: OutcomeStatus = "beneficial" if outcome == 1 else "neutral"
        records.append(
            _make_synthetic_record(
                report_id=f"OVL-RPT-{idx:03d}",
                corpus_id="synthetic_corpus_alpha" if idx < 6 else "synthetic_corpus_beta",
                overlap_cluster_id=f"OVL-CLU-{idx % 6:03d}",
                extractor_id="extractor_v1",
                intervention="antivenom_observation_protocol",
                field_origin="extracted",
                outcome_status=status,
                predicted_prob=prob,
                observed_outcome=outcome,
            )
        )
    records.append(
        _make_synthetic_record(
            report_id="OVL-RPT-000",
            corpus_id="synthetic_corpus_beta",
            overlap_cluster_id="OVL-CLU-000",
            extractor_id="extractor_v1",
            intervention="antivenom_observation_protocol",
            field_origin="observed",
            outcome_status="beneficial",
            predicted_prob=0.82,
            observed_outcome=1,
        )
    )
    return records


def _build_insufficient_labeled_scenario() -> list[EvidenceRecord]:
    records: list[EvidenceRecord] = []
    for idx in range(5):
        records.append(
            _make_synthetic_record(
                report_id=f"INS-RPT-{idx:03d}",
                corpus_id="synthetic_corpus_gamma",
                overlap_cluster_id=f"INS-CLU-{idx:03d}",
                extractor_id="extractor_v1",
                intervention="adjunctive_magnesium_review",
                field_origin="extracted",
                outcome_status="beneficial" if idx % 2 == 0 else "neutral",
                predicted_prob=0.75 if idx % 2 == 0 else 0.25,
                observed_outcome=1 if idx % 2 == 0 else 0,
            )
        )
    for idx in range(5, 10):
        records.append(
            _make_synthetic_record(
                report_id=f"INS-RPT-{idx:03d}",
                corpus_id="synthetic_corpus_gamma",
                overlap_cluster_id=f"INS-CLU-{idx:03d}",
                extractor_id="extractor_v1",
                intervention="adjunctive_magnesium_review",
                field_origin="abstained",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=1,
            )
        )
    for idx in range(10, 14):
        records.append(
            _make_synthetic_record(
                report_id=f"INS-RPT-{idx:03d}",
                corpus_id="synthetic_corpus_gamma",
                overlap_cluster_id=f"INS-CLU-{idx:03d}",
                extractor_id="extractor_v1",
                intervention="adjunctive_magnesium_review",
                field_origin="missing",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=None,
            )
        )
    return records


def _build_disagreement_synthesis_scenario() -> list[EvidenceRecord]:
    return [
        _make_synthetic_record(
            report_id="SYN-RPT-001",
            corpus_id="synthetic_corpus_alpha",
            overlap_cluster_id="SYN-CLU-001",
            extractor_id="extractor_a",
            intervention="concordant_supportive_care",
            field_origin="observed",
            outcome_status="beneficial",
            predicted_prob=0.86,
            observed_outcome=1,
        ),
        _make_synthetic_record(
            report_id="SYN-RPT-002",
            corpus_id="synthetic_corpus_beta",
            overlap_cluster_id="SYN-CLU-002",
            extractor_id="extractor_b",
            intervention="concordant_supportive_care",
            field_origin="extracted",
            outcome_status="beneficial",
            predicted_prob=0.82,
            observed_outcome=1,
        ),
        _make_synthetic_record(
            report_id="SYN-RPT-003",
            corpus_id="synthetic_corpus_alpha",
            overlap_cluster_id="SYN-CLU-003",
            extractor_id="extractor_a",
            intervention="contested_vasodilator_arm",
            field_origin="extracted",
            outcome_status="beneficial",
            predicted_prob=0.71,
            observed_outcome=1,
        ),
        _make_synthetic_record(
            report_id="SYN-RPT-003",
            corpus_id="synthetic_corpus_alpha",
            overlap_cluster_id="SYN-CLU-003",
            extractor_id="extractor_b",
            intervention="contested_vasodilator_arm",
            field_origin="extracted",
            outcome_status="harmful",
            predicted_prob=0.28,
            observed_outcome=1,
        ),
        _make_synthetic_record(
            report_id="SYN-RPT-004",
            corpus_id="synthetic_corpus_beta",
            overlap_cluster_id="SYN-CLU-004",
            extractor_id="extractor_a",
            intervention="contested_vasodilator_arm",
            field_origin="abstained",
            outcome_status="indeterminate",
            predicted_prob=None,
            observed_outcome=None,
        ),
        _make_synthetic_record(
            report_id="SYN-RPT-005",
            corpus_id="synthetic_corpus_beta",
            overlap_cluster_id="SYN-CLU-005",
            extractor_id="extractor_b",
            intervention="contested_vasodilator_arm",
            field_origin="missing",
            outcome_status="indeterminate",
            predicted_prob=None,
            observed_outcome=None,
        ),
    ]


def _run_scenario(name: str, records: Sequence[EvidenceRecord]) -> ScenarioSummary:
    overlap_audit = audit_corpus_overlap_and_denominators(records)
    calibration = evaluate_abstention_aware_calibration(records)
    synthesis = synthesize_therapeutic_evidence(records)
    return {
        "scenario_name": name,
        "disposition": calibration["disposition"],
        "overlap_audit": overlap_audit,
        "calibration": calibration,
        "synthesis": synthesis,
    }


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuiteReport:
    """Execute the deterministic offline V01 model-synthesis qualification suite."""
    seed_validated = _require_int(seed, "seed")
    rng = random.Random(seed_validated)

    well_calibrated_records = _build_well_calibrated_scenario(rng)
    overlap_records = _build_overlap_scenario()
    insufficient_records = _build_insufficient_labeled_scenario()
    disagreement_records = _build_disagreement_synthesis_scenario()

    scenarios: dict[str, ScenarioSummary] = {
        "well_calibrated_selective": _run_scenario(
            "well_calibrated_selective", well_calibrated_records
        ),
        "cross_corpus_overlap_blocked": _run_scenario(
            "cross_corpus_overlap_blocked", overlap_records
        ),
        "insufficient_labeled_abstained": _run_scenario(
            "insufficient_labeled_abstained", insufficient_records
        ),
        "multi_extractor_disagreement_synthesis": _run_scenario(
            "multi_extractor_disagreement_synthesis", disagreement_records
        ),
    }

    shuffled = list(disagreement_records)
    rng.shuffle(shuffled)
    shuffled_synthesis = synthesize_therapeutic_evidence(shuffled)

    cal_eval = scenarios["well_calibrated_selective"]["calibration"]
    ovl_summary = scenarios["cross_corpus_overlap_blocked"]
    ins_summary = scenarios["insufficient_labeled_abstained"]
    syn_summary = scenarios["multi_extractor_disagreement_synthesis"]["synthesis"]
    contested = syn_summary["interventions"]["contested_vasodilator_arm"]
    concordant = syn_summary["interventions"]["concordant_supportive_care"]

    skill = cal_eval["brier_skill_vs_prevalence_baseline"]
    ece = cal_eval["expected_calibration_error"]
    checks: dict[str, bool] = {
        "well_calibrated_admitted": cal_eval["disposition"] == "admitted_calibration_qualified",
        "well_calibrated_positive_skill": skill is not None and skill > 0.25,
        "well_calibrated_low_ece": ece is not None and ece < 0.15,
        "well_calibrated_separates_abstention_missing": (
            cal_eval["abstention_rate"] > 0.0 and cal_eval["missingness_rate"] > 0.0
        ),
        "distinct_labels_do_not_admit_unique_patients": (
            not cal_eval["overlap_audit"]["overlap_detected"]
            and not cal_eval["overlap_audit"]["unique_patient_count_admitted"]
        ),
        "overlap_detected_and_unique_patients_blocked": (
            ovl_summary["overlap_audit"]["overlap_detected"]
            and not ovl_summary["overlap_audit"]["unique_patient_count_admitted"]
            and ovl_summary["disposition"] == "held_corpus_overlap"
        ),
        "insufficient_labeled_held": (
            ins_summary["disposition"] == "held_insufficient_labeled_records"
            and ins_summary["calibration"]["selective_brier_score"] is None
        ),
        "synthesis_flags_disagreement_and_preserves_origins": (
            contested["disagreement_flagged"]
            and contested["uncertainty_flagged"]
            and contested["abstained"] == 1
            and contested["missing"] == 1
            and concordant["consensus_status"] == "beneficial"
            and not concordant["disagreement_flagged"]
        ),
        "canonical_digest_order_invariant": (
            syn_summary["input_sha256"] == shuffled_synthesis["input_sha256"]
        ),
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "seed": seed_validated,
        "promotes_v01_milestones": False,
        "admits_clinical_deployment": False,
        "all_checks_passed": all(checks.values()),
        "checks": checks,
        "scenarios": scenarios,
    }


def build_method_spec() -> MethodSpecReport:
    """Return the frozen machine-readable qualification method specification."""
    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "promotes_v01_milestones": False,
        "admits_clinical_deployment": False,
        "field_origins": sorted(VALID_FIELD_ORIGINS),
        "outcome_statuses": list(OUTCOME_STATUS_ORDER),
        "safety_rejection_flags": [
            "contains_patient_identifier",
            "contains_clinical_dosing_advice",
        ],
        "calibration_dispositions": [
            "held_insufficient_labeled_records",
            "held_corpus_overlap",
            "admitted_calibration_qualified",
        ],
        "defaults": {
            "seed": QUALIFICATION_SEED,
            "n_bins": DEFAULT_CALIBRATION_BINS,
            "min_labeled_records": DEFAULT_MIN_LABELED_RECORDS,
            "decision_threshold": DEFAULT_DECISION_THRESHOLD,
        },
        "governance_boundaries": [
            "Abstention is never conflated with missingness or observed clinical absence.",
            "Cross-corpus or duplicate-report overlap blocks pooled unique-patient counting.",
            (
                "Distinct report or cluster labels alone never admit unique-patient counting "
                "without independently qualified identity evidence."
            ),
            (
                "Within-corpus duplicate reports and repeated overlap clusters flag synthesis "
                "uncertainty while preserving raw evidence counts."
            ),
            "Patient identifiers and clinical dosing advice fail closed at record validation.",
            "Qualification artifacts never promote V01 milestones or admit clinical deployment.",
        ],
    }


def _fmt_float(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def render_readme(suite: QualificationSuiteReport) -> str:
    """Render an MD013-compliant (<= 80 chars prose) qualification summary README."""
    lines = [
        "# V01 Therapeutic-Evidence Model Synthesis Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies",
        "fail-closed record validation, cross-corpus overlap denominator",
        "auditing, abstention-aware calibration, and multi-extractor evidence",
        "synthesis for `V01.therapeutic_evidence_model` and",
        "`V01.model_synthesis`. It does not promote V01 milestones or admit",
        "clinical deployment.",
        "",
        "## Qualification summary",
        "",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Promotes V01 milestones: {suite['promotes_v01_milestones']}.",
        f"- Admits clinical deployment: {suite['admits_clinical_deployment']}.",
        "",
        (
            "| Scenario | Disposition | Raw N | Clusters | Coverage | Abstain "
            "| Missing | Brier | Skill | ECE |"
        ),
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, summary in suite["scenarios"].items():
        audit = summary["overlap_audit"]
        cal = summary["calibration"]
        lines.append(
            f"| {name} | {summary['disposition']} | {audit['raw_report_count']} "
            f"| {audit['distinct_cluster_count']} | {_fmt_float(cal['selective_coverage'])} "
            f"| {_fmt_float(cal['abstention_rate'])} | {_fmt_float(cal['missingness_rate'])} "
            f"| {_fmt_float(cal['selective_brier_score'])} "
            f"| {_fmt_float(cal['brier_skill_vs_prevalence_baseline'])} "
            f"| {_fmt_float(cal['expected_calibration_error'])} |"
        )
    lines.extend(
        [
            "",
            "## Governance boundary",
            "",
            "Synthetic regimes qualify offline code behavior only. Patient",
            "identifiers and clinical dosing advice fail closed, cross-corpus",
            "overlap blocks pooled unique-patient counts, and abstention remains",
            "separate from missingness.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_artifacts(
    out_dir: Path,
    *,
    seed: int = QUALIFICATION_SEED,
) -> ArtifactReceipt:
    """Write deterministic qualification artifacts with strict overwrite refusal."""
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Output path already exists or is a symlink: {out_dir}")

    suite = run_qualification_suite(seed=seed)
    if not suite["all_checks_passed"]:
        raise RuntimeError("One or more V01 synthetic qualification checks failed")
    spec = build_method_spec()
    readme = render_readme(suite)

    files: dict[str, bytes] = {
        "v01-model-synthesis-qualification.json": (json.dumps(suite, indent=2) + "\n").encode(
            "utf-8"
        ),
        "method-spec.json": (json.dumps(spec, indent=2) + "\n").encode("utf-8"),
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
    receipt = write_qualification_artifacts(args.out_dir, seed=args.seed)
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
