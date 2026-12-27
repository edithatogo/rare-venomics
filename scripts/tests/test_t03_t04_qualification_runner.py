#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline unit tests for scripts/t03_t04_qualification_runner.py."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t03_t04_qualification_runner as runner  # noqa: E402


def _write_manifest(path: Path, payload: object) -> str:
    raw = json.dumps(payload, indent=2, allow_nan=False).encode("utf-8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _valid_manifest() -> dict[str, object]:
    return {
        "schema_version": 1,
        "protocol_hash": "86911df6d17efa330ac4fc02f20f94bde9b8a86fc5756ab03a38c80929df0417",
        "data_rights": "public_only",
        "access_tier": "open_public",
        "contains_clinical_data": False,
        "promotes_t03_results": False,
        "promotes_t04_results": False,
        "cohorts": [
            {
                "cohort_id": "GSE97362",
                "disease": "Kabuki",
                "platform": "HM450K",
                "tissue": "whole_blood",
                "data_rights": "public",
                "control_sample_ids": ["CTRL_A1", "CTRL_A2"],
            },
            {
                "cohort_id": "GSE116300",
                "disease": "Kabuki",
                "platform": "HM450K",
                "tissue": "whole_blood",
                "control_sample_ids": ["CTRL_B1", "CTRL_B2"],
            },
            {
                "cohort_id": "GSE74432",
                "disease": "Sotos",
                "platform": "HM450K",
                "tissue": "whole_blood",
                "control_sample_ids": ["CTRL_S1", "CTRL_S2"],
            },
        ],
    }


def _make_fake_stage_script(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


class TestStrictJsonAndHelpers(unittest.TestCase):
    """Test strict RFC 8259 JSON, SHA-256 helpers, and promotion scanning."""

    def test_strict_json_rejects_non_finite_tokens(self) -> None:
        self.assertEqual(runner.loads_strict_json('{"ok": 1.5}'), {"ok": 1.5})
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.assertRaises(ValueError):
                runner.loads_strict_json(f'{{"x": {token}}}')
        with self.assertRaises(ValueError):
            runner.dumps_strict_json({"bad": float("nan")})

    def test_sha256_validation_and_digest(self) -> None:
        digest = runner.sha256_bytes(b"rare-venomics")
        self.assertTrue(runner.is_valid_sha256_hex(digest))
        self.assertTrue(runner.is_valid_sha256_hex(digest.upper()))
        self.assertFalse(runner.is_valid_sha256_hex("not-a-hex-digest"))
        self.assertFalse(runner.is_valid_sha256_hex("0" * 63))

    def test_find_promotion_violations_recursive(self) -> None:
        clean_payload: dict[str, object] = {
            "promotes_t03_results": False,
            "nested": [{"promotes_t04_results": False, "other": 1}],
        }
        checked, violations = runner.find_promotion_violations(clean_payload)
        self.assertEqual(checked, 2)
        self.assertEqual(violations, [])

        bad_payload: dict[str, object] = {
            "promotes_t03_results": True,
            "nested": [{"promotes_scientific_milestone": "false"}],
        }
        checked_bad, bad_violations = runner.find_promotion_violations(bad_payload)
        self.assertEqual(checked_bad, 2)
        self.assertEqual(len(bad_violations), 2)
        self.assertTrue(any("promotes_t03_results=True" in v for v in bad_violations))
        self.assertTrue(
            any("nested[0].promotes_scientific_milestone='false'" in v for v in bad_violations)
        )

    def test_select_stages_and_stage_environment(self) -> None:
        self.assertEqual(len(runner.select_stages("t03")), 3)
        self.assertEqual(len(runner.select_stages("t04")), 5)
        self.assertEqual(len(runner.select_stages("all")), 8)

        repo_root = Path("/tmp/example-repo")
        with mock.patch.dict(os.environ, {"PYTHONPATH": "/existing/path"}, clear=False):
            env_with = runner._stage_environment(repo_root)  # pyright: ignore[reportPrivateUsage]
            self.assertEqual(env_with["PYTHONWARNINGS"], "error")
            self.assertIn("/existing/path", env_with["PYTHONPATH"])

        with mock.patch.dict(os.environ, {}, clear=True):
            env_without = runner._stage_environment(repo_root)  # pyright: ignore[reportPrivateUsage]
            self.assertEqual(env_without["PYTHONWARNINGS"], "error")
            self.assertEqual(env_without["PYTHONPATH"], str(repo_root / "scripts"))


class TestStageOutcomeValidators(unittest.TestCase):
    """Test stage-specific numerical and invariant outcome validators."""

    def test_t03_cross_disease_outcome_validator_failure_paths(self) -> None:
        missing_v = runner.validate_stage_outcomes("t03_cross_disease_inference", {})
        self.assertIn("stage_outcome_missing_artifact:method-spec.json", missing_v)
        self.assertIn(
            "stage_outcome_missing_artifact:cross-disease-qualification.json",
            missing_v,
        )

        empty_scenarios_v = runner.validate_stage_outcomes(
            "t03_cross_disease_inference",
            {
                "method-spec.json": {
                    "nonsignificance_is_equivalence": True,
                    "shared_control_independent_replication_allowed": False,
                    "pooled_parental_independent_replication_allowed": False,
                },
                "cross-disease-qualification.json": {"scenarios": []},
            },
        )
        self.assertIn(
            "stage_outcome_failed:method-spec.json:nonsignificance_is_equivalence",
            empty_scenarios_v,
        )
        self.assertIn(
            "stage_outcome_failed:cross-disease-qualification.json:empty_scenarios",
            empty_scenarios_v,
        )

        bad_scenarios_v = runner.validate_stage_outcomes(
            "t03_cross_disease_inference",
            {
                "method-spec.json": {
                    "nonsignificance_is_equivalence": False,
                    "shared_control_independent_replication_allowed": False,
                    "pooled_parental_independent_replication_allowed": False,
                },
                "cross-disease-qualification.json": {
                    "scenarios": [
                        "not_a_dict",
                        {
                            "scenario": "kabuki_sotos_shared",
                            "comparison": {
                                "independent_replication_admitted": False,
                                "counts": {"shared_concordant": 0},
                            },
                        },
                        {
                            "scenario": "sotos_weaver_divergent_ontology_gain",
                            "ablation": {
                                "ontology_adds_predictive_value": False,
                                "negative_transfer_detected": True,
                            },
                        },
                        {
                            "scenario": "reciprocal_dosage_mirror",
                            "reciprocal_dosage": {"counts": {"reciprocal_mirror": 0}},
                        },
                        {
                            "scenario": "shared_control_dependence_blocked",
                            "ablation": {},
                            "comparison": {
                                "independent_replication_admitted": True,
                                "counts": {"held_dependence_blocked": 0, "shared_concordant": 1},
                            },
                        },
                    ]
                },
            },
        )
        self.assertEqual(len(bad_scenarios_v), 4)

    def test_t04_hierarchical_calibration_outcome_validator_failure_paths(self) -> None:
        self.assertEqual(
            runner.validate_stage_outcomes("t04_hierarchical_calibration", {}),
            ["stage_outcome_missing_artifact:t04-calibration-report.json"],
        )
        self.assertEqual(
            runner.validate_stage_outcomes(
                "t04_hierarchical_calibration",
                {"t04-calibration-report.json": {"regimes": [{"refit_invariance_passed": True}]}},
            ),
            ["stage_outcome_failed:t04_hierarchical_calibration:insufficient_regimes"],
        )
        missing_trap = runner.validate_stage_outcomes(
            "t04_hierarchical_calibration",
            {
                "t04-calibration-report.json": {
                    "regimes": [
                        {"regime": f"r{i}", "refit_invariance_passed": True} for i in range(4)
                    ]
                }
            },
        )
        self.assertIn(
            "stage_outcome_failed:t04_hierarchical_calibration:missing_discordant_trap",
            missing_trap,
        )

        bad_trap = runner.validate_stage_outcomes(
            "t04_hierarchical_calibration",
            {
                "t04-calibration-report.json": {
                    "regimes": [
                        {"regime": "r0", "refit_invariance_passed": False},
                        {"regime": "r1", "refit_invariance_passed": True},
                        {"regime": "r2", "refit_invariance_passed": True},
                        {
                            "regime": "discordant_negative_transfer_trap",
                            "refit_invariance_passed": True,
                            "pm_negative_transfer": True,
                            "selective_negative_transfer": False,
                            "selective_loso_rmse": 0.9,
                            "pm_loso_rmse": 0.5,
                        },
                    ]
                }
            },
        )
        self.assertIn(
            "stage_outcome_failed:t04_hierarchical_calibration:regimes[0].refit_invariance_passed",
            bad_trap,
        )
        self.assertIn(
            "stage_outcome_failed:t04_hierarchical_calibration:discordant_negative_transfer_trap",
            bad_trap,
        )

    def test_aggregate_stage_outcome_validators_failure_paths(self) -> None:
        for stage_name, primary_file in runner.AGGREGATE_STAGE_PRIMARY_FILES.items():
            self.assertEqual(
                runner.validate_stage_outcomes(stage_name, {}),
                [f"stage_outcome_missing_artifact:{primary_file}"],
            )
            empty_v = runner.validate_stage_outcomes(
                stage_name,
                {primary_file: {"all_checks_passed": False}},
            )
            self.assertIn(f"stage_outcome_failed:{stage_name}:all_checks_passed", empty_v)

        prov_v = runner.validate_stage_outcomes(
            "t03_provenance_adapter",
            {
                "t03-provenance-qualification.json": {
                    "all_checks_passed": True,
                    "scenarios": {"s1": {"check_passed": False}},
                }
            },
        )
        self.assertIn("stage_outcome_failed:t03_provenance_adapter:s1", prov_v)

        sc_v = runner.validate_stage_outcomes(
            "t03_shared_control_contrasts",
            {"receipt.json": {"all_checks_passed": True, "checks": [{"passed": False}]}},
        )
        self.assertIn("stage_outcome_failed:t03_shared_control_contrasts:checks[0]", sc_v)

        refit_v = runner.validate_stage_outcomes(
            "t04_incremental_refit_sensitivity",
            {
                "t04-incremental-refit-sensitivity.json": {
                    "all_checks_passed": True,
                    "scenarios": [
                        {
                            "expected_checks_passed": True,
                            "refit_check": {"joint_refit_invariant": False},
                        }
                    ],
                }
            },
        )
        self.assertIn(
            "stage_outcome_failed:t04_incremental_refit_sensitivity:scenarios[0]",
            refit_v,
        )

        nt_v = runner.validate_stage_outcomes(
            "t04_negative_transfer_guard",
            {
                "receipt.json": {
                    "all_checks_passed": True,
                    "regimes": [{"guard_check_passed": False}],
                }
            },
        )
        self.assertIn("stage_outcome_failed:t04_negative_transfer_guard:regimes[0]", nt_v)

        sbc_v = runner.validate_stage_outcomes(
            "t04_sbc_gradient_audit",
            {
                "t04-sbc-gradient-qualification.json": {
                    "all_checks_passed": True,
                    "scenarios": [{"expected_checks_passed": False}],
                }
            },
        )
        self.assertIn("stage_outcome_failed:t04_sbc_gradient_audit:scenarios[0]", sbc_v)

        hmc_v = runner.validate_stage_outcomes(
            "t04_derivative_hmc_audit",
            {
                "receipt.json": {
                    "all_checks_passed": True,
                    "jacobian_equivalence": {"passed": False},
                    "derivative_audits": {
                        "centered": {"passed": False},
                        "non_centered": {"passed": True},
                    },
                    "reversibility_audits": {
                        "centered": {"passed": True},
                        "non_centered": {"passed": True},
                    },
                    "energy_scaling_audits": {
                        "centered": {"passed": True},
                        "non_centered": {"passed": True},
                    },
                    "funnel_regimes": [{"passed": False}],
                }
            },
        )
        self.assertIn("stage_outcome_failed:t04_derivative_hmc_audit:jacobian_equivalence", hmc_v)
        self.assertIn(
            "stage_outcome_failed:t04_derivative_hmc_audit:derivative_audits.centered",
            hmc_v,
        )
        self.assertIn("stage_outcome_failed:t04_derivative_hmc_audit:funnel_regimes[0]", hmc_v)


class TestQualifyEndToEndAndGuards(unittest.TestCase):
    """Test qualify subcommand across real T03/T04 suites and failure modes."""

    def test_qualify_real_t03_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "t03-out"
            rc, receipt = runner.run_qualify(out_dir, suite="t03")
            self.assertEqual(rc, 0)
            self.assertEqual(receipt["suite"], "t03")
            self.assertEqual(receipt["stage_count"], 3)
            self.assertEqual(receipt["passed_stage_count"], 3)
            self.assertEqual(receipt["failed_stage_count"], 0)
            self.assertTrue(receipt["all_stages_passed"])
            self.assertTrue(receipt["strict_json_verified"])
            self.assertFalse(receipt["promotes_t03_results"])
            self.assertFalse(receipt["promotes_t04_results"])
            self.assertFalse(receipt["promotes_scientific_milestone"])
            receipt_file = out_dir / runner.QUALIFICATION_RECEIPT_NAME
            self.assertTrue(receipt_file.is_file())
            parsed = runner.loads_strict_json(receipt_file.read_text(encoding="utf-8"))
            self.assertIsInstance(parsed, dict)
            for stage in receipt["stages"]:
                self.assertEqual(stage["status"], "passed")
                self.assertEqual(stage["exit_code"], 0)
                self.assertGreater(len(stage["artifacts"]), 0)
                self.assertGreater(stage["json_artifacts_verified"], 0)
                self.assertGreater(stage["promotion_flags_checked"], 0)

    def test_qualify_real_t04_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "t04-out"
            rc, receipt = runner.run_qualify(out_dir, suite="t04")
            self.assertEqual(rc, 0)
            self.assertEqual(receipt["suite"], "t04")
            self.assertEqual(receipt["stage_count"], 5)
            self.assertEqual(receipt["passed_stage_count"], 5)
            self.assertTrue(receipt["all_stages_passed"])
            self.assertFalse(receipt["promotes_t04_results"])

    def test_qualify_real_all_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "all-out"
            rc, receipt = runner.run_qualify(out_dir, suite="all")
            self.assertEqual(rc, 0)
            self.assertEqual(receipt["suite"], "all")
            self.assertEqual(receipt["stage_count"], 8)
            self.assertEqual(receipt["passed_stage_count"], 8)
            self.assertTrue(receipt["all_stages_passed"])

    def test_t04_hierarchical_calibration_failed_refit_invariance_fails_stage(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = Path(tmp) / "repo"
            out_dir = Path(tmp) / "out"
            _make_fake_stage_script(
                fake_repo / "scripts/t04_hierarchical_calibration.py",
                (
                    "import json, pathlib, sys\n"
                    "out = pathlib.Path(sys.argv[2])\n"
                    "out.mkdir(parents=True)\n"
                    "payload = {\n"
                    "    'promotes_t04_results': False,\n"
                    "    'regimes': [\n"
                    "        {'regime': 'homog', 'refit_invariance_passed': False},\n"
                    "        {'regime': 'moderate', 'refit_invariance_passed': True},\n"
                    "        {\n"
                    "            'regime': 'discordant_negative_transfer_trap',\n"
                    "            'refit_invariance_passed': True,\n"
                    "            'pm_negative_transfer': True,\n"
                    "            'selective_negative_transfer': False,\n"
                    "            'selective_loso_rmse': 0.2,\n"
                    "            'pm_loso_rmse': 0.8,\n"
                    "        },\n"
                    "        {'regime': 'small_sample', 'refit_invariance_passed': True},\n"
                    "    ],\n"
                    "}\n"
                    "(out / 't04-calibration-report.json').write_text(\n"
                    "    json.dumps(payload), encoding='utf-8'\n"
                    ")\n"
                ),
            )
            spec = runner.StageSpec(
                "t04_hierarchical_calibration",
                "t04",
                "scripts/t04_hierarchical_calibration.py",
                "out_dir",
            )
            rc, receipt = runner.run_qualify(
                out_dir,
                suite="t04",
                repo_root=fake_repo,
                stage_specs=(spec,),
            )
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["all_stages_passed"])
            self.assertEqual(receipt["stages"][0]["exit_code"], 0)
            self.assertEqual(receipt["stages"][0]["status"], "failed")
            self.assertIn(
                "stage_outcome_failed:t04_hierarchical_calibration:regimes[0].refit_invariance_passed",
                receipt["stages"][0]["violations"],
            )

    def test_relative_output_dir_outside_repo_root(self) -> None:
        original_cwd = Path.cwd()
        repo_root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as external_tmp:
            caller_dir = Path(external_tmp).resolve()
            rel_qual_out = Path("relative-qual-out")
            rel_bundle_out = Path("relative-bundle-out")
            rel_manifest = Path("relative-manifest.json")
            digest = _write_manifest(caller_dir / rel_manifest, _valid_manifest())
            try:
                os.chdir(caller_dir)
                rc_q, receipt_q = runner.run_qualify(rel_qual_out, suite="t04")
                rc_b, receipt_b = runner.run_admitted_bundle_check(
                    rel_manifest,
                    digest,
                    rel_bundle_out,
                )
            finally:
                os.chdir(original_cwd)

            self.assertEqual(rc_q, 0)
            self.assertTrue(receipt_q["all_stages_passed"])
            self.assertTrue(
                (caller_dir / rel_qual_out / runner.QUALIFICATION_RECEIPT_NAME).is_file()
            )
            self.assertTrue(
                (
                    caller_dir
                    / rel_qual_out
                    / "t04_hierarchical_calibration"
                    / "t04-calibration-report.json"
                ).is_file()
            )
            self.assertTrue(
                (
                    caller_dir / rel_qual_out / "t04_negative_transfer_guard" / "receipt.json"
                ).is_file()
            )
            self.assertFalse((repo_root / rel_qual_out).exists())

            self.assertEqual(rc_b, 0)
            self.assertTrue(receipt_b["admitted_for_execution"])
            self.assertNotIn("manifest_path", receipt_b)
            self.assertEqual(
                receipt_b["actual_sha256"],
                hashlib.sha256((caller_dir / rel_manifest).read_bytes()).hexdigest(),
            )
            self.assertTrue(
                (caller_dir / rel_bundle_out / runner.ADMITTED_BUNDLE_RECEIPT_NAME).is_file()
            )
            self.assertFalse((repo_root / rel_bundle_out).exists())

    def test_qualify_refuses_existing_receipt_or_bad_output_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            regular_file = tmp_path / "not_a_dir"
            regular_file.write_text("x", encoding="utf-8")
            with self.assertRaises(ValueError):
                runner.run_qualify(regular_file, suite="t03")

            target_dir = tmp_path / "real_dir"
            target_dir.mkdir()
            symlink_dir = tmp_path / "link_dir"
            symlink_dir.symlink_to(target_dir)
            with self.assertRaises(ValueError):
                runner.run_qualify(symlink_dir, suite="t03")

            (target_dir / runner.QUALIFICATION_RECEIPT_NAME).write_text("{}", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                runner.run_qualify(target_dir, suite="t03")

    def test_qualify_failure_modes_with_synthetic_stages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = Path(tmp) / "repo"
            out_dir = Path(tmp) / "out"

            _make_fake_stage_script(
                fake_repo / "scripts/fail_exit.py",
                "import sys; sys.exit(2)\n",
            )
            _make_fake_stage_script(
                fake_repo / "scripts/nan_json.py",
                (
                    "import pathlib, sys\n"
                    "out = pathlib.Path(sys.argv[2])\n"
                    "out.mkdir(parents=True)\n"
                    "(out / 'list.json').write_text('[1, 2, 3]', encoding='utf-8')\n"
                    "(out / 'bad.json').write_text('{\"v\": NaN}', encoding='utf-8')\n"
                ),
            )
            _make_fake_stage_script(
                fake_repo / "scripts/promo_true.py",
                (
                    "import json, pathlib, sys\n"
                    "out = pathlib.Path(sys.argv[2])\n"
                    "out.parent.mkdir(parents=True, exist_ok=True)\n"
                    "out.write_text(json.dumps({'promotes_t03_results': True, "
                    "'all_checks_passed': False}), encoding='utf-8')\n"
                ),
            )
            _make_fake_stage_script(
                fake_repo / "scripts/no_json_and_symlink.py",
                (
                    "import pathlib, sys\n"
                    "out = pathlib.Path(sys.argv[2])\n"
                    "out.mkdir(parents=True)\n"
                    "(out / 'sub').mkdir()\n"
                    "note = out / 'sub' / 'notes.txt'\n"
                    "note.write_text('hello', encoding='utf-8')\n"
                    "(out / 'link.txt').symlink_to(note)\n"
                ),
            )
            _make_fake_stage_script(
                fake_repo / "scripts/timeout_stage.py",
                "import time; time.sleep(5)\n",
            )

            specs = (
                runner.StageSpec("fail_exit", "t03", "scripts/fail_exit.py", "out_dir"),
                runner.StageSpec("nan_json", "t03", "scripts/nan_json.py", "out_dir"),
                runner.StageSpec("promo_true", "t03", "scripts/promo_true.py", "output_file"),
                runner.StageSpec(
                    "no_json_and_symlink",
                    "t04",
                    "scripts/no_json_and_symlink.py",
                    "out_dir",
                ),
                runner.StageSpec(
                    "timeout_stage",
                    "t04",
                    "scripts/timeout_stage.py",
                    "output_json_check",
                ),
                runner.StageSpec("missing_script", "t04", "scripts/does_not_exist.py", "out_dir"),
                runner.StageSpec("preexisting_dir", "t04", "scripts/fail_exit.py", "out_dir"),
            )
            (out_dir / "preexisting_dir").mkdir(parents=True)

            rc, receipt = runner.run_qualify(
                out_dir,
                suite="all",
                repo_root=fake_repo,
                stage_specs=specs,
                timeout_s=0.25,
            )
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["all_stages_passed"])
            self.assertFalse(receipt["strict_json_verified"])
            self.assertEqual(receipt["passed_stage_count"], 0)
            self.assertEqual(receipt["failed_stage_count"], 7)

            by_name = {stage["stage"]: stage for stage in receipt["stages"]}
            self.assertEqual(by_name["fail_exit"]["status"], "failed")
            self.assertIn("nonzero_exit_code:2", by_name["fail_exit"]["violations"])

            self.assertEqual(by_name["nan_json"]["status"], "failed")
            self.assertTrue(
                any(v.startswith("strict_json_error:") for v in by_name["nan_json"]["violations"])
            )

            self.assertEqual(by_name["promo_true"]["status"], "failed")
            self.assertTrue(
                any("promotion_flag_violation" in v for v in by_name["promo_true"]["violations"])
            )
            self.assertTrue(
                any("stage_checks_failed" in v for v in by_name["promo_true"]["violations"])
            )

            self.assertEqual(by_name["no_json_and_symlink"]["status"], "failed")
            self.assertTrue(
                any(
                    v.startswith("symlink_artifact:")
                    for v in by_name["no_json_and_symlink"]["violations"]
                )
            )
            self.assertIn("no_json_artifacts_emitted", by_name["no_json_and_symlink"]["violations"])

            self.assertEqual(by_name["timeout_stage"]["status"], "error")
            self.assertIn(
                "stage_execution_error:TimeoutExpired",
                by_name["timeout_stage"]["violations"],
            )

            self.assertEqual(by_name["missing_script"]["status"], "error")
            self.assertIn(
                "missing_stage_script:scripts/does_not_exist.py",
                by_name["missing_script"]["violations"],
            )

            self.assertEqual(by_name["preexisting_dir"]["status"], "error")
            self.assertTrue(
                any(
                    v.startswith("stage_dir_exists:")
                    for v in by_name["preexisting_dir"]["violations"]
                )
            )

    def test_run_stage_handles_oserror(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = Path(tmp) / "repo"
            out_dir = Path(tmp) / "out"
            out_dir.mkdir()
            _make_fake_stage_script(fake_repo / "scripts/ok.py", "print('ok')\n")
            spec = runner.StageSpec("oserr", "t03", "scripts/ok.py", "out_dir")
            stage_receipt = runner.run_stage(
                spec,
                out_dir,
                repo_root=fake_repo,
                python_executable="/nonexistent/python-binary-xyz",
            )
            self.assertEqual(stage_receipt["status"], "error")
            self.assertIsNone(stage_receipt["exit_code"])
            self.assertTrue(
                any(v.startswith("stage_execution_error:") for v in stage_receipt["violations"])
            )


class TestAdmittedBundleCheck(unittest.TestCase):
    """Test admitted-bundle-check guardrails and rejection pathways."""

    def test_protocol_hash_requires_sha256(self) -> None:
        for protocol_hash in ("not_a_digest", "a" * 63, "a" * 65, "g" * 64):
            with self.subTest(protocol_hash=protocol_hash), tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                payload = _valid_manifest()
                payload["protocol_hash"] = protocol_hash
                manifest = tmp_path / "manifest.json"
                digest = _write_manifest(manifest, payload)

                rc, receipt = runner.run_admitted_bundle_check(manifest, digest, tmp_path / "out")
                self.assertEqual(rc, 1)
                self.assertFalse(receipt["admitted_for_execution"])
                self.assertIsNone(receipt["protocol_hash"])
                self.assertEqual(receipt["violations"], ["missing_or_invalid_protocol_hash"])
                self.assertFalse(receipt["promotes_scientific_milestone"])

    def test_unknown_controls_rejected_even_with_shared_control_guard(self) -> None:
        for missing in (True, False):
            for guarded in (True, False):
                with self.subTest(missing=missing, guarded=guarded):
                    with tempfile.TemporaryDirectory() as tmp:
                        tmp_path = Path(tmp)
                        payload = _valid_manifest()
                        cohorts = payload["cohorts"]
                        assert isinstance(cohorts, list)
                        cohort = cohorts[2]
                        assert isinstance(cohort, dict)
                        if missing:
                            del cohort["control_sample_ids"]
                            reason = "missing_control_sample_ids:cohorts[2]"
                        else:
                            cohort["control_sample_ids"] = []
                            reason = "empty_control_sample_ids:cohorts[2]"
                        payload["shared_control_guard"] = guarded
                        if guarded:
                            payload["shared_control_guard_method"] = "t03_shared_control_contrasts"
                        manifest = tmp_path / "manifest.json"
                        digest = _write_manifest(manifest, payload)
                        out_dir = tmp_path / "out"

                        rc, receipt = runner.run_admitted_bundle_check(manifest, digest, out_dir)
                        self.assertEqual(rc, 1)
                        self.assertFalse(receipt["admitted_for_execution"])
                        self.assertEqual(receipt["violations"], [reason])
                        self.assertFalse(receipt["promotes_t03_results"])
                        self.assertFalse(receipt["promotes_t04_results"])
                        self.assertFalse(receipt["promotes_scientific_milestone"])
                        self.assertEqual(
                            json.loads((out_dir / runner.ADMITTED_BUNDLE_RECEIPT_NAME).read_text()),
                            receipt,
                        )

    def test_valid_public_bundle_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = tmp_path / "manifest.json"
            digest = _write_manifest(manifest, _valid_manifest())
            out_dir = tmp_path / "out"

            rc, receipt = runner.run_admitted_bundle_check(manifest, digest, out_dir)
            self.assertEqual(rc, 0)
            self.assertTrue(receipt["admitted_for_execution"])
            self.assertTrue(receipt["sha256_matched"])
            self.assertTrue(receipt["strict_json_verified"])
            self.assertEqual(receipt["cohort_count"], 3)
            self.assertEqual(receipt["violations"], [])
            self.assertEqual(receipt["shared_control_pairs"], [])
            self.assertFalse(receipt["promotes_t03_results"])
            self.assertFalse(receipt["promotes_t04_results"])
            self.assertFalse(receipt["promotes_scientific_milestone"])
            self.assertTrue((out_dir / runner.ADMITTED_BUNDLE_RECEIPT_NAME).is_file())

    def test_same_disease_shared_controls_rejected_without_guard_and_tracked_with_guard(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            same_disease_overlap = _valid_manifest()
            cohorts = same_disease_overlap["cohorts"]
            assert isinstance(cohorts, list)
            second_kabuki = cohorts[1]
            assert isinstance(second_kabuki, dict)
            second_kabuki["control_sample_ids"] = ["CTRL_A1", "CTRL_B2"]

            m_unguarded = tmp_path / "same-disease-unguarded.json"
            d_unguarded = _write_manifest(m_unguarded, same_disease_overlap)
            rc_u, r_u = runner.run_admitted_bundle_check(
                m_unguarded,
                d_unguarded,
                tmp_path / "out-same-unguarded",
            )
            self.assertEqual(rc_u, 1)
            self.assertFalse(r_u["admitted_for_execution"])
            self.assertEqual(len(r_u["shared_control_pairs"]), 1)
            pair_u = r_u["shared_control_pairs"][0]
            self.assertEqual(pair_u["cohort_a"], 0)
            self.assertEqual(pair_u["cohort_b"], 1)
            self.assertTrue(pair_u["same_disease"])
            self.assertEqual(pair_u["overlap_count"], 1)
            self.assertNotIn("overlapping_control_ids", pair_u)
            self.assertNotIn("CTRL_A1", json.dumps(r_u))
            self.assertFalse(pair_u["guarded"])
            self.assertIn("unguarded_shared_controls:cohorts[0]<->cohorts[1]:1", r_u["violations"])

            guarded = dict(same_disease_overlap)
            guarded["shared_control_guard"] = True
            guarded["shared_control_guard_method"] = "t03_shared_control_contrasts"
            m_guarded = tmp_path / "same-disease-guarded.json"
            d_guarded = _write_manifest(m_guarded, guarded)
            rc_g, r_g = runner.run_admitted_bundle_check(
                m_guarded,
                d_guarded,
                tmp_path / "out-same-guarded",
            )
            self.assertEqual(rc_g, 0)
            self.assertTrue(r_g["admitted_for_execution"])
            self.assertEqual(len(r_g["shared_control_pairs"]), 1)
            self.assertTrue(r_g["shared_control_pairs"][0]["guarded"])
            self.assertEqual(r_g["violations"], [])

    def test_refuses_existing_bundle_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = tmp_path / "manifest.json"
            digest = _write_manifest(manifest, _valid_manifest())
            out_dir = tmp_path / "out"
            out_dir.mkdir()
            (out_dir / runner.ADMITTED_BUNDLE_RECEIPT_NAME).write_text("{}", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                runner.run_admitted_bundle_check(manifest, digest, out_dir)

    def test_sha256_mismatch_and_invalid_hex_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = tmp_path / "manifest.json"
            _write_manifest(manifest, _valid_manifest())

            rc_bad_hex, receipt_bad_hex = runner.run_admitted_bundle_check(
                manifest,
                "not-hex",
                tmp_path / "out-hex",
            )
            self.assertEqual(rc_bad_hex, 1)
            self.assertFalse(receipt_bad_hex["admitted_for_execution"])
            self.assertIn(
                "invalid_expected_sha256:must_be_64_hex_chars",
                receipt_bad_hex["violations"],
            )

            wrong_sha = "0" * 64
            rc_mismatch, receipt_mismatch = runner.run_admitted_bundle_check(
                manifest,
                wrong_sha,
                tmp_path / "out-mismatch",
            )
            self.assertEqual(rc_mismatch, 1)
            self.assertFalse(receipt_mismatch["admitted_for_execution"])
            self.assertFalse(receipt_mismatch["sha256_matched"])
            self.assertTrue(
                any(v.startswith("sha256_mismatch:") for v in receipt_mismatch["violations"])
            )

    def test_missing_manifest_and_non_finite_json_and_non_object_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            rc_missing, receipt_missing = runner.run_admitted_bundle_check(
                tmp_path / "missing.json",
                "a" * 64,
                tmp_path / "out-missing",
            )
            self.assertEqual(rc_missing, 1)
            self.assertTrue(
                any(
                    v.startswith("manifest_missing_or_unreadable:")
                    for v in receipt_missing["violations"]
                )
            )

            nan_manifest = tmp_path / "nan.json"
            nan_raw = b'{"protocol_hash": "abc", "x": Infinity}'
            nan_manifest.write_bytes(nan_raw)
            rc_nan, receipt_nan = runner.run_admitted_bundle_check(
                nan_manifest,
                hashlib.sha256(nan_raw).hexdigest(),
                tmp_path / "out-nan",
            )
            self.assertEqual(rc_nan, 1)
            self.assertFalse(receipt_nan["strict_json_verified"])
            self.assertTrue(
                any(v.startswith("strict_json_error:") for v in receipt_nan["violations"])
            )

            list_manifest = tmp_path / "list.json"
            list_sha = _write_manifest(list_manifest, ["not", "an", "object"])
            rc_list, receipt_list = runner.run_admitted_bundle_check(
                list_manifest,
                list_sha,
                tmp_path / "out-list",
            )
            self.assertEqual(rc_list, 1)
            self.assertIn("manifest_root_not_object", receipt_list["violations"])

    def test_restricted_clinical_data_rights_and_missing_protocol_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            payload = _valid_manifest()
            payload["protocol_hash"] = "   "
            payload["data_rights"] = "restricted_clinical"
            payload["classification"] = "unclassified_custom"
            payload["contains_clinical_data"] = True
            payload["promotes_t04_results"] = True
            cohorts = payload["cohorts"]
            assert isinstance(cohorts, list)
            first_cohort = cohorts[0]
            assert isinstance(first_cohort, dict)
            first_cohort["data_rights"] = "controlled_dbgap"
            first_cohort["private_data"] = True

            manifest = tmp_path / "restricted.json"
            digest = _write_manifest(manifest, payload)
            rc, receipt = runner.run_admitted_bundle_check(manifest, digest, tmp_path / "out")
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["admitted_for_execution"])
            violations = receipt["violations"]
            self.assertIn("missing_or_invalid_protocol_hash", violations)
            self.assertTrue(any("restricted_data_rights:data_rights" in v for v in violations))
            self.assertTrue(any("non_public_data_rights:classification" in v for v in violations))
            self.assertIn("forbidden_data_flag:contains_clinical_data", violations)
            self.assertTrue(
                any("restricted_data_rights:cohorts[0].data_rights" in v for v in violations)
            )
            self.assertIn("forbidden_data_flag:cohorts[0].private_data", violations)
            self.assertTrue(any("promotion_flag_violation" in v for v in violations))

    def test_cohort_validation_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            empty_payload = _valid_manifest()
            empty_payload["cohorts"] = []
            empty_payload["data_rights"] = None
            m1 = tmp_path / "empty_cohorts.json"
            d1 = _write_manifest(m1, empty_payload)
            rc1, r1 = runner.run_admitted_bundle_check(m1, d1, tmp_path / "out1")
            self.assertEqual(rc1, 1)
            self.assertIn("missing_or_empty_cohorts", r1["violations"])
            self.assertIn(
                "invalid_data_rights:data_rights:must_be_non_empty_string",
                r1["violations"],
            )

            bad_cohorts_payload = _valid_manifest()
            bad_cohorts_payload["cohorts"] = [
                "not_a_dict",
                {
                    "cohort_id": "",
                    "platform": "",
                    "tissue": "",
                    "disease": "",
                    "control_sample_ids": "not_a_list",
                },
                {
                    "cohort_id": "C_DUP",
                    "platform": "EPIC",
                    "tissue": "blood",
                    "control_sample_ids": ["OK_1", ""],
                },
                {
                    "cohort_id": "C_DUP",
                    "platform": "EPIC",
                    "tissue": "blood",
                },
            ]
            m2 = tmp_path / "bad_cohorts.json"
            d2 = _write_manifest(m2, bad_cohorts_payload)
            rc2, r2 = runner.run_admitted_bundle_check(m2, d2, tmp_path / "out2")
            self.assertEqual(rc2, 1)
            v2 = r2["violations"]
            self.assertIn("cohort_not_object:cohorts[0]", v2)
            self.assertIn("missing_cohort_id:cohorts[1]", v2)
            self.assertIn("missing_cohort_platform:cohorts[1]", v2)
            self.assertIn("missing_cohort_tissue:cohorts[1]", v2)
            self.assertIn("missing_cohort_disease:cohorts[1]", v2)
            self.assertIn("invalid_control_sample_ids:cohorts[1]:must_be_list", v2)
            self.assertIn("invalid_control_sample_id:cohorts[2][1]:must_be_non_empty_string", v2)
            self.assertIn("duplicate_cohort_id:cohorts[3]", v2)

    def test_overlapping_shared_controls_cross_disease_unguarded_and_guarded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            unguarded = _valid_manifest()
            cohorts = unguarded["cohorts"]
            assert isinstance(cohorts, list)
            sotos = cohorts[2]
            assert isinstance(sotos, dict)
            sotos["control_sample_ids"] = ["CTRL_A1", "CTRL_S2"]

            m_unguarded = tmp_path / "unguarded.json"
            d_unguarded = _write_manifest(m_unguarded, unguarded)
            rc_u, r_u = runner.run_admitted_bundle_check(
                m_unguarded,
                d_unguarded,
                tmp_path / "out-unguarded",
            )
            self.assertEqual(rc_u, 1)
            self.assertFalse(r_u["admitted_for_execution"])
            self.assertEqual(len(r_u["shared_control_pairs"]), 1)
            self.assertTrue(all(not pair["guarded"] for pair in r_u["shared_control_pairs"]))
            self.assertTrue(any("unguarded_shared_controls:" in v for v in r_u["violations"]))

            guarded = dict(unguarded)
            guarded["shared_control_guard"] = True
            guarded["shared_control_guard_method"] = "t03_shared_control_contrasts"
            m_guarded = tmp_path / "guarded.json"
            d_guarded = _write_manifest(m_guarded, guarded)
            rc_g, r_g = runner.run_admitted_bundle_check(
                m_guarded,
                d_guarded,
                tmp_path / "out-guarded",
            )
            self.assertEqual(rc_g, 0)
            self.assertTrue(r_g["admitted_for_execution"])
            self.assertEqual(len(r_g["shared_control_pairs"]), 1)
            self.assertTrue(all(pair["guarded"] for pair in r_g["shared_control_pairs"]))
            self.assertEqual(r_g["violations"], [])


class TestCliEntrypoint(unittest.TestCase):
    """Test main() CLI subcommand routing and exit codes."""

    def test_main_qualify_and_admitted_bundle_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            buf_q = io.StringIO()
            with contextlib.redirect_stdout(buf_q):
                rc_q = runner.main(
                    ["qualify", "--output-dir", str(tmp_path / "cli-t04"), "--suite", "t04"]
                )
            self.assertEqual(rc_q, 0)
            q_out = runner.loads_strict_json(buf_q.getvalue())
            assert isinstance(q_out, dict)
            self.assertTrue(q_out["all_stages_passed"])

            manifest = tmp_path / "cli-manifest.json"
            digest = _write_manifest(manifest, _valid_manifest())
            buf_ok = io.StringIO()
            with contextlib.redirect_stdout(buf_ok):
                rc_ok = runner.main(
                    [
                        "admitted-bundle-check",
                        "--manifest",
                        str(manifest),
                        "--expected-sha256",
                        digest,
                        "--output-dir",
                        str(tmp_path / "cli-bundle-ok"),
                    ]
                )
            self.assertEqual(rc_ok, 0)
            ok_out = runner.loads_strict_json(buf_ok.getvalue())
            assert isinstance(ok_out, dict)
            self.assertTrue(ok_out["admitted_for_execution"])

            buf_fail = io.StringIO()
            with contextlib.redirect_stdout(buf_fail):
                rc_fail = runner.main(
                    [
                        "admitted-bundle-check",
                        "--manifest",
                        str(manifest),
                        "--expected-sha256",
                        "0" * 64,
                        "--output-dir",
                        str(tmp_path / "cli-bundle-fail"),
                    ]
                )
            self.assertEqual(rc_fail, 1)
            fail_out = runner.loads_strict_json(buf_fail.getvalue())
            assert isinstance(fail_out, dict)
            self.assertFalse(fail_out["admitted_for_execution"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
