"""Offline unit tests for scripts/t04_incremental_refit_sensitivity.py."""

from __future__ import annotations

import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t04_incremental_refit_sensitivity as t04_refit


def _row(
    study_id: str,
    region_id: str,
    effect: float,
    se: float,
    cohort_batch_id: str = "batch_1",
) -> dict[str, object]:
    return {
        "study_id": study_id,
        "region_id": region_id,
        "effect": effect,
        "se": se,
        "cohort_batch_id": cohort_batch_id,
    }


class TestT04IncrementalRefitSensitivity(unittest.TestCase):
    def test_validate_study_region_effects_guards(self) -> None:
        with self.assertRaises(ValueError):
            t04_refit.validate_study_region_effects([])

        base = _row("S1", "reg_a", 0.30, 0.10, "batch_1")
        invalid_rows: list[dict[str, object]] = [
            {**base, "study_id": ""},
            {**base, "study_id": "   "},
            {**base, "study_id": 123},
            {**base, "region_id": ""},
            {**base, "cohort_batch_id": ""},
            {**base, "effect": True},
            {**base, "effect": "0.3"},
            {**base, "effect": float("nan")},
            {**base, "effect": float("inf")},
            {**base, "effect": float("-inf")},
            {**base, "se": False},
            {**base, "se": 0.0},
            {**base, "se": -0.05},
            {**base, "se": float("nan")},
            {**base, "se": float("inf")},
        ]
        for bad in invalid_rows:
            with self.assertRaises(ValueError):
                t04_refit.validate_study_region_effects([bad])

        with self.assertRaises(ValueError):
            t04_refit.validate_study_region_effects([base, dict(base)])

        cleaned = t04_refit.validate_study_region_effects(
            [
                _row(" S1 ", " reg_a ", 1, 0.25, " batch_1 "),
                _row("S2", "reg_a", -0.5, 0.2, "batch_2"),
            ]
        )
        self.assertEqual(cleaned[0]["study_id"], "S1")
        self.assertEqual(cleaned[0]["region_id"], "reg_a")
        self.assertEqual(cleaned[0]["cohort_batch_id"], "batch_1")
        self.assertEqual(cleaned[0]["effect"], 1.0)
        self.assertEqual(len(cleaned), 2)

    def test_nonfinite_posteriors_cannot_admit_or_certify(self) -> None:
        rows = [_row(f"S{i}", "reg_overflow", 1e308, 1.0, "b1") for i in range(3)]
        for operation, run in (
            ("fit", lambda: t04_refit.fit_normal_normal_empirical_bayes(rows)),
            ("sensitivity", lambda: t04_refit.run_prior_sensitivity_and_loso(rows)),
            ("refit", lambda: t04_refit.verify_incremental_joint_refit(rows[:1], rows[1:])),
        ):
            with self.subTest(operation=operation):
                with self.assertRaisesRegex(ValueError, "Non-finite posterior arithmetic"):
                    run()

        # The prior contribution can overflow even when the pooled data mean is finite.
        with self.assertRaisesRegex(ValueError, "Non-finite posterior arithmetic"):
            t04_refit.fit_normal_normal_empirical_bayes(
                [_row("S1", "reg_prior_overflow", 0.0, 1.0, "b1")],
                prior_mean=1e308,
            )

    def test_nonfinite_refit_comparison_is_rejected(self) -> None:
        rows = [_row(f"S{i}", "reg_large", 1e308, 2.0, "b1") for i in range(2)]
        for subset in (rows[:1], rows[1:], rows):
            fit = t04_refit.fit_normal_normal_empirical_bayes(subset, tau_prior=1e154)
            self.assertTrue(math.isfinite(fit["regions"]["reg_large"]["theta_hat"]))

        # Both wave posteriors are finite, but their naive sum overflows.
        with self.assertRaisesRegex(ValueError, "Non-finite incremental refit arithmetic"):
            t04_refit.verify_incremental_joint_refit(rows[:1], rows[1:], tau_prior=1e154)

        finite_rows = [{**row, "effect": 1e100} for row in rows]
        check = t04_refit.verify_incremental_joint_refit(
            finite_rows[:1], finite_rows[1:], tau_prior=1e154
        )
        self.assertTrue(check["joint_refit_invariant"])
        self.assertFalse(check["naive_pooling_drift_detected"])

    def test_fit_normal_normal_empirical_bayes_exact_closed_form(self) -> None:
        rows = [
            _row("S1", "reg_a", 0.50, 0.25, "b1"),
            _row("S2", "reg_a", 0.25, 0.50, "b1"),
        ]
        tau = 0.50
        prior_mean = 0.10
        fit = t04_refit.fit_normal_normal_empirical_bayes(
            rows,
            tau_prior=tau,
            prior_mean=prior_mean,
        )
        reg = fit["regions"]["reg_a"]

        # Exact manual calculation:
        # w1 = 16, w2 = 4 -> data_prec = 20, weighted_sum = 8 + 1 = 9 -> mu_hat = 0.45
        # prior_prec = 4 -> post_prec = 24, post_var = 1/24
        # B_i = 4/24 = 1/6, theta_hat = (4*0.1 + 9)/24 = 9.4/24
        self.assertEqual(fit["n_regions"], 1)
        self.assertEqual(fit["n_studies_total"], 2)
        self.assertAlmostEqual(reg["mu_hat"], 0.45, places=12)
        self.assertAlmostEqual(reg["pooled_var"], 0.05, places=12)
        self.assertAlmostEqual(reg["B_i"], 1.0 / 6.0, places=12)
        self.assertAlmostEqual(reg["post_var"], 1.0 / 24.0, places=12)
        self.assertAlmostEqual(reg["theta_hat"], 9.4 / 24.0, places=12)
        expected_half = t04_refit.Z_95 * math.sqrt(1.0 / 24.0)
        self.assertAlmostEqual(reg["ci_low"], reg["theta_hat"] - expected_half, places=12)
        self.assertAlmostEqual(reg["ci_high"], reg["theta_hat"] + expected_half, places=12)

        # Study-level shared-effect posterior coherence checks:
        # S1: obs_prec=16 -> B_1 = (24 - 16) / 24 = 1/3, mu_{-1} = (0.4 + 1) / 8 = 0.175
        # S2: obs_prec=4  -> B_2 = (24 - 4)  / 24 = 5/6, mu_{-2} = (0.4 + 8) / 20 = 0.42
        self.assertEqual(len(reg["studies"]), 2)
        s1_est, s2_est = reg["studies"]
        self.assertAlmostEqual(s1_est["B_i"], 1.0 / 3.0, places=12)
        self.assertAlmostEqual(s2_est["B_i"], 5.0 / 6.0, places=12)
        for study_est, loo_center in ((s1_est, 0.175), (s2_est, 0.42)):
            self.assertAlmostEqual(study_est["theta_hat"], reg["theta_hat"], places=12)
            self.assertAlmostEqual(study_est["post_var"], reg["post_var"], places=12)
            self.assertAlmostEqual(study_est["ci_low"], reg["ci_low"], places=12)
            self.assertAlmostEqual(study_est["ci_high"], reg["ci_high"], places=12)
            self.assertAlmostEqual(
                (1.0 - study_est["B_i"]) * study_est["observed_effect"]
                + study_est["B_i"] * loo_center,
                study_est["theta_hat"],
                places=12,
            )
            self.assertAlmostEqual(
                (1.0 - study_est["B_i"]) * (study_est["observed_se"] ** 2),
                study_est["post_var"],
                places=12,
            )

        # Single-row regression check: effect=1, SE=1, tau_prior=1, prior_mean=0 -> N(0.5, 0.5)
        single_fit = t04_refit.fit_normal_normal_empirical_bayes(
            [_row("S_SINGLE", "reg_single", 1.0, 1.0, "b1")],
            tau_prior=1.0,
            prior_mean=0.0,
        )
        single_reg = single_fit["regions"]["reg_single"]
        single_study = single_reg["studies"][0]
        self.assertAlmostEqual(single_reg["theta_hat"], 0.5, places=12)
        self.assertAlmostEqual(single_reg["post_var"], 0.5, places=12)
        self.assertAlmostEqual(single_reg["B_i"], 0.5, places=12)
        self.assertAlmostEqual(single_study["theta_hat"], 0.5, places=12)
        self.assertAlmostEqual(single_study["post_var"], 0.5, places=12)
        self.assertAlmostEqual(single_study["B_i"], 0.5, places=12)
        self.assertAlmostEqual(single_study["ci_low"], single_reg["ci_low"], places=12)
        self.assertAlmostEqual(single_study["ci_high"], single_reg["ci_high"], places=12)

        # Permutation invariance and per-region prior_means override
        fit_rev = t04_refit.fit_normal_normal_empirical_bayes(
            list(reversed(rows)),
            tau_prior=tau,
            prior_means={"reg_a": prior_mean},
        )
        self.assertAlmostEqual(
            fit_rev["regions"]["reg_a"]["theta_hat"],
            reg["theta_hat"],
            places=15,
        )

        # Parameter validation guards
        with self.assertRaises(ValueError):
            t04_refit.fit_normal_normal_empirical_bayes(rows, tau_prior=0.0)
        with self.assertRaises(ValueError):
            t04_refit.fit_normal_normal_empirical_bayes(rows, tau_prior=True)
        with self.assertRaises(ValueError):
            t04_refit.fit_normal_normal_empirical_bayes(rows, prior_mean=float("nan"))
        with self.assertRaises(ValueError):
            t04_refit.fit_normal_normal_empirical_bayes(rows, prior_means={"": 0.1})
        with self.assertRaises(ValueError):
            t04_refit.fit_normal_normal_empirical_bayes(rows, prior_means={"reg_a": float("inf")})

    def test_verify_incremental_joint_refit_and_naive_drift(self) -> None:
        wave1 = [
            _row("S1", "reg_shared", 0.20, 0.18, "w1"),
            _row("S2", "reg_shared", 0.22, 0.16, "w1"),
            _row("S1", "reg_w1_only", -0.35, 0.08, "w1"),
        ]
        wave2 = [
            _row("S3", "reg_shared", 0.45, 0.04, "w2"),
            _row("S4", "reg_shared", 0.47, 0.04, "w2"),
            _row("S5", "reg_shared", 0.44, 0.05, "w2"),
            _row("S3", "reg_w2_only", 0.30, 0.09, "w2"),
        ]
        refit = t04_refit.verify_incremental_joint_refit(
            wave1,
            wave2,
            tau_prior=0.25,
            prior_mean=0.05,
        )
        self.assertEqual(refit["n_regions"], 3)
        self.assertTrue(refit["joint_refit_invariant"])
        self.assertLessEqual(refit["max_abs_diff"], 1e-12)
        self.assertLessEqual(refit["max_order_permutation_diff"], 1e-12)
        self.assertTrue(refit["naive_pooling_drift_detected"])
        self.assertTrue(refit["regions"]["reg_shared"]["naive_drift_detected"])
        self.assertFalse(refit["regions"]["reg_w1_only"]["naive_drift_detected"])
        self.assertFalse(refit["regions"]["reg_w2_only"]["naive_drift_detected"])
        self.assertEqual(refit["regions"]["reg_w1_only"]["k_wave2"], 0)
        self.assertEqual(refit["regions"]["reg_w2_only"]["k_wave1"], 0)

        # Duplicate study-region across waves must fail closed
        with self.assertRaises(ValueError):
            t04_refit.verify_incremental_joint_refit(
                [_row("S1", "reg_shared", 0.2, 0.1, "w1")],
                [_row("S1", "reg_shared", 0.3, 0.1, "w2")],
            )
        with self.assertRaises(ValueError):
            t04_refit.verify_incremental_joint_refit(wave1, wave2, tol=0.0)
        with self.assertRaises(ValueError):
            t04_refit.verify_incremental_joint_refit(wave1, wave2, naive_drift_tol=-1.0)

    def test_prior_sensitivity_sign_flip_and_stable_regions(self) -> None:
        rows = [
            # Strong consistent negative signal with opposing positive prior_mean
            _row("S1", "reg_flip", -0.18, 0.14, "b1"),
            _row("S2", "reg_flip", -0.17, 0.15, "b1"),
            _row("S3", "reg_flip", -0.19, 0.13, "b2"),
            _row("S4", "reg_flip", -0.16, 0.14, "b2"),
            # Strong consistent positive signal with neutral prior_mean
            _row("S1", "reg_stable", 0.42, 0.04, "b1"),
            _row("S2", "reg_stable", 0.43, 0.04, "b1"),
            _row("S3", "reg_stable", 0.41, 0.045, "b2"),
            _row("S4", "reg_stable", 0.42, 0.045, "b2"),
            # Single-study region cannot pass LOSO
            _row("S1", "reg_single", 0.50, 0.05, "b1"),
            # Exact zero baseline edge case
            _row("S1", "reg_zero", 0.10, 0.10, "b1"),
            _row("S2", "reg_zero", -0.10, 0.10, "b1"),
        ]
        audit = t04_refit.run_prior_sensitivity_and_loso(
            rows,
            tau_grid=(0.60, 0.05, 0.30, 0.15),
            prior_means={"reg_flip": 0.35, "reg_stable": 0.0, "reg_zero": 0.0},
            max_shift_threshold=0.15,
        )
        self.assertEqual(audit["tau_grid"], [0.05, 0.15, 0.30, 0.60])
        self.assertEqual(audit["baseline_tau"], 0.30)
        self.assertEqual(audit["n_regions"], 4)
        self.assertEqual(audit["n_admitted_stable"], 2)
        self.assertEqual(audit["n_held_unstable"], 2)

        flip_reg = audit["regions"]["reg_flip"]
        self.assertGreater(flip_reg["prior_sign_flip_count"], 0)
        self.assertEqual(flip_reg["status"], "held_prior_or_study_unstable")
        self.assertIn("prior_scale_sign_flip", flip_reg["instability_reasons"])
        self.assertIn("prior_scale_shift_exceeds_threshold", flip_reg["instability_reasons"])

        stable_reg = audit["regions"]["reg_stable"]
        self.assertEqual(stable_reg["status"], "admitted_sensitivity_stable")
        self.assertEqual(stable_reg["instability_reasons"], [])
        self.assertEqual(stable_reg["sign_flip_count"], 0)
        self.assertTrue(stable_reg["interval_exclusion_stable"])

        single_reg = audit["regions"]["reg_single"]
        self.assertFalse(single_reg["loso_evaluable"])
        self.assertEqual(single_reg["status"], "held_prior_or_study_unstable")
        self.assertIn("insufficient_studies_for_loso", single_reg["instability_reasons"])
        self.assertEqual(single_reg["most_influential_study_id"], "S1")

        zero_reg = audit["regions"]["reg_zero"]
        self.assertAlmostEqual(zero_reg["baseline_theta_hat"], 0.0, places=12)
        self.assertEqual(zero_reg["sign_flip_count"], 0)

    def test_loso_single_outlier_study_detection_and_grid_guards(self) -> None:
        rows = [
            _row("S_A", "reg_out", -0.09, 0.11, "b1"),
            _row("S_B", "reg_out", -0.10, 0.10, "b1"),
            _row("S_C", "reg_out", -0.08, 0.11, "b2"),
            _row("S_OUTLIER", "reg_out", 0.72, 0.04, "b2"),
        ]
        audit = t04_refit.run_prior_sensitivity_and_loso(
            rows,
            tau_grid=(0.05, 0.15, 0.30, 0.60),
            baseline_tau=0.25,
            max_shift_threshold=0.15,
        )
        reg = audit["regions"]["reg_out"]
        self.assertEqual(reg["most_influential_study_id"], "S_OUTLIER")
        self.assertGreaterEqual(reg["loso_sign_flip_count"], 1)
        self.assertFalse(reg["loso_interval_exclusion_stable"])
        self.assertEqual(reg["status"], "held_prior_or_study_unstable")
        self.assertIn("loso_sign_flip", reg["instability_reasons"])
        self.assertIn("loso_shift_exceeds_threshold", reg["instability_reasons"])
        self.assertIn("loso_interval_exclusion_unstable", reg["instability_reasons"])

        # Prior-only interval instability (weak signal excludes zero at diffuse tau, not tight tau)
        weak_rows = [
            _row("W1", "reg_weak", 0.19, 0.12, "b1"),
            _row("W2", "reg_weak", 0.18, 0.12, "b1"),
            _row("W3", "reg_weak", 0.17, 0.12, "b2"),
        ]
        weak_audit = t04_refit.run_prior_sensitivity_and_loso(
            weak_rows,
            tau_grid=(0.01, 0.05, 0.30, 0.60),
            baseline_tau=0.30,
        )
        weak_reg = weak_audit["regions"]["reg_weak"]
        self.assertFalse(weak_reg["prior_interval_exclusion_stable"])
        self.assertIn("prior_interval_exclusion_unstable", weak_reg["instability_reasons"])

        # tau_grid and threshold guards
        with self.assertRaises(ValueError):
            t04_refit.run_prior_sensitivity_and_loso(rows, tau_grid=(0.25,))
        with self.assertRaises(ValueError):
            t04_refit.run_prior_sensitivity_and_loso(rows, tau_grid=(0.15, 0.15))
        with self.assertRaises(ValueError):
            t04_refit.run_prior_sensitivity_and_loso(rows, tau_grid=(0.15, -0.30))
        with self.assertRaises(ValueError):
            t04_refit.run_prior_sensitivity_and_loso(rows, baseline_tau=0.0)
        with self.assertRaises(ValueError):
            t04_refit.run_prior_sensitivity_and_loso(rows, max_shift_threshold=0.0)

    def test_qualification_suite_and_cli_determinism_and_overwrite_refusal(self) -> None:
        with self.assertRaises(ValueError):
            t04_refit.run_qualification_suite(seed=True)

        report_a = t04_refit.run_qualification_suite(seed=20261215)
        report_b = t04_refit.run_qualification_suite(seed=20261215)
        self.assertEqual(report_a, report_b)
        self.assertTrue(report_a["all_checks_passed"])
        self.assertFalse(report_a["promotes_t04_results"])
        self.assertFalse(report_a["admits_real_cohorts"])
        self.assertEqual(len(report_a["scenarios"]), 4)

        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            out1 = base / "run1"
            out2 = base / "run2"

            buf1 = io.StringIO()
            with redirect_stdout(buf1):
                rc1 = t04_refit.main(["--out-dir", str(out1), "--seed", "20261215"])
            self.assertEqual(rc1, 0)
            cli_payload = json.loads(buf1.getvalue())
            self.assertEqual(cli_payload["status"], "t04_incremental_refit_qualification_complete")
            self.assertTrue(cli_payload["all_checks_passed"])
            self.assertFalse(cli_payload["promotes_t04_results"])
            self.assertFalse(cli_payload["admits_real_cohorts"])

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = t04_refit.main(["--out-dir", str(out2), "--seed", "20261215"])
            self.assertEqual(rc2, 0)

            for fname in (
                "t04-incremental-refit-sensitivity.json",
                "method-spec.json",
                "README.md",
            ):
                p1 = out1 / fname
                p2 = out2 / fname
                self.assertTrue(p1.is_file())
                self.assertEqual(p1.read_bytes(), p2.read_bytes())

            spec = json.loads((out1 / "method-spec.json").read_text(encoding="utf-8"))
            self.assertFalse(spec["promotes_t04_results"])
            self.assertFalse(spec["admits_real_cohorts"])

            # Verify overwrite refusal on existing directory and symlink
            with self.assertRaises(FileExistsError):
                t04_refit.main(["--out-dir", str(out1), "--seed", "20261215"])

            sym_path = base / "symlink_out"
            sym_path.symlink_to(base / "nonexistent_target")
            with self.assertRaises(FileExistsError):
                t04_refit.main(["--out-dir", str(sym_path), "--seed", "20261215"])

    def test_baseline_tau_outside_grid_interval_exclusion_regression(self) -> None:
        # Three studies with effect=0.15, SE=0.10: baseline_tau=0.025 contains zero while
        # tau_grid=(0.5, 1.0) excludes zero; must be held as interval-exclusion unstable.
        rows = [
            _row("S1", "reg_ext_base", 0.15, 0.10, "b1"),
            _row("S2", "reg_ext_base", 0.15, 0.10, "b1"),
            _row("S3", "reg_ext_base", 0.15, 0.10, "b2"),
        ]
        audit = t04_refit.run_prior_sensitivity_and_loso(
            rows,
            tau_grid=(0.5, 1.0),
            baseline_tau=0.025,
        )
        reg = audit["regions"]["reg_ext_base"]
        self.assertFalse(reg["baseline_excludes_zero"])
        self.assertTrue(all(pt["excludes_zero"] for pt in reg["prior_sweep"]))
        self.assertFalse(reg["prior_interval_exclusion_stable"])
        self.assertFalse(reg["interval_exclusion_stable"])
        self.assertIn("prior_interval_exclusion_unstable", reg["instability_reasons"])
        self.assertEqual(reg["status"], "held_prior_or_study_unstable")
        self.assertEqual(audit["n_admitted_stable"], 0)
        self.assertEqual(audit["n_held_unstable"], 1)

    def test_cli_returns_nonzero_on_failed_qualification_and_passes_seed_1(self) -> None:
        # Seed 1 should cleanly pass all scenarios after stabilizing Scenario 4.
        report_seed1 = t04_refit.run_qualification_suite(seed=1)
        self.assertTrue(report_seed1["all_checks_passed"])

        # When qualification fails, main() must preserve artifacts and return exit code 1.
        failing_report = dict(report_seed1)
        failing_report["all_checks_passed"] = False

        with tempfile.TemporaryDirectory() as tmpdir:
            out_fail = Path(tmpdir) / "failed_run"
            buf = io.StringIO()
            with (
                patch.object(
                    t04_refit,
                    "run_qualification_suite",
                    return_value=failing_report,
                ),
                redirect_stdout(buf),
            ):
                rc = t04_refit.main(["--out-dir", str(out_fail), "--seed", "1"])

            self.assertEqual(rc, 1)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["status"], "t04_incremental_refit_qualification_failed")
            self.assertFalse(payload["all_checks_passed"])
            for fname in (
                "t04-incremental-refit-sensitivity.json",
                "method-spec.json",
                "README.md",
            ):
                self.assertTrue((out_fail / fname).is_file())
            written = json.loads(
                (out_fail / "t04-incremental-refit-sensitivity.json").read_text(encoding="utf-8")
            )
            self.assertFalse(written["all_checks_passed"])


if __name__ == "__main__":
    unittest.main()
