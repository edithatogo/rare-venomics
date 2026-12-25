"""Offline checks for the existing publisher's public study retention job."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import test_gold_workflow as shell
import test_silver_workflow as boundary

ADAPTER = "tools/hf-release/rare_disease_evidence.py"
JOB = "hosted-rare-disease"
CONTEXT = {
    "github.repository": "edithatogo/rare-venomics",
    "github.repository_id": "1467227964",
    "github.ref": "refs/heads/main",
    "github.event_name": "workflow_dispatch",
    "inputs.target": JOB,
    "needs.strict-gate.result": "success",
}


class HostedRareDiseaseWorkflow(shell.WorkflowShellFixture):
    @classmethod
    def setUpClass(cls):
        cls.workflow = shell.WORKFLOW.read_text(encoding="utf-8")
        cls.job = shell.job_block(cls.workflow, JOB)
        cls.strict = shell.job_block(cls.workflow, "strict-gate")
        cls.steps = boundary.steps(cls.job)
        commands = [step for step in cls.steps if ADAPTER in boundary.field(step, "run", 8)]
        if len(commands) != 2:
            raise AssertionError("Expected one dry receiver and one publisher command")
        cls.dry, cls.publish = commands
        cls.audit = shell.step_block(cls.job, "Install and audit the frozen publisher runtime")

    def setUp(self):
        super().setUp()
        self.work = self.base / "rare-disease-publication"
        self.evidence = self.work / "evidence"
        self.evidence.mkdir(parents=True)
        self.env["RD_WORK"] = str(self.work)

    def admitted(self, **changes):
        expression = shell.guard(self.job).replace("always()", "True")
        return shell.evaluate_guard(expression, {**CONTEXT, **changes})

    def test_only_scheduled_or_explicit_main_publisher_with_successful_strict_is_admitted(self):
        self.assertTrue(self.admitted())
        self.assertTrue(self.admitted(**{"github.event_name": "schedule", "inputs.target": ""}))
        for key, value in (
            ("github.repository", "elsewhere/rare-venomics"),
            ("github.repository_id", "1"),
            ("github.ref", "refs/heads/contribution"),
            ("github.ref", "refs/pull/1/merge"),
            ("github.event_name", "push"),
            ("github.event_name", "pull_request"),
            ("github.event_name", "workflow_run"),
            ("inputs.target", "hosted-performance"),
            ("inputs.target", ""),
            ("needs.strict-gate.result", "failure"),
            ("needs.strict-gate.result", "cancelled"),
            ("needs.strict-gate.result", "skipped"),
        ):
            with self.subTest(key=key, value=value):
                self.assertFalse(self.admitted(**{key: value}))
        self.assertIn("always()", shell.guard(self.job))
        self.assertTrue(shell.evaluate_guard(shell.guard(self.strict), CONTEXT))
        self.assertTrue(
            shell.evaluate_guard(
                shell.guard(self.strict),
                {**CONTEXT, "github.event_name": "schedule", "inputs.target": ""},
            )
        )
        target = self.workflow.split("      target:\n", 1)[1].split("      gold_run_id:", 1)[0]
        choices = boundary.field(target, "options", 8).strip("[]").split(",")
        self.assertIn(JOB, [item.strip() for item in choices])
        self.assertNotIn("id-token:", self.strict)

    def test_scheduled_writer_waits_for_existing_writers_without_requiring_their_success(self):
        needs = boundary.field(self.job, "needs", 4).strip("[]").split(",")
        self.assertEqual(
            [item.strip() for item in needs],
            ["strict-gate", "hosted-pipeline", "hosted-catalogue"],
        )
        expression = shell.guard(self.job)
        self.assertNotIn("needs.hosted-pipeline.result", expression)
        self.assertNotIn("needs.hosted-catalogue.result", expression)
        concurrency = self.workflow.split("\nconcurrency:\n", 1)[1].split("\njobs:\n", 1)[0]
        self.assertIn("group: hf-publication-rare-omics-atlas", concurrency)
        self.assertIn("cancel-in-progress: false", concurrency)
        self.assertEqual(boundary.field(self.job, "runs-on", 4), "ubuntu-24.04")
        for forbidden in ("self-hosted", "continue-on-error:", "HF_TOKEN:", "strategy:"):
            self.assertNotIn(forbidden, self.job)

    def test_literal_commands_bind_one_selection_with_distinct_ephemeral_work_and_receipts(self):
        for step in (self.dry, self.publish):
            result = self.run_script(step)
            self.assertEqual(result.returncode, 0, result.stderr)
        dry, publish = self.recorded()
        for item in (dry, publish):
            arguments = item["arguments"]
            self.assertEqual(self.option(arguments, "--source-revision"), shell.REVISION)
            self.assertEqual(self.option(arguments, "--project"), "tools/hf-release")
            self.assertIn("--frozen", arguments)
            self.assertEqual(arguments.count(ADAPTER), 1)
            self.assertNotIn("--run-id", arguments)
            self.assertNotIn("--execute-private", arguments)
        self.assertNotIn("--upload", dry["arguments"])
        self.assertNotIn("--expected-dry-run", dry["arguments"])
        self.assertEqual(publish["arguments"].count("--upload"), 1)
        self.assertEqual(dry["credentials"], {"GH_TOKEN": "test-github-token"})
        self.assertEqual(
            publish["credentials"],
            {
                "GH_TOKEN": "test-github-token",
                "HF_OIDC_RESOURCE": "datasets/edithatogo/rare-omics-atlas",
            },
        )
        paths = [Path(self.option(item["arguments"], "--work")) for item in (dry, publish)]
        receipts = [Path(self.option(item["arguments"], "--receipt")) for item in (dry, publish)]
        self.assertEqual(paths, [self.work / "dry-run", self.work / "upload"])
        self.assertEqual(
            receipts, [self.evidence / "dry-run.json", self.evidence / "publication.json"]
        )
        self.assertEqual(self.option(publish["arguments"], "--expected-dry-run"), str(receipts[0]))
        self.assertTrue(
            all(not receipt.is_relative_to(path) for receipt in receipts for path in paths)
        )

    def test_command_failure_propagates_without_fabricating_a_publication_receipt(self):
        result = self.run_script(self.dry, env={"WORKFLOW_TEST_EXIT": "37"})
        self.assertEqual(result.returncode, 37)
        self.assertEqual(len(self.recorded()), 1)
        self.assertFalse((self.evidence / "publication.json").exists())

    def test_exact_checkout_current_main_and_enforced_runtime_gates_precede_receiving(self):
        self.assertIn("ref: ${{ github.sha }}", self.job)
        self.assertIn("fetch-depth: 0", self.job)
        self.assertIn("persist-credentials: false", self.job)
        self.assertIn("submodules: false", self.job)
        self.assertIn("version: '0.13.15'", self.job)
        self.assertIn("enable-cache: false", self.job)
        names = (
            "Recheck exact current-main Strict authority",
            "Install and audit the frozen publisher runtime",
            "Inventory the actual installed publisher runtime",
            "Scan the actual installed publisher runtime",
            "Receive public study artifacts and every frozen source input",
            "Preserve the identical qualified selection with scoped OIDC",
        )
        offsets = [self.job.index("      - name: " + name + "\n") for name in names]
        self.assertEqual(offsets, sorted(offsets))
        recheck = shell.step_block(self.job, names[0])
        self.assertIn("scripts/publisher_strict_gate.py", shell.script(recheck))
        self.assertIn('--source-revision "$SOURCE_REVISION"', shell.script(recheck))
        inventory = shell.step_block(self.job, names[2])
        self.assertIn("uses: " + shell.RUNTIME_ACTION, inventory)
        scan = shell.step_block(self.job, names[3])
        self.assertIn("mode: enforce", scan)
        self.assertIn("severity-cutoff: critical", scan)
        self.assertIn("sbom: ${{ steps.runtime-sbom.outputs.sbom }}", scan)
        for name in names:
            step = shell.step_block(self.job, name)
            self.assertNotIn("continue-on-error:", step)
            self.assertNotIn("if: always()", step)
            if name != names[-1]:
                self.assertNotIn("HF_OIDC_RESOURCE", step)
                self.assertNotIn("--upload", step)
        self.assertEqual(self.job.count("HF_OIDC_RESOURCE:"), 1)

    def test_frozen_runtime_install_and_audit_fail_closed(self):
        result = self.run_script(self.audit)
        self.assertEqual(result.returncode, 0, result.stderr)
        install, audit = self.recorded()
        self.assertEqual(install["arguments"][0], "sync")
        self.assertEqual(self.option(install["arguments"], "--python"), "3.15.2")
        for item in (install, audit):
            self.assertEqual(self.option(item["arguments"], "--project"), "tools/hf-release")
            self.assertIn("--frozen", item["arguments"])
            self.assertEqual(item["credentials"], {})
        self.assertIn("pip_audit", audit["arguments"])
        self.assertIn("--strict", audit["arguments"])
        self.assertEqual(
            self.option(audit["arguments"], "--output"),
            str(self.evidence / "python-runtime.cyclonedx.json"),
        )

    def test_install_failure_stops_audit_and_every_gate_failure_stops_the_writer(self):
        result = self.run_script(self.audit, env={"WORKFLOW_TEST_EXIT": "37"})
        self.assertEqual(result.returncode, 37)
        self.assertEqual(len(self.recorded()), 1)
        writer = self.steps.index(self.publish)
        for failed in range(writer):
            successful = True
            enabled = []
            for index, step in enumerate(self.steps):
                if boundary.condition(
                    boundary.field(step, "if", 8) or "success()", {}, success=successful
                ):
                    enabled.append(index)
                    if index == failed:
                        successful = False
            with self.subTest(failed=failed):
                self.assertNotIn(writer, enabled)
                for index, step in enumerate(self.steps):
                    if boundary.field(step, "if", 8) == "always()":
                        self.assertIn(index, enabled)

    def test_planning_snapshot_passes_the_unmodified_regular_file_verifier(self):
        # The SDK reads the cache policy at import. Start a clean interpreter and
        # fake only the network so the pinned client builds its real snapshot.
        flag = "HF_HUB_DISABLE_SYMLINKS"
        header = self.job.split("    steps:\n", 1)[0].split("    env:\n", 1)[1]
        setting = boundary.field(header, flag, 6).strip("'\"")
        for step in (self.dry, self.publish):
            self.assertNotIn(flag, shell.step_environment(step))
        probe = """
from unittest.mock import patch
from huggingface_hub import file_download as hub
import publisher as pub

revision = "a" * 40
data = b"synthetic archive bytes"
item = pub.bytes_payload("evidence/rare-disease/example.zip", data)
meta = hub.HfFileMetadata(revision, item.sha256, "https://example.invalid/file", len(data), None)
with (
    patch.object(hub, "get_hf_file_metadata", return_value=meta),
    patch.object(hub, "http_get", side_effect=lambda url, stream, **kw: stream.write(data)) as get,
):
    for _ in range(2):
        path = pub.public_download(pub.HUB_REPOSITORY, item.path_in_repo, revision)
        pub.verify_file(path, vars(item))
    get.assert_called_once()
"""
        result = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=shell.ROOT / "tools/hf-release",
            env={flag: setting, "HF_HOME": str(self.work / "hub-cache"), "HF_HUB_OFFLINE": "1"},
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(setting, "1")

    def test_initialized_cache_and_cleanup_stay_in_one_ephemeral_root(self):
        initialize = shell.step_block(self.job, "Initialize ephemeral study retention paths")
        environment_file = self.base / "step-environment"
        result = self.run_script(initialize, env={"GITHUB_ENV": str(environment_file)})
        self.assertEqual(result.returncode, 0, result.stderr)
        values = dict(line.split("=", 1) for line in environment_file.read_text().splitlines())
        self.assertEqual(
            values,
            {
                "RD_WORK": str(self.work),
                "HF_HOME": str(self.work / "hub-cache"),
                "UV_CACHE_DIR": str(self.work / "uv-cache"),
            },
        )
        for name in ("dry-run", "upload", "hub-cache", "uv-cache"):
            directory = self.work / name
            directory.mkdir()
            (directory / "ephemeral").write_text("invented public bytes")
        receipt = self.evidence / "failure.json"
        receipt.write_text(json.dumps({"status": "failed"}))
        unrelated = self.base / "unrelated"
        unrelated.write_text("preserve")
        cleanup = shell.step_block(self.job, "Remove ephemeral source, output and cache bytes")
        self.assertIn("if: always()", cleanup)
        self.assertEqual(self.run_script(cleanup).returncode, 0)
        self.assertEqual(unrelated.read_text(), "preserve")
        self.assertTrue(receipt.is_file())
        self.assertTrue(
            all(
                not (self.work / name).exists()
                for name in ("dry-run", "upload", "hub-cache", "uv-cache")
            )
        )

    def test_only_receipts_are_retained_even_after_failure(self):
        step = shell.step_block(
            self.job, "Retain publication and complete immutable readback evidence"
        )
        self.assertIn("if: always()", step)
        self.assertIn("retention-days: 90", step)
        self.assertIn("if-no-files-found: error", step)
        self.assertIn("rare-disease-publication/evidence/", step)
        for name in ("dry-run", "upload", "hub-cache", "uv-cache"):
            self.assertNotIn("rare-disease-publication/" + name, step)
