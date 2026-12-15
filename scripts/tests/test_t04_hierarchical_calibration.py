"""Unit tests for scripts/t04_hierarchical_calibration.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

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

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "t04_out"
            rc = t04.main(["--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            loaded = json.loads((out_dir / "t04-calibration-report.json").read_text("utf-8"))
            self.assertEqual(loaded["input_sha256"], report["input_sha256"])
            readme_text = (out_dir / "README.md").read_text("utf-8")
            self.assertIn("T04 Hierarchical Regional Model Qualification", readme_text)
            with self.assertRaises(FileExistsError):
                t04.main(["--out-dir", str(out_dir)])


if __name__ == "__main__":
    unittest.main()
