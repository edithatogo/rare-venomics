"""Unit tests for the T03 shared-control joint contrast engine."""

from __future__ import annotations

import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, cast

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t03_shared_control_contrasts as scc  # noqa: E402


def _make_arm(
    arm_id: str,
    *,
    n: int = 20,
    mean: float = 0.0,
    variance: float = 1.0,
) -> scc.ArmSummary:
    return {"arm_id": arm_id, "n": n, "mean": mean, "variance": variance}


def _make_locus(
    locus_id: str = "chr7_loc_01",
    *,
    control_pool_id: str = "CTRL_POOL_0",
    control: scc.ArmSummary | None = None,
    arms: list[scc.ArmSummary] | None = None,
    missing: bool = False,
) -> scc.LocusDesignInput:
    if missing:
        return {
            "locus_id": locus_id,
            "control_pool_id": control_pool_id,
            "missing": True,
            "control": None,
            "arms": [],
        }
    return {
        "locus_id": locus_id,
        "control_pool_id": control_pool_id,
        "missing": False,
        "control": (
            control if control is not None else _make_arm("ctrl", n=10, mean=0.0, variance=1.0)
        ),
        "arms": (
            arms
            if arms is not None
            else [
                _make_arm("deletion", n=20, mean=1.0, variance=1.0),
                _make_arm("duplication", n=20, mean=-1.0, variance=1.0),
            ]
        ),
    }


class TestDistributionAndLinearAlgebra(unittest.TestCase):
    """Verify exact closed-form tail probabilities and Cholesky quadratic forms."""

    def test_closed_form_chi2_f_t_normal(self) -> None:
        self.assertEqual(scc.normal_two_sided_p(0.0), 1.0)
        self.assertAlmostEqual(scc.normal_two_sided_p(scc.Z_95), 0.05, places=12)

        # Chi-square with df=2 has exact survival function exp(-x / 2).
        self.assertEqual(scc.chi2_upper_tail(0.0, 2.0), 1.0)
        for x in (0.5, 2.0, 5.991464547107979, 14.0):
            self.assertAlmostEqual(scc.chi2_upper_tail(x, 2.0), math.exp(-x / 2.0), places=12)

        # Series branch (z < a + 1) vs continued-fraction branch (z >= a + 1).
        # Exact closed forms: P(chi2_6 >= 2z) = exp(-z)*(1 + z + z^2/2),
        # P(chi2_4 >= 2z) = exp(-z)*(1 + z).
        z6 = 0.1
        self.assertAlmostEqual(
            scc.chi2_upper_tail(2.0 * z6, 6.0),
            math.exp(-z6) * (1.0 + z6 + 0.5 * z6 * z6),
            places=12,
        )
        z4 = 10.0
        self.assertAlmostEqual(
            scc.chi2_upper_tail(2.0 * z4, 4.0),
            math.exp(-z4) * (1.0 + z4),
            places=12,
        )

        # F(2, 2) has exact survival function 1 / (1 + f).
        self.assertEqual(scc.f_upper_tail(0.0, 2.0, 2.0), 1.0)
        for f_val in (0.25, 1.0, 4.0, 19.0):
            self.assertAlmostEqual(
                scc.f_upper_tail(f_val, 2.0, 2.0), 1.0 / (1.0 + f_val), places=12
            )

        # Student-t with df=1 (Cauchy): P(|T_1| >= t) = 1 - (2 / pi) * atan(t).
        for t_val in (0.0, 1.0, 3.0, -5.0):
            expected = 1.0 - (2.0 / math.pi) * math.atan(abs(t_val))
            self.assertAlmostEqual(scc.student_t_two_sided_p(t_val, 1.0), expected, places=12)

        # Inverse Student-t critical value: exact Cauchy closed form, df=3, alpha=0.5, large df.
        self.assertAlmostEqual(
            scc.student_t_critical_value(1.0, 0.05), math.tan(0.475 * math.pi), places=11
        )
        self.assertAlmostEqual(scc.student_t_critical_value(3.0, 0.05), 3.182446305284, places=9)
        self.assertAlmostEqual(scc.student_t_critical_value(1.0, 0.5), 1.0, places=11)
        self.assertLess(scc.student_t_critical_value(10.0, 0.5), 1.0)
        self.assertAlmostEqual(scc.student_t_critical_value(1e5, 0.05), scc.Z_95, places=4)

        # Incomplete beta boundaries and both symmetry branches.
        self.assertEqual(scc.regularized_incomplete_beta(0.0, 2.0, 3.0), 0.0)
        self.assertEqual(scc.regularized_incomplete_beta(1.0, 2.0, 3.0), 1.0)
        self.assertAlmostEqual(
            scc.regularized_incomplete_beta(0.2, 2.0, 3.0)
            + scc.regularized_incomplete_beta(0.8, 3.0, 2.0),
            1.0,
            places=12,
        )

    def test_sherman_morrison_identity_and_anova_equivalence(self) -> None:
        ctrl = _make_arm("ctrl", n=9, mean=0.3, variance=0.81)
        arm1 = _make_arm("a1", n=15, mean=1.1, variance=0.64)
        arm2 = _make_arm("a2", n=12, mean=-0.4, variance=1.21)
        arm3 = _make_arm("a3", n=18, mean=0.7, variance=0.49)
        arms = [arm1, arm2, arm3]

        # Welch mode: check Sherman-Morrison exact inverse formula and held omnibus df.
        deltas, shared_cov, sigma, corr, arm_vars, welch_df = scc.compute_shared_control_covariance(
            ctrl, arms, variance_mode="welch"
        )
        self.assertIsNone(welch_df)
        self.assertAlmostEqual(shared_cov, ctrl["variance"] / ctrl["n"], places=14)
        for i in range(3):
            self.assertAlmostEqual(sigma[i][i], arm_vars[i] + shared_cov, places=14)
            self.assertAlmostEqual(corr[i][i], 1.0, places=14)
            for j in range(3):
                if i != j:
                    self.assertAlmostEqual(sigma[i][j], shared_cov, places=14)
                    expected_r = shared_cov / math.sqrt(sigma[i][i] * sigma[j][j])
                    self.assertAlmostEqual(corr[i][j], expected_r, places=14)

        inv_diag = [1.0 / v for v in arm_vars]
        s_term = sum(d * inv_v for d, inv_v in zip(deltas, inv_diag, strict=True))
        quad_sm = sum(d * d * inv_v for d, inv_v in zip(deltas, inv_diag, strict=True)) - (
            shared_cov * s_term * s_term / (1.0 + shared_cov * sum(inv_diag))
        )
        quad_chol = scc.solve_spd_quadratic_form(sigma, deltas)
        self.assertAlmostEqual(quad_chol, quad_sm, places=12)

        # Pooled mode: Hotelling-style F must equal classical one-way ANOVA F identically.
        locus = _make_locus("anova_id", control=ctrl, arms=arms)
        res_pooled = scc.evaluate_locus(locus, variance_mode="pooled")
        omni = res_pooled["omnibus"]
        assert omni is not None

        groups = [ctrl, arm1, arm2, arm3]
        n_total = sum(g["n"] for g in groups)
        grand_mean = sum(g["n"] * g["mean"] for g in groups) / n_total
        ss_between = sum(g["n"] * ((g["mean"] - grand_mean) ** 2) for g in groups)
        ss_within = sum((g["n"] - 1) * g["variance"] for g in groups)
        ms_between = ss_between / (len(groups) - 1)
        ms_within = ss_within / (n_total - len(groups))
        anova_f = ms_between / ms_within

        self.assertEqual(omni["omnibus_f_status"], "pooled_exact_f")
        self.assertIsNotNone(omni["hotelling_f_exact"])
        self.assertIsNotNone(omni["df_denom"])
        self.assertAlmostEqual(cast(float, omni["hotelling_f_exact"]), anova_f, places=12)
        self.assertAlmostEqual(
            cast(float, omni["df_denom"]), float(n_total - len(groups)), places=12
        )

    def test_sum_and_difference_closed_form_variances(self) -> None:
        ctrl = _make_arm("ctrl", n=8, mean=0.2, variance=1.44)
        arm1 = _make_arm("del", n=20, mean=1.2, variance=0.80)
        arm2 = _make_arm("dup", n=16, mean=-0.8, variance=0.64)
        locus = _make_locus("pair_id", control=ctrl, arms=[arm1, arm2])
        res = scc.evaluate_locus(locus, variance_mode="welch")

        v0 = ctrl["variance"] / ctrl["n"]
        v1 = arm1["variance"] / arm1["n"]
        v2 = arm2["variance"] / arm2["n"]

        pair = res["pairwise"][0]
        sum_c = pair["sum_contrast"]
        diff_c = pair["difference_contrast"]

        # Exact sum variance = v1 + v2 + 4*v0; naive = v1 + v2 + 2*v0.
        self.assertAlmostEqual(sum_c["exact_variance"], v1 + v2 + 4.0 * v0, places=14)
        self.assertAlmostEqual(sum_c["naive_variance"], v1 + v2 + 2.0 * v0, places=14)
        self.assertGreater(sum_c["variance_ratio_exact_over_naive"], 1.0)

        # Exact difference variance = v1 + v2 (control cancels); naive = v1 + v2 + 2*v0.
        self.assertAlmostEqual(diff_c["exact_variance"], v1 + v2, places=14)
        self.assertAlmostEqual(diff_c["naive_variance"], v1 + v2 + 2.0 * v0, places=14)
        self.assertLess(diff_c["variance_ratio_exact_over_naive"], 1.0)

        # Difference contrast Welch-Satterthwaite df equals classic two-sample Welch df.
        welch_df = ((v1 + v2) ** 2) / ((v1**2) / (arm1["n"] - 1) + (v2**2) / (arm2["n"] - 1))
        self.assertAlmostEqual(diff_c["df_exact"], welch_df, places=12)

    def test_shared_control_variance_edge_cases(self) -> None:
        # Zero control variance -> zero off-diagonal covariance, exact == naive.
        ctrl_zero = _make_arm("ctrl", n=10, mean=0.0, variance=0.0)
        arm1 = _make_arm("a1", n=12, mean=0.5, variance=0.36)
        arm2 = _make_arm("a2", n=12, mean=-0.5, variance=0.49)
        res_zero = scc.evaluate_locus(_make_locus("zctrl", control=ctrl_zero, arms=[arm1, arm2]))
        self.assertEqual(res_zero["shared_control_covariance"], 0.0)
        self.assertAlmostEqual(
            res_zero["pairwise"][0]["sum_contrast"]["variance_ratio_exact_over_naive"],
            1.0,
            places=14,
        )
        self.assertAlmostEqual(
            res_zero["pairwise"][0]["difference_contrast"]["variance_ratio_exact_over_naive"],
            1.0,
            places=14,
        )

        # One arm with zero variance + positive control variance -> strictly SPD in Welch mode.
        ctrl_pos = _make_arm("ctrl", n=10, mean=0.0, variance=0.5)
        arm_z = _make_arm("a1", n=12, mean=0.4, variance=0.0)
        arm_p = _make_arm("a2", n=12, mean=-0.4, variance=0.6)
        res_one_z = scc.evaluate_locus(_make_locus("onez", control=ctrl_pos, arms=[arm_z, arm_p]))
        self.assertTrue(res_one_z["tested"])
        assert res_one_z["omnibus"] is not None
        self.assertGreater(res_one_z["omnibus"]["wald_chi2_exact"], 0.0)

        # Both arms zero variance with positive control variance -> rank-1 singular Sigma.
        arm_z2 = _make_arm("a2", n=12, mean=-0.4, variance=0.0)
        with self.assertRaises(ValueError):
            scc.evaluate_locus(_make_locus("rank1", control=ctrl_pos, arms=[arm_z, arm_z2]))

        # All variances zero -> rejected in both Welch and pooled modes.
        with self.assertRaises(ValueError):
            scc.evaluate_locus(_make_locus("allz", control=ctrl_zero, arms=[arm_z, arm_z2]))
        with self.assertRaises(ValueError):
            scc.evaluate_locus(
                _make_locus("allz_p", control=ctrl_zero, arms=[arm_z, arm_z2]),
                variance_mode="pooled",
            )


class TestPanelClassificationAndBH(unittest.TestCase):
    """Verify full-family BH, missingness preservation, and all dosage classes."""

    def test_bh_full_family_exact_and_all_missing(self) -> None:
        # Full family_size denominator (4), not tested_count (3):
        # loc_a: 0.001 * 4 / 1 = 0.004; loc_d: 0.02 * 4 / 2 = 0.04;
        # loc_c: 0.04 * 4 / 3 = 0.053333... (not rejected at alpha=0.05).
        bh = scc.benjamini_hochberg_full_family(
            [("loc_a", 0.001), ("loc_b", None), ("loc_c", 0.04), ("loc_d", 0.02)],
            alpha=0.05,
        )
        self.assertEqual(bh["family_size"], 4)
        self.assertEqual(bh["tested_count"], 3)
        self.assertEqual(bh["missing_count"], 1)
        self.assertEqual(bh["rejected_count"], 2)
        by_id = {e["locus_id"]: e for e in bh["entries"]}
        self.assertIsNone(by_id["loc_b"]["q_bh"])
        self.assertFalse(by_id["loc_b"]["rejected"])
        self.assertAlmostEqual(cast(float, by_id["loc_a"]["q_bh"]), 0.004, places=12)
        self.assertAlmostEqual(cast(float, by_id["loc_d"]["q_bh"]), 0.04, places=12)
        self.assertAlmostEqual(cast(float, by_id["loc_c"]["q_bh"]), 0.04 * 4.0 / 3.0, places=12)
        self.assertFalse(by_id["loc_c"]["rejected"])

        # Regression: missing locus must preserve full family_size=2 -> q=0.08 (not 0.04).
        bh_pair = scc.benjamini_hochberg_full_family([("a", 0.04), ("b", None)], alpha=0.05)
        self.assertEqual(bh_pair["family_size"], 2)
        self.assertEqual(bh_pair["tested_count"], 1)
        self.assertEqual(bh_pair["missing_count"], 1)
        self.assertEqual(bh_pair["rejected_count"], 0)
        self.assertAlmostEqual(cast(float, bh_pair["entries"][0]["q_bh"]), 0.08, places=12)
        self.assertFalse(bh_pair["entries"][0]["rejected"])
        self.assertIsNone(bh_pair["entries"][1]["q_bh"])

        # Backward monotone cummin still applies under full family_size denominator.
        bh_mono = scc.benjamini_hochberg_full_family(
            [("a", 0.02), ("b", 0.021), ("c", None), ("d", None)], alpha=0.05
        )
        self.assertAlmostEqual(cast(float, bh_mono["entries"][0]["q_bh"]), 0.042, places=12)
        self.assertAlmostEqual(cast(float, bh_mono["entries"][1]["q_bh"]), 0.042, places=12)
        self.assertEqual(bh_mono["rejected_count"], 2)

        bh_empty = scc.benjamini_hochberg_full_family([("m1", None), ("m2", None)], alpha=0.05)
        self.assertEqual(bh_empty["tested_count"], 0)
        self.assertEqual(bh_empty["missing_count"], 2)
        self.assertEqual(bh_empty["rejected_count"], 0)

    def test_small_sample_finite_df_t_ci_prevents_false_mirror_symmetry(self) -> None:
        # Regression: pooled n=2, var=0.004, means 0/1/-1 gives df=3, exact SE=sqrt(0.012).
        # Normal CI would be +-0.215 (falsely inside margin=0.25), whereas exact finite-df
        # Student-t CI is +-0.3486 (outside 0.25 -> must NOT declare mirror_dosage_symmetric).
        locus = _make_locus(
            "small_n_mirror",
            control=_make_arm("ctrl", n=2, mean=0.0, variance=0.004),
            arms=[
                _make_arm("del", n=2, mean=1.0, variance=0.004),
                _make_arm("dup", n=2, mean=-1.0, variance=0.004),
            ],
        )
        panel_tight = scc.evaluate_locus_panel(
            [locus], variance_mode="pooled", alpha=0.05, symmetry_margin=0.25
        )
        sum_c = panel_tight["loci"][0]["pairwise"][0]["sum_contrast"]
        self.assertAlmostEqual(sum_c["df_exact"], 3.0, places=12)
        self.assertAlmostEqual(sum_c["t_crit_95"], 3.182446305284, places=9)
        self.assertAlmostEqual(sum_c["ci95_exact_low"], -0.348619525891, places=6)
        self.assertAlmostEqual(sum_c["ci95_exact_high"], 0.348619525891, places=6)
        row_tight = panel_tight["reciprocal_classifications"][0]
        self.assertEqual(row_tight["classification"], "unidirectional_or_unresolved")
        self.assertNotEqual(row_tight["classification"], "mirror_dosage_symmetric")

        # When margin exceeds the finite-df Student-t interval (+-0.349), symmetry is declared.
        panel_wide = scc.evaluate_locus_panel(
            [locus], variance_mode="pooled", alpha=0.05, symmetry_margin=0.40
        )
        self.assertEqual(
            panel_wide["reciprocal_classifications"][0]["classification"],
            "mirror_dosage_symmetric",
        )

    def test_welch_mode_holds_unqualified_finite_df_omnibus_f(self) -> None:
        # Regression: small heteroscedastic arms (n_control=20, n_arms=[2, 2],
        # sd_control=0.01, sd_arms=[1, 1]) must never report an unqualified/inflated
        # finite-df F p-value in Welch mode; finite-df F is explicitly held while
        # asymptotic exact-covariance Wald chi-square and pairwise Welch-t remain active.
        locus = _make_locus(
            "heteroscedastic_small",
            control=_make_arm("ctrl", n=20, mean=0.0, variance=0.0001),
            arms=[
                _make_arm("del", n=2, mean=1.5, variance=1.0),
                _make_arm("dup", n=2, mean=-1.5, variance=1.0),
            ],
        )
        res = scc.evaluate_locus(locus, variance_mode="welch")
        omni = res["omnibus"]
        assert omni is not None
        self.assertEqual(omni["omnibus_f_status"], "welch_omnibus_held")
        self.assertIsNone(omni["df_denom"])
        self.assertIsNone(omni["hotelling_f_exact"])
        self.assertIsNone(omni["p_hotelling_f_exact"])
        self.assertGreater(omni["wald_chi2_exact"], 0.0)
        self.assertGreater(omni["p_wald_chi2_exact"], 0.0)
        self.assertLessEqual(omni["p_wald_chi2_exact"], 1.0)

        panel = scc.evaluate_locus_panel(
            [locus, _make_locus("m1", missing=True)], variance_mode="welch"
        )
        self.assertEqual(panel["omnibus_f_status"], "welch_omnibus_held")
        self.assertIsNone(panel["bh_omnibus"])
        self.assertEqual(panel["family_size"], 2)
        self.assertEqual(panel["tested_count"], 1)
        self.assertEqual(panel["missing_count"], 1)
        self.assertIsNone(panel["reciprocal_classifications"][0]["p_omnibus"])
        self.assertIsNone(panel["reciprocal_classifications"][0]["q_omnibus"])

        cal = scc.simulate_calibration_regime(
            regime="heteroscedastic_small_arms",
            seed=42,
            replicates=100,
            n_control=20,
            n_arms=[2, 2],
            true_deltas=[0.0, 0.0],
            sd_control=0.01,
            sd_arms=[1.0, 1.0],
            variance_mode="welch",
        )
        self.assertEqual(cal["omnibus_f_status"], "welch_omnibus_held")
        self.assertIsNone(cal["omnibus_exact_f_rejection_rate"])

    def test_all_reciprocal_classifications_and_custom_contrasts(self) -> None:
        ctrl = _make_arm("ctrl", n=30, mean=0.0, variance=0.04)
        loci: list[scc.LocusDesignInput] = [
            # Exact mirror symmetry (opposite sign, sum near 0 with tight CI < 0.25).
            _make_locus(
                "mirror_sym",
                control=ctrl,
                arms=[
                    _make_arm("del", n=30, mean=0.80, variance=0.04),
                    _make_arm("dup", n=30, mean=-0.80, variance=0.04),
                ],
            ),
            # Asymmetric mirror (opposite sign, sum != 0).
            _make_locus(
                "mirror_asym",
                control=ctrl,
                arms=[
                    _make_arm("del", n=30, mean=1.20, variance=0.04),
                    _make_arm("dup", n=30, mean=-0.30, variance=0.04),
                ],
            ),
            # Same-direction concordant (same sign, diff near 0 with tight CI < 0.25).
            _make_locus(
                "same_conc",
                control=ctrl,
                arms=[
                    _make_arm("del", n=30, mean=0.75, variance=0.04),
                    _make_arm("dup", n=30, mean=0.75, variance=0.04),
                ],
            ),
            # Same-direction divergent (same sign, large difference between arms).
            _make_locus(
                "same_div",
                control=ctrl,
                arms=[
                    _make_arm("del", n=30, mean=1.20, variance=0.04),
                    _make_arm("dup", n=30, mean=0.35, variance=0.04),
                ],
            ),
            # Unidirectional (one arm non-zero, other zero -> product == 0, unresolved).
            _make_locus(
                "unidir",
                control=ctrl,
                arms=[
                    _make_arm("del", n=30, mean=0.80, variance=0.04),
                    _make_arm("dup", n=30, mean=0.00, variance=0.04),
                ],
            ),
            # Null locus.
            _make_locus(
                "null_loc",
                control=ctrl,
                arms=[
                    _make_arm("del", n=30, mean=0.01, variance=0.04),
                    _make_arm("dup", n=30, mean=-0.01, variance=0.04),
                ],
            ),
            # Missing locus preserved in denominator.
            _make_locus("missing_loc", missing=True),
        ]

        panel = scc.evaluate_locus_panel(
            loci,
            variance_mode="pooled",
            alpha=0.05,
            symmetry_margin=0.25,
            custom_contrasts=[("avg_dosage", [0.5, 0.5])],
        )
        self.assertEqual(panel["family_size"], 7)
        self.assertEqual(panel["tested_count"], 6)
        self.assertEqual(panel["missing_count"], 1)
        by_id = {
            row["locus_id"]: row["classification"] for row in panel["reciprocal_classifications"]
        }
        self.assertEqual(by_id["mirror_sym"], "mirror_dosage_symmetric")
        self.assertEqual(by_id["mirror_asym"], "mirror_dosage_asymmetric")
        self.assertEqual(by_id["same_conc"], "same_direction_concordant")
        self.assertEqual(by_id["same_div"], "same_direction_divergent")
        self.assertEqual(by_id["unidir"], "unidirectional_or_unresolved")
        self.assertEqual(by_id["null_loc"], "null_not_rejected")
        self.assertEqual(by_id["missing_loc"], "missing_untested")
        self.assertEqual(len(panel["loci"][0]["custom_contrasts"]), 1)
        self.assertAlmostEqual(panel["loci"][0]["custom_contrasts"][0]["estimate"], 0.0, places=12)

    def test_summarize_arm_matches_bessel_variance(self) -> None:
        summary = scc.summarize_arm("arm_x", [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(summary["n"], 4)
        self.assertAlmostEqual(summary["mean"], 2.5, places=14)
        self.assertAlmostEqual(summary["variance"], 5.0 / 3.0, places=14)


class TestInputValidationGuards(unittest.TestCase):
    """Verify fail-closed validation on all malformed inputs."""

    def test_scalar_and_arm_validators(self) -> None:
        with self.assertRaises(ValueError):
            scc.summarize_arm("", [1.0, 2.0])
        with self.assertRaises(ValueError):
            scc.summarize_arm("a", [1.0])
        with self.assertRaises(ValueError):
            scc.summarize_arm("a", [1.0, float("nan")])
        with self.assertRaises(ValueError):
            scc.summarize_arm("a", [True, 2.0])  # type: ignore[list-item]

        with self.assertRaises(ValueError):
            scc.validate_arm_summary({"arm_id": "a", "n": True, "mean": 0.0, "variance": 1.0}, "x")
        with self.assertRaises(ValueError):
            scc.validate_arm_summary({"arm_id": "a", "n": 1, "mean": 0.0, "variance": 1.0}, "x")
        with self.assertRaises(ValueError):
            scc.validate_arm_summary(
                {"arm_id": "a", "n": 5, "mean": float("inf"), "variance": 1.0}, "x"
            )
        with self.assertRaises(ValueError):
            scc.validate_arm_summary({"arm_id": "a", "n": 5, "mean": 0.0, "variance": -0.1}, "x")

    def test_locus_and_panel_validators(self) -> None:
        bad_missing: dict[str, object] = {
            "locus_id": "L1",
            "control_pool_id": "P0",
            "missing": "no",
        }
        with self.assertRaises(ValueError):
            scc.validate_locus_input(bad_missing)

        with self.assertRaises(ValueError):
            scc.validate_locus_input({"locus_id": "L1", "control_pool_id": "P0", "control": "bad"})

        ctrl = _make_arm("ctrl")
        with self.assertRaises(ValueError):
            scc.validate_locus_input(
                {"locus_id": "L1", "control_pool_id": "P0", "control": ctrl, "arms": "not_a_list"}
            )
        with self.assertRaises(ValueError):
            scc.validate_locus_input(
                {
                    "locus_id": "L1",
                    "control_pool_id": "P0",
                    "control": ctrl,
                    "arms": [_make_arm("a")],
                }
            )
        with self.assertRaises(ValueError):
            scc.validate_locus_input(
                {
                    "locus_id": "L1",
                    "control_pool_id": "P0",
                    "control": ctrl,
                    "arms": [_make_arm("a"), "bad_entry"],
                }
            )
        with self.assertRaises(ValueError):
            scc.validate_locus_input(
                {
                    "locus_id": "L1",
                    "control_pool_id": "P0",
                    "control": ctrl,
                    "arms": [_make_arm("a"), _make_arm("a")],
                }
            )
        with self.assertRaises(ValueError):
            scc.validate_locus_input(
                {
                    "locus_id": "L1",
                    "control_pool_id": "P0",
                    "control": ctrl,
                    "arms": [_make_arm("ctrl"), _make_arm("b")],
                }
            )

        with self.assertRaises(ValueError):
            scc.compute_shared_control_covariance(ctrl, [_make_arm("a")])
        with self.assertRaises(ValueError):
            scc.compute_shared_control_covariance(
                ctrl, [_make_arm("a"), _make_arm("b")], variance_mode=cast(Any, "invalid")
            )

        with self.assertRaises(ValueError):
            scc.evaluate_locus_panel([])
        with self.assertRaises(ValueError):
            scc.evaluate_locus_panel([_make_locus("L1")], alpha=1.0)
        with self.assertRaises(ValueError):
            scc.evaluate_locus_panel([_make_locus("L1")], symmetry_margin=0.0)
        with self.assertRaises(ValueError):
            scc.evaluate_locus_panel([_make_locus("L1"), _make_locus("L1")])

        loc_2 = _make_locus("L2")
        loc_3 = _make_locus(
            "L3",
            arms=[_make_arm("a1"), _make_arm("a2"), _make_arm("a3")],
        )
        with self.assertRaises(ValueError):
            scc.evaluate_locus_panel([loc_2, loc_3])

    def test_math_contrast_bh_and_simulation_validators(self) -> None:
        with self.assertRaises(ValueError):
            scc.chi2_upper_tail(1.0, 0.0)
        with self.assertRaises(ValueError):
            scc.chi2_upper_tail(-1.0, 2.0)
        with self.assertRaises(ValueError):
            scc.regularized_incomplete_beta(0.5, 0.0, 1.0)
        with self.assertRaises(ValueError):
            scc.regularized_incomplete_beta(1.5, 1.0, 1.0)
        with self.assertRaises(ValueError):
            scc.f_upper_tail(-0.1, 2.0, 5.0)
        with self.assertRaises(ValueError):
            scc.f_upper_tail(1.0, 0.0, 5.0)
        with self.assertRaises(ValueError):
            scc.student_t_critical_value(0.0, 0.05)
        with self.assertRaises(ValueError):
            scc.cholesky_decompose([])
        with self.assertRaises(ValueError):
            scc.cholesky_decompose([[1.0, 2.0]])
        with self.assertRaises(ValueError):
            scc.solve_spd_quadratic_form([[1.0, 0.0], [0.0, 1.0]], [1.0])

        ctrl = _make_arm("ctrl")
        arms = [_make_arm("a1", mean=1.0), _make_arm("a2", mean=-1.0)]
        sigma = [[0.2, 0.1], [0.1, 0.2]]
        with self.assertRaises(ValueError):
            scc.evaluate_linear_contrast("bad_len", [1.0], [1.0, -1.0], sigma, ctrl, arms)
        with self.assertRaises(ValueError):
            scc.evaluate_linear_contrast("all_zero", [0.0, 0.0], [1.0, -1.0], sigma, ctrl, arms)
        with self.assertRaises(ValueError):
            scc.evaluate_linear_contrast(
                "zero_var", [1.0, 1.0], [1.0, -1.0], [[0.0, 0.0], [0.0, 0.0]], ctrl, arms
            )

        with self.assertRaises(ValueError):
            scc.benjamini_hochberg_full_family([("L1", 1.2)], alpha=0.05)

        with self.assertRaises(ValueError):
            scc.simulate_calibration_regime(
                regime="r",
                seed=1,
                replicates=5,
                n_control=8,
                n_arms=[10, 10],
                true_deltas=[0.0, 0.0],
            )
        with self.assertRaises(ValueError):
            scc.simulate_calibration_regime(
                regime="r", seed=1, replicates=20, n_control=8, n_arms=[10], true_deltas=[0.0, 0.0]
            )
        with self.assertRaises(ValueError):
            scc.simulate_calibration_regime(
                regime="r",
                seed=1,
                replicates=20,
                n_control=8,
                n_arms=[10, 10],
                true_deltas=[0.0, 0.0],
                sd_control=0.0,
            )
        with self.assertRaises(ValueError):
            scc.simulate_calibration_regime(
                regime="r",
                seed=1,
                replicates=20,
                n_control=8,
                n_arms=[10, 10],
                true_deltas=[0.0, 0.0],
                sd_arms=[1.0, -1.0],
            )


class TestQualificationSuiteAndCLI(unittest.TestCase):
    """Verify deterministic suite calibration, governance flags, and CLI --output."""

    def test_qualification_suite_deterministic_and_calibrated(self) -> None:
        r1 = scc.run_qualification_suite(seed=20261215, replicates=400, base_commit="a" * 40)
        r2 = scc.run_qualification_suite(seed=20261215, replicates=400, base_commit="a" * 40)
        self.assertEqual(r1, r2)
        self.assertFalse(r1["admits_real_cohorts"])
        self.assertFalse(r1["promotes_t03"])
        self.assertEqual(r1["base_commit"], "a" * 40)
        self.assertTrue(r1["all_checks_passed"])

        # Naive independent SEs must inflate sum Type-I error and deflate diff Type-I error.
        nw = r1["null_calibration_welch"]
        self.assertGreater(
            nw["sum_naive_wald_rejection_rate"], nw["sum_exact_t_rejection_rate"] + 0.05
        )
        self.assertLess(
            nw["diff_naive_wald_rejection_rate"], nw["diff_exact_t_rejection_rate"] - 0.02
        )

    def test_cli_output_overwrite_guard_and_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "nested" / "receipt.json"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = scc.main(
                    [
                        "--output",
                        str(out_file),
                        "--seed",
                        "20261215",
                        "--replicates",
                        "400",
                        "--base-commit",
                        "2043a51896f6999103bee2c1982a0547680291d9",
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertTrue(out_file.is_file())
            summary = json.loads(buf.getvalue())
            self.assertTrue(summary["all_checks_passed"])
            self.assertFalse(summary["admits_real_cohorts"])
            self.assertFalse(summary["promotes_t03"])

            payload = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(payload["base_commit"], "2043a51896f6999103bee2c1982a0547680291d9")

            # Overwrite refusal without --force.
            with self.assertRaises(FileExistsError):
                scc.main(["--output", str(out_file), "--replicates", "400"])

            # Overwrite allowed with --force.
            buf_force = io.StringIO()
            with redirect_stdout(buf_force):
                rc_force = scc.main(["--output", str(out_file), "--force", "--replicates", "400"])
            self.assertEqual(rc_force, 0)

            # Symlink refusal even with --force.
            link_path = Path(tmp) / "link.json"
            link_path.symlink_to(out_file)
            with self.assertRaises(FileExistsError):
                scc.main(["--output", str(link_path), "--force", "--replicates", "400"])

        # Stdout-only execution when --output is omitted.
        buf_std = io.StringIO()
        with redirect_stdout(buf_std):
            rc_std = scc.main(["--replicates", "400"])
        self.assertEqual(rc_std, 0)
        parsed = json.loads(buf_std.getvalue())
        self.assertFalse(parsed["admits_real_cohorts"])
        self.assertFalse(parsed["promotes_t03"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
