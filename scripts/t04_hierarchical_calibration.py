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
    """Validated per-study regional effect estimate for T04 hierarchical pooling."""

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
    region_id: str
    disease: str
    effect: float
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
    p_heterogeneity: float
    i_squared: float


class ShrinkageStudyResult(TypedDict):
    study_id: str
    region_id: str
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
    p_heterogeneity: float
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
    n_holdouts: int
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
    k: int
    dl_tau_squared: float
    pm_tau_squared: float
    i_squared: float
    pm_loso_rmse: float
    selective_loso_rmse: float
    pm_negative_transfer: bool
    selective_negative_transfer: bool
    refit_invariance_passed: bool
    holdout: HoldoutAuditResult


class CalibrationSuiteReport(TypedDict):
    schema_version: int
    scope: str
    real_clinical_data: bool
    promotes_t04_results: bool
    seed: int
    input_sha256: str
    regimes: list[RegimeSummary]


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


def _require_positive_int(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{label} must be an integer > 0; got {value!r}")
    return value


def validate_effect_rows(rows: Sequence[Mapping[str, object]]) -> list[StudyRegionEffect]:
    """Validate regional effect rows and enforce T04.06 outcome-edge exclusion."""
    if not rows:
        raise ValueError("Effect table must contain at least one study row")
    cleaned: list[StudyRegionEffect] = []
    seen_keys: set[tuple[str, str]] = set()
    for idx, row in enumerate(rows):
        study_id = _require_nonempty_str(row.get("study_id"), f"rows[{idx}].study_id")
        disease = _require_nonempty_str(row.get("disease"), f"rows[{idx}].disease")
        region_id = _require_nonempty_str(row.get("region_id"), f"rows[{idx}].region_id")
        key = (study_id, region_id)
        if key in seen_keys:
            raise ValueError(f"Duplicate (study_id, region_id) entry: {key}")
        seen_keys.add(key)

        effect = _require_finite_float(row.get("effect"), f"rows[{idx}].effect")
        se = _require_finite_float(row.get("se"), f"rows[{idx}].se")
        if se <= 0.0:
            raise ValueError(f"rows[{idx}].se must be > 0; got {se}")

        n_cases = _require_positive_int(row.get("n_cases"), f"rows[{idx}].n_cases")
        n_controls = _require_positive_int(row.get("n_controls"), f"rows[{idx}].n_controls")
        ontology_group = _require_nonempty_str(
            row.get("ontology_group"), f"rows[{idx}].ontology_group"
        )
        excluded = row.get("outcome_edge_excluded")
        if not isinstance(excluded, bool):
            raise ValueError(f"rows[{idx}].outcome_edge_excluded must be bool; got {excluded!r}")
        if not excluded:
            raise ValueError(
                f"rows[{idx}] ({study_id}) violates T04.06: outcome-derived edges must be excluded"
            )
        cleaned.append(
            {
                "study_id": study_id,
                "disease": disease,
                "region_id": region_id,
                "effect": effect,
                "se": se,
                "n_cases": n_cases,
                "n_controls": n_controls,
                "ontology_group": ontology_group,
                "outcome_edge_excluded": True,
            }
        )
    return cleaned


def fit_no_pooling(rows: Sequence[Mapping[str, object]]) -> list[NoPoolEstimate]:
    """Return unpooled per-study regional estimates with Wald 95% confidence intervals."""
    clean = validate_effect_rows(rows)
    out: list[NoPoolEstimate] = []
    for row in clean:
        half = Z_95 * row["se"]
        out.append(
            {
                "study_id": row["study_id"],
                "region_id": row["region_id"],
                "disease": row["disease"],
                "effect": row["effect"],
                "se": row["se"],
                "ci_low": row["effect"] - half,
                "ci_high": row["effect"] + half,
            }
        )
    return out


def fit_complete_pooling(rows: Sequence[Mapping[str, object]]) -> CompletePoolResult:
    """Compute fixed-effect inverse-variance complete pooling and Cochran's Q."""
    clean = validate_effect_rows(rows)
    weights = [1.0 / (row["se"] ** 2) for row in clean]
    sum_w = sum(weights)
    pooled_mean = sum(w * row["effect"] for w, row in zip(weights, clean, strict=True)) / sum_w
    pooled_se = math.sqrt(1.0 / sum_w)
    half = Z_95 * pooled_se
    k = len(clean)
    df = k - 1
    q_stat = sum(
        w * ((row["effect"] - pooled_mean) ** 2) for w, row in zip(weights, clean, strict=True)
    )
    if df > 0:
        p_het = chi2_upper_tail(q_stat, float(df))
        i2 = max(0.0, (q_stat - df) / q_stat) if q_stat > 0.0 else 0.0
    else:
        p_het = 1.0
        i2 = 0.0
    return {
        "k": k,
        "pooled_mean": pooled_mean,
        "pooled_se": pooled_se,
        "ci_low": pooled_mean - half,
        "ci_high": pooled_mean + half,
        "cochran_q": q_stat,
        "df": df,
        "p_heterogeneity": p_het,
        "i_squared": i2,
    }


def _tau_squared_dl(effects: Sequence[float], ses: Sequence[float]) -> tuple[float, float, float]:
    """DerSimonian-Laird tau^2 estimator plus Cochran Q and I^2."""
    k = len(effects)
    if k < 2:
        return 0.0, 0.0, 0.0
    weights = [1.0 / (s * s) for s in ses]
    sum_w = sum(weights)
    sum_w2 = sum(w * w for w in weights)
    mu_fe = sum(w * y for w, y in zip(weights, effects, strict=True)) / sum_w
    q_stat = sum(w * ((y - mu_fe) ** 2) for w, y in zip(weights, effects, strict=True))
    denom = sum_w - (sum_w2 / sum_w)
    tau2 = max(0.0, (q_stat - (k - 1)) / denom) if denom > 0.0 else 0.0
    i2 = max(0.0, (q_stat - (k - 1)) / q_stat) if q_stat > 0.0 else 0.0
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
) -> float:
    """Paule-Mandel empirical-Bayes tau^2 solver solving Q(tau^2) = k - 1 via bisection."""
    k = len(effects)
    if k < 2:
        return 0.0
    target = float(k - 1)
    q0 = _q_profile(effects, ses, 0.0)
    if q0 <= target:
        return 0.0

    low = 0.0
    mean_y = sum(effects) / k
    # Sample variance brackets the root: Q(high) <= sum((y-mean_y)^2) / high = k-1.
    high = sum((y - mean_y) ** 2 for y in effects) / (k - 1)

    for _ in range(max_iter):
        mid = 0.5 * (low + high)
        q_mid = _q_profile(effects, ses, mid)
        if abs(q_mid - target) <= tol or (high - low) <= tol * mid:
            return mid
        if q_mid > target:
            low = mid
        else:
            high = mid
    return 0.5 * (low + high)


def fit_hierarchical_normal_normal(
    rows: Sequence[Mapping[str, object]],
    *,
    estimator: Literal["dl", "pm"] = "pm",
) -> HierarchicalFitResult:
    """Fit analytic normal-normal random-effects model with EB shrinkage intervals."""
    if estimator not in ("dl", "pm"):
        raise ValueError(f"estimator must be 'dl' or 'pm'; got {estimator!r}")
    clean = validate_effect_rows(rows)
    effects = [row["effect"] for row in clean]
    ses = [row["se"] for row in clean]
    k = len(clean)

    tau2_dl, q_stat, i2 = _tau_squared_dl(effects, ses)
    tau2 = tau2_dl if estimator == "dl" else _tau_squared_pm(effects, ses)
    p_het = chi2_upper_tail(q_stat, float(k - 1)) if k >= 2 else 1.0

    re_weights = [1.0 / (s * s + tau2) for s in ses]
    sum_re = sum(re_weights)
    grand_mean = sum(w * y for w, y in zip(re_weights, effects, strict=True)) / sum_re
    grand_var = 1.0 / sum_re
    grand_se = math.sqrt(grand_var)

    studies_out: list[ShrinkageStudyResult] = []
    for row in clean:
        v_i = row["se"] ** 2
        if tau2 == 0.0:
            b_i = 1.0
            post_mean = grand_mean
            post_var_cond = 0.0
            post_var_marg = grand_var
        else:
            b_i = v_i / (v_i + tau2)
            post_mean = (1.0 - b_i) * row["effect"] + b_i * grand_mean
            post_var_cond = (v_i * tau2) / (v_i + tau2)
            post_var_marg = post_var_cond + (b_i * b_i) * grand_var
        sd_cond = math.sqrt(post_var_cond)
        sd_marg = math.sqrt(post_var_marg)
        half = Z_95 * sd_marg
        studies_out.append(
            {
                "study_id": row["study_id"],
                "region_id": row["region_id"],
                "disease": row["disease"],
                "observed_effect": row["effect"],
                "observed_se": row["se"],
                "shrinkage_weight": b_i,
                "posterior_mean": post_mean,
                "posterior_sd_conditional": sd_cond,
                "posterior_sd_marginal": sd_marg,
                "ci_low": post_mean - half,
                "ci_high": post_mean + half,
            }
        )

    return {
        "estimator": estimator,
        "k": k,
        "grand_mean": grand_mean,
        "grand_se": grand_se,
        "tau_squared": tau2,
        "cochran_q": q_stat,
        "i_squared": i2,
        "p_heterogeneity": p_het,
        "studies": studies_out,
    }


def _unpooled_shrinkage_entry(row: StudyRegionEffect) -> ShrinkageStudyResult:
    half = Z_95 * row["se"]
    return {
        "study_id": row["study_id"],
        "region_id": row["region_id"],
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
    by_key: dict[tuple[str, str], ShrinkageStudyResult] = {}

    for group_name in sorted(grouped):
        members = grouped[group_name]
        if len(members) < 2:
            entry = _unpooled_shrinkage_entry(members[0])
            by_key[(entry["study_id"], entry["region_id"])] = entry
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
                by_key[(item["study_id"], item["region_id"])] = item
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
                item_u = _unpooled_shrinkage_entry(row)
                by_key[(item_u["study_id"], item_u["region_id"])] = item_u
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

    ordered_studies = [by_key[(row["study_id"], row["region_id"])] for row in clean]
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
    """Evaluate each region with whole-study holdouts and detect negative transfer."""
    clean = validate_effect_rows(rows)
    unique_studies = sorted({row["study_id"] for row in clean})
    if len(unique_studies) < 2:
        raise ValueError("LOSO holdout evaluation requires at least 2 distinct studies")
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

    for held_study in unique_studies:
        train = [row for row in clean if row["study_id"] != held_study]
        held_rows = [row for row in clean if row["study_id"] == held_study]

        for held in held_rows:
            region_train = [row for row in train if row["region_id"] == held["region_id"]]
            if not region_train:
                raise ValueError(
                    f"No independent training rows for region {held['region_id']!r} "
                    f"when holding out study {held_study!r}"
                )
            cp = fit_complete_pooling(region_train)
            hdl = fit_hierarchical_normal_normal(region_train, estimator="dl")
            hpm = fit_hierarchical_normal_normal(region_train, estimator="pm")

            obs_y = held["effect"]
            obs_var = held["se"] ** 2
            region_train = [row for row in train if row["region_id"] == held["region_id"]]
            if not region_train:
                raise ValueError(
                    "LOSO holdout requires at least 2 distinct studies per region; "
                    f"region {held['region_id']!r} only appears in {held_study!r}"
                )

            cp = fit_complete_pooling(region_train)
            hdl = fit_hierarchical_normal_normal(region_train, estimator="dl")
            hpm = fit_hierarchical_normal_normal(region_train, estimator="pm")

            preds["zero_null_baseline"].append((obs_y, 0.0, obs_var + prior_null_sd**2))
            preds["complete_pooling"].append(
                (obs_y, cp["pooled_mean"], obs_var + cp["pooled_se"] ** 2)
            )
            preds["hierarchical_dl"].append(
                (obs_y, hdl["grand_mean"], obs_var + hdl["tau_squared"] + hdl["grand_se"] ** 2)
            )
            preds["hierarchical_pm"].append(
                (obs_y, hpm["grand_mean"], obs_var + hpm["tau_squared"] + hpm["grand_se"] ** 2)
            )

            same_group = [r for r in region_train if r["ontology_group"] == held["ontology_group"]]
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
        covered = sum(1 for y, m, v in items if abs(y - m) <= Z_95 * math.sqrt(v)) / n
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
        "k_studies": len(unique_studies),
        "n_holdouts": len(clean),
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
    ref_by_key = {
        (s["study_id"], s["region_id"]): s["posterior_mean"] for s in reference["studies"]
    }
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
            key = (item["study_id"], item["region_id"])
            max_post = max(max_post, abs(item["posterior_mean"] - ref_by_key[key]))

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
            obs = round(mean_eff + rng.gauss(0.0, se), 6)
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
                "UNI",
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
                    ("Kabuki", "group_pos", 1.25, 0.12),
                    ("Sotos", "group_pos", 1.20, 0.13),
                    ("Weaver", "group_pos", 1.18, 0.12),
                    ("ReciprocalDupA", "group_neg", -1.45, 0.12),
                    ("ReciprocalDupB", "group_neg", -1.40, 0.13),
                ],
            ),
        ),
        (
            "small_k_sparse",
            make_rows(
                "SMK",
                [
                    ("Kabuki", "chromatin_mod", 0.75, 0.22),
                    ("Sotos", "chromatin_mod", 0.68, 0.24),
                    ("Weaver", "chromatin_mod", 0.72, 0.26),
                ],
            ),
        ),
    ]
    return regimes


def run_calibration_suite(seed: int = CALIBRATION_SEED) -> CalibrationSuiteReport:
    """Execute the deterministic T04 synthetic calibration and negative-transfer suite."""
    regimes_data = _build_synthetic_regimes(seed)
    canonical = json.dumps(regimes_data, sort_keys=True).encode("utf-8")
    input_sha = hashlib.sha256(canonical).hexdigest()

    summaries: list[RegimeSummary] = []
    for name, rows in regimes_data:
        fit_dl = fit_hierarchical_normal_normal(rows, estimator="dl")
        fit_pm = fit_hierarchical_normal_normal(rows, estimator="pm")
        holdout = evaluate_loso_holdout(rows)
        refit = verify_incremental_refit_invariance(rows, seed=seed)
        summaries.append(
            {
                "regime": name,
                "k": len(rows),
                "dl_tau_squared": fit_dl["tau_squared"],
                "pm_tau_squared": fit_pm["tau_squared"],
                "i_squared": fit_pm["i_squared"],
                "pm_loso_rmse": holdout["models"]["hierarchical_pm"]["rmse"],
                "selective_loso_rmse": holdout["models"]["selective_pooling"]["rmse"],
                "pm_negative_transfer": holdout["models"]["hierarchical_pm"][
                    "negative_transfer_detected"
                ],
                "selective_negative_transfer": holdout["models"]["selective_pooling"][
                    "negative_transfer_detected"
                ],
                "refit_invariance_passed": refit["passed"],
                "holdout": holdout,
            }
        )

    return {
        "schema_version": 1,
        "scope": "T04 (E5) offline synthetic hierarchical regional model calibration",
        "real_clinical_data": False,
        "promotes_t04_results": False,
        "seed": seed,
        "input_sha256": input_sha,
        "regimes": summaries,
    }


def render_readme(report: CalibrationSuiteReport) -> str:
    lines = [
        "# T04 Hierarchical Regional Model Qualification",
        "",
        "Scope: Offline synthetic calibration only (T04.02-T04.07).",
        "Does not admit real cohorts or promote T04.results.",
        f"Seed: {report['seed']}.",
        f"Input SHA-256: `{report['input_sha256']}`.",
        "",
        "## Synthetic Regime Summary",
        "",
        "| Regime | k | PM tau2 | I2 | PM LOSO RMSE | Selective RMSE | Neg Transfer |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in report["regimes"]:
        lines.append(
            f"| {row['regime']} | {row['k']} | {row['pm_tau_squared']:.4f} | "
            f"{row['i_squared']:.3f} | {row['pm_loso_rmse']:.4f} | "
            f"{row['selective_loso_rmse']:.4f} | {row['pm_negative_transfer']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Fresh directory for T04 offline calibration outputs.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=CALIBRATION_SEED,
        help="Deterministic PRNG seed for synthetic calibration fixtures.",
    )
    args = parser.parse_args(argv)
    if args.out_dir.exists() or args.out_dir.is_symlink():
        raise FileExistsError(f"Use a fresh --out-dir; refusing to replace {args.out_dir}")
    args.out_dir.mkdir(parents=True, exist_ok=True)

    report = run_calibration_suite(seed=args.seed)
    (args.out_dir / "t04-calibration-report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    (args.out_dir / "README.md").write_text(render_readme(report), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "t04_offline_calibration_complete",
                "out_dir": str(args.out_dir),
                "regimes": len(report["regimes"]),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
