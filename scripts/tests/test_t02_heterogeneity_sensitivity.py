"""Offline unit and branch-coverage tests for T02 heterogeneity sensitivity harness."""

from __future__ import annotations

import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t02_heterogeneity_sensitivity as mod


def _record(
    *,
    cohort_id: str = "COH_A",
    region_id: str = "REG_1",
    effect: float = 0.5,
    se: float = 0.15,
    mean_age_cases: float = 8.0,
    sd_age_cases: float = 2.5,
    mean_age_controls: float = 8.0,
    sd_age_controls: float = 2.5,
    prop_female_cases: float = 0.5,
    prop_female_controls: float = 0.5,
) -> dict[str, object]:
    return {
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


class ValidationGuardTests(unittest.TestCase):
    def test_rejects_empty_records(self) -> None:
        with self.assertRaisesRegex(ValueError, "non-empty"):
            mod.validate_cohort_effects([])

    def test_rejects_missing_field(self) -> None:
        rec = _record()
        del rec["se"]
        with self.assertRaisesRegex(ValueError, "missing required fields"):
            mod.validate_cohort_effects([rec])

    def test_rejects_invalid_identifiers(self) -> None:
        for field in ("cohort_id", "region_id"):
            for bad_value in ("", "   ", 123, None):
                rec = _record()
                rec[field] = bad_value
                with self.assertRaisesRegex(ValueError, field):
                    mod.validate_cohort_effects([rec])

    def test_rejects_bool_nan_inf_and_non_numeric(self) -> None:
        for bad_value in (True, False, float("nan"), float("inf"), float("-inf"), "0.5"):
            rec = _record(effect=0.5)
            rec["effect"] = bad_value
            with self.assertRaisesRegex(ValueError, "effect"):
                mod.validate_cohort_effects([rec])

    def test_rejects_non_positive_se_and_age_sd(self) -> None:
        for field in ("se", "sd_age_cases", "sd_age_controls"):
            for bad_value in (0.0, -0.1):
                rec = _record()
                rec[field] = bad_value
                with self.assertRaisesRegex(ValueError, f"{field} must be > 0"):
                    mod.validate_cohort_effects([rec])

    def test_rejects_proportions_outside_unit_interval(self) -> None:
        for field in ("prop_female_cases", "prop_female_controls"):
            for bad_value in (-0.01, 1.01):
                rec = _record()
                rec[field] = bad_value
                with self.assertRaisesRegex(ValueError, r"\[0, 1\]"):
                    mod.validate_cohort_effects([rec])

    def test_rejects_duplicate_cohort_region_pair(self) -> None:
        recs = [_record(cohort_id="C1", region_id="R1"), _record(cohort_id="C1", region_id="R1")]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            mod.validate_cohort_effects(recs)

    def test_rejects_contradictory_cohort_covariates_across_regions(self) -> None:
        recs = [
            _record(cohort_id="C1", region_id="R1", mean_age_cases=8.0),
            _record(cohort_id="C1", region_id="R2", mean_age_cases=9.5),
        ]
        with self.assertRaisesRegex(ValueError, "Contradictory cohort covariate"):
            mod.validate_cohort_effects(recs)

    def test_accepts_consistent_multi_region_cohort_and_strips_ids(self) -> None:
        recs = [
            _record(cohort_id=" C1 ", region_id=" R1 "),
            _record(cohort_id="C1", region_id="R2", effect=-0.3),
        ]
        out = mod.validate_cohort_effects(recs)
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0]["cohort_id"], "C1")
        self.assertEqual(out[0]["region_id"], "R1")


class SpecialFunctionTests(unittest.TestCase):
    def test_two_sided_normal_p_exact_points(self) -> None:
        self.assertAlmostEqual(mod.two_sided_normal_p(0.0), 1.0, places=12)
        self.assertAlmostEqual(mod.two_sided_normal_p(1.959963984540054), 0.05, places=12)
        self.assertAlmostEqual(mod.two_sided_normal_p(-1.959963984540054), 0.05, places=12)
        with self.assertRaises(ValueError):
            mod.two_sided_normal_p(float("nan"))

    def test_chi2_upper_tail_series_and_cf_regimes(self) -> None:
        self.assertEqual(mod.chi2_upper_tail(0.0, 2), 1.0)
        self.assertEqual(mod.chi2_upper_tail(-1.0, 2), 1.0)
        # df = 2: exact survival function is exp(-x / 2)
        for stat in (0.5, 2.0, 3.9, 4.0, 10.0, 35.0):
            self.assertAlmostEqual(
                mod.chi2_upper_tail(stat, 2),
                math.exp(-0.5 * stat),
                places=11,
            )
        # df = 1: exact survival function is erfc(sqrt(x / 2))
        for stat in (0.2, 3.841458820694124, 12.0):
            self.assertAlmostEqual(
                mod.chi2_upper_tail(stat, 1),
                math.erfc(math.sqrt(0.5 * stat)),
                places=11,
            )
        # df = 4: exact survival function is (1 + x/2) * exp(-x/2)
        for stat in (1.0, 9.487729036781154):
            exact = (1.0 + 0.5 * stat) * math.exp(-0.5 * stat)
            self.assertAlmostEqual(mod.chi2_upper_tail(stat, 4), exact, places=11)

    def test_chi2_upper_tail_invalid_inputs(self) -> None:
        for bad_df in (0, -2, True):
            with self.assertRaisesRegex(ValueError, "df"):
                mod.chi2_upper_tail(1.0, bad_df)  # type: ignore[arg-type]
        with self.assertRaisesRegex(ValueError, "statistic"):
            mod.chi2_upper_tail(float("inf"), 2)

    def test_gamma_helpers_tiny_denominator_and_large_x(self) -> None:
        # Exercise extreme tail in continued fraction branch without overflow/underflow errors
        p_tail = mod.chi2_upper_tail(120.0, 2)
        self.assertAlmostEqual(p_tail, math.exp(-60.0), delta=1e-26)


class MetaAnalysisArithmeticTests(unittest.TestCase):
    def test_homogeneous_zero_q_and_zero_effect(self) -> None:
        recs = [
            _record(cohort_id="C1", region_id="R0", effect=0.0, se=0.2),
            _record(cohort_id="C2", region_id="R0", effect=0.0, se=0.2),
        ]
        result = mod.meta_analyze_region(recs)
        self.assertEqual(result["cochran_q"], 0.0)
        self.assertEqual(result["i_squared"], 0.0)
        self.assertEqual(result["tau_squared"], 0.0)
        self.assertEqual(result["q_p_value"], 1.0)
        self.assertEqual(result["fe_effect"], 0.0)
        self.assertEqual(result["re_effect"], 0.0)
        self.assertEqual(result["fe_p"], 1.0)
        self.assertEqual(result["re_p"], 1.0)
        self.assertFalse(result["fe_re_discordant"])
        self.assertFalse(result["loco_sign_flip"])
        self.assertEqual(result["status"], "unresolved")

    def test_exact_fe_re_cochran_q_i2_tau2_arithmetic(self) -> None:
        # Hand-verifiable 3-cohort heterogeneous example
        effects = [1.0, 0.2, -0.1]
        ses = [0.2, 0.25, 0.2]
        recs = [
            _record(cohort_id=f"C{i}", region_id="R_EXACT", effect=y, se=s)
            for i, (y, s) in enumerate(zip(effects, ses, strict=True), 1)
        ]
        result = mod.meta_analyze_region(recs)

        weights = [1.0 / (s * s) for s in ses]
        sum_w = sum(weights)
        sum_w2 = sum(w * w for w in weights)
        fe_eff = sum(w * y for w, y in zip(weights, effects, strict=True)) / sum_w
        fe_se = 1.0 / math.sqrt(sum_w)
        q_stat = sum(w * ((y - fe_eff) ** 2) for w, y in zip(weights, effects, strict=True))
        df = 2
        i2 = 100.0 * (q_stat - df) / q_stat
        c_val = sum_w - sum_w2 / sum_w
        tau2 = (q_stat - df) / c_val
        re_w = [1.0 / (s * s + tau2) for s in ses]
        re_eff = sum(w * y for w, y in zip(re_w, effects, strict=True)) / sum(re_w)
        re_se = 1.0 / math.sqrt(sum(re_w))

        self.assertAlmostEqual(result["fe_effect"] or 0.0, fe_eff, places=12)
        self.assertAlmostEqual(result["fe_se"] or 0.0, fe_se, places=12)
        self.assertAlmostEqual(result["cochran_q"] or 0.0, q_stat, places=12)
        self.assertEqual(result["df"], df)
        self.assertAlmostEqual(result["i_squared"] or 0.0, i2, places=12)
        self.assertAlmostEqual(result["tau_squared"] or 0.0, tau2, places=12)
        self.assertAlmostEqual(result["re_effect"] or 0.0, re_eff, places=12)
        self.assertAlmostEqual(result["re_se"] or 0.0, re_se, places=12)
        self.assertAlmostEqual(
            result["q_p_value"] or 0.0,
            math.exp(-0.5 * q_stat),
            places=11,
        )
        self.assertTrue(result["fe_re_significance_discordant"])
        self.assertTrue(result["fe_re_discordant"])
        self.assertEqual(result["status"], "fe_only_fragile")

    def test_fe_re_sign_discordance_detected(self) -> None:
        # High-precision positive cohort outweighs two lower-precision negative cohorts in FE,
        # while DerSimonian-Laird tau^2 equalizes weights so RE flips negative.
        recs = [
            _record(cohort_id="C1", region_id="R_SIGN", effect=0.40, se=0.05),
            _record(cohort_id="C2", region_id="R_SIGN", effect=-0.50, se=0.25),
            _record(cohort_id="C3", region_id="R_SIGN", effect=-0.50, se=0.25),
        ]
        result = mod.meta_analyze_region(recs)
        self.assertGreater(result["fe_effect"] or 0.0, 0.0)
        self.assertLess(result["re_effect"] or 0.0, 0.0)
        self.assertTrue(result["fe_re_sign_discordant"])
        self.assertTrue(result["fe_re_discordant"])

    def test_loco_sign_flip_two_and_three_cohorts(self) -> None:
        recs_two = [
            _record(cohort_id="C_POS", region_id="R_TWO", effect=0.9, se=0.15),
            _record(cohort_id="C_NEG", region_id="R_TWO", effect=-0.3, se=0.20),
        ]
        res_two = mod.meta_analyze_region(recs_two)
        self.assertTrue(res_two["loco_evaluated"])
        self.assertTrue(res_two["loco_sign_flip"])
        self.assertEqual(res_two["most_influential_cohort"], "C_POS")
        self.assertEqual(len(res_two["loco_estimates"]), 2)

        recs_three = [
            _record(cohort_id="C_OUT", region_id="R_THREE", effect=1.3, se=0.14),
            _record(cohort_id="C_N1", region_id="R_THREE", effect=-0.25, se=0.16),
            _record(cohort_id="C_N2", region_id="R_THREE", effect=-0.20, se=0.16),
        ]
        res_three = mod.meta_analyze_region(recs_three)
        self.assertTrue(res_three["loco_sign_flip"])
        self.assertEqual(res_three["most_influential_cohort"], "C_OUT")
        self.assertEqual(res_three["status"], "heterogeneous_or_loco_unstable")

    def test_single_cohort_held_and_parameter_guards(self) -> None:
        single = mod.meta_analyze_region([_record(cohort_id="C1", region_id="R_HOLD")])
        self.assertEqual(single["status"], "held_insufficient_cohorts")
        self.assertIsNone(single["fe_effect"])
        self.assertIsNone(single["re_effect"])
        self.assertFalse(single["loco_evaluated"])
        self.assertEqual(single["loco_estimates"], [])

        with self.assertRaisesRegex(ValueError, "alpha"):
            mod.meta_analyze_region([_record()], alpha=1.0)
        with self.assertRaisesRegex(ValueError, "max_i_squared"):
            mod.meta_analyze_region([_record()], max_i_squared=120.0)
        with self.assertRaisesRegex(ValueError, "exactly one region"):
            mod.meta_analyze_region(
                [_record(cohort_id="C1", region_id="R1"), _record(cohort_id="C2", region_id="R2")]
            )


class CovariateBalanceTests(unittest.TestCase):
    def test_exact_age_and_sex_smd_and_imbalance_flags(self) -> None:
        recs = [
            _record(
                cohort_id="C_BAL",
                region_id="R1",
                mean_age_cases=10.0,
                sd_age_cases=4.0,
                mean_age_controls=10.0,
                sd_age_controls=4.0,
                prop_female_cases=0.50,
                prop_female_controls=0.50,
            ),
            _record(
                cohort_id="C_BAL",
                region_id="R2",
                mean_age_cases=10.0,
                sd_age_cases=4.0,
                mean_age_controls=10.0,
                sd_age_controls=4.0,
                prop_female_cases=0.50,
                prop_female_controls=0.50,
            ),
            _record(
                cohort_id="C_AGE",
                region_id="R1",
                mean_age_cases=14.0,
                sd_age_cases=3.0,
                mean_age_controls=10.0,
                sd_age_controls=5.0,
                prop_female_cases=0.50,
                prop_female_controls=0.50,
            ),
            _record(
                cohort_id="C_SEX",
                region_id="R1",
                mean_age_cases=10.0,
                sd_age_cases=3.0,
                mean_age_controls=10.0,
                sd_age_controls=3.0,
                prop_female_cases=0.80,
                prop_female_controls=0.40,
            ),
        ]
        summary = mod.audit_cohort_covariate_balance(recs, max_abs_smd=0.25)
        self.assertEqual(summary["cohort_count"], 3)
        self.assertEqual(summary["age_imbalanced_cohorts"], ["C_AGE"])
        self.assertEqual(summary["sex_imbalanced_cohorts"], ["C_SEX"])
        self.assertEqual(summary["any_imbalanced_cohorts"], ["C_AGE", "C_SEX"])

        by_id = {row["cohort_id"]: row for row in summary["cohorts"]}
        expected_age_pooled = math.sqrt(0.5 * (9.0 + 25.0))
        self.assertAlmostEqual(by_id["C_AGE"]["age_pooled_sd"], expected_age_pooled, places=12)
        self.assertAlmostEqual(by_id["C_AGE"]["age_smd"], 4.0 / expected_age_pooled, places=12)

        expected_sex_var = 0.5 * (0.8 * 0.2 + 0.4 * 0.6)
        self.assertAlmostEqual(by_id["C_SEX"]["sex_risk_diff"], 0.4, places=12)
        self.assertAlmostEqual(
            by_id["C_SEX"]["sex_smd"] or 0.0,
            0.4 / math.sqrt(expected_sex_var),
            places=12,
        )

    def test_zero_variance_binary_sex_edge_cases(self) -> None:
        recs = [
            _record(
                cohort_id="C_ALL_ZERO",
                region_id="R1",
                prop_female_cases=0.0,
                prop_female_controls=0.0,
            ),
            _record(
                cohort_id="C_SEP",
                region_id="R1",
                prop_female_cases=1.0,
                prop_female_controls=0.0,
            ),
        ]
        summary = mod.audit_cohort_covariate_balance(recs, max_abs_smd=0.25)
        by_id = {row["cohort_id"]: row for row in summary["cohorts"]}
        self.assertEqual(by_id["C_ALL_ZERO"]["sex_smd"], 0.0)
        self.assertFalse(by_id["C_ALL_ZERO"]["sex_imbalanced"])
        self.assertIsNone(by_id["C_SEP"]["sex_smd"])
        self.assertEqual(by_id["C_SEP"]["sex_risk_diff"], 1.0)
        self.assertTrue(by_id["C_SEP"]["sex_imbalanced"])

    def test_invalid_max_abs_smd(self) -> None:
        with self.assertRaisesRegex(ValueError, "max_abs_smd"):
            mod.audit_cohort_covariate_balance([_record()], max_abs_smd=0.0)


class BenjaminiHochbergAndMultiCohortTests(unittest.TestCase):
    def test_bh_exact_step_up_and_all_held_and_guards(self) -> None:
        bh = mod.benjamini_hochberg_family(
            [("R1", 0.005), ("R2", 0.04), ("R3", 0.03), ("R4", None), ("R5", 0.90)],
            family="fixed_effect",
            alpha=0.05,
        )
        self.assertEqual(bh["family_size"], 5)
        self.assertEqual(bh["tested_count"], 4)
        self.assertEqual(bh["held_count"], 1)
        self.assertEqual(bh["significant_count"], 1)
        by_id = {row["region_id"]: row for row in bh["results"]}
        # Full-family denominator m = family_size = 5 (retaining held R4)
        self.assertAlmostEqual(by_id["R1"]["q_bh"] or 0.0, 0.025, places=12)
        # p_(2)=0.03 -> 5/2*0.03=0.075, p_(3)=0.04 -> 5/3*0.04=0.066667; monotone min = 5/3*0.04
        self.assertAlmostEqual(by_id["R3"]["q_bh"] or 0.0, 5.0 / 3.0 * 0.04, places=12)
        self.assertAlmostEqual(by_id["R2"]["q_bh"] or 0.0, 5.0 / 3.0 * 0.04, places=12)
        self.assertAlmostEqual(by_id["R5"]["q_bh"] or 0.0, 1.0, places=12)
        self.assertIsNone(by_id["R4"]["q_bh"])
        self.assertEqual(by_id["R4"]["disposition"], "held")

        all_held = mod.benjamini_hochberg_family(
            [("R_ONLY", None)],
            family="random_effects",
            alpha=0.05,
        )
        self.assertEqual(all_held["tested_count"], 0)
        self.assertEqual(all_held["held_count"], 1)

        with self.assertRaisesRegex(ValueError, "alpha"):
            mod.benjamini_hochberg_family([("R1", 0.1)], family="fixed_effect", alpha=0.0)
        with self.assertRaisesRegex(ValueError, "p_raw"):
            mod.benjamini_hochberg_family([("R1", 1.5)], family="fixed_effect", alpha=0.05)

    def test_bh_full_family_denominator_blocks_false_promotion_with_held_region(self) -> None:
        bh = mod.benjamini_hochberg_family(
            [("R", 0.03), ("held", None)],
            family="random_effects",
            alpha=0.05,
        )
        self.assertEqual(bh["family_size"], 2)
        self.assertEqual(bh["tested_count"], 1)
        self.assertEqual(bh["held_count"], 1)
        self.assertEqual(bh["significant_count"], 0)
        by_id = {row["region_id"]: row for row in bh["results"]}
        self.assertAlmostEqual(by_id["R"]["q_bh"] or 0.0, 0.06, places=12)
        self.assertIsNone(by_id["held"]["q_bh"])
        self.assertEqual(by_id["held"]["disposition"], "held")

        # End-to-end check: p_raw ~= 0.03 alongside a held region yields q_bh ~= 0.06 >= 0.05
        # and must stay unresolved rather than being promoted to robust_replicated.
        z_for_p03 = 2.1700903775845606
        se_each = 0.2
        effect_each = z_for_p03 * (se_each / math.sqrt(2.0))
        recs = [
            _record(cohort_id="C1", region_id="R", effect=effect_each, se=se_each),
            _record(cohort_id="C2", region_id="R", effect=effect_each, se=se_each),
            _record(cohort_id="C1", region_id="R_HELD", effect=0.80, se=0.15),
        ]
        report = mod.evaluate_multi_cohort_sensitivity(recs, alpha=0.05)
        by_region = {row["region_id"]: row for row in report["regions"]}
        self.assertAlmostEqual(by_region["R"]["fe_p"] or 0.0, 0.03, places=6)
        self.assertAlmostEqual(by_region["R"]["re_p"] or 0.0, 0.03, places=6)
        self.assertAlmostEqual(by_region["R"]["fe_q_bh"] or 0.0, 0.06, places=6)
        self.assertAlmostEqual(by_region["R"]["re_q_bh"] or 0.0, 0.06, places=6)
        self.assertEqual(by_region["R"]["status"], "unresolved")
        self.assertEqual(by_region["R_HELD"]["status"], "held_insufficient_cohorts")
        self.assertIsNone(by_region["R_HELD"]["fe_q_bh"])
        self.assertIsNone(by_region["R_HELD"]["re_q_bh"])

    def test_evaluate_all_five_region_statuses_and_dual_bh(self) -> None:
        recs = [
            # 1. robust_replicated
            _record(cohort_id="C1", region_id="R_ROBUST", effect=0.80, se=0.12),
            _record(cohort_id="C2", region_id="R_ROBUST", effect=0.82, se=0.12),
            _record(cohort_id="C3", region_id="R_ROBUST", effect=0.78, se=0.12),
            # 2. fe_only_fragile
            _record(cohort_id="C1", region_id="R_FRAGILE", effect=0.95, se=0.12),
            _record(cohort_id="C2", region_id="R_FRAGILE", effect=0.10, se=0.12),
            _record(cohort_id="C3", region_id="R_FRAGILE", effect=0.05, se=0.12),
            # 3. heterogeneous_or_loco_unstable (RE significant yet I^2 > 50%)
            _record(cohort_id="C1", region_id="R_HET_RE", effect=1.80, se=0.12),
            _record(cohort_id="C2", region_id="R_HET_RE", effect=0.90, se=0.12),
            _record(cohort_id="C3", region_id="R_HET_RE", effect=1.20, se=0.12),
            # 4. unresolved
            _record(cohort_id="C1", region_id="R_UNRES", effect=0.02, se=0.25),
            _record(cohort_id="C2", region_id="R_UNRES", effect=0.01, se=0.25),
            _record(cohort_id="C3", region_id="R_UNRES", effect=0.03, se=0.25),
            # 5. held_insufficient_cohorts
            _record(cohort_id="C1", region_id="R_HELD", effect=0.90, se=0.15),
        ]
        report = mod.evaluate_multi_cohort_sensitivity(recs)
        self.assertEqual(report["total_regions"], 5)
        self.assertEqual(report["tested_regions"], 4)
        self.assertEqual(report["held_regions"], 1)
        by_region = {row["region_id"]: row for row in report["regions"]}
        self.assertEqual(by_region["R_ROBUST"]["status"], "robust_replicated")
        self.assertEqual(by_region["R_FRAGILE"]["status"], "fe_only_fragile")
        self.assertEqual(by_region["R_HET_RE"]["status"], "heterogeneous_or_loco_unstable")
        self.assertEqual(by_region["R_UNRES"]["status"], "unresolved")
        self.assertEqual(by_region["R_HELD"]["status"], "held_insufficient_cohorts")

        # Verify every region exports full FE/RE BH fields and heterogeneity metrics
        self.assertEqual(len(report["bh_fe_summary"]["results"]), 5)
        self.assertEqual(len(report["bh_re_summary"]["results"]), 5)
        for region_id in ("R_ROBUST", "R_FRAGILE", "R_HET_RE", "R_UNRES"):
            row = by_region[region_id]
            self.assertIsNotNone(row["fe_p"])
            self.assertIsNotNone(row["fe_q_bh"])
            self.assertIsNotNone(row["re_p"])
            self.assertIsNotNone(row["re_q_bh"])
            self.assertIsNotNone(row["i_squared"])
            self.assertIsNotNone(row["tau_squared"])


class QualificationSuiteAndCLITests(unittest.TestCase):
    def test_qualification_suite_passes_and_rejects_bad_seed(self) -> None:
        suite = mod.run_qualification_suite(seed=20261215)
        self.assertTrue(suite["all_checks_passed"])
        self.assertFalse(suite["admits_real_cohorts"])
        self.assertFalse(suite["promotes_t02_results"])
        self.assertEqual(len(suite["scenarios"]), 4)
        for outcome in suite["scenarios"].values():
            self.assertTrue(outcome["passed"])

        with self.assertRaisesRegex(ValueError, "seed"):
            mod.run_qualification_suite(seed=True)  # type: ignore[arg-type]

    def test_cli_determinism_md013_and_overwrite_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_a = root / "run_a"
            out_b = root / "run_b"

            buf_a = io.StringIO()
            with redirect_stdout(buf_a):
                rc_a = mod.main(["--out-dir", str(out_a), "--seed", "20261215"])
            self.assertEqual(rc_a, 0)
            receipt_a = json.loads(buf_a.getvalue())
            self.assertFalse(receipt_a["admits_real_cohorts"])
            self.assertFalse(receipt_a["promotes_t02_results"])
            self.assertTrue(receipt_a["all_checks_passed"])

            buf_b = io.StringIO()
            with redirect_stdout(buf_b):
                rc_b = mod.main(["--out-dir", str(out_b), "--seed", "20261215"])
            self.assertEqual(rc_b, 0)
            receipt_b = json.loads(buf_b.getvalue())
            self.assertEqual(receipt_a["artifact_sha256"], receipt_b["artifact_sha256"])

            for filename in (
                "t02-heterogeneity-sensitivity.json",
                "method-spec.json",
                "README.md",
            ):
                self.assertEqual(
                    (out_a / filename).read_bytes(),
                    (out_b / filename).read_bytes(),
                )

            # Verify MD013 compliance (<= 80 chars on prose lines) for generated README
            for line in (out_a / "README.md").read_text(encoding="utf-8").splitlines():
                if not line.lstrip().startswith("|"):
                    self.assertLessEqual(len(line), 80, f"MD013 violation: {line!r}")

            # Existing directory overwrite refusal
            with self.assertRaises(FileExistsError):
                mod.write_qualification_artifacts(out_a, seed=20261215)

            # Existing symlink overwrite refusal
            symlink_target = root / "symlink_out"
            symlink_target.symlink_to(out_a)
            with self.assertRaises(FileExistsError):
                mod.write_qualification_artifacts(symlink_target, seed=20261215)


if __name__ == "__main__":
    unittest.main()
