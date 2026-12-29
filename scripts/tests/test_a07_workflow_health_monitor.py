#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for scripts/a07_workflow_health_monitor.py."""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import a07_workflow_health_monitor as mon  # noqa: E402

PINNED_HARDEN = "step-security/harden-runner@a0aec960f8e7f7f2a0335a089fb53d28a4bedeab"
PINNED_CHECKOUT = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"
PINNED_SETUP_PY = "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0"


def _write_workflow(repo_root: Path, filename: str, content: str) -> Path:
    wf_dir = repo_root / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    target = wf_dir / filename
    target.write_text(content, encoding="utf-8")
    return target


def _write_stub_a07_audit(repo_root: Path, body: str) -> Path:
    scripts_dir = repo_root / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    target = scripts_dir / "a07_ops_telemetry_audit.py"
    target.write_text(body, encoding="utf-8")
    return target


def _valid_a07_payload() -> dict[str, object]:
    return {
        "schema_version": 1,
        "promotes_a07": False,
        "admits_real_cohorts": False,
        "timestamp_proxy_is_not_mttr": True,
        "timestamp_proxy_is_not_queue_cpu": True,
        "workflow_budget_audit": {
            "budget_violation_count": 0,
            "advisory_finding_count": 0,
            "timeout_audit": {
                "unbounded_timeout_jobs": 0,
                "excessive_timeout_jobs": 0,
                "invalid_timeout_jobs": 0,
            },
            "artifact_retention_audit": {"retention_violations": 0},
            "cron_schedule_audit": {"utc_collision_count": 0},
        },
    }


def _clean_workflow_yaml() -> str:
    return (
        "name: Clean sample\n"
        "on:\n"
        "  push:\n"
        "    branches: [main]\n"
        "permissions:\n"
        "  contents: read\n"
        "jobs:\n"
        "  check:\n"
        "    runs-on: ubuntu-24.04\n"
        "    timeout-minutes: 10\n"
        "    permissions:\n"
        "      contents: read\n"
        "    steps:\n"
        f"      - uses: {PINNED_HARDEN}\n"
        "        with:\n"
        "          egress-policy: audit\n"
        f"      - uses: {PINNED_CHECKOUT}\n"
        "        with:\n"
        "          persist-credentials: false\n"
        "      - name: Run script\n"
        "        run: |\n"
        "          echo 'safe'\n"
    )


class TestRealRepoAudit(unittest.TestCase):
    """Verify audit-workflows --check passes on the real repository."""

    def test_real_repo_audit_workflows_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            rc = mon.main(
                [
                    "audit-workflows",
                    "--repo-root",
                    str(REPO_ROOT),
                    "--output-dir",
                    str(out_dir),
                    "--check",
                ]
            )
            self.assertEqual(rc, 0)
            receipt_path = out_dir / mon.WORKFLOW_HEALTH_RECEIPT_NAME
            report_path = out_dir / mon.WORKFLOW_HEALTH_REPORT_NAME
            self.assertTrue(receipt_path.is_file())
            self.assertTrue(report_path.is_file())

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertGreaterEqual(receipt["workflows_scanned"], 43)
            self.assertEqual(receipt["hard_violation_count"], 0)
            self.assertTrue(receipt["all_checks_passed"])
            self.assertFalse(receipt["promotes_a07"])
            self.assertFalse(receipt["promotes_scientific_milestone"])
            self.assertEqual(receipt["a07_telemetry_stage"]["status"], "passed")
            self.assertTrue(receipt["a07_telemetry_stage"]["passed"])
            self.assertEqual(receipt["a07_telemetry_stage"]["budget_violation_count"], 0)

            hosted_entries = [
                wf
                for wf in receipt["workflows"]
                if wf["path"] == ".github/workflows/a07-operational-telemetry.yml"
            ]
            self.assertEqual(len(hosted_entries), 1)
            self.assertEqual(hosted_entries[0]["hard_violation_count"], 0)
            self.assertEqual(hosted_entries[0]["advisory_gap_count"], 0)

    def test_caller_cwd_outside_repo_root_relative_paths(self) -> None:
        with tempfile.TemporaryDirectory() as caller_tmp:
            caller_dir = Path(caller_tmp)
            orig_cwd = Path.cwd()
            try:
                os.chdir(caller_dir)
                rel_out = Path("relative-out/nested")
                rc = mon.main(
                    [
                        "audit-workflows",
                        "--repo-root",
                        str(REPO_ROOT),
                        "--output-dir",
                        str(rel_out),
                        "--check",
                    ]
                )
                self.assertEqual(rc, 0)
                self.assertTrue((caller_dir / rel_out / mon.WORKFLOW_HEALTH_RECEIPT_NAME).is_file())
                self.assertTrue((caller_dir / rel_out / mon.WORKFLOW_HEALTH_REPORT_NAME).is_file())

                snap_rel = Path("snap/run-snapshot.json")
                snap_abs = caller_dir / snap_rel
                snap_abs.parent.mkdir(parents=True, exist_ok=True)
                snap_bytes = json.dumps(
                    {
                        "reference_utc": "2026-12-16T12:00:00Z",
                        "workflows": [
                            {
                                "path": ".github/workflows/ci.yml",
                                "name": "CI",
                                "last_run_id": 1001,
                                "status": "completed",
                                "conclusion": "success",
                                "created_at": "2026-12-16T11:00:00Z",
                            }
                        ],
                    }
                ).encode("utf-8")
                snap_abs.write_bytes(snap_bytes)
                digest = hashlib.sha256(snap_bytes).hexdigest()

                triage_out_rel = Path("triage-out")
                rc_triage = mon.main(
                    [
                        "triage-snapshot",
                        "--snapshot",
                        str(snap_rel),
                        "--expected-sha256",
                        digest,
                        "--output-dir",
                        str(triage_out_rel),
                    ]
                )
                self.assertEqual(rc_triage, 0)
                self.assertTrue(
                    (caller_dir / triage_out_rel / mon.SNAPSHOT_TRIAGE_RECEIPT_NAME).is_file()
                )
            finally:
                os.chdir(orig_cwd)


class TestStaticWorkflowAudit(unittest.TestCase):
    """Test static security and hygiene rules on synthetic workflows."""

    def test_commit_bound_self_repository_references(self) -> None:
        cases = (
            ("$/.github/workflows/local.yml", (False, True)),
            ("$/.github/actions/local-helper", (False, True)),
            ("./.github/workflows/local.yml", (False, True)),
            ("owner/action@" + "a" * 40, (True, True)),
            ("owner/action@main", (True, False)),
            ("$/", (True, False)),
            ("$/../outside", (True, False)),
            ("$/./local", (True, False)),
            ("$/local//action", (True, False)),
            ("$/local action", (True, False)),
            ("$/.github/workflows/local.yml@" + "a" * 40, (True, False)),
            ("$/.github/workflows/local.yml@main", (True, False)),
            ("$/../outside@" + "a" * 40, (True, False)),
            ("$/./local@" + "a" * 40, (True, False)),
        )
        for reference, expected in cases:
            with self.subTest(reference=reference):
                findings = []
                actual = mon._check_uses_pinning(
                    rel_path=".github/workflows/caller.yml",
                    job_name="check",
                    line_no=7,
                    uses_value=reference,
                    hard_violations=findings,
                )
                self.assertEqual(actual, expected)
                self.assertEqual(len(findings), int(not expected[1]))

    def test_unpinned_action_fails_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            out = Path(tmp) / "out"
            _write_workflow(
                root,
                "bad-pin.yml",
                "name: Bad pin\n"
                "permissions:\n"
                "  contents: read\n"
                "jobs:\n"
                "  build:\n"
                "    runs-on: ubuntu-24.04\n"
                "    steps:\n"
                f"      - uses: {PINNED_HARDEN}\n"
                "      - uses: actions/checkout@v4\n"
                "        with:\n"
                "          persist-credentials: false\n",
            )
            rc = mon.main(
                [
                    "audit-workflows",
                    "--repo-root",
                    str(root),
                    "--output-dir",
                    str(out),
                    "--check",
                ]
            )
            self.assertEqual(rc, 1)
            receipt = json.loads((out / mon.WORKFLOW_HEALTH_RECEIPT_NAME).read_text("utf-8"))
            self.assertFalse(receipt["all_checks_passed"])
            codes = [item["code"] for item in receipt["hard_violations"]]
            self.assertIn("unpinned_action_ref", codes)
            report_text = (out / mon.WORKFLOW_HEALTH_REPORT_NAME).read_text("utf-8")
            self.assertIn("unpinned_action_ref", report_text)

    def test_unsafe_inputs_and_pr_interpolation_fail_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            out = Path(tmp) / "out"
            _write_workflow(
                root,
                "bad-run.yml",
                "name: Bad run\n"
                "permissions:\n"
                "  contents: read\n"
                "jobs:\n"
                "  inject:\n"
                "    runs-on: ubuntu-24.04\n"
                "    steps:\n"
                f"      - uses: {PINNED_HARDEN}\n"
                "      - run: echo ${{ inputs.foo }}\n"
                "      - name: Block injection\n"
                "        run: |\n"
                "          echo ${{ github.event.pull_request.title }}\n"
                "          echo ${{ inputs.bar || 'fallback' }}\n"
                "      - name: Inline step run\n"
                "        run: echo ${{ github.event.pull_request.head.ref }}\n"
                "      - run: |\n"
                "          echo ${{ inputs.mode == 'a' && 'val_a' || 'val_b' }}\n",
            )
            rc = mon.main(
                [
                    "audit-workflows",
                    "--repo-root",
                    str(root),
                    "--output-dir",
                    str(out),
                    "--check",
                ]
            )
            self.assertEqual(rc, 1)
            receipt = json.loads((out / mon.WORKFLOW_HEALTH_RECEIPT_NAME).read_text("utf-8"))
            hard_codes = [item["code"] for item in receipt["hard_violations"]]
            self.assertEqual(hard_codes.count("unsafe_run_expression_interpolation"), 4)
            adv_codes = [item["code"] for item in receipt["advisory_gaps"]]
            self.assertIn("guarded_inputs_ternary_in_run", adv_codes)

            # Without --check, returns 0 while still reporting failure in receipt
            rc_nocheck = mon.main(
                ["audit-workflows", "--repo-root", str(root), "--output-dir", str(out)]
            )
            self.assertEqual(rc_nocheck, 0)

    def test_multiline_run_expressions_detected_with_accurate_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            out = Path(tmp) / "out"
            wf_content = (
                "name: Multiline expressions\n"  # line 1
                "permissions:\n"  # line 2
                "  contents: read\n"  # line 3
                "jobs:\n"  # line 4
                "  inject:\n"  # line 5
                "    runs-on: ubuntu-24.04\n"  # line 6
                "    steps:\n"  # line 7
                f"      - uses: {PINNED_HARDEN}\n"  # line 8
                "      - name: Block scalar multiline inputs\n"  # line 9
                "        run: |\n"  # line 10
                "          echo 'start'\n"  # line 11
                "\n"  # line 12 (blank line inside run block)
                "          echo ${{\n"  # line 13
                "            inputs.message\n"  # line 14
                "          }}\n"  # line 15
                "          echo ${{\n"  # line 16
                "            inputs.mode == 'a' &&\n"  # line 17
                "            'val_a' ||\n"  # line 18
                "            'val_b'\n"  # line 19
                "          }}\n"  # line 20
                "      - name: Plain multiline run scalar\n"  # line 21
                "        run: echo ${{\n"  # line 22
                "          inputs.payload\n"  # line 23
                "          }}\n"  # line 24
                "      - name: Folded EOF multiline PR title\n"  # line 25
                "        run: >-\n"  # line 26
                "          echo ${{\n"  # line 27
                "            github.event.pull_request.title\n"  # line 28
                "          }}\n"  # line 29
            )
            _write_workflow(root, "multiline.yml", wf_content)
            rc = mon.main(
                [
                    "audit-workflows",
                    "--repo-root",
                    str(root),
                    "--output-dir",
                    str(out),
                    "--check",
                ]
            )
            self.assertEqual(rc, 1)
            receipt = json.loads((out / mon.WORKFLOW_HEALTH_RECEIPT_NAME).read_text("utf-8"))
            self.assertFalse(receipt["all_checks_passed"])

            hard = receipt["hard_violations"]
            self.assertEqual(len(hard), 3)
            self.assertEqual([item["line"] for item in hard], [13, 22, 27])
            self.assertTrue(
                all(item["code"] == "unsafe_run_expression_interpolation" for item in hard)
            )
            self.assertIn("inputs.message", hard[0]["detail"])
            self.assertNotIn("\n", hard[0]["detail"])
            self.assertIn("inputs.payload", hard[1]["detail"])
            self.assertIn("github.event.pull_request.title", hard[2]["detail"])

            adv = receipt["advisory_gaps"]
            self.assertEqual(len(adv), 1)
            self.assertEqual(adv[0]["code"], "guarded_inputs_ternary_in_run")
            self.assertEqual(adv[0]["line"], 16)

    def test_missing_and_overbroad_permissions_fail_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            out = Path(tmp) / "out"
            _write_workflow(
                root,
                "no-perms.yml",
                "name: No perms\n"
                "jobs:\n"
                "  j1:\n"
                "    runs-on: ubuntu-24.04\n"
                "    permissions: write-all\n"
                "    steps:\n"
                f"      - uses: {PINNED_HARDEN}\n",
            )
            _write_workflow(
                root,
                "write-all.yml",
                "name: Write all\n"
                "permissions: write-all\n"
                "jobs:\n"
                "  j2:\n"
                "    runs-on: ubuntu-24.04\n"
                "    steps:\n"
                f"      - uses: {PINNED_HARDEN}\n",
            )
            rc = mon.main(
                [
                    "audit-workflows",
                    "--repo-root",
                    str(root),
                    "--output-dir",
                    str(out),
                    "--check",
                ]
            )
            self.assertEqual(rc, 1)
            receipt = json.loads((out / mon.WORKFLOW_HEALTH_RECEIPT_NAME).read_text("utf-8"))
            codes = [item["code"] for item in receipt["hard_violations"]]
            self.assertIn("missing_permissions", codes)
            self.assertEqual(codes.count("overbroad_permissions"), 2)

    def test_yaml_edge_cases_and_advisory_classification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            out = Path(tmp) / "out"
            _write_workflow(
                root,
                "complex.yml",
                "# Leading comment\n"
                "name: 'Complex # quoted'\n"
                'desc: "double \\"escaped\\" # not comment" # trailing comment\n'
                "notes: |\n"
                "  top-level block scalar text\n"
                "on:\n"
                "  workflow_dispatch:\n"
                "    inputs:\n"
                "      msg:\n"
                "        description: |\n"
                "          nested non-jobs block scalar\n"
                "not_a_colon_key\n"
                "permissions:\n"
                "  contents: read\n"
                "jobs:\n"
                "  not_a_job_mapping\n"
                "    orphan_indented: value\n"
                "  reusable_local:\n"
                "    uses: ./.github/workflows/local.yml\n"
                "  reusable_ext_pinned:\n"
                f"    uses: org/repo/.github/workflows/w.yml@{'a' * 40}\n"
                "  reusable_ext_unpinned:\n"
                "    uses: org/repo/.github/workflows/w.yml@main\n"
                "  worker:\n"
                "    runs-on:\n"
                "      - ubuntu-24.04\n"
                "    env:\n"
                "      MULTI: |\n"
                "        job nested block scalar\n"
                "    notes: |\n"
                "      job direct block scalar\n"
                "    steps:\n"
                "      pre_step_comment_key: ignored\n"
                "      -\n"
                f"        uses: {PINNED_CHECKOUT}\n"
                "        with:\n"
                "          - non_mapping_with_item\n"
                "          script: |\n"
                "            ignored with block scalar\n"
                "          persist-credentials: true\n"
                "      - non_mapping_step_item\n"
                "      - with:\n"
                "          persist-credentials: false\n"
                f"        uses: {PINNED_CHECKOUT}\n"
                "      - uses: ./local-action\n"
                "        env:\n"
                "          STEP_BLK: |\n"
                "            ignored step nested block\n"
                "      - id: s_blk\n"
                "        notes: |\n"
                "          ignored step key block\n"
                "      - notes: |\n"
                "          ignored list-head block\n"
                "    if: always()\n",
            )
            receipt = mon.run_audit_workflows(root, out)
            hard_codes = [item["code"] for item in receipt["hard_violations"]]
            adv_codes = [item["code"] for item in receipt["advisory_gaps"]]
            self.assertEqual(hard_codes, ["unpinned_action_ref"])
            self.assertNotIn("missing_harden_runner", adv_codes)
            self.assertIn("checkout_persist_credentials_not_false", adv_codes)
            self.assertEqual(receipt["a07_telemetry_stage"]["status"], "not_present")

    def test_empty_workflows_dir_and_bad_repo_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "out"
            # repo_root is a file
            f = root / "file.txt"
            f.write_text("x", encoding="utf-8")
            with self.assertRaises(NotADirectoryError):
                mon.run_audit_workflows(f, out)

            # missing .github/workflows
            repo_missing = root / "repo_missing"
            repo_missing.mkdir()
            with self.assertRaises(FileNotFoundError):
                mon.run_audit_workflows(repo_missing, out)

            # empty .github/workflows
            repo_empty = root / "repo_empty"
            (repo_empty / ".github" / "workflows").mkdir(parents=True)
            with self.assertRaises(ValueError):
                mon.run_audit_workflows(repo_empty, out)

            # non-UTF8 workflow file
            bad_utf8 = repo_empty / ".github" / "workflows" / "bad.yml"
            bad_utf8.write_bytes(b"\xff\xfe")
            with self.assertRaises(ValueError):
                mon.run_audit_workflows(repo_empty, out)
            bad_utf8.unlink()

            # symlinked workflow file
            real_wf = root / "real.yml"
            real_wf.write_text(_clean_workflow_yaml(), encoding="utf-8")
            link_wf = repo_empty / ".github" / "workflows" / "link.yml"
            link_wf.symlink_to(real_wf)
            with self.assertRaises(ValueError):
                mon.run_audit_workflows(repo_empty, out)

    def test_parser_helper_edge_cases(self) -> None:
        self.assertIsNone(mon._split_mapping_entry("no_colon"))
        self.assertIsNone(mon._split_mapping_entry("key:nospace"))
        self.assertIsNone(mon._split_mapping_entry("'' : value"))
        self.assertEqual(mon._strip_yaml_comment("abc # comment"), "abc")
        self.assertEqual(mon._strip_yaml_comment("'# inside' # out"), "'# inside'")
        self.assertEqual(mon._strip_yaml_comment('"a\\"b" # out'), '"a\\"b"')
        self.assertEqual(mon._unquote_scalar("'hello'"), "hello")
        self.assertEqual(mon._unquote_scalar("plain"), "plain")


class TestA07TelemetryStageVerification(unittest.TestCase):
    """Test subprocess execution and authoritative pass assertions for a07_ops_telemetry_audit."""

    def test_exit_zero_with_failed_budget_or_flag_must_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            out = Path(tmp) / "out"
            _write_workflow(root, "ok.yml", _clean_workflow_yaml())

            bad_payload = _valid_a07_payload()
            bad_payload["all_checks_passed"] = False
            bad_payload["promotes_a07"] = True
            bad_payload["admits_real_cohorts"] = True
            bad_payload["timestamp_proxy_is_not_mttr"] = False
            bad_payload["timestamp_proxy_is_not_queue_cpu"] = False
            bad_payload["workflow_budget_audit"] = {
                "budget_violation_count": 2,
                "advisory_finding_count": 1,
                "timeout_audit": {
                    "unbounded_timeout_jobs": 1,
                    "excessive_timeout_jobs": 0,
                    "invalid_timeout_jobs": 0,
                },
                "artifact_retention_audit": {"retention_violations": 1},
                "cron_schedule_audit": {"utc_collision_count": 1},
            }
            _write_stub_a07_audit(
                root,
                "import argparse, json\n"
                "from pathlib import Path\n"
                "p = argparse.ArgumentParser()\n"
                "p.add_argument('--repo-root')\n"
                "p.add_argument('--output')\n"
                "p.add_argument('--overwrite', action='store_true')\n"
                "a = p.parse_args()\n"
                f"Path(a.output).write_text(json.dumps({bad_payload!r}), encoding='utf-8')\n",
            )
            rc = mon.main(
                [
                    "audit-workflows",
                    "--repo-root",
                    str(root),
                    "--output-dir",
                    str(out),
                    "--check",
                ]
            )
            self.assertEqual(rc, 1)
            receipt = json.loads((out / mon.WORKFLOW_HEALTH_RECEIPT_NAME).read_text("utf-8"))
            self.assertFalse(receipt["all_checks_passed"])
            self.assertEqual(receipt["a07_telemetry_stage"]["status"], "failed")
            self.assertFalse(receipt["a07_telemetry_stage"]["passed"])
            self.assertGreaterEqual(len(receipt["a07_telemetry_stage"]["violations"]), 8)
            report = (out / mon.WORKFLOW_HEALTH_REPORT_NAME).read_text("utf-8")
            self.assertIn("failed authoritative pass flag", report)

    def test_stage_error_modes_and_verify_receipt_variants(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            out = Path(tmp) / "out"
            out.mkdir(parents=True)
            _write_workflow(root, "ok.yml", _clean_workflow_yaml())

            # 1. Subprocess exits non-zero
            _write_stub_a07_audit(root, "import sys; sys.stderr.write('boom\\n'); sys.exit(2)\n")
            res_nz = mon.run_a07_telemetry_stage(root, out)
            self.assertEqual(res_nz["status"], "failed")
            self.assertEqual(res_nz["exit_code"], 2)

            # 2. Subprocess exits 0 without writing output file
            stage_file = out / "a07-ops-telemetry-stage.json"
            if stage_file.exists():
                stage_file.unlink()
            _write_stub_a07_audit(root, "import sys; sys.exit(0)\n")
            res_missing = mon.run_a07_telemetry_stage(root, out)
            self.assertEqual(res_missing["status"], "failed")

            # 3. Subprocess emits NaN JSON (rejected by strict RFC 8259 parser)
            _write_stub_a07_audit(
                root,
                "import argparse\n"
                "from pathlib import Path\n"
                "p = argparse.ArgumentParser()\n"
                "p.add_argument('--repo-root')\n"
                "p.add_argument('--output')\n"
                "p.add_argument('--overwrite', action='store_true')\n"
                "a = p.parse_args()\n"
                'Path(a.output).write_text(\'{"x": NaN}\', encoding="utf-8")\n',
            )
            res_nan = mon.run_a07_telemetry_stage(root, out)
            self.assertEqual(res_nan["status"], "failed")
            self.assertIn("Non-finite JSON", res_nan["violations"][0])

            # 4. Subprocess times out
            _write_stub_a07_audit(root, "import time; time.sleep(2.0)\n")
            res_to = mon.run_a07_telemetry_stage(root, out, timeout_s=0.05)
            self.assertEqual(res_to["status"], "failed")
            self.assertIn("timed out", res_to["violations"][0])

            # 5. Symlinked audit script rejected
            real_script = Path(tmp) / "real_audit.py"
            real_script.write_text("pass\n", encoding="utf-8")
            script_path = root / mon.A07_AUDIT_RELPATH
            script_path.unlink()
            script_path.symlink_to(real_script)
            res_sym = mon.run_a07_telemetry_stage(root, out)
            self.assertEqual(res_sym["status"], "failed")
            self.assertIn("Symlinked audit script", res_sym["violations"][0])

        # Direct _verify_a07_telemetry_receipt edge cases
        v_list, _, _ = mon._verify_a07_telemetry_receipt([])
        self.assertIn("JSON object", v_list[0])

        v_nobudget, _, _ = mon._verify_a07_telemetry_receipt(
            {
                "promotes_a07": False,
                "admits_real_cohorts": False,
                "timestamp_proxy_is_not_mttr": True,
                "timestamp_proxy_is_not_queue_cpu": True,
            }
        )
        self.assertIn("missing workflow_budget_audit", v_nobudget[0])

        v_submissing, b_cnt, a_cnt = mon._verify_a07_telemetry_receipt(
            {
                "promotes_a07": False,
                "admits_real_cohorts": False,
                "timestamp_proxy_is_not_mttr": True,
                "timestamp_proxy_is_not_queue_cpu": True,
                "workflow_budget_audit": {
                    "budget_violation_count": -1,
                    "advisory_finding_count": "bad",
                },
            }
        )
        self.assertIsNone(b_cnt)
        self.assertIsNone(a_cnt)
        self.assertEqual(len(v_submissing), 4)


class TestTriageSnapshot(unittest.TestCase):
    """Test deterministic snapshot triage, SHA-256 verification, and fail-closed checks."""

    def _write_snap(
        self, directory: Path, payload: object, name: str = "snap.json"
    ) -> tuple[Path, str]:
        raw = json.dumps(payload, indent=2).encode("utf-8")
        path = directory / name
        path.write_bytes(raw)
        return path, hashlib.sha256(raw).hexdigest()

    def test_snapshot_distinguishes_success_from_other_green_conclusions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workflows = [
                {
                    "path": f".github/workflows/{i}.yml",
                    "name": "Check",
                    "last_run_id": i,
                    "status": "completed",
                    "conclusion": conclusion,
                    "created_at": "2026-12-16T11:00:00Z",
                }
                for i, conclusion in enumerate(("neutral", "skipped", "skipped"), 1)
            ]
            snapshot = {"reference_utc": "2026-12-16T12:00:00Z", "workflows": workflows}
            path, digest = self._write_snap(root, snapshot)
            receipt = mon.run_triage_snapshot(path, digest, root / "out")
            self.assertEqual(receipt["counts"]["green"], 3)
            self.assertEqual(receipt["conclusion_counts"], {"neutral": 1, "skipped": 2})
            workflows[1]["last_run_id"] = 1
            path, digest = self._write_snap(root, snapshot)
            with self.assertRaisesRegex(ValueError, "Duplicate workflow run"):
                mon.run_triage_snapshot(path, digest, root / "invalid")

    def test_stale_cutoff_uses_unrounded_age(self) -> None:
        ref = mon.parse_iso_utc("2026-12-16T12:00:00Z", "reference_utc")
        entry = {
            "path": ".github/workflows/check.yml",
            "name": "Check",
            "last_run_id": 1,
            "status": "completed",
            "conclusion": "failure",
            "created_at": "2026-12-14T12:00:00Z",
        }
        self.assertEqual(
            mon._classify_workflow_entry(entry, 0, ref, 2)["classification"], "active_failure"
        )
        entry["created_at"] = "2026-12-14T11:59:59.999Z"
        self.assertEqual(
            mon._classify_workflow_entry(entry, 0, ref, 2)["classification"], "stale_failure"
        )

    def test_classify_all_five_states_and_fail_on_active_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "out"
            snap_payload = {
                "reference_utc": "2026-12-16T12:00:00Z",
                "workflows": [
                    {
                        "path": ".github/workflows/a-green.yml",
                        "name": "Green WF",
                        "last_run_id": 101,
                        "status": "completed",
                        "conclusion": "success",
                        "created_at": "2026-12-16T10:00:00Z",
                    },
                    {
                        "path": ".github/workflows/b-never.yml",
                        "name": "Never Run WF",
                        "last_run_id": None,
                        "status": None,
                        "conclusion": None,
                        "created_at": None,
                    },
                    {
                        "path": ".github/workflows/c-stale.yml",
                        "name": "Stale Fail WF",
                        "last_run_id": 103,
                        "status": "completed",
                        "conclusion": "failure",
                        "created_at": "2026-12-12T00:00:00Z",
                    },
                    {
                        "path": ".github/workflows/d-active.yml",
                        "name": "Active Fail WF",
                        "last_run_id": 104,
                        "status": "completed",
                        "conclusion": "timed_out",
                        "created_at": "2026-12-15T18:00:00Z",
                    },
                    {
                        "path": ".github/workflows/e-running.yml",
                        "name": "Running WF",
                        "last_run_id": 105,
                        "status": "in_progress",
                        "conclusion": None,
                        "created_at": "2026-12-16T11:55:00Z",
                    },
                ],
            }
            snap_path, digest = self._write_snap(root, snap_payload)

            # Without --fail-on-active-failure -> exits 0
            rc_ok = mon.main(
                [
                    "triage-snapshot",
                    "--snapshot",
                    str(snap_path),
                    "--expected-sha256",
                    digest.upper(),
                    "--output-dir",
                    str(out),
                    "--stale-days",
                    "2",
                ]
            )
            self.assertEqual(rc_ok, 0)
            receipt = json.loads((out / mon.SNAPSHOT_TRIAGE_RECEIPT_NAME).read_text("utf-8"))
            self.assertEqual(
                receipt["counts"],
                {
                    "active_failure": 1,
                    "green": 1,
                    "in_progress": 1,
                    "never_run": 1,
                    "stale_failure": 1,
                },
            )
            self.assertEqual(receipt["fleet_health_rate"], 0.2)
            self.assertEqual(
                receipt["conclusion_counts"], {"success": 1, "failure": 1, "timed_out": 1}
            )
            self.assertEqual(receipt["observed_health_rate"], 0.25)
            self.assertTrue(receipt["all_checks_passed"])
            self.assertFalse(receipt["promotes_a07"])
            self.assertFalse(receipt["promotes_scientific_milestone"])

            # With --fail-on-active-failure -> exits 1
            rc_fail = mon.main(
                [
                    "triage-snapshot",
                    "--snapshot",
                    str(snap_path),
                    "--expected-sha256",
                    digest,
                    "--output-dir",
                    str(out),
                    "--fail-on-active-failure",
                ]
            )
            self.assertEqual(rc_fail, 1)
            receipt_fail = json.loads((out / mon.SNAPSHOT_TRIAGE_RECEIPT_NAME).read_text("utf-8"))
            self.assertFalse(receipt_fail["all_checks_passed"])

    def test_empty_workflows_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "out"
            snap_path, digest = self._write_snap(
                root, {"reference_utc": "2026-12-16T12:00:00+00:00", "workflows": []}
            )
            receipt = mon.run_triage_snapshot(snap_path, digest, out)
            self.assertEqual(receipt["total_workflows"], 0)
            self.assertIsNone(receipt["fleet_health_rate"])
            self.assertIsNone(receipt["observed_health_rate"])

    def test_sha256_mismatch_malformed_hex_nonfinite_json_symlink_and_bad_timestamps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "out"
            snap_path, digest = self._write_snap(
                root, {"reference_utc": "2026-12-16T12:00:00Z", "workflows": []}
            )

            # Malformed hex
            buf = io.StringIO()
            with redirect_stderr(buf):
                rc_hex = mon.main(
                    [
                        "triage-snapshot",
                        "--snapshot",
                        str(snap_path),
                        "--expected-sha256",
                        "not-hex",
                        "--output-dir",
                        str(out),
                    ]
                )
            self.assertEqual(rc_hex, 1)
            self.assertIn("64-character hex", buf.getvalue())

            # Negative stale_days
            with self.assertRaises(ValueError):
                mon.run_triage_snapshot(snap_path, digest, out, stale_days=-1)

            # Snapshot is a directory
            with self.assertRaises(ValueError):
                mon.run_triage_snapshot(root, digest, out)

            # Missing snapshot
            with self.assertRaises(FileNotFoundError):
                mon.run_triage_snapshot(root / "missing.json", digest, out)

            # SHA-256 mismatch
            wrong_digest = ("0" if digest[0] != "0" else "1") + digest[1:]
            with self.assertRaises(ValueError):
                mon.run_triage_snapshot(snap_path, wrong_digest, out)

            # Symlink rejection
            link_path = root / "link.json"
            link_path.symlink_to(snap_path)
            with self.assertRaises(ValueError):
                mon.run_triage_snapshot(link_path, digest, out)

            # Non-finite JSON (NaN / Infinity)
            nan_bytes = b'{"reference_utc": "2026-12-16T12:00:00Z", "score": NaN, "workflows": []}'
            nan_path = root / "nan.json"
            nan_path.write_bytes(nan_bytes)
            with self.assertRaises(ValueError):
                mon.run_triage_snapshot(nan_path, hashlib.sha256(nan_bytes).hexdigest(), out)

            # Malformed JSON & invalid UTF-8
            with self.assertRaises(ValueError):
                mon.load_strict_json_bytes(b"\xff\xfe", "bad-utf8")
            with self.assertRaises(ValueError):
                mon.load_strict_json_bytes(b"{broken", "bad-json")

            # Non-object root & non-list workflows
            arr_path, arr_sha = self._write_snap(root, [1, 2, 3], "arr.json")
            with self.assertRaises(ValueError):
                mon.run_triage_snapshot(arr_path, arr_sha, out)

            nolist_path, nolist_sha = self._write_snap(
                root, {"reference_utc": "2026-12-16T12:00:00Z", "workflows": {}}, "nolist.json"
            )
            with self.assertRaises(ValueError):
                mon.run_triage_snapshot(nolist_path, nolist_sha, out)

            # Bad ISO timestamps (non-string, malformed, naive)
            for bad_ts in (123, "not-a-date", "2026-12-16T12:00:00"):
                with self.assertRaises(ValueError):
                    mon.parse_iso_utc(bad_ts, "reference_utc")

    def test_workflow_entry_schema_violations(self) -> None:
        ref = mon.parse_iso_utc("2026-12-16T12:00:00Z", "reference_utc")
        bad_entries: list[object] = [
            "not-a-dict",
            {"path": "", "name": "x"},
            {"path": ".github/workflows/a.yml", "name": ""},
            {
                "path": ".github/workflows/a.yml",
                "name": "A",
                "last_run_id": None,
                "status": "completed",
                "conclusion": None,
                "created_at": None,
            },
            {
                "path": ".github/workflows/a.yml",
                "name": "A",
                "last_run_id": True,
                "status": "completed",
                "conclusion": "success",
                "created_at": "2026-12-16T10:00:00Z",
            },
            {
                "path": ".github/workflows/a.yml",
                "name": "A",
                "last_run_id": 10,
                "status": "",
                "conclusion": "success",
                "created_at": "2026-12-16T10:00:00Z",
            },
            {
                "path": ".github/workflows/a.yml",
                "name": "A",
                "last_run_id": 10,
                "status": "completed",
                "conclusion": "success",
                "created_at": "2026-12-17T00:00:00Z",
            },
            {
                "path": ".github/workflows/a.yml",
                "name": "A",
                "last_run_id": 10,
                "status": "in_progress",
                "conclusion": "success",
                "created_at": "2026-12-16T10:00:00Z",
            },
            {
                "path": ".github/workflows/a.yml",
                "name": "A",
                "last_run_id": 10,
                "status": "weird_status",
                "conclusion": None,
                "created_at": "2026-12-16T10:00:00Z",
            },
            {
                "path": ".github/workflows/a.yml",
                "name": "A",
                "last_run_id": 10,
                "status": "completed",
                "conclusion": None,
                "created_at": "2026-12-16T10:00:00Z",
            },
            {
                "path": ".github/workflows/a.yml",
                "name": "A",
                "last_run_id": 10,
                "status": "completed",
                "conclusion": "unknown_conclusion",
                "created_at": "2026-12-16T10:00:00Z",
            },
        ]
        for entry in bad_entries:
            with self.assertRaises(ValueError):
                mon._classify_workflow_entry(entry, 0, ref, 2)

        # Duplicate workflow paths in snapshot
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "out"
            dup_entry = {
                "path": ".github/workflows/dup.yml",
                "name": "Dup",
                "last_run_id": None,
                "status": None,
                "conclusion": None,
                "created_at": None,
            }
            dup_path, dup_sha = self._write_snap(
                root,
                {"reference_utc": "2026-12-16T12:00:00Z", "workflows": [dup_entry, dup_entry]},
            )
            with self.assertRaises(ValueError):
                mon.run_triage_snapshot(dup_path, dup_sha, out)

    def test_main_module_entrypoint(self) -> None:
        import runpy

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            orig_argv = sys.argv
            try:
                sys.argv = [
                    str(SCRIPTS_DIR / "a07_workflow_health_monitor.py"),
                    "audit-workflows",
                    "--repo-root",
                    str(REPO_ROOT),
                    "--output-dir",
                    str(out),
                    "--check",
                ]
                with self.assertRaises(SystemExit) as ctx:
                    runpy.run_path(
                        str(SCRIPTS_DIR / "a07_workflow_health_monitor.py"),
                        run_name="__main__",
                    )
                self.assertEqual(ctx.exception.code, 0)
            finally:
                sys.argv = orig_argv


if __name__ == "__main__":
    unittest.main()
