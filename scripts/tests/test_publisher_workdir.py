"""Structural regression for the fixed publisher work-directory binding."""

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml


class PublisherWorkdirTests(unittest.TestCase):
    def test_pipeline_rechecks_latest_strict_before_preparing_inputs(self):
        path = Path(__file__).resolve().parents[2] / ".github/workflows/publish-hf.yml"
        jobs = yaml.load(path.read_text(), Loader=yaml.BaseLoader)["jobs"]
        pipeline = jobs["hosted-pipeline"]
        self.assertEqual(pipeline["needs"], "strict-gate")
        checkout, installer, gate, prepare, *_ = pipeline["steps"]
        self.assertEqual(checkout["with"]["ref"], "${{ github.sha }}")
        self.assertTrue(installer["uses"].startswith("astral-sh/setup-uv@"))
        self.assertEqual(prepare["id"], "environment")
        self.assertEqual(gate["id"], "gate")
        self.assertEqual(gate["timeout-minutes"], "3")
        self.assertNotIn("continue-on-error", gate)
        self.assertNotIn("if", gate)
        self.assertEqual(gate["env"]["GH_TOKEN"], "${{ github.token }}")
        self.assertNotIn("HF_OIDC_RESOURCE", gate["env"])
        self.assertEqual(pipeline["env"]["SOURCE_REVISION"], "${{ github.sha }}")
        script = gate["run"]
        self.assertIn("set -euo pipefail", script)
        self.assertNotIn("gh api", script)
        # Exercise the actual shell boundary without a token or network access.
        stub = 'uv() { printf "%s\\n" "$@" > "$PIPELINE_WORK/args"; return "$RESULT"; }\n'
        for status in (0, 1):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as temp:
                revision = "1" * 40
                result = subprocess.run(
                    ["bash", "-eo", "pipefail", "-c", stub + script],
                    cwd=temp,
                    env={"PIPELINE_WORK": temp, "SOURCE_REVISION": revision, "RESULT": str(status)},
                    capture_output=True,
                    timeout=10,
                )
                self.assertEqual(result.returncode, status)
                self.assertEqual(
                    (Path(temp) / "args").read_text().splitlines(),
                    [
                        "run",
                        "--no-project",
                        "--python",
                        "3.15.2",
                        "python",
                        "scripts/publisher_strict_gate.py",
                        "--source-revision",
                        revision,
                        "--receipt",
                        f"{temp}/receipts/bronze-strict-gate.json",
                    ],
                )

    def test_original_assurance_release_is_read_only_and_attested_at_its_own_revision(self):
        root = Path(__file__).resolve().parents[2]
        yaml_text = (root / ".github/workflows/publish-hf.yml").read_text()
        jobs = yaml.load(yaml_text, Loader=yaml.BaseLoader)["jobs"]
        job = jobs["hosted-assurance"]
        self.assertEqual(job["needs"], "strict-gate")
        self.assertEqual(job["permissions"], {"contents": "read", "actions": "read"})
        env = job["env"]
        plan = (root / env["ASSURANCE_PLAN"]).read_bytes()
        self.assertEqual(hashlib.sha256(plan).hexdigest(), env["ASSURANCE_PLAN_SHA256"])
        (release,) = json.loads(plan)["input_releases"]
        self.assertEqual(release["mode"], "reuse")
        self.assertEqual(release["revision"], env["ASSURANCE_REVISION"])
        self.assertEqual(release["consumer_stages"], [])
        self.assertEqual(release["manifest_sha256"], env["ASSURANCE_MANIFEST_SHA256"])
        self.assertEqual(release["manifest"], env["ASSURANCE_MANIFEST"])
        self.assertEqual(release["id"], "2026-12-11-assurance-metadata")
        manifest = (root / release["manifest"]).read_bytes()
        self.assertEqual(hashlib.sha256(manifest).hexdigest(), release["manifest_sha256"])
        self.assertNotIn("HF_OIDC_RESOURCE", str(job))
        self.assertNotIn("--upload", str(job))
        self.assertNotIn("actions/attest-", str(job))
        steps = job["steps"]
        gate = next(step["run"] for step in steps if step.get("id") == "activation")
        self.assertIn("git ls-remote --exit-code origin refs/heads/main", gate)
        # Exercise the real selector after the checkout checks, without a remote or a token.
        selector = gate[gate.index('if [[ "$GITHUB_EVENT_NAME"') :]
        for event, changes, expected in (
            ("push", {}, "verify=false"),
            ("schedule", {}, None),
            ("workflow_dispatch", {}, "verify=true"),
            ("workflow_dispatch", {"SELECTED_RELEASE": "other"}, None),
            ("workflow_dispatch", {"ASSURANCE_PLAN_SHA256": "0" * 64}, None),
            ("workflow_dispatch", {"ASSURANCE_MANIFEST_SHA256": "0" * 64}, None),
        ):
            with self.subTest(event=event, changes=changes), tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "output"
                run = subprocess.run(
                    ["bash", "-euo", "pipefail", "-c", selector],
                    cwd=root,
                    env={
                        **env,
                        "GITHUB_EVENT_NAME": event,
                        "GITHUB_OUTPUT": str(output),
                        "GITHUB_RUN_ATTEMPT": "2",
                        "SELECTED_RELEASE": release["id"],
                        **changes,
                    },
                    timeout=10,
                    capture_output=True,
                )
                if expected is None:
                    self.assertNotEqual(run.returncode, 0)
                    self.assertFalse(output.exists())
                else:
                    self.assertEqual(run.returncode, 0, run.stderr)
                    lines = [expected] if event == "push" else [expected, "evidence-attempt=2"]
                    self.assertEqual(output.read_text().splitlines(), lines)
        calls = [
            step["run"] for step in steps if "pipeline.py publish-inputs" in step.get("run", "")
        ]
        self.assertEqual(len(calls), 2)
        for command in calls:
            self.assertIn('--revision "$ASSURANCE_REVISION"', command)
            self.assertIn('--source-revision "$SOURCE_REVISION"', command)
        match = next(s["run"] for s in steps if "pipeline.inspect_input(" in s.get("run", ""))
        self.assertIn('for name in ("dry-run.json", "replay.json"):', match)
        self.assertIn("pipeline.verify_publication_receipt(", match)
        self.assertIn("(work / name).read_bytes(), plan, source, revision, checked", match)
        consumer = jobs["verify-assurance-release"]
        self.assertEqual(consumer["needs"], "hosted-assurance")
        self.assertEqual(consumer["permissions"]["attestations"], "read")
        original = env["ASSURANCE_ORIGINAL_SOURCE"]
        self.assertEqual(consumer["env"]["ASSURANCE_ORIGINAL_SOURCE"], original)
        self.assertEqual(consumer["env"]["ORIGINAL_RUN_ID"], "48676373583")
        self.assertEqual(consumer["env"]["ORIGINAL_ATTEMPT"], "1")
        replay = next(
            s["run"] for s in consumer["steps"] if "attested_evidence.py" in s.get("run", "")
        )
        self.assertIn('--run-attempt "$ORIGINAL_ATTEMPT"', replay)
        self.assertIn('"$ASSURANCE_ORIGINAL_SOURCE" publish-hf.yml "$ORIGINAL_RUN_ID"', replay)
        self.assertEqual(replay.count("if verify "), 4)
        handoff = (
            root
            / "research/qualification/venomics-designs-2026-12-11"
            / "integration-handoff-2026-12-11.json"
        )
        received = json.loads(handoff.read_bytes())["predecessor"]["receiving_main_qualification"]
        signer = received["publisher_receiving"]
        subject = signer["subject"]
        run_id = consumer["env"]["ORIGINAL_RUN_ID"]
        attempt = consumer["env"]["ORIGINAL_ATTEMPT"]
        self.assertEqual(subject["producer_run_id"], run_id)
        self.assertEqual(subject["producer_run_attempt"], attempt)
        self.assertEqual(subject["original_release_source_revision"], original)
        reference = next(
            s["run"] for s in steps if "historical_attestation_reference" in s.get("run", "")
        )
        self.assertIn(signer["attestation_url"], reference)
        self.assertIn(signer["producer_file_sha256"]["attestation-bundle.jsonl"], reference)
        self.assertIn(f'"run_id": "{run_id}"', reference)
        self.assertIn(f'"run_attempt": "{attempt}"', reference)

    def test_each_producer_supplies_the_downloaded_artifact_identity(self):
        root = Path(__file__).resolve().parents[2] / ".github/workflows"
        jobs = yaml.load((root / "publish-hf.yml").read_text(), Loader=yaml.BaseLoader)["jobs"]
        refresh = yaml.load(
            (root / "catalogue-source-refresh.yml").read_text(), Loader=yaml.BaseLoader
        )
        routes = (
            ("catalogue-native-enrichment", "catalogue-discovery", "catalogue", "bundle"),
            ("hosted-catalogue", "catalogue-discovery", "catalogue", "bundle"),
            ("verify-assurance-release", "hosted-assurance", "assurance", "evidence"),
        )
        for receiver, producer, kind, step_id in routes:
            with self.subTest(receiver=receiver):
                catalogue = kind == "catalogue"
                job = refresh["jobs"]["discovery"] if catalogue else jobs[producer]
                script = "bash scripts/check_publisher_artifact.sh " + kind
                steps = jobs[receiver]["steps"]
                [preflight] = [s for s in steps if s.get("run") == script]
                [download] = [
                    s for s in steps if s.get("uses", "").startswith("actions/download-artifact@")
                ]
                self.assertEqual(steps.index(download), steps.index(preflight) + 1)
                self.assertNotIn("continue-on-error", preflight)
                self.assertNotIn("continue-on-error", download)
                self.assertNotIn("if", preflight)
                self.assertNotIn("if", download)
                self.assertEqual(download["with"]["digest-mismatch"], "error")
                self.assertTrue(
                    {"name", "pattern", "run-id", "repository", "github-token"}.isdisjoint(
                        download["with"]
                    )
                )
                [upload] = [s for s in job["steps"] if s.get("id") == step_id]
                self.assertTrue(upload["uses"].startswith("actions/upload-artifact@"))
                for field in ("artifact-id", "artifact-digest"):
                    pin = "${{ needs." + producer + ".outputs." + field + " }}"
                    self.assertEqual(preflight["env"][field.upper().replace("-", "_")], pin)
                    self.assertEqual(
                        job["outputs"][field], "${{ steps." + step_id + ".outputs." + field + " }}"
                    )
                    if catalogue:
                        output = refresh["on"]["workflow_call"]["outputs"][field]
                        self.assertEqual(
                            output["value"], "${{ jobs.discovery.outputs." + field + " }}"
                        )
                    if field == "artifact-id":
                        self.assertEqual(download["with"]["artifact-ids"], pin)
                if catalogue:
                    self.assertEqual(
                        preflight["env"]["ARTIFACT_NAME"],
                        "${{ needs.catalogue-discovery.outputs.artifact }}",
                    )
                    self.assertEqual(
                        upload["with"]["name"], "${{ steps.profile.outputs.artifact }}"
                    )
                    profile = next(s for s in job["steps"] if s.get("id") == "profile")
                    self.assertIn(
                        '"$GITHUB_SHA" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT"', profile["run"]
                    )
                else:
                    self.assertEqual(
                        preflight["env"]["ARTIFACT_NAME"],
                        upload["with"]["name"].replace(
                            "github.run_attempt", "needs.hosted-assurance.outputs.evidence-attempt"
                        ),
                    )

    def test_artifact_check_binds_exact_upload_before_download_without_credentials(self):
        root = Path(__file__).resolve().parents[2]
        source = "a" * 40
        digest = "b" * 64
        repo = "edithatogo/rare-venomics"
        run = dict(
            repository_id=1467227964,
            head_repository_id=1467227964,
            id=12345678901,
            head_branch="main",
            head_sha=source,
        )
        with tempfile.TemporaryDirectory() as tmp:
            # Only the two read commands are simulated. jq and the full script run locally.
            for tool, command in (
                (
                    "git",
                    'test "$*" = "rev-parse HEAD" && echo "$HEAD_FIXTURE" && exit "${GIT_EXIT:-0}"',
                ),
                (
                    "gh",
                    f'test "$*" = "api repos/{repo}/actions/artifacts/12345678902" && printf "%s" "$PROVIDER_FIXTURE" && exit "${{GH_EXIT:-0}}"',
                ),
            ):
                shim = Path(tmp) / tool
                shim.write_text("#!/bin/bash\n" + command + "\n")
                shim.chmod(0o700)
            for kind, prefix in (
                ("catalogue", "searchright-catalogue"),
                ("assurance", "assurance-metadata-replay"),
            ):
                name = f"{prefix}-{source}-12345678901-2"
                record = dict(
                    name=name,
                    id=12345678902,
                    expired=False,
                    digest="sha256:" + digest,
                    workflow_run=run,
                )
                env = dict(
                    PATH=tmp + ":/usr/bin:/bin",
                    HEAD_FIXTURE=source,
                    GITHUB_SHA=source,
                    GITHUB_REPOSITORY=repo,
                    GITHUB_REPOSITORY_ID="1467227964",
                    GITHUB_REF="refs/heads/main",
                    GITHUB_RUN_ID="12345678901",
                    GITHUB_RUN_ATTEMPT="3",
                    ARTIFACT_ID="12345678902",
                    ARTIFACT_DIGEST=digest,
                    ARTIFACT_NAME=name,
                )
                cases = [
                    ({}, {}, True),
                    ({"GITHUB_RUN_ATTEMPT": "2"}, {}, True),
                    ({"GITHUB_RUN_ATTEMPT": "1"}, {}, False),
                    ({"ARTIFACT_ID": ""}, {}, False),
                    ({"ARTIFACT_ID": "12345678902,5"}, {}, False),
                    ({"ARTIFACT_DIGEST": ""}, {}, False),
                    ({"ARTIFACT_DIGEST": "e" * 64}, {}, False),
                    ({"HEAD_FIXTURE": "0" * 40}, {}, False),
                    ({"GIT_EXIT": "1"}, {}, False),
                    ({"GH_EXIT": "1"}, {}, False),
                    ({"GITHUB_REF": "refs/heads/test"}, {}, False),
                    ({"GITHUB_REPOSITORY": "other/project"}, {}, False),
                    ({"GITHUB_REPOSITORY_ID": "1"}, {}, False),
                    ({"ARTIFACT_NAME": name + "0"}, {"name": name + "0"}, False),
                    ({"ARTIFACT_NAME": "other-2"}, {"name": "other-2"}, False),
                    ({}, {"name": name + "0"}, False),
                    ({}, {"expired": True}, False),
                    ({}, {"id": "12345678902"}, False),
                    ({}, {"id": 12345678903}, False),
                    ({}, {"digest": None}, False),
                    ({}, {"digest": "sha256:" + "c" * 64}, False),
                ]
                for field, value in (
                    ("head_sha", "0" * 40),
                    ("head_branch", "other"),
                    ("id", 9876543210),
                    ("repository_id", 1),
                    ("head_repository_id", 1),
                ):
                    cases.append(({}, {"workflow_run": dict(run, **{field: value})}, False))
                for i, (change, meta, allowed) in enumerate(cases):
                    with self.subTest(kind=kind, case=i):
                        run_env = {
                            **env,
                            **change,
                            "PROVIDER_FIXTURE": json.dumps({**record, **meta}),
                        }
                        result = subprocess.run(
                            ["bash", "scripts/check_publisher_artifact.sh", kind],
                            cwd=root,
                            env=run_env,
                            timeout=10,
                            capture_output=True,
                        )
                        self.assertEqual(result.returncode == 0, allowed, result.stderr)
                        self.assertEqual(result.stdout, b"")

    def test_acquisition_distinguishes_a_new_main_revision_from_a_failed_lookup(self):
        path = Path(__file__).resolve().parents[2] / ".github/workflows/publish-hf.yml"
        job = yaml.load(path.read_text(), Loader=yaml.BaseLoader)["jobs"]["hosted-pipeline"]
        [script] = [s["run"] for s in job["steps"] if s.get("id") == "inputs"]
        guard, selection, _ = script.partition("selection=()")
        self.assertTrue(selection)
        revision = "1" * 40
        other = "2" * 40
        ref = "\trefs/heads/main"
        # Exercise the actual check. Only the checkout and the bounded remote read are mocked.
        fake = r"""
git() {
    test "$*" = "rev-parse HEAD" || exit 2
    printf '%s\n' "$HEAD_RESULT"
    return "$HEAD_CODE"
}
timeout() {
    test "$*" = "--kill-after=5s 60s git ls-remote --exit-code origin refs/heads/main" || exit 2
    printf '%s\n' "$REMOTE_RESULT"
    return "$REMOTE_CODE"
}
"""
        env = dict(
            SOURCE_REVISION=revision,
            HEAD_RESULT=revision,
            HEAD_CODE="0",
            REMOTE_RESULT=revision + ref,
            REMOTE_CODE="0",
        )
        cases = [
            ({}, ""),
            ({"SOURCE_REVISION": "not-a-revision"}, "request_format"),
            ({"HEAD_CODE": "1"}, "checkout_lookup"),
            ({"HEAD_RESULT": "malformed"}, "checkout_format"),
            ({"HEAD_RESULT": other}, "checkout_mismatch"),
            ({"REMOTE_CODE": "1"}, "main_lookup"),
            ({"REMOTE_CODE": "124"}, "main_lookup"),
            ({"REMOTE_RESULT": revision + "\trefs/heads/other"}, "main_format"),
            ({"REMOTE_RESULT": revision + ref + "\n" + revision + ref}, "main_format"),
            ({"REMOTE_RESULT": other + ref}, "main_mismatch"),
        ]
        for change, reason in cases:
            with self.subTest(reason=reason):
                result = subprocess.run(
                    ["bash", "-c", fake + guard],
                    env={**env, **change},
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.returncode, int(bool(reason)), result.stderr)
                expected = f"::error::Bronze acquisition failed at {reason}\n" if reason else ""
                self.assertEqual(result.stderr, expected)

    def test_serial_publication_reserves_time_to_inventory_and_reconcile(self):
        path = Path(__file__).resolve().parents[2] / ".github/workflows/publish-hf.yml"
        job = path.read_text().split("\n  hosted-pipeline:\n")[1].split("\n  hosted-v01:\n")[0]
        header, *steps = job.split("\n      - ")
        self.assertIn("\n    timeout-minutes: 120\n", header)
        self.assertNotIn("strategy:", header)
        [upload] = [s for s in steps if "id: inputs\n" in s]
        self.assertIn("timeout-minutes: 90\n", upload)
        self.assertIn("continue-on-error: true", upload)
        self.assertIn("set -euo pipefail", upload)
        self.assertIn("current=$(timeout --kill-after=5s 60s git ls-remote --exit-code", upload)
        self.assertIn('test "$current" = "$SOURCE_REVISION"', upload)
        # Fail the process before the runner can cancel the rest of the job.
        self.assertIn(
            "exec timeout --kill-after=30s 87m uv run --project tools/hf-release "
            "--frozen python tools/hf-release/pipeline.py publish-inputs",
            upload,
        )
        self.assertLess(upload.index('test "$current"'), upload.index("exec timeout"))
        [inventory] = [s for s in steps if "id: inventory\n" in s]
        self.assertIn("timeout-minutes: 15\n", inventory)
        self.assertNotIn("continue-on-error", inventory)
        for step_id in ("bronze", "bronze_artifact"):
            [retained] = [s for s in steps if f"id: {step_id}\n" in s]
            self.assertIn("if: always() && steps.environment.outcome == 'success'", retained)
        self.assertLess(job.index("id: inputs"), job.index("id: inventory"))
        self.assertLess(job.index("id: inventory"), job.index("id: bronze_artifact"))
        self.assertIn("steps.inputs.outcome == 'failure'", job)

    def test_pipeline_steps_use_explicit_runner_local_workdir(self):
        path = Path(__file__).resolve().parents[2] / ".github/workflows/publish-hf.yml"
        workflow = path.read_text(encoding="utf-8")
        job = workflow.split("\n  hosted-pipeline:\n", 1)[1]
        job = job.split("\n  hosted-v01:\n", 1)[0]
        steps = job.split("\n      - ")[1:]
        consumers = [step for step in steps if "PIPELINE_WORK" in step]
        binding = "\n          PIPELINE_WORK: ${{ runner.temp }}/atlas-pipeline\n"
        # Include the fixed synthetic replay preservation step.
        self.assertEqual(len(consumers), 9)
        self.assertNotIn("$GITHUB_ENV", job)
        for step in consumers:
            with self.subTest(step=step.splitlines()[0]):
                self.assertIn(binding, step)


if __name__ == "__main__":
    unittest.main()
