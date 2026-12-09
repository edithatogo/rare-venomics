"""Exact toy known answers; not a production solver or precision-weight calibration."""

from dataclasses import dataclass
from fractions import Fraction as F


@dataclass(frozen=True)
class TwoGroupResult:
    intercept: F
    effect: F
    rss: F
    df: int
    sigma_squared: F
    unscaled_effect_variance: F
    ordinary_effect_variance: F


def weighted_two_group(
    y: tuple[F, ...], groups: tuple[int, ...], weights: tuple[F, ...]
) -> TwoGroupResult:
    """Intercept + binary case coefficient for exact finite rational observations.

    Positive weights are relative precisions; zero excludes. Restrict this
    independent reference to estimable two-group fits with positive residual df.
    """
    if len(y) != len(groups) or len(y) != len(weights):
        raise ValueError("axis mismatch")
    if any(group not in (0, 1) for group in groups):
        raise ValueError("not a binary group design")
    if any(weight < 0 for weight in weights):
        raise ValueError("negative relative precision")
    rows = list(zip(y, groups, weights, strict=True))
    total = [sum((w for _, g, w in rows if g == group), F(0)) for group in (0, 1)]
    if any(value == 0 for value in total):
        raise ValueError("group not estimable")
    df = sum(w > 0 for w in weights) - 2
    if df <= 0:
        raise ValueError("no positive residual degrees of freedom")
    means = [
        sum((w * value for value, g, w in rows if g == group), F(0)) / total[group]
        for group in (0, 1)
    ]
    rss = sum((w * (value - means[g]) ** 2 for value, g, w in rows), F(0))
    sigma_squared = rss / df
    unscaled = 1 / total[0] + 1 / total[1]
    return TwoGroupResult(
        means[0], means[1] - means[0], rss, df, sigma_squared, unscaled, sigma_squared * unscaled
    )


def gaussian_posterior(
    prior_mean: F, prior_variance: F, values: tuple[F, ...], variances: tuple[F, ...]
) -> tuple[F, F]:
    """Scalar Gaussian measurement toy with known independent variances.

    This is not a calibrated fluorescence likelihood, an estimator of
    biological residual variance, or an authorization to weight limma.
    """
    if prior_variance <= 0 or not values or len(values) != len(variances):
        raise ValueError("invalid prior or observations")
    if any(v <= 0 for v in variances):
        raise ValueError("positive measurement variances required")
    precision = 1 / prior_variance + sum((1 / v for v in variances), F(0))
    numerator = prior_mean / prior_variance + sum(
        (value / variance for value, variance in zip(values, variances, strict=True)), F(0)
    )
    return numerator / precision, 1 / precision
