#!/usr/bin/env python3
"""Offline T04.06-T04.07 incremental joint refit and sensitivity qualification harness.

Scope: offline synthetic verification of normal-normal hierarchical regional posteriors,
exact incremental joint-refit invariance versus conjugate sequential updating and naive
equal-weight wave-summary pooling, prior-scale sensitivity sweeps, and leave-one-study-out
(LOSO) influence auditing. Does not admit real cohorts or promote T04.results.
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

QUALIFICATION_SEED = 20261215
Z_95 = 1.959963984540054
DEFAULT_TAU_PRIOR = 0.25
DEFAULT_TAU_GRID: tuple[float, ...] = (0.05, 0.15, 0.30, 0.60)
DEFAULT_REFIT_TOL = 1e-12
DEFAULT_NAIVE_DRIFT_TOL = 1e-3
DEFAULT_MAX_SHIFT_THRESHOLD = 0.15

StabilityStatus = Literal[
    "admitted_sensitivity_stable",
    "held_prior_or_study_unstable",
]


class StudyRegionEffect(TypedDict):
    """Validated per-study regional effect estimate for T04.06-T04.07 qualification."""

    study_id: str
    region_id: str
    effect: float
    se: float
    cohort_batch_id: str


class StudyShrinkageEstimate(TypedDict):
    study_id: str
    region_id: str
    cohort_batch_id: str
    observed_effect: float
    observed_se: float
    B_i: float
    theta_hat: float
    post_var: float
    ci_low: float
    ci_high: float


class RegionEmpiricalBayesPosterior(TypedDict):
    region_id: str
    k_studies: int
    tau_prior: float
    prior_mean: float
    mu_hat: float
    pooled_var: float
    B_i: float
    theta_hat: float
    post_var: float
    ci_low: float
    ci_high: float
    studies: list[StudyShrinkageEstimate]


class EmpiricalBayesFitResult(TypedDict):
    tau_prior: float
    prior_mean: float
    n_studies_total: int
    n_regions: int
    regions: dict[str, RegionEmpiricalBayesPosterior]


class RegionRefitComparison(TypedDict):
    region_id: str
    k_wave1: int
    k_wave2: int
    joint_theta_hat: float
    joint_post_var: float
    sequential_theta_hat: float
    sequential_post_var: float
    abs_diff_theta: float
    abs_diff_var: float
    order_permutation_diff: float
    naive_equal_weight_theta: float
    naive_abs_diff: float
    naive_drift_detected: bool


class IncrementalRefitResult(TypedDict):
    tau_prior: float
    prior_mean: float
    tol: float
    naive_drift_tol: float
    n_regions: int
    max_abs_diff: float
    max_order_permutation_diff: float
    joint_refit_invariant: bool
    max_naive_abs_diff: float
    naive_pooling_drift_detected: bool
    regions: dict[str, RegionRefitComparison]


class PriorScalePoint(TypedDict):
    tau_prior: float
    mu_hat: float
    B_i: float
    theta_hat: float
    post_var: float
    ci_low: float
    ci_high: float
    excludes_zero: bool
    abs_shift_from_baseline: float
    sign_flipped_vs_baseline: bool


class LosoStudyImpact(TypedDict):
    omitted_study_id: str
    theta_hat_without_study: float
    post_var_without_study: float
    ci_low_without_study: float
    ci_high_without_study: float
    abs_shift: float
    sign_flipped: bool
    excludes_zero: bool
    interval_exclusion_changed: bool


class RegionSensitivityAudit(TypedDict):
    region_id: str
    k_studies: int
    baseline_tau: float
    baseline_theta_hat: float
    baseline_post_var: float
    baseline_ci_low: float
    baseline_ci_high: float
    baseline_excludes_zero: bool
    prior_max_abs_shift: float
    prior_sign_flip_count: int
    prior_interval_exclusion_stable: bool
    loso_evaluable: bool
    loso_max_abs_shift: float
    loso_sign_flip_count: int
    loso_interval_exclusion_stable: bool
    max_abs_posterior_shift: float
    sign_flip_count: int
    interval_exclusion_stable: bool
    most_influential_study_id: str
    status: StabilityStatus
    instability_reasons: list[str]
    prior_sweep: list[PriorScalePoint]
    loso_refits: list[LosoStudyImpact]


class SensitivityAndLosoResult(TypedDict):
    tau_grid: list[float]
    baseline_tau: float
    prior_mean: float
    max_shift_threshold: float
    n_regions: int
    n_admitted_stable: int
    n_held_unstable: int
    regions: dict[str, RegionSensitivityAudit]


class QualificationScenarioReport(TypedDict):
    scenario: str
    description: str
    n_wave1_rows: int
    n_wave2_rows: int
    refit_check: IncrementalRefitResult
    sensitivity_audit: SensitivityAndLosoResult
    expected_checks_passed: bool


class MethodSpec(TypedDict):
    schema_version: int
    work_package_id: str
    scope: str
    promotes_t04_results: bool
    admits_real_cohorts: bool
    default_tau_prior: float
    default_tau_grid: list[float]
    refit_tolerance: float
    naive_drift_tolerance: float
    max_shift_threshold: float
    ci_z_multiplier: float


class QualificationSuiteReport(TypedDict):
    schema_version: int
    work_package_id: str
    scope: str
    promotes_t04_results: bool
    admits_real_cohorts: bool
    seed: int
    input_sha256: str
    all_checks_passed: bool
    scenarios: list[QualificationScenarioReport]


def _require_nonempty_str(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string; got {value!r}")
    return value.strip()


def _require_finite_float(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number; got {value!r}")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"{label} must be finite; got {value!r}")
    return num


def _require_positive_finite_float(value: object, label: str) -> float:
    num = _require_finite_float(value, label)
    if num <= 0.0:
        raise ValueError(f"{label} must be > 0; got {num}")
    return num


def _validate_prior_means(prior_means: Mapping[str, float] | None) -> dict[str, float]:
    if prior_means is None:
        return {}
    cleaned: dict[str, float] = {}
    for region_id, value in prior_means.items():
        clean_region = _require_nonempty_str(region_id, "prior_means key")
        cleaned[clean_region] = _require_finite_float(value, f"prior_means[{clean_region!r}]")
    return cleaned


def _sign(value: float) -> int:
    if value > 0.0:
        return 1
    if value < 0.0:
        return -1
    return 0


def _sign_flipped(reference: float, candidate: float) -> bool:
    ref_sign = _sign(reference)
    cand_sign = _sign(candidate)
    return ref_sign != 0 and cand_sign != 0 and ref_sign != cand_sign


def _excludes_zero(ci_low: float, ci_high: float) -> bool:
    return ci_low > 0.0 or ci_high < 0.0


def validate_study_region_effects(
    rows: Sequence[Mapping[str, object]],
) -> list[StudyRegionEffect]:
    """Validate (study_id, region_id, effect, se, cohort_batch_id) rows fail-closed."""
    if not rows:
        raise ValueError("Effect table must contain at least one study-region row")
    cleaned: list[StudyRegionEffect] = []
    seen_keys: set[tuple[str, str]] = set()
    for idx, row in enumerate(rows):
        study_id = _require_nonempty_str(row.get("study_id"), f"rows[{idx}].study_id")
        region_id = _require_nonempty_str(row.get("region_id"), f"rows[{idx}].region_id")
        cohort_batch_id = _require_nonempty_str(
            row.get("cohort_batch_id"), f"rows[{idx}].cohort_batch_id"
        )
        key = (study_id, region_id)
        if key in seen_keys:
            raise ValueError(f"Duplicate (study_id, region_id) entry: {key}")
        seen_keys.add(key)

        effect = _require_finite_float(row.get("effect"), f"rows[{idx}].effect")
        se = _require_positive_finite_float(row.get("se"), f"rows[{idx}].se")
        cleaned.append(
            {
                "study_id": study_id,
                "region_id": region_id,
                "effect": effect,
                "se": se,
                "cohort_batch_id": cohort_batch_id,
            }
        )
    return cleaned


def _group_by_region(
    rows: Sequence[StudyRegionEffect],
) -> dict[str, list[StudyRegionEffect]]:
    grouped: dict[str, list[StudyRegionEffect]] = {}
    for row in rows:
        grouped.setdefault(row["region_id"], []).append(row)
    return {
        region_id: sorted(grouped[region_id], key=lambda item: item["study_id"])
        for region_id in sorted(grouped)
    }


def fit_normal_normal_empirical_bayes(
    rows: Sequence[Mapping[str, object]],
    *,
    tau_prior: float = DEFAULT_TAU_PRIOR,
    prior_mean: float = 0.0,
    prior_means: Mapping[str, float] | None = None,
) -> EmpiricalBayesFitResult:
    """Compute exact conjugate common-effect normal-normal posteriors per region.

    Model per region r: theta_r ~ N(mu_0r, tau_prior^2) with independent study
    observations y_i | theta_r ~ N(theta_r, se_i^2). Both regional and per-study
    posteriors report the coherent shared posterior N(theta_hat, post_var), and
    each study's shrinkage factor B_i = (post_prec - 1/se_i^2) / post_prec gives
    its exact shrinkage toward the leave-one-out prior-plus-peer center.
    """
    clean_rows = validate_study_region_effects(rows)
    tau = _require_positive_finite_float(tau_prior, "tau_prior")
    default_prior_mean = _require_finite_float(prior_mean, "prior_mean")
    region_prior_map = _validate_prior_means(prior_means)

    tau_sq = tau * tau
    prior_prec = 1.0 / tau_sq
    grouped = _group_by_region(clean_rows)
    regions_out: dict[str, RegionEmpiricalBayesPosterior] = {}

    for region_id, reg_rows in grouped.items():
        mu_zero = region_prior_map.get(region_id, default_prior_mean)
        data_prec = sum(1.0 / (row["se"] * row["se"]) for row in reg_rows)
        weighted_sum = sum(row["effect"] / (row["se"] * row["se"]) for row in reg_rows)
        mu_hat = weighted_sum / data_prec
        pooled_var = 1.0 / data_prec

        post_prec = prior_prec + data_prec
        post_var = 1.0 / post_prec
        shrinkage_b = prior_prec / post_prec
        theta_hat = post_var * (prior_prec * mu_zero + weighted_sum)
        half_width = Z_95 * math.sqrt(post_var)
        ci_low = theta_hat - half_width
        ci_high = theta_hat + half_width
        if not all(
            math.isfinite(value)
            for value in (
                data_prec,
                weighted_sum,
                mu_hat,
                pooled_var,
                post_prec,
                post_var,
                shrinkage_b,
                theta_hat,
                ci_low,
                ci_high,
            )
        ):
            raise ValueError(f"Non-finite posterior arithmetic for region {region_id!r}")

        study_estimates: list[StudyShrinkageEstimate] = []
        for row in reg_rows:
            obs_prec = 1.0 / (row["se"] * row["se"])
            study_b = (post_prec - obs_prec) / post_prec
            study_estimates.append(
                {
                    "study_id": row["study_id"],
                    "region_id": region_id,
                    "cohort_batch_id": row["cohort_batch_id"],
                    "observed_effect": row["effect"],
                    "observed_se": row["se"],
                    "B_i": study_b,
                    "theta_hat": theta_hat,
                    "post_var": post_var,
                    "ci_low": ci_low,
                    "ci_high": ci_high,
                }
            )

        regions_out[region_id] = {
            "region_id": region_id,
            "k_studies": len(reg_rows),
            "tau_prior": tau,
            "prior_mean": mu_zero,
            "mu_hat": mu_hat,
            "pooled_var": pooled_var,
            "B_i": shrinkage_b,
            "theta_hat": theta_hat,
            "post_var": post_var,
            "ci_low": ci_low,
            "ci_high": ci_high,
            "studies": study_estimates,
        }

    return {
        "tau_prior": tau,
        "prior_mean": default_prior_mean,
        "n_studies_total": len(clean_rows),
        "n_regions": len(regions_out),
        "regions": regions_out,
    }


def verify_incremental_joint_refit(
    studies_wave1: Sequence[Mapping[str, object]],
    studies_wave2: Sequence[Mapping[str, object]],
    *,
    tau_prior: float = DEFAULT_TAU_PRIOR,
    prior_mean: float = 0.0,
    prior_means: Mapping[str, float] | None = None,
    tol: float = DEFAULT_REFIT_TOL,
    naive_drift_tol: float = DEFAULT_NAIVE_DRIFT_TOL,
) -> IncrementalRefitResult:
    """Compare full joint refit against conjugate sequential updating and naive wave averaging."""
    wave1 = validate_study_region_effects(studies_wave1)
    wave2 = validate_study_region_effects(studies_wave2)
    tau = _require_positive_finite_float(tau_prior, "tau_prior")
    default_prior_mean = _require_finite_float(prior_mean, "prior_mean")
    region_prior_map = _validate_prior_means(prior_means)
    refit_tol = _require_positive_finite_float(tol, "tol")
    drift_tol = _require_positive_finite_float(naive_drift_tol, "naive_drift_tol")

    combined = [*wave1, *wave2]
    reversed_combined = [*wave2, *wave1]
    joint_fit = fit_normal_normal_empirical_bayes(
        combined,
        tau_prior=tau,
        prior_mean=default_prior_mean,
        prior_means=region_prior_map,
    )
    reversed_fit = fit_normal_normal_empirical_bayes(
        reversed_combined,
        tau_prior=tau,
        prior_mean=default_prior_mean,
        prior_means=region_prior_map,
    )
    wave1_fit = fit_normal_normal_empirical_bayes(
        wave1,
        tau_prior=tau,
        prior_mean=default_prior_mean,
        prior_means=region_prior_map,
    )
    wave2_fit = fit_normal_normal_empirical_bayes(
        wave2,
        tau_prior=tau,
        prior_mean=default_prior_mean,
        prior_means=region_prior_map,
    )
    wave1_grouped = _group_by_region(wave1)
    wave2_grouped = _group_by_region(wave2)

    prior_prec = 1.0 / (tau * tau)
    max_abs_diff = 0.0
    max_order_diff = 0.0
    max_naive_diff = 0.0
    region_comparisons: dict[str, RegionRefitComparison] = {}

    for region_id in sorted(joint_fit["regions"]):
        joint_reg = joint_fit["regions"][region_id]
        rev_reg = reversed_fit["regions"][region_id]
        w1_rows = wave1_grouped.get(region_id, [])
        w2_rows = wave2_grouped.get(region_id, [])

        if region_id in wave1_fit["regions"]:
            w1_post = wave1_fit["regions"][region_id]
            seq_prior_mean = w1_post["theta_hat"]
            seq_prior_prec = 1.0 / w1_post["post_var"]
        else:
            seq_prior_mean = region_prior_map.get(region_id, default_prior_mean)
            seq_prior_prec = prior_prec

        w2_prec = sum(1.0 / (row["se"] * row["se"]) for row in w2_rows)
        w2_weighted = sum(row["effect"] / (row["se"] * row["se"]) for row in w2_rows)
        seq_post_prec = seq_prior_prec + w2_prec
        seq_post_var = 1.0 / seq_post_prec
        seq_theta_hat = seq_post_var * (seq_prior_prec * seq_prior_mean + w2_weighted)

        abs_diff_theta = abs(joint_reg["theta_hat"] - seq_theta_hat)
        abs_diff_var = abs(joint_reg["post_var"] - seq_post_var)
        order_diff = max(
            abs(joint_reg["theta_hat"] - rev_reg["theta_hat"]),
            abs(joint_reg["post_var"] - rev_reg["post_var"]),
        )
        max_abs_diff = max(max_abs_diff, abs_diff_theta, abs_diff_var, order_diff)
        max_order_diff = max(max_order_diff, order_diff)

        if region_id in wave1_fit["regions"] and region_id in wave2_fit["regions"]:
            naive_theta = 0.5 * (
                wave1_fit["regions"][region_id]["theta_hat"]
                + wave2_fit["regions"][region_id]["theta_hat"]
            )
        elif region_id in wave1_fit["regions"]:
            naive_theta = wave1_fit["regions"][region_id]["theta_hat"]
        else:
            naive_theta = wave2_fit["regions"][region_id]["theta_hat"]

        naive_diff = abs(naive_theta - joint_reg["theta_hat"])
        if not all(
            math.isfinite(value)
            for value in (
                seq_post_prec,
                seq_post_var,
                seq_theta_hat,
                abs_diff_theta,
                abs_diff_var,
                order_diff,
                naive_theta,
                naive_diff,
            )
        ):
            raise ValueError(f"Non-finite incremental refit arithmetic for region {region_id!r}")
        max_naive_diff = max(max_naive_diff, naive_diff)

        region_comparisons[region_id] = {
            "region_id": region_id,
            "k_wave1": len(w1_rows),
            "k_wave2": len(w2_rows),
            "joint_theta_hat": joint_reg["theta_hat"],
            "joint_post_var": joint_reg["post_var"],
            "sequential_theta_hat": seq_theta_hat,
            "sequential_post_var": seq_post_var,
            "abs_diff_theta": abs_diff_theta,
            "abs_diff_var": abs_diff_var,
            "order_permutation_diff": order_diff,
            "naive_equal_weight_theta": naive_theta,
            "naive_abs_diff": naive_diff,
            "naive_drift_detected": naive_diff > drift_tol,
        }

    return {
        "tau_prior": tau,
        "prior_mean": default_prior_mean,
        "tol": refit_tol,
        "naive_drift_tol": drift_tol,
        "n_regions": len(region_comparisons),
        "max_abs_diff": max_abs_diff,
        "max_order_permutation_diff": max_order_diff,
        "joint_refit_invariant": max_abs_diff <= refit_tol,
        "max_naive_abs_diff": max_naive_diff,
        "naive_pooling_drift_detected": max_naive_diff > drift_tol,
        "regions": region_comparisons,
    }


def _validate_tau_grid(tau_grid: Sequence[float]) -> list[float]:
    if len(tau_grid) < 2:
        raise ValueError("tau_grid must contain at least two positive scales")
    cleaned = [
        _require_positive_finite_float(val, f"tau_grid[{idx}]") for idx, val in enumerate(tau_grid)
    ]
    unique_sorted = sorted(set(cleaned))
    if len(unique_sorted) != len(cleaned):
        raise ValueError("tau_grid must not contain duplicate prior scales")
    return unique_sorted


def run_prior_sensitivity_and_loso(
    rows: Sequence[Mapping[str, object]],
    *,
    tau_grid: Sequence[float] = DEFAULT_TAU_GRID,
    baseline_tau: float | None = None,
    prior_mean: float = 0.0,
    prior_means: Mapping[str, float] | None = None,
    max_shift_threshold: float = DEFAULT_MAX_SHIFT_THRESHOLD,
) -> SensitivityAndLosoResult:
    """Sweep tau_prior scales and run leave-one-study-out (LOSO) influence refits per region."""
    clean_rows = validate_study_region_effects(rows)
    sorted_grid = _validate_tau_grid(tau_grid)
    default_prior_mean = _require_finite_float(prior_mean, "prior_mean")
    region_prior_map = _validate_prior_means(prior_means)
    shift_limit = _require_positive_finite_float(max_shift_threshold, "max_shift_threshold")

    if baseline_tau is None:
        tau_ref = sorted_grid[len(sorted_grid) // 2]
    else:
        tau_ref = _require_positive_finite_float(baseline_tau, "baseline_tau")

    baseline_fit = fit_normal_normal_empirical_bayes(
        clean_rows,
        tau_prior=tau_ref,
        prior_mean=default_prior_mean,
        prior_means=region_prior_map,
    )
    grid_fits = [
        fit_normal_normal_empirical_bayes(
            clean_rows,
            tau_prior=tau_val,
            prior_mean=default_prior_mean,
            prior_means=region_prior_map,
        )
        for tau_val in sorted_grid
    ]
    grouped = _group_by_region(clean_rows)

    audits: dict[str, RegionSensitivityAudit] = {}
    n_admitted = 0
    n_held = 0

    for region_id, reg_rows in grouped.items():
        base_reg = baseline_fit["regions"][region_id]
        base_theta = base_reg["theta_hat"]
        base_excl = _excludes_zero(base_reg["ci_low"], base_reg["ci_high"])

        prior_points: list[PriorScalePoint] = []
        prior_max_shift = 0.0
        prior_flips = 0
        prior_excl_flags: set[bool] = {base_excl}
        for tau_val, fit in zip(sorted_grid, grid_fits, strict=True):
            reg_post = fit["regions"][region_id]
            shift = abs(reg_post["theta_hat"] - base_theta)
            flipped = _sign_flipped(base_theta, reg_post["theta_hat"])
            excl = _excludes_zero(reg_post["ci_low"], reg_post["ci_high"])
            prior_max_shift = max(prior_max_shift, shift)
            if flipped:
                prior_flips += 1
            prior_excl_flags.add(excl)
            prior_points.append(
                {
                    "tau_prior": tau_val,
                    "mu_hat": reg_post["mu_hat"],
                    "B_i": reg_post["B_i"],
                    "theta_hat": reg_post["theta_hat"],
                    "post_var": reg_post["post_var"],
                    "ci_low": reg_post["ci_low"],
                    "ci_high": reg_post["ci_high"],
                    "excludes_zero": excl,
                    "abs_shift_from_baseline": shift,
                    "sign_flipped_vs_baseline": flipped,
                }
            )
        prior_excl_stable = len(prior_excl_flags) == 1

        loso_refits: list[LosoStudyImpact] = []
        if len(reg_rows) < 2:
            loso_evaluable = False
            loso_max_shift = 0.0
            loso_flips = 0
            loso_excl_stable = False
            most_influential = reg_rows[0]["study_id"]
        else:
            loso_evaluable = True
            loso_max_shift = 0.0
            loso_flips = 0
            loso_excl_stable = True
            best_shift = -1.0
            most_influential = reg_rows[0]["study_id"]
            for idx, omitted in enumerate(reg_rows):
                remaining = [*reg_rows[:idx], *reg_rows[idx + 1 :]]
                loso_fit = fit_normal_normal_empirical_bayes(
                    remaining,
                    tau_prior=tau_ref,
                    prior_mean=default_prior_mean,
                    prior_means=region_prior_map,
                )
                loso_reg = loso_fit["regions"][region_id]
                shift = abs(loso_reg["theta_hat"] - base_theta)
                flipped = _sign_flipped(base_theta, loso_reg["theta_hat"])
                excl = _excludes_zero(loso_reg["ci_low"], loso_reg["ci_high"])
                excl_changed = excl != base_excl
                loso_max_shift = max(loso_max_shift, shift)
                if flipped:
                    loso_flips += 1
                if excl_changed:
                    loso_excl_stable = False
                if shift > best_shift:
                    best_shift = shift
                    most_influential = omitted["study_id"]
                loso_refits.append(
                    {
                        "omitted_study_id": omitted["study_id"],
                        "theta_hat_without_study": loso_reg["theta_hat"],
                        "post_var_without_study": loso_reg["post_var"],
                        "ci_low_without_study": loso_reg["ci_low"],
                        "ci_high_without_study": loso_reg["ci_high"],
                        "abs_shift": shift,
                        "sign_flipped": flipped,
                        "excludes_zero": excl,
                        "interval_exclusion_changed": excl_changed,
                    }
                )

        max_shift = max(prior_max_shift, loso_max_shift)
        total_flips = prior_flips + loso_flips
        interval_stable = prior_excl_stable and loso_excl_stable

        reasons: list[str] = []
        if not loso_evaluable:
            reasons.append("insufficient_studies_for_loso")
        if prior_max_shift > shift_limit:
            reasons.append("prior_scale_shift_exceeds_threshold")
        if loso_max_shift > shift_limit:
            reasons.append("loso_shift_exceeds_threshold")
        if prior_flips > 0:
            reasons.append("prior_scale_sign_flip")
        if loso_flips > 0:
            reasons.append("loso_sign_flip")
        if not prior_excl_stable:
            reasons.append("prior_interval_exclusion_unstable")
        if loso_evaluable and not loso_excl_stable:
            reasons.append("loso_interval_exclusion_unstable")

        status: StabilityStatus
        if reasons:
            status = "held_prior_or_study_unstable"
            n_held += 1
        else:
            status = "admitted_sensitivity_stable"
            n_admitted += 1

        audits[region_id] = {
            "region_id": region_id,
            "k_studies": len(reg_rows),
            "baseline_tau": tau_ref,
            "baseline_theta_hat": base_theta,
            "baseline_post_var": base_reg["post_var"],
            "baseline_ci_low": base_reg["ci_low"],
            "baseline_ci_high": base_reg["ci_high"],
            "baseline_excludes_zero": base_excl,
            "prior_max_abs_shift": prior_max_shift,
            "prior_sign_flip_count": prior_flips,
            "prior_interval_exclusion_stable": prior_excl_stable,
            "loso_evaluable": loso_evaluable,
            "loso_max_abs_shift": loso_max_shift,
            "loso_sign_flip_count": loso_flips,
            "loso_interval_exclusion_stable": loso_excl_stable,
            "max_abs_posterior_shift": max_shift,
            "sign_flip_count": total_flips,
            "interval_exclusion_stable": interval_stable,
            "most_influential_study_id": most_influential,
            "status": status,
            "instability_reasons": reasons,
            "prior_sweep": prior_points,
            "loso_refits": loso_refits,
        }

    return {
        "tau_grid": sorted_grid,
        "baseline_tau": tau_ref,
        "prior_mean": default_prior_mean,
        "max_shift_threshold": shift_limit,
        "n_regions": len(audits),
        "n_admitted_stable": n_admitted,
        "n_held_unstable": n_held,
        "regions": audits,
    }


def _make_row(
    study_id: str,
    region_id: str,
    effect: float,
    se: float,
    cohort_batch_id: str,
) -> StudyRegionEffect:
    return {
        "study_id": study_id,
        "region_id": region_id,
        "effect": round(effect, 6),
        "se": round(se, 6),
        "cohort_batch_id": cohort_batch_id,
    }


def build_method_spec() -> MethodSpec:
    """Return the frozen T04.06-T04.07 offline qualification method specification."""
    return {
        "schema_version": 1,
        "work_package_id": "WP-T04-INCREMENTAL-REFIT-01",
        "scope": (
            "Offline T04.06-T04.07 synthetic qualification for incremental joint refit "
            "consistency, prior-scale sensitivity, and LOSO influence auditing."
        ),
        "promotes_t04_results": False,
        "admits_real_cohorts": False,
        "default_tau_prior": DEFAULT_TAU_PRIOR,
        "default_tau_grid": list(DEFAULT_TAU_GRID),
        "refit_tolerance": DEFAULT_REFIT_TOL,
        "naive_drift_tolerance": DEFAULT_NAIVE_DRIFT_TOL,
        "max_shift_threshold": DEFAULT_MAX_SHIFT_THRESHOLD,
        "ci_z_multiplier": Z_95,
    }


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuiteReport:
    """Run deterministic offline T04.06-T04.07 synthetic qualification scenarios."""
    if type(seed) is not int:
        raise ValueError(f"seed must be an integer; got {seed!r}")
    rng = random.Random(seed)

    def jitter(scale: float) -> float:
        return rng.uniform(-scale, scale)

    # Scenario 1: Stable multi-wave incremental refit with unequal wave precision.
    s1_wave1 = [
        _make_row("S1_W1_A", "reg_stable_1", 0.24 + jitter(0.005), 0.14, "batch_w1"),
        _make_row("S1_W1_B", "reg_stable_1", 0.26 + jitter(0.005), 0.13, "batch_w1"),
        _make_row("S1_W1_A", "reg_stable_2", -0.25 + jitter(0.005), 0.14, "batch_w1"),
        _make_row("S1_W1_B", "reg_stable_2", -0.27 + jitter(0.005), 0.13, "batch_w1"),
    ]
    s1_wave2 = [
        _make_row("S1_W2_C", "reg_stable_1", 0.42 + jitter(0.005), 0.04, "batch_w2"),
        _make_row("S1_W2_D", "reg_stable_1", 0.43 + jitter(0.005), 0.04, "batch_w2"),
        _make_row("S1_W2_E", "reg_stable_1", 0.41 + jitter(0.005), 0.045, "batch_w2"),
        _make_row("S1_W2_C", "reg_stable_2", -0.43 + jitter(0.005), 0.04, "batch_w2"),
        _make_row("S1_W2_D", "reg_stable_2", -0.41 + jitter(0.005), 0.04, "batch_w2"),
        _make_row("S1_W2_E", "reg_stable_2", -0.42 + jitter(0.005), 0.045, "batch_w2"),
    ]
    s1_refit = verify_incremental_joint_refit(s1_wave1, s1_wave2, tau_prior=DEFAULT_TAU_PRIOR)
    s1_audit = run_prior_sensitivity_and_loso(
        [*s1_wave1, *s1_wave2],
        tau_grid=DEFAULT_TAU_GRID,
        baseline_tau=0.30,
    )
    s1_passed = (
        s1_refit["joint_refit_invariant"]
        and s1_refit["naive_pooling_drift_detected"]
        and s1_audit["n_admitted_stable"] == 2
        and s1_audit["n_held_unstable"] == 0
    )

    # Scenario 2: Directional prior conflict triggers prior-scale sign flip.
    s2_wave1 = [
        _make_row("S2_W1_A", "reg_prior_conflict", -0.18 + jitter(0.005), 0.14, "batch_w1"),
        _make_row("S2_W1_B", "reg_prior_conflict", -0.16 + jitter(0.005), 0.15, "batch_w1"),
    ]
    s2_wave2 = [
        _make_row("S2_W2_C", "reg_prior_conflict", -0.20 + jitter(0.005), 0.13, "batch_w2"),
        _make_row("S2_W2_D", "reg_prior_conflict", -0.17 + jitter(0.005), 0.14, "batch_w2"),
    ]
    s2_prior_mean = 0.35
    s2_refit = verify_incremental_joint_refit(
        s2_wave1,
        s2_wave2,
        tau_prior=DEFAULT_TAU_PRIOR,
        prior_mean=s2_prior_mean,
    )
    s2_audit = run_prior_sensitivity_and_loso(
        [*s2_wave1, *s2_wave2],
        tau_grid=DEFAULT_TAU_GRID,
        baseline_tau=0.30,
        prior_mean=s2_prior_mean,
    )
    s2_reg = s2_audit["regions"]["reg_prior_conflict"]
    s2_passed = (
        s2_refit["joint_refit_invariant"]
        and s2_reg["prior_sign_flip_count"] > 0
        and s2_reg["status"] == "held_prior_or_study_unstable"
    )

    # Scenario 3: Single dominant outlier study triggers LOSO sign flip and hold.
    s3_wave1 = [
        _make_row("S3_BASE_A", "reg_outlier", -0.09 + jitter(0.005), 0.11, "batch_w1"),
        _make_row("S3_BASE_B", "reg_outlier", -0.10 + jitter(0.005), 0.10, "batch_w1"),
    ]
    s3_wave2 = [
        _make_row("S3_BASE_C", "reg_outlier", -0.08 + jitter(0.005), 0.11, "batch_w2"),
        _make_row("S3_OUTLIER", "reg_outlier", 0.72 + jitter(0.005), 0.04, "batch_w2"),
    ]
    s3_refit = verify_incremental_joint_refit(s3_wave1, s3_wave2, tau_prior=DEFAULT_TAU_PRIOR)
    s3_audit = run_prior_sensitivity_and_loso(
        [*s3_wave1, *s3_wave2],
        tau_grid=DEFAULT_TAU_GRID,
        baseline_tau=0.30,
    )
    s3_reg = s3_audit["regions"]["reg_outlier"]
    s3_passed = (
        s3_refit["joint_refit_invariant"]
        and s3_refit["naive_pooling_drift_detected"]
        and s3_reg["loso_sign_flip_count"] >= 1
        and s3_reg["most_influential_study_id"] == "S3_OUTLIER"
        and s3_reg["status"] == "held_prior_or_study_unstable"
    )

    # Scenario 4: Borderline signal with LOSO interval-exclusion instability.
    s4_wave1 = [
        _make_row("S4_W1_A", "reg_borderline", 0.26 + jitter(0.005), 0.10, "batch_w1"),
        _make_row("S4_W1_B", "reg_borderline", 0.06 + jitter(0.005), 0.12, "batch_w1"),
    ]
    s4_wave2 = [
        _make_row("S4_W2_C", "reg_borderline", 0.05 + jitter(0.005), 0.12, "batch_w2"),
    ]
    s4_refit = verify_incremental_joint_refit(s4_wave1, s4_wave2, tau_prior=DEFAULT_TAU_PRIOR)
    s4_audit = run_prior_sensitivity_and_loso(
        [*s4_wave1, *s4_wave2],
        tau_grid=DEFAULT_TAU_GRID,
        baseline_tau=0.30,
    )
    s4_reg = s4_audit["regions"]["reg_borderline"]
    s4_passed = (
        s4_refit["joint_refit_invariant"]
        and not s4_reg["interval_exclusion_stable"]
        and s4_reg["status"] == "held_prior_or_study_unstable"
    )

    scenarios: list[QualificationScenarioReport] = [
        {
            "scenario": "stable_incremental_refit",
            "description": (
                "Two waves with unequal precision; proves exact joint-vs-sequential "
                "equivalence, naive-pooling drift detection, and stable sensitivity admission."
            ),
            "n_wave1_rows": len(s1_wave1),
            "n_wave2_rows": len(s1_wave2),
            "refit_check": s1_refit,
            "sensitivity_audit": s1_audit,
            "expected_checks_passed": s1_passed,
        },
        {
            "scenario": "prior_conflict_sign_flip",
            "description": (
                "Directional prior opposing observed data; proves tau_prior sweep detects "
                "sign flips and holds unstable regions."
            ),
            "n_wave1_rows": len(s2_wave1),
            "n_wave2_rows": len(s2_wave2),
            "refit_check": s2_refit,
            "sensitivity_audit": s2_audit,
            "expected_checks_passed": s2_passed,
        },
        {
            "scenario": "loso_single_outlier_study",
            "description": (
                "Single high-precision outlier study drives pooled direction; proves LOSO "
                "identifies the influential study and holds the region."
            ),
            "n_wave1_rows": len(s3_wave1),
            "n_wave2_rows": len(s3_wave2),
            "refit_check": s3_refit,
            "sensitivity_audit": s3_audit,
            "expected_checks_passed": s3_passed,
        },
        {
            "scenario": "borderline_interval_instability",
            "description": (
                "Borderline regional signal where omitting one study crosses zero; proves "
                "interval-exclusion instability is flagged and held."
            ),
            "n_wave1_rows": len(s4_wave1),
            "n_wave2_rows": len(s4_wave2),
            "refit_check": s4_refit,
            "sensitivity_audit": s4_audit,
            "expected_checks_passed": s4_passed,
        },
    ]

    input_payload = {
        "seed": seed,
        "s1": [s1_wave1, s1_wave2],
        "s2": [s2_wave1, s2_wave2],
        "s3": [s3_wave1, s3_wave2],
        "s4": [s4_wave1, s4_wave2],
    }
    input_sha = hashlib.sha256(
        json.dumps(input_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()

    return {
        "schema_version": 1,
        "work_package_id": "WP-T04-INCREMENTAL-REFIT-01",
        "scope": "Offline T04.06-T04.07 incremental refit and sensitivity qualification",
        "promotes_t04_results": False,
        "admits_real_cohorts": False,
        "seed": seed,
        "input_sha256": input_sha,
        "all_checks_passed": all(item["expected_checks_passed"] for item in scenarios),
        "scenarios": scenarios,
    }


def render_readme(report: QualificationSuiteReport) -> str:
    """Render concise Markdown summary with lines bounded for MD013 compliance."""
    lines = [
        "# T04 Incremental Refit and Sensitivity Qualification",
        "",
        "Scope: Offline synthetic qualification for T04.06-T04.07 only.",
        "Real cohorts admitted: False. Promotes T04.results: False.",
        f"Seed: {report['seed']}.",
        f"All qualification checks passed: {report['all_checks_passed']}.",
        f"Input SHA-256: `{report['input_sha256']}`.",
        "",
        "## Scenario Summary",
        "",
        "| Scenario | Max Refit Diff | Invariant | Naive Drift | Stable | Held | Pass |",
        "| --- | ---: | --- | --- | ---: | ---: | --- |",
    ]
    for item in report["scenarios"]:
        refit = item["refit_check"]
        audit = item["sensitivity_audit"]
        lines.append(
            f"| {item['scenario']} | {refit['max_abs_diff']:.2e} | "
            f"{refit['joint_refit_invariant']} | {refit['naive_pooling_drift_detected']} | "
            f"{audit['n_admitted_stable']} | {audit['n_held_unstable']} | "
            f"{item['expected_checks_passed']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Run offline qualification suite and write deterministic outputs to --out-dir."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Fresh directory for T04 incremental refit and sensitivity outputs.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=QUALIFICATION_SEED,
        help="Deterministic PRNG seed for synthetic qualification scenarios.",
    )
    args = parser.parse_args(argv)
    out_dir = Path(args.out_dir)
    seed = int(args.seed)

    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Use a fresh --out-dir; refusing to replace {out_dir}")

    report = run_qualification_suite(seed=seed)
    spec = build_method_spec()
    readme = render_readme(report)

    out_dir.mkdir(parents=True, exist_ok=False)
    (out_dir / "t04-incremental-refit-sensitivity.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "method-spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    (out_dir / "README.md").write_text(readme, encoding="utf-8")

    status = (
        "t04_incremental_refit_qualification_complete"
        if report["all_checks_passed"]
        else "t04_incremental_refit_qualification_failed"
    )
    print(
        json.dumps(
            {
                "status": status,
                "out_dir": str(out_dir),
                "scenarios": len(report["scenarios"]),
                "all_checks_passed": report["all_checks_passed"],
                "promotes_t04_results": report["promotes_t04_results"],
                "admits_real_cohorts": report["admits_real_cohorts"],
            }
        )
    )
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
