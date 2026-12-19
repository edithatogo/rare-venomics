"""Failure-oriented tests for immutable synthetic performance preservation."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import performance_evidence as evidence  # noqa: E402

REVISION = "a" * 40
PARENT = "b" * 40


def fixture():
    definition = {"repository": evidence.gate.REPOSITORY, "source_revision": REVISION}
    run_id = "sha256:" + evidence.pipeline.digest(evidence.canonical(definition))
    attempt = "github-123-1"
    record = {
        "definition": definition,
        "run_id": run_id,
        "attempt": {
            "id": attempt,
            "scientific_status": "not_assessed",
            "publication_status": "not_published",
        },
    }
    files = {name: b"{}\n" for name in evidence.RV_FILES}
    files["research-run.json"] = evidence.canonical(record)
    files["plan.json"] = evidence.canonical(
        {
            "run_id": run_id,
            "attempt_id": attempt,
            "arms": {name: {"source_revision": REVISION} for name in ("baseline", "candidate")},
        }
    )
    files["receipt.json"] = evidence.canonical(
        {
            "scientific_admission": False,
            "speedup_claim": False,
            "acceptance_authorized": False,
            "research_envelope_validation": "central_verifier_not_executed",
        }
    )
    files["oracle-binding.json"] = evidence.canonical(
        {
            "scope": "invented_HM450_native_intermediate_summary_only",
        }
    )
    files["artifact-hashes.json"] = evidence.canonical(
        {
            name: {"size_bytes": len(raw), "sha256": evidence.pipeline.digest(raw)}
            for name, raw in files.items()
            if name != "artifact-hashes.json"
        }
    )
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_STORED) as archive:
        for name, raw in files.items():
            archive.writestr(name, raw)
    zipped = stream.getvalue()
    source = {
        "repository": evidence.gate.REPOSITORY,
        "repository_id": evidence.gate.REPOSITORY_ID,
        "workflow_path": ".github/workflows/native-methylaid-qc.yml",
        "workflow_id": 441936482,
        "source_revision": REVISION,
        "run_id": 123,
        "run_attempt": 1,
        "conclusion": "success",
        "artifact_id": 456,
        "artifact_name": "performance-canary-" + REVISION,
        "size_bytes": len(zipped),
        "sha256": evidence.pipeline.digest(zipped),
        "format": "rv_canary_v1",
        "block": None,
        "record_state": "complete",
        "worker_schema_verification": "not_executed",
        "zip_members": {name: len(raw) for name, raw in files.items()},
    }
    plan = {
        "schema_version": 1,
        "repo_id": evidence.pub.HUB_REPOSITORY,
        "purpose": "synthetic_performance_evidence_preservation",
        "scientific_admission": False,
        "performance_acceptance": False,
        "artifacts": [source],
    }
    return plan, source, files, zipped


def provider_run(source):
    return {
        "id": source["run_id"],
        "run_attempt": source["run_attempt"],
        "workflow_id": source["workflow_id"],
        "path": source["workflow_path"],
        "head_sha": source["source_revision"],
        "head_branch": "main",
        "event": "push",
        "status": "completed",
        "conclusion": source["conclusion"],
        "repository": {"id": source["repository_id"], "full_name": source["repository"]},
        "head_repository": {"id": source["repository_id"], "full_name": source["repository"]},
    }


def unpack(root, files):
    for name, raw in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)


def verifier_report(bundle, source):
    rows = []
    for name, _prefix, _plan, _raw in evidence.record_paths(source):
        if name not in source["zip_members"]:
            continue
        record = evidence.document((bundle / name).read_bytes())
        rows.append(
            {
                "record": name,
                "envelope": {
                    "envelope_valid": True,
                    "attempt_id": record["attempt"]["id"],
                    "run_id": record["run_id"],
                    "envelope_sha256": evidence.pipeline.digest(evidence.canonical(record)),
                    "scientific_status_verified": False,
                },
                "measurement": {"acceptance_authorized": False},
            }
        )
    return {"records": rows}


class ContractTests(unittest.TestCase):
    def test_observed_plan_and_synthetic_plan_keep_exact_archive_pins(self):
        actual = evidence.read_plan((evidence.ROOT / evidence.PLAN).read_bytes())
        self.assertEqual(actual["artifacts"][0]["artifact_id"], 17293841116)
        self.assertEqual(len(actual["artifacts"][0]["zip_members"]), 14)
        plan, source, _files, _zipped = fixture()
        self.assertEqual(evidence.read_plan(evidence.canonical(plan)), plan)
        self.assertEqual(evidence.archived_source(source)["head_revision"], REVISION)

    def test_changed_authority_identity_inventory_or_budgets_fail(self):
        plan, _source, _files, _zipped = fixture()
        mutations = [
            lambda p: p.update(scientific_admission=True),
            lambda p: p.update(performance_acceptance=True),
            lambda p: p.update(repo_id="different/target"),
            lambda p: p.update(artifacts=[]),
            lambda p: p["artifacts"].append(p["artifacts"][0]),
            lambda p: p["artifacts"][0].update(extra=True),
            lambda p: p["artifacts"][0].update(run_attempt=True),
            lambda p: p["artifacts"][0].update(size_bytes=evidence.MAX_ARCHIVE + 1),
            lambda p: p["artifacts"][0].update(source_revision="0" * 40),
            lambda p: p["artifacts"][0].update(sha256="main"),
            lambda p: p["artifacts"][0].update(repository="unrelated/repo"),
            lambda p: p["artifacts"][0].update(workflow_id=1),
            lambda p: p["artifacts"][0].update(artifact_name="other"),
            lambda p: p["artifacts"][0].update(conclusion="unknown"),
            lambda p: p["artifacts"][0].update(worker_schema_verification="unavailable"),
            lambda p: p["artifacts"][0].update(zip_members={"private-data.tsv": 1}),
            lambda p: p["artifacts"][0]["zip_members"].pop("raw-receipt.json"),
            lambda p: p["artifacts"][0]["zip_members"].update({"plan.json": True}),
            lambda p: p["artifacts"][0]["zip_members"].update(
                {"plan.json": evidence.MAX_MEMBER + 1}
            ),
            lambda p: p["artifacts"][0].update(
                record_state="failed_partial", zip_members={"plan.json": 2}
            ),
        ]
        for mutation in mutations:
            changed = copy.deepcopy(plan)
            mutation(changed)
            with (
                self.subTest(changed=changed),
                self.assertRaises((ValueError, evidence.pub.ReleaseError)),
            ):
                evidence.read_plan(evidence.canonical(changed))
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b"[]"):
            with self.assertRaises((ValueError, evidence.pub.ReleaseError)):
                evidence.document(raw)
        with patch.object(evidence, "MAX_MEMBER", 1), self.assertRaises(evidence.pub.ReleaseError):
            evidence.document(b"{}")
        with (
            patch.object(evidence, "MAX_UNPACKED", 1),
            self.assertRaises(evidence.pub.ReleaseError),
        ):
            evidence.read_plan(evidence.canonical(plan))

    def test_lm_formats_have_fixed_names_and_partial_failure_is_preserved(self):
        plan, source, _files, _zipped = fixture()
        source.update(
            repository="edithatogo/limma-rust",
            repository_id=1467383364,
            workflow_path=".github/workflows/performance-qualification.yml",
            workflow_id=987,
            format="lm_block_v1",
            block=0,
            artifact_name="limma-performance-block-0-123-1",
            worker_schema_verification="executed",
        )
        source["zip_members"] = {name: 1 for name in evidence.allowed_members(source)}
        evidence.read_plan(evidence.canonical(plan))
        self.assertEqual(len(evidence.record_paths(source)), 8)
        source["block"] = True
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.read_plan(evidence.canonical(plan))
        source.update(
            format="lm_cohort_v1", block=None, artifact_name="limma-performance-cohort-123-1"
        )
        source["zip_members"] = {name: 1 for name in evidence.allowed_members(source)}
        evidence.read_plan(evidence.canonical(plan))
        self.assertEqual(evidence.record_paths(source), [])
        source.update(
            record_state="failed_partial",
            conclusion="failure",
            worker_schema_verification="unavailable",
            zip_members={"failure.json": 1},
        )
        evidence.read_plan(evidence.canonical(plan))
        source["artifact_name"] = "wrong"
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.read_plan(evidence.canonical(plan))

    def test_provider_requires_exact_main_source_attempt_workflow_and_repository(self):
        _plan, source, _files, _zipped = fixture()
        value = provider_run(source)
        evidence.validate_run(value, source)
        for field, replacement in (
            ("run_attempt", 2),
            ("head_sha", "c" * 40),
            ("head_branch", "draft"),
            ("event", "pull_request"),
            ("workflow_id", 1),
            ("path", "other.yml"),
            ("conclusion", "failure"),
            ("repository", {}),
        ):
            changed = {**value, field: replacement}
            with self.subTest(field=field), self.assertRaises(evidence.pub.ReleaseError):
                evidence.validate_run(changed, source)

    def test_received_verifier_closure_is_checked_before_execution(self):
        paths = [
            "scripts/performance_measurement.py",
            "scripts/bounded_process.py",
            "scripts/paired_performance_budget.py",
            "scripts/research_evidence.py",
            "schemas/research-evidence-run.schema.json",
            "tooling/estate-evidence-requirements.txt",
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pin_path = root / evidence.PIN
            pin_path.parent.mkdir(parents=True)
            pin_path.write_text("{}")
            files = []
            for name in paths:
                path = root / "verifier" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixed\n")
                files.append(
                    {
                        "path": name,
                        "size_bytes": 6,
                        "sha256": evidence.pipeline.digest(b"fixed\n"),
                        "git_blob": evidence.canary.git_blob(b"fixed\n"),
                    }
                )
            pin = {
                "repository": "edithatogo/repository-standards",
                "revision": "d" * 40,
                "files": files,
            }
            with patch.object(evidence.canary, "validate_pin", return_value=pin):
                self.assertEqual(evidence.inherited_verifier(root, root / "verifier"), pin)
                (root / "verifier" / paths[0]).write_bytes(b"altered")
                with self.assertRaises(ValueError):
                    evidence.inherited_verifier(root, root / "verifier")
                pin["files"] = files[:-1]
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.inherited_verifier(root, root / "verifier")


class BundleTests(unittest.TestCase):
    def test_historical_bundle_is_verified_without_changing_its_original_claim(self):
        _plan, source, files, _zipped = fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unpack(root, files)
            records = evidence.validate_contents(root, source)
            self.assertEqual(len(records), 1)
            response = subprocess.CompletedProcess(
                [], 0, evidence.canonical(verifier_report(root, source)), b""
            )
            pin = {"repository": "edithatogo/repository-standards", "revision": "d" * 40}
            with patch.object(evidence.subprocess, "run", return_value=response) as execute:
                checked = evidence.verify_bundle(
                    root, source, root / "tools", Path(sys.executable), pin
                )
            self.assertEqual(checked["original_worker_schema_verification"], "not_executed")
            self.assertFalse(checked["original_bytes_modified"])
            self.assertFalse(checked["scientific_admission"])
            self.assertIn("-I", execute.call_args.args[0])
            self.assertEqual(execute.call_args.kwargs["env"]["PYTHONNOUSERSITE"], "1")

    def test_wrong_source_attempt_partial_inventory_and_stale_verifier_fail(self):
        for kind in (
            "source",
            "attempt",
            "plan",
            "scope",
            "claim",
            "inventory",
            "worker",
            "verifier",
        ):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                _plan, source, files, _zipped = fixture()
                root = Path(directory)
                unpack(root, files)
                if kind in ("source", "attempt"):
                    path = root / "research-run.json"
                    value = evidence.document(path.read_bytes())
                    if kind == "source":
                        value["definition"]["source_revision"] = "f" * 40
                    else:
                        value["attempt"]["id"] = "stale"
                    path.write_bytes(evidence.canonical(value))
                elif kind == "plan":
                    path = root / "plan.json"
                    value = evidence.document(path.read_bytes())
                    value["attempt_id"] = "wrong"
                    path.write_bytes(evidence.canonical(value))
                elif kind == "scope":
                    (root / "oracle-binding.json").write_text('{"scope":"real_specimens"}')
                elif kind == "claim":
                    (root / "receipt.json").write_text('{"scientific_admission":true}')
                elif kind == "inventory":
                    (root / "artifact-hashes.json").write_text("{}")
                elif kind == "worker":
                    source["worker_schema_verification"] = "executed"
                    (root / "research-verification.json").write_text(
                        '{"attempt_id":"stale","run_id":"old","envelope_sha256":"old","envelope_valid":true}'
                    )
                if kind != "verifier":
                    with self.assertRaises((ValueError, KeyError)):
                        evidence.validate_contents(root, source)
                else:
                    response = verifier_report(root, source)
                    response["records"][0]["envelope"]["attempt_id"] = "stale"
                    with patch.object(
                        evidence.subprocess,
                        "run",
                        return_value=types.SimpleNamespace(stdout=evidence.canonical(response)),
                    ):
                        with self.assertRaises(evidence.pub.ReleaseError):
                            evidence.verify_bundle(root, source, root, Path(sys.executable), {})

    def test_partial_original_keeps_envelope_without_inventing_measurement(self):
        _plan, source, files, _zipped = fixture()
        files.pop("plan.json")
        files.pop("raw-receipt.json")
        source.update(record_state="failed_partial", conclusion="failure")
        source["zip_members"] = {name: len(raw) for name, raw in files.items()}
        files["artifact-hashes.json"] = evidence.canonical(
            {
                name: {"size_bytes": len(raw), "sha256": evidence.pipeline.digest(raw)}
                for name, raw in files.items()
                if name != "artifact-hashes.json"
            }
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unpack(root, files)
            records = evidence.validate_contents(root, source)
            self.assertEqual(records, [("research-run.json", "", "", "")])

    def test_lm_block_and_cohort_identity_cannot_be_substituted(self):
        _plan, source, _files, _zipped = fixture()
        source.update(
            repository="edithatogo/limma-rust",
            format="lm_block_v1",
            block=2,
            record_state="failed_partial",
            worker_schema_verification="unavailable",
            zip_members={"block-2/block.json": 1, "block-2/failure.json": 1},
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "block-2").mkdir()
            identity = {
                "repository": "edithatogo/limma-rust",
                "source_revision": REVISION,
                "run_id": "123",
                "run_attempt": "1",
                "block": 2,
            }
            (root / "block-2/block.json").write_bytes(evidence.canonical(identity))
            self.assertEqual(evidence.validate_contents(root, source), [])
            (root / "block-2/oracle.json").write_text(
                '{"fresh_R_execution":false,"files":{"fixed":"hash"}}'
            )
            self.assertEqual(evidence.validate_contents(root, source), [])
            identity["block"] = 3
            (root / "block-2/block.json").write_bytes(evidence.canonical(identity))
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.validate_contents(root, source)
            source.update(format="lm_cohort_v1", block=None, zip_members={"cohort.json": 1})
            identity.pop("block")
            cohort = {
                "identity": identity,
                "speedup_claim": False,
                "scientific_admission": False,
                "acceptance_authorized": False,
            }
            (root / "cohort.json").write_bytes(evidence.canonical(cohort))
            self.assertEqual(evidence.validate_contents(root, source), [])
            cohort["identity"]["run_attempt"] = "2"
            (root / "cohort.json").write_bytes(evidence.canonical(cohort))
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.validate_contents(root, source)


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "root"
        self.root.mkdir()
        self.plan, self.source, self.files, self.zipped = fixture()
        path = self.root / evidence.PLAN
        path.parent.mkdir(parents=True)
        path.write_bytes(evidence.canonical(self.plan))
        self.work = Path(self.temporary.name) / "work"
        self.pin = {"repository": "edithatogo/repository-standards", "revision": "d" * 40}
        self.api = types.SimpleNamespace(
            repo_info=lambda *a, **k: types.SimpleNamespace(private=False, sha=PARENT),
            get_paths_info=lambda *a, **k: [],
        )

    def preserve(self, upload=True, source_check=None, data=None):
        receipt = {"scientific_admission": False, "performance_acceptance": False}

        def download(source, destination, **kwargs):
            self.assertEqual(kwargs["repository"], self.source["repository"])
            destination.write_bytes(self.zipped if data is None else data)

        def execute(*args, **kwargs):
            command = args[0]
            if command[0] == "gh":
                raw = evidence.canonical(provider_run(self.source))
            else:
                bundle = Path(command[5])
                raw = evidence.canonical(verifier_report(bundle, self.source))
            return subprocess.CompletedProcess(command, 0, raw, b"")

        def commit(api, repo, release, parent, additions, all_payloads, outcome):
            self.assertEqual(repo, evidence.pub.HUB_REPOSITORY)
            self.assertEqual(parent, PARENT)
            self.assertEqual(len(all_payloads), 4)
            self.assertGreater(len(additions), 0)
            outcome.update(status="published_verified", hub_commit="e" * 40)

        with (
            patch.object(evidence, "require_source", side_effect=source_check) as guard,
            patch.object(evidence, "inherited_verifier", return_value=self.pin),
            patch.object(evidence.replay, "download_artifact", side_effect=download) as transfer,
            patch.object(evidence.subprocess, "run", side_effect=execute),
            patch.object(evidence.pub, "commit_verified_payloads", side_effect=commit) as publish,
            patch("huggingface_hub.HfApi", return_value=self.api),
        ):
            evidence.preserve(
                self.root,
                self.work,
                REVISION,
                self.root / "verifier",
                Path(sys.executable),
                upload,
                receipt,
                api=self.api,
            )
            return receipt, guard.call_count, transfer.call_count, publish.call_count

    def test_dry_run_then_existing_publisher_preserves_original_and_stage_receipt(self):
        receipt, guards, downloads, commits = self.preserve(upload=False)
        self.assertEqual(
            (receipt["status"], guards, downloads, commits), ("dry_run_verified", 1, 1, 0)
        )
        self.work = Path(self.temporary.name) / "new-work"
        receipt, guards, downloads, commits = self.preserve()
        self.assertEqual(
            (receipt["status"], guards, downloads, commits), ("published_verified", 2, 1, 1)
        )
        self.assertEqual(receipt["original_artifacts"], 1)
        self.assertFalse(receipt["scientific_admission"])

    def test_changed_archive_stale_source_existing_work_and_private_target_fail(self):
        changed = bytearray(self.zipped)
        changed[-1] ^= 1
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(data=bytes(changed))
        self.work = Path(self.temporary.name) / "stale"
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(source_check=[None, evidence.pub.ReleaseError("advanced")])
        self.work = Path(self.temporary.name) / "occupied"
        self.work.mkdir()
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve()
        self.work = Path(self.temporary.name) / "private"
        self.api.repo_info = lambda *a, **k: types.SimpleNamespace(private=True, sha=PARENT)
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve()

    def test_exact_existing_evidence_reuses_public_readback_and_never_overwrites(self):
        archived = Path(self.temporary.name) / "retained.zip"
        archived.write_bytes(self.zipped)
        calls = []

        def occupied(*args, **kwargs):
            paths = args[1]
            calls.append(paths)
            return [types.SimpleNamespace(path=path) for path in paths]

        self.api.get_paths_info = occupied
        with (
            patch.object(
                evidence.pub, "verify_remote", return_value=[{"status": "verified"}]
            ) as verify,
            patch.object(evidence.pub, "public_download", return_value=archived),
        ):
            receipt, _guards, downloads, commits = self.preserve()
            self.assertEqual(receipt["status"], "already_published_verified")
            self.assertEqual((downloads, commits), (0, 0))
            self.assertEqual(verify.call_count, 3)
            self.assertEqual(len(calls), 2)
        self.work = Path(self.temporary.name) / "partial"
        with patch.object(
            evidence.pub, "verify_remote", side_effect=evidence.pub.ReleaseError("partial")
        ):
            with self.assertRaises(evidence.pub.ReleaseError):
                self.preserve()

    def test_source_checkout_and_import_locations_are_bound_before_upload(self):
        locations = [
            (evidence.pub, "tools/hf-release/publisher.py"),
            (evidence.pipeline, "tools/hf-release/pipeline.py"),
            (evidence.canary, "scripts/tests/performance_harness_canary.py"),
            (evidence.replay, "scripts/publish_limma_replay_evidence.py"),
            (evidence.gate, "scripts/publisher_strict_gate.py"),
        ]
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(evidence, "ROOT", self.root))
            stack.enter_context(
                patch.object(
                    evidence,
                    "__file__",
                    str(self.root / "tools/hf-release/performance_evidence.py"),
                )
            )
            for module, name in locations:
                stack.enter_context(patch.object(module, "__file__", str(self.root / name)))
            output = stack.enter_context(
                patch.object(evidence.subprocess, "check_output", return_value=REVISION)
            )
            commands = stack.enter_context(patch.object(evidence.subprocess, "run"))
            context = stack.enter_context(patch.object(evidence.gate, "require_context"))
            current = stack.enter_context(patch.object(evidence.gate, "require_current_source"))
            evidence.require_source(self.root, REVISION, False)
            context.assert_not_called()
            evidence.require_source(self.root, REVISION, True)
            context.assert_called_once_with(REVISION)
            current.assert_called_once()
            self.assertEqual(commands.call_count, 4)
            output.return_value = "c" * 40
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.require_source(self.root, REVISION, True)
            output.return_value = REVISION
            with patch.object(evidence.canary, "__file__", str(self.root / "wrong.py")):
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.require_source(self.root, REVISION, True)
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.require_source(self.root / "other", REVISION, True)

    def test_cli_preserves_controlled_failure_without_exposing_api_details(self):
        receipt = Path(self.temporary.name) / "receipt.json"
        args = [
            "--source-revision",
            REVISION,
            "--work",
            str(self.work),
            "--receipt",
            str(receipt),
            "--verifier-root",
            str(self.root / "verifier"),
            "--verifier-python",
            sys.executable,
        ]
        for error in (None, RuntimeError("private request details")):
            with patch.object(evidence, "preserve", side_effect=error):
                self.assertEqual(evidence.main(args), int(error is not None))
            content = receipt.read_text()
            self.assertNotIn("private request details", content)
            self.assertFalse(json.loads(content)["scientific_admission"])
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.main(
                [
                    *args[:-4],
                    "--verifier-root",
                    str(self.root),
                    "--verifier-python",
                    sys.executable,
                    "--receipt",
                    str(evidence.ROOT / "must-not-overwrite.json"),
                ]
            )


if __name__ == "__main__":
    unittest.main()
