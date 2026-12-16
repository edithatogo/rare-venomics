"""Unit and branch-coverage tests for scripts/a05_statistical_mutation_audit.py."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import a05_statistical_mutation_audit as audit  # noqa: E402


class TestA05StatisticalMutationAudit(unittest.TestCase):
    """Verify 12-mutant Wave 5-7 kill fidelity, disk immutability, controls, and CLI."""

    def test_full_isolated_subprocess_suite_on_repo(self) -> None:
        receipt = audit.run_mutation_suite(
            ROOT,
            source_revision=audit.DEFAULT_BASE_REVISION,
            isolate_subprocesses=True,
            timeout_seconds=15.0,
        )
        self.assertEqual(receipt["status"], "passed")
        self.assertTrue(receipt["all_killed"])
        self.assertTrue(receipt["all_bytes_unchanged"])
        self.assertEqual(receipt["total_mutants"], 12)
        self.assertEqual(receipt["killed"], 12)
        self.assertEqual(receipt["survived"], 0)
        self.assertEqual(receipt["errored"], 0)
        self.assertEqual(receipt["kill_rate"], 1.0)
        self.assertEqual(len(receipt["target_modules"]), 6)
        self.assertFalse(receipt["promotes_a05"])
        self.assertFalse(receipt["promotes_milestones"])
        self.assertFalse(receipt["admits_real_cohorts"])
        self.assertEqual(receipt["execution_mode"], "isolated_subprocess_in_memory")
        self.assertEqual(receipt["source_sha256_before"], receipt["source_sha256_after"])
        self.assertLess(receipt["total_elapsed_ms"], 15000.0)
        for row in receipt["mutants"]:
            self.assertTrue(row["bytes_unchanged"])
            self.assertTrue(row["baseline_passed"])
            self.assertTrue(row["mutant_killed"])
            self.assertEqual(row["status"], "killed")
            self.assertEqual(row["anchor_match_count"], 1)
            self.assertEqual(row["target_sha256_before"], row["target_sha256_after"])
            self.assertNotEqual(row["mutated_sha256"], row["target_sha256_before"])
            self.assertTrue(row["kill_reason"])
            self.assertGreaterEqual(row["elapsed_ms"], 0.0)

    def test_full_in_process_suite_on_repo(self) -> None:
        receipt = audit.run_mutation_suite(
            ROOT,
            source_revision=audit.DEFAULT_BASE_REVISION,
            isolate_subprocesses=False,
        )
        self.assertEqual(receipt["execution_mode"], "in_process_in_memory")
        self.assertTrue(receipt["all_killed"])
        self.assertEqual(receipt["killed"], 12)
        self.assertTrue(receipt["all_bytes_unchanged"])

    def test_verify_negative_controls_all_pass(self) -> None:
        controls = audit.verify_negative_controls()
        self.assertTrue(controls["all_controls_passed"])
        self.assertFalse(controls["promotes_a05"])
        self.assertFalse(controls["promotes_milestones"])
        self.assertTrue(controls["controls"]["surviving_mutant_flagged"]["passed"])
        self.assertEqual(controls["controls"]["surviving_mutant_flagged"]["survived"], 1)
        self.assertFalse(controls["controls"]["surviving_mutant_flagged"]["all_killed"])
        self.assertEqual(controls["controls"]["surviving_mutant_flagged"]["exit_code"], 1)
        self.assertTrue(controls["controls"]["invalid_anchor_counts_rejected"]["passed"])
        self.assertEqual(
            controls["controls"]["invalid_anchor_counts_rejected"]["missing_anchor_count"], 0
        )
        self.assertEqual(
            controls["controls"]["invalid_anchor_counts_rejected"]["ambiguous_anchor_count"], 2
        )
        self.assertTrue(controls["controls"]["strict_overwrite_refusal"]["passed"])

    def test_synthetic_control_probe_failure_branch(self) -> None:
        bad_mod = types.ModuleType("_bad_synth")
        bad_mod.__dict__["require_positive"] = lambda _v: True
        with self.assertRaises(AssertionError):
            audit._synthetic_control_probe(bad_mod)

    def test_resolve_target_path_and_mutation_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                audit._resolve_target_path(root, "../escape.py")
            with self.assertRaises(FileNotFoundError):
                audit._resolve_target_path(root, "does_not_exist.py")
        with self.assertRaises(ValueError):
            audit.apply_in_memory_mutation("x = 1", "", "x = 2", mutant_id="m", target_path="t.py")
        with self.assertRaises(ValueError):
            audit.apply_in_memory_mutation(
                "x = 1", "x = 1", "x = 1", mutant_id="m", target_path="t.py"
            )
        with self.assertRaises(audit.AnchorMatchError) as ctx_zero:
            audit.apply_in_memory_mutation(
                "x = 1", "y = 2", "y = 3", mutant_id="m0", target_path="t.py"
            )
        self.assertEqual(ctx_zero.exception.match_count, 0)
        with self.assertRaises(audit.AnchorMatchError) as ctx_two:
            audit.apply_in_memory_mutation(
                "x = 1\nx = 1\n", "x = 1", "x = 2", mutant_id="m2", target_path="t.py"
            )
        self.assertEqual(ctx_two.exception.match_count, 2)

    def test_load_ephemeral_module_error_cleanup(self) -> None:
        mod_name = "_a05_broken_ephemeral_test"
        with self.assertRaises(SyntaxError):
            audit.load_ephemeral_module("def broken(:\n", mod_name, Path("/tmp/fake.py"))
        self.assertNotIn(mod_name, sys.modules)

    def test_evaluate_mutant_in_process_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "sample.py"
            target.write_text("VAL = 10\ndef f():\n    return VAL\n", encoding="utf-8")

            # Baseline probe fails
            spec_base_fail = audit.MutantSpec(
                mutant_id="m_base_fail",
                target_path="sample.py",
                invariant_category="test",
                description="baseline fails",
                before="VAL = 10",
                after="VAL = 20",
                probe_name="p",
            )

            def _failing_probe(_mod: types.ModuleType) -> None:
                raise AssertionError("baseline_broken")

            res_bf = audit.evaluate_mutant_in_process(root, spec_base_fail, _failing_probe)
            self.assertEqual(res_bf["status"], "error")
            self.assertFalse(res_bf["baseline_passed"])
            self.assertEqual(res_bf["kill_reason"], "baseline_probe_failed")

            # Unexpected runtime exception during mutated module execution
            spec_exc = audit.MutantSpec(
                mutant_id="m_runtime_exc",
                target_path="sample.py",
                invariant_category="test",
                description="mutant raises runtime error",
                before="return VAL",
                after="return 1 // 0",
                probe_name="p",
            )

            def _ok_probe(mod: types.ModuleType) -> None:
                if mod.f() != 10:
                    raise AssertionError("")

            res_exc = audit.evaluate_mutant_in_process(root, spec_exc, _ok_probe)
            self.assertEqual(res_exc["status"], "error")
            self.assertFalse(res_exc["mutant_killed"])
            self.assertIn("ZeroDivisionError", res_exc["kill_reason"])

            # Empty AssertionError message falls back to "assertion_failed"
            spec_empty_assert = audit.MutantSpec(
                mutant_id="m_empty_assert",
                target_path="sample.py",
                invariant_category="test",
                description="empty assertion message",
                before="VAL = 10",
                after="VAL = 99",
                probe_name="p",
            )
            res_ea = audit.evaluate_mutant_in_process(root, spec_empty_assert, _ok_probe)
            self.assertEqual(res_ea["status"], "killed")
            self.assertEqual(res_ea["kill_reason"], "assertion_failed")

            # Disk tamper detected fail-closed
            def _tampering_probe(mod: types.ModuleType) -> None:
                if mod.f() != 10:
                    target.write_text("VAL = 10\ndef f():\n    return VAL # tampered\n")
                    raise AssertionError("killed_after_tamper")

            res_tamper = audit.evaluate_mutant_in_process(root, spec_empty_assert, _tampering_probe)
            self.assertFalse(res_tamper["bytes_unchanged"])
            self.assertEqual(res_tamper["status"], "error")
            self.assertFalse(res_tamper["mutant_killed"])
            self.assertEqual(res_tamper["kill_reason"], "target_bytes_changed_on_disk")

    def test_parse_child_payload_validation(self) -> None:
        self.assertIsNone(audit._parse_child_payload("not json"))
        self.assertIsNone(audit._parse_child_payload("[1, 2, 3]"))
        self.assertIsNone(audit._parse_child_payload('{"mutant_id": "x"}'))
        bad_status = {
            "mutant_id": "x",
            "target_path": "p",
            "anchor_match_count": 1,
            "baseline_passed": True,
            "baseline_detail": "passed",
            "mutant_killed": True,
            "status": "unknown_status",
            "kill_reason": "r",
        }
        self.assertIsNone(audit._parse_child_payload(json.dumps(bad_status)))

    def test_execute_mutant_isolated_failure_paths(self) -> None:
        spec = audit.DEFAULT_MUTANTS[0]
        with mock.patch.object(
            subprocess, "run", side_effect=subprocess.TimeoutExpired(cmd=["py"], timeout=1.0)
        ):
            res_to = audit.execute_mutant_isolated(ROOT, spec, timeout_seconds=1.0)
        self.assertEqual(res_to["status"], "error")
        self.assertEqual(res_to["baseline_detail"], "child_timeout")
        self.assertTrue(res_to["bytes_unchanged"])

        fake_fail = subprocess.CompletedProcess(args=["py"], returncode=2, stdout="", stderr="err")
        with mock.patch.object(subprocess, "run", return_value=fake_fail):
            res_rc = audit.execute_mutant_isolated(ROOT, spec)
        self.assertEqual(res_rc["status"], "error")
        self.assertEqual(res_rc["kill_reason"], "child_returncode_2")

        fake_bad_json = subprocess.CompletedProcess(
            args=["py"], returncode=0, stdout="not-json", stderr=""
        )
        with mock.patch.object(subprocess, "run", return_value=fake_bad_json):
            res_bj = audit.execute_mutant_isolated(ROOT, spec)
        self.assertEqual(res_bj["status"], "error")
        self.assertEqual(res_bj["kill_reason"], "child_json_schema_invalid")

        fake_tamper_json = {
            "mutant_id": spec.mutant_id,
            "target_path": spec.target_path,
            "mutated_sha256": "0" * 64,
            "anchor_match_count": 1,
            "bytes_unchanged": False,
            "baseline_passed": True,
            "baseline_detail": "passed",
            "mutant_killed": True,
            "status": "killed",
            "kill_reason": "claimed_kill",
        }
        fake_tamper = subprocess.CompletedProcess(
            args=["py"], returncode=0, stdout=json.dumps(fake_tamper_json), stderr=""
        )
        with mock.patch.object(subprocess, "run", return_value=fake_tamper):
            res_tm = audit.execute_mutant_isolated(ROOT, spec)
        self.assertEqual(res_tm["status"], "error")
        self.assertFalse(res_tm["bytes_unchanged"])
        self.assertEqual(res_tm["kill_reason"], "target_bytes_changed_on_disk")

    def test_run_mutation_suite_input_validation(self) -> None:
        with self.assertRaises(ValueError):
            audit.run_mutation_suite(ROOT, source_revision="not-a-sha")
        with self.assertRaises(ValueError):
            audit.run_mutation_suite(ROOT, timeout_seconds=0.0)
        with self.assertRaises(ValueError):
            audit.run_mutation_suite(ROOT, specs=[])
        bad_spec = audit.MutantSpec(
            mutant_id="m_unknown_probe",
            target_path="scripts/t03_shared_control_contrasts.py",
            invariant_category="test",
            description="missing probe",
            before="DEFAULT_ALPHA = 0.05",
            after="DEFAULT_ALPHA = 0.10",
            probe_name="nonexistent_probe_xyz",
        )
        with self.assertRaises(KeyError):
            audit.run_mutation_suite(ROOT, specs=[bad_spec], isolate_subprocesses=False)
        with self.assertRaises(KeyError):
            audit.run_mutation_suite(ROOT, specs=[bad_spec], isolate_subprocesses=True)
        with self.assertRaises(ValueError):
            audit.run_mutation_suite(
                ROOT,
                specs=[audit.DEFAULT_MUTANTS[0]],
                probes=audit.PROBE_REGISTRY,
                isolate_subprocesses=True,
            )

    def test_cli_subcommands_and_overwrite_refusal(self) -> None:
        # child subcommand: valid and unknown
        out = io.StringIO()
        with redirect_stdout(out):
            rc_child = audit.main(
                [
                    "child",
                    "--repo-root",
                    str(ROOT),
                    "--mutant-id",
                    "t03_bh_full_family_denominator",
                ]
            )
        self.assertEqual(rc_child, 0)
        child_data = json.loads(out.getvalue())
        self.assertEqual(child_data["status"], "killed")

        err = io.StringIO()
        with redirect_stderr(err):
            rc_unknown = audit.main(
                ["child", "--repo-root", str(ROOT), "--mutant-id", "unknown_mutant_id"]
            )
        self.assertEqual(rc_unknown, 2)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # verify-controls CLI without output, with output, overwrite refusal, and overwrite
            ctrl_out = tmp_path / "controls.json"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(audit.main(["verify-controls"]), 0)
                self.assertEqual(audit.main(["verify-controls", "--output", str(ctrl_out)]), 0)
            self.assertTrue(ctrl_out.is_file())
            with redirect_stderr(io.StringIO()):
                self.assertEqual(audit.main(["verify-controls", "--output", str(ctrl_out)]), 1)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    audit.main(["verify-controls", "--output", str(ctrl_out), "--overwrite"]), 0
                )

            # run CLI with --in-process, fresh output, overwrite refusal, and --overwrite
            run_out = tmp_path / "receipt.json"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    audit.main(
                        [
                            "run",
                            "--repo-root",
                            str(ROOT),
                            "--in-process",
                            "--output",
                            str(run_out),
                        ]
                    ),
                    0,
                )
            with redirect_stderr(io.StringIO()):
                self.assertEqual(
                    audit.main(
                        [
                            "run",
                            "--repo-root",
                            str(ROOT),
                            "--in-process",
                            "--output",
                            str(run_out),
                        ]
                    ),
                    1,
                )
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    audit.main(
                        [
                            "run",
                            "--repo-root",
                            str(ROOT),
                            "--in-process",
                        ]
                    ),
                    0,
                )

    def test_isolated_mode_executes_exact_custom_spec_reusing_mutant_id(self) -> None:
        """Reproduce Codex P2 counterexample: custom spec reusing canonical mutant_id."""
        base = audit.DEFAULT_MUTANTS[0]
        harmless_spec = audit.MutantSpec(
            mutant_id=base.mutant_id,
            target_path=base.target_path,
            invariant_category=base.invariant_category,
            description="Harmless comment mutation reusing canonical mutant_id.",
            before=base.before,
            after=base.before + "  # harmless comment",
            probe_name=base.probe_name,
        )
        receipt = audit.run_mutation_suite(
            ROOT,
            source_revision=audit.DEFAULT_BASE_REVISION,
            specs=[harmless_spec],
            isolate_subprocesses=True,
            timeout_seconds=15.0,
        )
        self.assertEqual(receipt["execution_mode"], "isolated_subprocess_in_memory")
        self.assertEqual(receipt["total_mutants"], 1)
        self.assertEqual(receipt["killed"], 0)
        self.assertEqual(receipt["survived"], 1)
        self.assertEqual(receipt["errored"], 0)
        self.assertFalse(receipt["all_killed"])
        self.assertEqual(receipt["status"], "failed")
        self.assertTrue(receipt["all_bytes_unchanged"])
        row = receipt["mutants"][0]
        self.assertEqual(row["mutant_id"], base.mutant_id)
        self.assertEqual(row["status"], "survived")
        self.assertFalse(row["mutant_killed"])
        self.assertTrue(row["baseline_passed"])
        self.assertEqual(row["anchor_match_count"], 1)

    def test_mutant_spec_json_validation_and_child_cli(self) -> None:
        base = audit.DEFAULT_MUTANTS[0]
        valid_payload = json.dumps(audit._mutant_spec_to_dict(base), sort_keys=True)
        parsed = audit._parse_mutant_spec_json(valid_payload)
        self.assertEqual(parsed, base)

        with self.assertRaises(ValueError):
            audit._parse_mutant_spec_json("not-json")
        with self.assertRaises(ValueError):
            audit._parse_mutant_spec_json("[1, 2, 3]")
        with self.assertRaises(ValueError):
            audit._parse_mutant_spec_json('{"mutant_id": "x"}')
        bad_field_dict = dict(audit._mutant_spec_to_dict(base))
        bad_field_payload = json.dumps({**bad_field_dict, "after": 123})
        with self.assertRaises(ValueError):
            audit._parse_mutant_spec_json(bad_field_payload)

        out = io.StringIO()
        with redirect_stdout(out):
            rc_spec = audit.main(
                [
                    "child",
                    "--repo-root",
                    str(ROOT),
                    "--mutant-spec-json",
                    valid_payload,
                ]
            )
        self.assertEqual(rc_spec, 0)
        self.assertEqual(json.loads(out.getvalue())["status"], "killed")

        err_bad = io.StringIO()
        with redirect_stderr(err_bad):
            rc_bad_json = audit.main(
                [
                    "child",
                    "--repo-root",
                    str(ROOT),
                    "--mutant-spec-json",
                    "{bad-json",
                ]
            )
        self.assertEqual(rc_bad_json, 2)

        bad_probe_payload = json.dumps({**bad_field_dict, "probe_name": "no_such_probe"})
        err_probe = io.StringIO()
        with redirect_stderr(err_probe):
            rc_bad_probe = audit.main(
                [
                    "child",
                    "--repo-root",
                    str(ROOT),
                    "--mutant-spec-json",
                    bad_probe_payload,
                ]
            )
        self.assertEqual(rc_bad_probe, 2)

    def test_render_qualification_readme_md013_and_structure(self) -> None:
        receipt = audit.run_mutation_suite(
            ROOT,
            source_revision=audit.DEFAULT_BASE_REVISION,
            isolate_subprocesses=False,
        )
        readme = audit.render_qualification_readme(receipt, observed_date="2026-12-15")
        self.assertNotIn("\r", readme)
        self.assertTrue(readme.endswith("\n"))
        self.assertFalse(readme.endswith("\n\n"))
        lines = readme.splitlines()
        self.assertLessEqual(max(len(line) for line in lines), 80)
        self.assertFalse(any("||" in line for line in lines))
        for spec in audit.DEFAULT_MUTANTS:
            self.assertIn(f"`{spec.mutant_id}`", readme)


if __name__ == "__main__":
    unittest.main()
