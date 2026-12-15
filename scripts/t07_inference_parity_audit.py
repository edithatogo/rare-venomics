#!/usr/bin/env python3
"""Offline T07.04 moderated linear-model inference parity qualification harness.

Implements an exact pure-Python (stdlib-only) limma-equivalent moderated
empirical-Bayes reference engine (OLS via column-pivoted Householder QR,
Smyth 2004 fitFDist prior estimation with finite and infinite d0 handling,
limma::eBayes pooled residual-df capping df_total = min(df_residual + d0,
df_pooled), exact Student-t p-values, and full-family Benjamini-Hochberg FDR
retaining held/missing probes in the multiplicity denominator), a fail-closed
parity comparator validating all active/held inference fields against
configurable tolerance envelopes, and a deterministic offline qualification
suite anchored to pinned native R/Bioconductor limma oracle fixtures.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import random
import statistics
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeGuard, cast

SCHEMA_VERSION = 1
WORK_PACKAGE_ID = "WP-T07-INFERENCE-PARITY-01"
MILESTONE_ID = "T07.selected_backend"
BASE_REVISION = "acff81187f583a468b25f25f383148b44ec2cdd0"
BRANCH_NAME = "feat/t07-inference-parity-20261215"
DEFAULT_SEED = 20261215

DEFAULT_LIMMA_FIXTURES_PATH = (
    Path(__file__).resolve().parent.parent
    / "research"
    / "qualification"
    / "t07-inference-parity-2026-12-15"
    / "limma_reference_fixtures.json"
)
EXPECTED_LIMMA_FIXTURES_SHA256 = "d1c3681de83ae94df50c06b22add194f061626cef0c99f6b1d8e0f3f76572d1d"

ACTIVE_STATUS = "active"
HELD_STATUS = "held"
VALID_STATUSES: frozenset[str] = frozenset({ACTIVE_STATUS, HELD_STATUS})
HOLD_INSUFFICIENT_DF = "insufficient_residual_df"
HOLD_RANK_DEFICIENT = "rank_deficient_observed_design"

NUMERIC_FEATURE_FIELDS: tuple[str, ...] = (
    "df_residual",
    "logfc",
    "stdev_unscaled",
    "s2_residual",
    "s2_post",
    "df_total",
    "t_stat",
    "p_value",
    "q_bh",
)


@dataclass(frozen=True)
class ParityViolation:
    """Single deterministic structural or contract violation."""

    code: str
    location: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "location": self.location,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class ParityTolerances:
    """Configurable fail-closed tolerance envelope for engine parity."""

    max_abs_df_residual: float = 0.0
    max_abs_logfc: float = 1e-10
    max_abs_stdev_unscaled: float = 1e-10
    max_abs_s2_residual: float = 1e-10
    max_abs_s2_post: float = 1e-10
    max_abs_df_total: float = 1e-8
    max_abs_t: float = 1e-8
    max_abs_p: float = 1e-8
    max_abs_q: float = 1e-8
    d0_rel_error: float = 1e-8
    s0_sq_rel_error: float = 1e-8
    min_spearman_t: float = 0.999999
    min_top_k_concordance: float = 1.0
    min_rejection_jaccard: float = 1.0
    alpha: float = 0.05
    top_k: int = 10

    def validate(self) -> None:
        """Fail closed if any tolerance threshold is invalid."""
        non_neg = (
            ("max_abs_df_residual", self.max_abs_df_residual),
            ("max_abs_logfc", self.max_abs_logfc),
            ("max_abs_stdev_unscaled", self.max_abs_stdev_unscaled),
            ("max_abs_s2_residual", self.max_abs_s2_residual),
            ("max_abs_s2_post", self.max_abs_s2_post),
            ("max_abs_df_total", self.max_abs_df_total),
            ("max_abs_t", self.max_abs_t),
            ("max_abs_p", self.max_abs_p),
            ("max_abs_q", self.max_abs_q),
            ("d0_rel_error", self.d0_rel_error),
            ("s0_sq_rel_error", self.s0_sq_rel_error),
        )
        for name, val in non_neg:
            if not _is_finite_real(val) or val < 0.0:
                raise ValueError(f"Tolerance {name} must be a finite non-negative float")
        for name, val in (
            ("min_spearman_t", self.min_spearman_t),
            ("min_top_k_concordance", self.min_top_k_concordance),
            ("min_rejection_jaccard", self.min_rejection_jaccard),
        ):
            if not _is_finite_real(val) or not (-1.0 <= val <= 1.0):
                raise ValueError(f"Tolerance {name} must lie in [-1, 1]")
        if not _is_finite_real(self.alpha) or not (0.0 < self.alpha <= 1.0):
            raise ValueError("Tolerance alpha must lie in (0, 1]")
        if isinstance(self.top_k, bool) or self.top_k < 1:
            raise ValueError("Tolerance top_k must be an integer >= 1")

    def to_dict(self) -> dict[str, Any]:
        return {
            "alpha": self.alpha,
            "d0_rel_error": self.d0_rel_error,
            "max_abs_df_residual": self.max_abs_df_residual,
            "max_abs_df_total": self.max_abs_df_total,
            "max_abs_logfc": self.max_abs_logfc,
            "max_abs_p": self.max_abs_p,
            "max_abs_q": self.max_abs_q,
            "max_abs_s2_post": self.max_abs_s2_post,
            "max_abs_s2_residual": self.max_abs_s2_residual,
            "max_abs_stdev_unscaled": self.max_abs_stdev_unscaled,
            "max_abs_t": self.max_abs_t,
            "min_rejection_jaccard": self.min_rejection_jaccard,
            "min_spearman_t": self.min_spearman_t,
            "min_top_k_concordance": self.min_top_k_concordance,
            "s0_sq_rel_error": self.s0_sq_rel_error,
            "top_k": self.top_k,
        }


@dataclass(frozen=True)
class PriorEstimate:
    """Empirical-Bayes scaled inverse-chi-square variance prior (d0, s0^2)."""

    d0: float
    s0_sq: float

    @property
    def d0_is_infinite(self) -> bool:
        return math.isinf(self.d0)

    def to_dict(self) -> dict[str, Any]:
        return {
            "d0": _encode_pos_float_or_inf(self.d0),
            "d0_is_infinite": self.d0_is_infinite,
            "s0_sq": self.s0_sq,
        }


@dataclass(frozen=True)
class ProbeInferenceRow:
    """Per-probe moderated linear-model inference record."""

    feature_id: str
    status: str
    hold_reason: str | None
    n_obs: int
    df_residual: int | None
    logfc: float | None
    stdev_unscaled: float | None
    s2_residual: float | None
    s2_post: float | None
    df_total: float | None
    t_stat: float | None
    p_value: float | None
    q_bh: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "df_residual": self.df_residual,
            "df_total": self.df_total,
            "feature_id": self.feature_id,
            "hold_reason": self.hold_reason,
            "logfc": self.logfc,
            "n_obs": self.n_obs,
            "p_value": self.p_value,
            "q_bh": self.q_bh,
            "s2_post": self.s2_post,
            "s2_residual": self.s2_residual,
            "status": self.status,
            "stdev_unscaled": self.stdev_unscaled,
            "t_stat": self.t_stat,
        }


@dataclass(frozen=True)
class EngineResult:
    """Complete moderated empirical-Bayes inference output for a feature family."""

    engine_name: str
    n_samples: int
    n_covariates: int
    n_total: int
    n_active: int
    n_held: int
    bh_denominator: int
    prior: PriorEstimate
    features: tuple[ProbeInferenceRow, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "bh_denominator": self.bh_denominator,
            "engine_name": self.engine_name,
            "features": [row.to_dict() for row in self.features],
            "n_active": self.n_active,
            "n_covariates": self.n_covariates,
            "n_held": self.n_held,
            "n_samples": self.n_samples,
            "n_total": self.n_total,
            "prior": self.prior.to_dict(),
            "schema_version": SCHEMA_VERSION,
        }


@dataclass(frozen=True)
class _ActiveRowValues:
    """Validated numeric fields for one active probe inference record."""

    df_residual: float
    logfc: float
    stdev_unscaled: float
    s2_residual: float
    s2_post: float
    df_total: float
    t_stat: float
    p_value: float
    q_bh: float


def _is_finite_real(value: Any) -> TypeGuard[int | float]:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _encode_pos_float_or_inf(value: float) -> float | str:
    if math.isinf(value) and value > 0.0:
        return "inf"
    return value


def _decode_pos_float_or_inf(value: Any) -> float | None:
    if value == "inf":
        return math.inf
    if _is_finite_real(value):
        num = float(value)
        return num if num > 0.0 else None
    return None


# ---------------------------------------------------------------------------
# Pure-Python Special Functions (Smyth 2004 limma::fitFDist & Student-t CDF)
# ---------------------------------------------------------------------------


def digamma(x: float) -> float:
    """Compute digamma psi(x) for finite x > 0 using recurrence + Euler-Maclaurin."""
    if not _is_finite_real(x) or x <= 0.0:
        raise ValueError(f"digamma requires finite x > 0, got {x!r}")
    val = float(x)
    result = 0.0
    while val < 8.0:
        result -= 1.0 / val
        val += 1.0
    inv = 1.0 / val
    inv2 = inv * inv
    series = 1.0 / 12.0 - inv2 * (
        1.0 / 120.0
        - inv2
        * (
            1.0 / 252.0
            - inv2
            * (1.0 / 240.0 - inv2 * (1.0 / 132.0 - inv2 * (691.0 / 32760.0 - inv2 * (1.0 / 12.0))))
        )
    )
    return result + math.log(val) - 0.5 * inv - inv2 * series


def trigamma(x: float) -> float:
    """Compute trigamma psi_1(x) for finite x > 0 using recurrence + Euler-Maclaurin."""
    if not _is_finite_real(x) or x <= 0.0:
        raise ValueError(f"trigamma requires finite x > 0, got {x!r}")
    val = float(x)
    result = 0.0
    while val < 8.0:
        result += 1.0 / (val * val)
        val += 1.0
    inv = 1.0 / val
    inv2 = inv * inv
    series = 1.0 / 6.0 - inv2 * (
        1.0 / 30.0
        - inv2
        * (
            1.0 / 42.0
            - inv2
            * (1.0 / 30.0 - inv2 * (5.0 / 66.0 - inv2 * (691.0 / 2730.0 - inv2 * (7.0 / 6.0))))
        )
    )
    return result + inv + 0.5 * inv2 + inv2 * inv * series


def tetragamma(x: float) -> float:
    """Compute tetragamma psi_2(x) = d/dx trigamma(x) for finite x > 0."""
    if not _is_finite_real(x) or x <= 0.0:
        raise ValueError(f"tetragamma requires finite x > 0, got {x!r}")
    val = float(x)
    result = 0.0
    while val < 8.0:
        result -= 2.0 / (val * val * val)
        val += 1.0
    inv = 1.0 / val
    inv2 = inv * inv
    series = 0.5 - inv2 * (
        1.0 / 6.0
        - inv2
        * (
            1.0 / 6.0
            - inv2
            * (3.0 / 10.0 - inv2 * (5.0 / 6.0 - inv2 * (691.0 / 210.0 - inv2 * (35.0 / 2.0))))
        )
    )
    return result - inv2 - inv2 * inv - inv2 * inv2 * series


def inv_trigamma(y: float) -> float:
    """Solve trigamma(x) = y for x > 0 via safeguarded Newton-bisection."""
    if not _is_finite_real(y) or y <= 0.0:
        raise ValueError(f"inv_trigamma requires finite y > 0, got {y!r}")
    target = float(y)
    if target > 1e7:
        return 1.0 / math.sqrt(target)
    if target < 1e-7:
        return 1.0 / target + 0.5

    # Analytical strict bracket from 1/x + 1/(2x^2) < trigamma(x) < 1/x + 1/x^2
    lo = 0.5 / (target + math.sqrt(target))
    hi = 1.0 / target + 1.0 / math.sqrt(target) + 1.0
    x = 1.0 / target if target < 1.0 else 1.0 / math.sqrt(target)
    if not (lo < x < hi):  # pragma: no cover
        x = 0.5 * (lo + hi)

    for _ in range(100):
        tri = trigamma(x)
        diff = tri - target
        if abs(diff) <= 1e-14 * target:
            return x
        if diff > 0.0:
            lo = x
        else:
            hi = x
        tetra = tetragamma(x)
        # Safeguarded Newton step on h(x) = 1/trigamma(x) - 1/target
        candidate = x + tri * (1.0 - tri / target) / tetra
        x = candidate if lo < candidate < hi else 0.5 * (lo + hi)
    return x  # pragma: no cover


def _clamp_nonzero(val: float, floor: float = 1e-300) -> float:
    """Guard Lentz continued-fraction denominators against exact underflow."""
    return floor if abs(val) < floor else val


def _betacf(a: float, b: float, x: float) -> float:
    """Evaluate regularized incomplete beta continued fraction via modified Lentz."""
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 / _clamp_nonzero(1.0 - qab * x / qap)
    h = d
    for m in range(1, 301):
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
        if abs(delta - 1.0) <= 1e-15:
            return h
    return h  # pragma: no cover


def regularized_incomplete_beta(x: float, a: float, b: float) -> float:
    """Compute regularized incomplete beta function I_x(a, b)."""
    if not _is_finite_real(x) or not (0.0 <= x <= 1.0):
        raise ValueError(f"x must lie in [0, 1], got {x!r}")
    if not _is_finite_real(a) or a <= 0.0 or not _is_finite_real(b) or b <= 0.0:
        raise ValueError(f"a and b must be finite positive floats, got ({a!r}, {b!r})")
    if x == 0.0:
        return 0.0
    if x == 1.0:
        return 1.0
    log_bt = (
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    )
    front = math.exp(log_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        val = front * _betacf(a, b, x) / a
    else:
        val = 1.0 - front * _betacf(b, a, 1.0 - x) / b
    return min(1.0, max(0.0, val))


def student_t_two_sided_pvalue(t_stat: float, df: float) -> float:
    """Compute exact two-sided Student-t p-value (asymptotic normal when df == inf)."""
    if not _is_finite_real(t_stat):
        raise ValueError(f"t_stat must be finite, got {t_stat!r}")
    if isinstance(df, bool) or math.isnan(df) or df <= 0.0:
        raise ValueError(f"df must be positive or +inf, got {df!r}")
    if math.isinf(df):
        return math.erfc(abs(t_stat) / math.sqrt(2.0))
    if t_stat == 0.0:
        return 1.0
    t2 = t_stat * t_stat
    denom = df + t2
    x = df / denom
    a = 0.5 * df
    b = 0.5
    if x < (a + 1.0) / (a + b + 2.0):
        return regularized_incomplete_beta(x, a, b)
    # Use exact y = t^2 / (df + t^2) to avoid cancellation in 1 - df / (df + t^2)
    y = t2 / denom
    return min(1.0, max(0.0, 1.0 - regularized_incomplete_beta(y, b, a)))


# ---------------------------------------------------------------------------
# Pure-Python Column-Pivoted Householder QR Linear Algebra
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _QRFactorization:
    """Column-pivoted Householder QR factorization of an m x p matrix."""

    m: int
    p: int
    rank: int
    perm: tuple[int, ...]
    cols: tuple[tuple[float, ...], ...]
    reflectors: tuple[tuple[int, tuple[float, ...], float], ...]


def _qr_decompose(matrix: Sequence[Sequence[float]]) -> _QRFactorization:
    """Compute column-pivoted Householder QR factorization and numerical rank."""
    m = len(matrix)
    p = len(matrix[0])
    cols: list[list[float]] = [[float(matrix[i][j]) for i in range(m)] for j in range(p)]
    perm: list[int] = list(range(p))
    reflectors: list[tuple[int, tuple[float, ...], float]] = []

    k_limit = min(m, p)
    for k in range(k_limit):
        best_j = k
        best_norm_sq = -1.0
        for j in range(k, p):
            norm_sq = sum(cols[j][i] * cols[j][i] for i in range(k, m))
            if norm_sq > best_norm_sq:
                best_norm_sq = norm_sq
                best_j = j
        if best_j != k:
            cols[k], cols[best_j] = cols[best_j], cols[k]
            perm[k], perm[best_j] = perm[best_j], perm[k]

        col_norm = math.sqrt(max(0.0, best_norm_sq))
        if col_norm == 0.0:
            break
        x0 = cols[k][k]
        alpha = -math.copysign(col_norm, x0)
        v = [0.0] * (m - k)
        v[0] = x0 - alpha
        for i in range(k + 1, m):
            v[i - k] = cols[k][i]
        v_norm_sq = sum(val * val for val in v)
        beta = 2.0 / v_norm_sq

        cols[k][k] = alpha
        for i in range(k + 1, m):
            cols[k][i] = 0.0

        for j in range(k + 1, p):
            dot = sum(v[i - k] * cols[j][i] for i in range(k, m))
            scale = beta * dot
            for i in range(k, m):
                cols[j][i] -= scale * v[i - k]

        reflectors.append((k, tuple(v), beta))

    r_diag = [abs(cols[j][j]) for j in range(k_limit)]
    max_diag = r_diag[0] if r_diag else 0.0
    if max_diag == 0.0:
        rank = 0
    else:
        tol = max(1e-12, 1e-10 * max_diag)
        rank = sum(1 for d in r_diag if d > tol)

    return _QRFactorization(
        m=m,
        p=p,
        rank=rank,
        perm=tuple(perm),
        cols=tuple(tuple(col) for col in cols),
        reflectors=tuple(reflectors),
    )


def _solve_ols_and_contrast_se(
    qr: _QRFactorization,
    x_obs: Sequence[Sequence[float]],
    y_obs: Sequence[float],
    contrast: Sequence[float],
) -> tuple[list[float], float, float]:
    """Solve OLS beta_hat, residual variance s2, and unscaled contrast SE."""
    m = qr.m
    p = qr.p
    qty = [float(val) for val in y_obs]
    for k, v, beta in qr.reflectors:
        dot = sum(v[i - k] * qty[i] for i in range(k, m))
        scale = beta * dot
        for i in range(k, m):
            qty[i] -= scale * v[i - k]

    z = [0.0] * p
    for i in range(p - 1, -1, -1):
        rhs = qty[i] - sum(qr.cols[j][i] * z[j] for j in range(i + 1, p))
        z[i] = rhs / qr.cols[i][i]

    beta_hat = [0.0] * p
    for j in range(p):
        beta_hat[qr.perm[j]] = z[j]

    rss = 0.0
    for i in range(m):
        fitted = sum(x_obs[i][j] * beta_hat[j] for j in range(p))
        resid = y_obs[i] - fitted
        rss += resid * resid
    s2 = rss / float(m - p)

    # Solve R^T w = P^T c where (R^T)[i][j] = R[j][i] = qr.cols[i][j]
    w = [0.0] * p
    for i in range(p):
        rhs = contrast[qr.perm[i]] - sum(qr.cols[i][j] * w[j] for j in range(i))
        w[i] = rhs / qr.cols[i][i]
    stdev_unscaled = math.sqrt(sum(val * val for val in w))
    return beta_hat, s2, stdev_unscaled


# ---------------------------------------------------------------------------
# Smyth (2004) limma::fitFDist + Full-Family BH + Moderated Linear Model
# ---------------------------------------------------------------------------


def fit_f_dist(s2_values: Sequence[float], df_values: Sequence[float]) -> PriorEstimate:
    """Estimate empirical-Bayes prior (d0, s0^2) matching Smyth (2004) / limma::fitFDist."""
    n = len(s2_values)
    if n != len(df_values):
        raise ValueError("s2_values and df_values must have equal length")
    if n < 2:
        raise ValueError("fit_f_dist requires at least 2 active probes")

    clean_s2: list[float] = []
    clean_df: list[float] = []
    for idx in range(n):
        s2_v = s2_values[idx]
        df_v = df_values[idx]
        if not _is_finite_real(s2_v) or s2_v < 0.0:
            raise ValueError(f"Invalid residual variance at index {idx}: {s2_v!r}")
        if not _is_finite_real(df_v) or df_v <= 0.0:
            raise ValueError(f"Invalid residual df at index {idx}: {df_v!r}")
        clean_s2.append(float(s2_v))
        clean_df.append(float(df_v))

    # Match limma::fitFDist zero-variance floor offset
    med = statistics.median(clean_s2)
    scale_base = med if med > 0.0 else 1.0
    floor = 1e-5 * scale_base
    adj_s2 = [max(v, floor) for v in clean_s2]

    e_vals = [
        math.log(v) + math.log(0.5 * d) - digamma(0.5 * d)
        for v, d in zip(adj_s2, clean_df, strict=True)
    ]
    e_mean = sum(e_vals) / float(n)
    e_var = sum((val - e_mean) ** 2 for val in e_vals) / float(n - 1)
    mean_tri = sum(trigamma(0.5 * d) for d in clean_df) / float(n)
    ev = e_var - mean_tri

    if ev <= 0.0:
        d0 = math.inf
        s0_sq = sum(adj_s2) / float(n)
    else:
        d0 = 2.0 * inv_trigamma(ev)
        s0_sq = math.exp(e_mean + digamma(0.5 * d0) - math.log(0.5 * d0))
    return PriorEstimate(d0=d0, s0_sq=s0_sq)


def benjamini_hochberg_full_family(
    active_pvalues: Sequence[tuple[str, float]],
    n_family: int,
) -> dict[str, float]:
    """Compute exact full-family Benjamini-Hochberg q-values without shrinking denominator."""
    if isinstance(n_family, bool) or n_family < len(active_pvalues) or n_family < 1:
        raise ValueError(
            f"n_family ({n_family}) must be >= len(active_pvalues) ({len(active_pvalues)}) and >= 1"
        )
    if not active_pvalues:
        return {}
    ordered = sorted(active_pvalues, key=lambda item: (item[1], item[0]))
    m = len(ordered)
    q_ordered = [0.0] * m
    running_min = 1.0
    for idx in range(m - 1, -1, -1):
        rank = idx + 1
        p_val = ordered[idx][1]
        raw_q = p_val * float(n_family) / float(rank)
        running_min = min(running_min, raw_q)
        q_ordered[idx] = min(1.0, max(0.0, running_min))
    return {ordered[idx][0]: q_ordered[idx] for idx in range(m)}


def fit_moderated_linear_model(
    sample_ids: Sequence[str],
    design_matrix: Sequence[Sequence[float]],
    contrast: Sequence[float],
    features: Sequence[tuple[str, Sequence[float | None]]],
    *,
    design_sample_ids: Sequence[str] | None = None,
    engine_name: str = "reference_limma_eb",
) -> EngineResult:
    """Fit exact pure-Python limma-equivalent moderated linear model (fail-closed)."""
    if not sample_ids:
        raise ValueError("sample_ids must be non-empty")
    seen_samples: set[str] = set()
    clean_sample_ids: list[str] = []
    for sid in sample_ids:
        if not sid.strip():
            raise ValueError("sample_ids must contain non-empty strings")
        if sid in seen_samples:
            raise ValueError(f"Duplicate sample_id: {sid}")
        seen_samples.add(sid)
        clean_sample_ids.append(sid)

    n_samples = len(clean_sample_ids)
    if design_sample_ids is not None and list(design_sample_ids) != clean_sample_ids:
        raise ValueError("design_sample_ids do not match matrix sample_ids in order")

    if len(design_matrix) != n_samples:
        raise ValueError(
            f"Design matrix row count ({len(design_matrix)}) != n_samples ({n_samples})"
        )
    p = len(design_matrix[0]) if design_matrix else 0
    if p < 1:
        raise ValueError("Design matrix must have at least 1 column")

    clean_design: list[list[float]] = []
    for row_idx, row in enumerate(design_matrix):
        if len(row) != p:
            raise ValueError(f"Design matrix row {row_idx} has length {len(row)}, expected {p}")
        parsed_row: list[float] = []
        for col_idx, val in enumerate(row):
            if not _is_finite_real(val):
                raise ValueError(
                    f"Non-finite design matrix value at ({row_idx}, {col_idx}): {val!r}"
                )
            parsed_row.append(float(val))
        clean_design.append(parsed_row)

    if len(contrast) != p:
        raise ValueError(f"Contrast length ({len(contrast)}) != design columns ({p})")
    clean_contrast: list[float] = []
    for idx, val in enumerate(contrast):
        if not _is_finite_real(val):
            raise ValueError(f"Non-finite contrast value at index {idx}: {val!r}")
        clean_contrast.append(float(val))
    if sum(val * val for val in clean_contrast) == 0.0:
        raise ValueError("Contrast vector must be non-zero")

    if n_samples <= p:
        raise ValueError(f"Full design matrix has non-positive residual df ({n_samples - p})")
    full_qr = _qr_decompose(clean_design)
    if full_qr.rank < p:
        raise ValueError(f"Design matrix is rank-deficient (rank={full_qr.rank} < p={p})")

    if not features:
        raise ValueError("features must be non-empty")

    seen_features: set[str] = set()
    staged_rows: list[dict[str, Any]] = []
    active_indices: list[int] = []
    active_s2: list[float] = []
    active_df: list[float] = []

    for feat_id, obs_row in features:
        if not feat_id.strip():
            raise ValueError("feature_id must be a non-empty string")
        if feat_id in seen_features:
            raise ValueError(f"Duplicate feature_id in feature matrix: {feat_id}")
        seen_features.add(feat_id)
        if len(obs_row) != n_samples:
            raise ValueError(
                f"Feature {feat_id} observation length ({len(obs_row)}) != n_samples ({n_samples})"
            )

        obs_idx: list[int] = []
        y_obs: list[float] = []
        for sample_i, raw_v in enumerate(obs_row):
            if raw_v is None:
                continue
            if not _is_finite_real(raw_v):
                raise ValueError(
                    f"Non-finite observation for feature {feat_id} sample {sample_i}: {raw_v!r}"
                )
            obs_idx.append(sample_i)
            y_obs.append(float(raw_v))

        n_obs = len(obs_idx)
        df_g = n_obs - p
        if df_g <= 0:
            staged_rows.append(
                {
                    "feature_id": feat_id,
                    "status": HELD_STATUS,
                    "hold_reason": HOLD_INSUFFICIENT_DF,
                    "n_obs": n_obs,
                }
            )
            continue

        x_obs = [clean_design[i] for i in obs_idx]
        obs_qr = full_qr if n_obs == n_samples else _qr_decompose(x_obs)
        if obs_qr.rank < p:
            staged_rows.append(
                {
                    "feature_id": feat_id,
                    "status": HELD_STATUS,
                    "hold_reason": HOLD_RANK_DEFICIENT,
                    "n_obs": n_obs,
                }
            )
            continue

        beta_hat, s2_g, stdev_unscaled = _solve_ols_and_contrast_se(
            obs_qr, x_obs, y_obs, clean_contrast
        )
        logfc = sum(c_j * b_j for c_j, b_j in zip(clean_contrast, beta_hat, strict=True))
        active_indices.append(len(staged_rows))
        active_s2.append(s2_g)
        active_df.append(float(df_g))
        staged_rows.append(
            {
                "feature_id": feat_id,
                "status": ACTIVE_STATUS,
                "hold_reason": None,
                "n_obs": n_obs,
                "df_residual": df_g,
                "logfc": logfc,
                "stdev_unscaled": stdev_unscaled,
                "s2_residual": s2_g,
            }
        )

    if len(active_indices) < 2:
        raise ValueError(
            f"Insufficient active probes ({len(active_indices)}) for empirical-Bayes moderation"
        )

    prior = fit_f_dist(active_s2, active_df)
    # Match limma::eBayes: df.total = pmin(df.residual + df.prior, sum(df.residual))
    df_pooled = sum(active_df)
    active_pvalues: list[tuple[str, float]] = []
    for row_idx in active_indices:
        row = staged_rows[row_idx]
        df_g_f = float(row["df_residual"])
        s2_g_f = float(row["s2_residual"])
        if prior.d0_is_infinite:
            s2_post = prior.s0_sq
            df_total = df_pooled
        else:
            s2_post = (prior.d0 * prior.s0_sq + df_g_f * s2_g_f) / (prior.d0 + df_g_f)
            df_total = min(prior.d0 + df_g_f, df_pooled)
        t_stat = float(row["logfc"]) / (float(row["stdev_unscaled"]) * math.sqrt(s2_post))
        p_val = student_t_two_sided_pvalue(t_stat, df_total)
        row["s2_post"] = s2_post
        row["df_total"] = df_total
        row["t_stat"] = t_stat
        row["p_value"] = p_val
        active_pvalues.append((str(row["feature_id"]), p_val))

    n_total = len(staged_rows)
    q_map = benjamini_hochberg_full_family(active_pvalues, n_family=n_total)

    final_rows: list[ProbeInferenceRow] = []
    for row in staged_rows:
        if row["status"] == HELD_STATUS:
            final_rows.append(
                ProbeInferenceRow(
                    feature_id=str(row["feature_id"]),
                    status=HELD_STATUS,
                    hold_reason=str(row["hold_reason"]),
                    n_obs=int(row["n_obs"]),
                    df_residual=None,
                    logfc=None,
                    stdev_unscaled=None,
                    s2_residual=None,
                    s2_post=None,
                    df_total=None,
                    t_stat=None,
                    p_value=None,
                    q_bh=None,
                )
            )
        else:
            fid = str(row["feature_id"])
            final_rows.append(
                ProbeInferenceRow(
                    feature_id=fid,
                    status=ACTIVE_STATUS,
                    hold_reason=None,
                    n_obs=int(row["n_obs"]),
                    df_residual=int(row["df_residual"]),
                    logfc=float(row["logfc"]),
                    stdev_unscaled=float(row["stdev_unscaled"]),
                    s2_residual=float(row["s2_residual"]),
                    s2_post=float(row["s2_post"]),
                    df_total=float(row["df_total"]),
                    t_stat=float(row["t_stat"]),
                    p_value=float(row["p_value"]),
                    q_bh=q_map[fid],
                )
            )

    n_active = len(active_indices)
    return EngineResult(
        engine_name=engine_name,
        n_samples=n_samples,
        n_covariates=p,
        n_total=n_total,
        n_active=n_active,
        n_held=n_total - n_active,
        bh_denominator=n_total,
        prior=prior,
        features=tuple(final_rows),
    )


# ---------------------------------------------------------------------------
# Parity Comparator & Tolerance-Envelope Auditor
# ---------------------------------------------------------------------------


def _average_ranks(values: Sequence[float]) -> list[float]:
    """Compute tie-aware 1-based midranks for Spearman correlation."""
    n = len(values)
    order = sorted(range(n), key=lambda idx: values[idx])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i + 1
        while j < n and values[order[j]] == values[order[i]]:
            j += 1
        midrank = 0.5 * (i + j - 1) + 1.0
        for k in range(i, j):
            ranks[order[k]] = midrank
        i = j
    return ranks


def spearman_correlation(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Compute tie-aware Spearman rank correlation."""
    n = len(xs)
    if n < 2:
        return 1.0 if xs == ys else 0.0
    rx = _average_ranks(xs)
    ry = _average_ranks(ys)
    mx = sum(rx) / float(n)
    my = sum(ry) / float(n)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    dx = sum((a - mx) ** 2 for a in rx)
    dy = sum((b - my) ** 2 for b in ry)
    if dx == 0.0 and dy == 0.0:
        return 1.0
    if dx == 0.0 or dy == 0.0:
        return 0.0
    return max(-1.0, min(1.0, num / math.sqrt(dx * dy)))


def _parse_engine_payload(
    payload: dict[str, Any],
    side: str,
    violations: list[ParityViolation],
) -> tuple[float | None, float | None, int | None, dict[str, dict[str, Any]]]:
    """Validate and index one engine output payload by feature_id."""
    prior_raw = payload.get("prior")
    d0_val: float | None = None
    s0_sq_val: float | None = None
    if not isinstance(prior_raw, dict):
        violations.append(
            ParityViolation("invalid_prior", f"{side}.prior", "prior must be an object")
        )
    else:
        prior = cast(dict[str, Any], prior_raw)
        d0_val = _decode_pos_float_or_inf(prior.get("d0"))
        if d0_val is None:
            violations.append(
                ParityViolation(
                    "invalid_prior_d0",
                    f"{side}.prior.d0",
                    f"d0 must be positive float or 'inf', got {prior.get('d0')!r}",
                )
            )
        else:
            flag = prior.get("d0_is_infinite")
            if isinstance(flag, bool) and flag != math.isinf(d0_val):
                violations.append(
                    ParityViolation(
                        "inconsistent_d0_flag",
                        f"{side}.prior.d0_is_infinite",
                        f"d0_is_infinite={flag!r} disagrees with d0={prior.get('d0')!r}",
                    )
                )
        s0_raw = prior.get("s0_sq")
        if _is_finite_real(s0_raw) and float(s0_raw) > 0.0:
            s0_sq_val = float(s0_raw)
        else:
            violations.append(
                ParityViolation(
                    "invalid_prior_s0_sq",
                    f"{side}.prior.s0_sq",
                    f"s0_sq must be a finite positive float, got {s0_raw!r}",
                )
            )

    bh_denom_raw = payload.get("bh_denominator")
    bh_denom: int | None = None
    if isinstance(bh_denom_raw, int) and not isinstance(bh_denom_raw, bool) and bh_denom_raw >= 1:
        bh_denom = bh_denom_raw
    else:
        violations.append(
            ParityViolation(
                "invalid_bh_denominator",
                f"{side}.bh_denominator",
                f"bh_denominator must be positive int, got {bh_denom_raw!r}",
            )
        )

    features_raw = payload.get("features")
    indexed: dict[str, dict[str, Any]] = {}
    if not isinstance(features_raw, list) or not features_raw:
        violations.append(
            ParityViolation(
                "invalid_features_list",
                f"{side}.features",
                "features must be a non-empty list",
            )
        )
        return d0_val, s0_sq_val, bh_denom, indexed

    for idx, entry in enumerate(cast(list[Any], features_raw)):
        if not isinstance(entry, dict):
            violations.append(
                ParityViolation(
                    "invalid_feature_row",
                    f"{side}.features[{idx}]",
                    "feature row must be an object",
                )
            )
            continue
        row = cast(dict[str, Any], entry)
        fid = row.get("feature_id")
        if not isinstance(fid, str) or not fid.strip():
            violations.append(
                ParityViolation(
                    "invalid_feature_id",
                    f"{side}.features[{idx}]",
                    "feature_id must be a non-empty string",
                )
            )
            continue
        if fid in indexed:
            violations.append(
                ParityViolation(
                    "duplicate_feature_id",
                    f"{side}.features[{idx}]",
                    f"Duplicate feature_id {fid!r}",
                )
            )
            continue
        indexed[fid] = row

    return d0_val, s0_sq_val, bh_denom, indexed


def _validate_active_row_fields(
    row: dict[str, Any],
    side: str,
    fid: str,
    violations: list[ParityViolation],
) -> _ActiveRowValues | None:
    """Validate all finite active probe inference fields and numeric domains."""
    vals: dict[str, float] = {}
    ok = True
    for field in NUMERIC_FEATURE_FIELDS:
        raw = row.get(field)
        if not _is_finite_real(raw):
            violations.append(
                ParityViolation(
                    "non_finite_active_value",
                    f"{side}.{fid}.{field}",
                    f"Active probe has non-finite or missing {field}: {raw!r}",
                )
            )
            ok = False
        else:
            vals[field] = float(raw)

    if "df_residual" in vals and (
        vals["df_residual"] <= 0.0 or not vals["df_residual"].is_integer()
    ):
        violations.append(
            ParityViolation(
                "invalid_df_residual",
                f"{side}.{fid}.df_residual",
                f"df_residual must be a positive integer, got {vals['df_residual']!r}",
            )
        )
        ok = False
    if "stdev_unscaled" in vals and vals["stdev_unscaled"] <= 0.0:
        violations.append(
            ParityViolation(
                "non_positive_stdev_unscaled",
                f"{side}.{fid}.stdev_unscaled",
                f"stdev_unscaled must be > 0, got {vals['stdev_unscaled']!r}",
            )
        )
        ok = False
    if "s2_residual" in vals and vals["s2_residual"] < 0.0:
        violations.append(
            ParityViolation(
                "negative_s2_residual",
                f"{side}.{fid}.s2_residual",
                f"s2_residual must be >= 0, got {vals['s2_residual']!r}",
            )
        )
        ok = False
    if "s2_post" in vals and vals["s2_post"] <= 0.0:
        violations.append(
            ParityViolation(
                "non_positive_s2_post",
                f"{side}.{fid}.s2_post",
                f"s2_post must be > 0, got {vals['s2_post']!r}",
            )
        )
        ok = False
    if "df_total" in vals and vals["df_total"] <= 0.0:
        violations.append(
            ParityViolation(
                "non_positive_df_total",
                f"{side}.{fid}.df_total",
                f"df_total must be finite and > 0, got {vals['df_total']!r}",
            )
        )
        ok = False
    for prob_field in ("p_value", "q_bh"):
        if prob_field in vals and not (0.0 <= vals[prob_field] <= 1.0):
            violations.append(
                ParityViolation(
                    "invalid_probability",
                    f"{side}.{fid}.{prob_field}",
                    f"{prob_field} must lie in [0, 1], got {vals[prob_field]!r}",
                )
            )
            ok = False

    if not ok:
        return None
    return _ActiveRowValues(
        df_residual=vals["df_residual"],
        logfc=vals["logfc"],
        stdev_unscaled=vals["stdev_unscaled"],
        s2_residual=vals["s2_residual"],
        s2_post=vals["s2_post"],
        df_total=vals["df_total"],
        t_stat=vals["t_stat"],
        p_value=vals["p_value"],
        q_bh=vals["q_bh"],
    )


def _validate_held_row_fields(
    row: dict[str, Any],
    side: str,
    fid: str,
    violations: list[ParityViolation],
) -> None:
    """Ensure held probes carry null inference metrics and an explicit hold_reason."""
    hold_reason = row.get("hold_reason")
    if not isinstance(hold_reason, str) or not hold_reason.strip():
        violations.append(
            ParityViolation(
                "missing_hold_reason",
                f"{side}.{fid}.hold_reason",
                f"Held probe must carry non-empty hold_reason, got {hold_reason!r}",
            )
        )
    for field in NUMERIC_FEATURE_FIELDS:
        if row.get(field) is not None:
            violations.append(
                ParityViolation(
                    "held_probe_non_null_metric",
                    f"{side}.{fid}.{field}",
                    f"Held probe must have null {field}, got {row.get(field)!r}",
                )
            )


def compare_engine_outputs(
    reference_payload: dict[str, Any],
    candidate_payload: dict[str, Any],
    tolerances: ParityTolerances | None = None,
) -> dict[str, Any]:
    """Compare reference vs candidate moderated linear-model outputs fail-closed."""
    tol = tolerances if tolerances is not None else ParityTolerances()
    tol.validate()

    violations: list[ParityViolation] = []
    failing_metrics: list[str] = []

    ref_d0, ref_s0_sq, ref_bh_denom, ref_map = _parse_engine_payload(
        reference_payload, "reference", violations
    )
    cand_d0, cand_s0_sq, cand_bh_denom, cand_map = _parse_engine_payload(
        candidate_payload, "candidate", violations
    )

    ref_ids = set(ref_map)
    cand_ids = set(cand_map)
    missing_in_cand = sorted(ref_ids - cand_ids)
    extra_in_cand = sorted(cand_ids - ref_ids)
    if missing_in_cand or extra_in_cand:
        violations.append(
            ParityViolation(
                "feature_id_mismatch",
                "features",
                (
                    f"Feature bijection failed: missing_in_candidate={missing_in_cand[:5]} "
                    f"({len(missing_in_cand)}), extra_in_candidate={extra_in_cand[:5]} "
                    f"({len(extra_in_cand)})"
                ),
            )
        )

    expected_family = len(ref_map)
    if ref_bh_denom is not None and ref_bh_denom != expected_family:
        violations.append(
            ParityViolation(
                "bh_denominator_mismatch",
                "reference.bh_denominator",
                f"reference bh_denominator={ref_bh_denom} != n_total={expected_family}",
            )
        )
    if cand_bh_denom is not None and cand_bh_denom != expected_family:
        violations.append(
            ParityViolation(
                "bh_denominator_mismatch",
                "candidate.bh_denominator",
                f"candidate bh_denominator={cand_bh_denom} != n_total={expected_family}",
            )
        )
        failing_metrics.append("bh_denominator")

    d0_rel_err: float | None = None
    if ref_d0 is not None and cand_d0 is not None:
        if math.isinf(ref_d0) != math.isinf(cand_d0):
            violations.append(
                ParityViolation(
                    "d0_infinity_mismatch",
                    "prior.d0",
                    f"reference d0={ref_d0} vs candidate d0={cand_d0}",
                )
            )
            failing_metrics.append("d0_rel_error")
        elif math.isinf(ref_d0):
            d0_rel_err = 0.0
        else:
            d0_rel_err = abs(cand_d0 - ref_d0) / max(abs(ref_d0), 1e-300)
            if d0_rel_err > tol.d0_rel_error:
                failing_metrics.append("d0_rel_error")

    s0_sq_rel_err: float | None = None
    if ref_s0_sq is not None and cand_s0_sq is not None:
        s0_sq_rel_err = abs(cand_s0_sq - ref_s0_sq) / max(abs(ref_s0_sq), 1e-300)
        if s0_sq_rel_err > tol.s0_sq_rel_error:
            failing_metrics.append("s0_sq_rel_error")

    matched_ids = sorted(ref_ids & cand_ids)
    matched_active: list[tuple[str, _ActiveRowValues, _ActiveRowValues]] = []
    matched_held_count = 0

    for fid in matched_ids:
        r_row = ref_map[fid]
        c_row = cand_map[fid]
        r_status = r_row.get("status")
        c_status = c_row.get("status")
        if r_status not in VALID_STATUSES:
            violations.append(
                ParityViolation(
                    "invalid_status",
                    f"reference.{fid}.status",
                    f"Unexpected status {r_status!r}",
                )
            )
            continue
        if c_status not in VALID_STATUSES:
            violations.append(
                ParityViolation(
                    "invalid_status",
                    f"candidate.{fid}.status",
                    f"Unexpected status {c_status!r}",
                )
            )
            continue
        if r_status != c_status:
            violations.append(
                ParityViolation(
                    "status_mismatch",
                    f"features.{fid}.status",
                    f"Silent status coercion detected: reference={r_status}, candidate={c_status}",
                )
            )
            continue
        if r_status == HELD_STATUS:
            _validate_held_row_fields(r_row, "reference", fid, violations)
            _validate_held_row_fields(c_row, "candidate", fid, violations)
            matched_held_count += 1
            continue

        r_vals = _validate_active_row_fields(r_row, "reference", fid, violations)
        c_vals = _validate_active_row_fields(c_row, "candidate", fid, violations)
        if r_vals is not None and c_vals is not None:
            matched_active.append((fid, r_vals, c_vals))

    max_abs_df_residual: float | None = None
    max_abs_logfc: float | None = None
    max_abs_stdev_unscaled: float | None = None
    max_abs_s2_residual: float | None = None
    max_abs_s2_post: float | None = None
    max_abs_df_total: float | None = None
    max_abs_t: float | None = None
    max_abs_p: float | None = None
    max_abs_q: float | None = None
    spearman_t: float | None = None
    spearman_p: float | None = None
    top_k_concordance: float | None = None
    rejection_jaccard: float | None = None
    ref_rejected_count = 0
    cand_rejected_count = 0
    rejection_mismatch_count = 0
    effective_top_k = 0

    if matched_active:
        max_abs_df_residual = max(abs(c.df_residual - r.df_residual) for _, r, c in matched_active)
        max_abs_logfc = max(abs(c.logfc - r.logfc) for _, r, c in matched_active)
        max_abs_stdev_unscaled = max(
            abs(c.stdev_unscaled - r.stdev_unscaled) for _, r, c in matched_active
        )
        max_abs_s2_residual = max(abs(c.s2_residual - r.s2_residual) for _, r, c in matched_active)
        max_abs_s2_post = max(abs(c.s2_post - r.s2_post) for _, r, c in matched_active)
        max_abs_df_total = max(abs(c.df_total - r.df_total) for _, r, c in matched_active)
        max_abs_t = max(abs(c.t_stat - r.t_stat) for _, r, c in matched_active)
        max_abs_p = max(abs(c.p_value - r.p_value) for _, r, c in matched_active)
        max_abs_q = max(abs(c.q_bh - r.q_bh) for _, r, c in matched_active)

        ref_ts = [r.t_stat for _, r, _ in matched_active]
        cand_ts = [c.t_stat for _, _, c in matched_active]
        ref_ps = [r.p_value for _, r, _ in matched_active]
        cand_ps = [c.p_value for _, _, c in matched_active]
        spearman_t = spearman_correlation(ref_ts, cand_ts)
        spearman_p = spearman_correlation(ref_ps, cand_ps)

        effective_top_k = min(tol.top_k, len(matched_active))
        ref_top = {
            fid
            for fid, _, _ in sorted(
                matched_active,
                key=lambda item: (item[1].p_value, -abs(item[1].t_stat), item[0]),
            )[:effective_top_k]
        }
        cand_top = {
            fid
            for fid, _, _ in sorted(
                matched_active,
                key=lambda item: (item[2].p_value, -abs(item[2].t_stat), item[0]),
            )[:effective_top_k]
        }
        top_k_concordance = float(len(ref_top & cand_top)) / float(effective_top_k)

        ref_rej = {fid for fid, r, _ in matched_active if r.q_bh <= tol.alpha}
        cand_rej = {fid for fid, _, c in matched_active if c.q_bh <= tol.alpha}
        ref_rejected_count = len(ref_rej)
        cand_rejected_count = len(cand_rej)
        union_rej = ref_rej | cand_rej
        rejection_mismatch_count = len(ref_rej ^ cand_rej)
        rejection_jaccard = (
            1.0 if not union_rej else float(len(ref_rej & cand_rej)) / float(len(union_rej))
        )

        threshold_checks: tuple[tuple[str, float, float, bool], ...] = (
            ("max_abs_df_residual", max_abs_df_residual, tol.max_abs_df_residual, True),
            ("max_abs_logfc", max_abs_logfc, tol.max_abs_logfc, True),
            ("max_abs_stdev_unscaled", max_abs_stdev_unscaled, tol.max_abs_stdev_unscaled, True),
            ("max_abs_s2_residual", max_abs_s2_residual, tol.max_abs_s2_residual, True),
            ("max_abs_s2_post", max_abs_s2_post, tol.max_abs_s2_post, True),
            ("max_abs_df_total", max_abs_df_total, tol.max_abs_df_total, True),
            ("max_abs_t", max_abs_t, tol.max_abs_t, True),
            ("max_abs_p", max_abs_p, tol.max_abs_p, True),
            ("max_abs_q", max_abs_q, tol.max_abs_q, True),
            ("spearman_t", spearman_t, tol.min_spearman_t, False),
            ("top_k_concordance", top_k_concordance, tol.min_top_k_concordance, False),
            ("rejection_jaccard_at_alpha", rejection_jaccard, tol.min_rejection_jaccard, False),
        )
        for metric_name, observed, limit, upper_bound in threshold_checks:
            failed = observed > limit if upper_bound else observed < limit
            if failed:
                failing_metrics.append(metric_name)
    else:
        violations.append(
            ParityViolation(
                "no_matched_active_probes",
                "features",
                "Zero valid matched active probes available for parity comparison",
            )
        )

    dedup_failing = sorted(set(failing_metrics))
    qualified = len(violations) == 0 and len(dedup_failing) == 0
    return {
        "alpha": tol.alpha,
        "candidate_bh_denominator": cand_bh_denom,
        "candidate_d0": None if cand_d0 is None else _encode_pos_float_or_inf(cand_d0),
        "candidate_s0_sq": cand_s0_sq,
        "disposition": "parity_qualified" if qualified else "parity_failed",
        "effective_top_k": effective_top_k,
        "failing_metrics": dedup_failing,
        "matched_active_count": len(matched_active),
        "matched_held_count": matched_held_count,
        "metrics": {
            "d0_rel_error": d0_rel_err,
            "max_abs_df_residual": max_abs_df_residual,
            "max_abs_df_total": max_abs_df_total,
            "max_abs_logfc": max_abs_logfc,
            "max_abs_p": max_abs_p,
            "max_abs_q": max_abs_q,
            "max_abs_s2_post": max_abs_s2_post,
            "max_abs_s2_residual": max_abs_s2_residual,
            "max_abs_stdev_unscaled": max_abs_stdev_unscaled,
            "max_abs_t": max_abs_t,
            "rejection_jaccard_at_alpha": rejection_jaccard,
            "s0_sq_rel_error": s0_sq_rel_err,
            "spearman_p": spearman_p,
            "spearman_t": spearman_t,
            "top_k_concordance": top_k_concordance,
        },
        "parity_qualified": qualified,
        "reference_bh_denominator": ref_bh_denom,
        "reference_d0": None if ref_d0 is None else _encode_pos_float_or_inf(ref_d0),
        "reference_s0_sq": ref_s0_sq,
        "rejection_counts": {
            "candidate_rejected": cand_rejected_count,
            "mismatch_count": rejection_mismatch_count,
            "reference_rejected": ref_rejected_count,
        },
        "tolerances": tol.to_dict(),
        "violation_count": len(violations),
        "violations": [item.to_dict() for item in violations],
    }


# ---------------------------------------------------------------------------
# Deterministic Synthetic Cohort Generators & Pinned Native-limma Fixtures
# ---------------------------------------------------------------------------


def _build_synthetic_design(
    n_samples: int = 24,
) -> tuple[list[str], list[list[float]], list[float]]:
    """Build deterministic full-rank 4-column design (intercept, case, sex, batch)."""
    sample_ids = [f"S{i + 1:02d}" for i in range(n_samples)]
    design: list[list[float]] = []
    for i in range(n_samples):
        case = 1.0 if i >= n_samples // 2 else 0.0
        sex = 1.0 if (i % 2 == 1) else 0.0
        batch = 1.0 if ((i // 2) % 2 == 1) else 0.0
        design.append([1.0, case, sex, batch])
    contrast = [0.0, 1.0, 0.0, 0.0]
    return sample_ids, design, contrast


def _generate_heterogeneous_dataset(
    seed: int,
    n_probes: int = 60,
    n_held_df: int = 2,
    n_held_rank: int = 2,
) -> tuple[list[str], list[list[float]], list[float], list[tuple[str, list[float | None]]]]:
    """Generate deterministic dataset with heterogeneous probe variances (d0 < inf) & held probes."""
    rng = random.Random(seed)
    sample_ids, design, contrast = _build_synthetic_design(24)
    n_samples = len(sample_ids)
    features: list[tuple[str, list[float | None]]] = []

    n_active_target = n_probes - n_held_df - n_held_rank
    for g in range(n_probes):
        fid = f"cg{g + 1:08d}"
        # Inverse-gamma-like heterogeneous probe variances ensuring finite d0
        chi2_draw = sum(rng.gauss(0.0, 1.0) ** 2 for _ in range(5))
        sigma_g = math.sqrt(0.6 / max(chi2_draw, 0.25))
        beta_0 = rng.gauss(0.0, 0.5)
        # First 12 probes carry strong differential signal
        beta_case = (1.1 if g % 2 == 0 else -1.1) if g < 12 else rng.gauss(0.0, 0.08)
        beta_sex = rng.gauss(0.0, 0.2)
        beta_batch = rng.gauss(0.0, 0.25)

        row: list[float | None] = []
        for i in range(n_samples):
            mu = (
                beta_0 * design[i][0]
                + beta_case * design[i][1]
                + beta_sex * design[i][2]
                + beta_batch * design[i][3]
            )
            row.append(mu + rng.gauss(0.0, sigma_g))

        if g < n_active_target:
            # Sprinkle deterministic missingness on a subset of active probes
            if g % 9 == 0:
                row[0] = None
                row[13] = None
        elif g < n_active_target + n_held_df:
            # Keep only 4 observations -> df_g = 4 - 4 = 0 (insufficient_residual_df)
            for i in range(4, n_samples):
                row[i] = None
        else:
            # Drop all case samples (indices 12..23) -> observed design loses case column rank
            for i in range(n_samples // 2, n_samples):
                row[i] = None

        features.append((fid, row))

    return sample_ids, design, contrast, features


def _generate_homogeneous_infinite_d0_dataset(
    seed: int,
    n_probes: int = 40,
) -> tuple[list[str], list[list[float]], list[float], list[tuple[str, list[float | None]]]]:
    """Generate deterministic homogeneous-variance dataset hitting the exact d0 = inf boundary."""
    rng = random.Random(seed + 101)
    sample_ids, design, contrast = _build_synthetic_design(24)
    n_samples = len(sample_ids)
    # Construct residuals with tightly concentrated variance so empirical log-variance
    # dispersion < mean(trigamma(df_g / 2)), guaranteeing exact d0 == math.inf.
    features: list[tuple[str, list[float | None]]] = []
    full_qr = _qr_decompose(design)

    for g in range(n_probes):
        fid = f"cg_constvar_{g + 1:04d}"
        raw_eps = [rng.gauss(0.0, 1.0) for _ in range(n_samples)]
        # Project raw noise orthogonal to design column space and normalize residual variance
        beta_eps, s2_eps, _ = _solve_ols_and_contrast_se(full_qr, design, raw_eps, contrast)
        orth_eps = [
            raw_eps[i] - sum(design[i][j] * beta_eps[j] for j in range(4)) for i in range(n_samples)
        ]
        target_s2 = 0.25 * (1.0 + 0.02 * ((g % 5) - 2))
        scale = math.sqrt(target_s2 / max(s2_eps, 1e-12))

        beta_case = (
            (0.85 - 0.02 * g) if g < 8 else (0.006 * (g - 7) * (1.0 if g % 2 == 0 else -1.0))
        )
        row: list[float | None] = [
            0.2 * design[i][0]
            + beta_case * design[i][1]
            + 0.1 * design[i][2]
            - 0.1 * design[i][3]
            + orth_eps[i] * scale
            for i in range(n_samples)
        ]
        features.append((fid, row))

    return sample_ids, design, contrast, features


def _canonical_input_sha256(
    sample_ids: Sequence[str],
    design: Sequence[Sequence[float]],
    contrast: Sequence[float],
    features: Sequence[tuple[str, Sequence[float | None]]],
) -> str:
    """Compute canonical SHA-256 digest of a synthetic cohort input specification."""
    payload = {
        "contrast": list(contrast),
        "design": [list(row) for row in design],
        "features": [[fid, list(vals)] for fid, vals in features],
        "sample_ids": list(sample_ids),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(
        "utf-8"
    )
    return hashlib.sha256(raw).hexdigest()


def _load_pinned_limma_fixtures(
    fixtures_path: Path,
    expected_sha256: str | None,
) -> tuple[dict[str, Any], str]:
    """Load and SHA-256-verify pinned native R limma oracle reference fixtures."""
    if not fixtures_path.is_file():
        raise ValueError(f"Pinned native limma fixture file not found: {fixtures_path}")
    raw_bytes = fixtures_path.read_bytes()
    observed_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    if expected_sha256 is not None and observed_sha256 != expected_sha256:
        raise ValueError(
            f"Pinned native limma fixture SHA-256 mismatch: observed={observed_sha256}, "
            f"expected={expected_sha256}"
        )
    parsed: object = json.loads(raw_bytes.decode("utf-8"))
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object in pinned limma fixtures: {fixtures_path}")
    doc = cast(dict[str, Any], parsed)
    fixtures_raw = doc.get("fixtures")
    if not isinstance(fixtures_raw, dict):
        raise ValueError("Pinned limma fixtures missing 'fixtures' object")
    fixtures_map = cast(dict[str, Any], fixtures_raw)
    for key in ("heterogeneous_finite_d0", "homogeneous_constvar_infinite_d0"):
        if not isinstance(fixtures_map.get(key), dict):
            raise ValueError(f"Pinned limma fixtures missing required fixture {key!r}")
    return doc, observed_sha256


def _make_unmoderated_candidate(ref_dict: dict[str, Any]) -> dict[str, Any]:
    """Construct an unmoderated ordinary-t candidate payload (negative control)."""
    cand = copy.deepcopy(ref_dict)
    cand["engine_name"] = "candidate_unmoderated_ordinary_t"
    active_ps: list[tuple[str, float]] = []
    for row in cast(list[dict[str, Any]], cand["features"]):
        if row["status"] != ACTIVE_STATUS:
            continue
        s2_ord = float(row["s2_residual"])
        df_ord = float(row["df_residual"])
        t_ord = float(row["logfc"]) / (float(row["stdev_unscaled"]) * math.sqrt(s2_ord))
        p_ord = student_t_two_sided_pvalue(t_ord, df_ord)
        row["s2_post"] = s2_ord
        row["df_total"] = df_ord
        row["t_stat"] = t_ord
        row["p_value"] = p_ord
        active_ps.append((str(row["feature_id"]), p_ord))
    q_map = benjamini_hochberg_full_family(active_ps, n_family=int(cand["n_total"]))
    for row in cast(list[dict[str, Any]], cand["features"]):
        if row["status"] == ACTIVE_STATUS:
            row["q_bh"] = q_map[str(row["feature_id"])]
    return cand


def _make_shrunk_bh_candidate(ref_dict: dict[str, Any]) -> dict[str, Any]:
    """Construct a candidate that erroneously shrinks BH denominator to n_active."""
    cand = copy.deepcopy(ref_dict)
    cand["engine_name"] = "candidate_shrunk_bh_denominator"
    active_ps = [
        (str(row["feature_id"]), float(row["p_value"]))
        for row in cast(list[dict[str, Any]], cand["features"])
        if row["status"] == ACTIVE_STATUS
    ]
    n_active = len(active_ps)
    cand["bh_denominator"] = n_active
    q_shrunk = benjamini_hochberg_full_family(active_ps, n_family=n_active)
    for row in cast(list[dict[str, Any]], cand["features"]):
        if row["status"] == ACTIVE_STATUS:
            row["q_bh"] = q_shrunk[str(row["feature_id"])]
    return cand


def _make_uncapped_infinite_df_candidate(ref_dict: dict[str, Any]) -> dict[str, Any]:
    """Construct candidate omitting pooled-df cap when d0 = inf (normal-tail bug control)."""
    cand = copy.deepcopy(ref_dict)
    cand["engine_name"] = "candidate_uncapped_infinite_df_total"
    active_ps: list[tuple[str, float]] = []
    for row in cast(list[dict[str, Any]], cand["features"]):
        if row["status"] != ACTIVE_STATUS:
            continue
        p_norm = student_t_two_sided_pvalue(float(row["t_stat"]), math.inf)
        row["df_total"] = "inf"
        row["p_value"] = p_norm
        active_ps.append((str(row["feature_id"]), p_norm))
    q_map = benjamini_hochberg_full_family(active_ps, n_family=int(cand["n_total"]))
    for row in cast(list[dict[str, Any]], cand["features"]):
        if row["status"] == ACTIVE_STATUS:
            row["q_bh"] = q_map[str(row["feature_id"])]
    return cand


def run_qualification_suite(
    seed: int = DEFAULT_SEED,
    tolerances: ParityTolerances | None = None,
    *,
    fixtures_path: Path | None = None,
    expected_fixtures_sha256: str | None = EXPECTED_LIMMA_FIXTURES_SHA256,
) -> dict[str, Any]:
    """Run deterministic offline T07.04 parity qualification against pinned native limma."""
    tol = tolerances if tolerances is not None else ParityTolerances()
    tol.validate()

    resolved_fixtures = DEFAULT_LIMMA_FIXTURES_PATH if fixtures_path is None else fixtures_path
    fixture_doc, observed_fixtures_sha = _load_pinned_limma_fixtures(
        resolved_fixtures,
        expected_fixtures_sha256,
    )
    if fixture_doc.get("seed") != seed:
        raise ValueError(
            f"Qualification seed ({seed}) does not match pinned native limma fixture seed "
            f"({fixture_doc.get('seed')!r})"
        )

    fixtures_map = cast(dict[str, dict[str, Any]], fixture_doc["fixtures"])
    fixture_het = fixtures_map["heterogeneous_finite_d0"]
    fixture_constvar = fixtures_map["homogeneous_constvar_infinite_d0"]

    # Dataset 1: Heterogeneous prior (d0 < inf) + missingness + 4 held probes
    sids_het, design_het, contrast_het, feats_het = _generate_heterogeneous_dataset(seed=seed)
    het_input_sha = _canonical_input_sha256(sids_het, design_het, contrast_het, feats_het)
    if het_input_sha != fixture_het.get("input_sha256"):
        raise ValueError(
            f"Heterogeneous input SHA-256 ({het_input_sha}) does not match pinned native "
            f"limma fixture ({fixture_het.get('input_sha256')!r})"
        )
    py_het = fit_moderated_linear_model(
        sids_het, design_het, contrast_het, feats_het, design_sample_ids=sids_het
    )
    py_het_dict = py_het.to_dict()
    oracle_het = cast(dict[str, Any], fixture_het["reference_output"])
    het_df_pooled = sum(
        int(row.df_residual)
        for row in py_het.features
        if row.status == ACTIVE_STATUS and row.df_residual is not None
    )

    # Positive Control 1: Independent native R limma oracle parity on heterogeneous prior
    pc_het = compare_engine_outputs(oracle_het, py_het_dict, tol)
    pc_het_ok = (
        pc_het["parity_qualified"]
        and not py_het.prior.d0_is_infinite
        and het_df_pooled == int(fixture_het["df_pooled"])
    )

    # Positive Control 2: Comparator perturbation control (within tolerance)
    cand_perturb = copy.deepcopy(py_het_dict)
    cand_perturb["engine_name"] = "candidate_small_perturbation"
    cand_perturb["prior"]["d0"] = float(cand_perturb["prior"]["d0"]) * (1.0 + 1e-11)
    cand_perturb["prior"]["s0_sq"] = float(cand_perturb["prior"]["s0_sq"]) * (1.0 - 1e-11)
    for idx, row in enumerate(cast(list[dict[str, Any]], cand_perturb["features"])):
        if row["status"] != ACTIVE_STATUS:
            continue
        sign = 1.0 if idx % 2 == 0 else -1.0
        row["logfc"] = float(row["logfc"]) + sign * 1e-12
        row["stdev_unscaled"] = float(row["stdev_unscaled"]) + 1e-12
        row["s2_residual"] = float(row["s2_residual"]) + 1e-12
        row["s2_post"] = float(row["s2_post"]) + 1e-12
        row["df_total"] = float(row["df_total"]) + 1e-10
        row["t_stat"] = float(row["t_stat"]) + sign * 1e-11
        row["p_value"] = min(1.0, max(0.0, float(row["p_value"]) + 1e-11))
        row["q_bh"] = min(1.0, max(0.0, float(row["q_bh"]) + 1e-11))
    pc_perturb = compare_engine_outputs(py_het_dict, cand_perturb, tol)
    pc_perturb_ok = (
        pc_perturb["parity_qualified"]
        and float(pc_perturb["metrics"]["max_abs_t"]) > 0.0
        and float(pc_perturb["metrics"]["max_abs_t"]) <= tol.max_abs_t
    )

    # Dataset 2: Homogeneous constant-variance d0 = inf boundary (df_total capped at df_pooled)
    sids_constvar, design_constvar, contrast_constvar, feats_constvar = (
        _generate_homogeneous_infinite_d0_dataset(seed=seed)
    )
    constvar_input_sha = _canonical_input_sha256(
        sids_constvar, design_constvar, contrast_constvar, feats_constvar
    )
    if constvar_input_sha != fixture_constvar.get("input_sha256"):
        raise ValueError(
            f"Constant-variance input SHA-256 ({constvar_input_sha}) does not match pinned "
            f"native limma fixture ({fixture_constvar.get('input_sha256')!r})"
        )
    py_constvar = fit_moderated_linear_model(
        sids_constvar,
        design_constvar,
        contrast_constvar,
        feats_constvar,
        design_sample_ids=sids_constvar,
    )
    py_constvar_dict = py_constvar.to_dict()
    oracle_constvar = cast(dict[str, Any], fixture_constvar["reference_output"])
    constvar_df_pooled = int(fixture_constvar["df_pooled"])

    # Positive Control 3: Independent native R limma oracle parity on d0 = inf boundary
    pc_constvar = compare_engine_outputs(oracle_constvar, py_constvar_dict, tol)
    all_constvar_df_capped = all(
        row.df_total == float(constvar_df_pooled)
        for row in py_constvar.features
        if row.status == ACTIVE_STATUS
    )
    pc_constvar_ok = (
        pc_constvar["parity_qualified"]
        and py_constvar.prior.d0_is_infinite
        and pc_constvar["reference_d0"] == "inf"
        and pc_constvar["candidate_d0"] == "inf"
        and pc_constvar["metrics"]["d0_rel_error"] == 0.0
        and all_constvar_df_capped
    )

    # Positive Control 4: Held/missing probes retained in BH denominator (no shrinkage)
    held_reasons = sorted(
        {
            row.hold_reason
            for row in py_het.features
            if row.status == HELD_STATUS and row.hold_reason
        }
    )
    bh_retained_ok = (
        py_het.n_held == 4
        and py_het.n_active == 56
        and py_het.bh_denominator == py_het.n_total == 60
        and held_reasons == [HOLD_INSUFFICIENT_DF, HOLD_RANK_DEFICIENT]
        and pc_het["parity_qualified"]
    )

    positive_controls: dict[str, dict[str, Any]] = {
        "comparator_control_small_perturbation_within_tolerance": {
            "comparison": pc_perturb,
            "control_kind": "comparator_perturbation_control",
            "passed": pc_perturb_ok,
        },
        "held_missing_probes_bh_denominator_retention": {
            "bh_denominator": py_het.bh_denominator,
            "control_kind": "native_limma_oracle_qualification",
            "held_reasons": held_reasons,
            "n_active": py_het.n_active,
            "n_held": py_het.n_held,
            "n_total": py_het.n_total,
            "passed": bh_retained_ok,
        },
        "native_limma_parity_heterogeneous_prior": {
            "comparison": pc_het,
            "control_kind": "native_limma_oracle_qualification",
            "d0": _encode_pos_float_or_inf(py_het.prior.d0),
            "d0_is_infinite": py_het.prior.d0_is_infinite,
            "df_pooled": het_df_pooled,
            "passed": pc_het_ok,
            "s0_sq": py_het.prior.s0_sq,
        },
        "native_limma_parity_homogeneous_infinite_d0": {
            "comparison": pc_constvar,
            "control_kind": "native_limma_oracle_qualification",
            "d0": _encode_pos_float_or_inf(py_constvar.prior.d0),
            "d0_is_infinite": py_constvar.prior.d0_is_infinite,
            "df_pooled": constvar_df_pooled,
            "df_total_capped_at_df_pooled": all_constvar_df_capped,
            "passed": pc_constvar_ok,
            "s0_sq": py_constvar.prior.s0_sq,
        },
    }

    # Negative Control 1: logFC drift breach
    cand_logfc_drift = copy.deepcopy(py_het_dict)
    cand_logfc_drift["engine_name"] = "candidate_logfc_drift"
    first_active = next(
        row
        for row in cast(list[dict[str, Any]], cand_logfc_drift["features"])
        if row["status"] == ACTIVE_STATUS
    )
    first_active["logfc"] = float(first_active["logfc"]) + 1e-3
    nc_logfc = compare_engine_outputs(oracle_het, cand_logfc_drift, tol)
    nc_logfc_ok = (not nc_logfc["parity_qualified"]) and (
        "max_abs_logfc" in nc_logfc["failing_metrics"]
    )

    # Negative Control 2: Unmoderated ordinary t-stat drift
    cand_unmod = _make_unmoderated_candidate(py_het_dict)
    nc_unmod = compare_engine_outputs(oracle_het, cand_unmod, tol)
    nc_unmod_ok = (
        (not nc_unmod["parity_qualified"])
        and ("max_abs_t" in nc_unmod["failing_metrics"])
        and ("max_abs_s2_post" in nc_unmod["failing_metrics"])
        and ("max_abs_df_total" in nc_unmod["failing_metrics"])
    )

    # Negative Control 3: Shrunk BH denominator omitting held probes
    cand_shrunk_bh = _make_shrunk_bh_candidate(py_het_dict)
    nc_shrunk_bh = compare_engine_outputs(oracle_het, cand_shrunk_bh, tol)
    nc_shrunk_bh_ok = (
        (not nc_shrunk_bh["parity_qualified"])
        and ("bh_denominator" in nc_shrunk_bh["failing_metrics"])
        and ("max_abs_q" in nc_shrunk_bh["failing_metrics"])
    )

    # Negative Control 4: Rank-deficient design matrix rejected fail-closed
    collinear_design = [[row[0], row[1], row[2], row[0] + row[1]] for row in design_het]
    rank_error_detail = ""
    rank_rejected = False
    try:
        fit_moderated_linear_model(
            sids_het, collinear_design, contrast_het, feats_het, design_sample_ids=sids_het
        )
    except ValueError as exc:
        rank_rejected = "rank-deficient" in str(exc)
        rank_error_detail = str(exc)

    # Negative Control 5: Silent held -> active coercion rejected
    cand_coerced = copy.deepcopy(py_het_dict)
    cand_coerced["engine_name"] = "candidate_held_to_active_coercion"
    first_held = next(
        row
        for row in cast(list[dict[str, Any]], cand_coerced["features"])
        if row["status"] == HELD_STATUS
    )
    first_held.update(
        {
            "status": ACTIVE_STATUS,
            "hold_reason": None,
            "df_residual": 1,
            "logfc": 0.0,
            "stdev_unscaled": 1.0,
            "s2_residual": 0.1,
            "s2_post": 0.1,
            "df_total": 5.0,
            "t_stat": 0.0,
            "p_value": 1.0,
            "q_bh": 1.0,
        }
    )
    nc_coerced = compare_engine_outputs(oracle_het, cand_coerced, tol)
    nc_coerced_codes = {v["code"] for v in nc_coerced["violations"]}
    nc_coerced_ok = (not nc_coerced["parity_qualified"]) and ("status_mismatch" in nc_coerced_codes)

    # Negative Control 6: Duplicate feature_id rejected
    cand_dup = copy.deepcopy(py_het_dict)
    cand_dup["engine_name"] = "candidate_duplicate_feature_id"
    dup_features = cast(list[dict[str, Any]], cand_dup["features"])
    dup_features.append(copy.deepcopy(dup_features[0]))
    nc_dup = compare_engine_outputs(oracle_het, cand_dup, tol)
    nc_dup_codes = {v["code"] for v in nc_dup["violations"]}
    nc_dup_ok = (not nc_dup["parity_qualified"]) and ("duplicate_feature_id" in nc_dup_codes)

    # Negative Control 7: Mismatched feature_id rejected
    cand_mismatch = copy.deepcopy(py_het_dict)
    cand_mismatch["engine_name"] = "candidate_mismatched_feature_id"
    cast(list[dict[str, Any]], cand_mismatch["features"])[0]["feature_id"] = "cg_unmatched_999"
    nc_mismatch = compare_engine_outputs(oracle_het, cand_mismatch, tol)
    nc_mismatch_codes = {v["code"] for v in nc_mismatch["violations"]}
    nc_mismatch_ok = (not nc_mismatch["parity_qualified"]) and (
        "feature_id_mismatch" in nc_mismatch_codes
    )

    # Negative Control 8: Corrupt active uncertainty/df fields rejected fail-closed
    cand_corrupt = copy.deepcopy(py_het_dict)
    cand_corrupt["engine_name"] = "candidate_corrupt_uncertainty_df"
    for row in cast(list[dict[str, Any]], cand_corrupt["features"]):
        if row["status"] == ACTIVE_STATUS:
            row["df_total"] = -1.0
            row["df_residual"] = None
            row["s2_residual"] = -1.0
            row["stdev_unscaled"] = None
    nc_corrupt = compare_engine_outputs(oracle_het, cand_corrupt, tol)
    nc_corrupt_codes = {v["code"] for v in nc_corrupt["violations"]}
    nc_corrupt_ok = (not nc_corrupt["parity_qualified"]) and (
        {
            "non_positive_df_total",
            "non_finite_active_value",
            "negative_s2_residual",
        }
        <= nc_corrupt_codes
    )

    # Negative Control 9: Uncapped infinite df_total (normal-tail bug) rejected against native limma
    cand_uncapped = _make_uncapped_infinite_df_candidate(py_constvar_dict)
    nc_uncapped = compare_engine_outputs(oracle_constvar, cand_uncapped, tol)
    nc_uncapped_codes = {v["code"] for v in nc_uncapped["violations"]}
    nc_uncapped_ok = (not nc_uncapped["parity_qualified"]) and (
        "non_finite_active_value" in nc_uncapped_codes
    )

    negative_controls: dict[str, dict[str, Any]] = {
        "corrupt_uncertainty_and_df_fields": {
            "disposition": nc_corrupt["disposition"],
            "expected_rejection": True,
            "rejected_as_expected": nc_corrupt_ok,
            "violation_codes": sorted(nc_corrupt_codes),
        },
        "duplicate_feature_id": {
            "disposition": nc_dup["disposition"],
            "expected_rejection": True,
            "rejected_as_expected": nc_dup_ok,
            "violation_codes": sorted(nc_dup_codes),
        },
        "logfc_drift_breach": {
            "disposition": nc_logfc["disposition"],
            "expected_rejection": True,
            "failing_metrics": nc_logfc["failing_metrics"],
            "max_abs_logfc": nc_logfc["metrics"]["max_abs_logfc"],
            "rejected_as_expected": nc_logfc_ok,
        },
        "mismatched_feature_id": {
            "disposition": nc_mismatch["disposition"],
            "expected_rejection": True,
            "rejected_as_expected": nc_mismatch_ok,
            "violation_codes": sorted(nc_mismatch_codes),
        },
        "rank_deficient_design": {
            "error_detail": rank_error_detail,
            "expected_rejection": True,
            "rejected_as_expected": rank_rejected,
        },
        "shrunk_bh_denominator_omitting_held_probes": {
            "candidate_bh_denominator": nc_shrunk_bh["candidate_bh_denominator"],
            "disposition": nc_shrunk_bh["disposition"],
            "expected_rejection": True,
            "failing_metrics": nc_shrunk_bh["failing_metrics"],
            "max_abs_q": nc_shrunk_bh["metrics"]["max_abs_q"],
            "reference_bh_denominator": nc_shrunk_bh["reference_bh_denominator"],
            "rejected_as_expected": nc_shrunk_bh_ok,
        },
        "silent_held_to_active_coercion": {
            "disposition": nc_coerced["disposition"],
            "expected_rejection": True,
            "rejected_as_expected": nc_coerced_ok,
            "violation_codes": sorted(nc_coerced_codes),
        },
        "uncapped_infinite_df_total_drift": {
            "disposition": nc_uncapped["disposition"],
            "expected_rejection": True,
            "rejected_as_expected": nc_uncapped_ok,
            "violation_codes": sorted(nc_uncapped_codes),
        },
        "unmoderated_t_stat_drift": {
            "disposition": nc_unmod["disposition"],
            "expected_rejection": True,
            "failing_metrics": nc_unmod["failing_metrics"],
            "max_abs_s2_post": nc_unmod["metrics"]["max_abs_s2_post"],
            "max_abs_t": nc_unmod["metrics"]["max_abs_t"],
            "rejected_as_expected": nc_unmod_ok,
        },
    }

    all_positive_passed = all(bool(item["passed"]) for item in positive_controls.values())
    all_negative_passed = all(
        bool(item["rejected_as_expected"]) for item in negative_controls.values()
    )
    qualification_passed = all_positive_passed and all_negative_passed

    return {
        "admits_real_cohorts": False,
        "base_revision": BASE_REVISION,
        "branch": BRANCH_NAME,
        "default_tolerances": tol.to_dict(),
        "milestone": MILESTONE_ID,
        "negative_controls": {
            "all_negative_controls_passed": all_negative_passed,
            "control_count": len(negative_controls),
            "controls": negative_controls,
        },
        "oracle_reference": {
            "fixtures_filename": resolved_fixtures.name,
            "fixtures_sha256": observed_fixtures_sha,
            "oracle_runtime": fixture_doc.get("oracle_runtime"),
        },
        "positive_controls": {
            "all_positive_controls_passed": all_positive_passed,
            "control_count": len(positive_controls),
            "controls": positive_controls,
        },
        "promotes_milestones": False,
        "promotes_t07": False,
        "qualification_passed": qualification_passed,
        "schema_version": SCHEMA_VERSION,
        "seed": seed,
        "work_package_id": WORK_PACKAGE_ID,
    }


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def _write_json_strict(path: Path, payload: dict[str, Any], overwrite: bool) -> bool:
    """Write deterministic RFC 8259 JSON, refusing to overwrite without flag."""
    if path.exists() and not overwrite:
        print(f"Refusing to overwrite existing output: {path}", file=sys.stderr)
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
    path.write_text(serialized, encoding="utf-8")
    return True


def _load_json_object(path: Path) -> dict[str, Any]:
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return cast(dict[str, Any], raw)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Offline T07.04 moderated linear-model inference parity qualification harness "
            "(WP-T07-INFERENCE-PARITY-01)."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    qualify_parser = subparsers.add_parser(
        "qualify",
        help="Run deterministic offline qualification suite and write receipt.json.",
    )
    qualify_parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Output directory where receipt.json will be written.",
    )
    qualify_parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"Deterministic PRNG seed (default: {DEFAULT_SEED}).",
    )
    qualify_parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting an existing receipt.json in --out-dir.",
    )

    compare_parser = subparsers.add_parser(
        "compare",
        help="Compare reference vs candidate engine JSON outputs against tolerance envelopes.",
    )
    compare_parser.add_argument(
        "--reference-json",
        type=Path,
        required=True,
        help="Path to reference engine JSON output.",
    )
    compare_parser.add_argument(
        "--candidate-json",
        type=Path,
        required=True,
        help="Path to candidate engine JSON output.",
    )
    compare_parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Output directory where comparison-receipt.json will be written.",
    )
    compare_parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting an existing comparison-receipt.json in --out-dir.",
    )

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.command == "qualify":
        report = run_qualification_suite(seed=int(args.seed))
        out_path = Path(args.out_dir) / "receipt.json"
        if not _write_json_strict(out_path, report, overwrite=bool(args.overwrite)):
            return 2
        return 0 if report["qualification_passed"] else 1

    ref_payload = _load_json_object(Path(args.reference_json))
    cand_payload = _load_json_object(Path(args.candidate_json))
    comparison = compare_engine_outputs(ref_payload, cand_payload)
    receipt: dict[str, Any] = {
        "admits_real_cohorts": False,
        "base_revision": BASE_REVISION,
        "branch": BRANCH_NAME,
        "candidate_json": str(args.candidate_json),
        "comparison": comparison,
        "milestone": MILESTONE_ID,
        "promotes_milestones": False,
        "promotes_t07": False,
        "reference_json": str(args.reference_json),
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
    }
    out_path = Path(args.out_dir) / "comparison-receipt.json"
    if not _write_json_strict(out_path, receipt, overwrite=bool(args.overwrite)):
        return 2
    return 0 if comparison["parity_qualified"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
