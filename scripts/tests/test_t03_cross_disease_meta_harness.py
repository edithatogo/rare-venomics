"""Unit tests for the T03 synthetic cross-disease meta-analysis harness."""

from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t03_cross_disease_meta_harness as t03


class T03CrossDiseaseMetaHarnessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_intersect_common_loci_exact_without_imputation(self) -> None:
        tables = [
            {
                "study_id": "S1",
                "control_group_id": "C1",
                "loci": [
                    {"probe_id": "cg02", "effect": 0.2, "se": 0.1},
                    {"probe_id": "cg01", "effect": 0.1, "se": 0.1},
                    {"probe_id": "cg04", "effect": 0.4, "se": 0.2},
                ],
            },
            {
                "study_id": "S2",
                "control_group_id": "C2",
                "loci": [
                    {"probe_id": "cg03", "effect": 0.3, "se": 0.1},
                    {"probe_id": "cg02", "effect": 0.25, "se": 0.15},
                    {"probe_id": "cg01", "effect": 0.15, "se": 0.12},
                ],
            },
            {
                "study_id": "S3",
                "control_group_id": "C3",
                "loci": [
                    {"probe_id": "cg01", "effect": 0.12, "se": 0.08},
                    {"probe_id": "cg02", "effect": 0.22, "se": 0.09},
                    {"probe_id": "cg05", "effect": -0.5, "se": 0.2},
                ],
            },
        ]
        res = t03.intersect_common_loci(tables)
        self.assertFalse(res["imputation_applied"])
        self.assertEqual(res["common_probe_ids"], ["cg01", "cg02"])
        self.assertEqual(res["common_locus_count"], 2)
        self.assertEqual(res["union_locus_count"], 5)
        self.assertEqual(res["study_ids"], ["S1", "S2", "S3"])
        self.assertEqual(res["control_group_ids"], ["C1", "C2", "C3"])

        by_study = {row["study_id"]: row for row in res["per_study"]}
        self.assertEqual(by_study["S1"]["measured_count"], 3)
        self.assertEqual(by_study["S1"]["common_count"], 2)
        self.assertEqual(by_study["S1"]["excluded_count"], 1)
        self.assertEqual(by_study["S1"]["missing_count"], 2)
        self.assertEqual(by_study["S1"]["excluded_probe_ids"], ["cg04"])
        self.assertEqual(by_study["S1"]["missing_probe_ids"], ["cg03", "cg05"])
        self.assertEqual(by_study["S2"]["excluded_probe_ids"], ["cg03"])
        self.assertEqual(by_study["S2"]["missing_probe_ids"], ["cg04", "cg05"])
        self.assertEqual(by_study["S3"]["excluded_probe_ids"], ["cg05"])
        self.assertEqual(by_study["S3"]["missing_probe_ids"], ["cg03", "cg04"])

        self.assertEqual(res["loci"]["cg01"]["effects"], [0.1, 0.15, 0.12])
        self.assertEqual(res["loci"]["cg01"]["ses"], [0.1, 0.12, 0.08])

    def test_intersect_common_loci_disjoint(self) -> None:
        res = t03.intersect_common_loci(
            [
                {
                    "study_id": "S1",
                    "control_group_id": "C1",
                    "loci": [{"probe_id": "cg01", "effect": 0.1, "se": 0.1}],
                },
                {
                    "study_id": "S2",
                    "control_group_id": "C2",
                    "loci": [{"probe_id": "cg02", "effect": 0.2, "se": 0.1}],
                },
            ]
        )
        self.assertEqual(res["common_probe_ids"], [])
        self.assertEqual(res["common_locus_count"], 0)
        self.assertEqual(res["union_locus_count"], 2)
        self.assertEqual(res["loci"], {})

    def test_intersect_common_loci_fail_closed_validation(self) -> None:
        valid_row = {"probe_id": "cg01", "effect": 0.1, "se": 0.1}
        bad_inputs = [
            [],
            "not-a-sequence",
            [123],
            [{"study_id": 123, "control_group_id": "C1", "loci": [valid_row]}],
            [{"study_id": "", "control_group_id": "C1", "loci": [valid_row]}],
            [{"study_id": " S1 ", "control_group_id": "C1", "loci": [valid_row]}],
            [
                {"study_id": "S1", "control_group_id": "C1", "loci": [valid_row]},
                {"study_id": "S1", "control_group_id": "C2", "loci": [valid_row]},
            ],
            [
                {"study_id": "S1", "control_group_id": "SHARED", "loci": [valid_row]},
                {"study_id": "S2", "control_group_id": "SHARED", "loci": [valid_row]},
            ],
            [{"study_id": "S1", "control_group_id": "C1", "loci": "bad"}],
            [{"study_id": "S1", "control_group_id": "C1", "loci": ["bad-row"]}],
            [{"study_id": "S1", "control_group_id": "C1", "loci": [valid_row, valid_row]}],
            [
                {
                    "study_id": "S1",
                    "control_group_id": "C1",
                    "loci": [{"probe_id": "cg01", "effect": True, "se": 0.1}],
                }
            ],
            [
                {
                    "study_id": "S1",
                    "control_group_id": "C1",
                    "loci": [{"probe_id": "cg01", "effect": math.nan, "se": 0.1}],
                }
            ],
            [
                {
                    "study_id": "S1",
                    "control_group_id": "C1",
                    "loci": [{"probe_id": "cg01", "effect": 0.1, "se": 0.0}],
                }
            ],
            [
                {
                    "study_id": "S1",
                    "control_group_id": "C1",
                    "loci": [{"probe_id": "cg01", "effect": 0.1, "se": 1e-200}],
                }
            ],
        ]
        for bad in bad_inputs:
            with self.assertRaises(ValueError):
                t03.intersect_common_loci(bad)  # type: ignore[arg-type]

    def test_fixed_effect_meta_analytical_and_edge_cases(self) -> None:
        # w = [4, 1, 1], sum_w = 6, est = 5/3, Q = 22/3, df = 2, I2 = 8/11
        res = t03.fixed_effect_meta([1.0, 2.0, 4.0], [0.5, 1.0, 1.0])
        expected_est = 5.0 / 3.0
        expected_se = 1.0 / math.sqrt(6.0)
        expected_z = expected_est / expected_se
        expected_p = math.erfc(abs(expected_z) / math.sqrt(2.0))
        expected_q = 22.0 / 3.0
        expected_i2 = 8.0 / 11.0
        self.assertEqual(res["k"], 3)
        self.assertEqual(res["df"], 2)
        self.assertAlmostEqual(res["estimate"], expected_est, places=12)
        self.assertAlmostEqual(res["se"], expected_se, places=12)
        self.assertAlmostEqual(res["z"], expected_z, places=12)
        self.assertAlmostEqual(res["p_value"], expected_p, places=12)
        self.assertAlmostEqual(res["q"], expected_q, places=12)
        self.assertAlmostEqual(res["i_squared"], expected_i2, places=12)

        zero_q = t03.fixed_effect_meta([1.5, 1.5, 1.5], [0.2, 0.3, 0.4])
        self.assertAlmostEqual(zero_q["q"], 0.0, places=12)
        self.assertEqual(zero_q["i_squared"], 0.0)

        single = t03.fixed_effect_meta([0.4], [0.2])
        self.assertEqual(single["k"], 1)
        self.assertEqual(single["df"], 0)
        self.assertAlmostEqual(single["estimate"], 0.4, places=12)
        self.assertAlmostEqual(single["se"], 0.2, places=12)
        self.assertEqual(single["i_squared"], 0.0)

        for eff, se in [
            ([], []),
            ([0.1], [0.1, 0.2]),
            ("abc", [0.1, 0.2, 0.3]),
            ([0.1, True], [0.1, 0.2]),
            ([0.1, math.inf], [0.1, 0.2]),
            ([0.1, 0.2], [0.1, 0.0]),
            ([0.1, 0.2], [0.1, -0.5]),
            ([0.1, 0.2], [0.1, math.nan]),
            ([0.1, 0.2], [0.1, 1e-200]),
            ([0.1, 0.2], [0.1, 1e200]),
        ]:
            with self.assertRaises(ValueError):
                t03.fixed_effect_meta(eff, se)  # type: ignore[arg-type]

    def test_random_effects_dl_and_pm(self) -> None:
        # Homogeneous: Q <= K - 1 -> exact tau^2 = 0.0
        homo_eff = [0.40, 0.41, 0.39, 0.40]
        homo_se = [0.10, 0.10, 0.10, 0.10]
        dl_homo = t03.random_effects_dl(homo_eff, homo_se)
        pm_homo = t03.random_effects_pm(homo_eff, homo_se)
        fe_homo = t03.fixed_effect_meta(homo_eff, homo_se)
        self.assertEqual(dl_homo["tau_squared"], 0.0)
        self.assertEqual(pm_homo["tau_squared"], 0.0)
        self.assertEqual(pm_homo["iterations"], 0)
        self.assertAlmostEqual(dl_homo["estimate"], fe_homo["estimate"], places=12)
        self.assertAlmostEqual(pm_homo["estimate"], fe_homo["estimate"], places=12)

        # Heterogeneous analytical check
        eff = [1.0, 2.0, 4.0]
        se = [0.5, 1.0, 1.0]
        # w = [4, 1, 1], sum_w = 6, sum_w2 = 18, C = 6 - 18/6 = 3, Q = 22/3, df = 2
        # tau2_DL = (22/3 - 2) / 3 = (16/3) / 3 = 16/9
        dl_het = t03.random_effects_dl(eff, se)
        self.assertAlmostEqual(dl_het["tau_squared"], 16.0 / 9.0, places=12)

        pm_het = t03.random_effects_pm(eff, se)
        self.assertGreater(pm_het["tau_squared"], 0.0)
        self.assertAlmostEqual(pm_het["q_at_tau2"], pm_het["df"], places=10)
        self.assertGreater(pm_het["iterations"], 0)

        # Large scale forces PM bracket doubling
        pm_large = t03.random_effects_pm([100.0, 220.0, 400.0], [1.0, 1.0, 1.0])
        self.assertGreater(pm_large["tau_squared"], 100.0)
        self.assertAlmostEqual(pm_large["q_at_tau2"], 2.0, places=9)

        # Small scale (1e-7) must preserve dimensionless Q, z, and p-value
        scale = 1e-7
        pm_small = t03.random_effects_pm([y * scale for y in eff], [s * scale for s in se])
        self.assertAlmostEqual(pm_small["q_at_tau2"], pm_het["q_at_tau2"], places=10)
        self.assertAlmostEqual(pm_small["z"], pm_het["z"], places=10)
        self.assertAlmostEqual(pm_small["p_value"], pm_het["p_value"], places=10)
        self.assertAlmostEqual(
            pm_small["tau_squared"] / (scale * scale),
            pm_het["tau_squared"],
            places=8,
        )

        with self.assertRaises(ValueError):
            t03.random_effects_pm(eff, se, tol=0.0)
        with self.assertRaises(ValueError):
            t03.random_effects_pm(eff, se, max_iter=0)
        with self.assertRaises(ValueError):
            t03.random_effects_pm(eff, se, max_iter=True)  # type: ignore[arg-type]

    def test_hksj_variance_adjustment(self) -> None:
        # Under-dispersed: q_raw < 1.0 -> truncated to 1.0
        eff = [0.5, 0.51, 0.49]
        weights = [10.0, 10.0, 10.0]
        pooled = 0.5
        under = t03.hksj_variance_adjustment(eff, weights, pooled)
        self.assertTrue(under["truncated_to_one"])
        self.assertEqual(under["q"], 1.0)
        self.assertLess(under["q_raw"], 1.0)
        self.assertAlmostEqual(under["se_hksj"], math.sqrt(1.0 / 30.0), places=12)

        # Over-dispersed: q_raw > 1.0
        eff_over = [0.0, 1.0, 2.0]
        over = t03.hksj_variance_adjustment(eff_over, [4.0, 4.0, 4.0], 1.0)
        expected_q_raw = (4.0 * 1.0 + 0.0 + 4.0 * 1.0) / 2.0
        self.assertFalse(over["truncated_to_one"])
        self.assertAlmostEqual(over["q_raw"], expected_q_raw, places=12)
        self.assertAlmostEqual(over["q"], expected_q_raw, places=12)
        self.assertAlmostEqual(over["se_hksj"], math.sqrt(expected_q_raw / 12.0), places=12)

        for bad_eff, bad_w, bad_p in [
            ([0.1], [1.0], 0.1),
            ([0.1, 0.2], [1.0], 0.15),
            ([0.1, 0.2], [1.0, 0.0], 0.15),
            ([0.1, 0.2], [1.0, 1.0], math.nan),
        ]:
            with self.assertRaises(ValueError):
                t03.hksj_variance_adjustment(bad_eff, bad_w, bad_p)

    def test_pm_rejects_iteration_exhaustion(self) -> None:
        with self.assertRaisesRegex(ValueError, "did not converge"):
            t03.random_effects_pm([1.0, 2.0, 4.0], [0.5, 1.0, 1.0], max_iter=1)
        result = t03.random_effects_pm([1.0, 2.0, 4.0], [0.5, 1.0, 1.0])
        self.assertAlmostEqual(result["q_at_tau2"], 2.0, places=10)

    def test_dl_scale_invariance_without_raw_squared_weight_underflow(self) -> None:
        reference = t03.random_effects_dl([1.0, 3.0], [1.0, 1.0])
        self.assertAlmostEqual(reference["tau_squared"], 1.0, places=12)
        for scale in (1e-100, 1e100):
            result = t03.random_effects_dl([scale, 3.0 * scale], [scale, scale])
            self.assertAlmostEqual(result["tau_squared"] / (scale * scale), 1.0, places=12)
            self.assertAlmostEqual(result["estimate"] / scale, 2.0, places=12)
            self.assertAlmostEqual(result["z"], reference["z"], places=12)
            self.assertAlmostEqual(result["p_value"], reference["p_value"], places=12)

    def test_nonfinite_arithmetic_is_rejected(self) -> None:
        for method in (t03.fixed_effect_meta, t03.random_effects_dl, t03.random_effects_pm):
            with self.subTest(method=method.__name__):
                with self.assertRaises(ValueError):
                    method([1e308, 1e308], [0.1, 0.1])
                with self.assertRaises(ValueError):
                    method([1.0, 1.0], [1e-154, 1e-154])
        with self.assertRaises(ValueError):
            t03.fixed_effect_meta([10**400], [1.0])
        with self.assertRaises(ValueError):
            t03.random_effects_pm([1e154, -1e154], [1e153, 1e153])
        for effects, weights, pooled in (
            ([1e308, 1e308], [1.0, 1.0], 0.0),
            ([1.0, 1.0], [1e308, 1e308], 1.0),
            ([1e154, 1e154], [1e100, 1e100], 0.0),
        ):
            with self.assertRaises(ValueError):
                t03.hksj_variance_adjustment(effects, weights, pooled)

    def test_sign_concordance_and_leave_one_study_out(self) -> None:
        pos = t03.sign_concordance([0.1, 0.2, 0.3])
        self.assertTrue(pos["all_same_nonzero_sign"])
        self.assertEqual(pos["majority_direction"], "positive")
        self.assertEqual(pos["direction_pattern"], "+++")

        neg = t03.sign_concordance([-0.1, -0.2, -0.3])
        self.assertTrue(neg["all_same_nonzero_sign"])
        self.assertEqual(neg["majority_direction"], "negative")

        tied = t03.sign_concordance([0.2, -0.2, 0.0])
        self.assertFalse(tied["all_same_nonzero_sign"])
        self.assertEqual(tied["majority_direction"], "tied")
        self.assertEqual(tied["n_zero"], 1)
        self.assertEqual(tied["direction_pattern"], "+-0")

        zeros = t03.sign_concordance([0.0, 0.0])
        self.assertEqual(zeros["majority_direction"], "zero")
        self.assertEqual(zeros["concordance_ratio"], 0.0)

        with self.assertRaises(ValueError):
            t03.sign_concordance([])

        # Outlier causes sign flip when omitted
        loso = t03.leave_one_study_out(
            ["S1", "S2", "S3", "S4"],
            [-0.10, -0.12, -0.08, 0.90],
            [0.20, 0.20, 0.20, 0.05],
        )
        self.assertEqual(loso["most_influential_study_fe"], "S4")
        self.assertTrue(loso["any_sign_flip_fe"])
        self.assertGreater(loso["max_abs_shift_fe"], 0.5)

        # K == 2 leaves 1 study per fold (fold HKSJ is None)
        loso2 = t03.leave_one_study_out(["S1", "S2"], [0.2, 0.4], [0.1, 0.1])
        self.assertEqual(len(loso2["folds"]), 2)
        self.assertIsNone(loso2["folds"][0]["hksj_dl"])
        self.assertIsNone(loso2["folds"][0]["hksj_pm"])

        for bad_ids, bad_eff, bad_se in [
            (["S1"], [0.1], [0.1]),
            (["S1", "S2", "S3"], [0.1, 0.2], [0.1, 0.1]),
            (["S1", "S1"], [0.1, 0.2], [0.1, 0.1]),
            (["S1", ""], [0.1, 0.2], [0.1, 0.1]),
        ]:
            with self.assertRaises(ValueError):
                t03.leave_one_study_out(bad_ids, bad_eff, bad_se)

    def test_synthetic_calibration_cli_and_determinism(self) -> None:
        out_a = self.root / "qual_a"
        out_b = self.root / "qual_b"

        buf = StringIO()
        with redirect_stdout(buf):
            rc = t03.main(["--out-dir", str(out_a)])
        self.assertEqual(rc, 0)
        summary = json.loads(buf.getvalue())
        self.assertEqual(summary["status"], t03.QUALIFICATION_LABEL)
        self.assertFalse(summary["promotes_t03_results"])

        t03.run_synthetic_calibration(out_b)
        json_a = (out_a / "meta-calibration.json").read_text(encoding="utf-8")
        json_b = (out_b / "meta-calibration.json").read_text(encoding="utf-8")
        readme_a = (out_a / "README.md").read_text(encoding="utf-8")
        readme_b = (out_b / "README.md").read_text(encoding="utf-8")
        self.assertEqual(json_a, json_b)
        self.assertEqual(readme_a, readme_b)

        payload = json.loads(json_a)
        self.assertEqual(payload["status"], t03.QUALIFICATION_LABEL)
        self.assertFalse(payload["promotes_t03_results"])
        self.assertFalse(payload["real_patient_data_used"])
        self.assertFalse(payload["imputation_applied"])
        self.assertTrue(payload["distinct_control_group_ids_enforced"])
        self.assertFalse(payload["biological_independence_established"])
        self.assertEqual(
            payload["scenarios"]["homogeneous_zero_tau2"]["random_effects_pm"]["tau_squared"],
            0.0,
        )
        het_pm = payload["scenarios"]["heterogeneous_concordant"]["random_effects_pm"]
        self.assertGreater(het_pm["tau_squared"], 0.0)
        self.assertAlmostEqual(het_pm["q_at_tau2"], het_pm["df"], places=10)

        for idx, line in enumerate(readme_a.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("|"):
                cells = stripped.split("|")[1:-1]
                for cell in cells:
                    self.assertTrue(
                        cell.startswith(" ") and cell.endswith(" "),
                        f"README table line {idx} fails MD060 spacing: {line}",
                    )
            if "http://" in line or "https://" in line:
                continue
            self.assertLessEqual(len(line), 80, f"README line {idx} exceeds 80 chars: {line}")
        self.assertTrue(readme_a.endswith("\n"))


if __name__ == "__main__":
    unittest.main()
