"""Offline unit tests for T03 cross-disease inference qualification harness."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t03_cross_disease_inference as t03


def _row(
    study_id: str,
    disease: str,
    region_id: str,
    effect: float,
    se: float = 0.05,
    *,
    control_pool_id: str = "pool_a",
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
    def test_validate_disease_rows_rejects_malformed(self) -> None:
        with self.assertRaises(ValueError):
            t03.validate_disease_rows([])
        base = _row("S1", "Kabuki", "r1", 0.6)
        bad_cases = [
            {**base, "study_id": ""},
            {**base, "effect": True},
            {**base, "effect": float("inf")},
            {**base, "se": 0.0},
            {**base, "is_pooled_parental": "no"},
            {**base, "probe_density_bin": "   "},
        ]
        for bad in bad_cases:
            with self.assertRaises(ValueError):
                t03.validate_disease_rows([bad])
        with self.assertRaises(ValueError):
            t03.validate_disease_rows([base, dict(base)])

    def test_compare_regions_dependence_margin_bh_unmatched_and_ambiguous(self) -> None:
        ref = [
            _row("S1", "Kabuki", "r_shared", 0.80, 0.04, control_pool_id="p1"),
            _row("S1", "Kabuki", "r_div", 0.80, 0.05, control_pool_id="p1"),
            _row("S1", "Kabuki", "r_cross", 0.80, 0.05, control_pool_id="p1"),
            _row("S1", "Kabuki", "r_missing_cmp", 0.80, 0.05, control_pool_id="p1"),
        ]
        cmp = [
            _row("S2", "Sotos", "r_shared", 0.82, 0.04, control_pool_id="p2"),
            _row("S2", "Sotos", "r_div", -0.60, 0.05, control_pool_id="p2"),
            # CI [0.081, 0.519] crosses margin 0.25 -> must remain unresolved.
            _row("S2", "Sotos", "r_cross", 1.10, 0.10, control_pool_id="p2"),
        ]
        res = t03.compare_cross_disease_regions(ref, cmp)
        self.assertTrue(res["independent_replication_admitted"])
        self.assertEqual(res["n_regions"], 4)
        self.assertEqual(res["bh_summary"]["family_size"], 4)
        self.assertEqual(res["bh_summary"]["missing_count"], 1)
        by_id = {r["region_id"]: r for r in res["regions"]}
        self.assertEqual(by_id["r_shared"]["classification"], "shared_concordant")
        self.assertEqual(by_id["r_div"]["classification"], "disease_divergent")
        self.assertEqual(by_id["r_cross"]["classification"], "unresolved_insufficient_evidence")
        self.assertEqual(by_id["r_missing_cmp"]["classification"], "held_unmatched_region")

        # Multiplicity control (BH) must prevent unsupported discoveries across 100 regions.
        ref_bh = [_row("S1", "Kabuki", "r000", 1.0, 0.06, control_pool_id="p1")]
        cmp_bh = [_row("S2", "Sotos", "r000", 1.44, 0.06, control_pool_id="p2")]
        for i in range(1, 100):
            ref_bh.append(_row("S1", "Kabuki", f"r{i:03d}", 0.8, 0.06, control_pool_id="p1"))
            cmp_bh.append(_row("S2", "Sotos", f"r{i:03d}", 0.8, 0.06, control_pool_id="p2"))
        res_bh = t03.compare_cross_disease_regions(ref_bh, cmp_bh)
        r0 = next(r for r in res_bh["regions"] if r["region_id"] == "r000")
        self.assertGreater(r0["q_bh"] or 0.0, 0.05)
        self.assertEqual(r0["classification"], "unresolved_insufficient_evidence")

        # Shared control pool must withhold inferential results completely.
        shared_res = t03.compare_cross_disease_regions(
            [_row("S1", "Sotos", "r1", 1.0, 0.01, control_pool_id="shared")],
            [_row("S2", "Weaver", "r1", 1.0, 0.01, control_pool_id="shared")],
        )
        self.assertFalse(shared_res["independent_replication_admitted"])
        self.assertEqual(shared_res["counts"]["shared_concordant"], 0)
        self.assertEqual(shared_res["counts"]["held_dependence_blocked"], 1)
        self.assertIsNone(shared_res["regions"][0]["p_difference"])
        self.assertEqual(shared_res["bh_summary"]["tested_count"], 0)

        # Pooled parental flag must also block and withhold inference.
        parent_res = t03.compare_cross_disease_regions(
            [_row("S1", "Sotos", "r1", 0.5, 0.05, control_pool_id="p1")],
            [_row("S2", "Weaver", "r1", 0.5, 0.05, control_pool_id="p2", is_pooled_parental=True)],
        )
        self.assertFalse(parent_res["independent_replication_admitted"])
        self.assertEqual(parent_res["counts"]["held_dependence_blocked"], 1)

        # Ambiguous duplicate region_id in one arm must fail closed.
        with self.assertRaises(ValueError):
            t03.compare_cross_disease_regions(
                [_row("S1", "Kabuki", "r1", 0.5), _row("S2", "Kabuki", "r1", 0.9)],
                [_row("S3", "Sotos", "r1", 0.5, control_pool_id="p2")],
            )
        with self.assertRaises(ValueError):
            t03.compare_cross_disease_regions(ref, cmp, equivalence_margin=0.0)
        with self.assertRaises(ValueError):
            t03.compare_cross_disease_regions(ref, cmp, min_shared_effect=-1.0)
        with self.assertRaises(ValueError):
            t03.compare_cross_disease_regions(ref, cmp, bh_alpha=0.0)
        with self.assertRaises(ValueError):
            t03.compare_cross_disease_regions(
                [_row("S1", "Kabuki", "r_a", 0.5)], [_row("S2", "Sotos", "r_b", 0.5)]
            )

    def test_reciprocal_dosage_all_classes_and_unmatched(self) -> None:
        dels = [
            _row("D1", "7q11_del", "r_mirror", 0.90, 0.04, control_pool_id="pd"),
            _row("D1", "7q11_del", "r_same", 0.80, 0.04, control_pool_id="pd"),
            _row("D1", "7q11_del", "r_asym", 1.20, 0.04, control_pool_id="pd"),
            _row("D1", "7q11_del", "r_unres", 0.10, 0.20, control_pool_id="pd"),
            _row("D1", "7q11_del", "r_only_del", 0.80, 0.04, control_pool_id="pd"),
        ]
        dups = [
            _row("U1", "7q11_dup", "r_mirror", -0.88, 0.04, control_pool_id="pu"),
            _row("U1", "7q11_dup", "r_same", 0.78, 0.04, control_pool_id="pu"),
            _row("U1", "7q11_dup", "r_asym", -0.10, 0.04, control_pool_id="pu"),
            _row("U1", "7q11_dup", "r_unres", -0.05, 0.20, control_pool_id="pu"),
        ]
        res = t03.evaluate_reciprocal_dosage(dels, dups)
        self.assertEqual(res["n_regions"], 5)
        self.assertEqual(res["tested_regions"], 4)
        self.assertEqual(res["bh_summary"]["family_size"], 5)
        self.assertEqual(res["counts"]["reciprocal_mirror"], 1)
        self.assertEqual(res["counts"]["same_direction_concordant"], 1)
        self.assertEqual(res["counts"]["asymmetric_dosage"], 1)
        self.assertEqual(res["counts"]["unresolved"], 1)
        self.assertEqual(res["counts"]["held_unmatched_region"], 1)

        with self.assertRaises(ValueError):
            t03.evaluate_reciprocal_dosage(dels, dups, bh_alpha=1.5)
        with self.assertRaises(ValueError):
            t03.evaluate_reciprocal_dosage(
                [_row("D1", "del", "r1", 0.5)], [_row("U1", "dup", "r2", -0.5)]
            )

    def test_reciprocal_dosage_withholds_dependent_families(self) -> None:
        cases = [
            ("shared_control", "pd", False, False),
            ("pooled_deletion", "pu", True, False),
            ("pooled_duplication", "pu", False, True),
        ]
        for name, dup_pool, del_pooled, dup_pooled in cases:
            with self.subTest(case=name):
                dels = [
                    _row(
                        "D1",
                        "del",
                        "r_shared",
                        1.0,
                        0.01,
                        control_pool_id="pd",
                        is_pooled_parental=del_pooled,
                    ),
                    _row("D1", "del", "r_only_del", 0.8, control_pool_id="pd"),
                ]
                dups = [
                    _row(
                        "U1",
                        "dup",
                        "r_shared",
                        -1.0,
                        0.01,
                        control_pool_id=dup_pool,
                        is_pooled_parental=dup_pooled,
                    ),
                    _row("U1", "dup", "r_only_dup", -0.8, control_pool_id=dup_pool),
                ]
                res = t03.evaluate_reciprocal_dosage(dels, dups)
                self.assertEqual(res["tested_regions"], 0)
                self.assertFalse(res["independent_replication_admitted"])
                self.assertEqual(res["n_regions"], 3)
                self.assertEqual(res["counts"]["held_dependence_blocked"], 3)
                self.assertEqual(sum(res["counts"].values()), 3)
                self.assertEqual(res["opposite_sign_count"], 0)
                self.assertIsNone(res["opposite_sign_fraction"])
                self.assertEqual(res["bh_summary"]["family_size"], 3)
                self.assertEqual(res["bh_summary"]["tested_count"], 0)
                self.assertEqual(res["bh_summary"]["missing_count"], 3)
                expected_parental = ["D1"] if del_pooled else ["U1"] if dup_pooled else []
                self.assertEqual(res["pooled_parental_studies"], expected_parental)
                self.assertEqual(
                    res["shared_control_pools"], ["pd"] if name == "shared_control" else []
                )
                for result in res["regions"]:
                    self.assertEqual(result["classification"], "held_dependence_blocked")
                    for field in (
                        "opposite_sign",
                        "sum_effect",
                        "sum_se",
                        "p_asymmetry",
                        "q_bh",
                        "p_mirror",
                        "q_bh_mirror",
                        "p_same_direction",
                        "q_bh_same_direction",
                    ):
                        self.assertIsNone(result[field])
                by_id = {result["region_id"]: result for result in res["regions"]}
                self.assertEqual(by_id["r_shared"]["deletion_effect"], 1.0)
                self.assertEqual(by_id["r_shared"]["duplication_effect"], -1.0)
                self.assertIsNone(by_id["r_only_del"]["duplication_effect"])
                self.assertIsNone(by_id["r_only_dup"]["deletion_effect"])

    def test_ontology_ablation_and_singular_guard(self) -> None:
        with self.assertRaises(ValueError):
            t03._solve_linear_system([[1.0, 1.0], [1.0, 1.0]], [1.0, 1.0])
        ref = [_row("S1", "A", f"r{i}", 0.1 * i, ontology_score=0.2 * i) for i in range(6)]
        ref = [
            _row("S1", "A", f"r{i}", 0.1 * i, control_pool_id="pool_a", ontology_score=0.2 * i)
            for i in range(6)
        ]
        cmp = [
            _row("S2", "B", f"r{i}", 0.1 * i, control_pool_id="pool_b", ontology_score=0.2 * i)
            for i in range(6)
        ]
        with self.assertRaisesRegex(ValueError, "n_folds must be >= 2"):
        with self.assertRaises(ValueError):
            t03.run_ontology_ablation(ref, cmp, n_folds=1)
        with self.assertRaisesRegex(ValueError, "Need at least 5 overlapping regions; got 3"):
            t03.run_ontology_ablation(ref[:3], cmp[:3], n_folds=5)

    def test_ontology_ablation_rejects_dependence_before_fitting(self) -> None:
        for side in ("reference", "comparator"):
            for dependence in ("shared_control", "pooled_parental"):
                for unmatched in (False, True):
                    with self.subTest(side=side, dependence=dependence, unmatched=unmatched):
                        ref = [_row("S1", "A", f"r{i}", 0.1 * i) for i in range(6)]
                        cmp = [
                            _row("S2", "B", f"r{i}", 0.1 * i, control_pool_id="pool_b")
                            for i in range(6)
                        ]
                        affected = ref if side == "reference" else cmp
                        row = dict(affected[0])
                        if unmatched:
                            row["region_id"] = "unmatched_region"
                            affected.append(row)
                        else:
                            affected[0] = row
                        if dependence == "shared_control":
                            row["control_pool_id"] = "pool_b" if side == "reference" else "pool_a"
                            reason = "blocked_shared_control_pool_requires_joint_design"
                        else:
                            row["is_pooled_parental"] = True
                            reason = "blocked_pooled_parental_not_independent_replication"
                        with mock.patch.object(
                            t03, "_fit_predict_ridge", wraps=t03._fit_predict_ridge
                        ) as fit:
                            with self.assertRaisesRegex(ValueError, reason):
                                t03.run_ontology_ablation(ref, cmp, n_folds=3)
                            fit.assert_not_called()
        # Direct calls with shared control pools or pooled parental studies must be blocked.
        shared_cmp = [
            _row("S2", "B", f"r{i}", 0.1 * i, control_pool_id="pool_a", ontology_score=0.2 * i)
            for i in range(6)
        ]
        with self.assertRaisesRegex(
            ValueError, "blocked_shared_control_pool_requires_joint_design"
        ):
            t03.run_ontology_ablation(ref, shared_cmp, n_folds=5)

        pooled_cmp = [
            _row(
                "S2",
                "B",
                f"r{i}",
                0.1 * i,
                control_pool_id="pool_b",
                is_pooled_parental=True,
                ontology_score=0.2 * i,
            )
            for i in range(6)
        ]
        with self.assertRaisesRegex(
            ValueError, "blocked_pooled_parental_not_independent_replication"
        ):
            t03.run_ontology_ablation(ref, pooled_cmp, n_folds=5)

        # Verify the synthetic shared-control scenario itself is rejected directly.
        scenarios = dict(
            (name, (r_rows, c_rows))
            for name, r_rows, c_rows, _ in t03._build_synthetic_scenarios(t03.CALIBRATION_SEED)
        )
        dep_ref, dep_cmp = scenarios["shared_control_dependence_blocked"]
        with self.assertRaisesRegex(
            ValueError, "blocked_shared_control_pool_requires_joint_design"
        ):
            t03.run_ontology_ablation(dep_ref, dep_cmp, n_folds=5)

    def test_qualification_suite_and_cli(self) -> None:
        report = t03.run_qualification_suite()
        self.assertFalse(report["promotes_t03_results"])
        self.assertFalse(report["admits_real_cohorts"])
        by_name = {s["scenario"]: s for s in report["scenarios"]}
        self.assertEqual(
            by_name["kabuki_sotos_shared"]["comparison"]["counts"]["shared_concordant"], 25
        )
        self.assertTrue(
            by_name["sotos_weaver_divergent_ontology_gain"]["ablation"][
                "ontology_adds_predictive_value"
            ]
        )
        self.assertEqual(
            by_name["reciprocal_dosage_mirror"]["reciprocal_dosage"]["counts"]["reciprocal_mirror"],
            25,
        )
        self.assertIsNone(by_name["shared_control_dependence_blocked"]["ablation"])
        self.assertEqual(
            by_name["shared_control_dependence_blocked"]["comparison"]["counts"][
                "held_dependence_blocked"
            ],
            25,
        )
        self.assertEqual(
            by_name["shared_control_dependence_blocked"]["comparison"]["counts"][
                "shared_concordant"
            ],
            0,
        )

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "t03_out"
            rc = t03.main(["--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            loaded = json.loads((out_dir / "cross-disease-qualification.json").read_text("utf-8"))
            self.assertEqual(loaded["input_digest_sha256"], report["input_digest_sha256"])
            self.assertTrue((out_dir / "method-spec.json").is_file())
            self.assertIn("T03 Cross-Disease", (out_dir / "README.md").read_text("utf-8"))
            with self.assertRaises(FileExistsError):
                t03.main(["--out-dir", str(out_dir)])

    def test_matched_null_arm_and_fallbacks(self) -> None:
        ref_rows: list[dict[str, object]] = [
            {
                "study_id": "R",
                "disease": "D1",
                "region_id": "reg1",
                "effect": 1.0,
                "se": 0.1,
                "control_pool_id": "P1",
                "is_pooled_parental": False,
                "probe_density_bin": "low",
                "ontology_score": 0.2,
            },
            {
                "study_id": "R",
                "disease": "D1",
                "region_id": "reg2",
                "effect": -1.0,
                "se": 0.1,
                "control_pool_id": "P1",
                "is_pooled_parental": False,
                "probe_density_bin": "low",
                "ontology_score": -0.2,
            },
            {
                "study_id": "R",
                "disease": "D1",
                "region_id": "reg3",
                "effect": 1.0,
                "se": 0.1,
                "control_pool_id": "P1",
                "is_pooled_parental": False,
                "probe_density_bin": "high",
                "ontology_score": 0.5,
            },
            {
                "study_id": "R",
                "disease": "D1",
                "region_id": "reg4",
                "effect": 1.2,
                "se": 0.1,
                "control_pool_id": "P1",
                "is_pooled_parental": False,
                "probe_density_bin": "medium",
                "ontology_score": 0.8,
            },
            {
                "study_id": "R",
                "disease": "D1",
                "region_id": "reg5",
                "effect": 1.1,
                "se": 0.1,
                "control_pool_id": "P1",
                "is_pooled_parental": False,
                "probe_density_bin": "medium",
                "ontology_score": 0.7,
            },
        ]
        cmp_rows = [
            {**row, "study_id": "C", "disease": "D2", "control_pool_id": "P2"} for row in ref_rows
        ]
        res = t03.run_ontology_ablation(ref_rows, cmp_rows, n_folds=5)
        self.assertIn("matched_null", res["arms"])
        self.assertIn("delta_rmse_combined_vs_matched_null", res)
        self.assertGreaterEqual(res["arms"]["matched_null"]["rmse"], 0.0)
        # Replicated strata where matched_null strictly beats intercept-only null_mean
        strata_ref: list[dict[str, object]] = []
        for idx in range(1, 7):
            sign = 1.0 if idx <= 3 else -1.0
            strata_ref.append(
                {
                    "study_id": "R",
                    "disease": "D1",
                    "region_id": f"sreg{idx}",
                    "effect": sign * 1.0,
                    "se": 0.1,
                    "control_pool_id": "P1",
                    "is_pooled_parental": False,
                    "probe_density_bin": "medium" if idx <= 3 else "high",
                    "ontology_score": 0.0,
                }
            )
        strata_cmp = [
            {**row, "study_id": "C", "disease": "D2", "control_pool_id": "P2"} for row in strata_ref
        ]
        res_strata = t03.run_ontology_ablation(strata_ref, strata_cmp, n_folds=3)
        self.assertLess(
            res_strata["arms"]["matched_null"]["rmse"], res_strata["arms"]["null_mean"]["rmse"]
        )

    def test_exported_concordance_adjusted_tests_and_bh_summaries(self) -> None:
        report = t03.run_qualification_suite()
        by_name = {s["scenario"]: s for s in report["scenarios"]}
        shared = by_name["kabuki_sotos_shared"]["comparison"]
        self.assertEqual(shared["bh_shared_summary"]["family_size"], 25)
        self.assertEqual(shared["bh_shared_summary"]["tested_count"], 25)
        for reg in shared["regions"]:
            self.assertEqual(reg["classification"], "shared_concordant")
            self.assertIsNotNone(reg["p_shared"])
            self.assertIsNotNone(reg["q_bh_shared"])
            self.assertLessEqual(reg["q_bh_shared"], shared["bh_alpha"])
        mirror = by_name["reciprocal_dosage_mirror"]["reciprocal_dosage"]
        self.assertIsNotNone(mirror)
        assert mirror is not None
        self.assertEqual(mirror["bh_mirror_summary"]["family_size"], 25)
        self.assertEqual(mirror["bh_mirror_summary"]["tested_count"], 25)
        self.assertEqual(mirror["bh_same_direction_summary"]["family_size"], 25)
        for reg in mirror["regions"]:
            self.assertEqual(reg["classification"], "reciprocal_mirror")
            self.assertIsNotNone(reg["p_mirror"])
            self.assertIsNotNone(reg["q_bh_mirror"])
            self.assertLessEqual(reg["q_bh_mirror"], mirror["bh_alpha"])
            self.assertIsNotNone(reg["p_same_direction"])
            self.assertIsNotNone(reg["q_bh_same_direction"])


if __name__ == "__main__":
    unittest.main()
