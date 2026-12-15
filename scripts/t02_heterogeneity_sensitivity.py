#!/usr/bin/env python3
"""Offline T02.04-T02.06 multi-cohort heterogeneity and sensitivity audit harness.

Scope: offline_synthetic_qualification_only; does not admit real cohorts or
promote T02.results. Pure Python standard-library implementation.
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
OUT_DIR_DEFAULT = "research/qualification/t02-heterogeneity-sensitivity-2026-12-15"
SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; does not admit real cohorts or promote T02.results"
)
QUALIFICATION_SEED = 20261215
DEFAULT_ALPHA = 0.05
DEFAULT_MAX_I_SQUARED = 50.0
DEFAULT_MAX_ABS_SMD = 0.25
MIN_COHORTS_FOR_META = 2

REQUIRED_COHORT_FIELDS: tuple[str, ...] = (
    "cohort_id",
    "region_id",
    "effect",
    "se",
    "mean_age_cases",
    "sd_age_cases",
    "mean_age_controls",
    "sd_age_controls",
    "prop_female_cases",
    "prop_female_controls",
)

COVARIATE_FIELDS: tuple[str, ...] = (
    "mean_age_cases",
    "sd_age_cases",
    "mean_age_controls",
    "sd_age_controls",
    "prop_female_cases",
    "prop_female_controls",
)

RegionStatus = Literal[
    "robust_replicated",
    "heterogeneous_or_loco_unstable",
    "fe_only_fragile",
    "unresolved",
    "held_insufficient_cohorts",
]

ALL_REGION_STATUSES: tuple[RegionStatus, ...] = (
    "robust_replicated",
    "heterogeneous_or_loco_unstable",
    "fe_only_fragile",
    "unresolved",
    "held_insufficient_cohorts",
)

BHDisposition = Literal["tested", "held"]
BHFamilyName = Literal["fixed_effect", "random_effects"]


class ValidatedCohortEffect(TypedDict):
    cohort_id: str
    region_id: str
    effect: float
    se: float
    mean_age_cases: float
    sd_age_cases: float
    mean_age_controls: float
    sd_age_controls: float
    prop_female_cases: float
    prop_female_controls: float


class LocoCohortEstimate(TypedDict):
    omitted_cohort_id: str
    remaining_cohorts: int
    fe_effect: float
    re_effect: float
    abs_shift_from_re: float
    sign_flipped: bool


class RegionMetaResult(TypedDict):
    region_id: str
    cohort_count: int
    cohort_ids: list[str]
    status: RegionStatus
    fe_effect: float | None
    fe_se: float | None
    fe_z: float | None
    fe_p: float | None
    fe_q_bh: float | None
    re_effect: float | None
    re_se: float | None
    re_z: float | None
    re_p: float | None
    re_q_bh: float | None
    cochran_q: float | None
    df: int | None
    q_p_value: float | None
    i_squared: float | None
    tau_squared: float | None
    fe_re_sign_discordant: bool
    fe_re_significance_discordant: bool
    fe_re_discordant: bool
    loco_evaluated: bool
    loco_sign_flip: bool
    loco_max_abs_shift: float | None
    most_influential_cohort: str | None
    loco_estimates: list[LocoCohortEstimate]


class CohortCovariateBalance(TypedDict):
    cohort_id: str
    mean_age_cases: float
    sd_age_cases: float
    mean_age_controls: float
    sd_age_controls: float
    age_pooled_sd: float
    age_smd: float
    age_imbalanced: bool
    prop_female_cases: float
    prop_female_controls: float
    sex_risk_diff: float
    sex_smd: float | None
    sex_imbalanced: bool
    any_imbalanced: bool


class CovariateBalanceSummary(TypedDict):
    max_abs_smd: float
    cohort_count: int
    age_imbalanced_cohorts: list[str]
    sex_imbalanced_cohorts: list[str]
    any_imbalanced_cohorts: list[str]
    cohorts: list[CohortCovariateBalance]


class BHEntry(TypedDict):
    region_id: str
    disposition: BHDisposition
    p_raw: float | None
    q_bh: float | None
    rank: int | None


class BHSummary(TypedDict):
    family: BHFamilyName
    alpha: float
    family_size: int
    tested_count: int
    held_count: int
    significant_count: int
    results: list[BHEntry]


class MultiCohortSensitivityReport(TypedDict):
    alpha: float
    max_i_squared: float
    max_abs_smd: float
    total_cohorts: int
    total_regions: int
    tested_regions: int
    held_regions: int
    status_counts: dict[RegionStatus, int]
    covariate_balance: CovariateBalanceSummary
    bh_fe_summary: BHSummary
    bh_re_summary: BHSummary
    regions: list[RegionMetaResult]


class ScenarioOutcome(TypedDict):
    scenario_id: str
    description: str
    passed: bool
    checks: dict[str, bool]
    report: MultiCohortSensitivityReport


class QualificationSuiteReport(TypedDict):
    schema_version: int
    scope: str
    admits_real_cohorts: bool
    promotes_t02_results: bool
    seed: int
    all_checks_passed: bool
    scenarios: dict[str, ScenarioOutcome]


class MethodSpec(TypedDict):
    schema_version: int
    scope: str
    admits_real_cohorts: bool
    promotes_t02_results: bool
    statistical_methods: dict[str, str]
    thresholds: dict[str, float | int]
    region_classifications: list[RegionStatus]


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    admits_real_cohorts: bool
    promotes_t02_results: bool
    all_checks_passed: bool
    scenarios_evaluated: list[str]
    artifact_sha256: dict[str, str]


class _CoreMetaMetrics(TypedDict):
    fe_effect: float
    fe_se: float
    fe_z: float
    fe_p: float
    re_effect: float
    re_se: float
    re_z: float
    re_p: float
    cochran_q: float
    df: int
    q_p_value: float
    i_squared: float
    tau_squared: float


def _require_nonempty_str(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string, got {value!r}")
    return value.strip()


def _require_finite_float(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{field} must be a finite real number (not bool), got {value!r}")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{field} must be finite, got {value!r}")
    return numeric


def _sign(value: float) -> int:
    if value > 0.0:
        return 1
    if value < 0.0:
        return -1
    return 0


def two_sided_normal_p(z_score: float) -> float:
    """Exact two-sided standard normal p-value via complementary error function."""
    z_value = _require_finite_float(z_score, "z_score")
    return math.erfc(abs(z_value) / math.sqrt(2.0))


def _gamma_lower_series(shape_a: float, arg_x: float) -> float:
    """Regularized lower incomplete gamma P(a, x) via power series (x < a + 1)."""
    ap = shape_a
    term = 1.0 / shape_a
    total = term
    for _ in range(500):
        ap += 1.0
        term *= arg_x / ap
        total += term
        if abs(term) <= abs(total) * 1e-14:
            break
    log_prefactor = -arg_x + shape_a * math.log(arg_x) - math.lgamma(shape_a)
    return total * math.exp(log_prefactor)


def _gamma_upper_cf(shape_a: float, arg_x: float) -> float:
    """Regularized upper incomplete gamma Q(a, x) via modified Lentz CF (x >= a + 1)."""
    fpmin = 1e-300
    b_term = arg_x + 1.0 - shape_a
    c_term = 1.0 / fpmin
    d_term = 1.0 / max(b_term, fpmin)
    cf_value = d_term
    for step in range(1, 501):
        an_term = -step * (step - shape_a)
        b_term += 2.0
        d_term = an_term * d_term + b_term
        if abs(d_term) < fpmin:
            d_term = fpmin
        c_term = b_term + an_term / c_term
        if abs(c_term) < fpmin:
            c_term = fpmin
        d_term = 1.0 / d_term
        delta = d_term * c_term
        cf_value *= delta
        if abs(delta - 1.0) < 1e-14:
            break
    log_prefactor = -arg_x + shape_a * math.log(arg_x) - math.lgamma(shape_a)
    return cf_value * math.exp(log_prefactor)


def chi2_upper_tail(statistic: float, df: int) -> float:
    """Exact upper-tail chi-square p-value P(Chi2_df >= statistic)."""
    stat_value = _require_finite_float(statistic, "statistic")
    if type(df) is not int or df <= 0:
        raise ValueError(f"df must be a positive integer, got {df!r}")
    if stat_value <= 0.0:
        return 1.0
    shape_a = 0.5 * float(df)
    arg_x = 0.5 * stat_value
    if arg_x < shape_a + 1.0:
        p_upper = 1.0 - _gamma_lower_series(shape_a, arg_x)
    else:
        p_upper = _gamma_upper_cf(shape_a, arg_x)
    return max(0.0, min(1.0, p_upper))


def validate_cohort_effects(
    records: Sequence[Mapping[str, object]],
) -> list[ValidatedCohortEffect]:
    """Fail-closed validation of cohort-by-region effect and covariate records."""
    if not records:
        raise ValueError("records must be non-empty")

    validated: list[ValidatedCohortEffect] = []
    seen_pairs: set[tuple[str, str]] = set()
    cohort_covariates: dict[str, tuple[float, ...]] = {}

    for index, raw in enumerate(records):
        missing = [field for field in REQUIRED_COHORT_FIELDS if field not in raw]
        if missing:
            raise ValueError(f"record[{index}] missing required fields: {', '.join(missing)}")

        cohort_id = _require_nonempty_str(raw["cohort_id"], f"record[{index}].cohort_id")
        region_id = _require_nonempty_str(raw["region_id"], f"record[{index}].region_id")
        pair = (cohort_id, region_id)
        if pair in seen_pairs:
            raise ValueError(f"Duplicate (cohort_id, region_id) pair: {pair!r}")
        seen_pairs.add(pair)

        effect = _require_finite_float(raw["effect"], f"record[{index}].effect")
        se = _require_finite_float(raw["se"], f"record[{index}].se")
        if se <= 0.0:
            raise ValueError(f"record[{index}].se must be > 0, got {se}")

        mean_age_cases = _require_finite_float(
            raw["mean_age_cases"],
            f"record[{index}].mean_age_cases",
        )
        sd_age_cases = _require_finite_float(
            raw["sd_age_cases"],
            f"record[{index}].sd_age_cases",
        )
        if sd_age_cases <= 0.0:
            raise ValueError(f"record[{index}].sd_age_cases must be > 0, got {sd_age_cases}")

        mean_age_controls = _require_finite_float(
            raw["mean_age_controls"],
            f"record[{index}].mean_age_controls",
        )
        sd_age_controls = _require_finite_float(
            raw["sd_age_controls"],
            f"record[{index}].sd_age_controls",
        )
        if sd_age_controls <= 0.0:
            raise ValueError(f"record[{index}].sd_age_controls must be > 0, got {sd_age_controls}")

        prop_female_cases = _require_finite_float(
            raw["prop_female_cases"],
            f"record[{index}].prop_female_cases",
        )
        if not 0.0 <= prop_female_cases <= 1.0:
            raise ValueError(
                f"record[{index}].prop_female_cases must be in [0, 1], got {prop_female_cases}"
            )

        prop_female_controls = _require_finite_float(
            raw["prop_female_controls"],
            f"record[{index}].prop_female_controls",
        )
        if not 0.0 <= prop_female_controls <= 1.0:
            raise ValueError(
                f"record[{index}].prop_female_controls must be in [0, 1], "
                f"got {prop_female_controls}"
            )

        cov_tuple = (
            mean_age_cases,
            sd_age_cases,
            mean_age_controls,
            sd_age_controls,
            prop_female_cases,
            prop_female_controls,
        )
        if cohort_id in cohort_covariates:
            prior = cohort_covariates[cohort_id]
            for field_name, prior_value, curr_value in zip(
                COVARIATE_FIELDS,
                prior,
                cov_tuple,
                strict=True,
            ):
                if abs(prior_value - curr_value) > 1e-12:
                    raise ValueError(
                        f"Contradictory cohort covariate {field_name} for {cohort_id}: "
                        f"{prior_value} vs {curr_value}"
                    )
        else:
            cohort_covariates[cohort_id] = cov_tuple

        validated.append(
            {
                "cohort_id": cohort_id,
                "region_id": region_id,
                "effect": effect,
                "se": se,
                "mean_age_cases": mean_age_cases,
                "sd_age_cases": sd_age_cases,
                "mean_age_controls": mean_age_controls,
                "sd_age_controls": sd_age_controls,
                "prop_female_cases": prop_female_cases,
                "prop_female_controls": prop_female_controls,
            }
        )

    return validated


def _compute_core_meta(
    effects: Sequence[float],
    standard_errors: Sequence[float],
) -> _CoreMetaMetrics:
    k = len(effects)
    weights = [1.0 / (se * se) for se in standard_errors]
    sum_w = sum(weights)
    sum_w2 = sum(weight * weight for weight in weights)

    fe_effect = sum(w * y for w, y in zip(weights, effects, strict=True)) / sum_w
    fe_se = 1.0 / math.sqrt(sum_w)
    fe_z = fe_effect / fe_se
    fe_p = two_sided_normal_p(fe_z)

    cochran_q = max(
        0.0,
        sum(w * ((y - fe_effect) ** 2) for w, y in zip(weights, effects, strict=True)),
    )
    df = k - 1
    q_p_value = chi2_upper_tail(cochran_q, df)
    i_squared = 0.0 if cochran_q <= float(df) else 100.0 * (cochran_q - float(df)) / cochran_q

    denom_c = sum_w - (sum_w2 / sum_w)
    tau_squared = max(0.0, (cochran_q - float(df)) / denom_c)

    re_weights = [1.0 / (se * se + tau_squared) for se in standard_errors]
    sum_re_w = sum(re_weights)
    re_effect = sum(w * y for w, y in zip(re_weights, effects, strict=True)) / sum_re_w
    re_se = 1.0 / math.sqrt(sum_re_w)
    re_z = re_effect / re_se
    re_p = two_sided_normal_p(re_z)

    return {
        "fe_effect": fe_effect,
        "fe_se": fe_se,
        "fe_z": fe_z,
        "fe_p": fe_p,
        "re_effect": re_effect,
        "re_se": re_se,
        "re_z": re_z,
        "re_p": re_p,
        "cochran_q": cochran_q,
        "df": df,
        "q_p_value": q_p_value,
        "i_squared": i_squared,
        "tau_squared": tau_squared,
    }


def _classify_region(
    *,
    cohort_count: int,
    fe_q_bh: float | None,
    re_q_bh: float | None,
    i_squared: float | None,
    loco_sign_flip: bool,
    fe_re_sign_discordant: bool,
    alpha: float,
    max_i_squared: float,
) -> RegionStatus:
    if (
        cohort_count < MIN_COHORTS_FOR_META
        or fe_q_bh is None
        or re_q_bh is None
        or i_squared is None
    ):
        return "held_insufficient_cohorts"

    if loco_sign_flip or fe_re_sign_discordant:
        return "heterogeneous_or_loco_unstable"
    if fe_q_bh < alpha and re_q_bh >= alpha:
        return "fe_only_fragile"
    if i_squared > max_i_squared:
        return "heterogeneous_or_loco_unstable"
    if re_q_bh < alpha:
        return "robust_replicated"
    return "unresolved"


def meta_analyze_region(
    records: Sequence[Mapping[str, object]],
    *,
    alpha: float = DEFAULT_ALPHA,
    max_i_squared: float = DEFAULT_MAX_I_SQUARED,
) -> RegionMetaResult:
    """Run FE, DerSimonian-Laird RE, heterogeneity, and LOCO meta-analysis for one region."""
    alpha_value = _require_finite_float(alpha, "alpha")
    if not 0.0 < alpha_value < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha_value}")
    max_i2_value = _require_finite_float(max_i_squared, "max_i_squared")
    if not 0.0 <= max_i2_value <= 100.0:
        raise ValueError(f"max_i_squared must be in [0, 100], got {max_i2_value}")

    validated = validate_cohort_effects(records)
    region_ids = {row["region_id"] for row in validated}
    if len(region_ids) != 1:
        raise ValueError(
            "meta_analyze_region requires records from exactly one region, "
            f"got {sorted(region_ids)}"
        )

    ordered = sorted(validated, key=lambda item: item["cohort_id"])
    region_id = ordered[0]["region_id"]
    cohort_ids = [row["cohort_id"] for row in ordered]
    cohort_count = len(ordered)

    if cohort_count < MIN_COHORTS_FOR_META:
        return {
            "region_id": region_id,
            "cohort_count": cohort_count,
            "cohort_ids": cohort_ids,
            "status": "held_insufficient_cohorts",
            "fe_effect": None,
            "fe_se": None,
            "fe_z": None,
            "fe_p": None,
            "fe_q_bh": None,
            "re_effect": None,
            "re_se": None,
            "re_z": None,
            "re_p": None,
            "re_q_bh": None,
            "cochran_q": None,
            "df": None,
            "q_p_value": None,
            "i_squared": None,
            "tau_squared": None,
            "fe_re_sign_discordant": False,
            "fe_re_significance_discordant": False,
            "fe_re_discordant": False,
            "loco_evaluated": False,
            "loco_sign_flip": False,
            "loco_max_abs_shift": None,
            "most_influential_cohort": None,
            "loco_estimates": [],
        }

    effects = [row["effect"] for row in ordered]
    standard_errors = [row["se"] for row in ordered]
    core = _compute_core_meta(effects, standard_errors)

    fe_sign = _sign(core["fe_effect"])
    re_sign = _sign(core["re_effect"])
    fe_re_sign_discordant = fe_sign != 0 and re_sign != 0 and fe_sign != re_sign
    fe_re_significance_discordant = (core["fe_p"] < alpha_value) != (core["re_p"] < alpha_value)
    fe_re_discordant = fe_re_sign_discordant or fe_re_significance_discordant

    loco_estimates: list[LocoCohortEstimate] = []
    max_shift = -1.0
    most_influential: str | None = None
    for omit_index, omitted in enumerate(ordered):
        remaining = [row for idx, row in enumerate(ordered) if idx != omit_index]
        if len(remaining) == 1:
            loco_fe = remaining[0]["effect"]
            loco_re = remaining[0]["effect"]
        else:
            sub_core = _compute_core_meta(
                [row["effect"] for row in remaining],
                [row["se"] for row in remaining],
            )
            loco_fe = sub_core["fe_effect"]
            loco_re = sub_core["re_effect"]

        abs_shift = abs(loco_re - core["re_effect"])
        loco_sign = _sign(loco_re)
        sign_flipped = re_sign != 0 and loco_sign != 0 and loco_sign != re_sign
        loco_estimates.append(
            {
                "omitted_cohort_id": omitted["cohort_id"],
                "remaining_cohorts": len(remaining),
                "fe_effect": loco_fe,
                "re_effect": loco_re,
                "abs_shift_from_re": abs_shift,
                "sign_flipped": sign_flipped,
            }
        )
        if abs_shift > max_shift:
            max_shift = abs_shift
            most_influential = omitted["cohort_id"]

    loco_sign_flip = any(item["sign_flipped"] for item in loco_estimates)
    status = _classify_region(
        cohort_count=cohort_count,
        fe_q_bh=core["fe_p"],
        re_q_bh=core["re_p"],
        i_squared=core["i_squared"],
        loco_sign_flip=loco_sign_flip,
        fe_re_sign_discordant=fe_re_sign_discordant,
        alpha=alpha_value,
        max_i_squared=max_i2_value,
    )

    return {
        "region_id": region_id,
        "cohort_count": cohort_count,
        "cohort_ids": cohort_ids,
        "status": status,
        "fe_effect": core["fe_effect"],
        "fe_se": core["fe_se"],
        "fe_z": core["fe_z"],
        "fe_p": core["fe_p"],
        "fe_q_bh": None,
        "re_effect": core["re_effect"],
        "re_se": core["re_se"],
        "re_z": core["re_z"],
        "re_p": core["re_p"],
        "re_q_bh": None,
        "cochran_q": core["cochran_q"],
        "df": core["df"],
        "q_p_value": core["q_p_value"],
        "i_squared": core["i_squared"],
        "tau_squared": core["tau_squared"],
        "fe_re_sign_discordant": fe_re_sign_discordant,
        "fe_re_significance_discordant": fe_re_significance_discordant,
        "fe_re_discordant": fe_re_discordant,
        "loco_evaluated": True,
        "loco_sign_flip": loco_sign_flip,
        "loco_max_abs_shift": max_shift,
        "most_influential_cohort": most_influential,
        "loco_estimates": loco_estimates,
    }


def audit_cohort_covariate_balance(
    records: Sequence[Mapping[str, object]],
    *,
    max_abs_smd: float = DEFAULT_MAX_ABS_SMD,
) -> CovariateBalanceSummary:
    """Compute case-control age SMD and sex risk difference/SMD per cohort."""
    threshold = _require_finite_float(max_abs_smd, "max_abs_smd")
    if threshold <= 0.0:
        raise ValueError(f"max_abs_smd must be > 0, got {threshold}")

    validated = validate_cohort_effects(records)
    by_cohort: dict[str, ValidatedCohortEffect] = {}
    for row in validated:
        if row["cohort_id"] not in by_cohort:
            by_cohort[row["cohort_id"]] = row

    cohort_rows: list[CohortCovariateBalance] = []
    age_flagged: list[str] = []
    sex_flagged: list[str] = []
    any_flagged: list[str] = []

    for cohort_id in sorted(by_cohort):
        row = by_cohort[cohort_id]
        age_pooled_sd = math.sqrt(0.5 * (row["sd_age_cases"] ** 2 + row["sd_age_controls"] ** 2))
        age_smd = (row["mean_age_cases"] - row["mean_age_controls"]) / age_pooled_sd
        age_imbalanced = abs(age_smd) > threshold

        p_cases = row["prop_female_cases"]
        p_controls = row["prop_female_controls"]
        sex_risk_diff = p_cases - p_controls
        sex_pooled_var = 0.5 * (p_cases * (1.0 - p_cases) + p_controls * (1.0 - p_controls))
        if sex_pooled_var > 0.0:
            sex_smd: float | None = sex_risk_diff / math.sqrt(sex_pooled_var)
            sex_imbalanced = abs(sex_smd) > threshold
        elif sex_risk_diff == 0.0:
            sex_smd = 0.0
            sex_imbalanced = False
        else:
            sex_smd = None
            sex_imbalanced = True

        any_imbalanced = age_imbalanced or sex_imbalanced
        if age_imbalanced:
            age_flagged.append(cohort_id)
        if sex_imbalanced:
            sex_flagged.append(cohort_id)
        if any_imbalanced:
            any_flagged.append(cohort_id)

        cohort_rows.append(
            {
                "cohort_id": cohort_id,
                "mean_age_cases": row["mean_age_cases"],
                "sd_age_cases": row["sd_age_cases"],
                "mean_age_controls": row["mean_age_controls"],
                "sd_age_controls": row["sd_age_controls"],
                "age_pooled_sd": age_pooled_sd,
                "age_smd": age_smd,
                "age_imbalanced": age_imbalanced,
                "prop_female_cases": p_cases,
                "prop_female_controls": p_controls,
                "sex_risk_diff": sex_risk_diff,
                "sex_smd": sex_smd,
                "sex_imbalanced": sex_imbalanced,
                "any_imbalanced": any_imbalanced,
            }
        )

    return {
        "max_abs_smd": threshold,
        "cohort_count": len(cohort_rows),
        "age_imbalanced_cohorts": age_flagged,
        "sex_imbalanced_cohorts": sex_flagged,
        "any_imbalanced_cohorts": any_flagged,
        "cohorts": cohort_rows,
    }


def benjamini_hochberg_family(
    items: Sequence[tuple[str, float | None]],
    *,
    family: BHFamilyName,
    alpha: float = DEFAULT_ALPHA,
) -> BHSummary:
    """Full-family Benjamini-Hochberg FDR adjustment preserving held regions."""
    alpha_value = _require_finite_float(alpha, "alpha")
    if not 0.0 < alpha_value < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha_value}")

    tested_pairs: list[tuple[float, int]] = []
    for index, (region_id, p_raw) in enumerate(items):
        if p_raw is not None:
            p_value = _require_finite_float(p_raw, f"p_raw[{region_id}]")
            if not 0.0 <= p_value <= 1.0:
                raise ValueError(f"p_raw[{region_id}] must be in [0, 1], got {p_value}")
            tested_pairs.append((p_value, index))

    family_size = len(items)
    tested_count = len(tested_pairs)
    held_count = family_size - tested_count
    q_by_index: dict[int, float] = {}
    rank_by_index: dict[int, int] = {}

    if tested_count > 0:
        tested_pairs.sort(key=lambda pair: (pair[0], pair[1]))
        running_min = 1.0
        for rank in range(tested_count, 0, -1):
            p_value, orig_index = tested_pairs[rank - 1]
            candidate = min(1.0, (float(family_size) / float(rank)) * p_value)
            running_min = min(running_min, candidate)
            q_by_index[orig_index] = running_min
            rank_by_index[orig_index] = rank

    entries: list[BHEntry] = []
    significant_count = 0
    for index, (region_id, p_raw) in enumerate(items):
        if p_raw is None:
            entries.append(
                {
                    "region_id": region_id,
                    "disposition": "held",
                    "p_raw": None,
                    "q_bh": None,
                    "rank": None,
                }
            )
        else:
            q_value = q_by_index[index]
            if q_value < alpha_value:
                significant_count += 1
            entries.append(
                {
                    "region_id": region_id,
                    "disposition": "tested",
                    "p_raw": float(p_raw),
                    "q_bh": q_value,
                    "rank": rank_by_index[index],
                }
            )

    return {
        "family": family,
        "alpha": alpha_value,
        "family_size": family_size,
        "tested_count": tested_count,
        "held_count": held_count,
        "significant_count": significant_count,
        "results": entries,
    }


def evaluate_multi_cohort_sensitivity(
    records: Sequence[Mapping[str, object]],
    *,
    alpha: float = DEFAULT_ALPHA,
    max_i_squared: float = DEFAULT_MAX_I_SQUARED,
    max_abs_smd: float = DEFAULT_MAX_ABS_SMD,
) -> MultiCohortSensitivityReport:
    """Evaluate meta-analysis, dual-family BH FDR, LOCO stability, and covariate balance."""
    validated = validate_cohort_effects(records)
    covariate_balance = audit_cohort_covariate_balance(validated, max_abs_smd=max_abs_smd)

    grouped: dict[str, list[ValidatedCohortEffect]] = {}
    for row in validated:
        grouped.setdefault(row["region_id"], []).append(row)

    region_results: list[RegionMetaResult] = []
    for region_id in sorted(grouped):
        region_results.append(
            meta_analyze_region(
                grouped[region_id],
                alpha=alpha,
                max_i_squared=max_i_squared,
            )
        )

    bh_fe_summary = benjamini_hochberg_family(
        [(row["region_id"], row["fe_p"]) for row in region_results],
        family="fixed_effect",
        alpha=alpha,
    )
    bh_re_summary = benjamini_hochberg_family(
        [(row["region_id"], row["re_p"]) for row in region_results],
        family="random_effects",
        alpha=alpha,
    )

    fe_q_map = {entry["region_id"]: entry["q_bh"] for entry in bh_fe_summary["results"]}
    re_q_map = {entry["region_id"]: entry["q_bh"] for entry in bh_re_summary["results"]}

    status_counts: dict[RegionStatus, int] = {status: 0 for status in ALL_REGION_STATUSES}
    for row in region_results:
        region_id = row["region_id"]
        fe_q = fe_q_map[region_id]
        re_q = re_q_map[region_id]
        row["fe_q_bh"] = fe_q
        row["re_q_bh"] = re_q
        if fe_q is not None and re_q is not None:
            sig_discordant = (fe_q < alpha) != (re_q < alpha)
            row["fe_re_significance_discordant"] = sig_discordant
            row["fe_re_discordant"] = row["fe_re_sign_discordant"] or sig_discordant
        row["status"] = _classify_region(
            cohort_count=row["cohort_count"],
            fe_q_bh=fe_q,
            re_q_bh=re_q,
            i_squared=row["i_squared"],
            loco_sign_flip=row["loco_sign_flip"],
            fe_re_sign_discordant=row["fe_re_sign_discordant"],
            alpha=alpha,
            max_i_squared=max_i_squared,
        )
        status_counts[row["status"]] += 1

    tested_regions = sum(1 for row in region_results if row["cohort_count"] >= MIN_COHORTS_FOR_META)
    held_regions = len(region_results) - tested_regions

    return {
        "alpha": alpha,
        "max_i_squared": max_i_squared,
        "max_abs_smd": max_abs_smd,
        "total_cohorts": covariate_balance["cohort_count"],
        "total_regions": len(region_results),
        "tested_regions": tested_regions,
        "held_regions": held_regions,
        "status_counts": status_counts,
        "covariate_balance": covariate_balance,
        "bh_fe_summary": bh_fe_summary,
        "bh_re_summary": bh_re_summary,
        "regions": region_results,
    }


def _make_record(
    *,
    cohort_id: str,
    region_id: str,
    effect: float,
    se: float,
    demographics: Mapping[str, float],
) -> ValidatedCohortEffect:
    return {
        "cohort_id": cohort_id,
        "region_id": region_id,
        "effect": effect,
        "se": se,
        "mean_age_cases": demographics["mean_age_cases"],
        "sd_age_cases": demographics["sd_age_cases"],
        "mean_age_controls": demographics["mean_age_controls"],
        "sd_age_controls": demographics["sd_age_controls"],
        "prop_female_cases": demographics["prop_female_cases"],
        "prop_female_controls": demographics["prop_female_controls"],
    }


def _jitter(rng: random.Random, scale: float = 0.004) -> float:
    return rng.uniform(-scale, scale)


def _run_concordant_scenario(rng: random.Random) -> ScenarioOutcome:
    cohorts: dict[str, dict[str, float]] = {
        "COH_ALPHA": {
            "mean_age_cases": 8.4,
            "sd_age_cases": 3.1,
            "mean_age_controls": 8.2,
            "sd_age_controls": 3.0,
            "prop_female_cases": 0.50,
            "prop_female_controls": 0.48,
        },
        "COH_BETA": {
            "mean_age_cases": 9.1,
            "sd_age_cases": 3.4,
            "mean_age_controls": 9.3,
            "sd_age_controls": 3.2,
            "prop_female_cases": 0.45,
            "prop_female_controls": 0.50,
        },
        "COH_GAMMA": {
            "mean_age_cases": 7.8,
            "sd_age_cases": 2.9,
            "mean_age_controls": 7.9,
            "sd_age_controls": 2.8,
            "prop_female_cases": 0.55,
            "prop_female_controls": 0.52,
        },
    }
    specs: list[tuple[str, dict[str, tuple[float, float]]]] = [
        (
            "REG_ROBUST_POS",
            {
                "COH_ALPHA": (0.82 + _jitter(rng), 0.14),
                "COH_BETA": (0.78 + _jitter(rng), 0.15),
                "COH_GAMMA": (0.85 + _jitter(rng), 0.16),
            },
        ),
        (
            "REG_ROBUST_NEG",
            {
                "COH_ALPHA": (-0.74 + _jitter(rng), 0.15),
                "COH_BETA": (-0.79 + _jitter(rng), 0.16),
                "COH_GAMMA": (-0.71 + _jitter(rng), 0.14),
            },
        ),
        (
            "REG_UNRESOLVED_A",
            {
                "COH_ALPHA": (0.04 + _jitter(rng), 0.25),
                "COH_BETA": (0.02 + _jitter(rng), 0.24),
                "COH_GAMMA": (0.05 + _jitter(rng), 0.26),
            },
        ),
        (
            "REG_UNRESOLVED_B",
            {
                "COH_ALPHA": (-0.03 + _jitter(rng), 0.22),
                "COH_BETA": (-0.01 + _jitter(rng), 0.23),
                "COH_GAMMA": (-0.04 + _jitter(rng), 0.21),
            },
        ),
        (
            "REG_HELD_SINGLE",
            {
                "COH_ALPHA": (0.90 + _jitter(rng), 0.18),
            },
        ),
    ]
    records = [
        _make_record(
            cohort_id=cohort_id,
            region_id=region_id,
            effect=effect,
            se=se,
            demographics=cohorts[cohort_id],
        )
        for region_id, cohort_map in specs
        for cohort_id, (effect, se) in cohort_map.items()
    ]
    report = evaluate_multi_cohort_sensitivity(records)
    by_region = {row["region_id"]: row for row in report["regions"]}
    checks = {
        "no_imbalanced_cohorts": len(report["covariate_balance"]["any_imbalanced_cohorts"]) == 0,
        "robust_pos_replicated": by_region["REG_ROBUST_POS"]["status"] == "robust_replicated",
        "robust_neg_replicated": by_region["REG_ROBUST_NEG"]["status"] == "robust_replicated",
        "null_regions_unresolved": (
            by_region["REG_UNRESOLVED_A"]["status"] == "unresolved"
            and by_region["REG_UNRESOLVED_B"]["status"] == "unresolved"
        ),
        "single_cohort_held": by_region["REG_HELD_SINGLE"]["status"] == "held_insufficient_cohorts",
        "full_bh_families_exported": (
            report["bh_fe_summary"]["family_size"] == 5
            and report["bh_re_summary"]["family_size"] == 5
            and report["bh_fe_summary"]["held_count"] == 1
            and report["bh_re_summary"]["held_count"] == 1
        ),
    }
    return {
        "scenario_id": "concordant_balanced_replication",
        "description": "Balanced multi-cohort replication with null and single-cohort held regions",
        "passed": all(checks.values()),
        "checks": checks,
        "report": report,
    }


def _run_fe_fragile_scenario(rng: random.Random) -> ScenarioOutcome:
    base_demo: dict[str, float] = {
        "mean_age_cases": 8.0,
        "sd_age_cases": 3.0,
        "mean_age_controls": 8.1,
        "sd_age_controls": 3.0,
        "prop_female_cases": 0.50,
        "prop_female_controls": 0.50,
    }
    specs: list[tuple[str, dict[str, tuple[float, float]]]] = [
        (
            "REG_FE_FRAGILE",
            {
                "COH_1": (0.95 + _jitter(rng), 0.12),
                "COH_2": (0.12 + _jitter(rng), 0.12),
                "COH_3": (0.04 + _jitter(rng), 0.12),
            },
        ),
        (
            "REG_ROBUST_CTRL",
            {
                "COH_1": (0.76 + _jitter(rng), 0.14),
                "COH_2": (0.72 + _jitter(rng), 0.15),
                "COH_3": (0.79 + _jitter(rng), 0.14),
            },
        ),
        (
            "REG_NULL_CTRL",
            {
                "COH_1": (0.03 + _jitter(rng), 0.24),
                "COH_2": (0.01 + _jitter(rng), 0.25),
                "COH_3": (0.04 + _jitter(rng), 0.23),
            },
        ),
    ]
    records = [
        _make_record(
            cohort_id=cohort_id,
            region_id=region_id,
            effect=effect,
            se=se,
            demographics=base_demo,
        )
        for region_id, cohort_map in specs
        for cohort_id, (effect, se) in cohort_map.items()
    ]
    report = evaluate_multi_cohort_sensitivity(records)
    by_region = {row["region_id"]: row for row in report["regions"]}
    fragile = by_region["REG_FE_FRAGILE"]
    checks = {
        "fragile_classified_fe_only": fragile["status"] == "fe_only_fragile",
        "fragile_fe_re_discordant": fragile["fe_re_discordant"] is True,
        "fragile_high_i_squared": (fragile["i_squared"] or 0.0) > DEFAULT_MAX_I_SQUARED,
        "fragile_positive_tau_squared": (fragile["tau_squared"] or 0.0) > 0.0,
        "robust_control_retained": by_region["REG_ROBUST_CTRL"]["status"] == "robust_replicated",
    }
    return {
        "scenario_id": "heterogeneous_fe_only_fragility",
        "description": "High heterogeneity causing FE-significant but RE-non-significant fragility",
        "passed": all(checks.values()),
        "checks": checks,
        "report": report,
    }


def _run_loco_instability_scenario(rng: random.Random) -> ScenarioOutcome:
    base_demo: dict[str, float] = {
        "mean_age_cases": 10.0,
        "sd_age_cases": 3.5,
        "mean_age_controls": 9.8,
        "sd_age_controls": 3.4,
        "prop_female_cases": 0.48,
        "prop_female_controls": 0.50,
    }
    specs: list[tuple[str, dict[str, tuple[float, float]]]] = [
        (
            "REG_LOCO_FLIP",
            {
                "COH_OUTLIER": (1.15 + _jitter(rng), 0.14),
                "COH_REP_A": (-0.24 + _jitter(rng), 0.15),
                "COH_REP_B": (-0.21 + _jitter(rng), 0.16),
            },
        ),
        (
            "REG_OPPOSING_PAIR",
            {
                "COH_OUTLIER": (0.85 + _jitter(rng), 0.15),
                "COH_REP_A": (-0.82 + _jitter(rng), 0.15),
            },
        ),
        (
            "REG_STABLE_REF",
            {
                "COH_OUTLIER": (0.70 + _jitter(rng), 0.14),
                "COH_REP_A": (0.68 + _jitter(rng), 0.15),
                "COH_REP_B": (0.73 + _jitter(rng), 0.14),
            },
        ),
    ]
    records = [
        _make_record(
            cohort_id=cohort_id,
            region_id=region_id,
            effect=effect,
            se=se,
            demographics=base_demo,
        )
        for region_id, cohort_map in specs
        for cohort_id, (effect, se) in cohort_map.items()
    ]
    report = evaluate_multi_cohort_sensitivity(records)
    by_region = {row["region_id"]: row for row in report["regions"]}
    loco_region = by_region["REG_LOCO_FLIP"]
    opposing_region = by_region["REG_OPPOSING_PAIR"]
    checks = {
        "loco_flip_detected": loco_region["loco_sign_flip"] is True,
        "outlier_most_influential": loco_region["most_influential_cohort"] == "COH_OUTLIER",
        "loco_region_unstable": loco_region["status"] == "heterogeneous_or_loco_unstable",
        "opposing_pair_unstable": opposing_region["status"] == "heterogeneous_or_loco_unstable",
        "stable_reference_replicated": by_region["REG_STABLE_REF"]["status"] == "robust_replicated",
    }
    return {
        "scenario_id": "loco_outlier_sign_flip",
        "description": (
            "Single-cohort outlier driving LOCO sign flip and instability classification"
        ),
        "passed": all(checks.values()),
        "checks": checks,
        "report": report,
    }


def _run_covariate_imbalance_scenario(rng: random.Random) -> ScenarioOutcome:
    cohorts: dict[str, dict[str, float]] = {
        "COH_BALANCED": {
            "mean_age_cases": 8.0,
            "sd_age_cases": 2.5,
            "mean_age_controls": 8.1,
            "sd_age_controls": 2.6,
            "prop_female_cases": 0.50,
            "prop_female_controls": 0.52,
        },
        "COH_AGE_SKEW": {
            "mean_age_cases": 13.5,
            "sd_age_cases": 2.4,
            "mean_age_controls": 6.2,
            "sd_age_controls": 2.3,
            "prop_female_cases": 0.48,
            "prop_female_controls": 0.50,
        },
        "COH_SEX_SKEW": {
            "mean_age_cases": 9.0,
            "sd_age_cases": 2.8,
            "mean_age_controls": 9.1,
            "sd_age_controls": 2.9,
            "prop_female_cases": 0.85,
            "prop_female_controls": 0.35,
        },
    }
    specs: list[tuple[str, dict[str, tuple[float, float]]]] = [
        (
            "REG_COV_ROBUST",
            {
                "COH_BALANCED": (0.75 + _jitter(rng), 0.14),
                "COH_AGE_SKEW": (0.72 + _jitter(rng), 0.15),
                "COH_SEX_SKEW": (0.77 + _jitter(rng), 0.14),
            },
        ),
        (
            "REG_COV_UNRESOLVED",
            {
                "COH_BALANCED": (0.05 + _jitter(rng), 0.25),
                "COH_AGE_SKEW": (0.02 + _jitter(rng), 0.24),
                "COH_SEX_SKEW": (0.04 + _jitter(rng), 0.25),
            },
        ),
    ]
    records = [
        _make_record(
            cohort_id=cohort_id,
            region_id=region_id,
            effect=effect,
            se=se,
            demographics=cohorts[cohort_id],
        )
        for region_id, cohort_map in specs
        for cohort_id, (effect, se) in cohort_map.items()
    ]
    report = evaluate_multi_cohort_sensitivity(records)
    balance = report["covariate_balance"]
    checks = {
        "age_skew_flagged": balance["age_imbalanced_cohorts"] == ["COH_AGE_SKEW"],
        "sex_skew_flagged": balance["sex_imbalanced_cohorts"] == ["COH_SEX_SKEW"],
        "any_imbalanced_exact": balance["any_imbalanced_cohorts"]
        == [
            "COH_AGE_SKEW",
            "COH_SEX_SKEW",
        ],
        "balanced_cohort_clear": any(
            row["cohort_id"] == "COH_BALANCED" and not row["any_imbalanced"]
            for row in balance["cohorts"]
        ),
    }
    return {
        "scenario_id": "covariate_imbalance_audit",
        "description": "Case-control age and sex SMD imbalance flagging across cohorts",
        "passed": all(checks.values()),
        "checks": checks,
        "report": report,
    }


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuiteReport:
    """Run all offline synthetic T02 heterogeneity and sensitivity qualification scenarios."""
    if type(seed) is not int:
        raise ValueError(f"seed must be an integer, got {seed!r}")
    rng = random.Random(seed)
    outcomes = [
        _run_concordant_scenario(rng),
        _run_fe_fragile_scenario(rng),
        _run_loco_instability_scenario(rng),
        _run_covariate_imbalance_scenario(rng),
    ]
    scenarios = {outcome["scenario_id"]: outcome for outcome in outcomes}
    return {
        "schema_version": 1,
        "scope": SCOPE_NOTICE,
        "admits_real_cohorts": False,
        "promotes_t02_results": False,
        "seed": seed,
        "all_checks_passed": all(outcome["passed"] for outcome in outcomes),
        "scenarios": scenarios,
    }


def build_method_spec(
    *,
    alpha: float = DEFAULT_ALPHA,
    max_i_squared: float = DEFAULT_MAX_I_SQUARED,
    max_abs_smd: float = DEFAULT_MAX_ABS_SMD,
) -> MethodSpec:
    """Return machine-readable method and governance specification for the audit harness."""
    return {
        "schema_version": 1,
        "scope": SCOPE_NOTICE,
        "admits_real_cohorts": False,
        "promotes_t02_results": False,
        "statistical_methods": {
            "fixed_effect": "Inverse-variance weighted fixed-effect meta-analysis (math.erfc p)",
            "random_effects": (
                "DerSimonian-Laird moment estimator for tau-squared with random-effects weights"
            ),
            "heterogeneity": (
                "Cochran Q with regularized upper incomplete gamma chi-square p-value and "
                "Higgins-Thompson I-squared (0-100 scale)"
            ),
            "leave_one_cohort_out": (
                "Exhaustive single-cohort omission tracking RE sign flips and max absolute RE shift"
            ),
            "covariate_balance": (
                "Pooled-SD standardized mean difference for case-control age and risk difference "
                "plus binary pooled-SD SMD for case-control female proportion"
            ),
            "multiplicity": (
                "Full-family Benjamini-Hochberg FDR applied separately to FE and RE p-value "
                "families while preserving held single-cohort regions"
            ),
        },
        "thresholds": {
            "alpha": alpha,
            "max_i_squared": max_i_squared,
            "max_abs_smd": max_abs_smd,
            "min_cohorts_for_meta": MIN_COHORTS_FOR_META,
        },
        "region_classifications": list(ALL_REGION_STATUSES),
    }


def render_readme(suite: QualificationSuiteReport) -> str:
    """Render an MD013-compliant qualification summary, including its tables."""
    lines = [
        "# T02 Multi-Cohort Heterogeneity and Sensitivity Audit Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies the",
        "T02.04-T02.06 meta-analytic heterogeneity, leave-one-cohort-out",
        "stability, dual-family Benjamini-Hochberg FDR, and covariate-balance",
        "harness. It does not admit real cohorts or promote `T02.results`.",
        "",
        "## Qualification summary",
        "",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Admits real cohorts: {suite['admits_real_cohorts']}.",
        f"- Promotes T02.results: {suite['promotes_t02_results']}.",
        "",
        "| Scenario | Passed | Cohorts | Regions | Robust |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for name, outcome in suite["scenarios"].items():
        report = outcome["report"]
        counts = report["status_counts"]
        lines.append(
            f"| {name} | {outcome['passed']} | {report['total_cohorts']} "
            f"| {report['total_regions']} | {counts['robust_replicated']} |"
        )
    lines.extend(
        [
            "",
            "| Scenario | Fragile | Unstable | Unresolved | Held | Imbalanced Cohorts |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for name, outcome in suite["scenarios"].items():
        report = outcome["report"]
        counts = report["status_counts"]
        imbalanced_count = len(report["covariate_balance"]["any_imbalanced_cohorts"])
        lines.append(
            f"| {name} | {counts['fe_only_fragile']} "
            f"| {counts['heterogeneous_or_loco_unstable']} "
            f"| {counts['unresolved']} | {counts['held_insufficient_cohorts']} "
            f"| {imbalanced_count} |"
        )
    lines.extend(
        [
            "",
            "## Governance boundary",
            "",
            "Synthetic scenarios qualify offline arithmetic and classification",
            "contracts only. Real cohort admission and T02.results promotion",
            "remain separately governed.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_artifacts(
    out_dir: Path,
    *,
    seed: int = QUALIFICATION_SEED,
) -> ArtifactReceipt:
    """Write deterministic JSON and Markdown artifacts with strict overwrite refusal."""
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Output path already exists or is a symlink: {out_dir}")

    suite = run_qualification_suite(seed=seed)
    spec = build_method_spec()
    readme = render_readme(suite)

    files: dict[str, bytes] = {
        "t02-heterogeneity-sensitivity.json": (
            json.dumps(suite, indent=2, allow_nan=False) + "\n"
        ).encode("utf-8"),
        "method-spec.json": (json.dumps(spec, indent=2, allow_nan=False) + "\n").encode("utf-8"),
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
        "admits_real_cohorts": False,
        "promotes_t02_results": False,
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
        help="Deterministic integer seed for synthetic qualification scenarios",
    )
    args = parser.parse_args(argv)
    receipt = write_qualification_artifacts(args.out_dir, seed=args.seed)
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
