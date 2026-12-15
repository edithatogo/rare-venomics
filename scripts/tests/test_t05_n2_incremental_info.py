#!/usr/bin/env python3
"""Unit tests for scripts/t05_n2_incremental_info.py (T05.05 N2 gate)."""

from __future__ import annotations

import contextlib
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = str(Path(__file__).resolve().parents[1])
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import t05_n2_incremental_info as mod  # noqa: E402


def _make_clean_arms() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Build a small valid 6-family, 3-fold, 12-subject paired OOF dataset."""
    base: list[dict[str, object]] = []
    aug: list[dict[str, object]] = []
    specs = [
        ("s01", "f1", "fold_0", 1, 0.55, 0.85),
        ("s02", "f1", "fold_0", 0, 0.45, 0.15),
        ("s03", "f2", "fold_0", 1, 0.52, 0.82),
        ("s04", "f2", "fold_0", 0, 0.48, 0.18),
        ("s05", "f3", "fold_1", 1, 0.54, 0.84),
        ("s06", "f3", "fold_1", 0, 0.46, 0.16),
        ("s07", "f4", "fold_1", 1, 0.53, 0.83),
        ("s08", "f4", "fold_1", 0, 0.47, 0.17),
        ("s09", "f5", "fold_2", 1, 0.56, 0.86),
        ("s10", "f5", "fold_2", 0, 0.44, 0.14),
        ("s11", "f6", "fold_2", 1, 0.51, 0.81),
        ("s12", "f6", "fold_2", 0, 0.49, 0.19),
    ]
    for sid, fid, fold, y, pb, pa in specs:
        base.append({"subject_id": sid, "family_id": fid, "fold_id": fold, "y_true": y, "prob": pb})
        aug.append({"subject_id": sid, "family_id": fid, "fold_id": fold, "y_true": y, "prob": pa})
    return base, aug


class TestValidationAndLeakageGuards(unittest.TestCase):
    def test_valid_alignment_and_canonical_hash(self) -> None:
        base, aug = _make_clean_arms()
        # Reverse order of augmented arm to verify canonical alignment by subject_id.
        aligned = mod.validate_and_align_oof_arms(base, list(reversed(aug)))
        self.assertEqual(aligned["n_subjects"], 12)
        self.assertEqual(aligned["n_families"], 6)
        self.assertEqual(aligned["n_folds"], 3)
        self.assertTrue(aligned["folds_disjoint_verified"])
        self.assertEqual(len(aligned["dataset_sha256"]), 64)

    def test_family_straddling_folds_raises_leakage(self) -> None:
        base, aug = _make_clean_arms()
        base[1]["fold_id"] = "fold_1"
        aug[1]["fold_id"] = "fold_1"
        with self.assertRaises(mod.FoldLeakageError):
            mod.validate_and_align_oof_arms(base, aug)

    def test_duplicate_subject_in_same_fold_raises_leakage(self) -> None:
        base, aug = _make_clean_arms()
        base.append(dict(base[0]))
        aug.append(dict(aug[0]))
        with self.assertRaises(mod.FoldLeakageError):
            mod.validate_and_align_oof_arms(base, aug)

    def test_subject_straddling_different_folds_raises_leakage(self) -> None:
        base, aug = _make_clean_arms()
        dup_b = dict(base[0])
        dup_b["fold_id"] = "fold_2"
        dup_b["family_id"] = "f_extra"
        base.append(dup_b)
        with self.assertRaises(mod.FoldLeakageError):
            mod.validate_and_align_oof_arms(base, aug)

    def test_mismatched_subjects_family_fold_and_label(self) -> None:
        base, aug = _make_clean_arms()
        with self.assertRaisesRegex(ValueError, "mismatched subject alignment"):
            mod.validate_and_align_oof_arms(base, aug[:-1])

        base2, aug2 = _make_clean_arms()
        aug2[0]["family_id"] = "f2"
        with self.assertRaisesRegex(ValueError, "mismatched family_id"):
            mod.validate_and_align_oof_arms(base2, aug2)

        base3, aug3 = _make_clean_arms()
        # Move entire family f1 in augmented arm to fold_1 so single-arm check passes,
        # triggering cross-arm fold mismatch.
        for row in aug3:
            if row["family_id"] == "f1":
                row["fold_id"] = "fold_1"
        with self.assertRaisesRegex(ValueError, "mismatched fold alignment"):
            mod.validate_and_align_oof_arms(base3, aug3)

        base4, aug4 = _make_clean_arms()
        aug4[0]["y_true"] = 0
        with self.assertRaisesRegex(ValueError, "mismatched y_true"):
            mod.validate_and_align_oof_arms(base4, aug4)

    def test_invalid_inputs_boundaries_and_schema(self) -> None:
        base, aug = _make_clean_arms()
        with self.assertRaises(ValueError):
            mod.validate_and_align_oof_arms([], aug)
        with self.assertRaises(ValueError):
            mod.validate_and_align_oof_arms("not_a_list", aug)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            mod.validate_and_align_oof_arms(["bad_row"], aug)  # type: ignore[list-item]

        # Empty string identifier
        b_empty, a_empty = _make_clean_arms()
        b_empty[0]["subject_id"] = "   "
        with self.assertRaises(ValueError):
            mod.validate_and_align_oof_arms(b_empty, a_empty)

        # Invalid binary labels
        for bad_y in (True, False, -1, 2, 0.5, "1"):
            b_y, a_y = _make_clean_arms()
            b_y[0]["y_true"] = bad_y
            with self.assertRaises(ValueError):
                mod.validate_and_align_oof_arms(b_y, a_y)

        # Invalid probabilities (boundaries, out-of-range, non-finite, bool, string)
        for bad_p in (0.0, 1.0, -0.1, 1.1, float("nan"), float("inf"), float("-inf"), True, "0.5"):
            b_p, a_p = _make_clean_arms()
            a_p[0]["prob"] = bad_p
            with self.assertRaises(ValueError):
                mod.validate_and_align_oof_arms(b_p, a_p)

        # Too few folds (< 2)
        b_one_fold, a_one_fold = _make_clean_arms()
        for row in b_one_fold:
            row["fold_id"] = "fold_0"
        with self.assertRaisesRegex(ValueError, "at least 2 disjoint grouped folds"):
            mod.validate_and_align_oof_arms(b_one_fold, a_one_fold)

        # Too few families (< 2) - impossible with 2 disjoint folds unless we trigger < 2 families
        # directly via two folds? No, 2 disjoint folds implies >= 2 families, so test _require_finite_float
        # strictly_positive directly as well.
        with self.assertRaises(ValueError):
            mod._require_finite_float(0.0, "x", strictly_positive=True)
        with self.assertRaises(ValueError):
            mod._require_finite_float(float("nan"), "x")

    def test_threshold_validation_errors(self) -> None:
        base, aug = _make_clean_arms()
        bad_cases = [
            {"alpha": 0.0},
            {"alpha": 1.5},
            {"min_calibration_slope": 1.5, "max_calibration_slope": 1.2},
            {"min_delta_log_lik": -0.01},
        ]
        for patch in bad_cases:
            th = dict(mod.default_thresholds())
            th.update(patch)
            with self.assertRaises(ValueError):
                mod.evaluate_n2_incremental_info(base, aug, thresholds=th)


class TestMetricsCalibrationAndStatisticalTests(unittest.TestCase):
    def test_log_likelihood_brier_and_ece_math(self) -> None:
        self.assertAlmostEqual(mod.binary_log_likelihood(1, 0.8), math.log(0.8), places=12)
        self.assertAlmostEqual(mod.binary_log_likelihood(0, 0.8), math.log(0.2), places=12)
        self.assertAlmostEqual(mod.binary_brier_loss(1, 0.8), 0.04, places=12)
        self.assertAlmostEqual(mod.binary_brier_loss(0, 0.2), 0.04, places=12)

        # Perfect calibration in 2 bins: (p=0.25, mean_y=0.25) and (p=0.75, mean_y=0.75)
        y_cal = [1, 0, 0, 0, 1, 1, 1, 0]
        p_cal = [0.25, 0.25, 0.25, 0.25, 0.75, 0.75, 0.75, 0.75]
        self.assertAlmostEqual(mod.compute_ece(y_cal, p_cal, n_bins=2), 0.0, places=12)

        # Constant bias of 0.25 across both bins
        y_bias = [1, 1, 0, 0, 1, 1, 1, 1]
        self.assertAlmostEqual(mod.compute_ece(y_bias, p_cal, n_bins=2), 0.25, places=12)

        with self.assertRaises(ValueError):
            mod.compute_ece(y_cal, p_cal, n_bins=1)
        with self.assertRaises(ValueError):
            mod.compute_ece([], [], n_bins=5)
        with self.assertRaises(ValueError):
            mod.compute_ece([1, 0], [0.5], n_bins=5)

    def test_logistic_recalibration_recovery_damping_and_validation(self) -> None:
        # Exact recovery on symmetric well-calibrated data
        y = [0, 0, 0, 1, 1, 1, 1, 0]
        p = [0.25, 0.25, 0.25, 0.25, 0.75, 0.75, 0.75, 0.75]
        intercept, slope, converged, iters = mod.fit_logistic_recalibration(y, p)
        self.assertTrue(converged)
        self.assertGreaterEqual(iters, 1)
        self.assertAlmostEqual(intercept, 0.0, places=4)
        self.assertAlmostEqual(slope, 1.0, places=4)

        # Overconfident predictions -> slope significantly < 1
        p_over = [0.01, 0.01, 0.01, 0.01, 0.99, 0.99, 0.99, 0.99]
        _, slope_over, conv_over, _ = mod.fit_logistic_recalibration(y, p_over)
        self.assertTrue(conv_over)
        self.assertLess(slope_over, 0.35)

        # Extreme separable-like data with tiny ridge to exercise backtracking damping
        y_ext = [0, 0, 0, 0, 1, 1, 1, 1]
        p_ext = [0.49, 0.49, 0.49, 0.49, 0.51, 0.51, 0.51, 0.51]
        _, slope_ext, conv_ext, _ = mod.fit_logistic_recalibration(
            y_ext, p_ext, ridge=1e-4, max_iter=100
        )
        self.assertTrue(conv_ext)
        self.assertGreater(slope_ext, 10.0)

        # Non-convergence with max_iter=1 on shifted data
        _, _, conv_one, iters_one = mod.fit_logistic_recalibration(y, p_over, max_iter=1)
        self.assertFalse(conv_one)
        self.assertEqual(iters_one, 1)
        w_one = mod._fit_ridge_logistic([[-1.0], [1.0]], [0, 1], max_iter=1)
        self.assertEqual(len(w_one), 2)

        # Validation errors
        with self.assertRaises(ValueError):
            mod.fit_logistic_recalibration(y, p, ridge=0.0)
        with self.assertRaises(ValueError):
            mod.fit_logistic_recalibration(y, p, max_iter=0)
        with self.assertRaises(ValueError):
            mod.fit_logistic_recalibration([], [])

    def test_exact_and_monte_carlo_sign_flip_permutation_tests(self) -> None:
        # Exact n=3: all positive [0.3, 0.2, 0.1] -> only 1 of 8 patterns >= +0.6; 2 of 8 |sum| >= 0.6
        res3 = mod.paired_sign_flip_permutation_test([0.3, 0.2, 0.1])
        self.assertEqual(res3["method"], "exact_sign_flip")
        self.assertEqual(res3["n_permutations"], 8)
        self.assertAlmostEqual(res3["observed_mean_delta"], 0.2, places=12)
        self.assertAlmostEqual(res3["p_value_one_sided_upper"], 1.0 / 8.0, places=12)
        self.assertAlmostEqual(res3["p_value_two_sided"], 2.0 / 8.0, places=12)

        # Exact at n=16 boundary
        res16 = mod.paired_sign_flip_permutation_test([0.1] * 16)
        self.assertEqual(res16["method"], "exact_sign_flip")
        self.assertEqual(res16["n_permutations"], 65536)
        self.assertAlmostEqual(res16["p_value_one_sided_upper"], 1.0 / 65536.0, places=12)

        # Monte Carlo at n=17 with Phipson-Smyth (count + 1) / (B + 1)
        deltas17 = [0.2] * 17
        res17_a = mod.paired_sign_flip_permutation_test(deltas17, n_permutations=500, seed=99)
        res17_b = mod.paired_sign_flip_permutation_test(deltas17, n_permutations=500, seed=99)
        self.assertEqual(res17_a, res17_b)
        self.assertEqual(res17_a["method"], "monte_carlo_sign_flip")
        self.assertEqual(res17_a["n_permutations"], 500)
        self.assertAlmostEqual(res17_a["p_value_one_sided_upper"], 1.0 / 501.0, places=12)

        # Negative deltas give high one-sided upper p-value in Monte Carlo
        res_neg = mod.paired_sign_flip_permutation_test([-0.2] * 17, n_permutations=500, seed=99)
        self.assertGreater(res_neg["p_value_one_sided_upper"], 0.99)
        self.assertLess(res_neg["p_value_two_sided"], 0.02)

        # Validation errors
        with self.assertRaises(ValueError):
            mod.paired_sign_flip_permutation_test([0.1])
        with self.assertRaises(ValueError):
            mod.paired_sign_flip_permutation_test([0.1, 0.2], exact_max_units=0)
        with self.assertRaises(ValueError):
            mod.paired_sign_flip_permutation_test([0.1, 0.2], n_permutations=0)
        with self.assertRaises(ValueError):
            mod.paired_sign_flip_permutation_test([0.1, float("nan")])

    def test_paired_cluster_bootstrap_ci(self) -> None:
        const_ci = mod.paired_cluster_bootstrap_ci(
            [0.05, 0.05, 0.05, 0.05], n_replicates=100, seed=7
        )
        self.assertAlmostEqual(const_ci["point_estimate"], 0.05, places=12)
        self.assertAlmostEqual(const_ci["ci95_low"], 0.05, places=12)
        self.assertAlmostEqual(const_ci["ci95_high"], 0.05, places=12)

        # Exact integer index percentile when n_replicates = 41 (0.025 * 40 = 1.0 exactly)
        ci_exact_idx = mod.paired_cluster_bootstrap_ci(
            [0.01, 0.05, 0.10, 0.15], n_replicates=41, seed=13
        )
        self.assertLessEqual(ci_exact_idx["ci95_low"], ci_exact_idx["point_estimate"])
        self.assertGreaterEqual(ci_exact_idx["ci95_high"], ci_exact_idx["point_estimate"])

        with self.assertRaises(ValueError):
            mod.paired_cluster_bootstrap_ci([0.1])
        with self.assertRaises(ValueError):
            mod.paired_cluster_bootstrap_ci([0.1, 0.2], n_replicates=10)


class TestDecisionGateScenariosAndCLI(unittest.TestCase):
    def test_four_synthetic_scenarios_and_invariants(self) -> None:
        receipt = mod.run_qualification_suite(
            seed=mod.QUALIFICATION_SEED, n_permutations=1000, n_bootstrap=1000
        )
        self.assertTrue(receipt["all_scenarios_passed"])
        self.assertTrue(receipt["all_leakage_guards_passed"])
        self.assertTrue(receipt["all_checks_passed"])
        self.assertFalse(receipt["promotes_t05_results"])
        self.assertFalse(receipt["admits_real_cohorts"])
        self.assertTrue(receipt["synthetic_only"])

        expected_map = {
            "orthogonal_true_signal": "admit_incremental_e6",
            "collinear_redundant_e6": "held_no_incremental_information",
            "pure_noise_e6": "held_no_incremental_information",
            "overconfident_miscalibrated_e6": "rejected_calibration_degradation",
        }
        for name, expected in expected_map.items():
            scen = receipt["scenarios"][name]  # type: ignore[literal-required]
            self.assertEqual(scen["observed_verdict"], expected)
            self.assertTrue(scen["check_passed"])
            ev = scen["evaluation"]
            self.assertFalse(ev["promotes_t05_results"])
            self.assertFalse(ev["admits_real_cohorts"])
            self.assertTrue(ev["synthetic_only"])

        # Verify orthogonal signal improves both LL and Brier
        orth_ev = receipt["scenarios"]["orthogonal_true_signal"]["evaluation"]
        assert orth_ev["delta_log_lik"] is not None
        assert orth_ev["delta_brier"] is not None
        self.assertGreater(orth_ev["delta_log_lik"]["overall_delta"], 0.02)
        self.assertGreater(orth_ev["delta_brier"]["overall_delta"], 0.005)

        # Verify overconfident scenario flags calibration_degraded
        over_ev = receipt["scenarios"]["overconfident_miscalibrated_e6"]["evaluation"]
        self.assertTrue(over_ev["calibration_degraded"])
        self.assertEqual(over_ev["t05_05_publication_role"], "stop_e6_calibration_failure")

    def test_individual_gate_blocking_and_calibration_reasons(self) -> None:
        base, aug = _make_clean_arms()
        # Clean strong signal admits on small 6-family exact test with relaxed alpha=0.05
        res_admit = mod.evaluate_n2_incremental_info(base, aug, n_bootstrap=200, seed=42)
        self.assertEqual(res_admit["verdict"], "admit_incremental_e6")

        # Strict thresholds trigger held_no_incremental_information across all blocking checks
        strict_th = dict(mod.default_thresholds())
        strict_th["min_delta_log_lik"] = 10.0
        strict_th["min_delta_brier"] = 10.0
        strict_th["alpha"] = 0.001
        res_held = mod.evaluate_n2_incremental_info(
            base, aug, thresholds=strict_th, n_bootstrap=200, seed=42
        )
        self.assertEqual(res_held["verdict"], "held_no_incremental_information")
        joined = " ".join(res_held["blocking_reasons"])
        self.assertIn("insufficient_delta_log_lik", joined)
        self.assertIn("insufficient_delta_brier", joined)
        self.assertIn("non_significant_log_lik_perm_p", joined)
        self.assertIn("non_significant_brier_perm_p", joined)

        # Intercept drift degradation check
        aug_shifted = [dict(r) for r in base]
        for row in aug_shifted:
            row["prob"] = 0.90 if row["y_true"] == 1 else 0.85
        res_cal = mod.evaluate_n2_incremental_info(base, aug_shifted, n_bootstrap=200, seed=42)
        self.assertEqual(res_cal["verdict"], "rejected_calibration_degradation")
        self.assertTrue(res_cal["calibration_degraded"])
        self.assertTrue(
            any("calibration_intercept_drift" in r for r in res_cal["blocking_reasons"])
        )

        # Safe wrapper catches leakage and emits invalid_leakage_or_schema
        bad_aug = [dict(r) for r in aug]
        bad_aug[0]["prob"] = 1.0
        res_bad = mod.evaluate_n2_gate_safe(base, bad_aug, thresholds=mod.default_thresholds())
        self.assertEqual(res_bad["verdict"], "invalid_leakage_or_schema")
        self.assertFalse(res_bad["leakage_and_schema_valid"])
        self.assertFalse(res_bad["promotes_t05_results"])
        self.assertFalse(res_bad["admits_real_cohorts"])
        self.assertTrue(res_bad["synthetic_only"])

    def test_cli_flags_overwrite_guard_and_check_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_json = Path(tmpdir) / "receipt.json"
            out_md = Path(tmpdir) / "README.md"

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = mod.main(
                    [
                        "--check",
                        "--output-json",
                        str(out_json),
                        "--output-md",
                        str(out_md),
                    ]
                )
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["all_checks_passed"])
            self.assertFalse(payload["promotes_t05_results"])
            self.assertFalse(payload["admits_real_cohorts"])
            self.assertTrue(payload["synthetic_only"])
            self.assertTrue(out_json.is_file())
            self.assertTrue(out_md.is_file())

            # Refuses overwrite without --force
            with self.assertRaises(FileExistsError):
                mod.main(["--output-json", str(out_json)])

            # Overwrites with --force
            buf2 = io.StringIO()
            with contextlib.redirect_stdout(buf2):
                rc_force = mod.main(["--force", "--output-json", str(out_json)])
            self.assertEqual(rc_force, 0)

            # Default stdout-only invocation (no output files)
            buf3 = io.StringIO()
            with contextlib.redirect_stdout(buf3):
                rc_plain = mod.main([])
            self.assertEqual(rc_plain, 0)

            # --check exits 1 when all_checks_passed is False
            fake_receipt = mod.run_qualification_suite(n_permutations=100, n_bootstrap=100)
            fake_receipt["all_checks_passed"] = False
            with mock.patch.object(mod, "run_qualification_suite", return_value=fake_receipt):
                buf4 = io.StringIO()
                with contextlib.redirect_stdout(buf4):
                    rc_fail = mod.main(["--check"])
                self.assertEqual(rc_fail, 1)

            # --help exits 0
            buf_help = io.StringIO()
            with contextlib.redirect_stdout(buf_help):
                with self.assertRaises(SystemExit) as cm:
                    mod.main(["--help"])
            self.assertEqual(cm.exception.code, 0)
            self.assertIn("--output-json", buf_help.getvalue())


if __name__ == "__main__":
    unittest.main()
