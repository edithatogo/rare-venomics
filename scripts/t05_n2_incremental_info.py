#!/usr/bin/env python3
"""Offline T05.05 N2 incremental information harness for E6 vs frozen E4/E5.

Scope: offline_synthetic_qualification_only; promotes_t05_results=False;
admits_real_cohorts=False; synthetic_only=True. Pure Python 3.11+ standard
library implementation enforcing family/participant-grouped out-of-fold (OOF)
evaluation, paired log-likelihood and Brier score deltas, pure-stdlib damped
Newton-Raphson logistic recalibration (slope, intercept) and ECE, exact and
Monte Carlo paired sign-flip permutation tests (Phipson-Smyth correction),
paired cluster-bootstrap 95% confidence intervals, and explicit N2 gating.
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
DEFAULT_OUT_DIR = "research/qualification/t05-n2-incremental-info-2026-12-15"
SCHEMA_VERSION = 1
WORK_PACKAGE_ID = "WP-T05-N2-INCREMENTAL-INFO-01"
QUALIFICATION_SEED = 20261215

EXACT_PERMUTATION_MAX_UNITS = 16
DEFAULT_MC_PERMUTATIONS = 2000
DEFAULT_BOOTSTRAP_REPLICATES = 2000
DEFAULT_ECE_BINS = 10
DEFAULT_RECALIBRATION_RIDGE = 1e-6
DEFAULT_LOGISTIC_RIDGE = 1.0
FLOAT_TOLERANCE = 1e-12
SYNTHETIC_PROB_EPS = 1e-6

DEFAULT_ALPHA = 0.05
DEFAULT_MIN_DELTA_LOG_LIKELIHOOD = 0.02
DEFAULT_MIN_DELTA_BRIER = 0.005
DEFAULT_MAX_ECE_DEGRADATION = 0.05
DEFAULT_MIN_CALIBRATION_SLOPE = 0.65
DEFAULT_MAX_CALIBRATION_SLOPE = 1.50
DEFAULT_MAX_CALIBRATION_INTERCEPT_ABS = 0.40
DEFAULT_MAX_BRIER_DEGRADATION = 0.01
DEFAULT_MAX_LOG_LIKELIHOOD_DEGRADATION = 0.02

SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; promotes_t05_results=False; "
    "admits_real_cohorts=False; synthetic_only=True"
)

SignFlipMethod = Literal["exact_sign_flip", "monte_carlo_sign_flip"]
N2Verdict = Literal[
    "admit_incremental_e6",
    "held_no_incremental_information",
    "rejected_calibration_degradation",
    "invalid_leakage_or_schema",
]
PublicationRole = Literal[
    "candidate_join_e4_e5_p2_pending_real_cohort_gate",
    "hold_or_stop_e6",
    "stop_e6_calibration_failure",
    "blocked_invalid_evaluation",
]
ScenarioName = Literal[
    "orthogonal_true_signal",
    "collinear_redundant_e6",
    "pure_noise_e6",
    "overconfident_miscalibrated_e6",
]


class FoldLeakageError(ValueError):
    """Raised when subject_id or family_id leaks across or duplicates within folds."""


class OofPredictionRecord(TypedDict):
    subject_id: str
    family_id: str
    fold_id: str
    y_true: int
    prob: float


class AlignedOofRecord(TypedDict):
    subject_id: str
    family_id: str
    fold_id: str
    y_true: int
    prob_base: float
    prob_aug: float


class ValidatedAlignedDataset(TypedDict):
    records: list[AlignedOofRecord]
    fold_ids: list[str]
    family_ids: list[str]
    n_subjects: int
    n_families: int
    n_folds: int
    folds_disjoint_verified: bool
    dataset_sha256: str


class CalibrationMetrics(TypedDict):
    intercept: float
    slope: float
    ece: float
    n_bins: int
    converged: bool
    iterations: int


class ArmSummary(TypedDict):
    mean_log_likelihood: float
    mean_log_loss: float
    brier_score: float
    calibration: CalibrationMetrics


class SignFlipTestResult(TypedDict):
    method: SignFlipMethod
    n_units: int
    n_permutations: int
    observed_mean_delta: float
    p_value_two_sided: float
    p_value_one_sided_upper: float


class ClusterBootstrapCI(TypedDict):
    n_units: int
    n_replicates: int
    point_estimate: float
    ci95_low: float
    ci95_high: float


class MetricDeltaInference(TypedDict):
    overall_delta: float
    unit_mean_delta: float
    sign_flip: SignFlipTestResult
    bootstrap_ci95: ClusterBootstrapCI


class N2GateThresholds(TypedDict):
    alpha: float
    min_delta_log_likelihood: float
    min_delta_brier: float
    max_ece_degradation: float
    min_calibration_slope: float
    max_calibration_slope: float
    max_calibration_intercept_abs: float
    max_brier_degradation: float
    max_log_likelihood_degradation: float


class N2EvaluationResult(TypedDict):
    scope: str
    promotes_t05_results: Literal[False]
    admits_real_cohorts: Literal[False]
    synthetic_only: Literal[True]
    verdict: N2Verdict
    t05_05_publication_role: PublicationRole
    leakage_and_schema_valid: bool
    calibration_degraded: bool
    blocking_reasons: list[str]
    n_subjects: int
    n_families: int
    n_folds: int
    dataset_sha256: str | None
    baseline: ArmSummary | None
    augmented: ArmSummary | None
    delta_log_likelihood: MetricDeltaInference | None
    delta_brier: MetricDeltaInference | None
    delta_ece: float | None
    thresholds: N2GateThresholds


class LeakageGuardCheck(TypedDict):
    check_name: str
    expected_verdict: Literal["invalid_leakage_or_schema"]
    observed_verdict: N2Verdict
    raised_fail_closed: bool
    error_type: str
    error_detail: str
    passed: bool


class ScenarioResult(TypedDict):
    scenario_name: ScenarioName
    description: str
    expected_verdict: N2Verdict
    observed_verdict: N2Verdict
    check_passed: bool
    evaluation: N2EvaluationResult


class QualificationReceipt(TypedDict):
    schema_version: int
    work_package: str
    milestones: list[str]
    tracks: list[str]
    scope: str
    promotes_t05_results: Literal[False]
    admits_real_cohorts: Literal[False]
    synthetic_only: Literal[True]
    seed: int
    thresholds: N2GateThresholds
    all_scenarios_passed: bool
    all_leakage_guards_passed: bool
    all_checks_passed: bool
    scenarios: dict[ScenarioName, ScenarioResult]
    leakage_guard_checks: list[LeakageGuardCheck]


def default_thresholds() -> N2GateThresholds:
    """Return frozen default thresholds for the T05.05 N2 incremental gate."""
    return {
        "alpha": DEFAULT_ALPHA,
        "min_delta_log_likelihood": DEFAULT_MIN_DELTA_LOG_LIKELIHOOD,
        "min_delta_brier": DEFAULT_MIN_DELTA_BRIER,
        "max_ece_degradation": DEFAULT_MAX_ECE_DEGRADATION,
        "min_calibration_slope": DEFAULT_MIN_CALIBRATION_SLOPE,
        "max_calibration_slope": DEFAULT_MAX_CALIBRATION_SLOPE,
        "max_calibration_intercept_abs": DEFAULT_MAX_CALIBRATION_INTERCEPT_ABS,
        "max_brier_degradation": DEFAULT_MAX_BRIER_DEGRADATION,
        "max_log_likelihood_degradation": DEFAULT_MAX_LOG_LIKELIHOOD_DEGRADATION,
    }


def _require_mapping(value: object, field_name: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{field_name} must be a mapping")
    return cast(Mapping[str, object], value)


def _require_non_empty_str(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_binary_label(value: object, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value not in (0, 1):
        raise ValueError(f"{field_name} must be binary integer 0 or 1")
    return value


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
        raise ValueError(f"{field_name} must be strictly positive")
    return numeric


def _require_open_probability(value: object, field_name: str) -> float:
    prob = _require_finite_float(value, field_name)
    if not (0.0 < prob < 1.0):
        raise ValueError(f"{field_name} must lie strictly inside (0, 1), got {prob!r}")
    return prob


def _validate_thresholds(thresholds: Mapping[str, object]) -> N2GateThresholds:
    alpha = _require_finite_float(
        thresholds.get("alpha"), "thresholds.alpha", strictly_positive=True
    )
    if alpha > 1.0:
        raise ValueError("thresholds.alpha must be <= 1.0")
    min_dll = _require_finite_float(
        thresholds.get("min_delta_log_likelihood"), "thresholds.min_delta_log_likelihood"
    )
    min_db = _require_finite_float(thresholds.get("min_delta_brier"), "thresholds.min_delta_brier")
    max_ece_deg = _require_finite_float(
        thresholds.get("max_ece_degradation"), "thresholds.max_ece_degradation"
    )
    min_slope = _require_finite_float(
        thresholds.get("min_calibration_slope"),
        "thresholds.min_calibration_slope",
        strictly_positive=True,
    )
    max_slope = _require_finite_float(
        thresholds.get("max_calibration_slope"),
        "thresholds.max_calibration_slope",
        strictly_positive=True,
    )
    if min_slope >= max_slope:
        raise ValueError("thresholds.min_calibration_slope must be < max_calibration_slope")
    max_int_abs = _require_finite_float(
        thresholds.get("max_calibration_intercept_abs"),
        "thresholds.max_calibration_intercept_abs",
    )
    max_brier_deg = _require_finite_float(
        thresholds.get("max_brier_degradation"), "thresholds.max_brier_degradation"
    )
    max_ll_deg = _require_finite_float(
        thresholds.get("max_log_likelihood_degradation"),
        "thresholds.max_log_likelihood_degradation",
    )
    if any(
        val < 0.0 for val in (min_dll, min_db, max_ece_deg, max_int_abs, max_brier_deg, max_ll_deg)
    ):
        raise ValueError("N2 gate thresholds must be non-negative")
    return {
        "alpha": alpha,
        "min_delta_log_likelihood": min_dll,
        "min_delta_brier": min_db,
        "max_ece_degradation": max_ece_deg,
        "min_calibration_slope": min_slope,
        "max_calibration_slope": max_slope,
        "max_calibration_intercept_abs": max_int_abs,
        "max_brier_degradation": max_brier_deg,
        "max_log_likelihood_degradation": max_ll_deg,
    }


def _validate_single_arm(
    records: Sequence[Mapping[str, object]],
    arm_name: str,
) -> dict[str, OofPredictionRecord]:
    if isinstance(records, (str, bytes)) or not records:
        raise ValueError(f"{arm_name} must be a non-empty sequence of OOF prediction records")

    by_subject: dict[str, OofPredictionRecord] = {}
    family_to_fold: dict[str, str] = {}
    folds: set[str] = set()

    for idx, raw in enumerate(records):
        row = _require_mapping(raw, f"{arm_name}[{idx}]")
        subject_id = _require_non_empty_str(row.get("subject_id"), f"{arm_name}[{idx}].subject_id")
        family_id = _require_non_empty_str(row.get("family_id"), f"{arm_name}[{idx}].family_id")
        fold_id = _require_non_empty_str(row.get("fold_id"), f"{arm_name}[{idx}].fold_id")
        y_true = _require_binary_label(row.get("y_true"), f"{arm_name}[{idx}].y_true")
        prob = _require_open_probability(row.get("prob"), f"{arm_name}[{idx}].prob")

        if subject_id in by_subject:
            prev_fold = by_subject[subject_id]["fold_id"]
            if prev_fold == fold_id:
                raise FoldLeakageError(
                    f"{arm_name}: duplicate subject_id '{subject_id}' within fold '{fold_id}'"
                )
            raise FoldLeakageError(
                f"{arm_name}: subject_id '{subject_id}' straddles folds "
                f"'{prev_fold}' and '{fold_id}'"
            )

        prev_family_fold = family_to_fold.get(family_id)
        if prev_family_fold is not None and prev_family_fold != fold_id:
            raise FoldLeakageError(
                f"{arm_name}: family_id '{family_id}' straddles folds "
                f"'{prev_family_fold}' and '{fold_id}'"
            )
        family_to_fold[family_id] = fold_id
        folds.add(fold_id)

        by_subject[subject_id] = {
            "subject_id": subject_id,
            "family_id": family_id,
            "fold_id": fold_id,
            "y_true": y_true,
            "prob": prob,
        }

    if len(folds) < 2:
        raise ValueError(f"{arm_name}: requires at least 2 disjoint grouped folds and family units")
    return by_subject


def validate_and_align_oof_arms(
    baseline_records: Sequence[Mapping[str, object]],
    augmented_records: Sequence[Mapping[str, object]],
) -> ValidatedAlignedDataset:
    """Validate both OOF prediction arms fail-closed and enforce exact alignment."""
    base_map = _validate_single_arm(baseline_records, "baseline_e4_e5")
    aug_map = _validate_single_arm(augmented_records, "augmented_e4_e5_e6")

    base_subjects = set(base_map.keys())
    aug_subjects = set(aug_map.keys())
    if base_subjects != aug_subjects:
        missing_in_aug = sorted(base_subjects - aug_subjects)
        extra_in_aug = sorted(aug_subjects - base_subjects)
        raise ValueError(
            "mismatched subject alignment between E4/E5 baseline and E4/E5+E6 augmented arms "
            f"(missing_in_aug={missing_in_aug[:3]}, extra_in_aug={extra_in_aug[:3]})"
        )

    aligned: list[AlignedOofRecord] = []
    fold_ids: set[str] = set()
    family_ids: set[str] = set()

    for subject_id in sorted(base_subjects):
        b = base_map[subject_id]
        a = aug_map[subject_id]
        if b["family_id"] != a["family_id"]:
            raise ValueError(
                f"mismatched family_id for subject '{subject_id}': "
                f"'{b['family_id']}' vs '{a['family_id']}'"
            )
        if b["fold_id"] != a["fold_id"]:
            raise ValueError(
                f"mismatched fold alignment for subject '{subject_id}': "
                f"baseline fold '{b['fold_id']}' vs augmented fold '{a['fold_id']}'"
            )
        if b["y_true"] != a["y_true"]:
            raise ValueError(
                f"mismatched y_true for subject '{subject_id}': {b['y_true']} vs {a['y_true']}"
            )
        fold_ids.add(b["fold_id"])
        family_ids.add(b["family_id"])
        aligned.append(
            {
                "subject_id": subject_id,
                "family_id": b["family_id"],
                "fold_id": b["fold_id"],
                "y_true": b["y_true"],
                "prob_base": b["prob"],
                "prob_aug": a["prob"],
            }
        )

    canonical_json = json.dumps(aligned, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()
    return {
        "records": aligned,
        "fold_ids": sorted(fold_ids),
        "family_ids": sorted(family_ids),
        "n_subjects": len(aligned),
        "n_families": len(family_ids),
        "n_folds": len(fold_ids),
        "folds_disjoint_verified": True,
        "dataset_sha256": digest,
    }


def _sigmoid(z: float) -> float:
    if z >= 0.0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def _log1p_exp(z: float) -> float:
    if z >= 0.0:
        return z + math.log1p(math.exp(-z))
    return math.log1p(math.exp(z))


def _logit(prob: float) -> float:
    return math.log(prob / (1.0 - prob))


def binary_log_likelihood(y_true: int, prob: float) -> float:
    """Compute Bernoulli log-likelihood (negative log-loss) for one observation."""
    return math.log(prob) if y_true == 1 else math.log(1.0 - prob)


def binary_brier_loss(y_true: int, prob: float) -> float:
    """Compute squared-error Brier loss for one observation."""
    diff = prob - float(y_true)
    return diff * diff


def compute_ece(
    y_true: Sequence[int],
    probs: Sequence[float],
    *,
    n_bins: int = DEFAULT_ECE_BINS,
) -> float:
    """Compute equal-width Expected Calibration Error over [0, 1]."""
    if n_bins < 2:
        raise ValueError("n_bins must be at least 2")
    if not y_true or len(y_true) != len(probs):
        raise ValueError("y_true and probs must be non-empty sequences of equal length")

    bin_counts = [0] * n_bins
    bin_prob_sums = [0.0] * n_bins
    bin_label_sums = [0.0] * n_bins
    for y, p in zip(y_true, probs, strict=True):
        idx = min(int(p * n_bins), n_bins - 1)
        bin_counts[idx] += 1
        bin_prob_sums[idx] += p
        bin_label_sums[idx] += float(y)

    n = float(len(y_true))
    ece = 0.0
    for count, p_sum, y_sum in zip(bin_counts, bin_prob_sums, bin_label_sums, strict=True):
        if count > 0:
            ece += abs(y_sum - p_sum) / n
    return ece


def fit_logistic_recalibration(
    y_true: Sequence[int],
    probs: Sequence[float],
    *,
    ridge: float = DEFAULT_RECALIBRATION_RIDGE,
    max_iter: int = 100,
    tol: float = 1e-10,
) -> tuple[float, float, bool, int]:
    """Fit logistic recalibration logit(P(Y=1)) = intercept + slope * logit(p).

    Uses pure-stdlib damped Newton-Raphson with ridge regularization toward
    (intercept=0, slope=1) and backtracking line search for monotone stability.
    """
    if ridge <= 0.0 or not math.isfinite(ridge):
        raise ValueError("ridge must be a finite strictly positive float")
    if max_iter < 1:
        raise ValueError("max_iter must be >= 1")
    if not y_true or len(y_true) != len(probs):
        raise ValueError("y_true and probs must be non-empty sequences of equal length")

    etas = [_logit(p) for p in probs]
    ys = [float(y) for y in y_true]

    def objective(alpha: float, beta: float) -> float:
        ll = 0.0
        for y_val, eta in zip(ys, etas, strict=True):
            z = alpha + beta * eta
            ll += y_val * z - _log1p_exp(z)
        penalty = 0.5 * ridge * (alpha * alpha + (beta - 1.0) * (beta - 1.0))
        return ll - penalty

    alpha = 0.0
    beta = 1.0
    cur_obj = objective(alpha, beta)
    converged = False
    iterations = 0

    for step_idx in range(1, max_iter + 1):
        iterations = step_idx
        g_a = -ridge * alpha
        g_b = -ridge * (beta - 1.0)
        h_00 = ridge
        h_01 = 0.0
        h_11 = ridge

        for y_val, eta in zip(ys, etas, strict=True):
            q = _sigmoid(alpha + beta * eta)
            diff = y_val - q
            w = q * (1.0 - q)
            g_a += diff
            g_b += diff * eta
            h_00 += w
            h_01 += w * eta
            h_11 += w * eta * eta

        det = h_00 * h_11 - h_01 * h_01
        da = (h_11 * g_a - h_01 * g_b) / det
        db = (-h_01 * g_a + h_00 * g_b) / det

        if max(abs(da), abs(db)) < tol:
            converged = True
            break

        scale = 1.0
        while scale > 1e-9:
            cand_a = alpha + scale * da
            cand_b = beta + scale * db
            cand_obj = objective(cand_a, cand_b)
            if cand_obj >= cur_obj - 1e-15:
                alpha = cand_a
                beta = cand_b
                cur_obj = cand_obj
                break
            scale *= 0.5

    return alpha, beta, converged, iterations


def summarize_arm(
    y_true: Sequence[int],
    probs: Sequence[float],
    *,
    n_bins: int = DEFAULT_ECE_BINS,
    recalibration_ridge: float = DEFAULT_RECALIBRATION_RIDGE,
) -> ArmSummary:
    """Compute OOF log-likelihood, log-loss, Brier score, and calibration summary."""
    n = float(len(y_true))
    mean_ll = sum(binary_log_likelihood(y, p) for y, p in zip(y_true, probs, strict=True)) / n
    brier = sum(binary_brier_loss(y, p) for y, p in zip(y_true, probs, strict=True)) / n
    intercept, slope, converged, iterations = fit_logistic_recalibration(
        y_true, probs, ridge=recalibration_ridge
    )
    ece = compute_ece(y_true, probs, n_bins=n_bins)
    return {
        "mean_log_likelihood": mean_ll,
        "mean_log_loss": -mean_ll,
        "brier_score": brier,
        "calibration": {
            "intercept": intercept,
            "slope": slope,
            "ece": ece,
            "n_bins": n_bins,
            "converged": converged,
            "iterations": iterations,
        },
    }


def _validate_unit_sizes(
    n_units: int,
    unit_sizes: Sequence[object] | None,
) -> list[int]:
    if unit_sizes is None:
        return [1] * n_units
    if len(unit_sizes) != n_units:
        raise ValueError("unit_sizes must match the length of unit_deltas")
    sizes: list[int] = []
    for idx, raw_size in enumerate(unit_sizes):
        if isinstance(raw_size, bool) or not isinstance(raw_size, int) or raw_size < 1:
            raise ValueError(f"unit_sizes[{idx}] must be a positive integer")
        sizes.append(raw_size)
    return sizes


def paired_sign_flip_permutation_test(
    unit_deltas: Sequence[float],
    *,
    unit_sizes: Sequence[int] | None = None,
    exact_max_units: int = EXACT_PERMUTATION_MAX_UNITS,
    n_permutations: int = DEFAULT_MC_PERMUTATIONS,
    seed: int = QUALIFICATION_SEED,
) -> SignFlipTestResult:
    """Run paired sign-flip permutation test at the independent family/subject level.

    When ``unit_sizes`` is provided, ``unit_deltas`` holds per-family sums
    ``sum_delta_g`` paired with positive family sizes ``n_g``, targeting the
    participant-weighted estimand ``sum_g(sum_delta_g) / sum_g(n_g)`` under
    family-level sign flips ``T(s) = sum_g(s_g * sum_delta_g) / sum_g(n_g)``.
    Uses exact enumeration of all 2**n sign assignments when n_units <= exact_max_units,
    and deterministic seeded Monte Carlo with Phipson-Smyth (count + 1) / (B + 1)
    correction when n_units > exact_max_units.
    """
    if len(unit_deltas) < 2:
        raise ValueError("unit_deltas must contain at least 2 independent units")
    if exact_max_units < 1 or n_permutations < 1:
        raise ValueError("exact_max_units and n_permutations must be >= 1")
    deltas = [_require_finite_float(v, f"unit_deltas[{i}]") for i, v in enumerate(unit_deltas)]
    n_units = len(deltas)
    sizes = _validate_unit_sizes(n_units, unit_sizes)
    total_size = float(sum(sizes))
    obs_sum = sum(deltas)
    obs_mean = obs_sum / total_size
    abs_obs_sum = abs(obs_sum)
    tol = FLOAT_TOLERANCE * total_size

    if n_units <= exact_max_units:
        sums: list[float] = [0.0]
        for val in deltas:
            sums = [s + val for s in sums] + [s - val for s in sums]
        total = len(sums)
        count_upper = sum(1 for s in sums if s >= obs_sum - tol)
        count_two_sided = sum(1 for s in sums if abs(s) >= abs_obs_sum - tol)
        return {
            "method": "exact_sign_flip",
            "n_units": n_units,
            "n_permutations": total,
            "observed_mean_delta": obs_mean,
            "p_value_two_sided": count_two_sided / float(total),
            "p_value_one_sided_upper": count_upper / float(total),
        }

    rng = random.Random(seed)
    count_upper = 0
    count_two_sided = 0
    for _ in range(n_permutations):
        perm_sum = 0.0
        for val in deltas:
            perm_sum += val if rng.getrandbits(1) else -val
        if perm_sum >= obs_sum - tol:
            count_upper += 1
        if abs(perm_sum) >= abs_obs_sum - tol:
            count_two_sided += 1

    denom = float(n_permutations + 1)
    return {
        "method": "monte_carlo_sign_flip",
        "n_units": n_units,
        "n_permutations": n_permutations,
        "observed_mean_delta": obs_mean,
        "p_value_two_sided": float(count_two_sided + 1) / denom,
        "p_value_one_sided_upper": float(count_upper + 1) / denom,
    }


def _linear_percentile(sorted_vals: Sequence[float], q: float) -> float:
    n = len(sorted_vals)
    pos = q * float(n - 1)
    low_idx = int(math.floor(pos))
    high_idx = int(math.ceil(pos))
    if low_idx == high_idx:
        return sorted_vals[low_idx]
    weight = pos - float(low_idx)
    return sorted_vals[low_idx] * (1.0 - weight) + sorted_vals[high_idx] * weight


def paired_cluster_bootstrap_ci(
    unit_deltas: Sequence[float],
    *,
    unit_sizes: Sequence[int] | None = None,
    n_replicates: int = DEFAULT_BOOTSTRAP_REPLICATES,
    seed: int = QUALIFICATION_SEED,
) -> ClusterBootstrapCI:
    """Compute paired cluster-bootstrap 95% percentile CI over independent family units.

    When ``unit_sizes`` is provided, resamples intact family pairs
    ``(sum_delta_g, n_g)`` and evaluates the participant-weighted ratio
    ``sum_j(sum_delta_{g_j}) / sum_j(n_{g_j})`` on every replicate.
    """
    if len(unit_deltas) < 2:
        raise ValueError("unit_deltas must contain at least 2 independent units")
    if n_replicates < 20:
        raise ValueError("n_replicates must be at least 20")
    deltas = [_require_finite_float(v, f"unit_deltas[{i}]") for i, v in enumerate(unit_deltas)]
    n_units = len(deltas)
    sizes = _validate_unit_sizes(n_units, unit_sizes)
    point = sum(deltas) / float(sum(sizes))

    rng = random.Random(seed)
    boot_means: list[float] = []
    for _ in range(n_replicates):
        acc_delta = 0.0
        acc_size = 0
        for _ in range(n_units):
            idx = rng.randrange(n_units)
            acc_delta += deltas[idx]
            acc_size += sizes[idx]
        boot_means.append(acc_delta / float(acc_size))
    boot_means.sort()

    return {
        "n_units": n_units,
        "n_replicates": n_replicates,
        "point_estimate": point,
        "ci95_low": _linear_percentile(boot_means, 0.025),
        "ci95_high": _linear_percentile(boot_means, 0.975),
    }


def evaluate_n2_incremental_info(
    baseline_records: Sequence[Mapping[str, object]],
    augmented_records: Sequence[Mapping[str, object]],
    *,
    thresholds: Mapping[str, object] | None = None,
    n_permutations: int = DEFAULT_MC_PERMUTATIONS,
    n_bootstrap: int = DEFAULT_BOOTSTRAP_REPLICATES,
    n_bins: int = DEFAULT_ECE_BINS,
    seed: int = QUALIFICATION_SEED,
) -> N2EvaluationResult:
    """Evaluate N2 incremental information of E6 over frozen E4/E5 fail-closed."""
    active_thresholds = (
        default_thresholds() if thresholds is None else _validate_thresholds(thresholds)
    )
    dataset = validate_and_align_oof_arms(baseline_records, augmented_records)
    records = dataset["records"]

    y_all = [r["y_true"] for r in records]
    p_base_all = [r["prob_base"] for r in records]
    p_aug_all = [r["prob_aug"] for r in records]

    base_summary = summarize_arm(y_all, p_base_all, n_bins=n_bins)
    aug_summary = summarize_arm(y_all, p_aug_all, n_bins=n_bins)

    overall_delta_ll = aug_summary["mean_log_likelihood"] - base_summary["mean_log_likelihood"]
    overall_delta_brier = base_summary["brier_score"] - aug_summary["brier_score"]
    delta_ece = aug_summary["calibration"]["ece"] - base_summary["calibration"]["ece"]

    ll_sum_by_family: dict[str, float] = {fid: 0.0 for fid in dataset["family_ids"]}
    brier_sum_by_family: dict[str, float] = {fid: 0.0 for fid in dataset["family_ids"]}
    size_by_family: dict[str, int] = {fid: 0 for fid in dataset["family_ids"]}
    for rec in records:
        fid = rec["family_id"]
        y = rec["y_true"]
        ll_sum_by_family[fid] += binary_log_likelihood(y, rec["prob_aug"]) - binary_log_likelihood(
            y, rec["prob_base"]
        )
        brier_sum_by_family[fid] += binary_brier_loss(y, rec["prob_base"]) - binary_brier_loss(
            y, rec["prob_aug"]
        )
        size_by_family[fid] += 1

    family_ids = dataset["family_ids"]
    family_sizes = [size_by_family[fid] for fid in family_ids]
    family_ll_sums = [ll_sum_by_family[fid] for fid in family_ids]
    family_brier_sums = [brier_sum_by_family[fid] for fid in family_ids]

    ll_sf = paired_sign_flip_permutation_test(
        family_ll_sums, unit_sizes=family_sizes, n_permutations=n_permutations, seed=seed + 11
    )
    brier_sf = paired_sign_flip_permutation_test(
        family_brier_sums, unit_sizes=family_sizes, n_permutations=n_permutations, seed=seed + 17
    )
    ll_boot = paired_cluster_bootstrap_ci(
        family_ll_sums, unit_sizes=family_sizes, n_replicates=n_bootstrap, seed=seed + 23
    )
    brier_boot = paired_cluster_bootstrap_ci(
        family_brier_sums, unit_sizes=family_sizes, n_replicates=n_bootstrap, seed=seed + 29
    )

    cal_base = base_summary["calibration"]
    cal_aug = aug_summary["calibration"]

    calibration_reasons: list[str] = []
    if not cal_base["converged"]:
        calibration_reasons.append(
            f"baseline_calibration_fit_not_converged: iterations={cal_base['iterations']}"
        )
    if not cal_aug["converged"]:
        calibration_reasons.append(
            f"augmented_calibration_fit_not_converged: iterations={cal_aug['iterations']}"
        )
    if delta_ece > active_thresholds["max_ece_degradation"]:
        calibration_reasons.append(
            f"ece_degraded: delta_ece={delta_ece:.4f} > {active_thresholds['max_ece_degradation']}"
        )
    if cal_base["converged"] and cal_aug["converged"]:
        slope_dev_base = abs(cal_base["slope"] - 1.0)
        slope_dev_aug = abs(cal_aug["slope"] - 1.0)
        if (
            cal_aug["slope"] < active_thresholds["min_calibration_slope"]
            or cal_aug["slope"] > active_thresholds["max_calibration_slope"]
        ) and slope_dev_aug > slope_dev_base + 0.15:
            calibration_reasons.append(
                f"calibration_slope_out_of_bounds: slope_aug={cal_aug['slope']:.4f} "
                f"(base={cal_base['slope']:.4f})"
            )
        if (
            abs(cal_aug["intercept"]) > active_thresholds["max_calibration_intercept_abs"]
            and abs(cal_aug["intercept"]) > abs(cal_base["intercept"]) + 0.15
        ):
            calibration_reasons.append(
                f"calibration_intercept_drift: intercept_aug={cal_aug['intercept']:.4f} "
                f"(base={cal_base['intercept']:.4f})"
            )
    if overall_delta_brier < -active_thresholds["max_brier_degradation"]:
        calibration_reasons.append(
            f"brier_degraded: delta_brier={overall_delta_brier:.4f} < "
            f"-{active_thresholds['max_brier_degradation']}"
        )
    if overall_delta_ll < -active_thresholds["max_log_likelihood_degradation"]:
        calibration_reasons.append(
            f"log_likelihood_degraded: delta_log_likelihood={overall_delta_ll:.4f} < "
            f"-{active_thresholds['max_log_likelihood_degradation']}"
        )

    calibration_degraded = bool(calibration_reasons)
    blocking_reasons: list[str] = list(calibration_reasons)

    if calibration_degraded:
        verdict: N2Verdict = "rejected_calibration_degradation"
        role: PublicationRole = "stop_e6_calibration_failure"
    else:
        if overall_delta_ll < active_thresholds["min_delta_log_likelihood"]:
            blocking_reasons.append(
                f"insufficient_delta_log_likelihood: {overall_delta_ll:.4f} < "
                f"{active_thresholds['min_delta_log_likelihood']}"
            )
        if overall_delta_brier < active_thresholds["min_delta_brier"]:
            blocking_reasons.append(
                f"insufficient_delta_brier: {overall_delta_brier:.4f} < "
                f"{active_thresholds['min_delta_brier']}"
            )
        if ll_sf["p_value_one_sided_upper"] > active_thresholds["alpha"]:
            blocking_reasons.append(
                f"non_significant_log_likelihood_perm_p: {ll_sf['p_value_one_sided_upper']:.4g} > "
                f"{active_thresholds['alpha']}"
            )
        if brier_sf["p_value_one_sided_upper"] > active_thresholds["alpha"]:
            blocking_reasons.append(
                f"non_significant_brier_perm_p: {brier_sf['p_value_one_sided_upper']:.4g} > "
                f"{active_thresholds['alpha']}"
            )
        if ll_boot["ci95_low"] <= 0.0:
            blocking_reasons.append(
                f"log_likelihood_bootstrap_ci_crosses_zero: ci95_low={ll_boot['ci95_low']:.4f}"
            )
        if brier_boot["ci95_low"] <= 0.0:
            blocking_reasons.append(
                f"brier_bootstrap_ci_crosses_zero: ci95_low={brier_boot['ci95_low']:.4f}"
            )

        if not blocking_reasons:
            verdict = "admit_incremental_e6"
            role = "candidate_join_e4_e5_p2_pending_real_cohort_gate"
        else:
            verdict = "held_no_incremental_information"
            role = "hold_or_stop_e6"

    return {
        "scope": SCOPE_NOTICE,
        "promotes_t05_results": False,
        "admits_real_cohorts": False,
        "synthetic_only": True,
        "verdict": verdict,
        "t05_05_publication_role": role,
        "leakage_and_schema_valid": True,
        "calibration_degraded": calibration_degraded,
        "blocking_reasons": blocking_reasons,
        "n_subjects": dataset["n_subjects"],
        "n_families": dataset["n_families"],
        "n_folds": dataset["n_folds"],
        "dataset_sha256": dataset["dataset_sha256"],
        "baseline": base_summary,
        "augmented": aug_summary,
        "delta_log_likelihood": {
            "overall_delta": overall_delta_ll,
            "unit_mean_delta": ll_sf["observed_mean_delta"],
            "sign_flip": ll_sf,
            "bootstrap_ci95": ll_boot,
        },
        "delta_brier": {
            "overall_delta": overall_delta_brier,
            "unit_mean_delta": brier_sf["observed_mean_delta"],
            "sign_flip": brier_sf,
            "bootstrap_ci95": brier_boot,
        },
        "delta_ece": delta_ece,
        "thresholds": active_thresholds,
    }


def evaluate_n2_gate_safe(
    baseline_records: Sequence[Mapping[str, object]],
    augmented_records: Sequence[Mapping[str, object]],
    *,
    thresholds: Mapping[str, object] | None = None,
    n_permutations: int = DEFAULT_MC_PERMUTATIONS,
    n_bootstrap: int = DEFAULT_BOOTSTRAP_REPLICATES,
    n_bins: int = DEFAULT_ECE_BINS,
    seed: int = QUALIFICATION_SEED,
) -> N2EvaluationResult:
    """Evaluate N2 gate, mapping leakage/schema errors to invalid_leakage_or_schema."""
    active_thresholds = (
        default_thresholds() if thresholds is None else _validate_thresholds(thresholds)
    )
    try:
        return evaluate_n2_incremental_info(
            baseline_records,
            augmented_records,
            thresholds=active_thresholds,
            n_permutations=n_permutations,
            n_bootstrap=n_bootstrap,
            n_bins=n_bins,
            seed=seed,
        )
    except ValueError as exc:
        return {
            "scope": SCOPE_NOTICE,
            "promotes_t05_results": False,
            "admits_real_cohorts": False,
            "synthetic_only": True,
            "verdict": "invalid_leakage_or_schema",
            "t05_05_publication_role": "blocked_invalid_evaluation",
            "leakage_and_schema_valid": False,
            "calibration_degraded": False,
            "blocking_reasons": [f"{type(exc).__name__}: {exc}"],
            "n_subjects": 0,
            "n_families": 0,
            "n_folds": 0,
            "dataset_sha256": None,
            "baseline": None,
            "augmented": None,
            "delta_log_likelihood": None,
            "delta_brier": None,
            "delta_ece": None,
            "thresholds": active_thresholds,
        }


def _solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[pivot_row] = aug[pivot_row], aug[col]
        pivot = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= pivot
        for row_idx in range(n):
            if row_idx != col:
                factor = aug[row_idx][col]
                for j in range(col, n + 1):
                    aug[row_idx][j] -= factor * aug[col][j]
    return [aug[i][n] for i in range(n)]


def _fit_ridge_logistic(
    x_rows: Sequence[Sequence[float]],
    y_vals: Sequence[int],
    *,
    ridge: float = DEFAULT_LOGISTIC_RIDGE,
    max_iter: int = 40,
) -> list[float]:
    """Fit L2-penalized logistic regression with unpenalized intercept (tiny guard)."""
    dim = len(x_rows[0]) + 1
    weights = [0.0] * dim
    penalties = [1e-4] + [ridge] * (dim - 1)

    for _ in range(max_iter):
        grad = [-penalties[j] * weights[j] for j in range(dim)]
        hess = [[0.0] * dim for _ in range(dim)]
        for j in range(dim):
            hess[j][j] = penalties[j]

        for x_vec, y_val in zip(x_rows, y_vals, strict=True):
            z = weights[0] + sum(weights[j + 1] * x_vec[j] for j in range(dim - 1))
            q = _sigmoid(z)
            diff = float(y_val) - q
            w = q * (1.0 - q)
            row = [1.0, *x_vec]
            for a in range(dim):
                grad[a] += diff * row[a]
                for b in range(dim):
                    hess[a][b] += w * row[a] * row[b]

        step = _solve_linear_system(hess, grad)
        for j in range(dim):
            weights[j] += step[j]
        if max(abs(val) for val in step) < 1e-8:
            break
    return weights


def _predict_logistic_prob(weights: Sequence[float], x_vec: Sequence[float]) -> float:
    z = weights[0] + sum(weights[j + 1] * x_vec[j] for j in range(len(x_vec)))
    prob = _sigmoid(z)
    return min(max(prob, SYNTHETIC_PROB_EPS), 1.0 - SYNTHETIC_PROB_EPS)


def _generate_synthetic_scenario_arms(
    scenario: ScenarioName,
    *,
    seed: int,
    n_families: int = 50,
    n_folds: int = 5,
) -> tuple[list[OofPredictionRecord], list[OofPredictionRecord]]:
    """Generate genuine family-grouped OOF baseline and augmented predictions."""
    rng = random.Random(seed)
    subjects: list[tuple[str, str, str, int, float, float]] = []

    for fam_idx in range(n_families):
        family_id = f"fam_{fam_idx:03d}"
        fold_id = f"fold_{fam_idx % n_folds}"
        fam_base_shift = rng.gauss(0.0, 0.35)
        fam_e6_shift = rng.gauss(0.0, 0.35)
        n_members = 2 if fam_idx % 2 == 0 else 3

        for mem_idx in range(n_members):
            subject_id = f"{family_id}_s{mem_idx}"
            x_base = fam_base_shift + rng.gauss(0.0, 0.95)
            x_e6_latent = fam_e6_shift + rng.gauss(0.0, 0.95)

            if scenario == "orthogonal_true_signal":
                x_e6_obs = x_e6_latent
                logit_true = -0.1 + 1.15 * x_base + 1.55 * x_e6_latent
            elif scenario == "collinear_redundant_e6":
                x_e6_obs = 0.96 * x_base + 0.28 * rng.gauss(0.0, 1.0)
                logit_true = -0.1 + 1.35 * x_base
            elif scenario == "pure_noise_e6":
                x_e6_obs = rng.gauss(0.0, 1.0)
                logit_true = -0.1 + 1.35 * x_base
            else:
                x_e6_obs = x_e6_latent
                logit_true = -0.1 + 1.25 * x_base

            y_true = 1 if rng.random() < _sigmoid(logit_true) else 0
            subjects.append((subject_id, family_id, fold_id, y_true, x_base, x_e6_obs))

    baseline_records: list[OofPredictionRecord] = []
    augmented_records: list[OofPredictionRecord] = []

    for fold_idx in range(n_folds):
        target_fold = f"fold_{fold_idx}"
        train = [row for row in subjects if row[2] != target_fold]
        test = [row for row in subjects if row[2] == target_fold]

        x_train_base = [[row[4]] for row in train]
        x_train_aug = [[row[4], row[5]] for row in train]
        y_train = [row[3] for row in train]

        w_base = _fit_ridge_logistic(x_train_base, y_train, ridge=1.0)
        w_aug = _fit_ridge_logistic(x_train_aug, y_train, ridge=1.0)

        for subject_id, family_id, fold_id, y_true, x_base, x_e6_obs in test:
            p_base = _predict_logistic_prob(w_base, [x_base])
            if scenario == "overconfident_miscalibrated_e6":
                # Sharp overconfident logit scaling + uncalibrated E6 shift degrades calibration.
                raw_logit = _logit(p_base)
                shifted_logit = 3.2 * raw_logit + 0.85 * x_e6_obs + 0.6
                p_aug = min(
                    max(_sigmoid(shifted_logit), SYNTHETIC_PROB_EPS), 1.0 - SYNTHETIC_PROB_EPS
                )
            else:
                p_aug = _predict_logistic_prob(w_aug, [x_base, x_e6_obs])

            baseline_records.append(
                {
                    "subject_id": subject_id,
                    "family_id": family_id,
                    "fold_id": fold_id,
                    "y_true": y_true,
                    "prob": p_base,
                }
            )
            augmented_records.append(
                {
                    "subject_id": subject_id,
                    "family_id": family_id,
                    "fold_id": fold_id,
                    "y_true": y_true,
                    "prob": p_aug,
                }
            )

    return baseline_records, augmented_records


def _run_leakage_guard_checks(
    base_clean: Sequence[OofPredictionRecord],
    aug_clean: Sequence[OofPredictionRecord],
) -> list[LeakageGuardCheck]:
    """Run fail-closed leakage and schema guard probes on synthetic perturbations."""
    probes: list[tuple[str, list[dict[str, object]], list[dict[str, object]]]] = []

    # 1. Family straddling two folds
    fam_leak_base = [dict(r) for r in base_clean]
    fam_leak_aug = [dict(r) for r in aug_clean]
    first_fold = fam_leak_base[0]["fold_id"]
    other_fold = next(r["fold_id"] for r in fam_leak_base if r["fold_id"] != first_fold)
    fam_leak_base[0]["fold_id"] = other_fold
    fam_leak_aug[0]["fold_id"] = other_fold
    probes.append(("family_straddles_folds", fam_leak_base, fam_leak_aug))

    # 2. Duplicate subject within a fold
    dup_base = [dict(r) for r in base_clean] + [dict(base_clean[0])]
    dup_aug = [dict(r) for r in aug_clean] + [dict(aug_clean[0])]
    probes.append(("duplicate_subject_in_fold", dup_base, dup_aug))

    # 3. Mismatched fold alignment between baseline and augmented arms
    mismatch_base = [dict(r) for r in base_clean]
    mismatch_aug = [dict(r) for r in aug_clean]
    target_fam = mismatch_aug[0]["family_id"]
    target_fold = mismatch_aug[0]["fold_id"]
    alt_fold = next(r["fold_id"] for r in mismatch_aug if r["fold_id"] != target_fold)
    for row_a in mismatch_aug:
        if row_a["family_id"] == target_fam:
            row_a["fold_id"] = alt_fold
    probes.append(("mismatched_fold_alignment", mismatch_base, mismatch_aug))

    # 4. Non-finite probability guard
    nan_base = [dict(r) for r in base_clean]
    nan_aug = [dict(r) for r in aug_clean]
    nan_aug[0]["prob"] = float("nan")
    probes.append(("non_finite_probability", nan_base, nan_aug))

    results: list[LeakageGuardCheck] = []
    for name, b_rows, a_rows in probes:
        raised = False
        err_type = ""
        err_detail = ""
        try:
            validate_and_align_oof_arms(b_rows, a_rows)
        except ValueError as exc:
            raised = True
            err_type = type(exc).__name__
            err_detail = str(exc)

        safe_eval = evaluate_n2_gate_safe(b_rows, a_rows)
        observed = safe_eval["verdict"]
        passed = raised and observed == "invalid_leakage_or_schema"
        results.append(
            {
                "check_name": name,
                "expected_verdict": "invalid_leakage_or_schema",
                "observed_verdict": observed,
                "raised_fail_closed": raised,
                "error_type": err_type,
                "error_detail": err_detail,
                "passed": passed,
            }
        )
    return results


def run_qualification_suite(
    *,
    seed: int = QUALIFICATION_SEED,
    n_permutations: int = DEFAULT_MC_PERMUTATIONS,
    n_bootstrap: int = DEFAULT_BOOTSTRAP_REPLICATES,
) -> QualificationReceipt:
    """Execute the 4 deterministic synthetic control scenarios plus leakage guards."""
    specs: tuple[tuple[ScenarioName, str, N2Verdict, int], ...] = (
        (
            "orthogonal_true_signal",
            "E6 carries genuinely independent biological signal beyond frozen E4/E5.",
            "admit_incremental_e6",
            seed + 101,
        ),
        (
            "collinear_redundant_e6",
            "E6 is a noisy linear clone of frozen E4/E5 with no independent signal.",
            "held_no_incremental_information",
            seed + 202,
        ),
        (
            "pure_noise_e6",
            "E6 is pure independent random noise unrelated to outcomes.",
            "held_no_incremental_information",
            seed + 303,
        ),
        (
            "overconfident_miscalibrated_e6",
            "E6 applies sharp overconfident shifts degrading Brier and calibration.",
            "rejected_calibration_degradation",
            seed + 404,
        ),
    )

    scenarios: dict[ScenarioName, ScenarioResult] = {}
    first_clean: tuple[list[OofPredictionRecord], list[OofPredictionRecord]] | None = None

    for name, description, expected, scen_seed in specs:
        base_rows, aug_rows = _generate_synthetic_scenario_arms(name, seed=scen_seed)
        if first_clean is None:
            first_clean = (base_rows, aug_rows)
        evaluation = evaluate_n2_incremental_info(
            base_rows,
            aug_rows,
            n_permutations=n_permutations,
            n_bootstrap=n_bootstrap,
            seed=scen_seed,
        )
        observed = evaluation["verdict"]
        scenarios[name] = {
            "scenario_name": name,
            "description": description,
            "expected_verdict": expected,
            "observed_verdict": observed,
            "check_passed": (
                observed == expected
                and evaluation["promotes_t05_results"] is False
                and evaluation["admits_real_cohorts"] is False
                and evaluation["synthetic_only"] is True
            ),
            "evaluation": evaluation,
        }

    assert first_clean is not None
    leakage_checks = _run_leakage_guard_checks(first_clean[0], first_clean[1])
    all_scenarios_passed = all(item["check_passed"] for item in scenarios.values())
    all_leakage_passed = all(item["passed"] for item in leakage_checks)

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "milestones": ["T05.results"],
        "tracks": ["T05"],
        "scope": SCOPE_NOTICE,
        "promotes_t05_results": False,
        "admits_real_cohorts": False,
        "synthetic_only": True,
        "seed": seed,
        "thresholds": default_thresholds(),
        "all_scenarios_passed": all_scenarios_passed,
        "all_leakage_guards_passed": all_leakage_passed,
        "all_checks_passed": all_scenarios_passed and all_leakage_passed,
        "scenarios": scenarios,
        "leakage_guard_checks": leakage_checks,
    }


def render_qualification_markdown(receipt: QualificationReceipt) -> str:
    """Render an MD013/MD022/MD032/MD047-compliant qualification README."""
    lines = [
        "# T05.05 N2 Incremental Information Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies",
        "whether E6 multi-omic predictors add statistically and practically",
        "independent out-of-fold information beyond frozen E4/E5 baseline",
        "predictions under strict family/participant-grouped holdouts.",
        "",
        "## Qualification Summary",
        "",
        f"- Work package: `{receipt['work_package']}`",
        f"- Seed: `{receipt['seed']}`",
        f"- All scenario checks passed: `{receipt['all_scenarios_passed']}`",
        f"- All leakage guard checks passed: `{receipt['all_leakage_guards_passed']}`",
        f"- All checks passed: `{receipt['all_checks_passed']}`",
        f"- Promotes T05 results: `{receipt['promotes_t05_results']}`",
        f"- Admits real cohorts: `{receipt['admits_real_cohorts']}`",
        f"- Synthetic only: `{receipt['synthetic_only']}`",
        "",
        "## Synthetic Verification Scenarios",
    ]
    for name, item in receipt["scenarios"].items():
        ev = item["evaluation"]
        dll = ev["delta_log_likelihood"]
        db = ev["delta_brier"]
        base = ev["baseline"]
        aug = ev["augmented"]
        assert dll is not None and db is not None and base is not None and aug is not None
        ll_ci = dll["bootstrap_ci95"]
        lines.extend(
            [
                "",
                f"### `{name}`",
                "",
                f"- Expected verdict: `{item['expected_verdict']}`",
                f"- Observed verdict: `{item['observed_verdict']}`",
                f"- Check passed: `{item['check_passed']}`",
                (
                    f"- Delta log-likelihood: `{dll['overall_delta']:+.4f}` "
                    f"(95% CI `[{ll_ci['ci95_low']:+.4f}, {ll_ci['ci95_high']:+.4f}]`)"
                ),
                (
                    f"- Log-likelihood perm p (one-sided): "
                    f"`{dll['sign_flip']['p_value_one_sided_upper']:.4g}`"
                ),
                f"- Delta Brier: `{db['overall_delta']:+.4f}`",
                (
                    f"- Calibration slope (base -> aug): "
                    f"`{base['calibration']['slope']:.2f}` -> "
                    f"`{aug['calibration']['slope']:.2f}`"
                ),
                (
                    f"- Calibration ECE (base -> aug): "
                    f"`{base['calibration']['ece']:.3f}` -> "
                    f"`{aug['calibration']['ece']:.3f}`"
                ),
            ]
        )

    lines.extend(
        [
            "",
            "## Leakage and Schema Guard Controls",
            "",
            "All controls expect verdict `invalid_leakage_or_schema`.",
            "",
            "| Control | Observed Verdict | Fail Closed | Passed |",
            "| --- | --- | --- | --- |",
        ]
    )
    for chk in receipt["leakage_guard_checks"]:
        lines.append(
            f"| {chk['check_name']} | {chk['observed_verdict']} | "
            f"{chk['raised_fail_closed']} | {chk['passed']} |"
        )

    lines.extend(
        [
            "",
            "## Governance Boundary",
            "",
            "Synthetic scenarios qualify offline statistical and leakage-guard",
            "logic only. This receipt does not ingest real cohorts, admit",
            "patient data, promote `T05.results`, or authorize publication or",
            "escalation claims.",
            "",
        ]
    )
    return "\n".join(lines)


def _write_text_safe(path: Path, content: str, *, force: bool) -> None:
    if (path.exists() or path.is_symlink()) and not force:
        raise FileExistsError(f"Refusing to overwrite existing output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-json",
        type=Path,
        default=None,
        help="Path to write deterministic qualification receipt JSON.",
    )
    parser.add_argument(
        "--output-md",
        type=Path,
        default=None,
        help="Path to write MD013-compliant qualification README Markdown.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit 0 only if all 4 synthetic scenarios and leakage guards pass.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=QUALIFICATION_SEED,
        help="Deterministic seed for synthetic verification scenarios.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting existing --output-json or --output-md paths.",
    )
    args = parser.parse_args(argv)

    receipt = run_qualification_suite(seed=int(args.seed))
    if args.output_json is not None:
        _write_text_safe(
            Path(args.output_json),
            json.dumps(receipt, indent=2, sort_keys=True) + "\n",
            force=bool(args.force),
        )
    if args.output_md is not None:
        _write_text_safe(
            Path(args.output_md),
            render_qualification_markdown(receipt),
            force=bool(args.force),
        )

    summary = {
        "work_package": receipt["work_package"],
        "seed": receipt["seed"],
        "all_checks_passed": receipt["all_checks_passed"],
        "promotes_t05_results": receipt["promotes_t05_results"],
        "admits_real_cohorts": receipt["admits_real_cohorts"],
        "synthetic_only": receipt["synthetic_only"],
        "verdicts": {name: item["observed_verdict"] for name, item in receipt["scenarios"].items()},
        "output_json": str(args.output_json) if args.output_json is not None else None,
        "output_md": str(args.output_md) if args.output_md is not None else None,
    }
    print(json.dumps(summary, sort_keys=True))
    if args.check and not receipt["all_checks_passed"]:
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
