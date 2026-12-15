#!/usr/bin/env python3
"""Unit tests for the offline T04.04/T04.08 SBC, PPC, and analytic gradient audit harness."""

from __future__ import annotations

import io
import json
import math
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t04_sbc_gradient_audit as audit  # noqa: E402


class TestValidationAndSpecialFunctions(unittest.TestCase):
    def test_observation_and_hyperprior_validation_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            audit.validate_observations([], [])
        with self.assertRaises(ValueError):
            audit.validate_observations([0.1, 0.2], [0.1])
        with self.assertRaises(ValueError):
            audit.validate_observations([True], [0.1])  # type: ignore[list-item]
        with self.assertRaises(ValueError):
            audit.validate_observations([math.nan], [0.1])
        with self.assertRaises(ValueError):
            audit.validate_observations([0.1], [0.0])
        with self.assertRaises(ValueError):
            audit.validate_observations([0.1], [-0.2])
        with self.assertRaises(ValueError):
            audit.validate_hyperpriors({"mu_prior_mean": 0.0})
        with self.assertRaises(ValueError):
            audit.validate_hyperpriors(
                {"mu_prior_mean": 0.0, "mu_prior_sd": 0.0, "tau_prior_sd": 0.5}
            )
        with self.assertRaises(ValueError):
            audit.log_jacobian_log_tau(60.0)
        with self.assertRaises(ValueError):
            audit.conjugate_mu_posterior(
                -0.1, [0.1], [0.2], {"mu_prior_mean": 0.0, "mu_prior_sd": 1.0, "tau_prior_sd": 0.5}
            )
        with self.assertRaises(ValueError):
            audit.sample_theta_conditional(0.0, -0.1, [0.1], [0.2], random.Random(1))

    def test_regularized_upper_gamma_and_chi2_exact_identities(self) -> None:
        self.assertEqual(audit.regularized_upper_gamma(2.5, 0.0), 1.0)
        self.assertEqual(audit.chi2_survival(0.0, 5), 1.0)
        for x in (0.2, 1.5, 4.0, 12.0, 30.0):
            # df=1: Q(1/2, x/2) == erfc(sqrt(x/2))
            self.assertAlmostEqual(
                audit.chi2_survival(x, 1), math.erfc(math.sqrt(0.5 * x)), places=12
            )
            # df=2: Q(1, x/2) == exp(-x/2)
            self.assertAlmostEqual(audit.chi2_survival(x, 2), math.exp(-0.5 * x), places=12)
            # df=4: Q(2, x/2) == (1 + x/2) * exp(-x/2)
            self.assertAlmostEqual(
                audit.chi2_survival(x, 4), (1.0 + 0.5 * x) * math.exp(-0.5 * x), places=12
            )
            # df=6: Q(3, x/2) == (1 + x/2 + x^2/8) * exp(-x/2)
            self.assertAlmostEqual(
                audit.chi2_survival(x, 6),
                (1.0 + 0.5 * x + (x * x) / 8.0) * math.exp(-0.5 * x),
                places=12,
            )
        # Extreme upper tail underflows cleanly to 0.0.
        self.assertEqual(audit.chi2_survival(2000.0, 4), 0.0)
        with self.assertRaises(ValueError):
            audit.regularized_upper_gamma(1.0, -0.5)
        with self.assertRaises(ValueError):
            audit.chi2_survival(-1.0, 3)
        with self.assertRaises(ValueError):
            audit.chi2_survival(1.0, 0)
        with self.assertRaises(ValueError):
            audit.chi2_survival(1.0, True)  # type: ignore[arg-type]

    def test_ks_uniform_statistic(self) -> None:
        n = 50
        even_grid = [(i + 0.5) / n for i in range(n)]
        d_stat, p_val = audit.ks_uniform_statistic(even_grid)
        self.assertAlmostEqual(d_stat, 0.5 / n, places=12)
        self.assertGreater(p_val, 0.99)

        skewed = [0.01 * (i + 1) / n for i in range(n)]
        d_skew, p_skew = audit.ks_uniform_statistic(skewed)
        self.assertGreater(d_skew, 0.95)
        self.assertLess(p_skew, 1e-10)

        with self.assertRaises(ValueError):
            audit.ks_uniform_statistic([])
        with self.assertRaises(ValueError):
            audit.ks_uniform_statistic([-0.01, 0.5])
        with self.assertRaises(ValueError):
            audit.ks_uniform_statistic([0.2, 1.05])


class TestLogDensityAndGradients(unittest.TestCase):
    def setUp(self) -> None:
        self.priors: audit.HyperpriorSpec = {
            "mu_prior_mean": 0.15,
            "mu_prior_sd": 0.90,
            "tau_prior_sd": 0.60,
        }
        self.effects = [0.25, -0.30, 0.45, 0.05]
        self.ses = [0.12, 0.18, 0.15, 0.10]

    def test_log_density_decomposition_and_jacobian_delta(self) -> None:
        mu = 0.2
        eta = -0.65
        theta = [0.22, -0.18, 0.40, 0.08]
        with_jac = audit.normal_normal_log_density_and_grad(
            mu, eta, theta, self.effects, self.ses, self.priors, include_jacobian=True
        )
        no_jac = audit.normal_normal_log_density_and_grad(
            mu, eta, theta, self.effects, self.ses, self.priors, include_jacobian=False
        )
        self.assertAlmostEqual(with_jac["log_jacobian"], eta, places=15)
        self.assertEqual(no_jac["log_jacobian"], 0.0)
        self.assertAlmostEqual(with_jac["log_density"] - no_jac["log_density"], eta, places=14)
        self.assertAlmostEqual(with_jac["grad_eta"] - no_jac["grad_eta"], 1.0, places=14)
        self.assertAlmostEqual(with_jac["grad_mu"], no_jac["grad_mu"], places=15)

        with self.assertRaises(ValueError):
            audit.normal_normal_log_density_and_grad(
                mu, eta, [0.1], self.effects, self.ses, self.priors
            )

    def test_analytic_gradients_match_second_and_fourth_order_fd(self) -> None:
        points = [
            [0.0, -2.0, 0.1, -0.1, 0.2, 0.0],
            [0.5, -0.4, 0.3, -0.2, 0.6, 0.1],
            [-0.8, 0.7, -0.5, -0.9, 0.2, -0.4],
        ]
        res4 = audit.verify_analytic_gradients(self.effects, self.ses, self.priors, points, order=4)
        self.assertTrue(res4["passed"])
        self.assertEqual(res4["status"], "gradient_verified")
        self.assertLess(res4["max_abs_err"], 1e-8)
        self.assertLess(res4["max_rel_err"], 1e-9)

        res2 = audit.verify_analytic_gradients(
            self.effects, self.ses, self.priors, points, order=2, step=1e-5
        )
        self.assertTrue(res2["passed"])
        self.assertLess(res2["max_abs_err"], 1e-6)

    def test_gradient_verification_fails_closed_on_mismatch_and_bad_inputs(self) -> None:
        points = [[0.2, -0.5, 0.2, -0.1, 0.4, 0.0]]

        def broken_grad(vec: list[float] | tuple[float, ...]) -> list[float]:
            return audit.normal_normal_log_density_and_grad(
                vec[0], vec[1], vec[2:], self.effects, self.ses, self.priors, include_jacobian=False
            )["grad_vector"]

        res = audit.verify_analytic_gradients(
            self.effects, self.ses, self.priors, points, candidate_grad_fn=broken_grad
        )
        self.assertFalse(res["passed"])
        self.assertEqual(res["status"], "held_gradient_mismatch")
        self.assertEqual(res["worst_parameter"], "eta")
        self.assertAlmostEqual(res["max_abs_err"], 1.0, places=8)

        with self.assertRaises(ValueError):
            audit.verify_analytic_gradients(self.effects, self.ses, self.priors, [])
        with self.assertRaises(ValueError):
            audit.verify_analytic_gradients(self.effects, self.ses, self.priors, [[0.1, 0.2]])
        with self.assertRaises(ValueError):
            audit.verify_analytic_gradients(
                self.effects,
                self.ses,
                self.priors,
                points,
                candidate_grad_fn=lambda _v: [0.0],
            )
        with self.assertRaises(ValueError):
            audit.finite_difference_gradient(lambda v: sum(v), [], step=1e-4)
        with self.assertRaises(ValueError):
            audit.finite_difference_gradient(
                lambda v: sum(v),
                [0.1],
                order=3,  # type: ignore[arg-type]
            )


class TestConjugatePosteriorSBCAndPPC(unittest.TestCase):
    def test_exact_plan_md_rational_reference(self) -> None:
        # conductor/tracks/t04-hierarchical/plan.md 9 December rational reference:
        # y=(-1/4, 1/2, 3/4, 0), SE=(1/2, 1/4, 1/2, 1/4), prior N(0, 1), tau=0
        # => posterior mean = 10/41, posterior variance = 1/41.
        ref_y = [-0.25, 0.5, 0.75, 0.0]
        ref_se = [0.5, 0.25, 0.5, 0.25]
        ref_priors = {"mu_prior_mean": 0.0, "mu_prior_sd": 1.0, "tau_prior_sd": 1.0}
        mean, var = audit.conjugate_mu_posterior(0.0, ref_y, ref_se, ref_priors)
        self.assertAlmostEqual(mean, 10.0 / 41.0, places=15)
        self.assertAlmostEqual(var, 1.0 / 41.0, places=15)

    def test_marginal_log_posterior_matches_joint_identity(self) -> None:
        # For any (mu, theta), log p(eta, y) == log p(mu, eta, theta, y) - log p(mu | eta, y) - log p(theta | mu, eta, y).
        priors = {"mu_prior_mean": 0.1, "mu_prior_sd": 0.75, "tau_prior_sd": 0.45}
        y = [0.3, -0.2, 0.5]
        se = [0.15, 0.20, 0.12]
        mu = 0.25
        eta = -0.7
        tau = math.exp(eta)
        theta = [0.28, -0.05, 0.42]

        joint = audit.normal_normal_log_density_and_grad(mu, eta, theta, y, se, priors)[
            "log_density"
        ]
        mu_mean, mu_var = audit.conjugate_mu_posterior(tau, y, se, priors)
        log_p_mu_cond = (
            -0.5 * audit.LOG_2PI - 0.5 * math.log(mu_var) - 0.5 * ((mu - mu_mean) ** 2) / mu_var
        )
        log_p_th_cond = 0.0
        for y_i, se_i, th_i in zip(y, se, theta, strict=True):
            se_sq = se_i * se_i
            tau_sq = tau * tau
            v_i = (se_sq * tau_sq) / (se_sq + tau_sq)
            m_i = (tau_sq * y_i + se_sq * mu) / (se_sq + tau_sq)
            log_p_th_cond += (
                -0.5 * audit.LOG_2PI - 0.5 * math.log(v_i) - 0.5 * ((th_i - m_i) ** 2) / v_i
            )

        marg = audit.marginal_log_posterior_eta(eta, y, se, priors)
        self.assertAlmostEqual(marg, joint - log_p_mu_cond - log_p_th_cond, places=12)

    def test_conditional_theta_sampler_moments(self) -> None:
        rng = random.Random(42)
        y = [0.6, -0.4]
        se = [0.2, 0.3]
        mu = 0.1
        tau = 0.4
        n = 4000
        samples = [audit.sample_theta_conditional(mu, tau, y, se, rng) for _ in range(n)]
        for i, (y_i, se_i) in enumerate(zip(y, se, strict=True)):
            expected_mean = (tau * tau * y_i + se_i * se_i * mu) / (se_i * se_i + tau * tau)
            expected_var = (tau * tau * se_i * se_i) / (se_i * se_i + tau * tau)
            vals = [row[i] for row in samples]
            emp_mean = sum(vals) / n
            emp_var = sum((v - emp_mean) ** 2 for v in vals) / (n - 1)
            self.assertAlmostEqual(emp_mean, expected_mean, delta=0.015)
            self.assertAlmostEqual(emp_var, expected_var, delta=0.005)

    def test_sbc_and_ppc_validation_errors(self) -> None:
        priors = {"mu_prior_mean": 0.0, "mu_prior_sd": 1.0, "tau_prior_sd": 0.5}
        with self.assertRaises(ValueError):
            audit.run_sbc([], priors)
        with self.assertRaises(ValueError):
            audit.run_sbc([0.1, 0.2], priors, n_posterior_draws=50, n_bins=7)

        draws = audit.sample_hierarchical_posterior(
            [0.1, 0.2], [0.1, 0.1], priors, n_draws=25, rng=random.Random(7)
        )
        with self.assertRaises(ValueError):
            audit.run_ppc([0.1], [0.1], draws)
        with self.assertRaises(ValueError):
            small_draws: audit.PosteriorDraws = {
                "n_draws": 5,
                "k_studies": 2,
                "mu": [0.0] * 5,
                "eta": [0.0] * 5,
                "theta": [[0.0, 0.0]] * 5,
            }
            audit.run_ppc([0.1, 0.2], [0.1, 0.1], small_draws)
        with self.assertRaises(ValueError):
            bad_draws: audit.PosteriorDraws = {
                "n_draws": 25,
                "k_studies": 2,
                "mu": [0.0] * 25,
                "eta": [0.0] * 25,
                "theta": [[0.0]] * 25,
            }
            audit.run_ppc([0.1, 0.2], [0.1, 0.1], bad_draws)
        with self.assertRaises(ValueError):
            audit.run_ppc([0.1, 0.2], [0.1, 0.1], draws, ratio_low=2.0, ratio_high=1.0)
        # Exercise exact-index branch in _quantile_linear (pos == integer).
        self.assertEqual(audit._quantile_linear([1.0, 2.0, 3.0, 4.0, 5.0], 0.5), 3.0)

    def test_homogeneous_small_se_posterior_expands_eta_grid(self) -> None:
        # Codex P2 regression case: well-measured homogeneous observations place
        # >99.97% of posterior mass below the legacy eta_low = log(tau_prior_sd) - 10.
        effects = [0.0] * 4
        ses = [1e-6] * 4
        priors: audit.HyperpriorSpec = {
            "mu_prior_mean": 0.0,
            "mu_prior_sd": 1.0,
            "tau_prior_sd": 1.0,
        }

        # High-resolution wide-grid reference integration over [-35, 5].
        ref_lo, ref_hi, ref_n = -35.0, 5.0, 4001
        ref_delta = (ref_hi - ref_lo) / float(ref_n - 1)
        ref_grid = [ref_lo + float(i) * ref_delta for i in range(ref_n)]
        ref_lws = [audit.marginal_log_posterior_eta(e, effects, ses, priors) for e in ref_grid]
        ref_max = max(ref_lws)
        ref_ws = [math.exp(lw - ref_max) for lw in ref_lws]
        ref_ws[0] *= 0.5
        ref_ws[-1] *= 0.5
        ref_tot = sum(ref_ws)

        # Verify resolved grid captures >99.9% of true posterior mass and matches median.
        y_vals, se_vals = audit.validate_observations(effects, ses)
        se_sq_vals = tuple(s * s for s in se_vals)
        eta_low, eta_high, _d, grid, raw_weights, total_weight = audit._resolve_eta_grid(
            audit.DEFAULT_GRID_SIZE,
            y_vals,
            se_sq_vals,
            priors["mu_prior_mean"],
            1.0 / (priors["mu_prior_sd"] ** 2),
            math.log(1.0 / (priors["mu_prior_sd"] ** 2)),
            priors["tau_prior_sd"] ** 2,
            math.log(priors["tau_prior_sd"]),
            True,
        )
        captured_mass = (
            sum(w for e, w in zip(ref_grid, ref_ws, strict=True) if eta_low <= e <= eta_high)
            / ref_tot
        )
        self.assertGreater(captured_mass, 0.999)
        self.assertLess(eta_low, -18.0)

        # Reference posterior median of tau = exp(eta) is ~5.78e-7.
        acc = 0.0
        ref_median_eta = ref_grid[-1]
        for e, w in zip(ref_grid, ref_ws, strict=True):
            acc += w / ref_tot
            if acc >= 0.5:
                ref_median_eta = e
                break
        ref_median_tau = math.exp(ref_median_eta)
        self.assertAlmostEqual(ref_median_tau, 5.78e-7, delta=1.0e-8)

        grid_acc = 0.0
        grid_median_eta = grid[-1]
        for e, w in zip(grid, raw_weights, strict=True):
            grid_acc += w / total_weight
            if grid_acc >= 0.5:
                grid_median_eta = e
                break
        grid_median_tau = math.exp(grid_median_eta)
        self.assertLess(abs(grid_median_tau - ref_median_tau) / ref_median_tau, 0.01)

        draws = audit.sample_hierarchical_posterior(
            effects, ses, priors, n_draws=10000, rng=random.Random(20261215)
        )
        tau_draws = sorted(math.exp(eta) for eta in draws["eta"])
        emp_median_tau = audit._quantile_linear(tau_draws, 0.5)
        self.assertLess(abs(emp_median_tau - ref_median_tau) / ref_median_tau, 0.05)
        frac_below_minus_10 = sum(1 for eta in draws["eta"] if eta < -10.0) / float(
            len(draws["eta"])
        )
        self.assertGreater(frac_below_minus_10, 0.995)

    def test_right_tail_expansion_and_fail_closed_uncaptured_tails(self) -> None:
        # Large dispersion relative to tau_prior_sd pushes posterior above log(s_tau) + 3.
        wide_effects = [-1e4, 1e4, -9e3, 1.1e4]
        wide_ses = [1.0, 1.0, 1.0, 1.0]
        wide_priors: audit.HyperpriorSpec = {
            "mu_prior_mean": 0.0,
            "mu_prior_sd": 1e4,
            "tau_prior_sd": 1.0,
        }
        draws = audit.sample_hierarchical_posterior(
            wide_effects, wide_ses, wide_priors, n_draws=500, rng=random.Random(17)
        )
        med_eta = audit._quantile_linear(sorted(draws["eta"]), 0.5)
        self.assertGreater(med_eta, 4.5)
        self.assertLess(med_eta, 5.5)

        # Uncapturable left tail beyond -MAX_ABS_ETA fails closed.
        with self.assertRaises(ValueError):
            audit.sample_hierarchical_posterior(
                [0.0] * 4,
                [1e-30] * 4,
                {"mu_prior_mean": 0.0, "mu_prior_sd": 1.0, "tau_prior_sd": 1.0},
                n_draws=20,
                rng=random.Random(1),
            )

        # Uncapturable right tail beyond +MAX_ABS_ETA fails closed.
        with self.assertRaises(ValueError):
            audit.sample_hierarchical_posterior(
                [-1e25, 1e25],
                [1.0, 1.0],
                {"mu_prior_mean": 0.0, "mu_prior_sd": 1e25, "tau_prior_sd": 1e25},
                n_draws=20,
                rng=random.Random(1),
            )

        # Non-finite marginal log-posterior across grid fails closed.
        with self.assertRaises(ValueError):
            audit.sample_hierarchical_posterior(
                [0.0] * 4,
                [1.0] * 4,
                {"mu_prior_mean": 0.0, "mu_prior_sd": 1.0, "tau_prior_sd": 1e-200},
                n_draws=20,
                rng=random.Random(1),
            )


class TestQualificationSuiteAndCLI(unittest.TestCase):
    def test_qualification_suite_determinism_and_governance_flags(self) -> None:
        rep_a = audit.run_qualification_suite(seed=audit.QUALIFICATION_SEED)
        rep_b = audit.run_qualification_suite(seed=audit.QUALIFICATION_SEED)
        self.assertEqual(rep_a, rep_b)
        self.assertTrue(rep_a["all_checks_passed"])
        self.assertFalse(rep_a["promotes_t04_results"])
        self.assertFalse(rep_a["admits_real_cohorts"])
        self.assertEqual(len(rep_a["scenarios"]), 4)

        spec = audit.build_method_spec()
        self.assertFalse(spec["promotes_t04_results"])
        self.assertFalse(spec["admits_real_cohorts"])
        self.assertEqual(spec["work_package_id"], "WP-T04-SBC-GRADIENT-01")

        readme = audit.render_readme(rep_a)
        for line_no, line in enumerate(readme.splitlines(), 1):
            self.assertLessEqual(len(line), 80, f"README line {line_no} exceeds 80 chars: {line!r}")

    def test_cli_writes_artifacts_refuses_overwrite_and_handles_failure_exit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "fresh_out"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = audit.main(["--out-dir", str(out_dir), "--seed", "20261215"])
            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["status"], "t04_sbc_gradient_qualification_complete")
            self.assertTrue(payload["all_checks_passed"])
            self.assertFalse(payload["promotes_t04_results"])
            self.assertFalse(payload["admits_real_cohorts"])

            for name in (
                "t04-sbc-gradient-qualification.json",
                "method-spec.json",
                "README.md",
            ):
                self.assertTrue((out_dir / name).is_file())

            # Refuses to overwrite existing directory.
            with self.assertRaises(FileExistsError):
                audit.main(["--out-dir", str(out_dir)])

            # Non-zero exit code when qualification suite reports failure.
            fail_dir = Path(tmp) / "fail_out"
            fake_report = json.loads(
                (out_dir / "t04-sbc-gradient-qualification.json").read_text(encoding="utf-8")
            )
            fake_report["all_checks_passed"] = False
            fail_buf = io.StringIO()
            with (
                mock.patch.object(audit, "run_qualification_suite", return_value=fake_report),
                redirect_stdout(fail_buf),
            ):
                fail_code = audit.main(["--out-dir", str(fail_dir)])
            self.assertEqual(fail_code, 1)
            fail_payload = json.loads(fail_buf.getvalue())
            self.assertEqual(fail_payload["status"], "t04_sbc_gradient_qualification_failed")


if __name__ == "__main__":
    unittest.main()
