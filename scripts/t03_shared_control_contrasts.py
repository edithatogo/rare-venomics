#!/usr/bin/env python3
"""Exact covariance-aware shared-control joint contrast engine for T03 (E4).

Scope: offline synthetic qualification for T03.03 and T03.04 multi-arm disease
comparisons sharing a common control pool (such as reciprocal deletion and
duplication mirror-dosage arms in GSE66552-like designs). Computes exact
shared-control contrast covariance matrices (Welch and pooled variance modes),
qualified pooled-mode Hotelling-style F omnibus tests (with Welch finite-df F
explicitly held as ``welch_omnibus_held`` while retaining asymptotic chi-square
diagnostics), exact finite-df Student-t linear contrast tests and confidence
intervals (sum for mirror-symmetry and difference for divergence), full-family
Benjamini-Hochberg multiplicity adjustment using the complete family_size
denominator while leaving missing loci untested, and deterministic Type-I error
calibration comparing exact covariance-adjusted SEs against naive SEs.

Governance boundary: offline synthetic method qualification only. Does not
admit real cohorts (`admits_real_cohorts: false`) or promote T03.results
(`promotes_t03: false`).
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import math
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict, cast

CALIBRATION_SEED = 20261215
DEFAULT_ALPHA = 0.05
DEFAULT_SYMMETRY_MARGIN = 0.25
Z_95 = 1.959963984540054

VarianceMode = Literal["welch", "pooled"]
OmnibusFStatus = Literal["pooled_exact_f", "welch_omnibus_held"]
DosageClassification = Literal[
    "mirror_dosage_symmetric",
    "mirror_dosage_asymmetric",
    "same_direction_concordant",
    "same_direction_divergent",
    "unidirectional_or_unresolved",
    "null_not_rejected",
    "missing_untested",
]


class ArmSummary(TypedDict):
    """Sufficient summary statistics for one study arm at a locus."""

    arm_id: str
    n: int
    mean: float
    variance: float


class LocusDesignInput(TypedDict):
    """Multi-arm shared-control summary input for a single locus."""

    locus_id: str
    control_pool_id: str
    missing: bool
    control: ArmSummary | None
    arms: list[ArmSummary]


class LinearContrastResult(TypedDict):
    """Exact covariance-adjusted versus naive independence linear contrast test."""

    name: str
    weights: list[float]
    estimate: float
    exact_variance: float
    exact_se: float
    naive_variance: float
    naive_se: float
    variance_ratio_exact_over_naive: float
    z_exact: float
    p_wald_exact: float
    df_exact: float
    t_exact: float
    p_t_exact: float
    t_crit_95: float
    ci95_exact_low: float
    ci95_exact_high: float
    z_naive: float
    p_wald_naive: float


class OmnibusTestResult(TypedDict):
    """Joint multi-arm Wald chi-square and Hotelling-style F omnibus test."""

    df_num: int
    df_denom: float | None
    omnibus_f_status: OmnibusFStatus
    wald_chi2_exact: float
    p_wald_chi2_exact: float
    hotelling_f_exact: float | None
    p_hotelling_f_exact: float | None
    wald_chi2_naive: float
    p_wald_chi2_naive: float


class PairwiseContrastBundle(TypedDict):
    """Pairwise sum (mirror-symmetry) and difference (divergence) contrasts."""

    arm_left: str
    arm_right: str
    sum_contrast: LinearContrastResult
    difference_contrast: LinearContrastResult


class LocusContrastResult(TypedDict):
    """Complete shared-control joint contrast evaluation for one locus."""

    locus_id: str
    control_pool_id: str
    variance_mode: VarianceMode
    tested: bool
    arm_ids: list[str]
    deltas: list[float] | None
    shared_control_covariance: float | None
    covariance_matrix: list[list[float]] | None
    correlation_matrix: list[list[float]] | None
    omnibus: OmnibusTestResult | None
    pairwise: list[PairwiseContrastBundle]
    custom_contrasts: list[LinearContrastResult]


class BHEntry(TypedDict):
    """Single locus entry in full-family Benjamini-Hochberg adjustment."""

    locus_id: str
    p_value: float | None
    q_bh: float | None
    rejected: bool


class BHFamilySummary(TypedDict):
    """Full-family Benjamini-Hochberg summary preserving denominators."""

    alpha: float
    family_size: int
    tested_count: int
    missing_count: int
    rejected_count: int
    entries: list[BHEntry]


class ReciprocalLocusClassification(TypedDict):
    """Mirror-dosage classification for a two-arm deletion/duplication locus."""

    locus_id: str
    tested: bool
    deletion_delta: float | None
    duplication_delta: float | None
    opposite_sign: bool | None
    p_omnibus: float | None
    q_omnibus: float | None
    p_difference: float | None
    q_difference: float | None
    p_sum: float | None
    q_sum: float | None
    sum_ci95_low: float | None
    sum_ci95_high: float | None
    sum_variance_ratio: float | None
    diff_variance_ratio: float | None
    classification: DosageClassification


class PanelEvaluationResult(TypedDict):
    """Full-family evaluation of a multi-locus shared-control panel."""

    variance_mode: VarianceMode
    omnibus_f_status: OmnibusFStatus
    alpha: float
    symmetry_margin: float
    family_size: int
    tested_count: int
    missing_count: int
    bh_omnibus: BHFamilySummary | None
    bh_difference: BHFamilySummary | None
    bh_sum: BHFamilySummary | None
    classification_counts: dict[str, int]
    reciprocal_classifications: list[ReciprocalLocusClassification]
    loci: list[LocusContrastResult]


class CalibrationMetrics(TypedDict):
    """Empirical Type-I error and variance ratio comparison on synthetic replicates."""

    regime: str
    variance_mode: VarianceMode
    replicates: int
    alpha: float
    n_control: int
    n_arms: list[int]
    true_deltas: list[float]
    theoretical_sum_var_ratio: float
    theoretical_diff_var_ratio: float
    mean_observed_sum_var_ratio: float
    mean_observed_diff_var_ratio: float
    sum_exact_wald_rejection_rate: float
    sum_exact_t_rejection_rate: float
    sum_naive_wald_rejection_rate: float
    diff_exact_wald_rejection_rate: float
    diff_exact_t_rejection_rate: float
    diff_naive_wald_rejection_rate: float
    omnibus_f_status: OmnibusFStatus
    omnibus_exact_wald_rejection_rate: float
    omnibus_exact_f_rejection_rate: float | None
    omnibus_naive_wald_rejection_rate: float


class QualificationCheck(TypedDict):
    """Single deterministic pass/fail verification check."""

    name: str
    passed: bool
    detail: str


class QualificationReceipt(TypedDict):
    """Top-level deterministic qualification report and governance receipt."""

    schema_version: int
    work_package: str
    scope: str
    base_commit: str | None
    seed: int
    admits_real_cohorts: bool
    promotes_t03: bool
    input_digest_sha256: str
    all_checks_passed: bool
    checks: list[QualificationCheck]
    null_calibration_welch: CalibrationMetrics
    null_calibration_pooled: CalibrationMetrics
    mirror_null_calibration_welch: CalibrationMetrics
    reciprocal_panel: PanelEvaluationResult
    three_arm_panel_welch: PanelEvaluationResult
    three_arm_panel_pooled: PanelEvaluationResult


def _require_nonempty_str(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string; got {value!r}")
    return value.strip()


def _require_int_at_least(value: object, minimum: int, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{label} must be an integer >= {minimum}; got {value!r}")
    return value


def _require_finite_float(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite float; got {value!r}")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"{label} must be finite; got {value!r}")
    return num


def _require_variance_mode(mode: str) -> VarianceMode:
    if mode == "welch":
        return "welch"
    if mode == "pooled":
        return "pooled"
    raise ValueError(f"variance_mode must be 'welch' or 'pooled'; got {mode!r}")


def _require_alpha(alpha: float) -> float:
    val = _require_finite_float(alpha, "alpha")
    if not 0.0 < val < 1.0:
        raise ValueError(f"alpha must lie strictly in (0, 1); got {val}")
    return val


def summarize_arm(arm_id: str, values: Sequence[float]) -> ArmSummary:
    """Compute unbiased sample summary statistics (n, mean, variance) for one arm."""
    clean_id = _require_nonempty_str(arm_id, "arm_id")
    if len(values) < 2:
        raise ValueError(f"Arm {clean_id!r} requires at least 2 observations; got {len(values)}")
    clean_vals = [_require_finite_float(v, f"{clean_id}[{idx}]") for idx, v in enumerate(values)]
    n = len(clean_vals)
    mean = sum(clean_vals) / n
    ss = sum((x - mean) ** 2 for x in clean_vals)
    return {
        "arm_id": clean_id,
        "n": n,
        "mean": mean,
        "variance": ss / (n - 1),
    }


def validate_arm_summary(raw: Mapping[str, object], label: str) -> ArmSummary:
    """Fail-closed validation for one arm's sufficient statistics."""
    arm_id = _require_nonempty_str(raw.get("arm_id"), f"{label}.arm_id")
    n = _require_int_at_least(raw.get("n"), 2, f"{label}.n")
    mean = _require_finite_float(raw.get("mean"), f"{label}.mean")
    variance = _require_finite_float(raw.get("variance"), f"{label}.variance")
    if variance < 0.0:
        raise ValueError(f"{label}.variance must be >= 0; got {variance}")
    return {"arm_id": arm_id, "n": n, "mean": mean, "variance": variance}


def validate_locus_input(raw: Mapping[str, object], label: str = "locus") -> LocusDesignInput:
    """Fail-closed validation for a single shared-control multi-arm locus record."""
    locus_id = _require_nonempty_str(raw.get("locus_id"), f"{label}.locus_id")
    control_pool_id = _require_nonempty_str(raw.get("control_pool_id"), f"{label}.control_pool_id")
    missing = raw.get("missing", False)
    if not isinstance(missing, bool):
        raise ValueError(f"{label}.missing must be bool; got {missing!r}")
    if missing:
        return {
            "locus_id": locus_id,
            "control_pool_id": control_pool_id,
            "missing": True,
            "control": None,
            "arms": [],
        }

    control_raw = raw.get("control")
    if not isinstance(control_raw, Mapping):
        raise ValueError(f"{label}.control must be a mapping when missing is False")
    control = validate_arm_summary(cast(Mapping[str, object], control_raw), f"{label}.control")

    arms_raw = raw.get("arms")
    if not isinstance(arms_raw, Sequence) or isinstance(arms_raw, (str, bytes, bytearray)):
        raise ValueError(f"{label}.arms must be a sequence of arm summaries")
    arms_seq = cast(Sequence[object], arms_raw)
    if len(arms_seq) < 2:
        raise ValueError(f"{label}.arms requires at least 2 disease arms; got {len(arms_seq)}")

    arms: list[ArmSummary] = []
    seen_arms: set[str] = {control["arm_id"]}
    for idx, entry in enumerate(arms_seq):
        if not isinstance(entry, Mapping):
            raise ValueError(f"{label}.arms[{idx}] must be a mapping")
        arm = validate_arm_summary(cast(Mapping[str, object], entry), f"{label}.arms[{idx}]")
        if arm["arm_id"] in seen_arms:
            raise ValueError(f"Duplicate arm_id {arm['arm_id']!r} in {label}")
        seen_arms.add(arm["arm_id"])
        arms.append(arm)

    return {
        "locus_id": locus_id,
        "control_pool_id": control_pool_id,
        "missing": False,
        "control": control,
        "arms": arms,
    }


def normal_two_sided_p(z_stat: float) -> float:
    """Exact two-sided standard normal p-value P(|Z| >= |z_stat|)."""
    z_val = _require_finite_float(z_stat, "z_stat")
    return min(1.0, max(1e-300, math.erfc(abs(z_val) / math.sqrt(2.0))))


def chi2_upper_tail(x: float, df: float) -> float:
    """Compute regularized upper incomplete gamma Q(df/2, x/2) via series and Lentz CF."""
    df_f = _require_finite_float(df, "df")
    if df_f <= 0.0:
        raise ValueError(f"df must be > 0; got {df_f}")
    x_f = _require_finite_float(x, "x")
    if x_f < 0.0:
        raise ValueError(f"x must be >= 0; got {x_f}")
    if x_f == 0.0:
        return 1.0

    a = df_f / 2.0
    z = x_f / 2.0
    log_prefix = -z + a * math.log(z) - math.lgamma(a)
    eps = 1e-14
    tiny = 1e-300

    if z < a + 1.0:
        ap = a
        term = 1.0 / a
        total = term
        step = 0
        while abs(term) > abs(total) * eps and step < 10_000:
            step += 1
            ap += 1.0
            term *= z / ap
            total += term
        lower = math.exp(log_prefix) * total
        return min(1.0, max(1e-300, 1.0 - lower))

    b = z + 1.0 - a
    c = 1.0 / tiny
    d = 1.0 / b
    h = d
    idx = 0
    delta = 0.0
    while abs(delta - 1.0) > eps and idx < 10_000:
        idx += 1
        an = -idx * (idx - a)
        b += 2.0
        d = 1.0 / math.copysign(max(abs(an * d + b), tiny), an * d + b)
        c = math.copysign(max(abs(b + an / c), tiny), b + an / c)
        delta = d * c
        h *= delta
    upper = math.exp(log_prefix) * h
    return min(1.0, max(1e-300, upper))


def _clamp_nonzero(val: float, tiny: float = 1e-300) -> float:
    return math.copysign(max(abs(val), tiny), val)


def _betacf(a: float, b: float, x: float) -> float:
    """Evaluate continued fraction for regularized incomplete beta I_x(a, b)."""
    eps = 1e-14
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 / _clamp_nonzero(1.0 - qab * x / qap)
    h = d
    m = 0
    delta = 0.0
    while abs(delta - 1.0) > eps and m < 10_000:
        m += 1
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 / _clamp_nonzero(1.0 + aa * d)
        c = _clamp_nonzero(1.0 + aa / c)
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 / _clamp_nonzero(1.0 + aa * d)
        c = _clamp_nonzero(1.0 + aa / c)
        delta = d * c
        h *= delta
    return h


def regularized_incomplete_beta(x: float, a: float, b: float) -> float:
    """Compute exact regularized incomplete beta function I_x(a, b) for 0 <= x <= 1."""
    x_f = _require_finite_float(x, "x")
    a_f = _require_finite_float(a, "a")
    b_f = _require_finite_float(b, "b")
    if a_f <= 0.0 or b_f <= 0.0:
        raise ValueError(f"Beta parameters must be > 0; got a={a_f}, b={b_f}")
    if x_f < 0.0 or x_f > 1.0:
        raise ValueError(f"x must lie in [0, 1]; got {x_f}")
    if x_f == 0.0:
        return 0.0
    if x_f == 1.0:
        return 1.0

    log_bt = (
        math.lgamma(a_f + b_f)
        - math.lgamma(a_f)
        - math.lgamma(b_f)
        + a_f * math.log(x_f)
        + b_f * math.log(1.0 - x_f)
    )
    bt = math.exp(log_bt)
    if x_f < (a_f + 1.0) / (a_f + b_f + 2.0):
        return min(1.0, max(0.0, bt * _betacf(a_f, b_f, x_f) / a_f))
    return min(1.0, max(0.0, 1.0 - bt * _betacf(b_f, a_f, 1.0 - x_f) / b_f))


def f_upper_tail(f_stat: float, df_num: float, df_denom: float) -> float:
    """Exact upper-tail F distribution p-value P(F_{df_num, df_denom} >= f_stat)."""
    f_val = _require_finite_float(f_stat, "f_stat")
    d1 = _require_finite_float(df_num, "df_num")
    d2 = _require_finite_float(df_denom, "df_denom")
    if f_val < 0.0:
        raise ValueError(f"f_stat must be >= 0; got {f_val}")
    if d1 <= 0.0 or d2 <= 0.0:
        raise ValueError(f"F degrees of freedom must be > 0; got ({d1}, {d2})")
    if f_val == 0.0:
        return 1.0
    x = d2 / (d2 + d1 * f_val)
    return min(1.0, max(1e-300, regularized_incomplete_beta(x, d2 / 2.0, d1 / 2.0)))


def student_t_two_sided_p(t_stat: float, df: float) -> float:
    """Exact two-sided Student-t p-value P(|T_df| >= |t_stat|)."""
    t_val = _require_finite_float(t_stat, "t_stat")
    return f_upper_tail(t_val * t_val, 1.0, df)


@functools.lru_cache(maxsize=4096)
def _student_t_critical_cached(df_f: float, alpha_f: float) -> float:
    """Safeguarded Newton-bisection inverse of exact two-sided Student-t tail."""
    low = 0.0
    high = 1.0
    while student_t_two_sided_p(high, df_f) > alpha_f:
        low = high
        high *= 2.0

    log_norm = (
        math.log(2.0)
        + math.lgamma(0.5 * (df_f + 1.0))
        - 0.5 * math.log(df_f * math.pi)
        - math.lgamma(0.5 * df_f)
    )
    t_val = 0.5 * (low + high)
    diff = student_t_two_sided_p(t_val, df_f) - alpha_f
    step = 0
    while abs(diff) > 1e-13 * max(alpha_f, 1e-12) and step < 80:
        step += 1
        if diff > 0.0:
            low = t_val
        else:
            high = t_val
        pdf2 = math.exp(log_norm - 0.5 * (df_f + 1.0) * math.log1p((t_val * t_val) / df_f))
        cand = t_val + diff / max(pdf2, 1e-300)
        t_val = cand if low < cand < high else 0.5 * (low + high)
        diff = student_t_two_sided_p(t_val, df_f) - alpha_f
    return t_val


def student_t_critical_value(df: float, alpha: float = DEFAULT_ALPHA) -> float:
    """Exact two-sided Student-t critical value t_{df, 1 - alpha / 2} via bisection."""
    df_f = _require_finite_float(df, "df")
    if df_f <= 0.0:
        raise ValueError(f"df must be > 0; got {df_f}")
    alpha_f = _require_alpha(alpha)
    return _student_t_critical_cached(df_f, alpha_f)


def cholesky_decompose(matrix: Sequence[Sequence[float]]) -> list[list[float]]:
    """Compute lower-triangular Cholesky factor L such that L @ L^T == matrix."""
    k = len(matrix)
    if k == 0 or any(len(row) != k for row in matrix):
        raise ValueError("Matrix must be non-empty and square")
    lower = [[0.0] * k for _ in range(k)]
    for i in range(k):
        for j in range(i + 1):
            accum = matrix[i][j] - sum(lower[i][p] * lower[j][p] for p in range(j))
            if i == j:
                if accum <= 0.0:
                    raise ValueError("Covariance matrix is not strictly positive definite")
                lower[i][j] = math.sqrt(accum)
            else:
                lower[i][j] = accum / lower[j][j]
    return lower


def solve_spd_quadratic_form(
    matrix: Sequence[Sequence[float]],
    vector: Sequence[float],
) -> float:
    """Evaluate exact quadratic form vector^T @ matrix^{-1} @ vector via Cholesky."""
    if len(vector) != len(matrix):
        raise ValueError("Vector length must match square matrix dimension")
    lower = cholesky_decompose(matrix)
    k = len(vector)
    y = [0.0] * k
    for i in range(k):
        rhs = vector[i] - sum(lower[i][j] * y[j] for j in range(i))
        y[i] = rhs / lower[i][i]
    return sum(val * val for val in y)


def compute_shared_control_covariance(
    control: ArmSummary,
    arms: Sequence[ArmSummary],
    variance_mode: VarianceMode = "welch",
) -> tuple[list[float], float, list[list[float]], list[list[float]], list[float], float | None]:
    """Compute exact contrast vector, shared covariance, Sigma, correlation, and df.

    Returns:
        deltas: [mean_i - mean_0] for each disease arm i.
        shared_cov: exact off-diagonal shared-control covariance sigma_0^2 / n_0.
        sigma: exact k x k variance-covariance matrix of deltas.
        corr: exact k x k correlation matrix of deltas.
        arm_component_vars: [sigma_i^2 / n_i] for each disease arm i.
        omnibus_df_denom: residual degrees of freedom in pooled mode, or None in
            Welch mode where finite-df omnibus F inference is explicitly held.
    """
    mode = _require_variance_mode(variance_mode)
    k = len(arms)
    if k < 2:
        raise ValueError(f"At least 2 disease arms are required; got {k}")

    deltas = [arm["mean"] - control["mean"] for arm in arms]
    pooled_df = float((control["n"] - 1) + sum(arm["n"] - 1 for arm in arms))
    omnibus_df: float | None

    if mode == "pooled":
        ss_total = (control["n"] - 1) * control["variance"] + sum(
            (arm["n"] - 1) * arm["variance"] for arm in arms
        )
        sigma2_pool = ss_total / pooled_df
        if sigma2_pool <= 0.0:
            raise ValueError("Pooled residual variance must be > 0")
        shared_cov = sigma2_pool / control["n"]
        arm_vars = [sigma2_pool / arm["n"] for arm in arms]
        omnibus_df = pooled_df
    else:
        shared_cov = control["variance"] / control["n"]
        arm_vars = [arm["variance"] / arm["n"] for arm in arms]
        if any(v + shared_cov <= 0.0 for v in arm_vars):
            raise ValueError("Each arm-vs-control contrast variance must be > 0")
        omnibus_df = None

    sigma: list[list[float]] = []
    for i in range(k):
        row: list[float] = []
        for j in range(k):
            row.append(arm_vars[i] + shared_cov if i == j else shared_cov)
        sigma.append(row)

    # Verify strict positive definiteness upfront.
    cholesky_decompose(sigma)

    corr: list[list[float]] = []
    for i in range(k):
        row_c: list[float] = []
        for j in range(k):
            denom = math.sqrt(sigma[i][i] * sigma[j][j])
            row_c.append(1.0 if i == j else sigma[i][j] / denom)
        corr.append(row_c)

    return deltas, shared_cov, sigma, corr, arm_vars, omnibus_df


def evaluate_linear_contrast(
    name: str,
    weights: Sequence[float],
    deltas: Sequence[float],
    sigma: Sequence[Sequence[float]],
    control: ArmSummary,
    arms: Sequence[ArmSummary],
    variance_mode: VarianceMode = "welch",
) -> LinearContrastResult:
    """Evaluate exact covariance-adjusted vs naive independence linear contrast c^T delta."""
    clean_name = _require_nonempty_str(name, "contrast name")
    mode = _require_variance_mode(variance_mode)
    k = len(deltas)
    if len(weights) != k:
        raise ValueError(f"Contrast {clean_name!r} weight length {len(weights)} != {k}")
    c = [_require_finite_float(w, f"{clean_name}.weights[{idx}]") for idx, w in enumerate(weights)]
    if all(w == 0.0 for w in c):
        raise ValueError(f"Contrast {clean_name!r} weights cannot all be zero")

    estimate = sum(w * d for w, d in zip(c, deltas, strict=True))
    exact_var = sum(c[i] * sigma[i][j] * c[j] for i in range(k) for j in range(k))
    naive_var = sum((c[i] ** 2) * sigma[i][i] for i in range(k))
    if exact_var <= 0.0 or naive_var <= 0.0:
        raise ValueError(f"Contrast {clean_name!r} variance must be > 0")

    exact_se = math.sqrt(exact_var)
    naive_se = math.sqrt(naive_var)

    if mode == "pooled":
        df_exact = float((control["n"] - 1) + sum(arm["n"] - 1 for arm in arms))
    else:
        w0 = -sum(c)
        ctrl_term = (w0 * w0) * control["variance"] / control["n"]
        arm_terms = [(w * w) * arm["variance"] / arm["n"] for w, arm in zip(c, arms, strict=True)]
        denom = ((ctrl_term**2) / (control["n"] - 1) if ctrl_term > 0.0 else 0.0) + sum(
            (t_i**2) / (arm["n"] - 1) for t_i, arm in zip(arm_terms, arms, strict=True) if t_i > 0.0
        )
        df_exact = ((ctrl_term + sum(arm_terms)) ** 2) / denom

    z_exact = estimate / exact_se
    z_naive = estimate / naive_se
    p_wald_exact = normal_two_sided_p(z_exact)
    p_wald_naive = normal_two_sided_p(z_naive)
    p_t_exact = student_t_two_sided_p(z_exact, df_exact)
    t_crit_95 = student_t_critical_value(df_exact, DEFAULT_ALPHA)

    return {
        "name": clean_name,
        "weights": c,
        "estimate": estimate,
        "exact_variance": exact_var,
        "exact_se": exact_se,
        "naive_variance": naive_var,
        "naive_se": naive_se,
        "variance_ratio_exact_over_naive": exact_var / naive_var,
        "z_exact": z_exact,
        "p_wald_exact": p_wald_exact,
        "df_exact": df_exact,
        "t_exact": z_exact,
        "p_t_exact": p_t_exact,
        "t_crit_95": t_crit_95,
        "ci95_exact_low": estimate - t_crit_95 * exact_se,
        "ci95_exact_high": estimate + t_crit_95 * exact_se,
        "z_naive": z_naive,
        "p_wald_naive": p_wald_naive,
    }


def evaluate_locus(
    raw_locus: Mapping[str, object],
    *,
    variance_mode: VarianceMode = "welch",
    custom_contrasts: Sequence[tuple[str, Sequence[float]]] = (),
) -> LocusContrastResult:
    """Evaluate exact shared-control covariance, omnibus, pairwise, and custom contrasts."""
    mode = _require_variance_mode(variance_mode)
    locus = validate_locus_input(raw_locus)
    control = locus["control"]
    if control is None:
        return {
            "locus_id": locus["locus_id"],
            "control_pool_id": locus["control_pool_id"],
            "variance_mode": mode,
            "tested": False,
            "arm_ids": [],
            "deltas": None,
            "shared_control_covariance": None,
            "covariance_matrix": None,
            "correlation_matrix": None,
            "omnibus": None,
            "pairwise": [],
            "custom_contrasts": [],
        }

    arms = locus["arms"]
    k = len(arms)
    deltas, shared_cov, sigma, corr, _arm_vars, omnibus_df = compute_shared_control_covariance(
        control, arms, variance_mode=mode
    )

    wald_exact = solve_spd_quadratic_form(sigma, deltas)
    p_wald_exact = chi2_upper_tail(wald_exact, float(k))
    omnibus_f_status: OmnibusFStatus
    hotelling_f: float | None
    p_hotelling_f: float | None
    if mode == "pooled":
        assert omnibus_df is not None
        omnibus_f_status = "pooled_exact_f"
        hotelling_f = wald_exact / k
        p_hotelling_f = f_upper_tail(hotelling_f, float(k), omnibus_df)
    else:
        omnibus_f_status = "welch_omnibus_held"
        hotelling_f = None
        p_hotelling_f = None

    wald_naive = sum((deltas[i] ** 2) / sigma[i][i] for i in range(k))
    p_wald_naive = chi2_upper_tail(wald_naive, float(k))

    omnibus: OmnibusTestResult = {
        "df_num": k,
        "df_denom": omnibus_df,
        "omnibus_f_status": omnibus_f_status,
        "wald_chi2_exact": wald_exact,
        "p_wald_chi2_exact": p_wald_exact,
        "hotelling_f_exact": hotelling_f,
        "p_hotelling_f_exact": p_hotelling_f,
        "wald_chi2_naive": wald_naive,
        "p_wald_chi2_naive": p_wald_naive,
    }

    pairwise: list[PairwiseContrastBundle] = []
    for i in range(k):
        for j in range(i + 1, k):
            w_sum = [0.0] * k
            w_sum[i] = 1.0
            w_sum[j] = 1.0
            w_diff = [0.0] * k
            w_diff[i] = 1.0
            w_diff[j] = -1.0
            left_id = arms[i]["arm_id"]
            right_id = arms[j]["arm_id"]
            pairwise.append(
                {
                    "arm_left": left_id,
                    "arm_right": right_id,
                    "sum_contrast": evaluate_linear_contrast(
                        f"{left_id}_plus_{right_id}",
                        w_sum,
                        deltas,
                        sigma,
                        control,
                        arms,
                        variance_mode=mode,
                    ),
                    "difference_contrast": evaluate_linear_contrast(
                        f"{left_id}_minus_{right_id}",
                        w_diff,
                        deltas,
                        sigma,
                        control,
                        arms,
                        variance_mode=mode,
                    ),
                }
            )

    custom_results = [
        evaluate_linear_contrast(
            c_name, c_weights, deltas, sigma, control, arms, variance_mode=mode
        )
        for c_name, c_weights in custom_contrasts
    ]

    return {
        "locus_id": locus["locus_id"],
        "control_pool_id": locus["control_pool_id"],
        "variance_mode": mode,
        "tested": True,
        "arm_ids": [arm["arm_id"] for arm in arms],
        "deltas": deltas,
        "shared_control_covariance": shared_cov,
        "covariance_matrix": sigma,
        "correlation_matrix": corr,
        "omnibus": omnibus,
        "pairwise": pairwise,
        "custom_contrasts": custom_results,
    }


def benjamini_hochberg_full_family(
    locus_pvalues: Sequence[tuple[str, float | None]],
    alpha: float = DEFAULT_ALPHA,
) -> BHFamilySummary:
    """Apply full-family Benjamini-Hochberg across all tested loci preserving missingness."""
    clean_alpha = _require_alpha(alpha)
    family_size = len(locus_pvalues)
    indexed_tested: list[tuple[int, float]] = []
    for idx, (locus_id, p_val) in enumerate(locus_pvalues):
        _require_nonempty_str(locus_id, f"locus_pvalues[{idx}][0]")
        if p_val is not None:
            p_f = _require_finite_float(p_val, f"locus_pvalues[{idx}][1]")
            if not 0.0 <= p_f <= 1.0:
                raise ValueError(f"p-value for {locus_id!r} must lie in [0, 1]; got {p_f}")
            indexed_tested.append((idx, p_f))

    m = len(indexed_tested)
    q_values: list[float | None] = [None] * family_size
    if m > 0:
        ranked = sorted(indexed_tested, key=lambda pair: (pair[1], pair[0]))
        running_min = 1.0
        for rank_desc in range(m, 0, -1):
            orig_idx, p_f = ranked[rank_desc - 1]
            candidate = min(1.0, p_f * family_size / rank_desc)
            running_min = min(running_min, candidate)
            q_values[orig_idx] = running_min

    entries: list[BHEntry] = []
    rejected_count = 0
    for idx, (locus_id, p_val) in enumerate(locus_pvalues):
        q_val = q_values[idx]
        rejected = q_val is not None and q_val < clean_alpha
        if rejected:
            rejected_count += 1
        entries.append(
            {
                "locus_id": locus_id,
                "p_value": p_val,
                "q_bh": q_val,
                "rejected": rejected,
            }
        )

    return {
        "alpha": clean_alpha,
        "family_size": family_size,
        "tested_count": m,
        "missing_count": family_size - m,
        "rejected_count": rejected_count,
        "entries": entries,
    }


def evaluate_locus_panel(
    loci: Sequence[Mapping[str, object]],
    *,
    variance_mode: VarianceMode = "welch",
    alpha: float = DEFAULT_ALPHA,
    symmetry_margin: float = DEFAULT_SYMMETRY_MARGIN,
    custom_contrasts: Sequence[tuple[str, Sequence[float]]] = (),
) -> PanelEvaluationResult:
    """Evaluate a full panel of shared-control loci with full-family BH adjustment."""
    if not loci:
        raise ValueError("Locus panel must be non-empty")
    mode = _require_variance_mode(variance_mode)
    clean_alpha = _require_alpha(alpha)
    margin = _require_finite_float(symmetry_margin, "symmetry_margin")
    if margin <= 0.0:
        raise ValueError(f"symmetry_margin must be > 0; got {margin}")

    seen_loci: set[str] = set()
    evaluated: list[LocusContrastResult] = []
    arm_counts: set[int] = set()
    for raw in loci:
        res = evaluate_locus(raw, variance_mode=mode, custom_contrasts=custom_contrasts)
        lid = res["locus_id"]
        if lid in seen_loci:
            raise ValueError(f"Duplicate locus_id in panel: {lid!r}")
        seen_loci.add(lid)
        if res["tested"]:
            arm_counts.add(len(res["arm_ids"]))
        evaluated.append(res)

    if len(arm_counts) > 1:
        raise ValueError(f"Inconsistent disease arm counts across panel: {sorted(arm_counts)}")

    family_size = len(evaluated)
    tested_count = sum(1 for res in evaluated if res["tested"])
    missing_count = family_size - tested_count

    omnibus_f_status: OmnibusFStatus = (
        "pooled_exact_f" if mode == "pooled" else "welch_omnibus_held"
    )
    bh_omnibus: BHFamilySummary | None
    if mode == "pooled":
        omnibus_p = [
            (
                res["locus_id"],
                res["omnibus"]["p_hotelling_f_exact"] if res["omnibus"] is not None else None,
            )
            for res in evaluated
        ]
        bh_omnibus = benjamini_hochberg_full_family(omnibus_p, alpha=clean_alpha)
    else:
        bh_omnibus = None

    is_two_arm = arm_counts == {2}
    bh_diff: BHFamilySummary | None = None
    bh_sum: BHFamilySummary | None = None
    reciprocal: list[ReciprocalLocusClassification] = []
    counts: dict[str, int] = {
        "mirror_dosage_symmetric": 0,
        "mirror_dosage_asymmetric": 0,
        "same_direction_concordant": 0,
        "same_direction_divergent": 0,
        "unidirectional_or_unresolved": 0,
        "null_not_rejected": 0,
        "missing_untested": 0,
    }

    if is_two_arm:
        diff_p = [
            (
                res["locus_id"],
                res["pairwise"][0]["difference_contrast"]["p_t_exact"] if res["tested"] else None,
            )
            for res in evaluated
        ]
        sum_p = [
            (
                res["locus_id"],
                res["pairwise"][0]["sum_contrast"]["p_t_exact"] if res["tested"] else None,
            )
            for res in evaluated
        ]
        bh_diff = benjamini_hochberg_full_family(diff_p, alpha=clean_alpha)
        bh_sum = benjamini_hochberg_full_family(sum_p, alpha=clean_alpha)

        for idx, res in enumerate(evaluated):
            deltas = res["deltas"]
            omnibus = res["omnibus"]
            if deltas is None or omnibus is None:
                counts["missing_untested"] += 1
                reciprocal.append(
                    {
                        "locus_id": res["locus_id"],
                        "tested": False,
                        "deletion_delta": None,
                        "duplication_delta": None,
                        "opposite_sign": None,
                        "p_omnibus": None,
                        "q_omnibus": None,
                        "p_difference": None,
                        "q_difference": None,
                        "p_sum": None,
                        "q_sum": None,
                        "sum_ci95_low": None,
                        "sum_ci95_high": None,
                        "sum_variance_ratio": None,
                        "diff_variance_ratio": None,
                        "classification": "missing_untested",
                    }
                )
                continue

            d_del, d_dup = deltas[0], deltas[1]
            opp_sign = (d_del * d_dup) < 0.0
            same_sign = (d_del * d_dup) > 0.0
            q_omni = bh_omnibus["entries"][idx]["q_bh"] if bh_omnibus is not None else None
            q_d = bh_diff["entries"][idx]["q_bh"]
            q_s = bh_sum["entries"][idx]["q_bh"]
            sum_c = res["pairwise"][0]["sum_contrast"]
            diff_c = res["pairwise"][0]["difference_contrast"]
            sum_within_margin = (
                sum_c["ci95_exact_low"] >= -margin and sum_c["ci95_exact_high"] <= margin
            )
            diff_within_margin = (
                diff_c["ci95_exact_low"] >= -margin and diff_c["ci95_exact_high"] <= margin
            )

            assert q_d is not None and q_s is not None
            label: DosageClassification
            if (q_omni is not None and q_omni >= clean_alpha) or (
                q_omni is None and q_d >= clean_alpha and q_s >= clean_alpha
            ):
                label = "null_not_rejected"
            elif opp_sign and q_d < clean_alpha and q_s >= clean_alpha and sum_within_margin:
                label = "mirror_dosage_symmetric"
            elif opp_sign and q_d < clean_alpha and q_s < clean_alpha:
                label = "mirror_dosage_asymmetric"
            elif same_sign and q_s < clean_alpha and q_d >= clean_alpha and diff_within_margin:
                label = "same_direction_concordant"
            elif same_sign and q_s < clean_alpha and q_d < clean_alpha:
                label = "same_direction_divergent"
            else:
                label = "unidirectional_or_unresolved"

            counts[label] += 1
            reciprocal.append(
                {
                    "locus_id": res["locus_id"],
                    "tested": True,
                    "deletion_delta": d_del,
                    "duplication_delta": d_dup,
                    "opposite_sign": opp_sign,
                    "p_omnibus": omnibus["p_hotelling_f_exact"],
                    "q_omnibus": q_omni,
                    "p_difference": diff_c["p_t_exact"],
                    "q_difference": q_d,
                    "p_sum": sum_c["p_t_exact"],
                    "q_sum": q_s,
                    "sum_ci95_low": sum_c["ci95_exact_low"],
                    "sum_ci95_high": sum_c["ci95_exact_high"],
                    "sum_variance_ratio": sum_c["variance_ratio_exact_over_naive"],
                    "diff_variance_ratio": diff_c["variance_ratio_exact_over_naive"],
                    "classification": label,
                }
            )
    else:
        for res in evaluated:
            if not res["tested"]:
                counts["missing_untested"] += 1

    return {
        "variance_mode": mode,
        "omnibus_f_status": omnibus_f_status,
        "alpha": clean_alpha,
        "symmetry_margin": margin,
        "family_size": family_size,
        "tested_count": tested_count,
        "missing_count": missing_count,
        "bh_omnibus": bh_omnibus,
        "bh_difference": bh_diff,
        "bh_sum": bh_sum,
        "classification_counts": counts,
        "reciprocal_classifications": reciprocal,
        "loci": evaluated,
    }


def simulate_calibration_regime(
    *,
    regime: str,
    seed: int,
    replicates: int,
    n_control: int,
    n_arms: Sequence[int],
    true_deltas: Sequence[float],
    sd_control: float = 1.0,
    sd_arms: Sequence[float] | None = None,
    variance_mode: VarianceMode = "welch",
    alpha: float = DEFAULT_ALPHA,
) -> CalibrationMetrics:
    """Run deterministic Monte Carlo comparing covariance-adjusted vs naive SE calibration."""
    clean_regime = _require_nonempty_str(regime, "regime")
    mode = _require_variance_mode(variance_mode)
    clean_alpha = _require_alpha(alpha)
    reps = _require_int_at_least(replicates, 10, "replicates")
    n0 = _require_int_at_least(n_control, 2, "n_control")
    if len(n_arms) != 2 or len(true_deltas) != 2:
        raise ValueError("Calibration regime requires exactly 2 disease arms")
    n1 = _require_int_at_least(n_arms[0], 2, "n_arms[0]")
    n2 = _require_int_at_least(n_arms[1], 2, "n_arms[1]")
    d1 = _require_finite_float(true_deltas[0], "true_deltas[0]")
    d2 = _require_finite_float(true_deltas[1], "true_deltas[1]")
    s0 = _require_finite_float(sd_control, "sd_control")
    if s0 <= 0.0:
        raise ValueError(f"sd_control must be > 0; got {s0}")
    arm_sds = [s0, s0] if sd_arms is None else [_require_finite_float(x, "sd_arm") for x in sd_arms]
    if len(arm_sds) != 2 or any(s <= 0.0 for s in arm_sds):
        raise ValueError("sd_arms must contain 2 positive floats")

    v0 = (s0 * s0) / n0
    v1 = (arm_sds[0] ** 2) / n1
    v2 = (arm_sds[1] ** 2) / n2
    theo_sum_ratio = (v1 + v2 + 4.0 * v0) / (v1 + v2 + 2.0 * v0)
    theo_diff_ratio = (v1 + v2) / (v1 + v2 + 2.0 * v0)

    rng = random.Random(seed)
    sum_exact_wald_rej = 0
    sum_exact_t_rej = 0
    sum_naive_wald_rej = 0
    diff_exact_wald_rej = 0
    diff_exact_t_rej = 0
    diff_naive_wald_rej = 0
    omni_exact_wald_rej = 0
    omni_exact_f_rej = 0
    omni_naive_wald_rej = 0
    sum_ratio_acc = 0.0
    diff_ratio_acc = 0.0

    for rep in range(reps):
        ctrl_vals = [rng.gauss(0.0, s0) for _ in range(n0)]
        arm1_vals = [rng.gauss(d1, arm_sds[0]) for _ in range(n1)]
        arm2_vals = [rng.gauss(d2, arm_sds[1]) for _ in range(n2)]
        locus: LocusDesignInput = {
            "locus_id": f"{clean_regime}_{rep:05d}",
            "control_pool_id": "shared_ctrl_0",
            "missing": False,
            "control": summarize_arm("control", ctrl_vals),
            "arms": [
                summarize_arm("deletion", arm1_vals),
                summarize_arm("duplication", arm2_vals),
            ],
        }
        res = evaluate_locus(locus, variance_mode=mode)
        assert res["omnibus"] is not None
        sum_c = res["pairwise"][0]["sum_contrast"]
        diff_c = res["pairwise"][0]["difference_contrast"]
        omni = res["omnibus"]

        sum_ratio_acc += sum_c["variance_ratio_exact_over_naive"]
        diff_ratio_acc += diff_c["variance_ratio_exact_over_naive"]

        if sum_c["p_wald_exact"] < clean_alpha:
            sum_exact_wald_rej += 1
        if sum_c["p_t_exact"] < clean_alpha:
            sum_exact_t_rej += 1
        if sum_c["p_wald_naive"] < clean_alpha:
            sum_naive_wald_rej += 1

        if diff_c["p_wald_exact"] < clean_alpha:
            diff_exact_wald_rej += 1
        if diff_c["p_t_exact"] < clean_alpha:
            diff_exact_t_rej += 1
        if diff_c["p_wald_naive"] < clean_alpha:
            diff_naive_wald_rej += 1

        if omni["p_wald_chi2_exact"] < clean_alpha:
            omni_exact_wald_rej += 1
        p_f = omni["p_hotelling_f_exact"]
        if p_f is not None and p_f < clean_alpha:
            omni_exact_f_rej += 1
        if omni["p_wald_chi2_naive"] < clean_alpha:
            omni_naive_wald_rej += 1

    omnibus_f_status: OmnibusFStatus = (
        "pooled_exact_f" if mode == "pooled" else "welch_omnibus_held"
    )
    return {
        "regime": clean_regime,
        "variance_mode": mode,
        "replicates": reps,
        "alpha": clean_alpha,
        "n_control": n0,
        "n_arms": [n1, n2],
        "true_deltas": [d1, d2],
        "theoretical_sum_var_ratio": theo_sum_ratio,
        "theoretical_diff_var_ratio": theo_diff_ratio,
        "mean_observed_sum_var_ratio": sum_ratio_acc / reps,
        "mean_observed_diff_var_ratio": diff_ratio_acc / reps,
        "sum_exact_wald_rejection_rate": sum_exact_wald_rej / reps,
        "sum_exact_t_rejection_rate": sum_exact_t_rej / reps,
        "sum_naive_wald_rejection_rate": sum_naive_wald_rej / reps,
        "diff_exact_wald_rejection_rate": diff_exact_wald_rej / reps,
        "diff_exact_t_rejection_rate": diff_exact_t_rej / reps,
        "diff_naive_wald_rejection_rate": diff_naive_wald_rej / reps,
        "omnibus_f_status": omnibus_f_status,
        "omnibus_exact_wald_rejection_rate": omni_exact_wald_rej / reps,
        "omnibus_exact_f_rejection_rate": (omni_exact_f_rej / reps if mode == "pooled" else None),
        "omnibus_naive_wald_rejection_rate": omni_naive_wald_rej / reps,
    }


def _build_synthetic_reciprocal_panel(seed: int) -> list[LocusDesignInput]:
    """Build deterministic 60-locus GSE66552-like deletion/duplication panel with missingness."""
    rng = random.Random(seed + 101)
    panel: list[LocusDesignInput] = []
    n0, n_del, n_dup = 20, 24, 24
    sd = 0.15

    specs: list[tuple[str, float, float, bool]] = []
    for idx in range(1, 16):
        amp = 0.55 + 0.02 * (idx % 5)
        sign = 1.0 if idx % 2 == 0 else -1.0
        specs.append((f"chr7_mirror_{idx:02d}", sign * amp, -sign * amp, False))
    for idx in range(1, 11):
        specs.append((f"chr7_asym_{idx:02d}", 0.90, -0.30, False))
    for idx in range(1, 11):
        specs.append((f"chr7_same_{idx:02d}", 0.65, 0.65, False))
    for idx in range(1, 21):
        specs.append((f"chr7_null_{idx:02d}", 0.0, 0.0, False))
    for idx in range(1, 6):
        specs.append((f"chr7_missing_{idx:02d}", 0.0, 0.0, True))

    for locus_id, d_del, d_dup, is_missing in specs:
        if is_missing:
            panel.append(
                {
                    "locus_id": locus_id,
                    "control_pool_id": "SYN_GSE66552_CTRL",
                    "missing": True,
                    "control": None,
                    "arms": [],
                }
            )
            continue
        ctrl_vals = [rng.gauss(0.0, sd) for _ in range(n0)]
        del_vals = [rng.gauss(d_del, sd) for _ in range(n_del)]
        dup_vals = [rng.gauss(d_dup, sd) for _ in range(n_dup)]
        panel.append(
            {
                "locus_id": locus_id,
                "control_pool_id": "SYN_GSE66552_CTRL",
                "missing": False,
                "control": summarize_arm("shared_control", ctrl_vals),
                "arms": [
                    summarize_arm("7q11_deletion", del_vals),
                    summarize_arm("7q11_duplication", dup_vals),
                ],
            }
        )
    return panel


def _build_synthetic_three_arm_panel(seed: int) -> list[LocusDesignInput]:
    """Build deterministic 12-locus 3-arm shared-control panel (including 2 missing loci)."""
    rng = random.Random(seed + 202)
    panel: list[LocusDesignInput] = []
    n0, n1, n2, n3 = 16, 18, 18, 18
    sd = 0.30
    triples: list[tuple[str, tuple[float, float, float] | None]] = [
        ("chr1_arm3_mirror_01", (0.80, -0.80, 0.0)),
        ("chr1_arm3_mirror_02", (-0.75, 0.75, 0.0)),
        ("chr1_arm3_shared_01", (0.70, 0.68, 0.72)),
        ("chr1_arm3_shared_02", (-0.65, -0.62, -0.68)),
        ("chr1_arm3_div_01", (0.85, 0.10, -0.40)),
        ("chr1_arm3_div_02", (-0.20, 0.75, -0.60)),
        ("chr1_arm3_null_01", (0.0, 0.0, 0.0)),
        ("chr1_arm3_null_02", (0.0, 0.0, 0.0)),
        ("chr1_arm3_null_03", (0.0, 0.0, 0.0)),
        ("chr1_arm3_null_04", (0.0, 0.0, 0.0)),
        ("chr1_arm3_missing_01", None),
        ("chr1_arm3_missing_02", None),
    ]
    for locus_id, effects in triples:
        if effects is None:
            panel.append(
                {
                    "locus_id": locus_id,
                    "control_pool_id": "SYN_MULTI_CTRL",
                    "missing": True,
                    "control": None,
                    "arms": [],
                }
            )
            continue
        ctrl_vals = [rng.gauss(0.0, sd) for _ in range(n0)]
        a1 = [rng.gauss(effects[0], sd) for _ in range(n1)]
        a2 = [rng.gauss(effects[1], sd) for _ in range(n2)]
        a3 = [rng.gauss(effects[2], sd) for _ in range(n3)]
        panel.append(
            {
                "locus_id": locus_id,
                "control_pool_id": "SYN_MULTI_CTRL",
                "missing": False,
                "control": summarize_arm("shared_control", ctrl_vals),
                "arms": [
                    summarize_arm("arm_del", a1),
                    summarize_arm("arm_dup", a2),
                    summarize_arm("arm_ref", a3),
                ],
            }
        )
    return panel


def run_qualification_suite(
    *,
    seed: int = CALIBRATION_SEED,
    replicates: int = 2000,
    base_commit: str | None = None,
) -> QualificationReceipt:
    """Execute deterministic T03 shared-control calibration and panel qualification suite."""
    null_welch = simulate_calibration_regime(
        regime="global_null_shared_control",
        seed=seed,
        replicates=replicates,
        n_control=8,
        n_arms=[20, 20],
        true_deltas=[0.0, 0.0],
        variance_mode="welch",
    )
    null_pooled = simulate_calibration_regime(
        regime="global_null_shared_control",
        seed=seed,
        replicates=replicates,
        n_control=8,
        n_arms=[20, 20],
        true_deltas=[0.0, 0.0],
        variance_mode="pooled",
    )
    mirror_null_welch = simulate_calibration_regime(
        regime="mirror_symmetry_null_shared_control",
        seed=seed + 17,
        replicates=replicates,
        n_control=8,
        n_arms=[20, 20],
        true_deltas=[1.0, -1.0],
        variance_mode="welch",
    )

    reciprocal_input = _build_synthetic_reciprocal_panel(seed)
    reciprocal_panel = evaluate_locus_panel(
        reciprocal_input,
        variance_mode="welch",
        alpha=DEFAULT_ALPHA,
        symmetry_margin=DEFAULT_SYMMETRY_MARGIN,
    )

    three_arm_input = _build_synthetic_three_arm_panel(seed)
    custom_3arm: list[tuple[str, list[float]]] = [
        ("arm1_vs_avg_other", [1.0, -0.5, -0.5]),
        ("mean_three_arms", [1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0]),
    ]
    three_arm_welch = evaluate_locus_panel(
        three_arm_input,
        variance_mode="welch",
        alpha=DEFAULT_ALPHA,
        custom_contrasts=custom_3arm,
    )
    three_arm_pooled = evaluate_locus_panel(
        three_arm_input,
        variance_mode="pooled",
        alpha=DEFAULT_ALPHA,
        custom_contrasts=custom_3arm,
    )

    digest_payload = {
        "seed": seed,
        "replicates": replicates,
        "reciprocal_input": reciprocal_input,
        "three_arm_input": three_arm_input,
    }
    input_digest = hashlib.sha256(
        json.dumps(digest_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()

    pooled_omni_f_rate = null_pooled["omnibus_exact_f_rejection_rate"]
    assert pooled_omni_f_rate is not None

    checks: list[QualificationCheck] = [
        {
            "name": "null_sum_exact_t_calibrated",
            "passed": 0.035 <= null_welch["sum_exact_t_rejection_rate"] <= 0.065,
            "detail": (
                f"welch sum exact-t rejection={null_welch['sum_exact_t_rejection_rate']:.4f}"
            ),
        },
        {
            "name": "null_sum_naive_inflated",
            "passed": null_welch["sum_naive_wald_rejection_rate"] >= 0.11,
            "detail": (
                f"welch sum naive-wald rejection={null_welch['sum_naive_wald_rejection_rate']:.4f}"
            ),
        },
        {
            "name": "null_diff_exact_t_calibrated",
            "passed": 0.035 <= null_welch["diff_exact_t_rejection_rate"] <= 0.065,
            "detail": (
                f"welch diff exact-t rejection={null_welch['diff_exact_t_rejection_rate']:.4f}"
            ),
        },
        {
            "name": "null_diff_naive_overconservative",
            "passed": null_welch["diff_naive_wald_rejection_rate"] <= 0.01,
            "detail": (
                "welch diff naive-wald rejection="
                f"{null_welch['diff_naive_wald_rejection_rate']:.4f}"
            ),
        },
        {
            "name": "null_omnibus_pooled_exact_f_calibrated",
            "passed": 0.035 <= pooled_omni_f_rate <= 0.065,
            "detail": f"pooled omnibus exact-F rejection={pooled_omni_f_rate:.4f}",
        },
        {
            "name": "null_omnibus_naive_inflated",
            "passed": (
                null_pooled["omnibus_naive_wald_rejection_rate"] > pooled_omni_f_rate + 0.02
            ),
            "detail": (
                f"pooled omnibus naive={null_pooled['omnibus_naive_wald_rejection_rate']:.4f} "
                f"vs exact-F={pooled_omni_f_rate:.4f}"
            ),
        },
        {
            "name": "welch_omnibus_finite_df_held",
            "passed": (
                null_welch["omnibus_f_status"] == "welch_omnibus_held"
                and null_welch["omnibus_exact_f_rejection_rate"] is None
                and mirror_null_welch["omnibus_f_status"] == "welch_omnibus_held"
                and mirror_null_welch["omnibus_exact_f_rejection_rate"] is None
                and reciprocal_panel["omnibus_f_status"] == "welch_omnibus_held"
                and reciprocal_panel["bh_omnibus"] is None
                and three_arm_welch["omnibus_f_status"] == "welch_omnibus_held"
                and three_arm_welch["bh_omnibus"] is None
                and three_arm_pooled["omnibus_f_status"] == "pooled_exact_f"
                and three_arm_pooled["bh_omnibus"] is not None
            ),
            "detail": (
                f"welch_status={null_welch['omnibus_f_status']}, "
                f"pooled_status={null_pooled['omnibus_f_status']}"
            ),
        },
        {
            "name": "mirror_null_exact_vs_naive_separation",
            "passed": (
                0.035 <= mirror_null_welch["sum_exact_t_rejection_rate"] <= 0.065
                and mirror_null_welch["sum_naive_wald_rejection_rate"] >= 0.11
            ),
            "detail": (
                f"mirror-null sum exact-t={mirror_null_welch['sum_exact_t_rejection_rate']:.4f}, "
                f"naive={mirror_null_welch['sum_naive_wald_rejection_rate']:.4f}"
            ),
        },
        {
            "name": "reciprocal_panel_denominators_and_mirror_recovery",
            "passed": (
                reciprocal_panel["family_size"] == 60
                and reciprocal_panel["tested_count"] == 55
                and reciprocal_panel["missing_count"] == 5
                and reciprocal_panel["classification_counts"]["mirror_dosage_symmetric"] >= 12
                and reciprocal_panel["classification_counts"]["mirror_dosage_asymmetric"] >= 8
                and reciprocal_panel["classification_counts"]["same_direction_concordant"] >= 8
            ),
            "detail": f"counts={reciprocal_panel['classification_counts']}",
        },
        {
            "name": "three_arm_panel_denominators_preserved",
            "passed": (
                three_arm_welch["family_size"] == 12
                and three_arm_welch["tested_count"] == 10
                and three_arm_welch["missing_count"] == 2
                and three_arm_pooled["family_size"] == 12
                and three_arm_pooled["tested_count"] == 10
                and three_arm_pooled["missing_count"] == 2
            ),
            "detail": (
                f"welch_tested={three_arm_welch['tested_count']}/{three_arm_welch['family_size']}, "
                "pooled_tested="
                f"{three_arm_pooled['tested_count']}/{three_arm_pooled['family_size']}"
            ),
        },
    ]

    return {
        "schema_version": 1,
        "work_package": "WP-T03-SHARED-CONTROL-01",
        "scope": "T03.03-T03.04 offline synthetic shared-control joint contrast qualification",
        "base_commit": base_commit,
        "seed": seed,
        "admits_real_cohorts": False,
        "promotes_t03": False,
        "input_digest_sha256": input_digest,
        "all_checks_passed": all(item["passed"] for item in checks),
        "checks": checks,
        "null_calibration_welch": null_welch,
        "null_calibration_pooled": null_pooled,
        "mirror_null_calibration_welch": mirror_null_welch,
        "reciprocal_panel": reciprocal_panel,
        "three_arm_panel_welch": three_arm_welch,
        "three_arm_panel_pooled": three_arm_pooled,
    }


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the T03 shared-control contrast qualification harness."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Destination JSON path (refuses overwrite unless --force is set).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting an existing regular file at --output.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=CALIBRATION_SEED,
        help="Deterministic random seed for synthetic calibration regimes.",
    )
    parser.add_argument(
        "--replicates",
        type=int,
        default=2000,
        help="Monte Carlo replicates per calibration regime (>= 10).",
    )
    parser.add_argument(
        "--base-commit",
        type=str,
        default=None,
        help="Optional Git base commit SHA recorded in the qualification receipt.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint writing deterministic shared-control qualification receipts."""
    args = parse_args(argv)
    seed = cast(int, args.seed)
    replicates = cast(int, args.replicates)
    base_commit = cast(str | None, args.base_commit)
    output_path = cast(Path | None, args.output)
    force = cast(bool, args.force)

    receipt = run_qualification_suite(
        seed=seed,
        replicates=replicates,
        base_commit=base_commit,
    )
    rendered = json.dumps(receipt, indent=2) + "\n"
    if output_path is not None:
        if output_path.is_symlink() or (output_path.exists() and not force):
            raise FileExistsError(f"Refusing to overwrite existing output: {output_path}")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered, encoding="utf-8")
        print(
            json.dumps(
                {
                    "output": str(output_path),
                    "all_checks_passed": receipt["all_checks_passed"],
                    "admits_real_cohorts": receipt["admits_real_cohorts"],
                    "promotes_t03": receipt["promotes_t03"],
                }
            )
        )
    else:
        print(rendered, end="")
    return 0 if receipt["all_checks_passed"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
