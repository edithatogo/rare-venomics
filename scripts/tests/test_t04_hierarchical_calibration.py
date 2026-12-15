"""Offline unit tests for T04 hierarchical regional model qualification harness."""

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
            "effect": 0.72,
            "se": 0.18,
            "n_cases": 12,
            "n_controls": 12,
            "ontology_group": "chromatin",
            "outcome_edge_excluded": True,
        },
        {
            "study_id": "S3",
            "disease": "Weaver",
            "region_id": "reg1",
            "effect": 0.85,
            "se": 0.20,
            "n_cases": 8,
            "n_controls": 10,
            "ontology_group": "chromatin",
            "outcome_edge_excluded": True,
        },
    ]


class T04HierarchicalCalibrationTests(unittest.TestCase):
    def test_validate_effect_rows_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            t04.validate_effect_rows([])

        base = _sample_rows()[0]
        bad_variants: list[dict[str, object]] = [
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
        for variant in bad_variants:
            with self.assertRaises(ValueError, msg=f"Should reject {variant!r}"):
                t04.validate_effect_rows([variant])

        with self.assertRaises(ValueError):
            t04.validate_effect_rows([base, dict(base)])

    def test_no_pooling_and_complete_pooling_singleton_and_multi(self) -> None:
        rows = _sample_rows()
        unpooled = t04.fit_no_pooling(rows)
        self.assertEqual(len(unpooled), 3)
        self.assertAlmostEqual(unpooled[0]["estimate"], 0.80)

        single = t04.fit_complete_pooling(rows[:1])
        self.assertEqual(single["df"], 0)
        self.assertIsNone(single["q_pvalue"])
        self.assertEqual(single["i_squared"], 0.0)

        pooled = t04.fit_complete_pooling(rows)
        self.assertEqual(pooled["df"], 2)
        self.assertIsNotNone(pooled["q_pvalue"])
        self.assertGreater(pooled["pooled_mean"], 0.70)
        self.assertLess(pooled["pooled_se"], 0.15)

    def test_hierarchical_dl_pm_and_edge_cases(self) -> None:
        rows = _sample_rows()
        single_dl = t04.fit_hierarchical_normal_normal(rows[:1], estimator="dl")
        self.assertEqual(single_dl["tau_squared"], 0.0)
        self.assertEqual(single_dl["studies"][0]["shrinkage_weight"], 1.0)

        single_pm = t04.fit_hierarchical_normal_normal(rows[:1], estimator="pm")
        self.assertEqual(single_pm["tau_squared"], 0.0)
        self.assertTrue(single_pm["converged"])

        # Heterogeneous case forces positive tau^2 in both DL and PM
        het_rows = [
            {**_sample_rows()[0], "effect": 1.8, "se": 0.1},
            {**_sample_rows()[1], "effect": -1.4, "se": 0.1},
            {**_sample_rows()[2], "effect": 0.2, "se": 0.1},
        ]
        dl_fit = t04.fit_hierarchical_normal_normal(het_rows, estimator="dl")
        pm_fit = t04.fit_hierarchical_normal_normal(het_rows, estimator="pm")
        self.assertGreater(dl_fit["tau_squared"], 0.5)
        self.assertGreater(pm_fit["tau_squared"], 0.5)
        self.assertTrue(pm_fit["converged"])
        for st in pm_fit["studies"]:
            self.assertGreater(st["shrinkage_weight"], 0.0)
            self.assertLess(st["shrinkage_weight"], 1.0)
            self.assertGreater(st["posterior_sd_marginal"], st["posterior_sd_conditional"])

        with self.assertRaises(ValueError):
            t04.fit_hierarchical_normal_normal(rows, estimator="bad")  # type: ignore[arg-type]

    def test_selective_pooling_groups_and_thresholds(self) -> None:
        sample = _sample_rows()
        rows = [
            {**sample[0], "study_id": "A1", "ontology_group": "g_hom", "effect": 1.0, "se": 0.15},
            {**sample[1], "study_id": "A2", "ontology_group": "g_hom", "effect": 1.05, "se": 0.15},
            {**sample[0], "study_id": "B1", "ontology_group": "g_het", "effect": 2.0, "se": 0.1},
            {**sample[1], "study_id": "B2", "ontology_group": "g_het", "effect": -2.0, "se": 0.1},
            {**sample[2], "study_id": "C1", "ontology_group": "g_one", "effect": 0.4, "se": 0.2},
        ]
        sel = t04.fit_selective_pooling(rows, i2_threshold=0.5)
        by_group = {g["ontology_group"]: g for g in sel["groups"]}
        self.assertTrue(by_group["g_hom"]["pooled"])
        self.assertFalse(by_group["g_het"]["pooled"])
        self.assertEqual(
            by_group["g_het"]["reason"],
            "heterogeneity_exceeds_threshold_fallback_unpooled",
        )
        self.assertFalse(by_group["g_one"]["pooled"])
        self.assertEqual(by_group["g_one"]["reason"], "singleton_group_no_pooling")
        self.assertEqual(len(sel["studies"]), 5)

        with self.assertRaises(ValueError):
            t04.fit_selective_pooling(rows, i2_threshold=1.5)

    def test_loso_holdout_negative_transfer_and_validation(self) -> None:
        rows = _sample_rows()
        with self.assertRaises(ValueError):
            t04.evaluate_loso_holdout(rows[:1])
        with self.assertRaises(ValueError):
            t04.evaluate_loso_holdout(rows, prior_null_sd=0.0)

        # Discordant studies with a heterogeneous same-group branch trigger negative transfer
        discordant = [
            {**rows[0], "study_id": "D1", "ontology_group": "g1", "effect": 2.5, "se": 0.1},
            {**rows[1], "study_id": "D2", "ontology_group": "g1", "effect": -2.5, "se": 0.1},
            {**rows[2], "study_id": "D3", "ontology_group": "g1", "effect": 2.4, "se": 0.1},
            {**rows[2], "study_id": "D4", "ontology_group": "g2", "effect": -0.1, "se": 0.15},
        ]
        audit = t04.evaluate_loso_holdout(discordant, i2_threshold=0.5)
        self.assertEqual(audit["k_studies"], 4)
        self.assertTrue(audit["models"]["complete_pooling"]["negative_transfer_detected"])

    def test_calibration_suite_and_cli_determinism(self) -> None:
        report = t04.run_calibration_suite()
        self.assertFalse(report["promotes_t04_results"])
        self.assertFalse(report["admits_real_cohorts"])
        self.assertEqual(len(report["regimes"]), 4)
        by_name = {r["regime"]: r for r in report["regimes"]}
        for reg in report["regimes"]:
            self.assertTrue(reg["refit_invariance"]["passed"])
        # Selective pooling should beat global hierarchical PM on discordant trap
        trap_loso = by_name["discordant_negative_transfer_trap"]["loso_holdout"]["models"]
        self.assertLess(
            trap_loso["selective_pooling"]["rmse"],
            trap_loso["hierarchical_pm"]["rmse"],
        )

        with tempfile.TemporaryDirectory() as tmp:
            out_a = Path(tmp) / "run_a"
            out_b = Path(tmp) / "run_b"
            self.assertEqual(t04.main(["--out-dir", str(out_a)]), 0)
            self.assertEqual(t04.main(["--out-dir", str(out_b)]), 0)
            for fname in ("calibration-suite.json", "method-spec.json", "README.md"):
                self.assertEqual(
                    (out_a / fname).read_text(encoding="utf-8"),
                    (out_b / fname).read_text(encoding="utf-8"),
                )
            with self.assertRaises(FileExistsError):
                t04.main(["--out-dir", str(out_a)])


if __name__ == "__main__":
    unittest.main()
