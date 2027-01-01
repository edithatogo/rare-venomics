"""Fail-closed public-source qualification before any publisher credential job."""

import copy
import importlib.util
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "publisher_gate", ROOT / "scripts/publisher_strict_gate.py"
)
assert SPEC is not None and SPEC.loader is not None
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)
SHA = "a" * 40


def run_record(**changes):
    run = {
        "id": 10,
        "run_attempt": 1,
        "workflow_id": gate.WORKFLOW_ID,
        "name": "Strict CI",
        "path": gate.WORKFLOW_PATH,
        "event": "push",
        "head_branch": "main",
        "head_sha": SHA,
        "repository": {"id": gate.REPOSITORY_ID, "full_name": gate.REPOSITORY},
        "head_repository": {"id": gate.REPOSITORY_ID, "full_name": gate.REPOSITORY},
        "status": "completed",
        "conclusion": "success",
    }
    run.update(changes)
    return run


def payload(*runs):
    return {"total_count": len(runs), "workflow_runs": list(runs)}


def context():
    return {
        "GITHUB_REPOSITORY": gate.REPOSITORY,
        "GITHUB_REPOSITORY_ID": str(gate.REPOSITORY_ID),
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": SHA,
        "GITHUB_WORKFLOW_REF": gate.PUBLISHER_REF,
        "GITHUB_EVENT_NAME": "push",
    }


class StrictIdentityTests(unittest.TestCase):
    def test_only_completed_success_is_accepted(self):
        run = run_record()
        self.assertEqual(gate.successful_run(payload(run), SHA), run)
        self.assertIsNone(gate.successful_run(payload(), SHA))
        for status in ("queued", "in_progress", "waiting", "pending", "requested"):
            with self.subTest(status=status):
                self.assertIsNone(
                    gate.successful_run(payload(run_record(status=status, conclusion=None)), SHA)
                )

    def test_failed_cancelled_skipped_unknown_or_inconsistent_status_cannot_pass(self):
        for conclusion in (
            "failure",
            "cancelled",
            "timed_out",
            "neutral",
            "skipped",
            None,
            "unknown",
        ):
            with self.subTest(conclusion=conclusion), self.assertRaises(gate.GateError):
                gate.successful_run(payload(run_record(conclusion=conclusion)), SHA)
        for status in (None, [], "unknown", "queued"):
            with self.subTest(status=status), self.assertRaises(gate.GateError):
                gate.successful_run(payload(run_record(status=status)), SHA)

    def test_identity_mismatches_cannot_authorise_publication(self):
        changes = {
            "workflow_id": [0, float(gate.WORKFLOW_ID), "426826710"],
            "name": ["Different CI", None],
            "path": [".github/workflows/other.yml", None],
            "event": ["pull_request", "workflow_dispatch", None],
            "head_branch": ["feature", None],
            "head_sha": ["b" * 40, None],
            "id": [0, -1, True, "10"],
            "run_attempt": [0, True, None],
            "repository": [None, {}, {"id": gate.REPOSITORY_ID, "full_name": "someone/fork"}],
            "head_repository": [
                None,
                {"id": 1, "full_name": gate.REPOSITORY},
                {"id": float(gate.REPOSITORY_ID), "full_name": gate.REPOSITORY},
            ],
        }
        for key, values in changes.items():
            for value in values:
                with self.subTest(field=key, value=value), self.assertRaises(gate.GateError):
                    gate.successful_run(payload(run_record(**{key: value})), SHA)

    def test_invalid_duplicate_or_truncated_response_cannot_pass(self):
        bad = [
            None,
            [],
            {},
            {"workflow_runs": None},
            payload(None),
            payload(run_record(), run_record()),
        ]
        missing = payload(run_record())
        missing["total_count"] = 2
        bad.append(missing)
        boolean = payload(run_record())
        boolean["total_count"] = True
        bad.append(boolean)
        for response in bad:
            with self.subTest(response=response), self.assertRaises(gate.GateError):
                gate.successful_run(response, SHA)

    def test_old_success_cannot_hide_newer_failed_or_pending_run(self):
        older = run_record(id=9)
        with self.assertRaises(gate.GateError):
            gate.successful_run(payload(older, run_record(conclusion="failure")), SHA)
        self.assertIsNone(
            gate.successful_run(
                payload(older, run_record(status="in_progress", conclusion=None)), SHA
            )
        )
        newer = run_record(id=11)
        self.assertEqual(
            gate.successful_run(payload(newer, run_record(conclusion="failure")), SHA), newer
        )

    def test_publisher_context_is_exact_and_event_allowlisted(self):
        for event in ("push", "schedule", "workflow_dispatch"):
            with patch.dict(os.environ, {**context(), "GITHUB_EVENT_NAME": event}, clear=True):
                gate.require_context(SHA)
        for key in context():
            altered = {**context(), key: "different"}
            with patch.dict(os.environ, altered, clear=True), self.subTest(field=key):
                with self.assertRaises(gate.GateError):
                    gate.require_context(SHA)
        for revision in ("", "main", SHA.upper(), "a" * 39):
            with patch.dict(os.environ, context(), clear=True), self.subTest(revision=revision):
                with self.assertRaises(gate.GateError):
                    gate.require_context(revision)


class WaitAndReceiptTests(unittest.TestCase):
    def test_pending_then_success_rechecks_source_and_records_exact_run(self):
        clock = [100.0]

        def advance(seconds):
            clock[0] += seconds

        responses = [json.dumps(payload()), json.dumps(payload(run_record()))]
        with (
            patch.dict(os.environ, context(), clear=True),
            patch.object(gate, "require_current_source") as current,
            patch.object(gate, "read_command", side_effect=responses) as read,
            patch.object(gate.time, "monotonic", side_effect=lambda: clock[0]),
            patch.object(gate.time, "sleep", side_effect=advance),
        ):
            result = gate.wait_for_strict(SHA)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["strict_run_id"], 10)
        self.assertEqual(result["strict_run_attempt"], 1)
        self.assertEqual(result["polls"], 2)
        self.assertEqual(result["elapsed_seconds"], gate.POLL_SECONDS)
        self.assertFalse(result["scientific_admission"])
        self.assertEqual(current.call_count, 3)
        self.assertEqual(read.call_count, 2)
        self.assertNotIn("status=success", read.call_args.args[0][-1])

    def test_source_advance_after_success_response_is_rejected(self):
        with (
            patch.dict(os.environ, context(), clear=True),
            patch.object(gate, "read_command", return_value=json.dumps(payload(run_record()))),
            patch.object(
                gate,
                "require_current_source",
                side_effect=[None, gate.GateError("source advanced")],
            ),
            self.assertRaises(gate.GateError),
        ):
            gate.wait_for_strict(SHA)

    def test_missing_ci_stops_at_deadline(self):
        with (
            patch.dict(os.environ, context(), clear=True),
            patch.object(gate, "WAIT_SECONDS", 1),
            patch.object(gate, "require_current_source"),
            patch.object(gate, "read_command", return_value=json.dumps(payload())),
            patch.object(gate.time, "monotonic", side_effect=[0.0, 2.0]),
            patch.object(gate.time, "sleep") as sleep,
            self.assertRaisesRegex(gate.GateError, "timed out"),
        ):
            gate.wait_for_strict(SHA)
        sleep.assert_not_called()

    def test_local_or_remote_source_drift_is_rejected(self):
        for head, remote in (
            ("b" * 40, f"{SHA}\trefs/heads/main\n"),
            (SHA, "b" * 40 + "\trefs/heads/main\n"),
            (SHA, f"{SHA}\trefs/heads/other\n"),
            (SHA, ""),
        ):
            with (
                self.subTest(head=head, remote=remote),
                patch.object(gate, "read_command", side_effect=[head, remote]),
                self.assertRaises(gate.GateError),
            ):
                gate.require_current_source(SHA, 100.0)
        with patch.object(gate, "read_command", side_effect=[SHA, f"{SHA}\trefs/heads/main\n"]):
            gate.require_current_source(SHA, 100.0)

    def test_read_command_is_bounded_and_never_uses_a_shell(self):
        completed = subprocess.CompletedProcess(["gh"], 0, stdout="{}")
        with (
            patch.object(gate.time, "monotonic", return_value=100.0),
            patch.object(gate.subprocess, "run", return_value=completed) as run,
        ):
            self.assertEqual(gate.read_command(["gh", "api", "fixed-path"], 102.0), "{}")
        self.assertEqual(run.call_args.kwargs["timeout"], 2)
        self.assertTrue(run.call_args.kwargs["check"])
        self.assertNotIn("shell", run.call_args.kwargs)
        with (
            patch.object(gate.time, "monotonic", return_value=100.0),
            patch.object(gate.subprocess, "run") as run,
            self.assertRaises(gate.GateError),
        ):
            gate.read_command(["gh"], 99.0)
        run.assert_not_called()

    def test_receipt_retains_failure_without_request_details(self):
        errors = (
            gate.GateError("Strict CI completed without success"),
            OSError("sensitive request"),
            subprocess.TimeoutExpired(["private-request"], 30),
            subprocess.CalledProcessError(1, ["private-request"], stderr="sensitive request"),
            json.JSONDecodeError("private-response", "private-response", 0),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            for error in errors:
                with (
                    self.subTest(error=type(error).__name__),
                    patch.object(gate, "wait_for_strict", side_effect=error),
                ):
                    self.assertEqual(
                        gate.main(["--source-revision", SHA, "--receipt", str(path)]), 1
                    )
                receipt = json.loads(path.read_text())
                self.assertEqual(receipt["status"], "failed")
                self.assertEqual(receipt["failure_type"], type(error).__name__)
                self.assertFalse(receipt["scientific_admission"])
                self.assertNotIn("sensitive", path.read_text())
                self.assertNotIn("private-", path.read_text())
            result = {"schema_version": 1, "status": "passed", "source_revision": SHA}
            with patch.object(gate, "wait_for_strict", return_value=copy.deepcopy(result)):
                self.assertEqual(gate.main(["--source-revision", SHA, "--receipt", str(path)]), 0)
            self.assertEqual(json.loads(path.read_text()), result)


class WorkflowGateContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.publisher = (ROOT / ".github/workflows/publish-hf.yml").read_text()
        cls.legacy = (ROOT / ".github/workflows/publish-v01-public-metadata.yml").read_text()

    def job(self, name):
        match = re.search(
            rf"^  {re.escape(name)}:\n(.*?)(?=^  [a-zA-Z][\w-]*:|\Z)", self.publisher, re.M | re.S
        )
        self.assertIsNotNone(match, name)
        assert match is not None
        return match.group(1)

    def test_publisher_identity_and_existing_manual_schedule_routes_remain(self):
        triggers = self.publisher.split("\njobs:\n", 1)[0]
        self.assertIn("  push:\n    branches: [main]\n", triggers)
        self.assertIn("  workflow_dispatch:\n", triggers)
        self.assertIn("    - cron: '17 */6 * * *'", triggers)
        self.assertNotIn("workflow_call:", triggers)
        self.assertNotIn("workflow_run:", triggers)
        self.assertIn(
            "  group: hf-publication-rare-omics-atlas\n  cancel-in-progress: false", triggers
        )
        self.assertIn("github.event_name == 'workflow_dispatch'", self.job("publish"))
        self.assertNotIn("needs:", self.job("publish"))

    def test_read_only_gate_precedes_every_automatic_credential_job(self):
        read_only = self.job("strict-gate")
        self.assertIn("    permissions:\n      contents: read\n      actions: read", read_only)
        self.assertNotIn("id-token:", read_only)
        self.assertNotIn("secrets.", read_only)
        self.assertNotIn("HF_TOKEN", read_only)
        self.assertNotIn("HF_OIDC_RESOURCE", read_only)
        self.assertIn('--receipt "$RUNNER_TEMP/publisher-strict-gate.json"', read_only)
        for name in ("hosted-pipeline", "hosted-v01", "hosted-estate"):
            with self.subTest(job=name):
                job = self.job(name)
                self.assertIn("    needs: strict-gate\n", job)
                self.assertIn("github.repository_id == '1467227964'", job)
                self.assertIn("github.repository == 'edithatogo/rare-venomics'", job)
                self.assertIn("github.ref == 'refs/heads/main'", job)
                self.assertIn("github.event_name == 'push'", job)
                self.assertNotIn("always()", job.split("    steps:\n", 1)[0])

    def test_retired_legacy_entry_has_no_automatic_trigger_or_publication_credentials(self):
        self.assertIn("on:\n  workflow_dispatch:\n", self.legacy)
        self.assertNotIn("workflow_run", self.legacy)
        self.assertNotIn("workflow_call", self.legacy)
        self.assertNotIn("secrets.", self.legacy)
        self.assertNotIn("HF_TOKEN", self.legacy)
        self.assertNotIn("id-token:", self.legacy)
        self.assertNotIn("publisher.py", self.legacy)
        self.assertNotIn("--upload", self.legacy)
        self.assertIn("permissions:\n  contents: read\n", self.legacy)
        self.assertIn("target hosted-v01, release 2026-11-25-v01", self.legacy)
        self.assertIn("hf-trusted-publisher-2026-12-08/README.md", self.legacy)
        self.assertNotIn("legacy-v01:", self.publisher)
        self.assertNotIn("secrets: inherit", self.publisher)

    def test_catalogue_failure_isolation_retains_exact_publication_authority(self):
        discovery = self.job("catalogue-discovery")
        self.assertIn("    needs: strict-gate\n", discovery)
        self.assertIn("    permissions:\n      contents: read\n", discovery)
        self.assertEqual(
            re.findall(r"^    uses: (.+)$", discovery, re.M),
            ["$/.github/workflows/catalogue-source-refresh.yml"],
        )
        for authority in ("id-token:", "secrets:", "HF_TOKEN", "HF_OIDC_RESOURCE"):
            self.assertNotIn(authority, discovery)

        publication = self.job("hosted-catalogue")
        header = publication.split("    steps:\n", 1)[0]
        self.assertIn("needs: [strict-gate, catalogue-discovery, hosted-pipeline]", header)
        # An unrelated input publisher may fail or be skipped; both actual
        # catalogue prerequisites must still have succeeded before credentials.
        required_conditions = (
            "always()",
            "needs.strict-gate.result == 'success'",
            "needs.catalogue-discovery.result == 'success'",
            "github.repository_id == '1467227964'",
            "github.repository == 'edithatogo/rare-venomics'",
            "github.ref == 'refs/heads/main'",
        )
        condition = re.search(r"^    if: >-\n(.*?)^    runs-on:", header, re.M | re.S)
        self.assertIsNotNone(condition)
        assert condition is not None
        self.assertEqual(" ".join(condition.group(1).split()), " && ".join(required_conditions))
        self.assertNotIn("needs.hosted-pipeline.result == 'success'", header)
        self.assertIn(
            "ARTIFACT_NAME: ${{ needs.catalogue-discovery.outputs.artifact }}", publication
        )
        self.assertIn(
            "artifact-ids: ${{ needs.catalogue-discovery.outputs.artifact-id }}", publication
        )
        self.assertIn(
            "ARTIFACT_DIGEST: ${{ needs.catalogue-discovery.outputs.artifact-digest }}", publication
        )
        self.assertLess(
            publication.index("check_publisher_artifact.sh catalogue"),
            publication.index("actions/download-artifact@"),
        )
        self.assertNotIn("run-id:", publication)
        self.assertNotIn("secrets.", publication)
        recheck = publication.index("scripts/publisher_strict_gate.py")
        credential = publication.index("HF_OIDC_RESOURCE: datasets/edithatogo/rare-omics-atlas")
        upload = publication.index("--upload")
        self.assertLess(recheck, credential)
        self.assertLess(credential, upload)
        self.assertIn('--source-revision "$SOURCE_REVISION"', publication[recheck:credential])
        self.assertIn("SOURCE_REVISION: ${{ github.sha }}", header)

    def test_fixed_activations_and_last_moment_main_checks_remain(self):
        v01 = self.job("hosted-v01")
        self.assertIn("4e0fcc255351e5b557d731916413d55e8dd5bb61789733c1c1cb99ecb97db7b6", v01)
        self.assertIn("--upload --no-overwrite", v01)
        self.assertNotIn("--fetch-sources", v01)
        self.assertIn('test "$SELECTED_RELEASE" = 2026-11-25-v01', v01)
        self.assertIn("HF_OIDC_RESOURCE: datasets/edithatogo/rare-omics-atlas", v01)
        for name, marker in (
            ("hosted-v01", "oidc-v01-initial-activation-2026-12"),
            ("hosted-estate", "oidc-estate-row-initial-activation-2026-12"),
        ):
            with self.subTest(job=name):
                job = self.job(name)
                self.assertIn('if [[ "$GITHUB_EVENT_NAME" == push ]]; then', job)
                self.assertIn(marker, job)
                self.assertIn("echo 'publish=false' >> \"$GITHUB_OUTPUT\"", job)
                self.assertGreaterEqual(
                    job.count("git ls-remote --exit-code origin refs/heads/main"), 2
                )


if __name__ == "__main__":
    unittest.main()
