#!/usr/bin/env python3
"""Offline T04.04/T04.08 SBC, PPC, and analytic log-posterior gradient audit harness.

Scope: offline synthetic verification of a normal-normal hierarchical model
(mu, eta=log_tau, theta_1..theta_K) with Gaussian hyperpriors, exact log-Jacobian
for tau = exp(eta), 4th-order centered finite-difference gradient verification,
exact pure-stdlib conjugate/1D-grid posterior sampling, simulation-based
calibration (SBC), and posterior predictive checks (PPC). Does not admit real
cohorts or promote T04.results.
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import math
import random
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict

QUALIFICATION_SEED = 20261215
LOG_2PI = math.log(2.0 * math.pi)
LOG_HALF_NORMAL_CONST = 0.5 * math.log(2.0 / math.pi)
MAX_ABS_ETA = 50.0
DEFAULT_FD_STEP = 1e-4
DEFAULT_GRAD_ABS_TOL = 1e-6
DEFAULT_GRAD_REL_TOL = 1e-6
DEFAULT_GRID_SIZE = 201
DEFAULT_ETA_LOW_OFFSET = 10.0
DEFAULT_ETA_HIGH_OFFSET = 3.0
DEFAULT_ETA_EXPAND_STEP = 4.0
DEFAULT_ETA_TAIL_TOL = 1e-4
DEFAULT_ETA_SUPPORT_LOG_DROP = 18.0
DEFAULT_SBC_ALPHA = 0.01
DEFAULT_SBC_KS_MAX = 0.15
DEFAULT_PPC_TAIL_ALPHA = 0.025
DEFAULT_PPC_RATIO_LOW = 0.40
DEFAULT_PPC_RATIO_HIGH = 2.50

GradientStatus = Literal[
    "gradient_verified",
    "held_gradient_mismatch",
]
SBCStatus = Literal[
    "sbc_calibrated",
    "sbc_miscalibrated_flagged",
]
PPCStatus = Literal[
    "ppc_calibrated",
    "ppc_misspecified_flagged",
]
ScenarioStatus = Literal[
    "admitted_offline_qualified",
    "held_negative_control_detected",
]


class HyperpriorSpec(TypedDict):
    """Validated Gaussian hyperprior specification for (mu, tau)."""

    mu_prior_mean: float
    mu_prior_sd: float
    tau_prior_sd: float


class DensityAndGradientResult(TypedDict):
    """Exact log-density decomposition, log-Jacobian, and analytic gradient."""

    tau: float
    log_prior_mu: float
    log_prior_tau: float
    log_jacobian: float
    log_prior_theta: float
    log_likelihood: float
    log_density: float
    grad_mu: float
    grad_eta: float
    grad_theta: list[float]
    grad_vector: list[float]


class GradientPointCheck(TypedDict):
    """Per-point comparison between analytic and finite-difference gradients."""

    point_index: int
    mu: float
    eta: float
    tau: float
    log_density: float
    log_jacobian: float
    max_abs_err: float
    max_rel_err: float
    worst_parameter: str
    passed: bool


class GradientAuditResult(TypedDict):
    """Aggregate analytic-vs-finite-difference gradient verification report."""

    fd_order: Literal[2, 4]
    fd_step: float
    abs_tol: float
    rel_tol: float
    n_points: int
    max_abs_err: float
    max_rel_err: float
    worst_parameter: str
    passed: bool
    status: GradientStatus
    points: list[GradientPointCheck]


class PosteriorDraws(TypedDict):
    """Posterior draws for (mu, eta=log_tau, theta_1..theta_K)."""

    n_draws: int
    k_studies: int
    mu: list[float]
    eta: list[float]
    theta: list[list[float]]


class SBCParameterSummary(TypedDict):
    """Simulation-based calibration uniformity metrics for one scalar parameter."""

    parameter: str
    n_replicates: int
    n_posterior_draws: int
    n_bins: int
    expected_bin_count: float
    rank_histogram: list[int]
    chi2_stat: float
    chi2_df: int
    chi2_p_value: float
    ks_d_stat: float
    ks_p_value: float
    rank_mean: float
    expected_rank_mean: float
    rank_var_ratio: float
    uniformity_passed: bool


class SBCResult(TypedDict):
    """Aggregate simulation-based calibration audit across all model parameters."""

    n_replicates: int
    n_posterior_draws: int
    n_bins: int
    k_studies: int
    alpha: float
    ks_max: float
    min_chi2_p_value: float
    max_ks_d_stat: float
    n_parameters_passed: int
    n_parameters_failed: int
    calibrated: bool
    status: SBCStatus
    parameters: dict[str, SBCParameterSummary]


class PPCResult(TypedDict):
    """Posterior predictive check tail p-values, variance ratios, and coverage."""

    n_draws: int
    k_studies: int
    tail_alpha: float
    ratio_low: float
    ratio_high: float
    observed_mean: float
    rep_mean_avg: float
    tail_p_mean: float
    two_sided_p_mean: float
    observed_var: float
    rep_var_avg: float
    variance_ratio: float
    tail_p_var: float
    two_sided_p_var: float
    observed_chi2_avg: float
    rep_chi2_avg: float
    chi2_ratio: float
    tail_p_chi2: float
    two_sided_p_chi2: float
    observed_max_abs_dev: float
    rep_max_abs_dev_avg: float
    tail_p_max_abs_dev: float
    predictive_95_coverage: float
    calibrated: bool
    status: PPCStatus


class QualificationScenarioReport(TypedDict):
    """One deterministic synthetic scenario in the T04.04/T04.08 suite."""

    scenario: str
    description: str
    expected_status: ScenarioStatus
    observed_status: ScenarioStatus
    gradient_audit: GradientAuditResult
    sbc_audit: SBCResult
    ppc_audit: PPCResult
    expected_checks_passed: bool


class MethodSpec(TypedDict):
    """Frozen offline method specification for WP-T04-SBC-GRADIENT-01."""

    schema_version: int
    work_package_id: str
    tracks: list[str]
    scope: str
    promotes_t04_results: bool
    admits_real_cohorts: bool
    model_parameterization: str
    log_jacobian_formula: str
    hyperprior_family: str
    finite_difference_order: Literal[2, 4]
    finite_difference_step: float
    gradient_abs_tol: float
    gradient_rel_tol: float
    grid_size: int
    sbc_alpha: float
    sbc_ks_max: float
    ppc_tail_alpha: float
    ppc_ratio_bounds: list[float]


class QualificationSuiteReport(TypedDict):
    """Top-level deterministic qualification output JSON."""

    schema_version: int
    work_package_id: str
    tracks: list[str]
    scope: str
    promotes_t04_results: bool
    admits_real_cohorts: bool
    seed: int
    input_sha256: str
    all_checks_passed: bool
    scenarios: list[QualificationScenarioReport]


def _require_finite_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number; got {value!r}")
    out = float(value)
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite; got {value!r}")
    return out


def _require_positive_float(value: object, name: str) -> float:
    out = _require_finite_float(value, name)
    if out <= 0.0:
        raise ValueError(f"{name} must be strictly positive; got {value!r}")
    return out


def _require_positive_int(value: object, name: str, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer; got {value!r}")
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}; got {value!r}")
    return value


def validate_observations(
    effects: Sequence[float],
    ses: Sequence[float],
) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Fail-closed validation for observed study effects and positive standard errors."""
    if len(effects) == 0:
        raise ValueError("effects must be non-empty")
    if len(effects) != len(ses):
        raise ValueError(
            f"effects and ses must have equal length; got {len(effects)} and {len(ses)}"
        )
    clean_y = tuple(_require_finite_float(v, f"effects[{idx}]") for idx, v in enumerate(effects))
    clean_se = tuple(_require_positive_float(v, f"ses[{idx}]") for idx, v in enumerate(ses))
    return clean_y, clean_se


def validate_hyperpriors(hyperpriors: Mapping[str, object]) -> HyperpriorSpec:
    """Fail-closed validation for Gaussian hyperpriors on mu and half-normal tau."""
    required = ("mu_prior_mean", "mu_prior_sd", "tau_prior_sd")
    missing = [key for key in required if key not in hyperpriors]
    if missing:
        raise ValueError(f"hyperpriors missing required keys: {', '.join(missing)}")
    return {
        "mu_prior_mean": _require_finite_float(hyperpriors["mu_prior_mean"], "mu_prior_mean"),
        "mu_prior_sd": _require_positive_float(hyperpriors["mu_prior_sd"], "mu_prior_sd"),
        "tau_prior_sd": _require_positive_float(hyperpriors["tau_prior_sd"], "tau_prior_sd"),
    }


def log_jacobian_log_tau(eta: float) -> float:
    """Return log |d(tau)/d(eta)| = eta for tau = exp(eta) with overflow bounds."""
    clean_eta = _require_finite_float(eta, "eta")
    if abs(clean_eta) > MAX_ABS_ETA:
        raise ValueError(f"eta={clean_eta!r} exceeds safe bound |eta| <= {MAX_ABS_ETA}")
    return clean_eta


def normal_normal_log_density_and_grad(
    mu: float,
    eta: float,
    theta: Sequence[float],
    effects: Sequence[float],
    ses: Sequence[float],
    hyperpriors: Mapping[str, object],
    *,
    include_jacobian: bool = True,
) -> DensityAndGradientResult:
    """Evaluate exact joint log-density, log-Jacobian, and analytic gradient.

    Model:
        mu ~ Normal(mu_prior_mean, mu_prior_sd^2)
        tau ~ HalfNormal(0, tau_prior_sd^2), parameterized via tau = exp(eta)
        theta_i | mu, tau ~ Normal(mu, tau^2)   for i = 1..K
        y_i | theta_i ~ Normal(theta_i, se_i^2) for i = 1..K

    Under the unconstrained transform tau = exp(eta), the change-of-variables
    log-Jacobian is log |d(tau)/d(eta)| = eta, contributing +1 to d(log_p)/d(eta).
    """
    clean_mu = _require_finite_float(mu, "mu")
    clean_eta = log_jacobian_log_tau(eta)
    y_vals, se_vals = validate_observations(effects, ses)
    priors = validate_hyperpriors(hyperpriors)
    if len(theta) != len(y_vals):
        raise ValueError(f"theta length {len(theta)} must match observations length {len(y_vals)}")
    theta_vals = tuple(_require_finite_float(v, f"theta[{idx}]") for idx, v in enumerate(theta))

    m_mu = priors["mu_prior_mean"]
    s_mu = priors["mu_prior_sd"]
    s_tau = priors["tau_prior_sd"]
    s_mu_sq = s_mu * s_mu
    s_tau_sq = s_tau * s_tau

    tau = math.exp(clean_eta)
    tau_sq = tau * tau
    k = len(y_vals)

    log_prior_mu = -0.5 * LOG_2PI - math.log(s_mu) - 0.5 * ((clean_mu - m_mu) ** 2) / s_mu_sq
    log_prior_tau = LOG_HALF_NORMAL_CONST - math.log(s_tau) - 0.5 * tau_sq / s_tau_sq
    log_jac = clean_eta if include_jacobian else 0.0

    sum_diff_theta_mu = 0.0
    sum_sq_theta_mu = 0.0
    log_prior_theta = 0.0
    log_likelihood = 0.0
    grad_theta: list[float] = []

    for y_i, se_i, th_i in zip(y_vals, se_vals, theta_vals, strict=True):
        diff_th = th_i - clean_mu
        sq_th = diff_th * diff_th
        sum_diff_theta_mu += diff_th
        sum_sq_theta_mu += sq_th
        log_prior_theta += -0.5 * LOG_2PI - clean_eta - 0.5 * sq_th / tau_sq

        se_sq = se_i * se_i
        diff_y = y_i - th_i
        log_likelihood += -0.5 * LOG_2PI - math.log(se_i) - 0.5 * (diff_y * diff_y) / se_sq
        grad_theta.append(-diff_th / tau_sq + diff_y / se_sq)

    log_density = log_prior_mu + log_prior_tau + log_jac + log_prior_theta + log_likelihood
    grad_mu = -(clean_mu - m_mu) / s_mu_sq + sum_diff_theta_mu / tau_sq
    jac_grad = 1.0 if include_jacobian else 0.0
    grad_eta = jac_grad - tau_sq / s_tau_sq - float(k) + sum_sq_theta_mu / tau_sq

    return {
        "tau": tau,
        "log_prior_mu": log_prior_mu,
        "log_prior_tau": log_prior_tau,
        "log_jacobian": log_jac,
        "log_prior_theta": log_prior_theta,
        "log_likelihood": log_likelihood,
        "log_density": log_density,
        "grad_mu": grad_mu,
        "grad_eta": grad_eta,
        "grad_theta": grad_theta,
        "grad_vector": [grad_mu, grad_eta, *grad_theta],
    }


def finite_difference_gradient(
    log_density_fn: Callable[[Sequence[float]], float],
    params: Sequence[float],
    *,
    step: float = DEFAULT_FD_STEP,
    order: Literal[2, 4] = 4,
) -> list[float]:
    """Compute centered 2nd-order or 4th-order finite-difference gradients."""
    clean_step = _require_positive_float(step, "step")
    if order not in (2, 4):
        raise ValueError(f"order must be 2 or 4; got {order!r}")
    if len(params) == 0:
        raise ValueError("params must be non-empty")
    base = [_require_finite_float(v, f"params[{idx}]") for idx, v in enumerate(params)]
    grad: list[float] = []
    for idx, val in enumerate(base):
        h = clean_step * max(1.0, abs(val))
        plus1 = list(base)
        plus1[idx] = val + h
        minus1 = list(base)
        minus1[idx] = val - h
        f_p1 = _require_finite_float(log_density_fn(plus1), f"f(x+h)[{idx}]")
        f_m1 = _require_finite_float(log_density_fn(minus1), f"f(x-h)[{idx}]")
        if order == 2:
            derivative = (f_p1 - f_m1) / (2.0 * h)
        else:
            plus2 = list(base)
            plus2[idx] = val + 2.0 * h
            minus2 = list(base)
            minus2[idx] = val - 2.0 * h
            f_p2 = _require_finite_float(log_density_fn(plus2), f"f(x+2h)[{idx}]")
            f_m2 = _require_finite_float(log_density_fn(minus2), f"f(x-2h)[{idx}]")
            derivative = (-f_p2 + 8.0 * f_p1 - 8.0 * f_m1 + f_m2) / (12.0 * h)
        grad.append(derivative)
    return grad


def verify_analytic_gradients(
    effects: Sequence[float],
    ses: Sequence[float],
    hyperpriors: Mapping[str, object],
    test_points: Sequence[Sequence[float]],
    *,
    step: float = DEFAULT_FD_STEP,
    order: Literal[2, 4] = 4,
    abs_tol: float = DEFAULT_GRAD_ABS_TOL,
    rel_tol: float = DEFAULT_GRAD_REL_TOL,
    candidate_grad_fn: Callable[[Sequence[float]], Sequence[float]] | None = None,
) -> GradientAuditResult:
    """Verify analytic gradients against centered finite differences across test points."""
    y_vals, se_vals = validate_observations(effects, ses)
    priors = validate_hyperpriors(hyperpriors)
    clean_abs_tol = _require_positive_float(abs_tol, "abs_tol")
    clean_rel_tol = _require_positive_float(rel_tol, "rel_tol")
    if len(test_points) == 0:
        raise ValueError("test_points must be non-empty")
    k = len(y_vals)
    expected_dim = k + 2
    param_names = ["mu", "eta", *(f"theta_{i}" for i in range(k))]

    def log_density_only(vec: Sequence[float]) -> float:
        return normal_normal_log_density_and_grad(
            vec[0], vec[1], vec[2:], y_vals, se_vals, priors, include_jacobian=True
        )["log_density"]

    point_checks: list[GradientPointCheck] = []
    global_max_abs = 0.0
    global_max_rel = 0.0
    global_worst_param = param_names[0]
    all_passed = True

    for p_idx, raw_point in enumerate(test_points):
        if len(raw_point) != expected_dim:
            raise ValueError(
                f"test_points[{p_idx}] length {len(raw_point)} != expected {expected_dim}"
            )
        point = [
            _require_finite_float(v, f"test_points[{p_idx}][{j}]") for j, v in enumerate(raw_point)
        ]
        exact = normal_normal_log_density_and_grad(
            point[0], point[1], point[2:], y_vals, se_vals, priors, include_jacobian=True
        )
        analytic = (
            exact["grad_vector"]
            if candidate_grad_fn is None
            else [
                _require_finite_float(v, f"candidate_grad[{p_idx}][{j}]")
                for j, v in enumerate(candidate_grad_fn(point))
            ]
        )
        if len(analytic) != expected_dim:
            raise ValueError(
                f"candidate gradient length {len(analytic)} != expected {expected_dim}"
            )
        numeric = finite_difference_gradient(log_density_only, point, step=step, order=order)

        point_max_abs = 0.0
        point_max_rel = 0.0
        point_worst = param_names[0]
        for name, g_ana, g_num in zip(param_names, analytic, numeric, strict=True):
            abs_err = abs(g_ana - g_num)
            denom = max(1.0, abs(g_ana), abs(g_num))
            rel_err = abs_err / denom
            if abs_err > point_max_abs:
                point_max_abs = abs_err
                point_worst = name
            if rel_err > point_max_rel:
                point_max_rel = rel_err

        point_ok = point_max_abs <= clean_abs_tol and point_max_rel <= clean_rel_tol
        if not point_ok:
            all_passed = False
        if point_max_abs > global_max_abs:
            global_max_abs = point_max_abs
            global_worst_param = point_worst
        if point_max_rel > global_max_rel:
            global_max_rel = point_max_rel

        point_checks.append(
            {
                "point_index": p_idx,
                "mu": point[0],
                "eta": point[1],
                "tau": exact["tau"],
                "log_density": exact["log_density"],
                "log_jacobian": exact["log_jacobian"],
                "max_abs_err": point_max_abs,
                "max_rel_err": point_max_rel,
                "worst_parameter": point_worst,
                "passed": point_ok,
            }
        )

    status: GradientStatus = "gradient_verified" if all_passed else "held_gradient_mismatch"
    return {
        "fd_order": order,
        "fd_step": _require_positive_float(step, "step"),
        "abs_tol": clean_abs_tol,
        "rel_tol": clean_rel_tol,
        "n_points": len(point_checks),
        "max_abs_err": global_max_abs,
        "max_rel_err": global_max_rel,
        "worst_parameter": global_worst_param,
        "passed": all_passed,
        "status": status,
        "points": point_checks,
    }


def _conjugate_mu_core(
    tau_sq: float,
    y_vals: tuple[float, ...],
    se_sq_vals: tuple[float, ...],
    m_mu: float,
    p_mu: float,
) -> tuple[float, float]:
    prec_sum = p_mu
    weighted_sum = p_mu * m_mu
    for y_i, se_sq in zip(y_vals, se_sq_vals, strict=True):
        w_i = 1.0 / (se_sq + tau_sq)
        prec_sum += w_i
        weighted_sum += w_i * y_i
    post_var = 1.0 / prec_sum
    return post_var * weighted_sum, post_var


def _log_marginal_density_tau_sq(
    tau_sq: float,
    y_vals: tuple[float, ...],
    se_sq_vals: tuple[float, ...],
    m_mu: float,
    p_mu: float,
    log_p_mu: float,
    s_tau_sq: float,
    log_s_tau: float,
) -> float:
    mu_post_mean, mu_post_var = _conjugate_mu_core(tau_sq, y_vals, se_sq_vals, m_mu, p_mu)
    log_det_v = 0.0
    quad_term = p_mu * ((mu_post_mean - m_mu) ** 2)
    for y_i, se_sq in zip(y_vals, se_sq_vals, strict=True):
        v_i = se_sq + tau_sq
        log_det_v += math.log(v_i)
        quad_term += ((y_i - mu_post_mean) ** 2) / v_i
    log_marginal_likelihood = (
        -0.5 * float(len(y_vals)) * LOG_2PI
        - 0.5 * log_det_v
        + 0.5 * log_p_mu
        + 0.5 * math.log(mu_post_var)
        - 0.5 * quad_term
    )
    prior_quad = (
        0.0 if tau_sq == 0.0 else (math.inf if s_tau_sq == 0.0 else 0.5 * tau_sq / s_tau_sq)
    )
    log_prior_tau = LOG_HALF_NORMAL_CONST - log_s_tau - prior_quad
    return log_prior_tau + log_marginal_likelihood


def _marginal_log_posterior_eta_core(
    eta: float,
    y_vals: tuple[float, ...],
    se_sq_vals: tuple[float, ...],
    m_mu: float,
    p_mu: float,
    log_p_mu: float,
    s_tau_sq: float,
    log_s_tau: float,
    include_jacobian: bool,
) -> float:
    tau = math.exp(eta)
    log_base = _log_marginal_density_tau_sq(
        tau * tau,
        y_vals,
        se_sq_vals,
        m_mu,
        p_mu,
        log_p_mu,
        s_tau_sq,
        log_s_tau,
    )
    return log_base + (eta if include_jacobian else 0.0)


def _eval_eta_grid(
    eta_low: float,
    eta_high: float,
    n_grid: int,
    y_vals: tuple[float, ...],
    se_sq_vals: tuple[float, ...],
    m_mu: float,
    p_mu: float,
    log_p_mu: float,
    s_tau_sq: float,
    log_s_tau: float,
    include_jacobian: bool,
) -> tuple[float, list[float], list[float], float, list[float], float]:
    delta = (eta_high - eta_low) / float(n_grid - 1)
    grid = [eta_low + float(idx) * delta for idx in range(n_grid)]
    log_weights = [
        _marginal_log_posterior_eta_core(
            eta_g,
            y_vals,
            se_sq_vals,
            m_mu,
            p_mu,
            log_p_mu,
            s_tau_sq,
            log_s_tau,
            include_jacobian,
        )
        for eta_g in grid
    ]
    max_lw = max(log_weights)
    if not math.isfinite(max_lw):
        raise ValueError(
            f"marginal log-posterior is non-finite across eta grid [{eta_low:.2f}, {eta_high:.2f}]"
        )
    raw_weights = [math.exp(lw - max_lw) for lw in log_weights]
    # Trapezoidal endpoint weighting on the uniform eta grid.
    raw_weights[0] *= 0.5
    raw_weights[-1] *= 0.5
    total_weight = sum(raw_weights)
    return delta, grid, log_weights, max_lw, raw_weights, total_weight


def _estimate_eta_tail_masses(
    delta: float,
    grid: list[float],
    log_weights: list[float],
    max_lw: float,
    total_weight: float,
    log_tau_zero: float,
) -> tuple[float, float]:
    """Estimate uncaptured posterior tail mass fractions outside [grid[0], grid[-1]]."""
    integral = delta * total_weight
    log_norm = max_lw + math.log(integral)

    left_slope = (log_weights[1] - log_weights[0]) / delta
    left_density = math.exp(log_weights[0] - max_lw)
    if left_slope > 0.0:
        left_local = (left_density / left_slope) / integral
    else:
        left_local = math.inf if left_density > 0.0 else 0.0
    log_left_asymp = (log_tau_zero + grid[0]) - log_norm
    left_asymp = math.inf if log_left_asymp > 700.0 else math.exp(log_left_asymp)
    left_tail = max(left_local, left_asymp)

    right_slope = (log_weights[-1] - log_weights[-2]) / delta
    right_density = math.exp(log_weights[-1] - max_lw)
    if right_slope < 0.0:
        right_tail = (right_density / (-right_slope)) / integral
    else:
        right_tail = math.inf if right_density > 0.0 else 0.0

    return left_tail, right_tail


def _resolve_eta_grid(
    n_grid: int,
    y_vals: tuple[float, ...],
    se_sq_vals: tuple[float, ...],
    m_mu: float,
    p_mu: float,
    log_p_mu: float,
    s_tau_sq: float,
    log_s_tau: float,
    include_jacobian: bool,
) -> tuple[float, float, float, list[float], list[float], float]:
    """Build an adaptive eta grid capturing posterior tail mass or fail closed."""
    eta_low = max(-MAX_ABS_ETA, min(log_s_tau - DEFAULT_ETA_LOW_OFFSET, MAX_ABS_ETA - 1.0))
    eta_high = min(MAX_ABS_ETA, max(log_s_tau + DEFAULT_ETA_HIGH_OFFSET, -MAX_ABS_ETA + 1.0))

    if not include_jacobian:
        # Omitting the log-Jacobian makes p(eta | y) improper as eta -> -inf; keep
        # the fixed prior-relative window for the controlled negative-control test.
        delta, grid, _lw, _max_lw, raw_weights, total_weight = _eval_eta_grid(
            eta_low,
            eta_high,
            n_grid,
            y_vals,
            se_sq_vals,
            m_mu,
            p_mu,
            log_p_mu,
            s_tau_sq,
            log_s_tau,
            False,
        )
        return eta_low, eta_high, delta, grid, raw_weights, total_weight

    log_tau_zero = _log_marginal_density_tau_sq(
        0.0, y_vals, se_sq_vals, m_mu, p_mu, log_p_mu, s_tau_sq, log_s_tau
    )
    expanded = False
    while True:
        delta, grid, log_weights, max_lw, raw_weights, total_weight = _eval_eta_grid(
            eta_low,
            eta_high,
            n_grid,
            y_vals,
            se_sq_vals,
            m_mu,
            p_mu,
            log_p_mu,
            s_tau_sq,
            log_s_tau,
            True,
        )
        left_tail, right_tail = _estimate_eta_tail_masses(
            delta, grid, log_weights, max_lw, total_weight, log_tau_zero
        )
        need_left = left_tail > DEFAULT_ETA_TAIL_TOL
        need_right = right_tail > DEFAULT_ETA_TAIL_TOL
        if not need_left and not need_right:
            break

        next_low = max(-MAX_ABS_ETA, eta_low - DEFAULT_ETA_EXPAND_STEP) if need_left else eta_low
        next_high = min(MAX_ABS_ETA, eta_high + DEFAULT_ETA_EXPAND_STEP) if need_right else eta_high
        if next_low == eta_low and next_high == eta_high:
            raise ValueError(
                f"eta grid [{eta_low:.2f}, {eta_high:.2f}] failed to capture posterior tail mass "
                f"(left_tail={left_tail:.3e}, right_tail={right_tail:.3e}, "
                f"tol={DEFAULT_ETA_TAIL_TOL:.3e})"
            )
        eta_low, eta_high = next_low, next_high
        expanded = True

    if expanded:
        active = [
            idx for idx, lw in enumerate(log_weights) if lw >= max_lw - DEFAULT_ETA_SUPPORT_LOG_DROP
        ]
        lo_idx = max(0, active[0] - 1)
        hi_idx = min(n_grid - 1, active[-1] + 1)
        if lo_idx > 0 or hi_idx < n_grid - 1:
            cand_low = grid[lo_idx]
            cand_high = grid[hi_idx]
            c_delta, c_grid, c_lw, c_max, c_rw, c_tot = _eval_eta_grid(
                cand_low,
                cand_high,
                n_grid,
                y_vals,
                se_sq_vals,
                m_mu,
                p_mu,
                log_p_mu,
                s_tau_sq,
                log_s_tau,
                True,
            )
            c_lt, c_rt = _estimate_eta_tail_masses(
                c_delta, c_grid, c_lw, c_max, c_tot, log_tau_zero
            )
            if c_lt <= DEFAULT_ETA_TAIL_TOL and c_rt <= DEFAULT_ETA_TAIL_TOL:
                eta_low, eta_high = cand_low, cand_high
                delta, grid, raw_weights, total_weight = c_delta, c_grid, c_rw, c_tot

    return eta_low, eta_high, delta, grid, raw_weights, total_weight


def _sample_theta_core(
    mu: float,
    tau_sq: float,
    y_vals: tuple[float, ...],
    se_sq_vals: tuple[float, ...],
    rng: random.Random,
    sd_scale: float,
    location_bias: float,
) -> list[float]:
    draws: list[float] = []
    for y_i, se_sq in zip(y_vals, se_sq_vals, strict=True):
        shrinkage = se_sq / (se_sq + tau_sq)
        mean_i = (1.0 - shrinkage) * y_i + shrinkage * mu + location_bias
        sd_i = math.sqrt(max(0.0, (1.0 - shrinkage) * se_sq)) * sd_scale
        draws.append(mean_i + sd_i * rng.gauss(0.0, 1.0))
    return draws


def conjugate_mu_posterior(
    tau: float,
    effects: Sequence[float],
    ses: Sequence[float],
    hyperpriors: Mapping[str, object],
) -> tuple[float, float]:
    """Exact conjugate Gaussian posterior (mean, variance) of (mu | tau, y, se)."""
    clean_tau = _require_finite_float(tau, "tau")
    if clean_tau < 0.0:
        raise ValueError(f"tau must be non-negative; got {tau!r}")
    y_vals, se_vals = validate_observations(effects, ses)
    priors = validate_hyperpriors(hyperpriors)
    se_sq_vals = tuple(se_i * se_i for se_i in se_vals)
    p_mu = 1.0 / (priors["mu_prior_sd"] ** 2)
    return _conjugate_mu_core(
        clean_tau * clean_tau, y_vals, se_sq_vals, priors["mu_prior_mean"], p_mu
    )


def marginal_log_posterior_eta(
    eta: float,
    effects: Sequence[float],
    ses: Sequence[float],
    hyperpriors: Mapping[str, object],
    *,
    include_jacobian: bool = True,
) -> float:
    """Exact marginal log-posterior log p(eta, y) integrating out theta and mu."""
    clean_eta = log_jacobian_log_tau(eta)
    y_vals, se_vals = validate_observations(effects, ses)
    priors = validate_hyperpriors(hyperpriors)
    se_sq_vals = tuple(se_i * se_i for se_i in se_vals)
    s_mu = priors["mu_prior_sd"]
    p_mu = 1.0 / (s_mu * s_mu)
    s_tau = priors["tau_prior_sd"]
    return _marginal_log_posterior_eta_core(
        clean_eta,
        y_vals,
        se_sq_vals,
        priors["mu_prior_mean"],
        p_mu,
        math.log(p_mu),
        s_tau * s_tau,
        math.log(s_tau),
        include_jacobian,
    )


def sample_theta_conditional(
    mu: float,
    tau: float,
    effects: Sequence[float],
    ses: Sequence[float],
    rng: random.Random,
    *,
    sd_scale: float = 1.0,
    location_bias: float = 0.0,
) -> list[float]:
    """Exact conjugate normal-normal sampler for (theta_i | mu, tau, y_i, se_i)."""
    clean_mu = _require_finite_float(mu, "mu")
    clean_tau = _require_finite_float(tau, "tau")
    if clean_tau < 0.0:
        raise ValueError(f"tau must be non-negative; got {tau!r}")
    clean_sd_scale = _require_positive_float(sd_scale, "sd_scale")
    clean_bias = _require_finite_float(location_bias, "location_bias")
    y_vals, se_vals = validate_observations(effects, ses)
    se_sq_vals = tuple(se_i * se_i for se_i in se_vals)
    return _sample_theta_core(
        clean_mu, clean_tau * clean_tau, y_vals, se_sq_vals, rng, clean_sd_scale, clean_bias
    )


def sample_hierarchical_posterior(
    effects: Sequence[float],
    ses: Sequence[float],
    hyperpriors: Mapping[str, object],
    *,
    n_draws: int,
    rng: random.Random,
    grid_size: int = DEFAULT_GRID_SIZE,
    include_jacobian: bool = True,
    fixed_tau: float | None = None,
    sd_scale: float = 1.0,
    location_bias: float = 0.0,
    se_scale: float = 1.0,
) -> PosteriorDraws:
    """Exact pure-stdlib 1D-grid + conjugate sampler for (mu, eta, theta_1..theta_K | y).

    Setting include_jacobian=False, fixed_tau, sd_scale != 1.0, location_bias != 0.0,
    or se_scale != 1.0 produces controlled negative-control misspecifications for
    SBC and PPC separation testing.
    """
    y_vals, se_vals = validate_observations(effects, ses)
    priors = validate_hyperpriors(hyperpriors)
    count = _require_positive_int(n_draws, "n_draws", minimum=1)
    n_grid = _require_positive_int(grid_size, "grid_size", minimum=11)
    clean_sd_scale = _require_positive_float(sd_scale, "sd_scale")
    clean_bias = _require_finite_float(location_bias, "location_bias")
    clean_se_scale = _require_positive_float(se_scale, "se_scale")

    se_sq_vals = tuple((se_i * clean_se_scale) ** 2 for se_i in se_vals)
    m_mu = priors["mu_prior_mean"]
    s_mu = priors["mu_prior_sd"]
    p_mu = 1.0 / (s_mu * s_mu)
    log_p_mu = math.log(p_mu)
    s_tau = priors["tau_prior_sd"]
    s_tau_sq = s_tau * s_tau
    log_s_tau = math.log(s_tau)

    mu_draws: list[float] = []
    eta_draws: list[float] = []
    theta_draws: list[list[float]] = []

    if fixed_tau is not None:
        clean_fixed_tau = _require_positive_float(fixed_tau, "fixed_tau")
        fixed_tau_sq = clean_fixed_tau * clean_fixed_tau
        fixed_eta = math.log(clean_fixed_tau)
        mu_mean, mu_var = _conjugate_mu_core(fixed_tau_sq, y_vals, se_sq_vals, m_mu, p_mu)
        mu_sd = math.sqrt(mu_var) * clean_sd_scale
        for _ in range(count):
            mu_m = mu_mean + clean_bias + mu_sd * rng.gauss(0.0, 1.0)
            th_m = _sample_theta_core(
                mu_m, fixed_tau_sq, y_vals, se_sq_vals, rng, clean_sd_scale, clean_bias
            )
            mu_draws.append(mu_m)
            eta_draws.append(fixed_eta)
            theta_draws.append(th_m)
    else:
        eta_low, eta_high, delta, grid, raw_weights, total_weight = _resolve_eta_grid(
            n_grid,
            y_vals,
            se_sq_vals,
            m_mu,
            p_mu,
            log_p_mu,
            s_tau_sq,
            log_s_tau,
            include_jacobian,
        )
        cdf: list[float] = []
        running = 0.0
        for weight in raw_weights:
            running += weight / total_weight
            cdf.append(running)
        cdf[-1] = 1.0

        half_delta = 0.5 * delta
        for _ in range(count):
            idx = bisect.bisect_left(cdf, rng.random())
            eta_m = max(eta_low, min(eta_high, grid[idx] + rng.uniform(-half_delta, half_delta)))
            tau_m = math.exp(eta_m)
            tau_m_sq = tau_m * tau_m
            mu_mean, mu_var = _conjugate_mu_core(tau_m_sq, y_vals, se_sq_vals, m_mu, p_mu)
            mu_sd = math.sqrt(mu_var) * clean_sd_scale
            mu_m = mu_mean + clean_bias + mu_sd * rng.gauss(0.0, 1.0)
            th_m = _sample_theta_core(
                mu_m, tau_m_sq, y_vals, se_sq_vals, rng, clean_sd_scale, clean_bias
            )
            mu_draws.append(mu_m)
            eta_draws.append(eta_m)
            theta_draws.append(th_m)

    return {
        "n_draws": count,
        "k_studies": len(y_vals),
        "mu": mu_draws,
        "eta": eta_draws,
        "theta": theta_draws,
    }


def regularized_upper_gamma(a: float, x: float) -> float:
    """Compute regularized upper incomplete gamma Q(a, x) = Gamma(a, x) / Gamma(a)."""
    clean_a = _require_positive_float(a, "a")
    clean_x = _require_finite_float(x, "x")
    if clean_x < 0.0:
        raise ValueError(f"x must be non-negative; got {x!r}")
    if clean_x == 0.0:
        return 1.0

    log_gamma_a = math.lgamma(clean_a)
    log_prefactor = -clean_x + clean_a * math.log(clean_x) - log_gamma_a

    if clean_x < clean_a + 1.0:
        ap = clean_a
        term = 1.0 / clean_a
        total = term
        step = 0
        while abs(term) > abs(total) * 1e-15 and step < 500:
            ap += 1.0
            term *= clean_x / ap
            total += term
            step += 1
        p_lower = math.exp(log_prefactor + math.log(total))
        return max(0.0, min(1.0, 1.0 - p_lower))

    fpmin = 1e-300
    b = clean_x + 1.0 - clean_a
    c = 1.0 / fpmin
    d = 1.0 / b
    h = d
    idx = 1
    delta = 0.0
    while abs(delta - 1.0) > 1e-15 and idx <= 500:
        an = -float(idx) * (float(idx) - clean_a)
        b += 2.0
        d_raw = an * d + b
        d = 1.0 / math.copysign(max(abs(d_raw), fpmin), d_raw)
        c_raw = b + an / c
        c = math.copysign(max(abs(c_raw), fpmin), c_raw)
        delta = d * c
        h *= delta
        idx += 1
    log_q = log_prefactor + math.log(h)
    return 0.0 if log_q < -745.0 else max(0.0, min(1.0, math.exp(log_q)))


def chi2_survival(stat: float, df: int) -> float:
    """Compute upper-tail chi-square p-value P(Chi2_df >= stat)."""
    clean_stat = _require_finite_float(stat, "stat")
    if clean_stat < 0.0:
        raise ValueError(f"stat must be non-negative; got {stat!r}")
    clean_df = _require_positive_int(df, "df", minimum=1)
    return regularized_upper_gamma(0.5 * float(clean_df), 0.5 * clean_stat)


def ks_uniform_statistic(unit_values: Sequence[float]) -> tuple[float, float]:
    """Compute one-sample Kolmogorov-Smirnov D-statistic and Stephens p-value on [0, 1]."""
    if len(unit_values) == 0:
        raise ValueError("unit_values must be non-empty")
    clean = sorted(_require_finite_float(v, f"unit_values[{i}]") for i, v in enumerate(unit_values))
    if clean[0] < 0.0 or clean[-1] > 1.0:
        raise ValueError("unit_values must lie in [0.0, 1.0]")
    n = len(clean)
    n_f = float(n)
    d_stat = max(
        max((float(idx + 1) / n_f) - val, val - (float(idx) / n_f)) for idx, val in enumerate(clean)
    )
    root_n = math.sqrt(n_f)
    lam = (root_n + 0.12 + 0.11 / root_n) * d_stat
    p_sum = 0.0
    k = 1
    term = 1.0
    while term >= 1e-15 and k <= 200:
        term = math.exp(-2.0 * float(k * k) * lam * lam)
        p_sum += term if (k % 2 == 1) else -term
        k += 1
    p_val = max(0.0, min(1.0, 2.0 * p_sum))
    return d_stat, p_val


def _summarize_sbc_ranks(
    parameter: str,
    ranks: Sequence[int],
    n_posterior_draws: int,
    n_bins: int,
    alpha: float,
    ks_max: float,
) -> SBCParameterSummary:
    n_rep = len(ranks)
    bin_width = (n_posterior_draws + 1) // n_bins
    histogram = [0] * n_bins
    for rank in ranks:
        histogram[rank // bin_width] += 1

    expected_count = float(n_rep) / float(n_bins)
    chi2_stat = sum(((float(obs) - expected_count) ** 2) / expected_count for obs in histogram)
    chi2_df = n_bins - 1
    chi2_p = chi2_survival(chi2_stat, chi2_df)

    unit_ranks = [(float(rank) + 0.5) / float(n_posterior_draws + 1) for rank in ranks]
    ks_d, ks_p = ks_uniform_statistic(unit_ranks)

    rank_mean = sum(ranks) / float(n_rep)
    expected_mean = 0.5 * float(n_posterior_draws)
    rank_var = sum((float(r) - rank_mean) ** 2 for r in ranks) / float(n_rep)
    expected_var = (float((n_posterior_draws + 1) ** 2) - 1.0) / 12.0
    var_ratio = rank_var / expected_var
    passed = chi2_p >= alpha and ks_d <= ks_max

    return {
        "parameter": parameter,
        "n_replicates": n_rep,
        "n_posterior_draws": n_posterior_draws,
        "n_bins": n_bins,
        "expected_bin_count": expected_count,
        "rank_histogram": histogram,
        "chi2_stat": chi2_stat,
        "chi2_df": chi2_df,
        "chi2_p_value": chi2_p,
        "ks_d_stat": ks_d,
        "ks_p_value": ks_p,
        "rank_mean": rank_mean,
        "expected_rank_mean": expected_mean,
        "rank_var_ratio": var_ratio,
        "uniformity_passed": passed,
    }


def run_sbc(
    ses: Sequence[float],
    hyperpriors: Mapping[str, object],
    *,
    n_replicates: int = 200,
    n_posterior_draws: int = 99,
    n_bins: int = 10,
    seed: int = QUALIFICATION_SEED,
    alpha: float = DEFAULT_SBC_ALPHA,
    ks_max: float = DEFAULT_SBC_KS_MAX,
    grid_size: int = DEFAULT_GRID_SIZE,
    include_jacobian: bool = True,
    fixed_tau: float | None = None,
    sd_scale: float = 1.0,
    location_bias: float = 0.0,
    se_scale: float = 1.0,
) -> SBCResult:
    """Run Simulation-Based Calibration (Talts et al. 2018) across N synthetic draws."""
    if len(ses) == 0:
        raise ValueError("ses must be non-empty")
    se_vals = tuple(_require_positive_float(v, f"ses[{i}]") for i, v in enumerate(ses))
    priors = validate_hyperpriors(hyperpriors)
    n_rep = _require_positive_int(n_replicates, "n_replicates", minimum=10)
    n_draws = _require_positive_int(n_posterior_draws, "n_posterior_draws", minimum=9)
    bins = _require_positive_int(n_bins, "n_bins", minimum=2)
    if (n_draws + 1) % bins != 0:
        raise ValueError(
            f"(n_posterior_draws + 1)={n_draws + 1} must be divisible by n_bins={bins}"
        )
    clean_seed = _require_positive_int(seed, "seed", minimum=0)
    clean_alpha = _require_positive_float(alpha, "alpha")
    clean_ks_max = _require_positive_float(ks_max, "ks_max")

    rng = random.Random(clean_seed)
    k = len(se_vals)
    rank_lists: dict[str, list[int]] = {
        "mu": [],
        "eta": [],
        **{f"theta_{i}": [] for i in range(k)},
    }

    for _ in range(n_rep):
        mu_true = priors["mu_prior_mean"] + priors["mu_prior_sd"] * rng.gauss(0.0, 1.0)
        tau_true = max(1e-12, abs(priors["tau_prior_sd"] * rng.gauss(0.0, 1.0)))
        eta_true = math.log(tau_true)
        theta_true = [mu_true + tau_true * rng.gauss(0.0, 1.0) for _ in range(k)]
        y_sim = [
            th_i + se_i * rng.gauss(0.0, 1.0)
            for th_i, se_i in zip(theta_true, se_vals, strict=True)
        ]

        draws = sample_hierarchical_posterior(
            y_sim,
            se_vals,
            priors,
            n_draws=n_draws,
            rng=rng,
            grid_size=grid_size,
            include_jacobian=include_jacobian,
            fixed_tau=fixed_tau,
            sd_scale=sd_scale,
            location_bias=location_bias,
            se_scale=se_scale,
        )
        rank_lists["mu"].append(sum(1 for v in draws["mu"] if v < mu_true))
        rank_lists["eta"].append(sum(1 for v in draws["eta"] if v < eta_true))
        for i in range(k):
            th_star = theta_true[i]
            rank_lists[f"theta_{i}"].append(sum(1 for row in draws["theta"] if row[i] < th_star))

    param_summaries = {
        name: _summarize_sbc_ranks(name, ranks, n_draws, bins, clean_alpha, clean_ks_max)
        for name, ranks in rank_lists.items()
    }
    min_chi2_p = min(item["chi2_p_value"] for item in param_summaries.values())
    max_ks_d = max(item["ks_d_stat"] for item in param_summaries.values())
    n_passed = sum(1 for item in param_summaries.values() if item["uniformity_passed"])
    n_failed = len(param_summaries) - n_passed
    calibrated = n_failed == 0
    status: SBCStatus = "sbc_calibrated" if calibrated else "sbc_miscalibrated_flagged"

    return {
        "n_replicates": n_rep,
        "n_posterior_draws": n_draws,
        "n_bins": bins,
        "k_studies": k,
        "alpha": clean_alpha,
        "ks_max": clean_ks_max,
        "min_chi2_p_value": min_chi2_p,
        "max_ks_d_stat": max_ks_d,
        "n_parameters_passed": n_passed,
        "n_parameters_failed": n_failed,
        "calibrated": calibrated,
        "status": status,
        "parameters": param_summaries,
    }


def _sample_variance(values: Sequence[float]) -> float:
    mean = sum(values) / float(len(values))
    return sum((v - mean) ** 2 for v in values) / float(len(values) - 1)


def _quantile_linear(sorted_values: Sequence[float], prob: float) -> float:
    pos = prob * float(len(sorted_values) - 1)
    low = math.floor(pos)
    high = math.ceil(pos)
    if low == high:
        return sorted_values[low]
    frac = pos - float(low)
    return sorted_values[low] * (1.0 - frac) + sorted_values[high] * frac


def run_ppc(
    effects: Sequence[float],
    ses: Sequence[float],
    posterior_draws: PosteriorDraws,
    *,
    seed: int = QUALIFICATION_SEED,
    tail_alpha: float = DEFAULT_PPC_TAIL_ALPHA,
    ratio_low: float = DEFAULT_PPC_RATIO_LOW,
    ratio_high: float = DEFAULT_PPC_RATIO_HIGH,
    model_ses: Sequence[float] | None = None,
) -> PPCResult:
    """Run Posterior Predictive Checks for tail p-values, variance ratios, and coverage."""
    y_vals, se_vals = validate_observations(effects, ses)
    if len(y_vals) < 2:
        raise ValueError("PPC requires at least 2 observations to evaluate variance ratios")
    if model_ses is None:
        used_ses = se_vals
    else:
        _, used_ses = validate_observations(y_vals, model_ses)

    theta_draws = posterior_draws["theta"]
    n_draws = len(theta_draws)
    if n_draws < 20:
        raise ValueError(f"PPC requires at least 20 posterior draws; got {n_draws}")
    k = len(y_vals)
    for idx, row in enumerate(theta_draws):
        if len(row) != k:
            raise ValueError(f"posterior_draws['theta'][{idx}] length {len(row)} != {k}")

    clean_seed = _require_positive_int(seed, "seed", minimum=0)
    clean_alpha = _require_positive_float(tail_alpha, "tail_alpha")
    clean_low = _require_positive_float(ratio_low, "ratio_low")
    clean_high = _require_positive_float(ratio_high, "ratio_high")
    if clean_low >= clean_high:
        raise ValueError(f"ratio_low={clean_low} must be < ratio_high={clean_high}")

    rng = random.Random(clean_seed)
    obs_mean = sum(y_vals) / float(k)
    obs_var = _sample_variance(y_vals)
    obs_max_dev = max(abs(y_i - obs_mean) for y_i in y_vals)

    rep_means: list[float] = []
    rep_vars: list[float] = []
    rep_max_devs: list[float] = []
    obs_chi2s: list[float] = []
    rep_chi2s: list[float] = []
    per_study_reps: list[list[float]] = [[] for _ in range(k)]

    for th_row in theta_draws:
        y_rep = [
            th_i + se_i * rng.gauss(0.0, 1.0) for th_i, se_i in zip(th_row, used_ses, strict=True)
        ]
        rep_mean = sum(y_rep) / float(k)
        rep_means.append(rep_mean)
        rep_vars.append(_sample_variance(y_rep))
        rep_max_devs.append(max(abs(v - rep_mean) for v in y_rep))

        obs_chi2 = sum(
            ((y_i - th_i) / se_i) ** 2
            for y_i, th_i, se_i in zip(y_vals, th_row, used_ses, strict=True)
        )
        rep_chi2 = sum(
            ((yr_i - th_i) / se_i) ** 2
            for yr_i, th_i, se_i in zip(y_rep, th_row, used_ses, strict=True)
        )
        obs_chi2s.append(obs_chi2)
        rep_chi2s.append(rep_chi2)
        for i, yr_i in enumerate(y_rep):
            per_study_reps[i].append(yr_i)

    n_f = float(n_draws)
    tail_p_mean = sum(1 for v in rep_means if v >= obs_mean) / n_f
    tail_p_var = sum(1 for v in rep_vars if v >= obs_var) / n_f
    tail_p_max = sum(1 for v in rep_max_devs if v >= obs_max_dev) / n_f
    tail_p_chi2 = sum(1 for r_c, o_c in zip(rep_chi2s, obs_chi2s, strict=True) if r_c >= o_c) / n_f

    two_sided_mean = min(1.0, 2.0 * min(tail_p_mean, 1.0 - tail_p_mean))
    two_sided_var = min(1.0, 2.0 * min(tail_p_var, 1.0 - tail_p_var))
    two_sided_chi2 = min(1.0, 2.0 * min(tail_p_chi2, 1.0 - tail_p_chi2))

    rep_mean_avg = sum(rep_means) / n_f
    rep_var_avg = sum(rep_vars) / n_f
    rep_max_avg = sum(rep_max_devs) / n_f
    obs_chi2_avg = sum(obs_chi2s) / n_f
    rep_chi2_avg = sum(rep_chi2s) / n_f

    variance_ratio = obs_var / rep_var_avg
    chi2_ratio = obs_chi2_avg / rep_chi2_avg

    covered = 0
    for y_i, reps in zip(y_vals, per_study_reps, strict=True):
        ordered = sorted(reps)
        lo = _quantile_linear(ordered, 0.025)
        hi = _quantile_linear(ordered, 0.975)
        if lo <= y_i <= hi:
            covered += 1
    coverage = float(covered) / float(k)

    min_two_sided = 2.0 * clean_alpha
    calibrated = (
        two_sided_mean >= min_two_sided
        and two_sided_var >= min_two_sided
        and two_sided_chi2 >= min_two_sided
        and clean_low <= variance_ratio <= clean_high
        and clean_low <= chi2_ratio <= clean_high
    )
    status: PPCStatus = "ppc_calibrated" if calibrated else "ppc_misspecified_flagged"

    return {
        "n_draws": n_draws,
        "k_studies": k,
        "tail_alpha": clean_alpha,
        "ratio_low": clean_low,
        "ratio_high": clean_high,
        "observed_mean": obs_mean,
        "rep_mean_avg": rep_mean_avg,
        "tail_p_mean": tail_p_mean,
        "two_sided_p_mean": two_sided_mean,
        "observed_var": obs_var,
        "rep_var_avg": rep_var_avg,
        "variance_ratio": variance_ratio,
        "tail_p_var": tail_p_var,
        "two_sided_p_var": two_sided_var,
        "observed_chi2_avg": obs_chi2_avg,
        "rep_chi2_avg": rep_chi2_avg,
        "chi2_ratio": chi2_ratio,
        "tail_p_chi2": tail_p_chi2,
        "two_sided_p_chi2": two_sided_chi2,
        "observed_max_abs_dev": obs_max_dev,
        "rep_max_abs_dev_avg": rep_max_avg,
        "tail_p_max_abs_dev": tail_p_max,
        "predictive_95_coverage": coverage,
        "calibrated": calibrated,
        "status": status,
    }


def build_method_spec() -> MethodSpec:
    """Return frozen T04.04/T04.08 offline qualification method specification."""
    return {
        "schema_version": 1,
        "work_package_id": "WP-T04-SBC-GRADIENT-01",
        "tracks": ["T04.04", "T04.08"],
        "scope": (
            "Offline T04.04/T04.08 synthetic qualification for analytic log-posterior "
            "gradients, log-Jacobian transform tau=exp(eta), conjugate/grid posterior "
            "sampling, simulation-based calibration (SBC), and posterior predictive "
            "checks (PPC)."
        ),
        "promotes_t04_results": False,
        "admits_real_cohorts": False,
        "model_parameterization": "unconstrained_(mu, eta=log_tau, theta_1..theta_K)",
        "log_jacobian_formula": "log|d(tau)/d(eta)| = eta for tau = exp(eta)",
        "hyperprior_family": "mu ~ Normal(mu_prior_mean, mu_prior_sd^2); tau ~ HalfNormal(0, tau_prior_sd^2)",
        "finite_difference_order": 4,
        "finite_difference_step": DEFAULT_FD_STEP,
        "gradient_abs_tol": DEFAULT_GRAD_ABS_TOL,
        "gradient_rel_tol": DEFAULT_GRAD_REL_TOL,
        "grid_size": DEFAULT_GRID_SIZE,
        "sbc_alpha": DEFAULT_SBC_ALPHA,
        "sbc_ks_max": DEFAULT_SBC_KS_MAX,
        "ppc_tail_alpha": DEFAULT_PPC_TAIL_ALPHA,
        "ppc_ratio_bounds": [DEFAULT_PPC_RATIO_LOW, DEFAULT_PPC_RATIO_HIGH],
    }


def _scenario_disposition(is_qualified: bool) -> ScenarioStatus:
    return "admitted_offline_qualified" if is_qualified else "held_negative_control_detected"


def _diverse_gradient_test_points(k: int) -> list[list[float]]:
    """Return diverse unconstrained (mu, eta, theta_1..theta_K) points for gradient checks."""
    configs: list[tuple[float, float, float]] = [
        (0.0, -2.5, 0.05),
        (0.45, -0.8, 0.20),
        (-0.75, 0.15, -0.35),
        (1.20, 0.90, 0.65),
        (-1.40, -1.60, 0.12),
        (0.15, 1.35, -0.80),
    ]
    points: list[list[float]] = []
    for mu, eta, spread in configs:
        thetas = [mu + spread * (float(i) - 0.5 * float(k - 1)) for i in range(k)]
        points.append([mu, eta, *thetas])
    return points


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuiteReport:
    """Run deterministic offline T04.04/T04.08 synthetic qualification scenarios."""
    clean_seed = _require_positive_int(seed, "seed", minimum=0)
    rng = random.Random(clean_seed)

    priors: HyperpriorSpec = {
        "mu_prior_mean": 0.10,
        "mu_prior_sd": 0.80,
        "tau_prior_sd": 0.50,
    }
    sbc_ses = (0.12, 0.16, 0.20, 0.14, 0.18)
    ppc_ses = (0.09, 0.11, 0.13, 0.10, 0.12, 0.14, 0.11, 0.10)
    grad_points = _diverse_gradient_test_points(len(sbc_ses))

    # Scenario 1: Well-calibrated normal-normal hierarchical model (positive control).
    s1_grad_y = [0.22, -0.14, 0.35, 0.08, -0.05]
    s1_grad = verify_analytic_gradients(s1_grad_y, sbc_ses, priors, grad_points)
    s1_sbc = run_sbc(
        sbc_ses, priors, n_replicates=200, n_posterior_draws=99, n_bins=10, seed=clean_seed + 1
    )
    s1_true_mu = 0.15
    s1_true_tau = 0.40
    s1_theta_true = [s1_true_mu + s1_true_tau * rng.gauss(0.0, 1.0) for _ in ppc_ses]
    s1_ppc_y = [
        th_i + se_i * rng.gauss(0.0, 1.0) for th_i, se_i in zip(s1_theta_true, ppc_ses, strict=True)
    ]
    s1_draws = sample_hierarchical_posterior(
        s1_ppc_y, ppc_ses, priors, n_draws=400, rng=random.Random(clean_seed + 11)
    )
    s1_ppc = run_ppc(s1_ppc_y, ppc_ses, s1_draws, seed=clean_seed + 21)
    s1_qualified = s1_grad["passed"] and s1_sbc["calibrated"] and s1_ppc["calibrated"]
    s1_obs_status = _scenario_disposition(s1_qualified)
    s1_passed = s1_obs_status == "admitted_offline_qualified"

    # Scenario 2: Missing log-Jacobian negative control (drops +eta and +1 d/d_eta).
    def missing_jacobian_grad(vec: Sequence[float]) -> list[float]:
        return normal_normal_log_density_and_grad(
            vec[0], vec[1], vec[2:], s1_grad_y, sbc_ses, priors, include_jacobian=False
        )["grad_vector"]

    s2_grad = verify_analytic_gradients(
        s1_grad_y, sbc_ses, priors, grad_points, candidate_grad_fn=missing_jacobian_grad
    )
    s2_sbc = run_sbc(
        sbc_ses,
        priors,
        n_replicates=200,
        n_posterior_draws=99,
        n_bins=10,
        seed=clean_seed + 2,
        include_jacobian=False,
    )
    s2_draws = sample_hierarchical_posterior(
        s1_ppc_y,
        ppc_ses,
        priors,
        n_draws=400,
        rng=random.Random(clean_seed + 12),
        include_jacobian=False,
    )
    s2_ppc = run_ppc(s1_ppc_y, ppc_ses, s2_draws, seed=clean_seed + 22)
    s2_detected = (not s2_grad["passed"]) and (not s2_sbc["calibrated"])
    s2_obs_status = _scenario_disposition(not s2_detected)

    # Scenario 3: Under-dispersed collapsed-tau negative control (SBC U-shape + PPC variance ratio).
    s3_grad = verify_analytic_gradients(s1_grad_y, sbc_ses, priors, grad_points)
    s3_sbc = run_sbc(
        sbc_ses,
        priors,
        n_replicates=200,
        n_posterior_draws=99,
        n_bins=10,
        seed=clean_seed + 3,
        fixed_tau=0.02,
    )
    s3_true_tau = 0.70
    s3_theta_true = [0.10 + s3_true_tau * rng.gauss(0.0, 1.0) for _ in ppc_ses]
    s3_ppc_y = [
        th_i + se_i * rng.gauss(0.0, 1.0) for th_i, se_i in zip(s3_theta_true, ppc_ses, strict=True)
    ]
    s3_draws = sample_hierarchical_posterior(
        s3_ppc_y,
        ppc_ses,
        priors,
        n_draws=400,
        rng=random.Random(clean_seed + 13),
        fixed_tau=0.02,
    )
    s3_ppc = run_ppc(s3_ppc_y, ppc_ses, s3_draws, seed=clean_seed + 23)
    s3_detected = (
        s3_grad["passed"]
        and (not s3_sbc["calibrated"])
        and (not s3_ppc["calibrated"])
        and s3_ppc["variance_ratio"] > DEFAULT_PPC_RATIO_HIGH
    )
    s3_obs_status = _scenario_disposition(not s3_detected)

    # Scenario 4: Location-biased posterior and unscaled SE (0.25x) negative control.
    s4_grad = verify_analytic_gradients(s1_grad_y, sbc_ses, priors, grad_points)
    s4_sbc = run_sbc(
        sbc_ses,
        priors,
        n_replicates=200,
        n_posterior_draws=99,
        n_bins=10,
        seed=clean_seed + 4,
        location_bias=0.35,
        se_scale=0.25,
    )
    s4_model_ses = tuple(se_i * 0.25 for se_i in ppc_ses)
    s4_draws = sample_hierarchical_posterior(
        s1_ppc_y,
        ppc_ses,
        priors,
        n_draws=400,
        rng=random.Random(clean_seed + 14),
        location_bias=0.35,
        se_scale=0.25,
    )
    s4_ppc = run_ppc(s1_ppc_y, ppc_ses, s4_draws, seed=clean_seed + 24, model_ses=s4_model_ses)
    s4_detected = (
        s4_grad["passed"]
        and (not s4_sbc["calibrated"])
        and (not s4_ppc["calibrated"])
        and s4_ppc["chi2_ratio"] > DEFAULT_PPC_RATIO_HIGH
    )
    s4_obs_status = _scenario_disposition(not s4_detected)

    scenarios: list[QualificationScenarioReport] = [
        {
            "scenario": "well_calibrated_normal_normal",
            "description": (
                "Exact log-density, log-Jacobian, analytic gradients, conjugate/grid SBC, "
                "and PPC on synthetic draws from the matching normal-normal hierarchy."
            ),
            "expected_status": "admitted_offline_qualified",
            "observed_status": s1_obs_status,
            "gradient_audit": s1_grad,
            "sbc_audit": s1_sbc,
            "ppc_audit": s1_ppc,
            "expected_checks_passed": s1_passed,
        },
        {
            "scenario": "missing_jacobian_negative_control",
            "description": (
                "Omits log|d(tau)/d(eta)| = eta from analytic gradients and grid posterior; "
                "must fail closed on both 4th-order finite-difference audit and SBC."
            ),
            "expected_status": "held_negative_control_detected",
            "observed_status": s2_obs_status,
            "gradient_audit": s2_grad,
            "sbc_audit": s2_sbc,
            "ppc_audit": s2_ppc,
            "expected_checks_passed": s2_detected,
        },
        {
            "scenario": "under_dispersed_collapsed_tau_negative_control",
            "description": (
                "Collapses between-study scale to fixed tau=0.02 under heterogeneous truth; "
                "must fail SBC uniformity and flag PPC variance-ratio under-dispersion."
            ),
            "expected_status": "held_negative_control_detected",
            "observed_status": s3_obs_status,
            "gradient_audit": s3_grad,
            "sbc_audit": s3_sbc,
            "ppc_audit": s3_ppc,
            "expected_checks_passed": s3_detected,
        },
        {
            "scenario": "location_biased_unscaled_se_negative_control",
            "description": (
                "Applies posterior location bias (+0.35) and unscaled SE (0.25x); must fail "
                "SBC uniformity and flag PPC standardized chi-square misspecification."
            ),
            "expected_status": "held_negative_control_detected",
            "observed_status": s4_obs_status,
            "gradient_audit": s4_grad,
            "sbc_audit": s4_sbc,
            "ppc_audit": s4_ppc,
            "expected_checks_passed": s4_detected,
        },
    ]

    input_payload = {
        "seed": clean_seed,
        "priors": priors,
        "sbc_ses": list(sbc_ses),
        "ppc_ses": list(ppc_ses),
        "s1_grad_y": s1_grad_y,
        "s1_ppc_y": s1_ppc_y,
        "s3_ppc_y": s3_ppc_y,
    }
    input_sha = hashlib.sha256(
        json.dumps(input_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()

    return {
        "schema_version": 1,
        "work_package_id": "WP-T04-SBC-GRADIENT-01",
        "tracks": ["T04.04", "T04.08"],
        "scope": "Offline T04.04/T04.08 SBC, PPC, and analytic gradient qualification",
        "promotes_t04_results": False,
        "admits_real_cohorts": False,
        "seed": clean_seed,
        "input_sha256": input_sha,
        "all_checks_passed": all(item["expected_checks_passed"] for item in scenarios),
        "scenarios": scenarios,
    }


def render_readme(report: QualificationSuiteReport) -> str:
    """Render concise Markdown summary with every line strictly <= 80 characters."""
    lines = [
        "# T04 SBC, PPC, and Analytic Gradient Qualification",
        "",
        "Scope: offline synthetic qualification for T04.04 and T04.08 only.",
        "This bundle verifies exact normal-normal hierarchical log-densities,",
        "log-Jacobian transforms (tau = exp(eta)), analytic gradients against",
        "4th-order centered finite differences, simulation-based calibration",
        "(SBC), and posterior predictive checks (PPC).",
        "",
        "## Qualification Summary",
        "",
        f"- Seed: {report['seed']}.",
        f"- All synthetic checks passed: {report['all_checks_passed']}.",
        f"- Promotes T04.results: {report['promotes_t04_results']}.",
        f"- Admits real cohorts: {report['admits_real_cohorts']}.",
        "- Input SHA-256:",
        f"  `{report['input_sha256']}`",
    ]
    for item in report["scenarios"]:
        grad = item["gradient_audit"]
        sbc = item["sbc_audit"]
        ppc = item["ppc_audit"]
        lines.extend(
            [
                "",
                f"### {item['scenario']}",
                "",
                "| Measure | Result |",
                "| --- | --- |",
                f"| Expected | {item['expected_status']} |",
                f"| Observed | {item['observed_status']} |",
                f"| Gradient max abs err | {grad['max_abs_err']:.3e} |",
                f"| Gradient max rel err | {grad['max_rel_err']:.3e} |",
                f"| Gradient status | {grad['status']} |",
                f"| SBC min chi2 p | {sbc['min_chi2_p_value']:.4e} |",
                f"| SBC max KS D | {sbc['max_ks_d_stat']:.4f} |",
                f"| SBC status | {sbc['status']} |",
                f"| PPC var ratio | {ppc['variance_ratio']:.4f} |",
                f"| PPC chi2 ratio | {ppc['chi2_ratio']:.4f} |",
                f"| PPC tail p (var) | {ppc['tail_p_var']:.4f} |",
                f"| PPC status | {ppc['status']} |",
                f"| Check passed | {item['expected_checks_passed']} |",
            ]
        )
    lines.extend(
        [
            "",
            "## Governance Boundary",
            "",
            "Synthetic scenarios qualify offline inference and gradient checks",
            "only. This bundle does not admit real cohorts, activate E5 on",
            "patient data, or promote T04.results.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Run offline qualification suite and write deterministic artifacts to --out-dir."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Fresh directory for T04 SBC, PPC, and gradient qualification outputs.",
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
    (out_dir / "t04-sbc-gradient-qualification.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "method-spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    (out_dir / "README.md").write_text(readme, encoding="utf-8")

    status = (
        "t04_sbc_gradient_qualification_complete"
        if report["all_checks_passed"]
        else "t04_sbc_gradient_qualification_failed"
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
