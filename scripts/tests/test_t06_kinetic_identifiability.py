"""Offline unit tests for T06.03 complement kinetic conservation and identifiability."""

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
import t06_kinetic_identifiability as t06


def _fixture(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "fixture_id": "T06-KIN-UNIT-01",
        "source_species": "homo_sapiens",
        "target_species": "homo_sapiens",
        "species_assumption_verified": True,
        "c3_initial": 6.0,
        "k1_cleavage": 0.18,
        "k2_inactivation": 0.06,
        "timepoints_min": [0.0, 0.5, 1.0, 2.0, 4.0, 6.0, 8.0, 12.0, 16.0, 24.0, 36.0, 48.0],
        "observed_species": ["C3", "C3a", "C3b", "iC3b"],
        "observation_sigma": {"C3": 0.10, "C3a": 0.10, "C3b": 0.10, "iC3b": 0.10},
        "rk4_step_size": 0.005,
        "contains_personal_genotype": False,
        "contains_clinical_advice": False,
        "contains_toxin_activity_prediction": False,
    }
    base.update(overrides)
    return base


class T06SafetyAndValidationTests(unittest.TestCase):
    def test_valid_fixture_round_trip(self) -> None:
        spec = t06.validate_fixture_spec(_fixture())
        self.assertEqual(spec["fixture_id"], "T06-KIN-UNIT-01")
        self.assertEqual(spec["source_species"], "homo_sapiens")
        self.assertEqual(spec["target_species"], "homo_sapiens")
        self.assertTrue(spec["species_assumption_verified"])
        self.assertFalse(spec["contains_personal_genotype"])
        self.assertFalse(spec["contains_clinical_advice"])
        self.assertFalse(spec["contains_toxin_activity_prediction"])

    def test_issue_117_guard_flags_and_payload_keys_rejected(self) -> None:
        for flag in t06.ISSUE_117_GUARD_FLAGS:
            with self.subTest(flag=flag):
                with self.assertRaises(t06.SafetyViolationError) as ctx:
                    t06.validate_fixture_spec(_fixture(**{flag: True}))
                self.assertIn(flag, str(ctx.exception))

        for forbidden_key in t06.ISSUE_117_FORBIDDEN_PAYLOAD_KEYS:
            with self.subTest(forbidden_key=forbidden_key):
                with self.assertRaises(t06.SafetyViolationError) as ctx:
                    t06.validate_fixture_spec(_fixture(**{forbidden_key: "payload"}))
                self.assertIn(forbidden_key, str(ctx.exception))

        # Explicit None for a forbidden key is tolerated while non-None is blocked
        spec = t06.validate_fixture_spec(_fixture(personal_genotype=None))
        self.assertEqual(spec["fixture_id"], "T06-KIN-UNIT-01")

    def test_missing_or_non_bool_safety_flag_rejected(self) -> None:
        missing = _fixture()
        del missing["contains_personal_genotype"]
        with self.assertRaises(ValueError):
            t06.validate_fixture_spec(missing)

        with self.assertRaises(ValueError):
            t06.validate_fixture_spec(_fixture(contains_clinical_advice="no"))

    def test_fail_closed_field_validation(self) -> None:
        bad_payloads: list[dict[str, object]] = [
            _fixture(fixture_id="   "),
            _fixture(fixture_id=42),
            _fixture(source_species="danio_rerio"),
            _fixture(target_species="canis_lupus"),
            _fixture(species_assumption_verified="yes"),
            _fixture(c3_initial=0.0),
            _fixture(c3_initial=-1.0),
            _fixture(c3_initial=True),
            _fixture(c3_initial=float("nan")),
            _fixture(k1_cleavage=float("inf")),
            _fixture(k2_inactivation=0.0),
            _fixture(rk4_step_size=-0.01),
            _fixture(timepoints_min="0,1"),
            _fixture(timepoints_min=[0.0]),
            _fixture(timepoints_min=[0.0, True]),
            _fixture(timepoints_min=[-1.0, 1.0]),
            _fixture(timepoints_min=[0.0, float("nan")]),
            _fixture(timepoints_min=[0.0, 2.0, 2.0]),
            _fixture(timepoints_min=[0.0, 3.0, 1.0]),
            _fixture(observed_species="C3"),
            _fixture(observed_species=[]),
            _fixture(observed_species=["C5a"]),
            _fixture(observed_species=["C3", "C3"]),
            _fixture(observation_sigma="invalid"),
            _fixture(observation_sigma={"C3": 0.1}),
            _fixture(observation_sigma={"C3": True, "C3a": 0.1, "C3b": 0.1, "iC3b": 0.1}),
            _fixture(observation_sigma={"C3": 0.0, "C3a": 0.1, "C3b": 0.1, "iC3b": 0.1}),
            _fixture(observation_sigma={"C3": float("inf"), "C3a": 0.1, "C3b": 0.1, "iC3b": 0.1}),
        ]
        for idx, payload in enumerate(bad_payloads):
            with self.subTest(case=idx):
                with self.assertRaises(ValueError):
                    t06.validate_fixture_spec(payload)


class T06ComplementOdeAndConservationTests(unittest.TestCase):
    def test_phi1_smooth_confluent_limit(self) -> None:
        self.assertEqual(t06._phi1(0.0), 1.0)
        small = 1e-6
        direct = -math.expm1(-small) / small
        self.assertAlmostEqual(t06._phi1(small), direct, places=14)
        large = 0.5
        self.assertAlmostEqual(t06._phi1(large), (1.0 - math.exp(-large)) / large, places=15)

    def test_analytical_and_rk4_agreement_and_moiety_conservation(self) -> None:
        for label, k1, k2 in [
            ("distinct_rates", 0.18, 0.06),
            ("exact_confluent_k1_eq_k2", 0.15, 0.15),
            ("near_degenerate_collinear", 0.18, 0.18005),
        ]:
            with self.subTest(case=label):
                spec = t06.validate_fixture_spec(
                    _fixture(k1_cleavage=k1, k2_inactivation=k2, rk4_step_size=0.005)
                )
                audit = t06.verify_ode_and_mass_balance(spec)
                self.assertTrue(audit["passed"])
                self.assertTrue(audit["ode_agreement_passed"])
                self.assertTrue(audit["mass_conservation_passed"])
                self.assertTrue(audit["non_negative_passed"])
                self.assertLess(audit["max_ode_discrepancy"], 1e-10)
                self.assertLess(audit["max_analytical_c3b_moiety_error"], 1e-10)
                self.assertLess(audit["max_analytical_c3a_moiety_error"], 1e-10)
                self.assertLess(audit["max_rk4_c3b_moiety_error"], 1e-10)
                self.assertLess(audit["max_rk4_c3a_moiety_error"], 1e-10)

    def test_exact_confluent_closed_form_matches_kt_exp_minus_kt(self) -> None:
        c3_0 = 5.0
        k = 0.20
        times = [0.0, 2.0, 5.0, 10.0]
        traj = t06.solve_complement_analytical(
            times, c3_initial=c3_0, k1_cleavage=k, k2_inactivation=k
        )
        for row in traj:
            t = row["time_min"]
            expected_c3 = c3_0 * math.exp(-k * t)
            expected_c3b = c3_0 * k * t * math.exp(-k * t)
            expected_ic3b = c3_0 * (1.0 - (1.0 + k * t) * math.exp(-k * t))
            self.assertAlmostEqual(row["C3"], expected_c3, places=14)
            self.assertAlmostEqual(row["C3b"], expected_c3b, places=14)
            self.assertAlmostEqual(row["iC3b"], expected_ic3b, places=14)
            self.assertAlmostEqual(row["C3"] + row["C3b"] + row["iC3b"], c3_0, places=14)
            self.assertAlmostEqual(row["C3"] + row["C3a"], c3_0, places=14)

    def test_rk4_fourth_order_convergence_and_coarse_step_failure(self) -> None:
        coarse_spec = t06.validate_fixture_spec(
            _fixture(timepoints_min=[0.0, 8.0, 16.0], rk4_step_size=2.0)
        )
        coarse_audit = t06.verify_ode_and_mass_balance(coarse_spec)
        self.assertFalse(coarse_audit["ode_agreement_passed"])
        self.assertFalse(coarse_audit["passed"])
        self.assertTrue(coarse_audit["mass_conservation_passed"])

        fine_spec = t06.validate_fixture_spec(
            _fixture(timepoints_min=[0.0, 8.0, 16.0], rk4_step_size=1.0)
        )
        fine_audit = t06.verify_ode_and_mass_balance(fine_spec)
        # Halving a uniform RK4 step size cuts global error by ~2^4 = 16x
        ratio = coarse_audit["max_ode_discrepancy"] / fine_audit["max_ode_discrepancy"]
        self.assertGreater(ratio, 14.0)

        with self.assertRaises(ValueError):
            t06.evaluate_kinetic_identifiability(
                _fixture(timepoints_min=[0.0, 8.0, 16.0], rk4_step_size=2.0)
            )

    def test_solver_input_guards(self) -> None:
        with self.assertRaises(ValueError):
            t06.solve_complement_analytical(
                [-0.1], c3_initial=6.0, k1_cleavage=0.1, k2_inactivation=0.2
            )
        with self.assertRaises(ValueError):
            t06.solve_complement_analytical(
                [0.0], c3_initial=True, k1_cleavage=0.1, k2_inactivation=0.2
            )
        with self.assertRaises(ValueError):
            t06.solve_complement_rk4([], c3_initial=6.0, k1_cleavage=0.1, k2_inactivation=0.2)
        with self.assertRaises(ValueError):
            t06.solve_complement_rk4([-1.0], c3_initial=6.0, k1_cleavage=0.1, k2_inactivation=0.2)
        with self.assertRaises(ValueError):
            t06.solve_complement_rk4(
                [1.0, 1.0], c3_initial=6.0, k1_cleavage=0.1, k2_inactivation=0.2
            )
        with self.assertRaises(ValueError):
            t06.solve_complement_rk4(
                [0.0, 100.0],
                c3_initial=6.0,
                k1_cleavage=0.1,
                k2_inactivation=0.2,
                step_size=1e-5,
            )

    def test_non_finite_rk4_overflow_and_audit_metrics_rejected_fail_closed(self) -> None:
        overflow_raw = _fixture(
            k1_cleavage=1000.0,
            k2_inactivation=500.0,
            rk4_step_size=0.005,
            timepoints_min=[0.0, 48.0],
        )
        overflow_spec = t06.validate_fixture_spec(overflow_raw)

        with self.assertRaises(ValueError):
            t06.solve_complement_rk4(
                overflow_spec["timepoints_min"],
                c3_initial=overflow_spec["c3_initial"],
                k1_cleavage=overflow_spec["k1_cleavage"],
                k2_inactivation=overflow_spec["k2_inactivation"],
                step_size=overflow_spec["rk4_step_size"],
            )
        with self.assertRaises(ValueError):
            t06.verify_ode_and_mass_balance(overflow_spec)
        with self.assertRaises(ValueError):
            t06.evaluate_kinetic_identifiability(overflow_raw)

        # Analytical overflow (inf * 0.0 -> nan in confluent branch) fails closed
        with self.assertRaises(ValueError):
            t06.solve_complement_analytical(
                [0.0, 10.0],
                c3_initial=6.0,
                k1_cleavage=1e308,
                k2_inactivation=1e308,
            )

        # Directly verify audit-layer rejection of non-finite RK4/analytical states and errors
        finite_spec = t06.validate_fixture_spec(_fixture(timepoints_min=[0.0, 48.0]))
        nan_rk4: list[t06.ComplementState] = [
            {"time_min": 0.0, "C3": 6.0, "C3a": 0.0, "C3b": 0.0, "iC3b": 0.0},
            {
                "time_min": 48.0,
                "C3": float("nan"),
                "C3a": float("nan"),
                "C3b": float("nan"),
                "iC3b": float("nan"),
            },
        ]
        with patch.object(t06, "solve_complement_rk4", return_value=(nan_rk4, 9600)):
            with self.assertRaises(ValueError):
                t06.verify_ode_and_mass_balance(finite_spec)

        inf_ana: list[t06.ComplementState] = [
            {"time_min": 0.0, "C3": 6.0, "C3a": 0.0, "C3b": 0.0, "iC3b": 0.0},
            {"time_min": 48.0, "C3": float("inf"), "C3a": 0.0, "C3b": 0.0, "iC3b": 0.0},
        ]
        with patch.object(t06, "solve_complement_analytical", return_value=inf_ana):
            with self.assertRaises(ValueError):
                t06.verify_ode_and_mass_balance(finite_spec)

        # Finite states whose derived discrepancy/moiety sum overflows to inf fail closed
        huge = 1e308
        huge_ana: list[t06.ComplementState] = [
            {"time_min": 0.0, "C3": 6.0, "C3a": 0.0, "C3b": 0.0, "iC3b": 0.0},
            {"time_min": 48.0, "C3": huge, "C3a": 0.0, "C3b": 0.0, "iC3b": 0.0},
        ]
        huge_rk4_neg: list[t06.ComplementState] = [
            {"time_min": 0.0, "C3": 6.0, "C3a": 0.0, "C3b": 0.0, "iC3b": 0.0},
            {"time_min": 48.0, "C3": -huge, "C3a": 0.0, "C3b": 0.0, "iC3b": 0.0},
        ]
        with (
            patch.object(t06, "solve_complement_analytical", return_value=huge_ana),
            patch.object(t06, "solve_complement_rk4", return_value=(huge_rk4_neg, 9600)),
        ):
            with self.assertRaises(ValueError):
                t06.verify_ode_and_mass_balance(finite_spec)

        huge_moiety_rk4: list[t06.ComplementState] = [
            {"time_min": 0.0, "C3": 6.0, "C3a": 0.0, "C3b": 0.0, "iC3b": 0.0},
            {"time_min": 48.0, "C3": huge, "C3a": huge, "C3b": 0.0, "iC3b": 0.0},
        ]
        with (
            patch.object(t06, "solve_complement_analytical", return_value=huge_moiety_rk4),
            patch.object(t06, "solve_complement_rk4", return_value=(huge_moiety_rk4, 9600)),
        ):
            with self.assertRaises(ValueError):
                t06.verify_ode_and_mass_balance(finite_spec)


class T06JacobiEigenAndFisherTests(unittest.TestCase):
    def test_jacobi_1x1_and_diagonal_and_dense_symmetric(self) -> None:
        res1 = t06.jacobi_symmetric_eigen([[4.25]])
        self.assertTrue(res1["converged"])
        self.assertEqual(res1["eigenvalues"], [4.25])
        self.assertEqual(res1["eigenvectors"], [[1.0]])
        self.assertEqual(res1["sweeps_used"], 0)

        diag = t06.jacobi_symmetric_eigen([[2.0, 0.0, 0.0], [0.0, 5.0, 0.0], [0.0, 0.0, 1.0]])
        self.assertTrue(diag["converged"])
        self.assertEqual(diag["sweeps_used"], 0)
        self.assertEqual(diag["eigenvalues"], [5.0, 2.0, 1.0])

        # Symmetric matrix with known spectrum {6, 3, 0} and both tau signs exercised
        mat = [
            [4.0, -2.0, 0.0],
            [-2.0, 3.0, -2.0],
            [0.0, -2.0, 2.0],
        ]
        res = t06.jacobi_symmetric_eigen(mat)
        self.assertTrue(res["converged"])
        self.assertLess(res["max_residual_error"], 1e-12)
        self.assertLess(res["max_orthogonality_error"], 1e-12)
        self.assertAlmostEqual(sum(res["eigenvalues"]), 9.0, places=12)
        self.assertGreater(res["eigenvalues"][0], res["eigenvalues"][1])
        self.assertGreater(res["eigenvalues"][1], res["eigenvalues"][2])

        # Trigger negative tau branch (a_qq < a_pp with positive a_pq)
        neg_tau = [[5.0, 2.0], [2.0, 1.0]]
        res_nt = t06.jacobi_symmetric_eigen(neg_tau)
        self.assertTrue(res_nt["converged"])
        self.assertAlmostEqual(res_nt["eigenvalues"][0], 3.0 + math.sqrt(8.0), places=12)
        self.assertAlmostEqual(res_nt["eigenvalues"][1], 3.0 - math.sqrt(8.0), places=12)

    def test_jacobi_validation_and_non_convergence(self) -> None:
        with self.assertRaises(ValueError):
            t06.jacobi_symmetric_eigen([])
        with self.assertRaises(ValueError):
            t06.jacobi_symmetric_eigen([[1.0, 2.0]])
        with self.assertRaises(ValueError):
            t06.jacobi_symmetric_eigen([[True]])
        with self.assertRaises(ValueError):
            t06.jacobi_symmetric_eigen([[float("nan")]])
        with self.assertRaises(ValueError):
            t06.jacobi_symmetric_eigen([[1.0, 2.0], [0.0, 1.0]])
        with self.assertRaises(ValueError):
            t06.jacobi_symmetric_eigen([[1.0]], max_sweeps=0)
        with self.assertRaises(ValueError):
            t06.jacobi_symmetric_eigen([[1.0]], max_sweeps=True)

        dense = [[4.0, 1.5, 0.8], [1.5, 3.0, 1.2], [0.8, 1.2, 2.0]]
        unconverged = t06.jacobi_symmetric_eigen(dense, max_sweeps=1)
        self.assertFalse(unconverged["converged"])

    def test_dispositions_and_blocking_precedence(self) -> None:
        dense = t06.evaluate_kinetic_identifiability(_fixture())
        self.assertEqual(dense["disposition"], "identifiable_synthetic_fixture")
        self.assertEqual(dense["blocking_reasons"], [])
        self.assertTrue(dense["fisher_audit"]["identifiable_by_fim"])
        self.assertTrue(dense["fisher_audit"]["full_rank"])
        self.assertIsNotNone(dense["fisher_audit"]["condition_number"])
        self.assertIsNotNone(dense["fisher_audit"]["crlb_relative_se"])
        self.assertFalse(dense["promotes_t06_results"])
        self.assertFalse(dense["admits_real_cohorts"])

        sparse = t06.evaluate_kinetic_identifiability(
            _fixture(
                k1_cleavage=0.18,
                k2_inactivation=0.18005,
                timepoints_min=[0.0, 0.05, 0.10],
                observed_species=["C3", "C3b", "iC3b"],
                observation_sigma={"C3": 0.10, "C3b": 0.10, "iC3b": 0.10},
                rk4_step_size=0.002,
            )
        )
        self.assertEqual(sparse["disposition"], "held_unidentifiable_sparse_grid")
        self.assertEqual(sparse["blocking_reasons"], ["held_unidentifiable_sparse_grid"])
        self.assertFalse(sparse["fisher_audit"]["identifiable_by_fim"])
        self.assertIsNotNone(sparse["fisher_audit"]["condition_number"])
        assert sparse["fisher_audit"]["condition_number"] is not None
        self.assertGreater(sparse["fisher_audit"]["condition_number"], 1e4)

        rank_def = t06.evaluate_kinetic_identifiability(
            _fixture(
                observed_species=["C3", "C3a"],
                observation_sigma={"C3": 0.10, "C3a": 0.10},
            )
        )
        self.assertEqual(rank_def["disposition"], "held_unidentifiable_sparse_grid")
        self.assertEqual(rank_def["fisher_audit"]["numerical_rank"], 2)
        self.assertFalse(rank_def["fisher_audit"]["full_rank"])
        self.assertIsNone(rank_def["fisher_audit"]["condition_number"])
        self.assertTrue(rank_def["fisher_audit"]["condition_number_infinite"])
        self.assertIsNone(rank_def["fisher_audit"]["crlb_relative_se"])

        cross_species = t06.evaluate_kinetic_identifiability(
            _fixture(
                source_species="mus_musculus",
                target_species="homo_sapiens",
                species_assumption_verified=False,
            )
        )
        self.assertEqual(cross_species["disposition"], "held_unverified_species_transfer")
        self.assertEqual(cross_species["blocking_reasons"], ["held_unverified_species_transfer"])
        self.assertTrue(cross_species["fisher_audit"]["identifiable_by_fim"])

        # Dual failure: unverified species transfer takes disposition precedence, both logged
        dual = t06.evaluate_kinetic_identifiability(
            _fixture(
                source_species="rattus_norvegicus",
                target_species="homo_sapiens",
                species_assumption_verified=False,
                observed_species=["C3", "C3a"],
                observation_sigma={"C3": 0.10, "C3a": 0.10},
            )
        )
        self.assertEqual(dual["disposition"], "held_unverified_species_transfer")
        self.assertEqual(
            dual["blocking_reasons"],
            ["held_unverified_species_transfer", "held_unidentifiable_sparse_grid"],
        )

    def test_fim_error_guards_and_tiny_negative_clamp(self) -> None:
        spec = t06.validate_fixture_spec(_fixture())
        with self.assertRaises(ValueError):
            t06.compute_sensitivity_jacobian_and_fim(spec, fd_relative_step=0.2)

        with patch.object(
            t06,
            "jacobi_symmetric_eigen",
            return_value={
                "dimension": 3,
                "eigenvalues": [10.0, 5.0, 1.0],
                "eigenvectors": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
                "sweeps_used": 200,
                "converged": False,
                "max_residual_error": 1e-2,
                "max_orthogonality_error": 1e-2,
            },
        ):
            with self.assertRaises(RuntimeError):
                t06.compute_sensitivity_jacobian_and_fim(spec)

        with patch.object(
            t06,
            "jacobi_symmetric_eigen",
            return_value={
                "dimension": 3,
                "eigenvalues": [10.0, 5.0, -0.5],
                "eigenvectors": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
                "sweeps_used": 2,
                "converged": True,
                "max_residual_error": 0.0,
                "max_orthogonality_error": 0.0,
            },
        ):
            with self.assertRaises(ValueError):
                t06.compute_sensitivity_jacobian_and_fim(spec)

        with patch.object(
            t06,
            "jacobi_symmetric_eigen",
            return_value={
                "dimension": 3,
                "eigenvalues": [100.0, 10.0, -1e-14],
                "eigenvectors": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
                "sweeps_used": 2,
                "converged": True,
                "max_residual_error": 0.0,
                "max_orthogonality_error": 0.0,
            },
        ):
            res = t06.compute_sensitivity_jacobian_and_fim(spec)
            self.assertEqual(res["lambda_min"], 0.0)
            self.assertTrue(res["condition_number_infinite"])
            self.assertIsNone(res["condition_number"])


class T06SuiteAndCliArtifactTests(unittest.TestCase):
    def test_qualification_suite_determinism_and_seed_validation(self) -> None:
        s1 = t06.run_qualification_suite(seed=20261215)
        s2 = t06.run_qualification_suite(seed=20261215)
        self.assertEqual(json.dumps(s1, sort_keys=True), json.dumps(s2, sort_keys=True))
        self.assertTrue(s1["all_checks_passed"])
        self.assertFalse(s1["promotes_t06_results"])
        self.assertFalse(s1["admits_real_cohorts"])
        self.assertTrue(s1["safety_boundaries_preserved"])
        self.assertEqual(len(s1["scenarios"]), 4)
        self.assertEqual(
            len(s1["safety_guard_checks"]),
            len(t06.ISSUE_117_GUARD_FLAGS) + len(t06.ISSUE_117_FORBIDDEN_PAYLOAD_KEYS),
        )
        self.assertTrue(all(item["rejected"] for item in s1["safety_guard_checks"]))

        with self.assertRaises(ValueError):
            t06.run_qualification_suite(seed=True)

    def test_artifact_writer_overwrite_refusal_cli_and_md013(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            out_dir = tmp / "bundle"
            stdout_buf = io.StringIO()
            with redirect_stdout(stdout_buf):
                rc = t06.main(["--out-dir", str(out_dir), "--seed", "20261215"])
            self.assertEqual(rc, 0)
            receipt = json.loads(stdout_buf.getvalue())
            self.assertTrue(receipt["all_checks_passed"])
            self.assertFalse(receipt["promotes_t06_results"])
            self.assertFalse(receipt["admits_real_cohorts"])
            self.assertEqual(
                set(receipt["artifact_sha256"]),
                {"t06-kinetic-identifiability.json", "method-spec.json", "README.md"},
            )

            readme_lines = (out_dir / "README.md").read_text(encoding="utf-8").splitlines()
            for line_no, line in enumerate(readme_lines, 1):
                self.assertLessEqual(
                    len(line),
                    80,
                    f"README line {line_no} exceeds 80 chars ({len(line)}): {line}",
                )

            # Overwrite refusal on existing directory
            with self.assertRaises(FileExistsError):
                t06.write_qualification_artifacts(out_dir, seed=20261215)

            # Overwrite refusal on symlink
            sym_path = tmp / "sym_bundle"
            sym_path.symlink_to(out_dir)
            with self.assertRaises(FileExistsError):
                t06.write_qualification_artifacts(sym_path, seed=20261215)

            # Fail closed if suite reports all_checks_passed=False
            failed_suite = t06.run_qualification_suite(seed=20261215)
            failed_suite["all_checks_passed"] = False
            with patch.object(t06, "run_qualification_suite", return_value=failed_suite):
                with self.assertRaises(RuntimeError):
                    t06.write_qualification_artifacts(tmp / "should_not_write", seed=20261215)
            self.assertFalse((tmp / "should_not_write").exists())

    def test_committed_qualification_bundle_matches_deterministic_run(self) -> None:
        bundle_dir = t06.ROOT / t06.OUT_DIR_DEFAULT
        if not bundle_dir.is_dir():
            self.fail(f"Committed qualification bundle missing: {bundle_dir}")
        expected_suite = t06.run_qualification_suite(seed=t06.QUALIFICATION_SEED)
        expected_spec = t06.build_method_spec()
        expected_readme = t06.render_readme(expected_suite)

        self.assertEqual(
            json.loads(
                (bundle_dir / "t06-kinetic-identifiability.json").read_text(encoding="utf-8")
            ),
            expected_suite,
        )
        self.assertEqual(
            json.loads((bundle_dir / "method-spec.json").read_text(encoding="utf-8")),
            expected_spec,
        )
        self.assertEqual(
            (bundle_dir / "README.md").read_text(encoding="utf-8"),
            expected_readme,
        )


if __name__ == "__main__":
    unittest.main()
