#!/usr/bin/env python3
"""Unit tests for the offline T04.08 derivative, Hessian, and Leapfrog HMC audit harness."""

from __future__ import annotations

import io
import json
import math
import runpy
import sys
import tempfile
import unittest
from collections.abc import Callable, Mapping, Sequence
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, cast
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t04_derivative_hmc_audit as audit  # noqa: E402

SAMPLE_PRIORS: dict[str, object] = {
    "mu_prior_mean": 0.10,
    "mu_prior_sd": 0.80,
    "tau_prior_sd": 0.50,
}
SAMPLE_Y = (0.22, -0.14, 0.35, 0.08, -0.05)
SAMPLE_SIGMAS = (0.25, 0.30, 0.28, 0.32, 0.26)


class TestHyperDualAndValidation(unittest.TestCase):
    def test_hyperdual_arithmetic_matches_closed_form_second_derivatives(self) -> None:
        # f(x, y) = exp(x * y) / (x + 2*y - 0.5) + 1.5 * x - y
        x_val = 0.7
        y_val = 0.4

        def eval_f(xh: audit.HyperDual, yh: audit.HyperDual) -> audit.HyperDual:
            num = xh.mul(yh).exp()
            den = xh.add(yh.scale(2.0)).add_const(-0.5)
            return num.mul(den.inv()).add(xh.scale(1.5)).sub(yh)

        xh_xx = audit.HyperDual(x_val, 1.0, 1.0, 0.0)
        yh_const = audit.HyperDual(y_val, 0.0, 0.0, 0.0)
        res_xx = eval_f(xh_xx, yh_const)

        xh_x = audit.HyperDual(x_val, 1.0, 0.0, 0.0)
        yh_y = audit.HyperDual(y_val, 0.0, 1.0, 0.0)
        res_xy = eval_f(xh_x, yh_y)

        # Verify against tiny centered finite differences on pure floats.
        def f_real(x: float, y: float) -> float:
            return math.exp(x * y) / (x + 2.0 * y - 0.5) + 1.5 * x - y

        h = 1e-5
        df_dx = (f_real(x_val + h, y_val) - f_real(x_val - h, y_val)) / (2.0 * h)
        df_dy = (f_real(x_val, y_val + h) - f_real(x_val, y_val - h)) / (2.0 * h)
        d2f_dx2 = (
            f_real(x_val + h, y_val) - 2.0 * f_real(x_val, y_val) + f_real(x_val - h, y_val)
        ) / (h * h)
        d2f_dxdy = (
            f_real(x_val + h, y_val + h)
            - f_real(x_val + h, y_val - h)
            - f_real(x_val - h, y_val + h)
            + f_real(x_val - h, y_val - h)
        ) / (4.0 * h * h)

        self.assertAlmostEqual(res_xx.val, f_real(x_val, y_val), places=14)
        self.assertAlmostEqual(res_xx.e1, df_dx, places=8)
        self.assertAlmostEqual(res_xy.e2, df_dy, places=8)
        self.assertAlmostEqual(res_xx.e12, d2f_dx2, places=5)
        self.assertAlmostEqual(res_xy.e12, d2f_dxdy, places=5)

        with self.assertRaises(ZeroDivisionError):
            audit.HyperDual(0.0, 1.0, 0.0, 0.0).inv()

    def test_validation_guards_fail_closed(self) -> None:
        self.assertEqual(audit.validate_parameterization("centered"), "centered")
        self.assertEqual(audit.validate_parameterization("non_centered"), "non_centered")
        with self.assertRaises(ValueError):
            audit.validate_parameterization("invalid")

        with self.assertRaises(ValueError):
            audit.validate_observations([], [])
        with self.assertRaises(ValueError):
            audit.validate_observations([0.1, 0.2], [0.1])
        with self.assertRaises(ValueError):
            audit.validate_observations(cast(Any, [True]), [0.1])
        with self.assertRaises(ValueError):
            audit.validate_observations(cast(Any, ["0.1"]), [0.1])
        with self.assertRaises(ValueError):
            audit.validate_observations([math.nan], [0.1])
        with self.assertRaises(ValueError):
            audit.validate_observations([math.inf], [0.1])
        with self.assertRaises(ValueError):
            audit.validate_observations([0.1], [0.0])
        with self.assertRaises(ValueError):
            audit.validate_observations([0.1], [-0.2])

        with self.assertRaises(ValueError):
            audit.validate_hyperpriors({"mu_prior_mean": 0.0})
        with self.assertRaises(ValueError):
            audit.validate_hyperpriors(
                {"mu_prior_mean": math.nan, "mu_prior_sd": 1.0, "tau_prior_sd": 1.0}
            )
        with self.assertRaises(ValueError):
            audit.validate_hyperpriors(
                {"mu_prior_mean": 0.0, "mu_prior_sd": 0.0, "tau_prior_sd": 1.0}
            )
        with self.assertRaises(ValueError):
            audit.validate_hyperpriors(
                {"mu_prior_mean": 0.0, "mu_prior_sd": 1.0, "tau_prior_sd": -1.0}
            )

        with self.assertRaises(ValueError):
            audit.validate_state_vector([0.0, 0.0, 0.0], cast(Any, True))
        with self.assertRaises(ValueError):
            audit.validate_state_vector([0.0, 0.0, 0.0], 0)
        with self.assertRaises(ValueError):
            audit.validate_state_vector([0.0, 0.0], 1)
        with self.assertRaises(ValueError):
            audit.validate_state_vector([0.0, audit.MAX_ABS_ETA + 1.0, 0.0], 1)

        with self.assertRaises(ValueError):
            audit.centered_to_non_centered([0.0, 0.0])
        with self.assertRaises(ValueError):
            audit.non_centered_to_centered([0.0, 0.0])

    def test_parameterization_transforms_invert_exactly(self) -> None:
        q_nc = [0.35, -0.65, 0.4, -1.2, 0.85, -0.1, 0.55]
        q_c = audit.non_centered_to_centered(q_nc)
        q_nc_roundtrip = audit.centered_to_non_centered(q_c)
        for orig, recovered in zip(q_nc, q_nc_roundtrip, strict=True):
            self.assertAlmostEqual(orig, recovered, places=13)


class TestDerivativesHessianAndJacobian(unittest.TestCase):
    def test_analytic_hyperdual_and_fd_parity_both_parameterizations(self) -> None:
        nc_pts = [
            [0.15, -0.70, 0.30, -0.50, 0.90, -0.20, 0.15],
            [-0.45, 0.35, -0.25, 0.60, -0.40, 0.10, 0.80],
        ]
        c_pts = [audit.non_centered_to_centered(pt) for pt in nc_pts]

        jac = audit.audit_jacobian_equivalence(SAMPLE_Y, SAMPLE_SIGMAS, SAMPLE_PRIORS, nc_pts)
        self.assertTrue(jac["passed"])
        self.assertLess(jac["max_abs_err"], 1e-12)
        self.assertEqual(jac["n_points"], 2)

        for param, pts in (("centered", c_pts), ("non_centered", nc_pts)):
            report = audit.audit_derivatives(param, SAMPLE_Y, SAMPLE_SIGMAS, SAMPLE_PRIORS, pts)
            self.assertTrue(report["passed"])
            self.assertLess(report["ad_grad_max_abs_err"], 1e-12)
            self.assertLess(report["ad_hessian_max_abs_err"], 1e-12)
            self.assertLess(report["fd_grad_max_abs_err"], 1e-7)
            self.assertLess(report["fd_hessian_max_abs_err"], 1e-4)

            ana = audit.analytic_log_density_grad_hess(
                param, pts[0], SAMPLE_Y, SAMPLE_SIGMAS, SAMPLE_PRIORS
            )
            hd = audit.hyperdual_log_density_grad_hess(
                param, pts[0], SAMPLE_Y, SAMPLE_SIGMAS, SAMPLE_PRIORS
            )
            self.assertAlmostEqual(ana["log_density"], hd["log_density"], places=13)
            self.assertAlmostEqual(ana["log_jacobian"], pts[0][1], places=15)
            dim = len(pts[0])
            for i in range(dim):
                for j in range(dim):
                    self.assertAlmostEqual(ana["hessian"][i][j], ana["hessian"][j][i], places=15)
                    self.assertAlmostEqual(hd["hessian"][i][j], hd["hessian"][j][i], places=15)

    def test_derivative_and_jacobian_edge_cases(self) -> None:
        with self.assertRaises(ValueError):
            audit.finite_difference_gradient(lambda v: sum(v), [])
        with self.assertRaises(ValueError):
            audit.finite_difference_hessian(lambda v: sum(v), [])
        with self.assertRaises(ValueError):
            audit.audit_jacobian_equivalence(SAMPLE_Y, SAMPLE_SIGMAS, SAMPLE_PRIORS, [])
        with self.assertRaises(ValueError):
            audit.audit_derivatives("centered", SAMPLE_Y, SAMPLE_SIGMAS, SAMPLE_PRIORS, [])

        # Unrealistically tight FD tolerance must fail closed.
        nc_pt = [[0.15, -0.70, 0.30, -0.50, 0.90, -0.20, 0.15]]
        strict_fail = audit.audit_derivatives(
            "non_centered",
            SAMPLE_Y,
            SAMPLE_SIGMAS,
            SAMPLE_PRIORS,
            nc_pt,
            fd_hess_tol=1e-15,
        )
        self.assertFalse(strict_fail["passed"])


class TestSymplecticLeapfrogAndScaling(unittest.TestCase):
    def test_leapfrog_validation_divergence_and_overflow(self) -> None:
        def simple_vg(vec: object) -> tuple[float, list[float]]:
            vals = cast(list[float], vec)
            return -0.5 * sum(x * x for x in vals), [-x for x in vals]

        with self.assertRaises(ValueError):
            audit.leapfrog_integrate([0.0, 0.0], [0.0, 0.0], simple_vg, eps=0.1, n_steps=1)
        with self.assertRaises(ValueError):
            audit.leapfrog_integrate([0.0, 0.0, 0.0], [0.0, 0.0], simple_vg, eps=0.1, n_steps=1)
        with self.assertRaises(ValueError):
            audit.leapfrog_integrate(
                [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], simple_vg, eps=0.0, n_steps=1
            )
        with self.assertRaises(ValueError):
            audit.leapfrog_integrate(
                [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], simple_vg, eps=0.1, n_steps=0
            )

        # Huge momentum forces |eta| > MAX_ABS_ETA overflow abort.
        ovf = audit.leapfrog_integrate(
            [0.0, 0.0, 0.0],
            [0.0, 1000.0, 0.0],
            simple_vg,
            eps=1.0,
            n_steps=2,
        )
        self.assertTrue(ovf["overflowed"])
        self.assertTrue(ovf["divergent"])
        self.assertEqual(ovf["abs_delta_h"], audit.OVERFLOW_ENERGY_CAP)

        # Finite but divergent step when threshold is tiny.
        div_fin = audit.leapfrog_integrate(
            [1.0, 0.2, -0.5],
            [0.5, -0.3, 0.4],
            simple_vg,
            eps=0.5,
            n_steps=5,
            divergence_threshold=1e-9,
        )
        self.assertFalse(div_fin["overflowed"])
        self.assertTrue(div_fin["divergent"])

    def test_reversibility_and_second_order_energy_scaling(self) -> None:
        nc_states = [
            [0.15, -0.35, 0.30, -0.40, 0.60, -0.20, 0.10],
            [-0.20, 0.05, -0.35, 0.25, -0.10, 0.40, -0.20],
        ]
        c_states = [audit.non_centered_to_centered(st) for st in nc_states]

        for param, states in (("centered", c_states), ("non_centered", nc_states)):
            rev = audit.audit_leapfrog_reversibility(
                param,
                SAMPLE_Y,
                SAMPLE_SIGMAS,
                SAMPLE_PRIORS,
                states,
                eps=0.02,
                n_steps=15,
                seed=1234,
            )
            self.assertTrue(rev["passed"])
            self.assertLess(rev["reversibility_max_err"], 1e-11)

            scale = audit.audit_energy_scaling(
                param,
                SAMPLE_Y,
                SAMPLE_SIGMAS,
                SAMPLE_PRIORS,
                states,
                total_time=0.40,
                step_sizes=(0.04, 0.02, 0.01, 0.005),
                seed=1234,
            )
            self.assertTrue(scale["passed"])
            self.assertGreaterEqual(scale["fitted_order"], 1.85)
            self.assertLessEqual(scale["fitted_order"], 2.15)
            self.assertGreaterEqual(scale["asymptotic_order"], 1.85)
            self.assertLessEqual(scale["asymptotic_order"], 2.15)

        with self.assertRaises(ValueError):
            audit.audit_leapfrog_reversibility(
                "centered", SAMPLE_Y, SAMPLE_SIGMAS, SAMPLE_PRIORS, [], eps=0.01, n_steps=5
            )
        with self.assertRaises(ValueError):
            audit.audit_energy_scaling(
                "centered",
                SAMPLE_Y,
                SAMPLE_SIGMAS,
                SAMPLE_PRIORS,
                c_states,
                total_time=0.40,
                step_sizes=(0.04, 0.02, 0.01),
                order_low=2.2,
                order_high=2.0,
            )
        with self.assertRaises(ValueError):
            audit.audit_energy_scaling(
                "centered",
                SAMPLE_Y,
                SAMPLE_SIGMAS,
                SAMPLE_PRIORS,
                [],
                total_time=0.40,
                step_sizes=(0.04, 0.02, 0.01),
            )
        with self.assertRaises(ValueError):
            audit.audit_energy_scaling(
                "centered",
                SAMPLE_Y,
                SAMPLE_SIGMAS,
                SAMPLE_PRIORS,
                c_states,
                total_time=0.40,
                step_sizes=(0.04, 0.02),
            )
        with self.assertRaises(ValueError):
            audit.audit_energy_scaling(
                "centered",
                SAMPLE_Y,
                SAMPLE_SIGMAS,
                SAMPLE_PRIORS,
                c_states,
                total_time=0.40,
                step_sizes=(0.02, 0.04, 0.01),
            )
        with self.assertRaises(ValueError):
            audit.audit_energy_scaling(
                "centered",
                SAMPLE_Y,
                SAMPLE_SIGMAS,
                SAMPLE_PRIORS,
                c_states,
                total_time=0.33,
                step_sizes=(0.10, 0.05, 0.025),
            )


class TestFunnelRegimesAndSuite(unittest.TestCase):
    def test_select_funnel_winner_all_branches(self) -> None:
        base_cp: audit.RegimeParameterizationDiagnostics = {
            "parameterization": "centered",
            "eps": 0.1,
            "n_steps": 5,
            "n_trajectories": 10,
            "divergence_threshold": 10.0,
            "acceptance_rate": 0.80,
            "divergence_count": 3,
            "overflow_count": 0,
            "max_abs_delta_h": 12.0,
            "max_finite_abs_delta_h": 12.0,
            "min_eta_reached": -1.0,
            "reversibility_max_err": 1e-14,
            "grad_max_abs_err": 1e-10,
            "hessian_max_abs_err": 1e-6,
            "derivative_audit_passed": True,
        }
        base_ncp: audit.RegimeParameterizationDiagnostics = {
            **base_cp,
            "parameterization": "non_centered",
            "divergence_count": 0,
            "acceptance_rate": 0.95,
        }
        self.assertEqual(audit.select_funnel_winner(base_cp, base_ncp), "non_centered")

        cp_better_div = {**base_cp, "divergence_count": 0}
        ncp_worse_div = {**base_ncp, "divergence_count": 5}
        self.assertEqual(audit.select_funnel_winner(cp_better_div, ncp_worse_div), "centered")

        ncp_tie_higher_acc = {**base_ncp, "divergence_count": 0, "acceptance_rate": 0.96}
        cp_tie_lower_acc = {**base_cp, "divergence_count": 0, "acceptance_rate": 0.85}
        self.assertEqual(
            audit.select_funnel_winner(cp_tie_lower_acc, ncp_tie_higher_acc), "non_centered"
        )

        cp_tie_higher_acc = {**base_cp, "divergence_count": 0, "acceptance_rate": 0.96}
        ncp_tie_lower_acc = {**base_ncp, "divergence_count": 0, "acceptance_rate": 0.85}
        self.assertEqual(
            audit.select_funnel_winner(cp_tie_higher_acc, ncp_tie_lower_acc), "centered"
        )

    def test_qualification_suite_determinism_and_funnel_contrast(self) -> None:
        rep_a = audit.run_qualification_suite(seed=audit.QUALIFICATION_SEED)
        rep_b = audit.run_qualification_suite(seed=audit.QUALIFICATION_SEED)
        self.assertEqual(json.dumps(rep_a, sort_keys=True), json.dumps(rep_b, sort_keys=True))

        self.assertTrue(rep_a["all_checks_passed"])
        self.assertFalse(rep_a["promotes_t04_results"])
        self.assertFalse(rep_a["admits_real_cohorts"])
        self.assertEqual(rep_a["work_package_id"], "WP-T04-DERIVATIVE-HMC-AUDIT-01")
        self.assertEqual(rep_a["track"], "T04.08")

        regimes = {r["regime"]: r for r in rep_a["funnel_regimes"]}
        low = regimes["low_information_neals_funnel"]
        high = regimes["high_information_data_dominated"]

        self.assertTrue(low["passed"])
        self.assertEqual(low["observed_winner"], "non_centered")
        self.assertEqual(low["non_centered"]["divergence_count"], 0)
        self.assertGreater(low["centered"]["divergence_count"], 0)
        self.assertGreater(
            low["non_centered"]["acceptance_rate"], low["centered"]["acceptance_rate"]
        )

        self.assertTrue(high["passed"])
        self.assertEqual(high["observed_winner"], "centered")
        self.assertEqual(high["centered"]["divergence_count"], 0)
        self.assertGreater(high["non_centered"]["divergence_count"], 0)
        self.assertGreater(
            high["centered"]["acceptance_rate"], high["non_centered"]["acceptance_rate"]
        )
        self.assertTrue(low["centered"]["derivative_audit_passed"])
        self.assertTrue(low["non_centered"]["derivative_audit_passed"])
        self.assertTrue(high["centered"]["derivative_audit_passed"])
        self.assertTrue(high["non_centered"]["derivative_audit_passed"])

    def test_funnel_derivative_fault_injection_fails_qualification_and_cli_check(self) -> None:
        real_audit_derivatives = audit.audit_derivatives

        def _make_fault_audit(
            fail_slot: int,
        ) -> tuple[
            Callable[
                [
                    audit.Parameterization,
                    Sequence[float],
                    Sequence[float],
                    Mapping[str, object],
                    Sequence[Sequence[float]],
                ],
                audit.DerivativeAuditReport,
            ],
            list[int],
        ]:
            seen = [0]

            def _wrapped(
                parameterization: audit.Parameterization,
                effects: Sequence[float],
                sigmas: Sequence[float],
                hyperpriors: Mapping[str, object],
                test_points: Sequence[Sequence[float]],
            ) -> audit.DerivativeAuditReport:
                result = real_audit_derivatives(
                    parameterization,
                    effects,
                    sigmas,
                    hyperpriors,
                    test_points,
                )
                if len(test_points) == 1:
                    is_target = seen[0] == fail_slot
                    seen[0] += 1
                    if is_target:
                        return {**result, "passed": False}
                return result

            return _wrapped, seen

        cases: list[tuple[int, str, audit.Parameterization, str]] = [
            (0, "low_information_neals_funnel", "centered", "high_information_data_dominated"),
            (1, "low_information_neals_funnel", "non_centered", "high_information_data_dominated"),
            (2, "high_information_data_dominated", "centered", "low_information_neals_funnel"),
            (3, "high_information_data_dominated", "non_centered", "low_information_neals_funnel"),
        ]

        for target_slot, target_regime, target_param, other_regime in cases:
            wrapped, seen = _make_fault_audit(target_slot)
            with self.subTest(regime=target_regime, parameterization=target_param):
                with mock.patch.object(audit, "audit_derivatives", side_effect=wrapped):
                    report = audit.run_qualification_suite(seed=audit.QUALIFICATION_SEED)

                self.assertEqual(seen[0], 4)
                self.assertTrue(report["derivative_audits"]["centered"]["passed"])
                self.assertTrue(report["derivative_audits"]["non_centered"]["passed"])
                self.assertFalse(report["all_checks_passed"])

                regimes = {r["regime"]: r for r in report["funnel_regimes"]}
                failing_reg = regimes[target_regime]
                other_param: audit.Parameterization = (
                    "non_centered" if target_param == "centered" else "centered"
                )
                self.assertFalse(failing_reg[target_param]["derivative_audit_passed"])
                self.assertTrue(failing_reg[other_param]["derivative_audit_passed"])
                self.assertFalse(failing_reg["passed"])
                self.assertTrue(regimes[other_regime]["passed"])

        # Fault-injected funnel derivative failure must also fail CLI --check with exit code 1.
        cli_wrapped, cli_seen = _make_fault_audit(0)
        cli_buf = io.StringIO()
        with (
            mock.patch.object(audit, "audit_derivatives", side_effect=cli_wrapped),
            redirect_stdout(cli_buf),
        ):
            rc = audit.main(["--check"])
        self.assertEqual(cli_seen[0], 4)
        self.assertEqual(rc, 1)
        self.assertFalse(json.loads(cli_buf.getvalue())["all_checks_passed"])


class TestCLIAndMarkdownCompliance(unittest.TestCase):
    def test_cli_help_outputs_overwrite_guard_and_check_exit_codes(self) -> None:
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
            audit.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_json = root / "nested" / "summary.json"
            out_md = root / "nested" / "README.md"

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = audit.main(
                    [
                        "--check",
                        "--output-json",
                        str(out_json),
                        "--output-md",
                        str(out_md),
                    ]
                )
            self.assertEqual(rc, 0)
            stdout_payload = json.loads(buf.getvalue())
            self.assertTrue(stdout_payload["all_checks_passed"])
            self.assertFalse(stdout_payload["promotes_t04_results"])
            self.assertFalse(stdout_payload["admits_real_cohorts"])

            raw_json = out_json.read_text(encoding="utf-8")
            self.assertTrue(raw_json.endswith("\n"))
            self.assertFalse(raw_json.endswith("\n\n"))
            parsed = json.loads(raw_json)
            self.assertTrue(parsed["all_checks_passed"])

            raw_md = out_md.read_text(encoding="utf-8")
            self.assertNotIn("\r", raw_md)
            self.assertTrue(raw_md.endswith("\n"))
            self.assertFalse(raw_md.endswith("\n\n"))
            for line_no, line in enumerate(raw_md.splitlines(), 1):
                self.assertLessEqual(len(line), 80, f"MD013 violation on line {line_no}: {line!r}")

            # Overwrite refused by default.
            with self.assertRaises(FileExistsError):
                audit.main(["--output-json", str(out_json)])

            # Overwrite succeeds when --overwrite is supplied.
            with redirect_stdout(io.StringIO()):
                rc_ov = audit.main(["--overwrite", "--output-json", str(out_json)])
            self.assertEqual(rc_ov, 0)

            # Symlink target is always refused even with --overwrite.
            symlink_path = root / "link.json"
            symlink_path.symlink_to(out_json)
            with self.assertRaises(FileExistsError):
                audit.main(["--overwrite", "--output-json", str(symlink_path)])

        # Without output flags, prints summary and exits 0.
        with redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main([]), 0)

        # Failing qualification report exits 1 under --check and 0 without --check.
        fake_fail = dict(audit.run_qualification_suite(seed=audit.QUALIFICATION_SEED))
        fake_fail["all_checks_passed"] = False
        with (
            mock.patch.object(audit, "run_qualification_suite", return_value=fake_fail),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(audit.main(["--check"]), 1)
            self.assertEqual(audit.main([]), 0)

    def test_module_entrypoint(self) -> None:
        script_path = SCRIPTS_DIR / "t04_derivative_hmc_audit.py"
        with (
            mock.patch.object(sys, "argv", [str(script_path), "--check"]),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as ctx,
        ):
            runpy.run_path(str(script_path), run_name="__main__")
        self.assertEqual(ctx.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
