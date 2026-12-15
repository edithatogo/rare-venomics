#!/usr/bin/env python3
"""Offline T04.08 derivative, Hessian, Leapfrog HMC, and funnel geometry audit harness.

Scope: offline synthetic qualification of exact analytic derivatives and Hessians,
forward-mode hyperdual automatic differentiation, centered finite-difference parity,
exact log-Jacobian equivalence between centered and non-centered normal-normal
hierarchical parameterizations (eta = log(tau)), symplectic Leapfrog HMC time
reversibility, O(eps^2) Hamiltonian energy scaling, and Neal's funnel divergence
behavior across low-information and high-information regimes.

Pure Python 3.11+ standard library only. Does not admit real cohorts or promote
T04.results.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypedDict

QUALIFICATION_SEED = 20261215
WORK_PACKAGE_ID = "WP-T04-DERIVATIVE-HMC-AUDIT-01"
TRACK_ID = "T04.08"

LOG_2PI = math.log(2.0 * math.pi)
LOG_HALF_NORMAL_CONST = 0.5 * math.log(2.0 / math.pi)
MAX_ABS_ETA = 35.0
MAX_ABS_STATE = 1e12
OVERFLOW_ENERGY_CAP = 1e12

DEFAULT_FD_GRAD_STEP = 1e-4
DEFAULT_FD_HESS_STEP = 1e-4
DEFAULT_AD_GRAD_TOL = 1e-11
DEFAULT_AD_HESS_TOL = 1e-11
DEFAULT_FD_GRAD_TOL = 1e-6
DEFAULT_FD_HESS_TOL = 1e-4
DEFAULT_JACOBIAN_PARITY_TOL = 1e-12
DEFAULT_REVERSIBILITY_TOL = 1e-11
DEFAULT_SCALING_ORDER_LOW = 1.85
DEFAULT_SCALING_ORDER_HIGH = 2.15
DEFAULT_DIVERGENCE_THRESHOLD = 10.0

Parameterization = Literal["centered", "non_centered"]


class HyperpriorSpec(TypedDict):
    """Validated Gaussian hyperprior specification for (mu, tau)."""

    mu_prior_mean: float
    mu_prior_sd: float
    tau_prior_sd: float


class DerivativeResult(TypedDict):
    """Exact log-density, log-Jacobian, gradient, and symmetric Hessian."""

    parameterization: Parameterization
    tau: float
    log_jacobian: float
    log_density: float
    grad: list[float]
    hessian: list[list[float]]


class JacobianParityPoint(TypedDict):
    """Single-point centered vs. non-centered log-density parity modulo Jacobian."""

    point_index: int
    mu: float
    eta: float
    tau: float
    centered_log_density: float
    non_centered_log_density: float
    jacobian_shift: float
    abs_err: float
    passed: bool


class JacobianEquivalenceReport(TypedDict):
    """Aggregate centered vs. non-centered change-of-variables parity audit."""

    n_points: int
    max_abs_err: float
    tolerance: float
    passed: bool
    points: list[JacobianParityPoint]


class DerivativeAuditReport(TypedDict):
    """Analytic vs. hyperdual AD vs. centered finite-difference parity report."""

    parameterization: Parameterization
    n_points: int
    ad_grad_max_abs_err: float
    ad_hessian_max_abs_err: float
    fd_grad_max_abs_err: float
    fd_hessian_max_abs_err: float
    grad_max_abs_err: float
    hessian_max_abs_err: float
    ad_grad_tol: float
    ad_hess_tol: float
    fd_grad_tol: float
    fd_hess_tol: float
    passed: bool


class LeapfrogStepResult(TypedDict):
    """Outcome of a single deterministic Leapfrog trajectory."""

    q_final: list[float]
    p_final: list[float]
    h_initial: float
    h_final: float
    delta_h: float
    abs_delta_h: float
    divergent: bool
    overflowed: bool


class ReversibilityAuditReport(TypedDict):
    """Symplectic Leapfrog exact time-reversibility audit report."""

    parameterization: Parameterization
    eps: float
    n_steps: int
    n_trajectories: int
    reversibility_max_err: float
    tolerance: float
    passed: bool


class ScalingLevel(TypedDict):
    """Single step-size point in the fixed-time O(eps^2) energy conservation sweep."""

    eps: float
    n_steps: int
    total_time: float
    mean_abs_delta_h: float
    max_abs_delta_h: float


class EnergyScalingAuditReport(TypedDict):
    """Fixed-time O(eps^2) Hamiltonian energy conservation audit report."""

    parameterization: Parameterization
    total_time: float
    levels: list[ScalingLevel]
    pairwise_orders: list[float]
    fitted_order: float
    asymptotic_order: float
    order_bounds: list[float]
    passed: bool


class RegimeParameterizationDiagnostics(TypedDict):
    """Per-parameterization HMC, reversibility, and derivative diagnostics in one regime."""

    parameterization: Parameterization
    eps: float
    n_steps: int
    n_trajectories: int
    divergence_threshold: float
    acceptance_rate: float
    divergence_count: int
    overflow_count: int
    max_abs_delta_h: float
    max_finite_abs_delta_h: float
    min_eta_reached: float
    reversibility_max_err: float
    grad_max_abs_err: float
    hessian_max_abs_err: float
    derivative_audit_passed: bool


class FunnelRegimeReport(TypedDict):
    """Centered vs. non-centered Neal's funnel divergence stress-test report."""

    regime: str
    description: str
    expected_winner: Parameterization
    observed_winner: Parameterization
    k_groups: int
    sigma_range: list[float]
    centered: RegimeParameterizationDiagnostics
    non_centered: RegimeParameterizationDiagnostics
    passed: bool


class QualificationReport(TypedDict):
    """Top-level deterministic T04.08 qualification report."""

    schema_version: int
    work_package_id: str
    track: str
    scope: str
    promotes_t04_results: bool
    admits_real_cohorts: bool
    seed: int
    input_sha256: str
    all_checks_passed: bool
    jacobian_equivalence: JacobianEquivalenceReport
    derivative_audits: dict[Parameterization, DerivativeAuditReport]
    reversibility_audits: dict[Parameterization, ReversibilityAuditReport]
    energy_scaling_audits: dict[Parameterization, EnergyScalingAuditReport]
    funnel_regimes: list[FunnelRegimeReport]


@dataclass(frozen=True, slots=True)
class HyperDual:
    """Exact forward-mode hyperdual number: val + e1*eps1 + e2*eps2 + e12*eps1*eps2."""

    val: float
    e1: float = 0.0
    e2: float = 0.0
    e12: float = 0.0

    def add(self, other: HyperDual) -> HyperDual:
        """Add two hyperdual numbers."""
        return HyperDual(
            self.val + other.val,
            self.e1 + other.e1,
            self.e2 + other.e2,
            self.e12 + other.e12,
        )

    def add_const(self, scalar: float) -> HyperDual:
        """Add a real constant to a hyperdual number."""
        return HyperDual(self.val + scalar, self.e1, self.e2, self.e12)

    def sub(self, other: HyperDual) -> HyperDual:
        """Subtract another hyperdual number from self."""
        return HyperDual(
            self.val - other.val,
            self.e1 - other.e1,
            self.e2 - other.e2,
            self.e12 - other.e12,
        )

    def mul(self, other: HyperDual) -> HyperDual:
        """Multiply two hyperdual numbers."""
        return HyperDual(
            self.val * other.val,
            self.val * other.e1 + self.e1 * other.val,
            self.val * other.e2 + self.e2 * other.val,
            self.val * other.e12 + self.e1 * other.e2 + self.e2 * other.e1 + self.e12 * other.val,
        )

    def scale(self, scalar: float) -> HyperDual:
        """Scale a hyperdual number by a real constant."""
        return HyperDual(
            self.val * scalar,
            self.e1 * scalar,
            self.e2 * scalar,
            self.e12 * scalar,
        )

    def inv(self) -> HyperDual:
        """Compute exact reciprocal 1 / self."""
        if self.val == 0.0:
            raise ZeroDivisionError("HyperDual reciprocal undefined at val == 0.0")
        inv_v = 1.0 / self.val
        inv_v2 = inv_v * inv_v
        return HyperDual(
            inv_v,
            -self.e1 * inv_v2,
            -self.e2 * inv_v2,
            (-self.e12 + 2.0 * self.e1 * self.e2 * inv_v) * inv_v2,
        )

    def exp(self) -> HyperDual:
        """Compute exact exponential exp(self)."""
        ev = math.exp(self.val)
        return HyperDual(
            ev,
            ev * self.e1,
            ev * self.e2,
            ev * (self.e12 + self.e1 * self.e2),
        )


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


def validate_parameterization(parameterization: object) -> Parameterization:
    """Validate that parameterization is either 'centered' or 'non_centered'."""
    if parameterization == "centered":
        return "centered"
    if parameterization == "non_centered":
        return "non_centered"
    raise ValueError(
        f"parameterization must be 'centered' or 'non_centered'; got {parameterization!r}"
    )


def validate_observations(
    effects: Sequence[float],
    sigmas: Sequence[float],
) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Fail-closed validation for observed effects y_k and positive standard errors sigma_k."""
    if len(effects) == 0:
        raise ValueError("effects must be non-empty")
    if len(effects) != len(sigmas):
        raise ValueError(
            f"effects and sigmas must have equal length; got {len(effects)} and {len(sigmas)}"
        )
    clean_y = tuple(_require_finite_float(v, f"effects[{i}]") for i, v in enumerate(effects))
    clean_sig = tuple(_require_positive_float(v, f"sigmas[{i}]") for i, v in enumerate(sigmas))
    return clean_y, clean_sig


def validate_hyperpriors(hyperpriors: Mapping[str, object]) -> HyperpriorSpec:
    """Fail-closed validation for Gaussian hyperpriors on mu and HalfNormal tau."""
    required = ("mu_prior_mean", "mu_prior_sd", "tau_prior_sd")
    missing = [key for key in required if key not in hyperpriors]
    if missing:
        raise ValueError(f"hyperpriors missing required keys: {', '.join(missing)}")
    return {
        "mu_prior_mean": _require_finite_float(hyperpriors["mu_prior_mean"], "mu_prior_mean"),
        "mu_prior_sd": _require_positive_float(hyperpriors["mu_prior_sd"], "mu_prior_sd"),
        "tau_prior_sd": _require_positive_float(hyperpriors["tau_prior_sd"], "tau_prior_sd"),
    }


def validate_state_vector(state: Sequence[float], k_groups: int) -> tuple[float, ...]:
    """Validate unconstrained state (mu, eta, latent_1..latent_K) with safe eta bounds."""
    k = _require_positive_int(k_groups, "k_groups", minimum=1)
    expected_dim = k + 2
    if len(state) != expected_dim:
        raise ValueError(f"state length {len(state)} must equal k_groups + 2 ({expected_dim})")
    clean = tuple(_require_finite_float(v, f"state[{i}]") for i, v in enumerate(state))
    if abs(clean[1]) > MAX_ABS_ETA:
        raise ValueError(f"eta={clean[1]!r} exceeds safe bound |eta| <= {MAX_ABS_ETA}")
    return clean


def centered_to_non_centered(state: Sequence[float]) -> list[float]:
    """Map centered (mu, eta, theta_1..K) to non-centered (mu, eta, z_1..K)."""
    if len(state) < 3:
        raise ValueError(f"state must have length >= 3; got {len(state)}")
    clean = validate_state_vector(state, len(state) - 2)
    mu = clean[0]
    eta = clean[1]
    inv_tau = math.exp(-eta)
    return [mu, eta, *((theta_k - mu) * inv_tau for theta_k in clean[2:])]


def non_centered_to_centered(state: Sequence[float]) -> list[float]:
    """Map non-centered (mu, eta, z_1..K) to centered (mu, eta, theta_1..K)."""
    if len(state) < 3:
        raise ValueError(f"state must have length >= 3; got {len(state)}")
    clean = validate_state_vector(state, len(state) - 2)
    mu = clean[0]
    eta = clean[1]
    tau = math.exp(eta)
    return [mu, eta, *(mu + tau * z_k for z_k in clean[2:])]


def _eval_hyperdual_log_density(
    parameterization: Parameterization,
    q_hd: Sequence[HyperDual],
    y_vals: tuple[float, ...],
    sig_vals: tuple[float, ...],
    priors: HyperpriorSpec,
) -> HyperDual:
    mu = q_hd[0]
    eta = q_hd[1]
    latents = q_hd[2:]
    tau = eta.exp()
    tau_sq = tau.mul(tau)

    m_mu = priors["mu_prior_mean"]
    s_mu = priors["mu_prior_sd"]
    s_tau = priors["tau_prior_sd"]

    dmu = mu.add_const(-m_mu)
    lp = dmu.mul(dmu).scale(-0.5 / (s_mu * s_mu)).add_const(-0.5 * LOG_2PI - math.log(s_mu))
    lp = lp.add(
        tau_sq.scale(-0.5 / (s_tau * s_tau))
        .add(eta)
        .add_const(LOG_HALF_NORMAL_CONST - math.log(s_tau))
    )

    if parameterization == "centered":
        inv_tau_sq = tau_sq.inv()
        for y_k, sig_k, theta_k in zip(y_vals, sig_vals, latents, strict=True):
            dt = theta_k.sub(mu)
            dy = theta_k.add_const(-y_k)
            lp = lp.add(eta.scale(-1.0)).add(
                dt.mul(dt).mul(inv_tau_sq).scale(-0.5).add_const(-0.5 * LOG_2PI)
            )
            lp = lp.add(
                dy.mul(dy).scale(-0.5 / (sig_k * sig_k)).add_const(-0.5 * LOG_2PI - math.log(sig_k))
            )
    else:
        for y_k, sig_k, z_k in zip(y_vals, sig_vals, latents, strict=True):
            theta_k = mu.add(tau.mul(z_k))
            dy = theta_k.add_const(-y_k)
            lp = lp.add(z_k.mul(z_k).scale(-0.5).add_const(-0.5 * LOG_2PI))
            lp = lp.add(
                dy.mul(dy).scale(-0.5 / (sig_k * sig_k)).add_const(-0.5 * LOG_2PI - math.log(sig_k))
            )
    return lp


def hyperdual_log_density_grad_hess(
    parameterization: Parameterization,
    state: Sequence[float],
    effects: Sequence[float],
    sigmas: Sequence[float],
    hyperpriors: Mapping[str, object],
) -> DerivativeResult:
    """Compute exact log-density, gradient, and Hessian via forward-mode hyperdual AD."""
    param = validate_parameterization(parameterization)
    y_vals, sig_vals = validate_observations(effects, sigmas)
    priors = validate_hyperpriors(hyperpriors)
    clean_state = validate_state_vector(state, len(y_vals))

    dim = len(clean_state)
    grad = [0.0] * dim
    hess = [[0.0] * dim for _ in range(dim)]
    log_density = 0.0

    for i in range(dim):
        for j in range(i, dim):
            seeded = [
                HyperDual(
                    val,
                    1.0 if idx == i else 0.0,
                    1.0 if idx == j else 0.0,
                    0.0,
                )
                for idx, val in enumerate(clean_state)
            ]
            out = _eval_hyperdual_log_density(param, seeded, y_vals, sig_vals, priors)
            if i == 0 and j == 0:
                log_density = out.val
            if i == j:
                grad[i] = out.e1
            hess[i][j] = out.e12
            hess[j][i] = out.e12

    eta = clean_state[1]
    return {
        "parameterization": param,
        "tau": math.exp(eta),
        "log_jacobian": eta,
        "log_density": log_density,
        "grad": grad,
        "hessian": hess,
    }


def _analytic_core(
    parameterization: Parameterization,
    clean_state: tuple[float, ...],
    y_vals: tuple[float, ...],
    sig_vals: tuple[float, ...],
    priors: HyperpriorSpec,
    *,
    need_hessian: bool,
) -> tuple[float, list[float], list[list[float]]]:
    mu = clean_state[0]
    eta = clean_state[1]
    latents = clean_state[2:]
    k = len(y_vals)
    dim = k + 2

    tau = math.exp(eta)
    tau_sq = tau * tau
    m_mu = priors["mu_prior_mean"]
    s_mu = priors["mu_prior_sd"]
    s_tau = priors["tau_prior_sd"]
    s_mu_sq = s_mu * s_mu
    s_tau_sq = s_tau * s_tau

    lp = (
        -0.5 * LOG_2PI
        - math.log(s_mu)
        - 0.5 * ((mu - m_mu) ** 2) / s_mu_sq
        + LOG_HALF_NORMAL_CONST
        - math.log(s_tau)
        - 0.5 * tau_sq / s_tau_sq
        + eta
    )

    grad = [0.0] * dim
    hess = [[0.0] * dim for _ in range(dim)] if need_hessian else []

    if parameterization == "centered":
        inv_tau_sq = 1.0 / tau_sq
        sum_dt = 0.0
        sum_dt_sq = 0.0
        for idx, (y_k, sig_k, theta_k) in enumerate(zip(y_vals, sig_vals, latents, strict=True)):
            dt = theta_k - mu
            dt_sq = dt * dt
            sum_dt += dt
            sum_dt_sq += dt_sq

            inv_sig_sq = 1.0 / (sig_k * sig_k)
            dy = y_k - theta_k
            lp += -0.5 * LOG_2PI - eta - 0.5 * dt_sq * inv_tau_sq
            lp += -0.5 * LOG_2PI - math.log(sig_k) - 0.5 * dy * dy * inv_sig_sq
            grad[2 + idx] = -dt * inv_tau_sq + dy * inv_sig_sq

            if need_hessian:
                hess[0][2 + idx] = inv_tau_sq
                hess[2 + idx][0] = inv_tau_sq
                h_eta_th = 2.0 * dt * inv_tau_sq
                hess[1][2 + idx] = h_eta_th
                hess[2 + idx][1] = h_eta_th
                hess[2 + idx][2 + idx] = -inv_tau_sq - inv_sig_sq

        grad[0] = -(mu - m_mu) / s_mu_sq + sum_dt * inv_tau_sq
        grad[1] = 1.0 - tau_sq / s_tau_sq - float(k) + sum_dt_sq * inv_tau_sq
        if need_hessian:
            hess[0][0] = -1.0 / s_mu_sq - float(k) * inv_tau_sq
            h_mu_eta = -2.0 * sum_dt * inv_tau_sq
            hess[0][1] = h_mu_eta
            hess[1][0] = h_mu_eta
            hess[1][1] = -2.0 * tau_sq / s_tau_sq - 2.0 * sum_dt_sq * inv_tau_sq
    else:
        sum_r_inv = 0.0
        sum_rtz_inv = 0.0
        sum_inv_sig_sq = 0.0
        sum_tz_inv = 0.0
        sum_eta2 = 0.0
        for idx, (y_k, sig_k, z_k) in enumerate(zip(y_vals, sig_vals, latents, strict=True)):
            inv_sig_sq = 1.0 / (sig_k * sig_k)
            theta_k = mu + tau * z_k
            res = y_k - theta_k
            lp += -0.5 * LOG_2PI - 0.5 * z_k * z_k
            lp += -0.5 * LOG_2PI - math.log(sig_k) - 0.5 * res * res * inv_sig_sq

            tz = tau * z_k
            sum_r_inv += res * inv_sig_sq
            sum_rtz_inv += res * tz * inv_sig_sq
            grad[2 + idx] = -z_k + res * tau * inv_sig_sq

            if need_hessian:
                sum_inv_sig_sq += inv_sig_sq
                sum_tz_inv += tz * inv_sig_sq
                sum_eta2 += (res * tz - tz * tz) * inv_sig_sq
                h_mu_z = -tau * inv_sig_sq
                hess[0][2 + idx] = h_mu_z
                hess[2 + idx][0] = h_mu_z
                h_eta_z = (res * tau - tau_sq * z_k) * inv_sig_sq
                hess[1][2 + idx] = h_eta_z
                hess[2 + idx][1] = h_eta_z
                hess[2 + idx][2 + idx] = -1.0 - tau_sq * inv_sig_sq

        grad[0] = -(mu - m_mu) / s_mu_sq + sum_r_inv
        grad[1] = 1.0 - tau_sq / s_tau_sq + sum_rtz_inv
        if need_hessian:
            hess[0][0] = -1.0 / s_mu_sq - sum_inv_sig_sq
            hess[0][1] = -sum_tz_inv
            hess[1][0] = -sum_tz_inv
            hess[1][1] = -2.0 * tau_sq / s_tau_sq + sum_eta2

    return lp, grad, hess


def analytic_log_density_grad_hess(
    parameterization: Parameterization,
    state: Sequence[float],
    effects: Sequence[float],
    sigmas: Sequence[float],
    hyperpriors: Mapping[str, object],
) -> DerivativeResult:
    """Compute exact analytic log-density, log-Jacobian, gradient, and Hessian."""
    param = validate_parameterization(parameterization)
    y_vals, sig_vals = validate_observations(effects, sigmas)
    priors = validate_hyperpriors(hyperpriors)
    clean_state = validate_state_vector(state, len(y_vals))
    lp, grad, hess = _analytic_core(param, clean_state, y_vals, sig_vals, priors, need_hessian=True)
    eta = clean_state[1]
    return {
        "parameterization": param,
        "tau": math.exp(eta),
        "log_jacobian": eta,
        "log_density": lp,
        "grad": grad,
        "hessian": hess,
    }


def finite_difference_gradient(
    log_density_fn: Callable[[Sequence[float]], float],
    state: Sequence[float],
    *,
    step: float = DEFAULT_FD_GRAD_STEP,
) -> list[float]:
    """Compute 4th-order centered finite-difference gradient of log_density_fn."""
    clean_step = _require_positive_float(step, "step")
    if len(state) == 0:
        raise ValueError("state must be non-empty")
    base = [_require_finite_float(v, f"state[{i}]") for i, v in enumerate(state)]
    grad: list[float] = []
    for idx, val in enumerate(base):
        h = clean_step * max(1.0, abs(val))
        p1 = list(base)
        p1[idx] = val + h
        m1 = list(base)
        m1[idx] = val - h
        p2 = list(base)
        p2[idx] = val + 2.0 * h
        m2 = list(base)
        m2[idx] = val - 2.0 * h
        f_p1 = _require_finite_float(log_density_fn(p1), f"f(x+h)[{idx}]")
        f_m1 = _require_finite_float(log_density_fn(m1), f"f(x-h)[{idx}]")
        f_p2 = _require_finite_float(log_density_fn(p2), f"f(x+2h)[{idx}]")
        f_m2 = _require_finite_float(log_density_fn(m2), f"f(x-2h)[{idx}]")
        grad.append((-f_p2 + 8.0 * f_p1 - 8.0 * f_m1 + f_m2) / (12.0 * h))
    return grad


def finite_difference_hessian(
    log_density_fn: Callable[[Sequence[float]], float],
    state: Sequence[float],
    *,
    step: float = DEFAULT_FD_HESS_STEP,
) -> list[list[float]]:
    """Compute 2nd-order centered finite-difference Hessian from log_density_fn only."""
    clean_step = _require_positive_float(step, "step")
    if len(state) == 0:
        raise ValueError("state must be non-empty")
    base = [_require_finite_float(v, f"state[{i}]") for i, v in enumerate(state)]
    dim = len(base)
    f0 = _require_finite_float(log_density_fn(base), "f(x)")
    steps = [clean_step * max(1.0, abs(val)) for val in base]
    hess = [[0.0] * dim for _ in range(dim)]

    for i in range(dim):
        hi = steps[i]
        pi = list(base)
        pi[i] = base[i] + hi
        mi = list(base)
        mi[i] = base[i] - hi
        f_pi = _require_finite_float(log_density_fn(pi), f"f(x+h_{i})")
        f_mi = _require_finite_float(log_density_fn(mi), f"f(x-h_{i})")
        hess[i][i] = (f_pi - 2.0 * f0 + f_mi) / (hi * hi)

        for j in range(i + 1, dim):
            hj = steps[j]
            pp = list(base)
            pp[i] = base[i] + hi
            pp[j] = base[j] + hj
            pm = list(base)
            pm[i] = base[i] + hi
            pm[j] = base[j] - hj
            mp = list(base)
            mp[i] = base[i] - hi
            mp[j] = base[j] + hj
            mm = list(base)
            mm[i] = base[i] - hi
            mm[j] = base[j] - hj
            f_pp = _require_finite_float(log_density_fn(pp), f"f(x+h_{i}+h_{j})")
            f_pm = _require_finite_float(log_density_fn(pm), f"f(x+h_{i}-h_{j})")
            f_mp = _require_finite_float(log_density_fn(mp), f"f(x-h_{i}+h_{j})")
            f_mm = _require_finite_float(log_density_fn(mm), f"f(x-h_{i}-h_{j})")
            val_ij = (f_pp - f_pm - f_mp + f_mm) / (4.0 * hi * hj)
            hess[i][j] = val_ij
            hess[j][i] = val_ij
    return hess


def audit_jacobian_equivalence(
    effects: Sequence[float],
    sigmas: Sequence[float],
    hyperpriors: Mapping[str, object],
    non_centered_points: Sequence[Sequence[float]],
    *,
    tol: float = DEFAULT_JACOBIAN_PARITY_TOL,
) -> JacobianEquivalenceReport:
    """Verify log p_NC(mu, eta, z) == log p_C(mu, eta, mu + tau*z) + K*eta."""
    y_vals, sig_vals = validate_observations(effects, sigmas)
    priors = validate_hyperpriors(hyperpriors)
    clean_tol = _require_positive_float(tol, "tol")
    if len(non_centered_points) == 0:
        raise ValueError("non_centered_points must be non-empty")

    k = len(y_vals)
    points: list[JacobianParityPoint] = []
    max_err = 0.0

    for idx, raw_pt in enumerate(non_centered_points):
        q_nc = validate_state_vector(raw_pt, k)
        q_c = tuple(non_centered_to_centered(q_nc))
        lp_nc, _, _ = _analytic_core(
            "non_centered", q_nc, y_vals, sig_vals, priors, need_hessian=False
        )
        lp_c, _, _ = _analytic_core("centered", q_c, y_vals, sig_vals, priors, need_hessian=False)
        shift = float(k) * q_nc[1]
        err = abs(lp_nc - (lp_c + shift))
        passed = err <= clean_tol
        max_err = max(max_err, err)
        points.append(
            {
                "point_index": idx,
                "mu": q_nc[0],
                "eta": q_nc[1],
                "tau": math.exp(q_nc[1]),
                "centered_log_density": lp_c,
                "non_centered_log_density": lp_nc,
                "jacobian_shift": shift,
                "abs_err": err,
                "passed": passed,
            }
        )

    return {
        "n_points": len(points),
        "max_abs_err": max_err,
        "tolerance": clean_tol,
        "passed": all(pt["passed"] for pt in points),
        "points": points,
    }


def _max_vec_diff(left: Sequence[float], right: Sequence[float]) -> float:
    return max(abs(a - b) for a, b in zip(left, right, strict=True))


def _max_mat_diff(left: Sequence[Sequence[float]], right: Sequence[Sequence[float]]) -> float:
    return max(
        abs(a - b)
        for row_l, row_r in zip(left, right, strict=True)
        for a, b in zip(row_l, row_r, strict=True)
    )


def audit_derivatives(
    parameterization: Parameterization,
    effects: Sequence[float],
    sigmas: Sequence[float],
    hyperpriors: Mapping[str, object],
    test_points: Sequence[Sequence[float]],
    *,
    fd_grad_step: float = DEFAULT_FD_GRAD_STEP,
    fd_hess_step: float = DEFAULT_FD_HESS_STEP,
    ad_grad_tol: float = DEFAULT_AD_GRAD_TOL,
    ad_hess_tol: float = DEFAULT_AD_HESS_TOL,
    fd_grad_tol: float = DEFAULT_FD_GRAD_TOL,
    fd_hess_tol: float = DEFAULT_FD_HESS_TOL,
) -> DerivativeAuditReport:
    """Verify exact analytic vs. hyperdual AD vs. centered FD gradients and Hessians."""
    param = validate_parameterization(parameterization)
    y_vals, sig_vals = validate_observations(effects, sigmas)
    priors = validate_hyperpriors(hyperpriors)
    clean_fd_grad_step = _require_positive_float(fd_grad_step, "fd_grad_step")
    clean_fd_hess_step = _require_positive_float(fd_hess_step, "fd_hess_step")
    clean_ad_g_tol = _require_positive_float(ad_grad_tol, "ad_grad_tol")
    clean_ad_h_tol = _require_positive_float(ad_hess_tol, "ad_hess_tol")
    clean_fd_g_tol = _require_positive_float(fd_grad_tol, "fd_grad_tol")
    clean_fd_h_tol = _require_positive_float(fd_hess_tol, "fd_hess_tol")
    if len(test_points) == 0:
        raise ValueError("test_points must be non-empty")

    k = len(y_vals)

    def log_density_only(vec: Sequence[float]) -> float:
        clean = validate_state_vector(vec, k)
        lp, _, _ = _analytic_core(param, clean, y_vals, sig_vals, priors, need_hessian=False)
        return lp

    ad_grad_max = 0.0
    ad_hess_max = 0.0
    fd_grad_max = 0.0
    fd_hess_max = 0.0

    for raw_pt in test_points:
        clean_pt = validate_state_vector(raw_pt, k)
        ana = analytic_log_density_grad_hess(param, clean_pt, y_vals, sig_vals, priors)
        hd = hyperdual_log_density_grad_hess(param, clean_pt, y_vals, sig_vals, priors)
        fd_g = finite_difference_gradient(log_density_only, clean_pt, step=clean_fd_grad_step)
        fd_h = finite_difference_hessian(log_density_only, clean_pt, step=clean_fd_hess_step)

        ad_grad_max = max(ad_grad_max, _max_vec_diff(ana["grad"], hd["grad"]))
        ad_hess_max = max(ad_hess_max, _max_mat_diff(ana["hessian"], hd["hessian"]))
        fd_grad_max = max(fd_grad_max, _max_vec_diff(ana["grad"], fd_g))
        fd_hess_max = max(fd_hess_max, _max_mat_diff(ana["hessian"], fd_h))

    passed = (
        ad_grad_max <= clean_ad_g_tol
        and ad_hess_max <= clean_ad_h_tol
        and fd_grad_max <= clean_fd_g_tol
        and fd_hess_max <= clean_fd_h_tol
    )
    return {
        "parameterization": param,
        "n_points": len(test_points),
        "ad_grad_max_abs_err": ad_grad_max,
        "ad_hessian_max_abs_err": ad_hess_max,
        "fd_grad_max_abs_err": fd_grad_max,
        "fd_hessian_max_abs_err": fd_hess_max,
        "grad_max_abs_err": max(ad_grad_max, fd_grad_max),
        "hessian_max_abs_err": max(ad_hess_max, fd_hess_max),
        "ad_grad_tol": clean_ad_g_tol,
        "ad_hess_tol": clean_ad_h_tol,
        "fd_grad_tol": clean_fd_g_tol,
        "fd_hess_tol": clean_fd_h_tol,
        "passed": passed,
    }


def leapfrog_integrate(
    q0: Sequence[float],
    p0: Sequence[float],
    value_and_grad_fn: Callable[[Sequence[float]], tuple[float, list[float]]],
    *,
    eps: float,
    n_steps: int,
    divergence_threshold: float = DEFAULT_DIVERGENCE_THRESHOLD,
) -> LeapfrogStepResult:
    """Execute n_steps deterministic symplectic Leapfrog HMC updates with identity mass."""
    clean_eps = _require_positive_float(eps, "eps")
    steps = _require_positive_int(n_steps, "n_steps", minimum=1)
    clean_thresh = _require_positive_float(divergence_threshold, "divergence_threshold")
    if len(q0) < 3:
        raise ValueError(f"q0 must have length >= 3; got {len(q0)}")
    if len(q0) != len(p0):
        raise ValueError(f"q0 length {len(q0)} must match p0 length {len(p0)}")

    q = [_require_finite_float(v, f"q0[{i}]") for i, v in enumerate(q0)]
    p = [_require_finite_float(v, f"p0[{i}]") for i, v in enumerate(p0)]

    lp0, grad = value_and_grad_fn(q)
    h0 = -lp0 + 0.5 * sum(pi * pi for pi in p)
    lp = lp0

    for _ in range(steps):
        p = [pi + 0.5 * clean_eps * gi for pi, gi in zip(p, grad, strict=True)]
        q = [qi + clean_eps * pi for qi, pi in zip(q, p, strict=True)]
        if abs(q[1]) > MAX_ABS_ETA or any(
            not math.isfinite(x) or abs(x) > MAX_ABS_STATE for x in q
        ):
            return {
                "q_final": q,
                "p_final": p,
                "h_initial": h0,
                "h_final": h0 + OVERFLOW_ENERGY_CAP,
                "delta_h": OVERFLOW_ENERGY_CAP,
                "abs_delta_h": OVERFLOW_ENERGY_CAP,
                "divergent": True,
                "overflowed": True,
            }
        lp, grad = value_and_grad_fn(q)
        p = [pi + 0.5 * clean_eps * gi for pi, gi in zip(p, grad, strict=True)]

    h1 = -lp + 0.5 * sum(pi * pi for pi in p)
    delta_h = h1 - h0
    abs_dh = abs(delta_h)
    return {
        "q_final": q,
        "p_final": p,
        "h_initial": h0,
        "h_final": h1,
        "delta_h": delta_h,
        "abs_delta_h": abs_dh,
        "divergent": abs_dh > clean_thresh,
        "overflowed": False,
    }


def _make_value_and_grad(
    parameterization: Parameterization,
    y_vals: tuple[float, ...],
    sig_vals: tuple[float, ...],
    priors: HyperpriorSpec,
) -> Callable[[Sequence[float]], tuple[float, list[float]]]:
    k = len(y_vals)

    def _fn(vec: Sequence[float]) -> tuple[float, list[float]]:
        clean = validate_state_vector(vec, k)
        lp, grad, _ = _analytic_core(
            parameterization, clean, y_vals, sig_vals, priors, need_hessian=False
        )
        return lp, grad

    return _fn


def audit_leapfrog_reversibility(
    parameterization: Parameterization,
    effects: Sequence[float],
    sigmas: Sequence[float],
    hyperpriors: Mapping[str, object],
    initial_states: Sequence[Sequence[float]],
    *,
    eps: float,
    n_steps: int,
    seed: int = QUALIFICATION_SEED,
    tol: float = DEFAULT_REVERSIBILITY_TOL,
) -> ReversibilityAuditReport:
    """Verify exact time-reversibility: +L steps -> flip p -> +L steps -> flip p == (q0, p0)."""
    param = validate_parameterization(parameterization)
    y_vals, sig_vals = validate_observations(effects, sigmas)
    priors = validate_hyperpriors(hyperpriors)
    clean_eps = _require_positive_float(eps, "eps")
    steps = _require_positive_int(n_steps, "n_steps", minimum=1)
    clean_seed = _require_positive_int(seed, "seed", minimum=0)
    clean_tol = _require_positive_float(tol, "tol")
    if len(initial_states) == 0:
        raise ValueError("initial_states must be non-empty")

    k = len(y_vals)
    val_grad = _make_value_and_grad(param, y_vals, sig_vals, priors)
    rng = random.Random(clean_seed)
    max_err = 0.0

    for raw_q0 in initial_states:
        q0 = list(validate_state_vector(raw_q0, k))
        p0 = [rng.gauss(0.0, 1.0) for _ in range(len(q0))]
        fwd = leapfrog_integrate(q0, p0, val_grad, eps=clean_eps, n_steps=steps)
        flipped_p1 = [-pi for pi in fwd["p_final"]]
        bwd = leapfrog_integrate(fwd["q_final"], flipped_p1, val_grad, eps=clean_eps, n_steps=steps)
        recovered_p = [-pi for pi in bwd["p_final"]]
        q_err = _max_vec_diff(bwd["q_final"], q0)
        p_err = _max_vec_diff(recovered_p, p0)
        max_err = max(max_err, q_err, p_err)

    return {
        "parameterization": param,
        "eps": clean_eps,
        "n_steps": steps,
        "n_trajectories": len(initial_states),
        "reversibility_max_err": max_err,
        "tolerance": clean_tol,
        "passed": max_err <= clean_tol,
    }


def _ols_slope(xs: Sequence[float], ys: Sequence[float]) -> float:
    n_f = float(len(xs))
    mean_x = sum(xs) / n_f
    mean_y = sum(ys) / n_f
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    den = sum((x - mean_x) ** 2 for x in xs)
    return num / den


def audit_energy_scaling(
    parameterization: Parameterization,
    effects: Sequence[float],
    sigmas: Sequence[float],
    hyperpriors: Mapping[str, object],
    initial_states: Sequence[Sequence[float]],
    *,
    total_time: float,
    step_sizes: Sequence[float],
    seed: int = QUALIFICATION_SEED,
    order_low: float = DEFAULT_SCALING_ORDER_LOW,
    order_high: float = DEFAULT_SCALING_ORDER_HIGH,
) -> EnergyScalingAuditReport:
    """Verify Hamiltonian error |Delta H| scales as O(eps^2) at fixed total time T."""
    param = validate_parameterization(parameterization)
    y_vals, sig_vals = validate_observations(effects, sigmas)
    priors = validate_hyperpriors(hyperpriors)
    clean_t = _require_positive_float(total_time, "total_time")
    clean_seed = _require_positive_int(seed, "seed", minimum=0)
    clean_low = _require_positive_float(order_low, "order_low")
    clean_high = _require_positive_float(order_high, "order_high")
    if clean_low >= clean_high:
        raise ValueError(f"order_low={clean_low} must be < order_high={clean_high}")
    if len(initial_states) == 0:
        raise ValueError("initial_states must be non-empty")
    if len(step_sizes) < 3:
        raise ValueError("step_sizes must contain at least 3 strictly decreasing values")

    clean_steps = [_require_positive_float(s, f"step_sizes[{i}]") for i, s in enumerate(step_sizes)]
    for prev, curr in zip(clean_steps, clean_steps[1:], strict=False):
        if curr >= prev:
            raise ValueError("step_sizes must be strictly decreasing")

    k = len(y_vals)
    val_grad = _make_value_and_grad(param, y_vals, sig_vals, priors)
    rng = random.Random(clean_seed)
    pairs: list[tuple[list[float], list[float]]] = []
    for raw_q0 in initial_states:
        q0 = list(validate_state_vector(raw_q0, k))
        p0 = [rng.gauss(0.0, 1.0) for _ in range(len(q0))]
        pairs.append((q0, p0))

    levels: list[ScalingLevel] = []
    for eps in clean_steps:
        raw_n = clean_t / eps
        n_steps = round(raw_n)
        if n_steps < 1 or abs(raw_n - float(n_steps)) > 1e-6:
            raise ValueError(f"total_time={clean_t} must be an integer multiple of eps={eps}")
        abs_errs: list[float] = []
        for q0, p0 in pairs:
            res = leapfrog_integrate(q0, p0, val_grad, eps=eps, n_steps=n_steps)
            abs_errs.append(res["abs_delta_h"])
        levels.append(
            {
                "eps": eps,
                "n_steps": n_steps,
                "total_time": eps * float(n_steps),
                "mean_abs_delta_h": sum(abs_errs) / float(len(abs_errs)),
                "max_abs_delta_h": max(abs_errs),
            }
        )

    pairwise_orders: list[float] = []
    for coarse, fine in zip(levels, levels[1:], strict=False):
        ratio_eps = coarse["eps"] / fine["eps"]
        ratio_err = coarse["mean_abs_delta_h"] / fine["mean_abs_delta_h"]
        pairwise_orders.append(math.log(ratio_err) / math.log(ratio_eps))

    log_eps = [math.log(lv["eps"]) for lv in levels]
    log_err = [math.log(lv["mean_abs_delta_h"]) for lv in levels]
    fitted_order = _ols_slope(log_eps, log_err)
    asymptotic_order = pairwise_orders[-1]
    passed = clean_low <= fitted_order <= clean_high and clean_low <= asymptotic_order <= clean_high
    return {
        "parameterization": param,
        "total_time": clean_t,
        "levels": levels,
        "pairwise_orders": pairwise_orders,
        "fitted_order": fitted_order,
        "asymptotic_order": asymptotic_order,
        "order_bounds": [clean_low, clean_high],
        "passed": passed,
    }


def run_hmc_diagnostics(
    parameterization: Parameterization,
    effects: Sequence[float],
    sigmas: Sequence[float],
    hyperpriors: Mapping[str, object],
    init_state: Sequence[float],
    *,
    eps: float,
    n_steps: int,
    n_trajectories: int,
    divergence_threshold: float = DEFAULT_DIVERGENCE_THRESHOLD,
    seed: int = QUALIFICATION_SEED,
    reversibility_eps: float = 0.01,
    reversibility_steps: int = 10,
) -> RegimeParameterizationDiagnostics:
    """Run Metropolis-adjusted Leapfrog HMC chain and derivative/reversibility audits."""
    param = validate_parameterization(parameterization)
    y_vals, sig_vals = validate_observations(effects, sigmas)
    priors = validate_hyperpriors(hyperpriors)
    q_cur = list(validate_state_vector(init_state, len(y_vals)))
    clean_eps = _require_positive_float(eps, "eps")
    steps = _require_positive_int(n_steps, "n_steps", minimum=1)
    trajectories = _require_positive_int(n_trajectories, "n_trajectories", minimum=1)
    clean_thresh = _require_positive_float(divergence_threshold, "divergence_threshold")
    clean_seed = _require_positive_int(seed, "seed", minimum=0)

    val_grad = _make_value_and_grad(param, y_vals, sig_vals, priors)
    rng = random.Random(clean_seed)

    divergence_count = 0
    overflow_count = 0
    max_abs_dh = 0.0
    max_finite_dh = 0.0
    acc_sum = 0.0
    min_eta = q_cur[1]

    for _ in range(trajectories):
        p0 = [rng.gauss(0.0, 1.0) for _ in range(len(q_cur))]
        step_res = leapfrog_integrate(
            q_cur,
            p0,
            val_grad,
            eps=clean_eps,
            n_steps=steps,
            divergence_threshold=clean_thresh,
        )
        if step_res["divergent"]:
            divergence_count += 1
        max_abs_dh = max(max_abs_dh, step_res["abs_delta_h"])
        if step_res["overflowed"]:
            overflow_count += 1
            acc_prob = 0.0
        else:
            max_finite_dh = max(max_finite_dh, step_res["abs_delta_h"])
            acc_prob = math.exp(min(0.0, -step_res["delta_h"]))
            if rng.random() < acc_prob:
                q_cur = step_res["q_final"]
                min_eta = min(min_eta, q_cur[1])
        acc_sum += acc_prob

    rev_audit = audit_leapfrog_reversibility(
        param,
        y_vals,
        sig_vals,
        priors,
        [init_state],
        eps=reversibility_eps,
        n_steps=reversibility_steps,
        seed=clean_seed + 101,
    )
    deriv_audit = audit_derivatives(param, y_vals, sig_vals, priors, [init_state])

    return {
        "parameterization": param,
        "eps": clean_eps,
        "n_steps": steps,
        "n_trajectories": trajectories,
        "divergence_threshold": clean_thresh,
        "acceptance_rate": acc_sum / float(trajectories),
        "divergence_count": divergence_count,
        "overflow_count": overflow_count,
        "max_abs_delta_h": max_abs_dh,
        "max_finite_abs_delta_h": max_finite_dh,
        "min_eta_reached": min_eta,
        "reversibility_max_err": rev_audit["reversibility_max_err"],
        "grad_max_abs_err": deriv_audit["grad_max_abs_err"],
        "hessian_max_abs_err": deriv_audit["hessian_max_abs_err"],
        "derivative_audit_passed": bool(deriv_audit["passed"]),
    }


def _diverse_non_centered_points(k_groups: int) -> list[list[float]]:
    configs: list[tuple[float, float, float]] = [
        (0.0, -2.2, 0.25),
        (0.45, -0.75, 0.60),
        (-0.70, 0.15, -0.50),
        (1.10, 0.85, 0.40),
        (-1.25, -1.50, -0.30),
        (0.20, 1.20, 0.75),
    ]
    points: list[list[float]] = []
    for mu, eta, spread in configs:
        zs = [spread * (float(i) - 0.5 * float(k_groups - 1)) for i in range(k_groups)]
        points.append([mu, eta, *zs])
    return points


def select_funnel_winner(
    centered: RegimeParameterizationDiagnostics,
    non_centered: RegimeParameterizationDiagnostics,
) -> Parameterization:
    """Select the better-conditioned parameterization by divergence count, then acceptance rate."""
    if non_centered["divergence_count"] < centered["divergence_count"]:
        return "non_centered"
    if centered["divergence_count"] < non_centered["divergence_count"]:
        return "centered"
    if non_centered["acceptance_rate"] > centered["acceptance_rate"]:
        return "non_centered"
    return "centered"


def _build_funnel_regimes(seed: int) -> tuple[list[FunnelRegimeReport], dict[str, list[float]]]:
    rng = random.Random(seed)

    # Regime 1: Low-information Neal's funnel (sigma_k >> tau).
    low_priors: HyperpriorSpec = {
        "mu_prior_mean": 0.0,
        "mu_prior_sd": 1.0,
        "tau_prior_sd": 1.0,
    }
    low_sigmas = (3.0, 3.5, 2.8, 4.0, 3.2, 3.8, 2.9, 3.6)
    low_y = [0.0 + 0.10 * rng.gauss(0.0, 1.0) + s * rng.gauss(0.0, 1.0) for s in low_sigmas]
    low_init_eta = -1.5
    low_tau0 = math.exp(low_init_eta)
    low_init_thetas = [0.0 + low_tau0 * rng.gauss(0.0, 1.0) for _ in low_sigmas]
    low_init_c = [0.0, low_init_eta, *low_init_thetas]
    low_init_nc = centered_to_non_centered(low_init_c)

    low_cp = run_hmc_diagnostics(
        "centered",
        low_y,
        low_sigmas,
        low_priors,
        low_init_c,
        eps=0.14,
        n_steps=12,
        n_trajectories=200,
        seed=seed + 10,
        reversibility_eps=0.005,
        reversibility_steps=8,
    )
    low_ncp = run_hmc_diagnostics(
        "non_centered",
        low_y,
        low_sigmas,
        low_priors,
        low_init_nc,
        eps=0.14,
        n_steps=12,
        n_trajectories=200,
        seed=seed + 10,
        reversibility_eps=0.005,
        reversibility_steps=8,
    )
    low_winner = select_funnel_winner(low_cp, low_ncp)
    low_passed = (
        low_winner == "non_centered"
        and low_ncp["divergence_count"] == 0
        and low_cp["divergence_count"] > 0
        and low_ncp["reversibility_max_err"] <= DEFAULT_REVERSIBILITY_TOL
        and low_cp["reversibility_max_err"] <= DEFAULT_REVERSIBILITY_TOL
        and low_cp["derivative_audit_passed"]
        and low_ncp["derivative_audit_passed"]
    )

    # Regime 2: High-information data-dominated likelihood (sigma_k << tau).
    high_priors: HyperpriorSpec = {
        "mu_prior_mean": 0.0,
        "mu_prior_sd": 2.0,
        "tau_prior_sd": 1.5,
    }
    high_sigmas = (0.06, 0.07, 0.05, 0.08, 0.06, 0.07, 0.05, 0.06)
    high_y = [0.4 + 1.2 * rng.gauss(0.0, 1.0) + s * rng.gauss(0.0, 1.0) for s in high_sigmas]
    high_init_mu = sum(high_y) / float(len(high_y))
    high_init_eta = 0.2
    high_init_c = [high_init_mu, high_init_eta, *high_y]
    high_init_nc = centered_to_non_centered(high_init_c)

    high_cp = run_hmc_diagnostics(
        "centered",
        high_y,
        high_sigmas,
        high_priors,
        high_init_c,
        eps=0.04,
        n_steps=12,
        n_trajectories=200,
        seed=seed + 20,
        reversibility_eps=0.002,
        reversibility_steps=8,
    )
    high_ncp = run_hmc_diagnostics(
        "non_centered",
        high_y,
        high_sigmas,
        high_priors,
        high_init_nc,
        eps=0.04,
        n_steps=12,
        n_trajectories=200,
        seed=seed + 20,
        reversibility_eps=0.002,
        reversibility_steps=8,
    )
    high_winner = select_funnel_winner(high_cp, high_ncp)
    high_passed = (
        high_winner == "centered"
        and high_cp["divergence_count"] == 0
        and high_ncp["divergence_count"] > 0
        and high_cp["reversibility_max_err"] <= DEFAULT_REVERSIBILITY_TOL
        and high_ncp["reversibility_max_err"] <= DEFAULT_REVERSIBILITY_TOL
        and high_cp["derivative_audit_passed"]
        and high_ncp["derivative_audit_passed"]
    )

    regimes: list[FunnelRegimeReport] = [
        {
            "regime": "low_information_neals_funnel",
            "description": (
                "Weak likelihood (sigma_k >> tau) creates a steep Neal's funnel neck; "
                "non-centered parameterization must eliminate divergences."
            ),
            "expected_winner": "non_centered",
            "observed_winner": low_winner,
            "k_groups": len(low_sigmas),
            "sigma_range": [min(low_sigmas), max(low_sigmas)],
            "centered": low_cp,
            "non_centered": low_ncp,
            "passed": low_passed,
        },
        {
            "regime": "high_information_data_dominated",
            "description": (
                "Strong likelihood (sigma_k << tau) tightly pins theta_k near y_k; "
                "centered parameterization avoids curved ridge divergences."
            ),
            "expected_winner": "centered",
            "observed_winner": high_winner,
            "k_groups": len(high_sigmas),
            "sigma_range": [min(high_sigmas), max(high_sigmas)],
            "centered": high_cp,
            "non_centered": high_ncp,
            "passed": high_passed,
        },
    ]
    fingerprint = {
        "low_sigmas": list(low_sigmas),
        "low_y": low_y,
        "low_init_c": low_init_c,
        "high_sigmas": list(high_sigmas),
        "high_y": high_y,
        "high_init_c": high_init_c,
    }
    return regimes, fingerprint


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationReport:
    """Run deterministic offline T04.08 derivative, Hessian, Leapfrog, and funnel audit."""
    clean_seed = _require_positive_int(seed, "seed", minimum=0)

    base_priors: HyperpriorSpec = {
        "mu_prior_mean": 0.10,
        "mu_prior_sd": 0.80,
        "tau_prior_sd": 0.50,
    }
    base_y = (0.22, -0.14, 0.35, 0.08, -0.05)
    base_sigmas = (0.25, 0.30, 0.28, 0.32, 0.26)
    nc_points = _diverse_non_centered_points(len(base_y))
    c_points = [non_centered_to_centered(pt) for pt in nc_points]

    jac_report = audit_jacobian_equivalence(base_y, base_sigmas, base_priors, nc_points)
    deriv_cp = audit_derivatives("centered", base_y, base_sigmas, base_priors, c_points)
    deriv_ncp = audit_derivatives("non_centered", base_y, base_sigmas, base_priors, nc_points)

    well_nc_states = [
        [0.15, -0.35, 0.30, -0.40, 0.60, -0.20, 0.10],
        [-0.25, 0.10, -0.50, 0.35, -0.15, 0.45, -0.30],
        [0.40, -0.15, 0.20, 0.50, -0.35, -0.25, 0.40],
    ]
    well_c_states = [non_centered_to_centered(pt) for pt in well_nc_states]

    rev_cp = audit_leapfrog_reversibility(
        "centered",
        base_y,
        base_sigmas,
        base_priors,
        well_c_states,
        eps=0.02,
        n_steps=20,
        seed=clean_seed + 1,
    )
    rev_ncp = audit_leapfrog_reversibility(
        "non_centered",
        base_y,
        base_sigmas,
        base_priors,
        well_nc_states,
        eps=0.02,
        n_steps=20,
        seed=clean_seed + 2,
    )

    step_grid = (0.04, 0.02, 0.01, 0.005, 0.0025)
    scale_cp = audit_energy_scaling(
        "centered",
        base_y,
        base_sigmas,
        base_priors,
        well_c_states,
        total_time=0.40,
        step_sizes=step_grid,
        seed=clean_seed + 3,
    )
    scale_ncp = audit_energy_scaling(
        "non_centered",
        base_y,
        base_sigmas,
        base_priors,
        well_nc_states,
        total_time=0.40,
        step_sizes=step_grid,
        seed=clean_seed + 4,
    )

    funnel_regimes, funnel_fp = _build_funnel_regimes(clean_seed)

    all_passed = (
        jac_report["passed"]
        and deriv_cp["passed"]
        and deriv_ncp["passed"]
        and rev_cp["passed"]
        and rev_ncp["passed"]
        and scale_cp["passed"]
        and scale_ncp["passed"]
        and all(reg["passed"] for reg in funnel_regimes)
    )

    input_payload = {
        "seed": clean_seed,
        "base_priors": base_priors,
        "base_y": list(base_y),
        "base_sigmas": list(base_sigmas),
        "nc_points": nc_points,
        "well_nc_states": well_nc_states,
        "step_grid": list(step_grid),
        "funnel": funnel_fp,
    }
    input_sha = hashlib.sha256(
        json.dumps(input_payload, sort_keys=True, allow_nan=False).encode("utf-8")
    ).hexdigest()

    return {
        "schema_version": 1,
        "work_package_id": WORK_PACKAGE_ID,
        "track": TRACK_ID,
        "scope": (
            "Offline T04.08 derivative, Hessian, symplectic Leapfrog HMC, and "
            "centered vs. non-centered Neal's funnel geometry qualification"
        ),
        "promotes_t04_results": False,
        "admits_real_cohorts": False,
        "seed": clean_seed,
        "input_sha256": input_sha,
        "all_checks_passed": all_passed,
        "jacobian_equivalence": jac_report,
        "derivative_audits": {
            "centered": deriv_cp,
            "non_centered": deriv_ncp,
        },
        "reversibility_audits": {
            "centered": rev_cp,
            "non_centered": rev_ncp,
        },
        "energy_scaling_audits": {
            "centered": scale_cp,
            "non_centered": scale_ncp,
        },
        "funnel_regimes": funnel_regimes,
    }


def render_readme(report: QualificationReport) -> str:
    """Render concise MD013 (<= 80-char), MD022, and MD047 compliant Markdown."""
    jac = report["jacobian_equivalence"]
    d_cp = report["derivative_audits"]["centered"]
    d_ncp = report["derivative_audits"]["non_centered"]
    r_cp = report["reversibility_audits"]["centered"]
    r_ncp = report["reversibility_audits"]["non_centered"]
    s_cp = report["energy_scaling_audits"]["centered"]
    s_ncp = report["energy_scaling_audits"]["non_centered"]

    lines = [
        "# T04.08 Derivative, Hessian, and Leapfrog HMC Audit",
        "",
        "Scope: offline synthetic qualification for T04.08 only. This receipt",
        "verifies analytic vs. hyperdual AD vs. finite-difference gradients",
        "and Hessians, centered/non-centered log-Jacobian equivalence,",
        "symplectic Leapfrog time-reversibility, O(eps^2) energy scaling,",
        "and centered vs. non-centered Neal's funnel geometry.",
        "",
        "## Qualification Summary",
        "",
        f"- Work package: `{report['work_package_id']}`.",
        f"- Seed: {report['seed']}.",
        f"- All synthetic checks passed: {report['all_checks_passed']}.",
        f"- Promotes T04.results: {report['promotes_t04_results']}.",
        f"- Admits real cohorts: {report['admits_real_cohorts']}.",
        "- Input SHA-256:",
        f"  `{report['input_sha256']}`",
        "",
        "## Derivative, Hessian, and Symplectic Audits",
        "",
        "| Check | Centered | Non-Centered | Passed |",
        "| --- | --- | --- | --- |",
        (
            f"| AD grad max abs err | {d_cp['ad_grad_max_abs_err']:.3e} | "
            f"{d_ncp['ad_grad_max_abs_err']:.3e} | "
            f"{d_cp['passed'] and d_ncp['passed']} |"
        ),
        (
            f"| AD Hessian max abs err | {d_cp['ad_hessian_max_abs_err']:.3e} | "
            f"{d_ncp['ad_hessian_max_abs_err']:.3e} | "
            f"{d_cp['passed'] and d_ncp['passed']} |"
        ),
        (
            f"| FD grad max abs err | {d_cp['fd_grad_max_abs_err']:.3e} | "
            f"{d_ncp['fd_grad_max_abs_err']:.3e} | "
            f"{d_cp['passed'] and d_ncp['passed']} |"
        ),
        (
            f"| FD Hessian max abs err | {d_cp['fd_hessian_max_abs_err']:.3e} | "
            f"{d_ncp['fd_hessian_max_abs_err']:.3e} | "
            f"{d_cp['passed'] and d_ncp['passed']} |"
        ),
        (
            f"| Leapfrog reversibility err | {r_cp['reversibility_max_err']:.3e} | "
            f"{r_ncp['reversibility_max_err']:.3e} | "
            f"{r_cp['passed'] and r_ncp['passed']} |"
        ),
        (
            f"| O(eps^2) fitted order | {s_cp['fitted_order']:.4f} | "
            f"{s_ncp['fitted_order']:.4f} | "
            f"{s_cp['passed'] and s_ncp['passed']} |"
        ),
        (
            f"| O(eps^2) asymptotic order | {s_cp['asymptotic_order']:.4f} | "
            f"{s_ncp['asymptotic_order']:.4f} | "
            f"{s_cp['passed'] and s_ncp['passed']} |"
        ),
        "",
        "Centered vs. non-centered log-Jacobian parity max abs error:",
        f"`{jac['max_abs_err']:.3e}` (passed: {jac['passed']}).",
        "",
        "## Neal's Funnel Regime Diagnostics",
    ]

    for reg in report["funnel_regimes"]:
        cp = reg["centered"]
        ncp = reg["non_centered"]
        lines.extend(
            [
                "",
                f"### {reg['regime']}",
                "",
                f"- Expected winner: `{reg['expected_winner']}`.",
                f"- Observed winner: `{reg['observed_winner']}`.",
                f"- Regime passed: {reg['passed']}.",
                "",
                "| Metric | Centered | Non-Centered |",
                "| --- | --- | --- |",
                f"| Acceptance rate | {cp['acceptance_rate']:.4f} | {ncp['acceptance_rate']:.4f} |",
                (
                    f"| Divergences | {cp['divergence_count']}/{cp['n_trajectories']} | "
                    f"{ncp['divergence_count']}/{ncp['n_trajectories']} |"
                ),
                f"| Overflow aborts | {cp['overflow_count']} | {ncp['overflow_count']} |",
                (
                    f"| Max abs Delta H | {cp['max_abs_delta_h']:.3e} | "
                    f"{ncp['max_abs_delta_h']:.3e} |"
                ),
                f"| Min eta reached | {cp['min_eta_reached']:.3f} | {ncp['min_eta_reached']:.3f} |",
                (
                    f"| Reversibility err | {cp['reversibility_max_err']:.3e} | "
                    f"{ncp['reversibility_max_err']:.3e} |"
                ),
                (
                    f"| Grad max abs err | {cp['grad_max_abs_err']:.3e} | "
                    f"{ncp['grad_max_abs_err']:.3e} |"
                ),
                (
                    f"| Hessian max abs err | {cp['hessian_max_abs_err']:.3e} | "
                    f"{ncp['hessian_max_abs_err']:.3e} |"
                ),
                (
                    f"| Derivative audit passed | {cp['derivative_audit_passed']} | "
                    f"{ncp['derivative_audit_passed']} |"
                ),
            ]
        )

    lines.extend(
        [
            "",
            "## Governance Boundary",
            "",
            "Synthetic scenarios qualify offline T04.08 derivative, Hessian,",
            "and Leapfrog HMC geometry checks only. This bundle does not",
            "admit real cohorts, activate E5 on patient data, or promote",
            "T04.results.",
            "",
        ]
    )
    return "\n".join(lines)


def _write_output_file(path: Path, content: str, *, overwrite: bool) -> None:
    if path.is_symlink():
        raise FileExistsError(f"Refusing to write through symlink: {path}")
    if path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists (pass --overwrite to replace): {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for offline T04.08 derivative, Hessian, and HMC audit."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-json",
        type=Path,
        default=None,
        help="Optional path to write deterministic qualification summary JSON.",
    )
    parser.add_argument(
        "--output-md",
        type=Path,
        default=None,
        help="Optional path to write deterministic qualification Markdown summary.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Return exit code 0 only if all derivative, Hessian, and HMC checks pass.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting existing --output-json / --output-md files.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=QUALIFICATION_SEED,
        help="Deterministic PRNG seed for synthetic qualification scenarios.",
    )
    args = parser.parse_args(argv)

    report = run_qualification_suite(seed=int(args.seed))
    if args.output_json is not None:
        _write_output_file(
            Path(args.output_json),
            json.dumps(report, indent=2, allow_nan=False) + "\n",
            overwrite=bool(args.overwrite),
        )
    if args.output_md is not None:
        _write_output_file(
            Path(args.output_md),
            render_readme(report),
            overwrite=bool(args.overwrite),
        )

    print(
        json.dumps(
            {
                "work_package_id": report["work_package_id"],
                "track": report["track"],
                "seed": report["seed"],
                "all_checks_passed": report["all_checks_passed"],
                "promotes_t04_results": report["promotes_t04_results"],
                "admits_real_cohorts": report["admits_real_cohorts"],
            },
            allow_nan=False,
        )
    )
    if args.check and not report["all_checks_passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
