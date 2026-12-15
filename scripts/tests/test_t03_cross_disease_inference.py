"""Offline unit tests for T03 cross-disease inference qualification harness."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t03_cross_disease_inference as t03


def _make_row(
    study_id: str = "S1",
    disease: str = "Kabuki",
    region_id: str = "r1",
    effect: float = 0.8,
    se: float = 0.06,
    control_pool_id: str = "pool1",
    is_pooled_parental: bool = False,
    ontology_score: float = 0.5,
) -> dict[str, object]:
    return {
        "study_id": study_id,
        "disease": disease,
        "region_id": region_id,
        "effect": effect,
        "se": se,
        "control_pool_id": control_pool_id,
        "is_pooled_parental": is_pooled_parental,
        "probe_density_bin": "high",
        "ontology_score": ontology_score,
    }


class T03CrossDiseaseInferenceTests(unittest.TestCase):
    def test_validate_disease_rows_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            t03.validate_disease_rows([])
        base = _make_row()
        bad_rows: list[dict[str, object]] = [
            {**base, "study_id": ""},
            {**base, "effect": True},
            {**base, "effect": float("inf")},
            {**base, "se": 0.0},
            {**base, "is_pooled_parental": "no"},
            {**base, "probe_density_bin": "   "},
        ]
        for row in bad_rows:
            with self.assertRaises(ValueError):
                t03.validate_disease_rows([row])
        with self.assertRaises(ValueError):
            t03.validate_disease_rows([base, dict(base)])

    def test_compare_cross_disease_guards_and_classifications(self) -> None:
        ref = [
            _make_row("R1", "Kabuki", "r_shared", 0.9, 0.05, "p1"),
            _make_row("R1", "Kabuki", "r_div", 0.9, 0.05, "p1"),
            _make_row("R1", "Kabuki", "r_unres", 0.5, 0.30, "p1"),
        ]
        cmp_ok = [
            _make_row("C1", "Sotos", "r_shared", 0.88, 0.05, "p2"),
            _make_row("C1", "Sotos", "r_div", -0.85, 0.05, "p2"),
            _make_row("C1", "Sotos", "r_unres", 0.45, 0.30, "p2"),
        ]
        res = t03.compare_cross_disease_regions(ref, cmp_ok)
        self.assertTrue(res["independent_replication_admitted"])
        by_reg = {r["region_id"]: r["classification"] for r in res["regions"]}
        self.assertEqual(by_reg["r_shared"], "shared_concordant")
        self.assertEqual(by_reg["r_div"], "disease_divergent")
        self.assertEqual(by_reg["r_unres"], "unresolved_insufficient_evidence")

        # Pooled parental blocked
        cmp_parent = [_make_row("C1", "Sotos", "r_shared", 0.88, 0.05, "p2", True)]
        res_parent = t03.compare_cross_disease_regions(ref[:1], cmp_parent)
        self.assertFalse(res_parent["independent_replication_admitted"])
        self.assertEqual(
            res_parent["independence_reason"],
            "blocked_pooled_parental_not_independent_replication",
        )

        # Shared control blocked
        cmp_shared = [_make_row("C1", "Sotos", "r_shared", 0.88, 0.05, "p1")]
        res_shared = t03.compare_cross_disease_regions(ref[:1], cmp_shared)
        self.assertFalse(res_shared["independent_replication_admitted"])
        self.assertEqual(res_shared["shared_control_pools"], ["p1"])

        with self.assertRaises(ValueError):
            t03.compare_cross_disease_regions(ref, cmp_ok, equivalence_margin=0.0)
        with self.assertRaises(ValueError):
            t03.compare_cross_disease_regions(ref, cmp_ok, min_shared_effect=-0.1)
        with self.assertRaises(ValueError):
            t03.compare_cross_disease_regions(
                ref[:1], [_make_row("C1", "Sotos", "other_reg", 0.5, 0.05, "p2")]
            )

    def test_reciprocal_dosage_all_classes(self) -> None:
        dels = [
            _make_row("D", "del", "r_mirror", 0.9, 0.05, "p1"),
            _make_row("D", "del", "r_same", 0.8, 0.05, "p1"),
            _make_row("D", "del", "r_asym", 1.2, 0.05, "p1"),
            _make_row("D", "del", "r_unres", 0.1, 0.25, "p1"),
        ]
        dups = [
            _make_row("U", "dup", "r_mirror", -0.88, 0.05, "p2"),
            _make_row("U", "dup", "r_same", 0.78, 0.05, "p2"),
            _make_row("U", "dup", "r_asym", -0.20, 0.05, "p2"),
            _make_row("U", "dup", "r_unres", -0.05, 0.25, "p2"),
        ]
        summary = t03.evaluate_reciprocal_dosage(dels, dups)
        by_reg = {r["region_id"]: r["classification"] for r in summary["regions"]}
        self.assertEqual(by_reg["r_mirror"], "reciprocal_mirror")
        self.assertEqual(by_reg["r_same"], "same_direction_concordant")
        self.assertEqual(by_reg["r_asym"], "asymmetric_dosage")
        self.assertEqual(by_reg["r_unres"], "unresolved")

        with self.assertRaises(ValueError):
            t03.evaluate_reciprocal_dosage(
                dels[:1], [_make_row("U", "dup", "no_match", -0.5, 0.05, "p2")]
            )

    def test_ontology_ablation_and_validation(self) -> None:
        ref = [_make_row("R", "Kabuki", f"r{i}", 0.5, 0.05, "p1") for i in range(4)]
        cmp_r = [_make_row("C", "Sotos", f"r{i}", 0.5, 0.05, "p2") for i in range(4)]
        with self.assertRaises(ValueError):
            t03.run_ontology_ablation(ref, cmp_r, n_folds=1)
        with self.assertRaises(ValueError):
            t03.run_ontology_ablation(ref, cmp_r, n_folds=5)
        with self.assertRaises(ValueError):
            t03._solve_linear_system([[0.0, 0.0], [0.0, 0.0]], [1.0, 1.0])

        # Constant target triggers ss_tot == 0 branch cleanly
        const_res = t03.run_ontology_ablation(ref, cmp_r, n_folds=2)
        self.assertEqual(const_res["arms"]["null_mean"]["r_squared"], 0.0)

    def test_qualification_suite_and_cli_determinism(self) -> None:
        report = t03.run_qualification_suite()
        self.assertFalse(report["promotes_t03_results"])
        self.assertFalse(report["admits_real_cohorts"])
        by_name = {s["scenario"]: s for s in report["scenarios"]}
        self.assertTrue(
            by_name["sotos_weaver_divergent_ontology_gain"]["ablation"][
                "ontology_adds_predictive_value"
            ]
        )
        self.assertFalse(
            by_name["shared_control_dependence_blocked"]["comparison"][
                "independent_replication_admitted"
            ]
        )
        self.assertIsNone(by_name["shared_control_dependence_blocked"]["ablation"])
        dosage = by_name["reciprocal_dosage_mirror"]["reciprocal_dosage"]
        assert dosage is not None
        self.assertEqual(dosage["opposite_sign_fraction"], 1.0)

        with tempfile.TemporaryDirectory() as tmp:
            out_a = Path(tmp) / "run_a"
            out_b = Path(tmp) / "run_b"
            self.assertEqual(t03.main(["--out-dir", str(out_a)]), 0)
            self.assertEqual(t03.main(["--out-dir", str(out_b)]), 0)
            for fname in ("cross-disease-qualification.json", "method-spec.json", "README.md"):
                self.assertEqual(
                    (out_a / fname).read_text(encoding="utf-8"),
                    (out_b / fname).read_text(encoding="utf-8"),
                )
            with self.assertRaises(FileExistsError):
                t03.main(["--out-dir", str(out_a)])


if __name__ == "__main__":
    unittest.main()
