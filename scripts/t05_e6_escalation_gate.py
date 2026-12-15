#!/usr/bin/env python3
"""Offline T05.04/T05.05 E6 vs E4/E5 incremental benchmark and escalation gate.

Scope: offline_synthetic_qualification_only; promotes_t05_results=False;
admits_real_cohorts=False. Pure Python standard library implementation covering
fail-closed out-of-fold paired evaluation of E4_E5_baseline versus E6_multiomics
on identical grouped folds, RMSE, R-squared, Gaussian predictive log-score,
paired fold deltas, exact and Monte Carlo paired sign-flip permutation tests,
full-family Benjamini-Hochberg FDR adjustment preserving held contrasts, and
T05.04/T05.05 escalation and disposition gating.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict, cast

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t05-e6-escalation-2026-12-15"
SCHEMA_VERSION = 1
QUALIFICATION_SEED = 20261215
ARM_BASELINE: Literal["E4_E5_baseline"] = "E4_E5_baseline"
ARM_CANDIDATE: Literal["E6_multiomics"] = "E6_multiomics"

DEFAULT_BH_ALPHA = 0.05
DEFAULT_MIN_REL_RMSE_GAIN = 0.03
DEFAULT_MIN_LOG_SCORE_GAIN = 0.05
DEFAULT_MAX_REL_RMSE_DEGRADATION = 0.02
DEFAULT_MAX_LOG_SCORE_DEGRADATION = 0.05
DEFAULT_SUPPORTING_MIN_REL_RMSE_GAIN = 0.005
DEFAULT_SUPPORTING_MIN_LOG_SCORE_GAIN = 0.01
DEFAULT_EXACT_SIGN_FLIP_MAX_FOLDS = 12
DEFAULT_MC_PERMUTATIONS = 10000
FLOAT_TOLERANCE = 1e-12
LOG_TWO_PI = math.log(2.0 * math.pi)

SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; promotes_t05_results=False; admits_real_cohorts=False"
)

ContrastHoldStatus = Literal[
    "evaluable",
    "held_unpaired_cohort",
    "held_insufficient_support",
    "held_governance_boundary",
]
SignFlipMethod = Literal["exact_sign_flip", "monte_carlo_sign_flip"]
EscalationGateStatus = Literal[
    "admitted_escalation_qualified",
    "held_no_causal_perturbation_plan",
    "held_insufficient_incremental_gain",
    "held_negative_transfer",
]
T0505Disposition = Literal[
    "combine_with_e4_e5_p2",
    "supporting_evidence_only",
    "stop_e6",
]
ScenarioName = Literal[
    "qualified_gain_with_perturbation_governance",
    "qualified_gain_without_perturbation_plan",
    "marginal_gain_bh_held_supporting_only",
    "negative_transfer_blocks_and_stops_e6",
    "null_no_gain_blocks_and_stops_e6",
]

VALID_HOLD_STATUSES: frozenset[str] = frozenset(
    {
        "evaluable",
        "held_unpaired_cohort",
        "held_insufficient_support",
        "held_governance_boundary",
    }
)


class FoldLeakageError(ValueError):
    """Raised when a family or participant identifier appears in multiple folds."""


class PairedOofRecord(TypedDict):
    record_id: str
    fold_id: str
    family_or_participant_ids: list[str]
    y_true: float
    pred_e4_e5: float
    pred_e6: float
    se_e4_e5: float
    se_e6: float


class ValidatedOofDataset(TypedDict):
    arm_baseline: Literal["E4_E5_baseline"]
    arm_candidate: Literal["E6_multiomics"]
    records: list[PairedOofRecord]
    fold_ids: list[str]
    n_observations: int
    n_folds: int
    n_unique_family_or_participant_ids: int
    folds_disjoint_verified: bool
    dataset_sha256: str


class ArmMetrics(TypedDict):
    arm_id: Literal["E4_E5_baseline", "E6_multiomics"]
    oof_rmse: float
    oof_r_squared: float | None
    mean_gaussian_log_score: float


class FoldPairedMetrics(TypedDict):
    fold_id: str
    n_observations: int
    n_family_or_participant_ids: int
    rmse_e4_e5: float
    rmse_e6: float
    delta_rmse: float
    log_score_e4_e5: float
    log_score_e6: float
    delta_log_score: float


class SignFlipResult(TypedDict):
    method: SignFlipMethod
    n_folds: int
    n_permutations: int
    observed_mean_delta: float
    p_value_two_sided: float
    p_value_one_sided_improvement: float


class ContrastEvaluation(TypedDict):
    contrast_id: str
    endpoint_name: str
    hold_status: ContrastHoldStatus
    hold_reason: str | None
    in_bh_family: bool
    n_observations: int
    n_folds: int
    folds_disjoint_verified: bool | None
    dataset_sha256: str | None
    baseline: ArmMetrics | None
    candidate: ArmMetrics | None
    delta_rmse: float | None
    relative_rmse_improvement: float | None
    delta_r_squared: float | None
    delta_log_score: float | None
    mean_fold_delta_rmse: float | None
    mean_fold_delta_log_score: float | None
    fold_metrics: list[FoldPairedMetrics]
    rmse_sign_flip: SignFlipResult | None
    log_score_sign_flip: SignFlipResult | None
    p_value_rmse: float
    p_value_log_score: float
    p_value_gate: float
    q_bh_rmse: float
    q_bh_log_score: float
    q_bh_gate: float
    bh_significant_incremental_gain: bool
    negative_transfer_detected: bool
    supporting_directional_gain: bool


class BHSummary(TypedDict):
    method: Literal["benjamini_hochberg"]
    alpha: float
    family_size: int
    evaluable_count: int
    held_preserved_count: int
    preserves_held_contrasts: bool
    significant_gate_count: int
    min_p_gate: float
    min_q_bh_gate: float


class PerturbationGovernanceSignOff(TypedDict):
    independent_testable_prediction_specified: bool
    feasible_perturbation_assay_plan: bool
    separate_governance_signoff: bool
    causal_claim_restricted_pending_perturbation: bool
    perturbation_plan_id: str | None


class EscalationGateThresholds(TypedDict):
    bh_alpha: float
    min_relative_rmse_gain: float
    min_log_score_gain: float
    max_relative_rmse_degradation: float
    max_log_score_degradation: float
    supporting_min_relative_rmse_gain: float
    supporting_min_log_score_gain: float


class EscalationGateResult(TypedDict):
    scope: str
    promotes_t05_results: Literal[False]
    admits_real_cohorts: Literal[False]
    causal_claim_permitted: Literal[False]
    escalation_gate_status: EscalationGateStatus
    escalation_permitted: bool
    t05_05_disposition: T0505Disposition
    statistically_qualified_incremental_gain: bool
    perturbation_governance_satisfied: bool
    negative_transfer_detected: bool
    qualified_contrast_ids: list[str]
    negative_transfer_contrast_ids: list[str]
    held_contrast_ids: list[str]
    supporting_contrast_ids: list[str]
    blocking_reasons: list[str]
    governance_signoff: PerturbationGovernanceSignOff
    thresholds: EscalationGateThresholds
    bh_summary: BHSummary
    contrasts: list[ContrastEvaluation]


class ScenarioOutcome(TypedDict):
    description: str
    expected_escalation_status: EscalationGateStatus
    observed_escalation_status: EscalationGateStatus
    expected_t05_05_disposition: T0505Disposition
    observed_t05_05_disposition: T0505Disposition
    check_passed: bool
    evaluation: EscalationGateResult


class QualificationSuite(TypedDict):
    schema_version: int
    work_package: str
    milestones: list[str]
    tracks: list[str]
    scope: str
    promotes_t05_results: Literal[False]
    admits_real_cohorts: Literal[False]
    seed: int
    all_checks_passed: bool
    scenarios: dict[ScenarioName, ScenarioOutcome]


class MethodSpec(TypedDict):
    schema_version: int
    work_package: str
    milestones: list[str]
    tracks: list[str]
    scope: str
    promotes_t05_results: Literal[False]
    admits_real_cohorts: Literal[False]
    arms: dict[str, str]
    hold_statuses: list[str]
    escalation_gate_statuses: list[str]
    t05_05_dispositions: list[str]
    thresholds: EscalationGateThresholds
    sign_flip_policy: dict[str, int | str]
    statistical_tests: dict[str, str]
    perturbation_governance_requirements: list[str]


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    promotes_t05_results: Literal[False]
    admits_real_cohorts: Literal[False]
    all_checks_passed: bool
    scenarios_evaluated: list[str]
    artifact_sha256: dict[str, str]


def default_thresholds() -> EscalationGateThresholds:
    """Return the frozen default thresholds for the T05.04/T05.05 gate."""
    return {
        "bh_alpha": DEFAULT_BH_ALPHA,
        "min_relative_rmse_gain": DEFAULT_MIN_REL_RMSE_GAIN,
        "min_log_score_gain": DEFAULT_MIN_LOG_SCORE_GAIN,
        "max_relative_rmse_degradation": DEFAULT_MAX_REL_RMSE_DEGRADATION,
        "max_log_score_degradation": DEFAULT_MAX_LOG_SCORE_DEGRADATION,
        "supporting_min_relative_rmse_gain": DEFAULT_SUPPORTING_MIN_REL_RMSE_GAIN,
        "supporting_min_log_score_gain": DEFAULT_SUPPORTING_MIN_LOG_SCORE_GAIN,
    }


def _require_non_empty_str(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_finite_float(
    value: object,
    field_name: str,
    *,
    strictly_positive: bool = False,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a finite numeric value")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{field_name} must be finite")
    if strictly_positive and numeric <= 0.0:
        raise ValueError(f"{field_name} must be strictly greater than zero")
    return numeric


def _require_bool(value: object, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field_name} must be a boolean")
    return value


def _require_mapping(value: object, field_name: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{field_name} must be a mapping")
    return cast(Mapping[str, object], value)


def _validate_thresholds(thresholds: Mapping[str, object]) -> EscalationGateThresholds:
    bh_alpha = _require_finite_float(
        thresholds.get("bh_alpha"), "thresholds.bh_alpha", strictly_positive=True
    )
    if bh_alpha > 1.0:
        raise ValueError("thresholds.bh_alpha must be <= 1.0")
    min_rel_rmse = _require_finite_float(
        thresholds.get("min_relative_rmse_gain"),
        "thresholds.min_relative_rmse_gain",
    )
    min_log_gain = _require_finite_float(
        thresholds.get("min_log_score_gain"),
        "thresholds.min_log_score_gain",
    )
    max_rel_deg = _require_finite_float(
        thresholds.get("max_relative_rmse_degradation"),
        "thresholds.max_relative_rmse_degradation",
    )
    max_log_deg = _require_finite_float(
        thresholds.get("max_log_score_degradation"),
        "thresholds.max_log_score_degradation",
    )
    supp_rmse = _require_finite_float(
        thresholds.get("supporting_min_relative_rmse_gain"),
        "thresholds.supporting_min_relative_rmse_gain",
    )
    supp_log = _require_finite_float(
        thresholds.get("supporting_min_log_score_gain"),
        "thresholds.supporting_min_log_score_gain",
    )
    if any(
        val < 0.0
        for val in (min_rel_rmse, min_log_gain, max_rel_deg, max_log_deg, supp_rmse, supp_log)
    ):
        raise ValueError("escalation thresholds must be non-negative")
    return {
        "bh_alpha": bh_alpha,
        "min_relative_rmse_gain": min_rel_rmse,
        "min_log_score_gain": min_log_gain,
        "max_relative_rmse_degradation": max_rel_deg,
        "max_log_score_degradation": max_log_deg,
        "supporting_min_relative_rmse_gain": supp_rmse,
        "supporting_min_log_score_gain": supp_log,
    }


def validate_paired_oof_records(
    records: Sequence[Mapping[str, object]],
) -> ValidatedOofDataset:
    """Validate paired out-of-fold E4/E5 vs E6 records fail-closed.

    Enforces unique record identifiers, finite predictions and outcomes,
    strictly positive predictive standard errors, at least two grouped folds,
    and strict disjointness of family_or_participant_ids across folds.
    """
    if isinstance(records, (str, bytes)) or not records:
        raise ValueError("records must be a non-empty sequence of paired OOF mappings")

    validated: list[PairedOofRecord] = []
    seen_record_ids: set[str] = set()
    unit_to_fold: dict[str, str] = {}
    fold_ids_set: set[str] = set()

    for idx, raw_entry in enumerate(records):
        raw_row = _require_mapping(raw_entry, f"record[{idx}]")
        record_id = _require_non_empty_str(raw_row.get("record_id"), f"record[{idx}].record_id")
        if record_id in seen_record_ids:
            raise ValueError(f"Duplicate record_id: {record_id}")
        seen_record_ids.add(record_id)

        fold_id = _require_non_empty_str(raw_row.get("fold_id"), f"record[{idx}].fold_id")
        fold_ids_set.add(fold_id)

        raw_units = raw_row.get("family_or_participant_ids")
        if not isinstance(raw_units, Sequence) or isinstance(raw_units, (str, bytes)):
            raise ValueError(
                f"record[{idx}].family_or_participant_ids must be a non-empty sequence of strings"
            )
        unit_seq = cast(Sequence[object], raw_units)
        if not unit_seq:
            raise ValueError(
                f"record[{idx}].family_or_participant_ids must be a non-empty sequence of strings"
            )
        record_units: list[str] = []
        seen_in_record: set[str] = set()
        for unit_idx, raw_unit in enumerate(unit_seq):
            unit_id = _require_non_empty_str(
                raw_unit,
                f"record[{idx}].family_or_participant_ids[{unit_idx}]",
            )
            if unit_id in seen_in_record:
                raise ValueError(
                    f"Duplicate family_or_participant_id '{unit_id}' in record '{record_id}'"
                )
            seen_in_record.add(unit_id)
            prev_fold = unit_to_fold.get(unit_id)
            if prev_fold is not None and prev_fold != fold_id:
                raise FoldLeakageError(
                    f"Grouped fold leakage: family_or_participant_id '{unit_id}' "
                    f"appears in both fold '{prev_fold}' and fold '{fold_id}'"
                )
            unit_to_fold[unit_id] = fold_id
            record_units.append(unit_id)

        y_true = _require_finite_float(raw_row.get("y_true"), f"record[{idx}].y_true")
        pred_e4_e5 = _require_finite_float(raw_row.get("pred_e4_e5"), f"record[{idx}].pred_e4_e5")
        pred_e6 = _require_finite_float(raw_row.get("pred_e6"), f"record[{idx}].pred_e6")
        se_e4_e5 = _require_finite_float(
            raw_row.get("se_e4_e5"),
            f"record[{idx}].se_e4_e5",
            strictly_positive=True,
        )
        se_e6 = _require_finite_float(
            raw_row.get("se_e6"),
            f"record[{idx}].se_e6",
            strictly_positive=True,
        )

        validated.append(
            {
                "record_id": record_id,
                "fold_id": fold_id,
                "family_or_participant_ids": sorted(record_units),
                "y_true": y_true,
                "pred_e4_e5": pred_e4_e5,
                "pred_e6": pred_e6,
                "se_e4_e5": se_e4_e5,
                "se_e6": se_e6,
            }
        )

    fold_ids = sorted(fold_ids_set)
    if len(fold_ids) < 2:
        raise ValueError("At least 2 distinct grouped folds are required for paired evaluation")

    canonical = sorted(validated, key=lambda item: (item["fold_id"], item["record_id"]))
    digest = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    return {
        "arm_baseline": ARM_BASELINE,
        "arm_candidate": ARM_CANDIDATE,
        "records": canonical,
        "fold_ids": fold_ids,
        "n_observations": len(canonical),
        "n_folds": len(fold_ids),
        "n_unique_family_or_participant_ids": len(unit_to_fold),
        "folds_disjoint_verified": True,
        "dataset_sha256": digest,
    }


def compute_rmse(y_true: Sequence[float], y_pred: Sequence[float]) -> float:
    """Compute root mean squared error over paired finite vectors."""
    if not y_true or len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must be non-empty sequences of equal length")
    sq_err = sum((yt - yp) ** 2 for yt, yp in zip(y_true, y_pred, strict=True))
    return math.sqrt(sq_err / len(y_true))


def compute_r_squared(y_true: Sequence[float], y_pred: Sequence[float]) -> float | None:
    """Compute out-of-fold coefficient of determination, or None if y_true is constant."""
    if not y_true or len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must be non-empty sequences of equal length")
    mean_y = sum(y_true) / len(y_true)
    tss = sum((yt - mean_y) ** 2 for yt in y_true)
    if tss <= FLOAT_TOLERANCE:
        return None
    rss = sum((yt - yp) ** 2 for yt, yp in zip(y_true, y_pred, strict=True))
    return 1.0 - (rss / tss)


def compute_gaussian_log_score(
    y_true: Sequence[float],
    y_pred: Sequence[float],
    se: Sequence[float],
) -> float:
    """Compute mean Gaussian predictive log-score (higher is better)."""
    if not y_true or len(y_true) != len(y_pred) or len(y_true) != len(se):
        raise ValueError("y_true, y_pred, and se must be non-empty sequences of equal length")
    total = 0.0
    for yt, yp, sigma in zip(y_true, y_pred, se, strict=True):
        if sigma <= 0.0 or not math.isfinite(sigma):
            raise ValueError("Predictive standard error must be finite and strictly positive")
        z = (yt - yp) / sigma
        total += -0.5 * (LOG_TWO_PI + 2.0 * math.log(sigma) + z * z)
    return total / len(y_true)


def paired_sign_flip_pvalue(
    fold_deltas: Sequence[float],
    *,
    higher_is_better: bool,
    exact_max_folds: int = DEFAULT_EXACT_SIGN_FLIP_MAX_FOLDS,
    n_mc_permutations: int = DEFAULT_MC_PERMUTATIONS,
    seed: int = QUALIFICATION_SEED,
) -> SignFlipResult:
    """Compute exact or Monte Carlo paired fold sign-flip permutation p-values.

    Uses exact enumeration over all 2^K sign assignments when K <= exact_max_folds,
    and deterministic seeded Monte Carlo sign-flip sampling with Phipson-Smyth
    validity adjustment when K > exact_max_folds.
    """
    n_folds = len(fold_deltas)
    if n_folds < 2:
        raise ValueError("paired_sign_flip_pvalue requires at least 2 fold deltas")
    if exact_max_folds < 2:
        raise ValueError("exact_max_folds must be >= 2")
    if n_mc_permutations < 1:
        raise ValueError("n_mc_permutations must be >= 1")

    deltas = [
        _require_finite_float(val, f"fold_deltas[{idx}]") for idx, val in enumerate(fold_deltas)
    ]
    obs_mean_delta = sum(deltas) / n_folds
    improvements = [d if higher_is_better else -d for d in deltas]
    obs_sum = sum(improvements)

    if all(abs(d) <= FLOAT_TOLERANCE for d in improvements):
        method: SignFlipMethod = (
            "exact_sign_flip" if n_folds <= exact_max_folds else "monte_carlo_sign_flip"
        )
        n_perms = (1 << n_folds) if method == "exact_sign_flip" else n_mc_permutations
        return {
            "method": method,
            "n_folds": n_folds,
            "n_permutations": n_perms,
            "observed_mean_delta": obs_mean_delta,
            "p_value_two_sided": 1.0,
            "p_value_one_sided_improvement": 1.0,
        }

    if n_folds <= exact_max_folds:
        sums: list[float] = [0.0]
        for value in improvements:
            sums = [acc + value for acc in sums] + [acc - value for acc in sums]
        total = len(sums)
        abs_obs = abs(obs_sum)
        two_sided_hits = sum(1 for val in sums if abs(val) >= abs_obs - FLOAT_TOLERANCE)
        one_sided_hits = sum(1 for val in sums if val >= obs_sum - FLOAT_TOLERANCE)
        return {
            "method": "exact_sign_flip",
            "n_folds": n_folds,
            "n_permutations": total,
            "observed_mean_delta": obs_mean_delta,
            "p_value_two_sided": two_sided_hits / total,
            "p_value_one_sided_improvement": one_sided_hits / total,
        }

    rng = random.Random(seed)
    abs_obs = abs(obs_sum)
    two_sided_hits = 0
    one_sided_hits = 0
    for _ in range(n_mc_permutations):
        perm_sum = 0.0
        for value in improvements:
            perm_sum += value if rng.getrandbits(1) else -value
        if abs(perm_sum) >= abs_obs - FLOAT_TOLERANCE:
            two_sided_hits += 1
        if perm_sum >= obs_sum - FLOAT_TOLERANCE:
            one_sided_hits += 1

    return {
        "method": "monte_carlo_sign_flip",
        "n_folds": n_folds,
        "n_permutations": n_mc_permutations,
        "observed_mean_delta": obs_mean_delta,
        "p_value_two_sided": (1 + two_sided_hits) / (1 + n_mc_permutations),
        "p_value_one_sided_improvement": (1 + one_sided_hits) / (1 + n_mc_permutations),
    }


def benjamini_hochberg_adjust(p_values: Sequence[float]) -> list[float]:
    """Compute step-up Benjamini-Hochberg adjusted q-values across the full family."""
    if not p_values:
        raise ValueError("p_values must be non-empty")
    validated: list[float] = []
    for idx, val in enumerate(p_values):
        p = _require_finite_float(val, f"p_values[{idx}]")
        if p < 0.0 or p > 1.0:
            raise ValueError(f"p_values[{idx}] must lie in [0.0, 1.0]")
        validated.append(p)

    m = len(validated)
    order = sorted(range(m), key=lambda idx: (validated[idx], idx))
    adjusted = [1.0] * m
    running_min = 1.0
    for rank in range(m, 0, -1):
        original_idx = order[rank - 1]
        raw_q = validated[original_idx] * m / rank
        running_min = min(running_min, raw_q, 1.0)
        adjusted[original_idx] = running_min
    return adjusted


def validate_perturbation_governance(
    signoff: Mapping[str, object],
) -> PerturbationGovernanceSignOff:
    """Validate separate T05.04 perturbation-governance sign-off flags fail-closed."""
    signoff_map = _require_mapping(signoff, "governance_signoff")
    indep = _require_bool(
        signoff_map.get("independent_testable_prediction_specified"),
        "governance_signoff.independent_testable_prediction_specified",
    )
    feasible = _require_bool(
        signoff_map.get("feasible_perturbation_assay_plan"),
        "governance_signoff.feasible_perturbation_assay_plan",
    )
    separate = _require_bool(
        signoff_map.get("separate_governance_signoff"),
        "governance_signoff.separate_governance_signoff",
    )
    restricted = _require_bool(
        signoff_map.get("causal_claim_restricted_pending_perturbation"),
        "governance_signoff.causal_claim_restricted_pending_perturbation",
    )
    raw_plan_id = signoff_map.get("perturbation_plan_id")
    plan_id: str | None
    if raw_plan_id is None:
        plan_id = None
    else:
        plan_id = _require_non_empty_str(raw_plan_id, "governance_signoff.perturbation_plan_id")
    return {
        "independent_testable_prediction_specified": indep,
        "feasible_perturbation_assay_plan": feasible,
        "separate_governance_signoff": separate,
        "causal_claim_restricted_pending_perturbation": restricted,
        "perturbation_plan_id": plan_id,
    }


def _evaluate_evaluable_contrast(
    contrast_id: str,
    endpoint_name: str,
    records: Sequence[Mapping[str, object]],
    *,
    exact_max_folds: int,
    n_mc_permutations: int,
    seed: int,
) -> ContrastEvaluation:
    dataset = validate_paired_oof_records(records)
    rows = dataset["records"]

    y_all = [r["y_true"] for r in rows]
    pred_base_all = [r["pred_e4_e5"] for r in rows]
    pred_e6_all = [r["pred_e6"] for r in rows]
    se_base_all = [r["se_e4_e5"] for r in rows]
    se_e6_all = [r["se_e6"] for r in rows]

    rmse_base = compute_rmse(y_all, pred_base_all)
    rmse_e6 = compute_rmse(y_all, pred_e6_all)
    r2_base = compute_r_squared(y_all, pred_base_all)
    r2_e6 = compute_r_squared(y_all, pred_e6_all)
    log_base = compute_gaussian_log_score(y_all, pred_base_all, se_base_all)
    log_e6 = compute_gaussian_log_score(y_all, pred_e6_all, se_e6_all)

    by_fold: dict[str, list[PairedOofRecord]] = {fid: [] for fid in dataset["fold_ids"]}
    for row in rows:
        by_fold[row["fold_id"]].append(row)

    fold_metrics: list[FoldPairedMetrics] = []
    fold_delta_rmse: list[float] = []
    fold_delta_log: list[float] = []
    for fid in dataset["fold_ids"]:
        f_rows = by_fold[fid]
        fy = [r["y_true"] for r in f_rows]
        fp_base = [r["pred_e4_e5"] for r in f_rows]
        fp_e6 = [r["pred_e6"] for r in f_rows]
        fs_base = [r["se_e4_e5"] for r in f_rows]
        fs_e6 = [r["se_e6"] for r in f_rows]
        f_units = {uid for r in f_rows for uid in r["family_or_participant_ids"]}

        f_rmse_base = compute_rmse(fy, fp_base)
        f_rmse_e6 = compute_rmse(fy, fp_e6)
        f_log_base = compute_gaussian_log_score(fy, fp_base, fs_base)
        f_log_e6 = compute_gaussian_log_score(fy, fp_e6, fs_e6)
        d_rmse = f_rmse_e6 - f_rmse_base
        d_log = f_log_e6 - f_log_base

        fold_delta_rmse.append(d_rmse)
        fold_delta_log.append(d_log)
        fold_metrics.append(
            {
                "fold_id": fid,
                "n_observations": len(f_rows),
                "n_family_or_participant_ids": len(f_units),
                "rmse_e4_e5": f_rmse_base,
                "rmse_e6": f_rmse_e6,
                "delta_rmse": d_rmse,
                "log_score_e4_e5": f_log_base,
                "log_score_e6": f_log_e6,
                "delta_log_score": d_log,
            }
        )

    rmse_sf = paired_sign_flip_pvalue(
        fold_delta_rmse,
        higher_is_better=False,
        exact_max_folds=exact_max_folds,
        n_mc_permutations=n_mc_permutations,
        seed=seed,
    )
    log_sf = paired_sign_flip_pvalue(
        fold_delta_log,
        higher_is_better=True,
        exact_max_folds=exact_max_folds,
        n_mc_permutations=n_mc_permutations,
        seed=seed + 1009,
    )

    delta_rmse = rmse_e6 - rmse_base
    rel_rmse_imp = (rmse_base - rmse_e6) / rmse_base if rmse_base > FLOAT_TOLERANCE else None
    delta_r2 = (r2_e6 - r2_base) if (r2_e6 is not None and r2_base is not None) else None
    delta_log = log_e6 - log_base
    p_rmse = rmse_sf["p_value_two_sided"]
    p_log = log_sf["p_value_two_sided"]

    return {
        "contrast_id": contrast_id,
        "endpoint_name": endpoint_name,
        "hold_status": "evaluable",
        "hold_reason": None,
        "in_bh_family": True,
        "n_observations": dataset["n_observations"],
        "n_folds": dataset["n_folds"],
        "folds_disjoint_verified": dataset["folds_disjoint_verified"],
        "dataset_sha256": dataset["dataset_sha256"],
        "baseline": {
            "arm_id": ARM_BASELINE,
            "oof_rmse": rmse_base,
            "oof_r_squared": r2_base,
            "mean_gaussian_log_score": log_base,
        },
        "candidate": {
            "arm_id": ARM_CANDIDATE,
            "oof_rmse": rmse_e6,
            "oof_r_squared": r2_e6,
            "mean_gaussian_log_score": log_e6,
        },
        "delta_rmse": delta_rmse,
        "relative_rmse_improvement": rel_rmse_imp,
        "delta_r_squared": delta_r2,
        "delta_log_score": delta_log,
        "mean_fold_delta_rmse": rmse_sf["observed_mean_delta"],
        "mean_fold_delta_log_score": log_sf["observed_mean_delta"],
        "fold_metrics": fold_metrics,
        "rmse_sign_flip": rmse_sf,
        "log_score_sign_flip": log_sf,
        "p_value_rmse": p_rmse,
        "p_value_log_score": p_log,
        "p_value_gate": max(p_rmse, p_log),
        "q_bh_rmse": 1.0,
        "q_bh_log_score": 1.0,
        "q_bh_gate": 1.0,
        "bh_significant_incremental_gain": False,
        "negative_transfer_detected": False,
        "supporting_directional_gain": False,
    }


def _build_held_contrast(
    contrast_id: str,
    endpoint_name: str,
    hold_status: ContrastHoldStatus,
    hold_reason: str,
    records: Sequence[Mapping[str, object]],
) -> ContrastEvaluation:
    dataset_sha: str | None = None
    n_obs = 0
    n_folds = 0
    disjoint_verified: bool | None = None
    if records:
        validated = validate_paired_oof_records(records)
        dataset_sha = validated["dataset_sha256"]
        n_obs = validated["n_observations"]
        n_folds = validated["n_folds"]
        disjoint_verified = validated["folds_disjoint_verified"]

    return {
        "contrast_id": contrast_id,
        "endpoint_name": endpoint_name,
        "hold_status": hold_status,
        "hold_reason": hold_reason,
        "in_bh_family": True,
        "n_observations": n_obs,
        "n_folds": n_folds,
        "folds_disjoint_verified": disjoint_verified,
        "dataset_sha256": dataset_sha,
        "baseline": None,
        "candidate": None,
        "delta_rmse": None,
        "relative_rmse_improvement": None,
        "delta_r_squared": None,
        "delta_log_score": None,
        "mean_fold_delta_rmse": None,
        "mean_fold_delta_log_score": None,
        "fold_metrics": [],
        "rmse_sign_flip": None,
        "log_score_sign_flip": None,
        "p_value_rmse": 1.0,
        "p_value_log_score": 1.0,
        "p_value_gate": 1.0,
        "q_bh_rmse": 1.0,
        "q_bh_log_score": 1.0,
        "q_bh_gate": 1.0,
        "bh_significant_incremental_gain": False,
        "negative_transfer_detected": False,
        "supporting_directional_gain": False,
    }


def evaluate_escalation_gate(
    contrasts: Sequence[Mapping[str, object]],
    governance_signoff: Mapping[str, object],
    *,
    thresholds: Mapping[str, object] | None = None,
    exact_max_folds: int = DEFAULT_EXACT_SIGN_FLIP_MAX_FOLDS,
    n_mc_permutations: int = DEFAULT_MC_PERMUTATIONS,
    seed: int = QUALIFICATION_SEED,
) -> EscalationGateResult:
    """Evaluate E6 vs E4/E5 nested incremental gain and enforce T05.04/T05.05 gates.

    Preserves all held contrasts in the full-family Benjamini-Hochberg denominator,
    blocks ATAC/proteomics/network escalation unless both statistically qualified
    incremental gain (without negative transfer) and separate perturbation
    governance sign-off are present, and emits the T05.05 disposition.
    """
    if isinstance(contrasts, (str, bytes)) or not contrasts:
        raise ValueError("contrasts must be a non-empty sequence of contrast mappings")

    resolved_thresholds = (
        default_thresholds() if thresholds is None else _validate_thresholds(thresholds)
    )
    validated_gov = validate_perturbation_governance(governance_signoff)

    evaluations: list[ContrastEvaluation] = []
    seen_ids: set[str] = set()
    evaluable_count = 0
    held_contrast_ids: list[str] = []

    for idx, raw_contrast_entry in enumerate(contrasts):
        raw_contrast = _require_mapping(raw_contrast_entry, f"contrasts[{idx}]")
        contrast_id = _require_non_empty_str(
            raw_contrast.get("contrast_id"), f"contrasts[{idx}].contrast_id"
        )
        if contrast_id in seen_ids:
            raise ValueError(f"Duplicate contrast_id: {contrast_id}")
        seen_ids.add(contrast_id)

        endpoint_name = _require_non_empty_str(
            raw_contrast.get("endpoint_name"), f"contrasts[{idx}].endpoint_name"
        )
        raw_status = _require_non_empty_str(
            raw_contrast.get("hold_status", "evaluable"),
            f"contrasts[{idx}].hold_status",
        )
        if raw_status not in VALID_HOLD_STATUSES:
            raise ValueError(f"Invalid hold_status '{raw_status}' for contrast '{contrast_id}'")
        hold_status = cast(ContrastHoldStatus, raw_status)

        raw_records = raw_contrast.get("records", [])
        if not isinstance(raw_records, Sequence) or isinstance(raw_records, (str, bytes)):
            raise ValueError(f"contrasts[{idx}].records must be a sequence")
        records_seq = cast(Sequence[Mapping[str, object]], raw_records)

        if hold_status == "evaluable":
            evaluable_count += 1
            ev = _evaluate_evaluable_contrast(
                contrast_id,
                endpoint_name,
                records_seq,
                exact_max_folds=exact_max_folds,
                n_mc_permutations=n_mc_permutations,
                seed=seed + idx * 31,
            )
            evaluations.append(ev)
        else:
            hold_reason = _require_non_empty_str(
                raw_contrast.get("hold_reason"),
                f"contrasts[{idx}].hold_reason",
            )
            held_contrast_ids.append(contrast_id)
            evaluations.append(
                _build_held_contrast(
                    contrast_id,
                    endpoint_name,
                    hold_status,
                    hold_reason,
                    records_seq,
                )
            )

    q_rmse_all = benjamini_hochberg_adjust([c["p_value_rmse"] for c in evaluations])
    q_log_all = benjamini_hochberg_adjust([c["p_value_log_score"] for c in evaluations])
    q_gate_all = benjamini_hochberg_adjust([c["p_value_gate"] for c in evaluations])

    qualified_ids: list[str] = []
    negative_ids: list[str] = []
    supporting_ids: list[str] = []

    alpha = resolved_thresholds["bh_alpha"]
    min_rel_rmse = resolved_thresholds["min_relative_rmse_gain"]
    min_log_gain = resolved_thresholds["min_log_score_gain"]
    max_rel_deg = resolved_thresholds["max_relative_rmse_degradation"]
    max_log_deg = resolved_thresholds["max_log_score_degradation"]
    supp_rmse = resolved_thresholds["supporting_min_relative_rmse_gain"]
    supp_log = resolved_thresholds["supporting_min_log_score_gain"]

    for item, q_rmse, q_log, q_gate in zip(
        evaluations, q_rmse_all, q_log_all, q_gate_all, strict=True
    ):
        item["q_bh_rmse"] = q_rmse
        item["q_bh_log_score"] = q_log
        item["q_bh_gate"] = q_gate

        if item["hold_status"] != "evaluable":
            continue

        delta_rmse = item["delta_rmse"]
        rel_rmse = item["relative_rmse_improvement"]
        delta_log = item["delta_log_score"]
        mean_fold_delta_rmse = item["mean_fold_delta_rmse"]
        mean_fold_delta_log = item["mean_fold_delta_log_score"]
        rmse_sf = item["rmse_sign_flip"]
        log_sf = item["log_score_sign_flip"]
        assert (
            delta_rmse is not None
            and delta_log is not None
            and mean_fold_delta_rmse is not None
            and mean_fold_delta_log is not None
            and rmse_sf is not None
            and log_sf is not None
        )

        neg_transfer = (
            (rel_rmse is not None and rel_rmse < -max_rel_deg - FLOAT_TOLERANCE)
            or (delta_log < -max_log_deg - FLOAT_TOLERANCE)
            or (mean_fold_delta_rmse > FLOAT_TOLERANCE and q_rmse <= alpha + FLOAT_TOLERANCE)
            or (mean_fold_delta_log < -FLOAT_TOLERANCE and q_log <= alpha + FLOAT_TOLERANCE)
        )
        item["negative_transfer_detected"] = neg_transfer
        if neg_transfer:
            negative_ids.append(item["contrast_id"])
            continue

        pooled_directional_improvement = (
            delta_rmse < -FLOAT_TOLERANCE and delta_log > FLOAT_TOLERANCE
        )
        fold_directional_improvement = (
            mean_fold_delta_rmse < -FLOAT_TOLERANCE and mean_fold_delta_log > FLOAT_TOLERANCE
        )
        qualified = (
            rel_rmse is not None
            and pooled_directional_improvement
            and rel_rmse >= min_rel_rmse - FLOAT_TOLERANCE
            and delta_log >= min_log_gain - FLOAT_TOLERANCE
            and fold_directional_improvement
            and rmse_sf["p_value_one_sided_improvement"] <= alpha + FLOAT_TOLERANCE
            and log_sf["p_value_one_sided_improvement"] <= alpha + FLOAT_TOLERANCE
            and q_gate <= alpha + FLOAT_TOLERANCE
        )
        item["bh_significant_incremental_gain"] = qualified
        if qualified:
            qualified_ids.append(item["contrast_id"])
            continue

        supporting = (
            rel_rmse is not None
            and pooled_directional_improvement
            and rel_rmse >= supp_rmse - FLOAT_TOLERANCE
            and delta_log >= supp_log - FLOAT_TOLERANCE
            and fold_directional_improvement
        )
        item["supporting_directional_gain"] = supporting
        if supporting:
            supporting_ids.append(item["contrast_id"])

    gov_satisfied = (
        validated_gov["independent_testable_prediction_specified"]
        and validated_gov["feasible_perturbation_assay_plan"]
        and validated_gov["separate_governance_signoff"]
        and validated_gov["causal_claim_restricted_pending_perturbation"]
        and validated_gov["perturbation_plan_id"] is not None
    )

    blocking_reasons: list[str] = []
    if negative_ids:
        blocking_reasons.append(
            "Negative transfer detected in contrast(s): " + ", ".join(negative_ids)
        )
    if not qualified_ids:
        blocking_reasons.append(
            "No evaluable contrast achieved full-family BH-qualified incremental RMSE "
            "and Gaussian predictive log-score gain over E4_E5_baseline"
        )
    if not gov_satisfied:
        missing_flags: list[str] = []
        if not validated_gov["independent_testable_prediction_specified"]:
            missing_flags.append("independent_testable_prediction_specified")
        if not validated_gov["feasible_perturbation_assay_plan"]:
            missing_flags.append("feasible_perturbation_assay_plan")
        if not validated_gov["separate_governance_signoff"]:
            missing_flags.append("separate_governance_signoff")
        if not validated_gov["causal_claim_restricted_pending_perturbation"]:
            missing_flags.append("causal_claim_restricted_pending_perturbation")
        if validated_gov["perturbation_plan_id"] is None:
            missing_flags.append("perturbation_plan_id")
        blocking_reasons.append(
            "Separate T05.04 perturbation governance incomplete; missing: "
            + ", ".join(missing_flags)
        )

    escalation_status: EscalationGateStatus
    disposition: T0505Disposition
    escalation_permitted = False

    if negative_ids:
        escalation_status = "held_negative_transfer"
        disposition = "stop_e6"
    elif not qualified_ids:
        escalation_status = "held_insufficient_incremental_gain"
        disposition = "supporting_evidence_only" if supporting_ids else "stop_e6"
    elif not gov_satisfied:
        escalation_status = "held_no_causal_perturbation_plan"
        disposition = "combine_with_e4_e5_p2"
    else:
        escalation_status = "admitted_escalation_qualified"
        escalation_permitted = True
        disposition = "combine_with_e4_e5_p2"

    bh_summary: BHSummary = {
        "method": "benjamini_hochberg",
        "alpha": alpha,
        "family_size": len(evaluations),
        "evaluable_count": evaluable_count,
        "held_preserved_count": len(held_contrast_ids),
        "preserves_held_contrasts": True,
        "significant_gate_count": len(qualified_ids),
        "min_p_gate": min(c["p_value_gate"] for c in evaluations),
        "min_q_bh_gate": min(c["q_bh_gate"] for c in evaluations),
    }

    return {
        "scope": SCOPE_NOTICE,
        "promotes_t05_results": False,
        "admits_real_cohorts": False,
        "causal_claim_permitted": False,
        "escalation_gate_status": escalation_status,
        "escalation_permitted": escalation_permitted,
        "t05_05_disposition": disposition,
        "statistically_qualified_incremental_gain": bool(qualified_ids) and not bool(negative_ids),
        "perturbation_governance_satisfied": gov_satisfied,
        "negative_transfer_detected": bool(negative_ids),
        "qualified_contrast_ids": qualified_ids,
        "negative_transfer_contrast_ids": negative_ids,
        "held_contrast_ids": held_contrast_ids,
        "supporting_contrast_ids": supporting_ids,
        "blocking_reasons": blocking_reasons,
        "governance_signoff": validated_gov,
        "thresholds": resolved_thresholds,
        "bh_summary": bh_summary,
        "contrasts": evaluations,
    }


def _generate_synthetic_oof_records(
    *,
    rng: random.Random,
    prefix: str,
    n_folds: int,
    per_fold: int,
    base_error_sd: float,
    e6_error_scale: float,
    e6_extra_noise_sd: float,
    se_e4_e5: float,
    se_e6: float,
) -> list[dict[str, object]]:
    """Generate deterministic paired OOF records with strictly disjoint grouped folds."""
    records: list[dict[str, object]] = []
    for fold_idx in range(n_folds):
        fold_id = f"fold_{fold_idx:02d}"
        for obs_idx in range(per_fold):
            signal = rng.gauss(0.0, 2.5)
            base_err = rng.gauss(0.0, base_error_sd)
            e6_err = base_err * e6_error_scale + rng.gauss(0.0, e6_extra_noise_sd)
            y_true = signal + base_err
            pred_base = signal
            pred_e6 = y_true - e6_err
            fam_id = f"{prefix}_fam_f{fold_idx:02d}_u{obs_idx:02d}"
            part_id = f"{prefix}_part_f{fold_idx:02d}_u{obs_idx:02d}"
            records.append(
                {
                    "record_id": f"{prefix}_r{fold_idx:02d}_{obs_idx:02d}",
                    "fold_id": fold_id,
                    "family_or_participant_ids": [fam_id, part_id],
                    "y_true": round(y_true, 6),
                    "pred_e4_e5": round(pred_base, 6),
                    "pred_e6": round(pred_e6, 6),
                    "se_e4_e5": se_e4_e5,
                    "se_e6": se_e6,
                }
            )
    return records


def _build_standard_family(
    *,
    seed: int,
    primary_e6_error_scale: float,
    primary_e6_extra_noise_sd: float,
    primary_se_e6: float,
    secondary_e6_extra_noise_sd: float = 0.02,
    secondary_se_e6: float = 1.0,
) -> list[dict[str, object]]:
    """Build a 4-contrast family (3 evaluable + 1 held contrast preserved in BH)."""
    rng = random.Random(seed)
    c1 = _generate_synthetic_oof_records(
        rng=rng,
        prefix="ep1",
        n_folds=10,
        per_fold=6,
        base_error_sd=1.0,
        e6_error_scale=primary_e6_error_scale,
        e6_extra_noise_sd=primary_e6_extra_noise_sd,
        se_e4_e5=1.0,
        se_e6=primary_se_e6,
    )
    c2 = _generate_synthetic_oof_records(
        rng=rng,
        prefix="ep2",
        n_folds=10,
        per_fold=6,
        base_error_sd=1.0,
        e6_error_scale=1.0,
        e6_extra_noise_sd=secondary_e6_extra_noise_sd,
        se_e4_e5=1.0,
        se_e6=secondary_se_e6,
    )
    c3 = _generate_synthetic_oof_records(
        rng=rng,
        prefix="ep3",
        n_folds=10,
        per_fold=6,
        base_error_sd=1.0,
        e6_error_scale=1.0,
        e6_extra_noise_sd=0.02,
        se_e4_e5=1.0,
        se_e6=1.0,
    )
    return [
        {
            "contrast_id": "e6_primary_expression_module",
            "endpoint_name": "Primary expression module residual",
            "hold_status": "evaluable",
            "records": c1,
        },
        {
            "contrast_id": "e6_secondary_splicing_axis",
            "endpoint_name": "Secondary splicing axis",
            "hold_status": "evaluable",
            "records": c2,
        },
        {
            "contrast_id": "e6_tertiary_pathway_axis",
            "endpoint_name": "Tertiary pathway activity",
            "hold_status": "evaluable",
            "records": c3,
        },
        {
            "contrast_id": "e6_held_unpaired_cohort_contrast",
            "endpoint_name": "Unpaired disease-level RNA cohort",
            "hold_status": "held_unpaired_cohort",
            "hold_reason": (
                "No verified participant-specimen pairing; retained in BH family "
                "denominator at p=1.0"
            ),
            "records": [],
        },
    ]


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuite:
    """Run all five deterministic offline T05.04/T05.05 synthetic scenarios."""
    approved_gov: dict[str, object] = {
        "independent_testable_prediction_specified": True,
        "feasible_perturbation_assay_plan": True,
        "separate_governance_signoff": True,
        "causal_claim_restricted_pending_perturbation": True,
        "perturbation_plan_id": "SYNTH-T0504-E7-PLAN-001",
    }
    missing_gov: dict[str, object] = {
        "independent_testable_prediction_specified": True,
        "feasible_perturbation_assay_plan": False,
        "separate_governance_signoff": False,
        "causal_claim_restricted_pending_perturbation": True,
        "perturbation_plan_id": None,
    }

    configs: list[
        tuple[
            ScenarioName,
            str,
            list[dict[str, object]],
            dict[str, object],
            EscalationGateStatus,
            T0505Disposition,
        ]
    ] = [
        (
            "qualified_gain_with_perturbation_governance",
            (
                "E6 delivers strong BH-qualified RMSE and log-score gain across "
                "10 disjoint folds with full separate perturbation governance."
            ),
            _build_standard_family(
                seed=seed + 1,
                primary_e6_error_scale=0.68,
                primary_e6_extra_noise_sd=0.05,
                primary_se_e6=0.70,
            ),
            approved_gov,
            "admitted_escalation_qualified",
            "combine_with_e4_e5_p2",
        ),
        (
            "qualified_gain_without_perturbation_plan",
            (
                "E6 delivers BH-qualified incremental gain for E4/E5 P2 combination "
                "but escalation is blocked without separate perturbation governance."
            ),
            _build_standard_family(
                seed=seed + 2,
                primary_e6_error_scale=0.68,
                primary_e6_extra_noise_sd=0.05,
                primary_se_e6=0.70,
            ),
            missing_gov,
            "held_no_causal_perturbation_plan",
            "combine_with_e4_e5_p2",
        ),
        (
            "marginal_gain_bh_held_supporting_only",
            (
                "Modest non-negative directional gain below strict escalation and "
                "full-family BH criteria yields supporting_evidence_only."
            ),
            _build_standard_family(
                seed=seed + 3,
                primary_e6_error_scale=0.93,
                primary_e6_extra_noise_sd=0.22,
                primary_se_e6=0.95,
            ),
            approved_gov,
            "held_insufficient_incremental_gain",
            "supporting_evidence_only",
        ),
        (
            "negative_transfer_blocks_and_stops_e6",
            (
                "Noisy E6 features degrade RMSE and predictive log-score relative "
                "to E4/E5, triggering held_negative_transfer and stop_e6."
            ),
            _build_standard_family(
                seed=seed + 4,
                primary_e6_error_scale=1.0,
                primary_e6_extra_noise_sd=0.55,
                primary_se_e6=1.15,
            ),
            approved_gov,
            "held_negative_transfer",
            "stop_e6",
        ),
        (
            "null_no_gain_blocks_and_stops_e6",
            (
                "Null E6 predictions match E4/E5 baseline with no directional "
                "gain, blocking escalation and emitting stop_e6."
            ),
            _build_standard_family(
                seed=seed + 5,
                primary_e6_error_scale=1.0,
                primary_e6_extra_noise_sd=0.01,
                primary_se_e6=1.0,
            ),
            approved_gov,
            "held_insufficient_incremental_gain",
            "stop_e6",
        ),
    ]

    scenarios: dict[ScenarioName, ScenarioOutcome] = {}
    all_passed = True
    for idx, (name, desc, family, gov, exp_status, exp_disp) in enumerate(configs):
        ev = evaluate_escalation_gate(family, gov, seed=seed + idx * 100)
        passed = (
            ev["escalation_gate_status"] == exp_status
            and ev["t05_05_disposition"] == exp_disp
            and ev["bh_summary"]["preserves_held_contrasts"]
            and ev["bh_summary"]["held_preserved_count"] == 1
            and ev["bh_summary"]["family_size"] == 4
            and not ev["promotes_t05_results"]
            and not ev["admits_real_cohorts"]
            and not ev["causal_claim_permitted"]
        )
        all_passed = all_passed and passed
        scenarios[name] = {
            "description": desc,
            "expected_escalation_status": exp_status,
            "observed_escalation_status": ev["escalation_gate_status"],
            "expected_t05_05_disposition": exp_disp,
            "observed_t05_05_disposition": ev["t05_05_disposition"],
            "check_passed": passed,
            "evaluation": ev,
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": "WP-T05-E6-ESCALATION-01",
        "milestones": ["T05.results"],
        "tracks": ["T05.04", "T05.05"],
        "scope": SCOPE_NOTICE,
        "promotes_t05_results": False,
        "admits_real_cohorts": False,
        "seed": seed,
        "all_checks_passed": all_passed,
        "scenarios": scenarios,
    }


def build_method_spec() -> MethodSpec:
    """Return the frozen T05.04/T05.05 offline qualification method specification."""
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": "WP-T05-E6-ESCALATION-01",
        "milestones": ["T05.results"],
        "tracks": ["T05.04", "T05.05"],
        "scope": SCOPE_NOTICE,
        "promotes_t05_results": False,
        "admits_real_cohorts": False,
        "arms": {
            "baseline": ARM_BASELINE,
            "candidate": ARM_CANDIDATE,
        },
        "hold_statuses": [
            "evaluable",
            "held_unpaired_cohort",
            "held_insufficient_support",
            "held_governance_boundary",
        ],
        "escalation_gate_statuses": [
            "admitted_escalation_qualified",
            "held_no_causal_perturbation_plan",
            "held_insufficient_incremental_gain",
            "held_negative_transfer",
        ],
        "t05_05_dispositions": [
            "combine_with_e4_e5_p2",
            "supporting_evidence_only",
            "stop_e6",
        ],
        "thresholds": default_thresholds(),
        "sign_flip_policy": {
            "exact_max_folds": DEFAULT_EXACT_SIGN_FLIP_MAX_FOLDS,
            "monte_carlo_permutations": DEFAULT_MC_PERMUTATIONS,
            "monte_carlo_correction": "phipson_smyth_(1+hits)/(1+B)",
        },
        "statistical_tests": {
            "fold_grouping": (
                "Fail-closed disjointness verification of family_or_participant_ids "
                "across identical grouped folds for E4_E5_baseline and E6_multiomics"
            ),
            "point_and_probabilistic_metrics": (
                "Out-of-fold RMSE, R-squared, Gaussian predictive log-score with "
                "strictly positive predictive SE, and paired fold deltas "
                "(delta_rmse = rmse_e6 - rmse_e4_e5; "
                "delta_log_score = log_score_e6 - log_score_e4_e5)"
            ),
            "paired_fold_inference": (
                "Two-sided paired sign-flip permutation test over fold deltas "
                "(exact enumeration for <= 12 folds; seeded Monte Carlo above 12), "
                "requiring improvement in both the tested fold-level estimand "
                "(mean fold delta and one-sided improvement direction) and pooled "
                "OOF metrics for qualification"
            ),
            "multiplicity_control": (
                "Full-family Benjamini-Hochberg FDR across all prespecified "
                "endpoints/contrasts with held contrasts preserved at p=1.0"
            ),
        },
        "perturbation_governance_requirements": [
            "independent_testable_prediction_specified",
            "feasible_perturbation_assay_plan",
            "separate_governance_signoff",
            "causal_claim_restricted_pending_perturbation",
            "perturbation_plan_id",
        ],
    }


def _fmt_optional(value: float | None) -> str:
    return "null" if value is None else f"{value:.4f}"


def render_readme(suite: QualificationSuite) -> str:
    """Render an MD013-compliant (<= 80 chars/line) qualification summary README."""
    lines = [
        "# T05.04/T05.05 E6 Escalation-Gate Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies",
        "the paired out-of-fold nested information benchmark comparing",
        "`E4_E5_baseline` against `E6_multiomics` on identical disjoint",
        "grouped folds, exact and Monte Carlo sign-flip permutation testing,",
        "full-family Benjamini-Hochberg adjustment preserving held contrasts,",
        "and the T05.04 escalation gate and T05.05 disposition rules.",
        "",
        "## Qualification summary",
        "",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Promotes T05 results: {suite['promotes_t05_results']}.",
        f"- Admits real cohorts: {suite['admits_real_cohorts']}.",
        "",
    ]
    for name, item in suite["scenarios"].items():
        ev = item["evaluation"]
        primary = ev["contrasts"][0]
        bh = ev["bh_summary"]
        lines.extend(
            [
                f"### {name}",
                "",
                "| Measure | Result |",
                "| --- | --- |",
                f"| Expected gate | {item['expected_escalation_status']} |",
                f"| Observed gate | {item['observed_escalation_status']} |",
                f"| Expected T05.05 | {item['expected_t05_05_disposition']} |",
                f"| Observed T05.05 | {item['observed_t05_05_disposition']} |",
                f"| Primary delta RMSE | {_fmt_optional(primary['delta_rmse'])} |",
                f"| Primary delta log-score | {_fmt_optional(primary['delta_log_score'])} |",
                f"| BH family / held | {bh['family_size']} / {bh['held_preserved_count']} |",
                f"| Min BH q (gate) | {bh['min_q_bh_gate']:.4g} |",
                f"| Check passed | {item['check_passed']} |",
                "",
            ]
        )
    lines.extend(
        [
            "## Governance boundary",
            "",
            "Synthetic scenarios qualify software logic only. This bundle does",
            "not ingest real cohorts, promote `T05.results`, authorise ATAC,",
            "proteomics, or higher-order network escalation on patient data, or",
            "make causal perturbation claims.",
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
        raise RuntimeError("One or more T05.04/T05.05 qualification checks failed")
    spec = build_method_spec()
    readme = render_readme(suite)

    files: dict[str, bytes] = {
        "t05-e6-escalation-qualification.json": (json.dumps(suite, indent=2) + "\n").encode(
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
        "promotes_t05_results": False,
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
    receipt = write_qualification_artifacts(Path(args.out_dir), seed=int(args.seed))
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
