"""Independent known answers for two narrow synthetic method contracts."""

import unittest
from fractions import Fraction as F

from precision_reference import gaussian_posterior, weighted_two_group


class PrecisionReferenceTests(unittest.TestCase):
    def setUp(self):
        self.y = tuple(map(F, (1, 2, 5, 3, 4, 9)))
        self.groups = (0, 0, 0, 1, 1, 1)
        self.weights = tuple(map(F, (1, 2, 0, 3, 1, 2)))

    def test_heterogeneous_weights_with_zero_exclusion(self):
        fit = weighted_two_group(self.y, self.groups, self.weights)
        self.assertEqual(fit.intercept, F(5, 3))
        self.assertEqual(fit.effect, F(7, 2))
        self.assertEqual(fit.rss, F(91, 2))
        self.assertEqual(fit.df, 3)
        self.assertEqual(fit.sigma_squared, F(91, 6))
        self.assertEqual(fit.unscaled_effect_variance, F(1, 2))
        self.assertEqual(fit.ordinary_effect_variance, F(91, 12))
        # Check the independent weighted normal-equation residual conditions.
        residuals = [
            y - fit.intercept - group * fit.effect
            for y, group in zip(self.y, self.groups, strict=True)
        ]
        self.assertEqual(sum(w * e for w, e in zip(self.weights, residuals, strict=True)), 0)
        self.assertEqual(
            sum(w * g * e for w, g, e in zip(self.weights, self.groups, residuals, strict=True)),
            0,
        )

    def test_equal_weights_and_global_weight_rescaling(self):
        equal = weighted_two_group(self.y, self.groups, (F(1),) * 6)
        self.assertEqual(equal.effect, F(8, 3))
        self.assertEqual(equal.df, 4)
        self.assertEqual(equal.sigma_squared, F(22, 3))
        self.assertEqual(equal.ordinary_effect_variance, F(44, 9))
        base = weighted_two_group(self.y, self.groups, self.weights)
        scaled = weighted_two_group(self.y, self.groups, tuple(w * 4 for w in self.weights))
        self.assertEqual(scaled.effect, base.effect)
        self.assertEqual(scaled.df, base.df)
        self.assertEqual(scaled.sigma_squared, 4 * base.sigma_squared)
        self.assertEqual(scaled.unscaled_effect_variance, base.unscaled_effect_variance / 4)
        self.assertEqual(scaled.ordinary_effect_variance, base.ordinary_effect_variance)

    def test_zero_weight_is_exclusion_not_observed_zero(self):
        kept = [i for i, w in enumerate(self.weights) if w > 0]
        full = weighted_two_group(self.y, self.groups, self.weights)
        reduced = weighted_two_group(
            tuple(self.y[i] for i in kept),
            tuple(self.groups[i] for i in kept),
            tuple(self.weights[i] for i in kept),
        )
        self.assertEqual(full, reduced)

    def test_signed_near_zero_contrast_is_not_rounded_to_zero(self):
        delta = F(1, 2**40)
        for sign in (-1, 0, 1):
            with self.subTest(sign=sign):
                y = (F(-1), F(0), F(1), F(-1) + sign * delta, sign * delta, F(1) + sign * delta)
                result = weighted_two_group(y, self.groups, (F(1),) * 6)
                self.assertEqual(result.effect, sign * delta)
                self.assertEqual(result.sigma_squared, 1)
                self.assertEqual(result.ordinary_effect_variance, F(2, 3))

    def test_invalid_weight_design_and_residual_domains(self):
        cases = (
            (self.y, self.groups, (F(1),)),
            (self.y, (0, 0, 0, 1, 1, 2), self.weights),
            (self.y, self.groups, (F(-1),) + self.weights[1:]),
            (self.y, self.groups, (F(1), F(1), F(1), F(0), F(0), F(0))),
            (self.y, self.groups, (F(1), F(0), F(0), F(1), F(0), F(0))),
        )
        for y, groups, weights in cases:
            with self.subTest(groups=groups, weights=weights), self.assertRaises(ValueError):
                weighted_two_group(y, groups, weights)

    def test_posterior_precision_is_not_measurement_precision(self):
        weak = gaussian_posterior(F(0), F(1), (F(4),), (F(1, 4),))
        strong = gaussian_posterior(F(0), F(1, 16), (F(4),), (F(1, 4),))
        self.assertEqual(weak, (F(16, 5), F(1, 5)))
        self.assertEqual(strong, (F(4, 5), F(1, 20)))
        self.assertLess(strong[0], weak[0])
        self.assertLess(strong[1], weak[1])
        # Same technical observation variance 1/4, different prior precision.
        self.assertNotEqual(1 / weak[1], 1 / strong[1])

    def test_technical_repeats_share_one_latent_quantity(self):
        mean, variance = gaussian_posterior(F(0), F(1), (F(1), F(3)), (F(1), F(1, 2)))
        self.assertEqual((mean, variance), (F(7, 4), F(1, 4)))

    def test_invalid_uncertainty_inputs(self):
        for prior, values, variances in (
            (F(0), (F(1),), (F(1),)),
            (F(1), (), ()),
            (F(1), (F(1),), ()),
            (F(1), (F(1),), (F(0),)),
            (F(1), (F(1),), (F(-1),)),
        ):
            with self.subTest(prior=prior, variances=variances), self.assertRaises(ValueError):
                gaussian_posterior(F(0), prior, values, variances)
