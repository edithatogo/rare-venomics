"""Unit tests for scripts/t04_hierarchical_calibration.py."""

from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import t04_hierarchical_calibration as t04


def _sample_rows() -> list[dict[str, object]]:
    return [
        {
            "study_id": "S1",
            "disease": "Kabuki",
            "region_id": "reg1",
            "effect": 0.80,
            "se": 0.15,
            "n_cases": 11,
            "n_controls": 11,
            "ontology_group": "chromatin",
            "outcome_edge_excluded": True,
        },
        {
            "study_id": "S2",
            "disease": "Sotos",
            "region_id": "reg1",
            "effect": 0.85,
            "se": 0.15,
            "n_cases": 12,
            "n_controls": 12,
            "ontology_group": "chromatin",
            "outcome_edge_excluded": True,
        },
        {
            "study_id": "S3",
            "disease": "Weaver",
            "region_id": "reg1",
            "effect": 0.75,
            "se": 0.20,
            "n_cases": 10,
            "n_controls": 10,
            "ontology_group": "chromatin",
            "outcome_edge_excluded": True,
        },
    ]


class TestT04HierarchicalCalibration(unittest.TestCase):
    def test_validation_and_outcome_edge_exclusion(self) -> None:
        with self.assertRaises(ValueError):
            t04.validate_effect_rows([])

        base = _sample_rows()[0]
        bad_cases: list[dict[str, object]] = [
            {**base, "study_id": ""},
            {**base, "effect": True},
            {**base, "effect": float("nan")},
            {**base, "se": 0.0},
            {**base, "se": -0.2},
            {**base, "n_cases": 0},
            {**base, "n_controls": True},
            {**base, "outcome_edge_excluded": "yes"},
            {**base, "outcome_edge_excluded": False},
        ]
        for bad in bad_cases:
            with self.assertRaises(ValueError):
                t04.validate_effect_rows([bad])

        with self.assertRaises(ValueError):
            t04.validate_effect_rows([base, dict(base)])

    def test_no_pooling_and_complete_pooling(self) -> None:
        rows = _sample_rows()
        unpooled = t04.fit_no_pooling(rows)
        self.assertEqual(len(unpooled), 3)
        self.assertEqual(unpooled[0]["region_id"], "reg1")
        self.assertLess(unpooled[0]["ci_low"], unpooled[0]["effect"])
        self.assertGreater(unpooled[0]["ci_high"], unpooled[0]["effect"])

        cp = t04.fit_complete_pooling(rows)
        self.assertEqual(cp["k"], 3)
        self.assertEqual(cp["df"], 2)
        self.assertAlmostEqual(cp["i_squared"], 0.0, places=6)

        cp1 = t04.fit_complete_pooling([rows[0]])
        self.assertEqual(cp1["df"], 0)
        self.assertEqual(cp1["p_heterogeneity"], 1.0)
        self.assertEqual(cp1["i_squared"], 0.0)

    def test_hierarchical_dl_and_pm_estimators(self) -> None:
        rows = _sample_rows()
        fit1 = t04.fit_hierarchical_normal_normal([rows[0]], estimator="pm")
        self.assertEqual(fit1["tau_squared"], 0.0)
        self.assertEqual(fit1["studies"][0]["shrinkage_weight"], 1.0)

        fit_uni = t04.fit_hierarchical_normal_normal(rows, estimator="pm")
        self.assertEqual(fit_uni["tau_squared"], 0.0)
        self.assertEqual(fit_uni["studies"][0]["posterior_sd_conditional"], 0.0)

        sample = _sample_rows()
        het_rows = [
            {**sample[0], "effect": 1.8, "se": 0.1},
            {**sample[1], "effect": -1.4, "se": 0.1},
            {**sample[2], "effect": 0.2, "se": 0.1},
        ]
        fit_dl = t04.fit_hierarchical_normal_normal(het_rows, estimator="dl")
        fit_pm = t04.fit_hierarchical_normal_normal(het_rows, estimator="pm")
        self.assertGreater(fit_dl["tau_squared"], 1.0)
        self.assertGreater(fit_pm["tau_squared"], 1.0)
        self.assertGreater(fit_pm["i_squared"], 0.9)
        for st in fit_pm["studies"]:
            self.assertGreater(st["shrinkage_weight"], 0.0)
            self.assertLess(st["shrinkage_weight"], 1.0)
            self.assertGreater(st["posterior_sd_marginal"], st["posterior_sd_conditional"])

        with self.assertRaises(ValueError):
            t04.fit_hierarchical_normal_normal(rows, estimator="bad")  # type: ignore[arg-type]

    def test_pm_matches_exact_two_study_solution_across_scales(self) -> None:
        cases = [
            ([-1.0, 1.0], [0.1, 0.1]),
            ([-0.4, 1.7], [0.2, 0.7]),
            ([-0.1, 0.1], [0.14, 0.14]),
            ([-0.1, 0.1], [0.3, 0.4]),
        ]
        for effects, ses in cases:
            # With two studies Q(tau2) = (y1-y2)^2 / (s1^2+s2^2+2*tau2).
            exact = max(0.0, ((effects[0] - effects[1]) ** 2 - sum(s * s for s in ses)) / 2)
            for scale in (1e-12, 1e-7, 1.0, 1e7, 1e12):
                with self.subTest(effects=effects, ses=ses, scale=scale):
                    scaled_effects = [y * scale for y in effects]
                    scaled_ses = [s * scale for s in ses]
                    tau2 = t04._tau_squared_pm(scaled_effects, scaled_ses)
                    expected = exact * scale**2
                    if expected == 0.0:
                        self.assertEqual(tau2, 0.0)
                    else:
                        self.assertTrue(
                            math.isclose(tau2, expected, rel_tol=5e-11, abs_tol=0.0),
                            f"{tau2=} differs from {expected=}",
                        )
                        self.assertAlmostEqual(
                            t04._q_profile(scaled_effects, scaled_ses, tau2), 1.0, places=10
                        )

    def test_pm_fit_is_scale_equivariant(self) -> None:
        rows = [
            {**row, "effect": effect, "se": se}
            for row, effect, se in zip(
                _sample_rows(), [0.8, -0.4, 1.5], [0.15, 0.3, 0.2], strict=True
            )
        ]
        reference = t04.fit_hierarchical_normal_normal(rows, estimator="pm")
        for scale in (1e-9, 1e-4, 1e4, 1e9):
            scaled_rows = [
                {**row, "effect": float(row["effect"]) * scale, "se": float(row["se"]) * scale}
                for row in rows
            ]
            fitted = t04.fit_hierarchical_normal_normal(scaled_rows, estimator="pm")
            with self.subTest(scale=scale):
                for field, factor in (
                    ("tau_squared", scale**2),
                    ("grand_mean", scale),
                    ("grand_se", scale),
                    ("cochran_q", 1.0),
                    ("i_squared", 1.0),
                ):
                    self.assertTrue(
                        math.isclose(fitted[field] / factor, reference[field], rel_tol=1e-10),
                        field,
                    )
                for actual, expected in zip(fitted["studies"], reference["studies"], strict=True):
                    self.assertAlmostEqual(
                        actual["shrinkage_weight"], expected["shrinkage_weight"], places=10
                    )
                    for field in (
                        "posterior_mean",
                        "posterior_sd_conditional",
                        "posterior_sd_marginal",
                        "ci_low",
                        "ci_high",
                    ):
                        self.assertTrue(
                            math.isclose(actual[field] / scale, expected[field], rel_tol=1e-10),
                            field,
                        )

    def test_selective_pooling_groups_and_multi_region_identity(self) -> None:
        sample = _sample_rows()
        rows = [
            {**sample[0], "study_id": "A1", "ontology_group": "g_uni", "effect": 1.0, "se": 0.15},
            {**sample[1], "study_id": "A2", "ontology_group": "g_uni", "effect": 1.05, "se": 0.15},
            {**sample[0], "study_id": "B1", "ontology_group": "g_het", "effect": 2.0, "se": 0.1},
            {**sample[1], "study_id": "B2", "ontology_group": "g_het", "effect": -2.0, "se": 0.1},
            {**sample[2], "study_id": "C1", "ontology_group": "g_one", "effect": 0.4, "se": 0.2},
        ]
        sel = t04.fit_selective_pooling(rows, i2_threshold=0.5)
        by_group = {g["ontology_group"]: g for g in sel["groups"]}
        self.assertTrue(by_group["g_uni"]["pooled"])
        self.assertFalse(by_group["g_het"]["pooled"])
        self.assertEqual(
            by_group["g_het"]["reason"],
            "heterogeneity_exceeds_threshold_fallback_unpooled",
        )
        self.assertFalse(by_group["g_one"]["pooled"])
        self.assertEqual(by_group["g_one"]["reason"], "singleton_group_no_pooling")
        self.assertEqual(len(sel["studies"]), 5)

        # Multi-region rows from one study must preserve distinct regional identities.
        multi_reg = [
            {**sample[0], "study_id": "S1", "region_id": "r1", "effect": 1.0, "se": 0.1},
            {**sample[0], "study_id": "S1", "region_id": "r2", "effect": 2.0, "se": 0.1},
        ]
        sel_multi = t04.fit_selective_pooling(multi_reg, i2_threshold=0.5)
        self.assertEqual([s["region_id"] for s in sel_multi["studies"]], ["r1", "r2"])
        self.assertEqual([s["observed_effect"] for s in sel_multi["studies"]], [1.0, 2.0])
        inv_multi = t04.verify_incremental_refit_invariance(multi_reg, seed=7, n_permutations=4)
        self.assertTrue(inv_multi["passed"])

        with self.assertRaises(ValueError):
            t04.fit_selective_pooling(rows, i2_threshold=1.5)

    def test_loso_whole_study_exclusion_and_negative_transfer(self) -> None:
        rows = _sample_rows()
        with self.assertRaises(ValueError):
            t04.evaluate_loso_holdout([rows[0]])
        with self.assertRaises(ValueError):
            t04.evaluate_loso_holdout(rows, prior_null_sd=0.0)

        # Two rows from the same study must be rejected (only 1 distinct study).
        single_study_two_regions = [
            {**rows[0], "study_id": "S1", "region_id": "r1", "effect": 1.0, "se": 0.1},
            {**rows[0], "study_id": "S1", "region_id": "r2", "effect": 2.0, "se": 0.1},
        ]
        with self.assertRaises(ValueError):
            t04.evaluate_loso_holdout(single_study_two_regions)

        # Two studies with two regions each: holding out S1 removes both S1 rows.
        two_studies_multi = [
            {**rows[0], "study_id": "S1", "region_id": "r1", "effect": 1.0, "se": 0.1},
            {**rows[0], "study_id": "S1", "region_id": "r2", "effect": 1.1, "se": 0.1},
            {**rows[1], "study_id": "S2", "region_id": "r1", "effect": 0.9, "se": 0.1},
            {**rows[1], "study_id": "S2", "region_id": "r2", "effect": 1.0, "se": 0.1},
        ]
        res_multi = t04.evaluate_loso_holdout(two_studies_multi)
        self.assertEqual(res_multi["k_studies"], 2)
        self.assertEqual(res_multi["n_holdouts"], 4)

        # Multi-region LOSO must pool strictly within the held region, never across regions.
        distinct_regions = [
            {**rows[0], "study_id": "S1", "region_id": "r_pos", "effect": 5.0, "se": 0.1},
            {**rows[0], "study_id": "S1", "region_id": "r_neg", "effect": -5.0, "se": 0.1},
            {**rows[1], "study_id": "S2", "region_id": "r_pos", "effect": 5.05, "se": 0.1},
            {**rows[1], "study_id": "S2", "region_id": "r_neg", "effect": -5.05, "se": 0.1},
            {**rows[2], "study_id": "S3", "region_id": "r_pos", "effect": 4.95, "se": 0.1},
            {**rows[2], "study_id": "S3", "region_id": "r_neg", "effect": -4.95, "se": 0.1},
        ]
        res_distinct = t04.evaluate_loso_holdout(distinct_regions)
        self.assertEqual(res_distinct["k_studies"], 3)
        self.assertEqual(res_distinct["n_holdouts"], 6)
        for model_name in (
            "complete_pooling",
            "hierarchical_dl",
            "hierarchical_pm",
            "selective_pooling",
        ):
            self.assertLess(res_distinct["models"][model_name]["rmse"], 0.15)
            self.assertFalse(res_distinct["models"][model_name]["negative_transfer_detected"])

        # A region present in only one study cannot be evaluated under LOSO.
        singleton_region = [
            {**rows[0], "study_id": "S1", "region_id": "r1", "effect": 1.0, "se": 0.1},
            {**rows[0], "study_id": "S1", "region_id": "r_only_s1", "effect": 2.0, "se": 0.1},
            {**rows[1], "study_id": "S2", "region_id": "r1", "effect": 1.0, "se": 0.1},
        ]
        with self.assertRaisesRegex(ValueError, "r_only_s1"):
            t04.evaluate_loso_holdout(singleton_region)

        het_group = [
            {**rows[0], "study_id": "D1", "ontology_group": "g1", "effect": 2.5, "se": 0.1},
            {**rows[1], "study_id": "D2", "ontology_group": "g1", "effect": -2.5, "se": 0.1},
            {**rows[2], "study_id": "D3", "ontology_group": "g1", "effect": 2.4, "se": 0.1},
            {**rows[2], "study_id": "D4", "ontology_group": "g2", "effect": -0.1, "se": 0.15},
        ]
        loso = t04.evaluate_loso_holdout(het_group, i2_threshold=0.5)
        self.assertEqual(loso["k_studies"], 4)
        self.assertTrue(loso["models"]["complete_pooling"]["negative_transfer_detected"])
        self.assertFalse(loso["models"]["zero_null_baseline"]["negative_transfer_detected"])

        inv = t04.verify_incremental_refit_invariance(het_group, seed=42, n_permutations=4)
        self.assertTrue(inv["passed"])
        self.assertLessEqual(inv["max_abs_diff_posterior_mean"], 1e-12)

    def test_loso_keeps_opposite_regional_effects_separate(self) -> None:
        for n_studies in (2, 3):
            with self.subTest(n_studies=n_studies):
                rows = [
                    {**study, "region_id": region, "effect": effect, "se": 0.1}
                    for study in _sample_rows()[:n_studies]
                    for region, effect in (("up", 1.0), ("down", -1.0))
                ]
                result = t04.evaluate_loso_holdout(rows)
                self.assertEqual(result["k_studies"], n_studies)
                self.assertEqual(result["n_holdouts"], 2 * n_studies)
                for model, metrics in result["models"].items():
                    with self.subTest(model=model):
                        self.assertEqual(metrics["n_holdouts"], 2 * n_studies)
                        if model == "zero_null_baseline":
                            self.assertAlmostEqual(metrics["rmse"], 1.0)
                        else:
                            self.assertAlmostEqual(metrics["rmse"], 0.0)
                            self.assertEqual(metrics["coverage_95"], 1.0)
                            self.assertFalse(metrics["negative_transfer_detected"])

    def test_loso_excludes_the_held_study_from_regional_fits(self) -> None:
        rows = [
            {**study, "region_id": region, "effect": sign * magnitude, "se": 0.1}
            for study, magnitude in zip(_sample_rows()[:2], (1.0, 2.0), strict=True)
            for region, sign in (("up", 1.0), ("down", -1.0))
        ]
        with (
            mock.patch.object(t04, "fit_complete_pooling", wraps=t04.fit_complete_pooling) as cp,
            mock.patch.object(
                t04, "fit_hierarchical_normal_normal", wraps=t04.fit_hierarchical_normal_normal
            ) as hierarchical,
        ):
            result = t04.evaluate_loso_holdout(rows)
        # Each held region can use only its counterpart from the other study.
        expected_training = {((row["study_id"], row["region_id"]),) for row in rows}
        for fit in (cp, hierarchical):
            observed_training = {
                tuple((row["study_id"], row["region_id"]) for row in call.args[0])
                for call in fit.call_args_list
            }
            self.assertEqual(observed_training, expected_training)
        for model, metrics in result["models"].items():
            if model != "zero_null_baseline":
                with self.subTest(model=model):
                    self.assertAlmostEqual(metrics["rmse"], 1.0)

    def test_loso_rejects_region_without_an_independent_training_study(self) -> None:
        rows = _sample_rows()[:2]
        rows.append({**rows[0], "region_id": "r_only_s1"})
        with self.assertRaisesRegex(ValueError, "region 'r_only_s1'.*study 'S1'"):
            t04.evaluate_loso_holdout(rows)

    def test_calibration_suite_and_cli(self) -> None:
        report = t04.run_calibration_suite()
        self.assertFalse(report["real_clinical_data"])
        self.assertFalse(report["promotes_t04_results"])
        by_name = {r["regime"]: r for r in report["regimes"]}
        self.assertEqual(len(by_name), 4)
        self.assertTrue(by_name["discordant_negative_transfer_trap"]["pm_negative_transfer"])
        self.assertLess(
            by_name["discordant_negative_transfer_trap"]["selective_loso_rmse"],
            by_name["discordant_negative_transfer_trap"]["pm_loso_rmse"],
        )
        for row in report["regimes"]:
            self.assertTrue(row["refit_invariance_passed"])

        expected_models = {
            "zero_null_baseline",
            "complete_pooling",
            "hierarchical_dl",
            "hierarchical_pm",
            "selective_pooling",
        }
        expected_metric_fields = {
            "model",
            "n_holdouts",
            "rmse",
            "mae",
            "mean_log_score",
            "coverage_95",
            "delta_mse_vs_baseline",
            "delta_log_score_vs_baseline",
            "negative_transfer_detected",
        }
        expected_holdouts = {
            name: t04.evaluate_loso_holdout(rows)
            for name, rows in t04._build_synthetic_regimes(t04.CALIBRATION_SEED)
        }

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "t04_out"
            rc = t04.main(["--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            loaded = json.loads((out_dir / "t04-calibration-report.json").read_text("utf-8"))
            self.assertEqual(loaded, report)
            for regime in loaded["regimes"]:
                holdout = regime["holdout"]
                self.assertEqual(holdout, expected_holdouts[regime["regime"]])
                self.assertEqual(set(holdout["models"]), expected_models)
                self.assertEqual(holdout["baseline_model"], "zero_null_baseline")
                for model, metrics in holdout["models"].items():
                    self.assertEqual(set(metrics), expected_metric_fields)
                    self.assertEqual(metrics["model"], model)
                    self.assertEqual(metrics["n_holdouts"], holdout["n_holdouts"])
            readme_text = (out_dir / "README.md").read_text("utf-8")
            self.assertIn("T04 Hierarchical Regional Model Qualification", readme_text)
            with self.assertRaises(FileExistsError):
                t04.main(["--out-dir", str(out_dir)])


if __name__ == "__main__":
    unittest.main()
