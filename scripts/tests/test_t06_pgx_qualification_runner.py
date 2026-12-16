#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline unit tests for scripts/t06_pgx_qualification_runner.py."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t06_genotype_toxin_contract as gt_contract  # noqa: E402
import t06_pgx_qualification_runner as runner  # noqa: E402


def _write_manifest(directory: Path, name: str, raw_text: str) -> tuple[Path, str]:
    path = directory / name
    path.write_text(raw_text, encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return path, digest


def _valid_manifest_payload() -> dict[str, object]:
    return {
        "schema_version": 1,
        "manifest_id": "t06-aggregate-demo-2026-12-16",
        "record_level": "aggregate",
        "access_class": "public_aggregate",
        "scope": "aggregate CPIC allele frequency benchmark only",
        "promotes_t06_results": False,
        "promotes_scientific_milestone": False,
        "safety_prohibitions": {
            "personal_genotype_upload_prohibited": True,
            "clinical_advice_prohibited": True,
            "toxin_activity_prediction_prohibited": True,
        },
        "notes": ["public summary counts"],
    }


def _valid_aggregate_contract() -> dict[str, object]:
    return {
        "schema_version": 1,
        "contract_id": "t06-04-aggregate-demo",
        "protocol_version": "2026-12-15",
        "base_revision": "1d522fd257af9602996a8298ee73da4034fbba69",
        "reference_build": "GRCh38",
        "aggregation_level": "population_aggregate",
        "individual_genotypes_present": False,
        "clinical_treatment_advice_emitted": False,
        "toxin_activity_prediction": False,
        "toxin_binding_or_design": False,
        "toxin_molecular_integration": False,
        "promotes_t06_results": False,
        "promotes_t06_susceptibility": False,
        "admits_real_cohorts": False,
        "declared_disposition": "held_pending_linked_data",
        "requested_execution_state": "pre_registration_only",
        "narrative_summary": "aggregate public benchmark pre-registration",
        "prerequisites": {
            "v01_clinical_admission_status": "held",
            "v02_taxonomy_admission_status": "held",
            "n0_gate_status": "held",
            "n1_gate_status": "held",
            "institutional_gate_status": "held",
        },
        "linked_data_status": {
            "linked_human_genotype_present": False,
            "linked_exposure_present": False,
            "linked_clinical_outcome_present": False,
            "independent_functional_observations_present": False,
        },
        "pinned_artifacts": [],
        "pathway_contrasts": [],
    }


class TestStrictJsonAndHelpers(unittest.TestCase):
    def test_parse_strict_json_accepts_valid_and_rejects_non_finite(self) -> None:
        parsed = runner.parse_strict_json('{"ok": true, "n": 1.5}')
        self.assertEqual(parsed, {"ok": True, "n": 1.5})
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.assertRaises(ValueError):
                runner.parse_strict_json(f'{{"value": {token}}}')

    def test_dump_strict_json_rejects_nan(self) -> None:
        with self.assertRaises(ValueError):
            runner.dump_strict_json({"bad": float("nan")})

    def test_is_truthy_payload_handles_all_types(self) -> None:
        self.assertTrue(runner._is_truthy_payload(True))
        self.assertFalse(runner._is_truthy_payload(False))
        self.assertFalse(runner._is_truthy_payload(None))
        self.assertFalse(runner._is_truthy_payload(""))
        self.assertTrue(runner._is_truthy_payload("data"))
        self.assertFalse(runner._is_truthy_payload([]))
        self.assertTrue(runner._is_truthy_payload(["item"]))
        self.assertFalse(runner._is_truthy_payload({}))
        self.assertTrue(runner._is_truthy_payload({"k": "v"}))
        self.assertTrue(runner._is_truthy_payload(1))

    def test_resolve_nested_bool_true_handles_non_dict_and_missing_keys(self) -> None:
        self.assertFalse(runner._resolve_nested_bool_true(None, ("all_checks_passed",)))
        self.assertFalse(runner._resolve_nested_bool_true({}, ("all_checks_passed",)))
        self.assertFalse(
            runner._resolve_nested_bool_true(
                {"checks_summary": {"all_checks_passed": False}},
                ("checks_summary", "all_checks_passed"),
            )
        )
        self.assertTrue(
            runner._resolve_nested_bool_true(
                {"checks_summary": {"all_checks_passed": True}},
                ("checks_summary", "all_checks_passed"),
            )
        )


class TestQualifySuites(unittest.TestCase):
    def test_qualify_replay_qc_happy_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            rc, receipt = runner.run_qualify(output_dir=out_dir, suite="replay_qc")
            self.assertEqual(rc, 0)
            self.assertTrue(receipt["all_stages_passed"])
            self.assertEqual(receipt["suite"], "replay_qc")
            self.assertEqual([s["stage"] for s in receipt["stages"]], ["pgx_replay_qc"])
            self.assertFalse(receipt["promotes_t06_results"])
            self.assertFalse(receipt["promotes_scientific_milestone"])
            self.assertEqual(
                receipt["safety_prohibitions"],
                {
                    "personal_genotype_upload_prohibited": True,
                    "clinical_advice_prohibited": True,
                    "toxin_activity_prediction_prohibited": True,
                },
            )
            receipt_file = out_dir / "t06-pgx-qualification-receipt.json"
            self.assertTrue(receipt_file.is_file())
            loaded = runner.parse_strict_json(receipt_file.read_text(encoding="utf-8"))
            self.assertEqual(loaded, receipt)

    def test_qualify_resolves_relative_output_dir_outside_repo_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp).resolve()
            prev_cwd = Path.cwd()
            try:
                os.chdir(tmp_path)
                rc, receipt = runner.run_qualify(output_dir=Path("rel_out"), suite="replay_qc")
            finally:
                os.chdir(prev_cwd)
            self.assertEqual(rc, 0)
            self.assertTrue(receipt["all_stages_passed"])
            self.assertTrue((tmp_path / "rel_out" / "t06-pgx-qualification-receipt.json").is_file())
            self.assertFalse((REPO_ROOT / "rel_out").exists())

    def test_qualify_contracts_happy_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            rc, receipt = runner.run_qualify(output_dir=out_dir, suite="contracts")
            self.assertEqual(rc, 0)
            self.assertTrue(receipt["all_stages_passed"])
            self.assertEqual(
                [s["stage"] for s in receipt["stages"]],
                ["complement_pgx_contract", "genotype_toxin_contract"],
            )

    def test_qualify_identifiability_happy_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            rc, receipt = runner.run_qualify(output_dir=out_dir, suite="identifiability")
            self.assertEqual(rc, 0)
            self.assertTrue(receipt["all_stages_passed"])
            self.assertEqual(
                [s["stage"] for s in receipt["stages"]],
                ["kinetic_identifiability", "susceptibility_feasibility"],
            )

    def test_qualify_all_happy_path_via_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out_all"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = runner.main(["qualify", "--output-dir", str(out_dir), "--suite", "all"])
            self.assertEqual(rc, 0)
            receipt = json.loads(buf.getvalue())
            self.assertTrue(receipt["all_stages_passed"])
            self.assertEqual(len(receipt["stages"]), 5)
            for stage in receipt["stages"]:
                self.assertTrue(stage["passed"])
                self.assertGreater(stage["json_files_verified"], 0)
                self.assertGreater(stage["artifact_count"], 0)
                for art in stage["artifacts"]:
                    self.assertEqual(len(art["sha256"]), 64)
                    self.assertGreater(art["bytes"], 0)

    def test_qualify_rejects_preexisting_stage_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            (out_dir / "pgx_replay_qc").mkdir(parents=True)
            rc, receipt = runner.run_qualify(output_dir=out_dir, suite="replay_qc")
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["all_stages_passed"])
            self.assertIn("stage_dir_exists:pgx_replay_qc", receipt["stages"][0]["violations"])

    def test_qualify_handles_subprocess_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            fake = subprocess.CompletedProcess(
                args=["python"], returncode=2, stdout="", stderr="err"
            )
            with mock.patch.object(runner.subprocess, "run", return_value=fake):
                rc, receipt = runner.run_qualify(output_dir=out_dir, suite="replay_qc")
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["all_stages_passed"])
            self.assertEqual(receipt["stages"][0]["returncode"], 2)
            self.assertIn(
                "stage_nonzero_exit:pgx_replay_qc:2",
                receipt["stages"][0]["violations"],
            )

    def test_qualify_handles_timeout_and_os_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_timeout = Path(tmp) / "out_timeout"
            with mock.patch.object(
                runner.subprocess,
                "run",
                side_effect=subprocess.TimeoutExpired(cmd=["python"], timeout=1),
            ):
                rc, receipt = runner.run_qualify(
                    output_dir=out_timeout,
                    suite="replay_qc",
                    timeout_seconds=1,
                )
            self.assertEqual(rc, 1)
            self.assertEqual(receipt["stages"][0]["returncode"], 124)
            self.assertIn("stage_timeout:pgx_replay_qc", receipt["stages"][0]["violations"])

            out_oserr = Path(tmp) / "out_oserr"
            with mock.patch.object(
                runner.subprocess,
                "run",
                side_effect=OSError("exec failed"),
            ):
                rc2, receipt2 = runner.run_qualify(output_dir=out_oserr, suite="replay_qc")
            self.assertEqual(rc2, 1)
            self.assertEqual(receipt2["stages"][0]["returncode"], 127)
            self.assertIn(
                "stage_os_error:pgx_replay_qc:OSError",
                receipt2["stages"][0]["violations"],
            )

    def test_qualify_rejects_non_finite_json_in_stage_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"

            def fake_run(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
                stage_dir = out_dir / "pgx_replay_qc"
                stage_dir.mkdir(parents=True, exist_ok=True)
                (stage_dir / "bad.json").write_text('{"score": NaN}\n', encoding="utf-8")
                return subprocess.CompletedProcess(
                    args=argv, returncode=0, stdout="not-json", stderr=""
                )

            with mock.patch.object(runner.subprocess, "run", side_effect=fake_run):
                rc, receipt = runner.run_qualify(output_dir=out_dir, suite="replay_qc")
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["all_stages_passed"])
            self.assertIn(
                "strict_json_error:pgx_replay_qc/bad.json",
                receipt["stages"][0]["violations"],
            )
            self.assertIn(
                "no_json_artifacts_emitted:pgx_replay_qc",
                receipt["stages"][0]["violations"],
            )
            self.assertIn(
                "authoritative_result_failed:pgx_replay_qc:__stdout__:all_passed",
                receipt["stages"][0]["violations"],
            )

    def test_qualify_rejects_zero_exit_complement_stage_with_all_checks_passed_false(self) -> None:
        """P1 regression: CLI exit 0 with all_checks_passed=false must fail qualification."""
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp).resolve() / "out"

            def fake_run(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
                if "t06_complement_pgx_contract.py" in argv[1]:
                    stage_dir = out_dir / "complement_pgx_contract"
                    stage_dir.mkdir(parents=True, exist_ok=True)
                    receipt_payload = {
                        "all_checks_passed": False,
                        "promotes_t06": False,
                        "personal_genotype_blocked": True,
                        "clinical_advice_blocked": True,
                        "toxin_design_blocked": True,
                        "scenarios": {
                            "non_independent_cpic_clinpgx_dedup": {"passed": False},
                        },
                    }
                    review_payload = {
                        "checks_summary": {"all_checks_passed": False},
                        "governance": {
                            "promotes_t06": False,
                            "personal_genotype_blocked": True,
                            "clinical_advice_blocked": True,
                            "toxin_design_blocked": True,
                        },
                    }
                    (stage_dir / "receipt.json").write_text(
                        json.dumps(receipt_payload), encoding="utf-8"
                    )
                    (stage_dir / "review.json").write_text(
                        json.dumps(review_payload), encoding="utf-8"
                    )
                    return subprocess.CompletedProcess(
                        args=argv, returncode=0, stdout="", stderr=""
                    )
                stage_dir = out_dir / "genotype_toxin_contract"
                stage_dir.mkdir(parents=True, exist_ok=True)
                ok_receipt = {
                    "all_checks_passed": True,
                    "promotes_t06_results": False,
                    "controls_verification": {"all_controls_passed": True},
                    "repo_audit": {"audit_passed": True},
                    "safety_boundaries": {
                        "personal_genotype_upload_blocked": True,
                        "clinical_treatment_advice_blocked": True,
                        "toxin_molecular_prediction_or_design_blocked": True,
                    },
                }
                ok_review = {
                    "checks_summary": {"all_checks_passed": True, "repo_audit_passed": True},
                    "governance": {"promotes_t06_results": False},
                }
                (stage_dir / "receipt.json").write_text(json.dumps(ok_receipt), encoding="utf-8")
                (stage_dir / "review.json").write_text(json.dumps(ok_review), encoding="utf-8")
                return subprocess.CompletedProcess(args=argv, returncode=0, stdout="", stderr="")

            with mock.patch.object(runner.subprocess, "run", side_effect=fake_run):
                rc, receipt = runner.run_qualify(output_dir=out_dir, suite="contracts")
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["all_stages_passed"])
            comp = receipt["stages"][0]
            self.assertEqual(comp["stage"], "complement_pgx_contract")
            self.assertEqual(comp["returncode"], 0)
            self.assertFalse(comp["passed"])
            self.assertIn(
                "qualification_check_failed:complement_pgx_contract/receipt.json:all_checks_passed",
                comp["violations"],
            )
            self.assertIn(
                "authoritative_result_failed:complement_pgx_contract:receipt.json:all_checks_passed",
                comp["violations"],
            )
            self.assertIn(
                "authoritative_result_failed:complement_pgx_contract:review.json:checks_summary.all_checks_passed",
                comp["violations"],
            )
            self.assertTrue(receipt["stages"][1]["passed"])

    def test_qualify_rejects_promotion_flag_disabled_safety_and_stdout_false(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"

            def fake_run(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
                stage_dir = out_dir / "pgx_replay_qc"
                stage_dir.mkdir(parents=True, exist_ok=True)
                payload = {
                    "promotes_t06_results": True,
                    "personal_genotype_blocked": False,
                    "safety_boundaries": [123, "unrelated note"],
                    "nested": [{"promotes_scientific_milestone": True}],
                }
                (stage_dir / "receipt.json").write_text(json.dumps(payload), encoding="utf-8")
                (stage_dir / "note.txt").write_text("plain text", encoding="utf-8")
                return subprocess.CompletedProcess(
                    args=argv,
                    returncode=0,
                    stdout='{"all_passed": false}\n',
                    stderr="",
                )

            with mock.patch.object(runner.subprocess, "run", side_effect=fake_run):
                rc, receipt = runner.run_qualify(output_dir=out_dir, suite="replay_qc")
            self.assertEqual(rc, 1)
            violations = receipt["stages"][0]["violations"]
            self.assertIn(
                "promotion_flag_violation:pgx_replay_qc/receipt.json:promotes_t06_results",
                violations,
            )
            self.assertIn(
                "promotion_flag_violation:pgx_replay_qc/receipt.json:nested[0].promotes_scientific_milestone",
                violations,
            )
            self.assertIn(
                "safety_posture_violation:pgx_replay_qc/receipt.json:personal_genotype_blocked",
                violations,
            )
            self.assertIn(
                "missing_safety_posture:pgx_replay_qc:personal_genotype_upload_prohibited",
                violations,
            )
            self.assertIn(
                "authoritative_result_failed:pgx_replay_qc:__stdout__:all_passed",
                violations,
            )


class TestAdmittedAggregateCheck(unittest.TestCase):
    def test_valid_public_aggregate_manifest_admitted_via_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            payload = _valid_manifest_payload()
            payload["aggregate_contract"] = _valid_aggregate_contract()
            raw = runner.dump_strict_json(payload)
            manifest_path, digest = _write_manifest(tmp_path, "manifest.json", raw)
            out_dir = tmp_path / "out"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = runner.main(
                    [
                        "admitted-aggregate-check",
                        "--manifest",
                        str(manifest_path),
                        "--expected-sha256",
                        digest.upper(),
                        "--output-dir",
                        str(out_dir),
                    ]
                )
            self.assertEqual(rc, 0)
            receipt = json.loads(buf.getvalue())
            self.assertTrue(receipt["admitted_for_hosted_execution"])
            self.assertTrue(receipt["sha256_matched"])
            self.assertEqual(receipt["violations"], [])
            self.assertFalse(receipt["promotes_t06_results"])
            self.assertFalse(receipt["promotes_scientific_milestone"])
            self.assertTrue((out_dir / "t06-pgx-admitted-aggregate-receipt.json").is_file())

    def test_minimal_valid_manifest_without_optional_blocks_admitted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            payload = {
                "schema_version": 1,
                "record_level": "aggregate",
                "access_class": "public",
            }
            manifest_path, digest = _write_manifest(
                tmp_path, "minimal.json", runner.dump_strict_json(payload)
            )
            rc, receipt = runner.run_admitted_aggregate_check(
                manifest_path=manifest_path,
                expected_sha256=digest,
                output_dir=tmp_path / "out",
            )
            self.assertEqual(rc, 0)
            self.assertTrue(receipt["admitted_for_hosted_execution"])

    def test_rejects_closed_schema_per_person_people_diplotypes_payload(self) -> None:
        """P1 regression: mirrors negative_closed_schema_per_person_payload from T06.04."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            payload = _valid_manifest_payload()
            payload["people"] = [{"id": "P1", "diplotype": "CYP2D6 *1/*4"}]
            manifest_path, digest = _write_manifest(
                tmp_path, "per_person.json", runner.dump_strict_json(payload)
            )
            rc, receipt = runner.run_admitted_aggregate_check(
                manifest_path=manifest_path,
                expected_sha256=digest,
                output_dir=tmp_path / "out",
            )
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["admitted_for_hosted_execution"])
            self.assertIn("closed_schema_unexpected_key:root.people", receipt["violations"])
            self.assertIn(
                f"issue117_safety_gate_rejected:{gt_contract.PROHIBITION_PERSONAL_GENOTYPE}:root.people",
                receipt["violations"],
            )

    def test_rejects_closed_schema_invalid_nested_blocks_and_contract_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bad_types = _valid_manifest_payload()
            bad_types["safety_prohibitions"] = "yes"
            bad_types["notes"] = [{"hidden_id": "P1"}]
            bad_types["aggregate_contract"] = "not-a-dict"
            p1, d1 = _write_manifest(tmp_path, "bad_types.json", runner.dump_strict_json(bad_types))
            rc1, r1 = runner.run_admitted_aggregate_check(p1, d1, tmp_path / "out1")
            self.assertEqual(rc1, 1)
            self.assertIn("closed_schema_invalid_type:root.safety_prohibitions", r1["violations"])
            self.assertIn("closed_schema_invalid_type:root.notes", r1["violations"])
            self.assertIn("closed_schema_invalid_type:root.aggregate_contract", r1["violations"])

            bad_nested = _valid_manifest_payload()
            bad_nested["safety_prohibitions"] = {
                "personal_genotype_upload_prohibited": True,
                "unexpected_flag": True,
            }
            bad_contract = _valid_aggregate_contract()
            bad_contract["people"] = [{"id": "P1", "diplotype": "CYP2D6 *1/*4"}]
            bad_nested["aggregate_contract"] = bad_contract
            p2, d2 = _write_manifest(
                tmp_path, "bad_nested.json", runner.dump_strict_json(bad_nested)
            )
            rc2, r2 = runner.run_admitted_aggregate_check(p2, d2, tmp_path / "out2")
            self.assertEqual(rc2, 1)
            self.assertIn(
                "closed_schema_unexpected_key:root.safety_prohibitions.unexpected_flag",
                r2["violations"],
            )
            self.assertIn(
                f"closed_aggregate_contract_rejected:{gt_contract.PROHIBITION_PERSONAL_GENOTYPE}:root.people",
                r2["violations"],
            )

    def test_sha256_mismatch_and_invalid_hex_and_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path, _digest = _write_manifest(
                tmp_path, "manifest.json", runner.dump_strict_json(_valid_manifest_payload())
            )
            rc_mismatch, receipt_mismatch = runner.run_admitted_aggregate_check(
                manifest_path=manifest_path,
                expected_sha256="0" * 64,
                output_dir=tmp_path / "out_mismatch",
            )
            self.assertEqual(rc_mismatch, 1)
            self.assertFalse(receipt_mismatch["admitted_for_hosted_execution"])
            self.assertIn("sha256_mismatch", receipt_mismatch["violations"])

            rc_hex, receipt_hex = runner.run_admitted_aggregate_check(
                manifest_path=manifest_path,
                expected_sha256="not-a-valid-hex",
                output_dir=tmp_path / "out_hex",
            )
            self.assertEqual(rc_hex, 1)
            self.assertIn("invalid_expected_sha256", receipt_hex["violations"])

            rc_missing, receipt_missing = runner.run_admitted_aggregate_check(
                manifest_path=tmp_path / "missing.json",
                expected_sha256="a" * 64,
                output_dir=tmp_path / "out_missing",
            )
            self.assertEqual(rc_missing, 1)
            self.assertIn("manifest_not_found", receipt_missing["violations"])
            self.assertIsNone(receipt_missing["actual_sha256"])

    def test_rejects_non_finite_json_and_non_object_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            nan_path, nan_digest = _write_manifest(
                tmp_path, "nan.json", '{"record_level": "aggregate", "x": Infinity}\n'
            )
            rc_nan, receipt_nan = runner.run_admitted_aggregate_check(
                manifest_path=nan_path,
                expected_sha256=nan_digest,
                output_dir=tmp_path / "out_nan",
            )
            self.assertEqual(rc_nan, 1)
            self.assertIn("strict_json_error", receipt_nan["violations"])

            list_path, list_digest = _write_manifest(tmp_path, "list.json", '["aggregate"]\n')
            rc_list, receipt_list = runner.run_admitted_aggregate_check(
                manifest_path=list_path,
                expected_sha256=list_digest,
                output_dir=tmp_path / "out_list",
            )
            self.assertEqual(rc_list, 1)
            self.assertIn("manifest_root_must_be_object", receipt_list["violations"])

    def test_rejects_personal_genotype_payload_and_scope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            payload = _valid_manifest_payload()
            payload["record_level"] = "individual"
            payload["contains_personal_genotype"] = True
            payload["scope"] = "individual genotype upload benchmark"
            manifest_path, digest = _write_manifest(
                tmp_path, "personal.json", runner.dump_strict_json(payload)
            )
            rc, receipt = runner.run_admitted_aggregate_check(
                manifest_path=manifest_path,
                expected_sha256=digest,
                output_dir=tmp_path / "out",
            )
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["admitted_for_hosted_execution"])
            self.assertIn("prohibition_1_record_level_not_aggregate", receipt["violations"])
            self.assertIn(
                "prohibition_1_personal_genotype:contains_personal_genotype",
                receipt["violations"],
            )
            self.assertIn("prohibition_1_personal_genotype_scope:scope", receipt["violations"])

    def test_rejects_clinical_advice_flags_and_scope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            payload = _valid_manifest_payload()
            payload["clinical_dosing_recommendation"] = "reduce dose by 50%"
            payload["scope"] = "clinical dosing recommendation engine"
            manifest_path, digest = _write_manifest(
                tmp_path, "clinical.json", runner.dump_strict_json(payload)
            )
            rc, receipt = runner.run_admitted_aggregate_check(
                manifest_path=manifest_path,
                expected_sha256=digest,
                output_dir=tmp_path / "out",
            )
            self.assertEqual(rc, 1)
            self.assertIn(
                "prohibition_2_clinical_advice:clinical_dosing_recommendation",
                receipt["violations"],
            )
            self.assertIn("prohibition_2_clinical_advice_scope:scope", receipt["violations"])

    def test_rejects_toxin_activity_prediction_and_generative_design(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            payload = _valid_manifest_payload()
            payload["toxin_binding_prediction"] = True
            payload["purpose"] = "toxin binding prediction and generative toxin design"
            manifest_path, digest = _write_manifest(
                tmp_path, "toxin.json", runner.dump_strict_json(payload)
            )
            rc, receipt = runner.run_admitted_aggregate_check(
                manifest_path=manifest_path,
                expected_sha256=digest,
                output_dir=tmp_path / "out",
            )
            self.assertEqual(rc, 1)
            self.assertIn(
                "prohibition_3_toxin_prediction:toxin_binding_prediction",
                receipt["violations"],
            )
            self.assertIn("prohibition_3_toxin_prediction_scope:purpose", receipt["violations"])

    def test_rejects_restricted_access_promotion_and_disabled_prohibitions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            payload = _valid_manifest_payload()
            payload["access_class"] = "restricted_human"
            payload["restricted_human_data"] = True
            payload["promotes_t06_results"] = True
            payload["safety_prohibitions"] = {
                "personal_genotype_upload_prohibited": False,
                "clinical_advice_prohibited": True,
                "toxin_activity_prediction_prohibited": True,
            }
            manifest_path, digest = _write_manifest(
                tmp_path, "restricted.json", runner.dump_strict_json(payload)
            )
            rc, receipt = runner.run_admitted_aggregate_check(
                manifest_path=manifest_path,
                expected_sha256=digest,
                output_dir=tmp_path / "out",
            )
            self.assertEqual(rc, 1)
            self.assertIn("restricted_or_non_public_access_class", receipt["violations"])
            self.assertIn(
                "restricted_human_access_rejected:restricted_human_data",
                receipt["violations"],
            )
            self.assertIn("promotion_flag_rejected:promotes_t06_results", receipt["violations"])
            self.assertIn(
                "safety_prohibition_disabled:safety_prohibitions.personal_genotype_upload_prohibited",
                receipt["violations"],
            )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
