#!/usr/bin/env python3
"""T04 (E5) analytic normal-normal hierarchical regional model qualification harness.

Scope: offline synthetic calibration, whole-study LOSO holdout evaluation,
negative-transfer detection, outcome-edge exclusion checks, and incremental
refitting invariance (T04.02-T04.07). Does not admit clinical cohorts or promote
T04.results without separate T03.results completion and N0/N1 governance.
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

from t02_dmr_pathway_harness import chi2_upper_tail

CALIBRATION_SEED = 20261214
Z_95 = 1.959963984540054


class StudyRegionEffect(TypedDict):
    """Validated disease-minus-control regional effect row (T04.02 contract)."""

    study_id: str
    disease: str
    region_id: str
    effect: float
    se: float
    n_cases: int
    n_controls: int
    ontology_group: str
    outcome_edge_excluded: bool


class NoPoolEstimate(TypedDict):
    study_id: str
    disease: str
    estimate: float
    se: float
    ci_low: float
    ci_high: float


class CompletePoolResult(TypedDict):
    k: int
    pooled_mean: float
    pooled_se: float
    ci_low: float
    ci_high: float
    cochran_q: float
    df: int
    q_pvalue: float | None
    i_squared: float


class ShrinkageStudyResult(TypedDict):
    study_id: str
    disease: str
    observed_effect: float
    observed_se: float
    shrinkage_weight: float
    posterior_mean: float
    posterior_sd_conditional: float
    posterior_sd_marginal: float
    ci_low: float
    ci_high: float


class HierarchicalFitResult(TypedDict):
    estimator: Literal["dl", "pm"]
    k: int
    grand_mean: float
    grand_se: float
    tau_squared: float
    cochran_q: float
    i_squared: float
    converged: bool
    studies: list[ShrinkageStudyResult]


class SelectiveGroupResult(TypedDict):
    ontology_group: str
    k: int
    pooled: bool
    reason: str
    i_squared: float
    tau_squared: float
    studies: list[ShrinkageStudyResult]


class SelectivePoolResult(TypedDict):
    i2_threshold: float
    groups: list[SelectiveGroupResult]
    studies: list[ShrinkageStudyResult]


class ModelHoldoutMetrics(TypedDict):
    model: str
    n_holdouts: int
    rmse: float
    mae: float
    mean_log_score: float
    coverage_95: float
    delta_mse_vs_baseline: float
    delta_log_score_vs_baseline: float
    negative_transfer_detected: bool


class HoldoutAuditResult(TypedDict):
    k_studies: int
    baseline_model: str
    models: dict[str, ModelHoldoutMetrics]


class RefitInvarianceResult(TypedDict):
    permutations_checked: int
    max_abs_diff_grand_mean: float
    max_abs_diff_tau_squared: float
    max_abs_diff_posterior_mean: float
    tolerance: float
    passed: bool


class RegimeSummary(TypedDict):
    regime: str
    k_studies: int
    ontology_groups: list[str]
    complete_pooling: CompletePoolResult
    hierarchical_dl: HierarchicalFitResult
    hierarchical_pm: HierarchicalFitResult
    selective_pooling: SelectivePoolResult
    loso_holdout: HoldoutAuditResult
    refit_invariance: RefitInvarianceResult


class CalibrationSuiteReport(TypedDict):
    schema_version: int
    scope: str
    seed: int
    promotes_t04_results: bool
    admits_real_cohorts: bool
    input_digest_sha256: str
    regimes: list[RegimeSummary]


def _require_nonempty_str(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string; got {value!r}")
    return value.strip()


def _require_finite_float(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite real number; got {value!r}")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{label} must be finite; got {value!r}")
    return numeric


def _require_positive_int(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{label} must be an integer >= 1; got {value!r}")
    return value


def validate_effect_rows(rows: Sequence[Mapping[str, object]]) -> list[StudyRegionEffect]:
    """Validate T04.02 effect/SE rows and reject outcome-edge leakage or bad SEs."""
    if not rows:
        raise ValueError("At least one StudyRegionEffect row is required")
    validated: list[StudyRegionEffect] = []
    seen_keys: set[tuple[str, str]] = set()
    for idx, row in enumerate(rows):
        study_id = _require_nonempty_str(row.get("study_id"), f"rows[{idx}].study_id")
        disease = _require_nonempty_str(row.get("disease"), f"rows[{idx}].disease")
        region_id = _require_nonempty_str(row.get("region_id"), f"rows[{idx}].region_id")
        effect = _require_finite_float(row.get("effect"), f"rows[{idx}].effect")
        se = _require_finite_float(row.get("se"), f"rows[{idx}].se")
        if se <= 0.0:
            raise ValueError(f"rows[{idx}].se must be strictly positive; got {se}")
        n_cases = _require_positive_int(row.get("n_cases"), f"rows[{idx}].n_cases")
        n_controls = _require_positive_int(row.get("n_controls"), f"rows[{idx}].n_controls")
        ontology_group = _require_nonempty_str(
            row.get("ontology_group"), f"rows[{idx}].ontology_group"
        )
        excluded = row.get("outcome_edge_excluded")
        if not isinstance(excluded, bool):
            raise ValueError(f"rows[{idx}].outcome_edge_excluded must be a bool")
        if not excluded:
            raise ValueError(
                f"rows[{idx}] fails outcome-edge exclusion gate for ontology prior"
            )
        key = (study_id, region_id)
        if key in seen_keys:
            raise ValueError(f"Duplicate (study_id, region_id) entry: {key}")
        seen_keys.add(key)
        validated.append(
            {
                "study_id": study_id,
                "disease": disease,
                "region_id": region_id,
                "effect": effect,
                "se": se,
                "n_cases": n_cases,
                "n_controls": n_controls,
                "ontology_group": ontology_group,
                "outcome_edge_excluded": excluded,
            }
        )
    return validated


def fit_no_pooling(rows: Sequence[Mapping[str, object]]) -> list[NoPoolEstimate]:
    """Return separate-disease unpooled estimates and 95 percent Wald intervals."""
    clean = validate_effect_rows(rows)
    out: list[NoPoolEstimate] = []
    for row in clean:
        half = Z_95 * row["se"]
        out.append(
            {
                "study_id": row["study_id"],
                "disease": row["disease"],
                "estimate": row["effect"],
                "se": row["se"],
                "ci_low": row["effect"] - half,
                "ci_high": row["effect"] + half,
            }
        )
    return out


def fit_complete_pooling(rows: Sequence[Mapping[str, object]]) -> CompletePoolResult:
    """Inverse-variance weighted fixed-effect pooling with Cochran Q and I-squared."""
    clean = validate_effect_rows(rows)
    k = len(clean)
    weights = [1.0 / (r["se"] ** 2) for r in clean]
    sum_w = sum(weights)
    pooled_mean = sum(w * r["effect"] for w, r in zip(weights, clean, strict=True)) / sum_w
    pooled_se = math.sqrt(1.0 / sum_w)
    cochran_q = sum(
        w * ((r["effect"] - pooled_mean) ** 2) for w, r in zip(weights, clean, strict=True)
    )
    df = k - 1
    if df > 0:
        q_pvalue: float | None = chi2_upper_tail(cochran_q, float(df))
        i_squared = max(0.0, (cochran_q - df) / cochran_q) if cochran_q > 0.0 else 0.0
    else:
        q_pvalue = None
        i_squared = 0.0
    half = Z_95 * pooled_se
    return {
        "k": k,
        "pooled_mean": pooled_mean,
        "pooled_se": pooled_se,
        "ci_low": pooled_mean - half,
        "ci_high": pooled_mean + half,
        "cochran_q": cochran_q,
        "df": df,
        "q_pvalue": q_pvalue,
        "i_squared": i_squared,
    }


def _tau_squared_dl(effects: Sequence[float], ses: Sequence[float]) -> tuple[float, float, float]:
    k = len(effects)
    if k < 2:
        return 0.0, 0.0, 0.0
    weights = [1.0 / (s * s) for s in ses]
    sum_w = sum(weights)
    mu_fe = sum(w * y for w, y in zip(weights, effects, strict=True)) / sum_w
    q_stat = sum(w * ((y - mu_fe) ** 2) for w, y in zip(weights, effects, strict=True))
    df = k - 1
    c_denom = sum_w - (sum(w * w for w in weights) / sum_w)
    tau2 = max(0.0, (q_stat - df) / c_denom) if c_denom > 0.0 else 0.0
    i2 = max(0.0, (q_stat - df) / q_stat) if q_stat > 0.0 else 0.0
    return tau2, q_stat, i2


def _q_profile(effects: Sequence[float], ses: Sequence[float], tau2: float) -> float:
    weights = [1.0 / (s * s + tau2) for s in ses]
    sum_w = sum(weights)
    mu = sum(w * y for w, y in zip(weights, effects, strict=True)) / sum_w
    return sum(w * ((y - mu) ** 2) for w, y in zip(weights, effects, strict=True))


def _tau_squared_pm(
    effects: Sequence[float],
    ses: Sequence[float],
    *,
    tol: float = 1e-12,
    max_iter: int = 200,
) -> tuple[float, float, float, bool]:
    k = len(effects)
    if k < 2:
        return 0.0, 0.0, 0.0, True
    _, q0, i2 = _tau_squared_dl(effects, ses)
    df = float(k - 1)
    if q0 <= df:
        return 0.0, q0, i2, True

    low = 0.0
    high = max(1.0, q0)
    while _q_profile(effects, ses, high) > df and high < 1e12:
        high *= 2.0

    converged = False
    mid = low
    for _ in range(max_iter):
        mid = 0.5 * (low + high)
        q_mid = _q_profile(effects, ses, mid)
        if abs(q_mid - df) <= tol or (high - low) <= tol * max(1.0, mid):
            converged = True
            break
        if q_mid > df:
            low = mid
        else:
            high = mid
    return mid, q0, i2, converged


def fit_hierarchical_normal_normal(
    rows: Sequence[Mapping[str, object]],
    *,
    estimator: Literal["dl", "pm"] = "pm",
) -> HierarchicalFitResult:
    """Fit exact analytic normal-normal empirical-Bayes partial pooling."""
    clean = validate_effect_rows(rows)
    effects = [r["effect"] for r in clean]
    ses = [r["se"] for r in clean]
    if estimator == "dl":
        tau2, q_stat, i2 = _tau_squared_dl(effects, ses)
        converged = True
    elif estimator == "pm":
        tau2, q_stat, i2, converged = _tau_squared_pm(effects, ses)
    else:
        raise ValueError(f"Unsupported estimator: {estimator!r}")

    re_weights = [1.0 / (s * s + tau2) for s in ses]
    sum_re_w = sum(re_weights)
    grand_mean = sum(w * y for w, y in zip(re_weights, effects, strict=True)) / sum_re_w
    grand_var = 1.0 / sum_re_w
    grand_se = math.sqrt(grand_var)

    studies: list[ShrinkageStudyResult] = []
    for row in clean:
        var_i = row["se"] ** 2
        if tau2 == 0.0:
            shrink_b = 1.0
            post_mean = grand_mean
            cond_var = 0.0
            marg_var = grand_var
        else:
            shrink_b = var_i / (var_i + tau2)
            post_mean = (1.0 - shrink_b) * row["effect"] + shrink_b * grand_mean
            cond_var = shrink_b * tau2
            marg_var = cond_var + (shrink_b**2) * grand_var
        post_sd_cond = math.sqrt(cond_var)
        post_sd_marg = math.sqrt(marg_var)
        half = Z_95 * post_sd_marg
        studies.append(
            {
                "study_id": row["study_id"],
                "disease": row["disease"],
                "observed_effect": row["effect"],
                "observed_se": row["se"],
                "shrinkage_weight": shrink_b,
                "posterior_mean": post_mean,
                "posterior_sd_conditional": post_sd_cond,
                "posterior_sd_marginal": post_sd_marg,
                "ci_low": post_mean - half,
                "ci_high": post_mean + half,
            }
        )

    return {
        "estimator": estimator,
        "k": len(clean),
        "grand_mean": grand_mean,
        "grand_se": grand_se,
        "tau_squared": tau2,
        "cochran_q": q_stat,
        "i_squared": i2,
        "converged": converged,
        "studies": studies,
    }


def fit_selective_pooling(
    rows: Sequence[Mapping[str, object]],
    *,
    i2_threshold: float = 0.5,
) -> SelectivePoolResult:
    """Pool only within validated ontology groups whose heterogeneity I-squared <= threshold."""
    if not math.isfinite(i2_threshold) or i2_threshold < 0.0 or i2_threshold > 1.0:
        raise ValueError(f"i2_threshold must be in [0, 1]; got {i2_threshold}")
    clean = validate_effect_rows(rows)
    grouped: dict[str, list[StudyRegionEffect]] = {}
    for row in clean:
        grouped.setdefault(row["ontology_group"], []).append(row)

    group_results: list[SelectiveGroupResult] = []
    by_study: dict[str, ShrinkageStudyResult] = {}

    for group_name in sorted(grouped):
        members = grouped[group_name]
        if len(members) < 2:
            row = members[0]
            half = Z_95 * row["se"]
            entry: ShrinkageStudyResult = {
                "study_id": row["study_id"],
                "disease": row["disease"],
                "observed_effect": row["effect"],
                "observed_se": row["se"],
                "shrinkage_weight": 0.0,
                "posterior_mean": row["effect"],
                "posterior_sd_conditional": row["se"],
                "posterior_sd_marginal": row["se"],
                "ci_low": row["effect"] - half,
                "ci_high": row["effect"] + half,
            }
            by_study[row["study_id"]] = entry
            group_results.append(
                {
                    "ontology_group": group_name,
                    "k": 1,
                    "pooled": False,
                    "reason": "singleton_group_no_pooling",
                    "i_squared": 0.0,
                    "tau_squared": 0.0,
                    "studies": [entry],
                }
            )
            continue

        fit = fit_hierarchical_normal_normal(members, estimator="pm")
        if fit["i_squared"] <= i2_threshold:
            for item in fit["studies"]:
                by_study[item["study_id"]] = item
            group_results.append(
                {
                    "ontology_group": group_name,
                    "k": len(members),
                    "pooled": True,
                    "reason": "within_group_partial_pooling",
                    "i_squared": fit["i_squared"],
                    "tau_squared": fit["tau_squared"],
                    "studies": fit["studies"],
                }
            )
        else:
            unpooled: list[ShrinkageStudyResult] = []
            for row in members:
                half = Z_95 * row["se"]
                item_u: ShrinkageStudyResult = {
                    "study_id": row["study_id"],
                    "disease": row["disease"],
                    "observed_effect": row["effect"],
                    "observed_se": row["se"],
                    "shrinkage_weight": 0.0,
                    "posterior_mean": row["effect"],
                    "posterior_sd_conditional": row["se"],
                    "posterior_sd_marginal": row["se"],
                    "ci_low": row["effect"] - half,
                    "ci_high": row["effect"] + half,
                }
                by_study[row["study_id"]] = item_u
                unpooled.append(item_u)
            group_results.append(
                {
                    "ontology_group": group_name,
                    "k": len(members),
                    "pooled": False,
                    "reason": "heterogeneity_exceeds_threshold_fallback_unpooled",
                    "i_squared": fit["i_squared"],
                    "tau_squared": fit["tau_squared"],
                    "studies": unpooled,
                }
            )

    ordered_studies = [by_study[row["study_id"]] for row in clean]
    return {
        "i2_threshold": i2_threshold,
        "groups": group_results,
        "studies": ordered_studies,
    }


def _gaussian_log_score(observed: float, pred_mean: float, pred_var: float) -> float:
    return -0.5 * (math.log(2.0 * math.pi * pred_var) + ((observed - pred_mean) ** 2) / pred_var)


def evaluate_loso_holdout(
    rows: Sequence[Mapping[str, object]],
    *,
    i2_threshold: float = 0.5,
    prior_null_sd: float = 1.0,
) -> HoldoutAuditResult:
    """Evaluate whole-study leave-one-study-out predictions and detect negative transfer."""
    clean = validate_effect_rows(rows)
    if len(clean) < 2:
        raise ValueError("LOSO holdout evaluation requires at least 2 studies")
    if not math.isfinite(prior_null_sd) or prior_null_sd <= 0.0:
        raise ValueError(f"prior_null_sd must be positive and finite; got {prior_null_sd}")

    model_names = (
        "zero_null_baseline",
        "complete_pooling",
        "hierarchical_dl",
        "hierarchical_pm",
        "selective_pooling",
    )
    preds: dict[str, list[tuple[float, float, float]]] = {name: [] for name in model_names}

    for hold_idx, held in enumerate(clean):
        train = [row for idx, row in enumerate(clean) if idx != hold_idx]
        obs_y = held["effect"]
        obs_var = held["se"] ** 2

        preds["zero_null_baseline"].append((obs_y, 0.0, obs_var + prior_null_sd**2))

        cp = fit_complete_pooling(train)
        preds["complete_pooling"].append((obs_y, cp["pooled_mean"], obs_var + cp["pooled_se"] ** 2))

        hdl = fit_hierarchical_normal_normal(train, estimator="dl")
        preds["hierarchical_dl"].append(
            (obs_y, hdl["grand_mean"], obs_var + hdl["tau_squared"] + hdl["grand_se"] ** 2)
        )

        hpm = fit_hierarchical_normal_normal(train, estimator="pm")
        preds["hierarchical_pm"].append(
            (obs_y, hpm["grand_mean"], obs_var + hpm["tau_squared"] + hpm["grand_se"] ** 2)
        )

        same_group = [r for r in train if r["ontology_group"] == held["ontology_group"]]
        if len(same_group) >= 2:
            gfit = fit_hierarchical_normal_normal(same_group, estimator="pm")
            if gfit["i_squared"] <= i2_threshold:
                sel_mean = gfit["grand_mean"]
                sel_var = obs_var + gfit["tau_squared"] + gfit["grand_se"] ** 2
            else:
                sel_mean = 0.0
                sel_var = obs_var + prior_null_sd**2
        elif len(same_group) == 1:
            sel_mean = same_group[0]["effect"]
            sel_var = obs_var + same_group[0]["se"] ** 2 + (0.25 * prior_null_sd) ** 2
        else:
            sel_mean = 0.0
            sel_var = obs_var + prior_null_sd**2
        preds["selective_pooling"].append((obs_y, sel_mean, sel_var))

    raw_metrics: dict[str, tuple[float, float, float, float]] = {}
    for name in model_names:
        items = preds[name]
        n = len(items)
        mse = sum((y - m) ** 2 for y, m, _ in items) / n
        mae = sum(abs(y - m) for y, m, _ in items) / n
        log_score = sum(_gaussian_log_score(y, m, v) for y, m, v in items) / n
        covered = sum(
            1 for y, m, v in items if abs(y - m) <= Z_95 * math.sqrt(v)
        ) / n
        raw_metrics[name] = (mse, mae, log_score, covered)

    base_mse, _, base_log, _ = raw_metrics["zero_null_baseline"]
    models_out: dict[str, ModelHoldoutMetrics] = {}
    for name in model_names:
        mse, mae, log_score, covered = raw_metrics[name]
        delta_mse = mse - base_mse
        delta_log = log_score - base_log
        neg_transfer = name != "zero_null_baseline" and (delta_mse > 1e-12 or delta_log < -1e-12)
        models_out[name] = {
            "model": name,
            "n_holdouts": len(clean),
            "rmse": math.sqrt(mse),
            "mae": mae,
            "mean_log_score": log_score,
            "coverage_95": covered,
            "delta_mse_vs_baseline": delta_mse,
            "delta_log_score_vs_baseline": delta_log,
            "negative_transfer_detected": neg_transfer,
        }

    return {
        "k_studies": len(clean),
        "baseline_model": "zero_null_baseline",
        "models": models_out,
    }


def verify_incremental_refit_invariance(
    rows: Sequence[Mapping[str, object]],
    *,
    seed: int = CALIBRATION_SEED,
    n_permutations: int = 5,
    tolerance: float = 1e-12,
) -> RefitInvarianceResult:
    """Verify T04.07 joint refit invariance across deterministic row permutations."""
    clean = validate_effect_rows(rows)
    reference = fit_hierarchical_normal_normal(clean, estimator="pm")
    ref_by_id = {s["study_id"]: s["posterior_mean"] for s in reference["studies"]}
    rng = random.Random(seed)

    max_mu = 0.0
    max_tau = 0.0
    max_post = 0.0
    for _ in range(n_permutations):
        perm = list(clean)
        rng.shuffle(perm)
        fit = fit_hierarchical_normal_normal(perm, estimator="pm")
        max_mu = max(max_mu, abs(fit["grand_mean"] - reference["grand_mean"]))
        max_tau = max(max_tau, abs(fit["tau_squared"] - reference["tau_squared"]))
        for item in fit["studies"]:
            max_post = max(max_post, abs(item["posterior_mean"] - ref_by_id[item["study_id"]]))

    passed = max(max_mu, max_tau, max_post) <= tolerance
    return {
        "permutations_checked": n_permutations,
        "max_abs_diff_grand_mean": max_mu,
        "max_abs_diff_tau_squared": max_tau,
        "max_abs_diff_posterior_mean": max_post,
        "tolerance": tolerance,
        "passed": passed,
    }


def _build_synthetic_regimes(seed: int) -> list[tuple[str, list[StudyRegionEffect]]]:
    rng = random.Random(seed)

    def make_rows(
        prefix: str,
        specs: Sequence[tuple[str, str, float, float]],
    ) -> list[StudyRegionEffect]:
        out: list[StudyRegionEffect] = []
        for idx, (disease, group, mean_eff, se) in enumerate(specs, 1):
            obs = round(mean_eff + rng.gauss(0.0, se * 0.25), 6)
            out.append(
                {
                    "study_id": f"{prefix}_S{idx:02d}",
                    "disease": disease,
                    "region_id": f"reg_{prefix}_01",
                    "effect": obs,
                    "se": se,
                    "n_cases": 10 + idx,
                    "n_controls": 10 + idx,
                    "ontology_group": group,
                    "outcome_edge_excluded": True,
                }
            )
        return out

    regimes: list[tuple[str, list[StudyRegionEffect]]] = [
        (
            "homogeneous_shared",
            make_rows(
                "HOM",
                [
                    ("Kabuki", "chromatin_mod", 0.80, 0.14),
                    ("Sotos", "chromatin_mod", 0.78, 0.16),
                    ("Weaver", "chromatin_mod", 0.82, 0.18),
                    ("TBRS", "chromatin_mod", 0.76, 0.15),
                    ("Rubinstein", "chromatin_mod", 0.81, 0.17),
                ],
            ),
        ),
        (
            "moderate_heterogeneity",
            make_rows(
                "MOD",
                [
                    ("Kabuki", "chromatin_mod", 0.95, 0.15),
                    ("Sotos", "chromatin_mod", 0.65, 0.16),
                    ("Weaver", "chromatin_mod", 0.80, 0.19),
                    ("TBRS", "chromatin_mod", 0.50, 0.17),
                    ("SMARCA2", "chromatin_mod", 0.72, 0.18),
                ],
            ),
        ),
        (
            "discordant_negative_transfer_trap",
            make_rows(
                "NEG",
                [
                    ("Kabuki", "group_alpha", 1.40, 0.12),
                    ("Sotos", "group_alpha", 1.35, 0.13),
                    ("Weaver", "group_beta", -1.45, 0.12),
                    ("TBRS", "group_beta", -1.38, 0.14),
                    ("SingletonOutlier", "group_gamma", 0.05, 0.15),
                ],
            ),
        ),
        (
            "small_k_sparse",
            make_rows(
                "SP",
                [
                    ("Kabuki", "chromatin_mod", 0.60, 0.22),
                    ("Sotos", "chromatin_mod", 0.55, 0.25),
                    ("Weaver", "chromatin_mod", 0.62, 0.28),
                ],
            ),
        ),
    ]
    return regimes


def run_calibration_suite(seed: int = CALIBRATION_SEED) -> CalibrationSuiteReport:
    """Run all four T04 synthetic calibration regimes deterministically."""
    regimes_data = _build_synthetic_regimes(seed)
    canonical_bytes = json.dumps(regimes_data, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(canonical_bytes).hexdigest()

    summaries: list[RegimeSummary] = []
    for name, rows in regimes_data:
        summaries.append(
            {
                "regime": name,
                "k_studies": len(rows),
                "ontology_groups": sorted({r["ontology_group"] for r in rows}),
                "complete_pooling": fit_complete_pooling(rows),
                "hierarchical_dl": fit_hierarchical_normal_normal(rows, estimator="dl"),
                "hierarchical_pm": fit_hierarchical_normal_normal(rows, estimator="pm"),
                "selective_pooling": fit_selective_pooling(rows, i2_threshold=0.5),
                "loso_holdout": evaluate_loso_holdout(rows, i2_threshold=0.5),
                "refit_invariance": verify_incremental_refit_invariance(rows, seed=seed),
            }
        )

    return {
        "schema_version": 1,
        "scope": "T04 (E5) offline synthetic hierarchical regional calibration",
        "seed": seed,
        "promotes_t04_results": False,
        "admits_real_cohorts": False,
        "input_digest_sha256": digest,
        "regimes": summaries,
    }


def render_readme(report: CalibrationSuiteReport) -> str:
    """Render an MD013-compliant summary README for the T04 calibration bundle."""
    lines = [
        "# T04 Hierarchical Regional Model Qualification",
        "",
        "Scope: Offline synthetic calibration only (T04.02-T04.07).",
        "Does not admit real cohorts or promote T04.results.",
        f"Seed: {report['seed']}.",
        f"Input SHA-256: `{report['input_digest_sha256']}`.",
        "",
        "## Synthetic Regime Summary",
        "",
        "| Regime | k | PM tau2 | I2 | PM LOSO RMSE | Selective RMSE | Neg Transfer |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for reg in report["regimes"]:
        hpm = reg["hierarchical_pm"]
        loso = reg["loso_holdout"]["models"]
        pm_m = loso["hierarchical_pm"]
        sel_m = loso["selective_pooling"]
        lines.append(
            f"| {reg['regime']} | {reg['k_studies']} | {hpm['tau_squared']:.4f} "
            f"| {hpm['i_squared']:.3f} | {pm_m['rmse']:.4f} | {sel_m['rmse']:.4f} "
            f"| {pm_m['negative_transfer_detected']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Fresh output directory for synthetic calibration artifacts",
    )
    parser.add_argument("--seed", type=int, default=CALIBRATION_SEED, help="Deterministic RNG seed")
    args = parser.parse_args(argv)

    if args.out_dir.exists() or args.out_dir.is_symlink():
        raise FileExistsError(f"Use a fresh --out-dir; refusing to replace {args.out_dir}")

    report = run_calibration_suite(seed=args.seed)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "calibration-suite.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    spec = {
        "schema_version": 1,
        "scope": "T04 (E5) analytic normal-normal hierarchical regional model qualification",
        "models": [
            "no_pooling",
            "complete_pooling",
            "hierarchical_dl",
            "hierarchical_pm",
            "selective_pooling",
        ],
        "holdout_protocol": "whole_study_leave_one_study_out",
        "outcome_edge_exclusion_required": True,
        "promotes_t04_results": False,
    }
    (args.out_dir / "method-spec.json").write_text(
        json.dumps(spec, indent=2) + "\n", encoding="utf-8"
    )
    (args.out_dir / "README.md").write_text(render_readme(report), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(args.out_dir),
                "status": "calibration_complete",
                "regimes": len(report["regimes"]),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
