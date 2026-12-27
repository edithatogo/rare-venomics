"""Provider, byte and side-effect controls for fixed-family Gold publication."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import io
import json
import stat
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
spec = importlib.util.spec_from_file_location("gold_release", BASE / "gold_release.py")
assert spec is not None and spec.loader is not None
release = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = release
spec.loader.exec_module(release)

REVISION = "a" * 40
HUB_PARENT = "b" * 40
HUB_REVISION = "c" * 40
IDENTITY = "d" * 64
RUN_ID = 12345
ATTEMPT = 2


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def zip_bytes(entries):
    stream = io.BytesIO()
    with warnings.catch_warnings(), zipfile.ZipFile(stream, "w") as archive:
        warnings.simplefilter("ignore", UserWarning)
        for name, value in entries:
            archive.writestr(name, value)
    return stream.getvalue()


class GoldPublicationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root = self.base / "checkout"
        self.root.mkdir()
        self.work = self.base / "work"
        self.events = []
        self.bytes = {
            "results_index.parquet": b"Invented typed-index stand-in; no scientific results\n",
            "frozen_families.parquet": b"synthetic attempt metadata",
            "study_evidence.parquet": b"reviewed study locators",
            "silver_tables.parquet": b"synthetic table metadata",
            "bronze_sources.parquet": b"synthetic source metadata",
            "layer-3.json": b"{}",
            "NOTICE.md": b"test scope",
        }
        self.manifest = {
            "schema_version": 1,
            "source_revision": REVISION,
            "orchestration_run_id": RUN_ID,
            "orchestration_run_attempt": ATTEMPT,
            "content_id": IDENTITY,
            "metadata_key": "e" * 64,
            "record_type": "medallion_gold",
            "preview": False,
            "scientific_admission": False,
            "result_scope": release.catalogue.SCOPE,
            "metadata": {"counts": {"metadata_completed": 0, "skipped_cached": 2}},
            "tables": {
                release.catalogue.INDEX: {"rows": 2, "status_counts": {"metadata_completed": 2}}
            },
            "replay_attempts": {"passed": 1, "held": 1},
            "index": {
                "rows": 2,
                "status_counts": {"passed": 1, "cached": 0, "held": 1, "failed": 0, "missing": 0},
            },
            "objects": [
                {"path": name, "size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                for name, raw in sorted(self.bytes.items())
            ],
        }
        self.zip_raw = zip_bytes(
            [*self.bytes.items(), ("output-manifest.json", encoded(self.manifest))]
        )
        self.source = {
            "artifact_id": 789,
            "artifact_name": f"medallion-scientific-gold-{RUN_ID}-{ATTEMPT}",
            "repository": release.gate.REPOSITORY,
            "repository_id": release.gate.REPOSITORY_ID,
            "run_id": RUN_ID,
            "head_revision": REVISION,
            "checkout_revision": REVISION,
            "source_path": "gold-artifact.zip",
            "size_bytes": len(self.zip_raw),
            "sha256": hashlib.sha256(self.zip_raw).hexdigest(),
            "zip_members": {},
        }
        self.reader = mock.Mock()
        self.writer = mock.Mock()
        for client in (self.reader, self.writer):
            client.repo_info.return_value = SimpleNamespace(private=False, sha=HUB_PARENT)
            client.get_paths_info.return_value = []
        self.remote = self.base / "hub-cache"
        self.remote.mkdir()
        self.remote_paths = {}
        self.dry = self.base / "dry.json"

    def provider(self):
        return {
            "schema_version": 1,
            "content_id": IDENTITY,
            "source_revision": REVISION,
            "orchestration_run_id": RUN_ID,
            "orchestration_run_attempt": ATTEMPT,
            "actual_provider_receipts_verified": 1,
            "unique_provider_runs_verified": 1,
            "cache_authority": False,
        }

    def api_records(self):
        repository = {"id": release.gate.REPOSITORY_ID, "full_name": release.gate.REPOSITORY}
        run = {
            "id": RUN_ID,
            "workflow_id": release.WORKFLOW_ID,
            "path": release.WORKFLOW_PATH,
            "head_branch": "main",
            "head_sha": REVISION,
            "status": "completed",
            "conclusion": "success",
            "event": "workflow_dispatch",
            "repository": repository.copy(),
            "head_repository": repository.copy(),
            "run_attempt": ATTEMPT,
        }
        artifact = {
            "id": self.source["artifact_id"],
            "name": self.source["artifact_name"],
            "size_in_bytes": self.source["size_bytes"],
            "digest": "sha256:" + self.source["sha256"],
            "expired": False,
            "workflow_run": {
                "id": RUN_ID,
                "repository_id": release.gate.REPOSITORY_ID,
                "head_repository_id": release.gate.REPOSITORY_ID,
                "head_sha": REVISION,
            },
        }
        return run, {"total_count": 1, "artifacts": [artifact]}

    def checked_export(self, bundle, *, source_revision):
        self.events.append("typed-export")
        self.assertEqual(source_revision, REVISION)
        observed = json.loads((bundle / "output-manifest.json").read_bytes())
        self.assertEqual(observed, self.manifest)
        for row in observed["objects"]:
            release.pub.verify_file(
                bundle / row["path"],
                {
                    "path_in_repo": row["path"],
                    "size_bytes": row["size_bytes"],
                    "sha256": row["sha256"],
                },
            )
        return observed

    def checked_providers(self, _bundle, manifest):
        self.events.append("provider-verification")
        self.assertEqual(manifest, self.manifest)
        return self.provider()

    def checked_source(self, root, revision, upload):
        self.events.append("source")
        self.assertEqual((root, revision), (self.root, REVISION))

    def checked_artifact(self, run_id, revision):
        self.events.append("artifact-identity")
        self.assertEqual((run_id, revision), (RUN_ID, REVISION))
        return copy.deepcopy(self.source), ATTEMPT

    def downloaded(self, source, destination):
        self.events.append("download")
        self.assertEqual(source, self.source)
        destination.write_bytes(self.zip_raw)

    def remember_payloads(self, payloads):
        self.remote_paths.clear()
        for index, payload in enumerate(payloads):
            raw = (
                payload.content.read_bytes()
                if isinstance(payload.content, Path)
                else payload.content
            )
            target = self.remote / str(index)
            target.write_bytes(raw)
            self.remote_paths[payload.path_in_repo] = target

    def committed(self, api, repository, release_id, parent, payloads, complete, receipt):
        self.events.append("commit")
        self.assertIs(api, self.writer)
        self.assertEqual(repository, release.pub.HUB_REPOSITORY)
        self.assertEqual(release_id, "medallion-gold-" + IDENTITY[:32])
        self.assertEqual(parent, HUB_PARENT)
        self.assertEqual(payloads, complete)
        self.remember_payloads(payloads)
        receipt.update(status="published_verified", hub_commit=HUB_REVISION)

    def remote_download(self, repository, path, revision):
        self.events.append("remote-byte")
        self.assertEqual(repository, release.pub.HUB_REPOSITORY)
        self.assertIn(revision, (HUB_PARENT, HUB_REVISION))
        return self.remote_paths[path]

    def check_projection(self, directory, manifest):
        self.assertEqual(manifest, self.manifest)
        self.assertEqual(
            json.loads((directory / "output-manifest.json").read_bytes()), self.manifest
        )
        self.assertEqual({p.name for p in directory.iterdir()}, set(release.catalogue.FILES))

    def prerequisites(self):
        patches = [
            mock.patch.object(release, "require_source", side_effect=self.checked_source),
            mock.patch.object(release, "source_artifact", side_effect=self.checked_artifact),
            mock.patch.object(release.replay, "download_artifact", side_effect=self.downloaded),
            mock.patch.object(release.gold, "validate_export", side_effect=self.checked_export),
            mock.patch.object(
                release.scientific, "verify_export_providers", side_effect=self.checked_providers
            ),
            mock.patch.object(release.pub, "public_download", side_effect=self.remote_download),
            mock.patch.object(release.pub, "commit_verified_payloads", side_effect=self.committed),
            mock.patch.object(release, "auxiliary_sources", return_value={"graph": self.source}),
            mock.patch.object(
                release,
                "rebuild",
                side_effect=lambda _work, bundle, _run, _sources: (bundle, self.manifest),
            ),
            mock.patch.object(
                release.catalogue, "verify_public", side_effect=self.check_projection
            ),
        ]
        handles = [patch.start() for patch in patches]
        for patch in reversed(patches):
            self.addCleanup(patch.stop)
        receipt = {}
        self.preserve(False, receipt)
        self.dry.write_bytes(encoded(receipt))
        self.events.clear()
        return handles

    def preserve(self, upload, receipt):
        return release.preserve(
            self.root,
            self.work,
            REVISION,
            RUN_ID,
            upload,
            receipt,
            dry_receipt=self.dry if upload else None,
            read_client=self.reader,
            write_client=self.writer,
        )

    def test_provider_run_attempt_artifact_digest_and_repository_must_all_match(self):
        run, listing = self.api_records()
        with mock.patch.object(release, "read_api", side_effect=[run, listing]) as api:
            observed, attempt = release.source_artifact(RUN_ID, REVISION)
        self.assertEqual((observed, attempt), (self.source, ATTEMPT))
        self.assertEqual(
            api.call_args_list[1].args[0], f"actions/runs/{RUN_ID}/artifacts?per_page=100"
        )
        run_changes = (
            {"id": True},
            {"workflow_id": 1},
            {"path": "other.yml"},
            {"head_branch": "feature"},
            {"head_sha": "f" * 40},
            {"status": "in_progress"},
            {"conclusion": "failure"},
            {"event": "pull_request"},
            {"run_attempt": True},
            {"repository": {"id": 1, "full_name": release.gate.REPOSITORY}},
            {"head_repository": {"id": release.gate.REPOSITORY_ID, "full_name": "other/repo"}},
        )
        for change in run_changes:
            with (
                self.subTest(change=change),
                mock.patch.object(release, "read_api", side_effect=[{**run, **change}, listing]),
                self.assertRaises(release.pub.ReleaseError),
            ):
                release.source_artifact(RUN_ID, REVISION)
        for change in (
            {"id": True},
            {"expired": True},
            {"size_in_bytes": 0},
            {"size_in_bytes": release.MAX_ARCHIVE_BYTES + 1},
            {"digest": "unbound"},
            {"name": f"medallion-scientific-gold-{RUN_ID}-1"},
            {"workflow_run": {**listing["artifacts"][0]["workflow_run"], "head_sha": "f" * 40}},
            {"workflow_run": {**listing["artifacts"][0]["workflow_run"], "repository_id": 1}},
        ):
            altered = {"total_count": 1, "artifacts": [{**listing["artifacts"][0], **change}]}
            with (
                self.subTest(change=change),
                mock.patch.object(release, "read_api", side_effect=[run, altered]),
                self.assertRaises(release.pub.ReleaseError),
            ):
                release.source_artifact(RUN_ID, REVISION)
        for altered in (
            {"total_count": 101, "artifacts": []},
            {"total_count": 2, "artifacts": listing["artifacts"]},
            {"total_count": 2, "artifacts": listing["artifacts"] * 2},
            {"total_count": True, "artifacts": listing["artifacts"]},
        ):
            with (
                mock.patch.object(release, "read_api", side_effect=[run, altered]),
                self.assertRaises(release.pub.ReleaseError),
            ):
                release.source_artifact(RUN_ID, REVISION)
        for run_id, revision in ((True, REVISION), (0, REVISION), (RUN_ID, "main")):
            with self.assertRaises(release.pub.ReleaseError):
                release.source_artifact(run_id, revision)

    def test_auxiliary_artifacts_are_fixed_distinct_and_locked_to_the_producer(self):
        run, listing = self.api_records()
        spec = release.catalogue.Run(REVISION, RUN_ID, ATTEMPT)
        self.assertEqual(set(release.CARRIERS), {"graph", "public", "scientific", "metadata"})
        names = [
            template.format(run_id=RUN_ID, attempt=ATTEMPT)
            for template in release.CARRIERS.values()
        ]
        records = [
            {**listing["artifacts"][0], "id": i + 1, "name": name} for i, name in enumerate(names)
        ]

        def read(path):
            return (
                {"total_count": len(records), "artifacts": records} if "artifacts?" in path else run
            )

        with mock.patch.object(release, "read_api", side_effect=read):
            result = release.auxiliary_sources(spec)
            self.assertEqual(list(result), ["graph", "metadata", "public"])
            self.assertEqual([row["artifact_name"] for row in result.values()], names[1:])
            with self.assertRaises(ValueError):
                release.auxiliary_sources(release.catalogue.Run(REVISION, RUN_ID, 1))
            records[-1]["id"] = records[-2]["id"]
            with self.assertRaisesRegex(ValueError, "duplicate"):
                release.auxiliary_sources(spec)
            records.pop()
            with self.assertRaisesRegex(ValueError, "missing"):
                release.auxiliary_sources(spec)
            with self.assertRaisesRegex(ValueError, "unknown"):
                release.source_artifact(RUN_ID, REVISION, "other")
        with (
            mock.patch.object(release, "receive", side_effect=lambda work, src, role: work / role),
            mock.patch.object(release.catalogue, "build", return_value=self.manifest) as build,
            mock.patch.object(release.catalogue, "verify_public") as verify,
        ):
            self.assertEqual(
                release.rebuild(self.work, self.base, spec, result),
                (self.work / "rebuilt", self.manifest),
            )
            build.assert_called_once_with(
                self.work / "graph", self.work / "metadata", self.base, self.work / "rebuilt", spec
            )
            verify.assert_called_once_with(self.work / "public", self.manifest)

    def test_api_json_is_bounded_unique_and_object_shaped(self):
        with mock.patch.object(release.gate, "read_command", return_value='{"ok":true}') as read:
            self.assertEqual(release.read_api("actions/runs/1"), {"ok": True})
        self.assertEqual(
            read.call_args.args[0][-1], f"repos/{release.gate.REPOSITORY}/actions/runs/1"
        )
        for raw in ("[]", '{"a":1,"a":2}', '{"a":NaN}', ""):
            with mock.patch.object(release.gate, "read_command", return_value=raw):
                with self.assertRaises(ValueError):
                    release.read_api("actions/runs/1")
        with (
            mock.patch.object(release, "MAX_JSON_BYTES", 1),
            mock.patch.object(release.gate, "read_command", return_value="{}"),
            self.assertRaises(release.pub.ReleaseError),
        ):
            release.read_api("actions/runs/1")

    def test_checkout_runtime_source_and_complete_tracked_closure_precede_upload(self):
        paths = ("scripts/gold_result_index.py", "scripts/scientific_tranche_pipeline.py")
        with (
            mock.patch.object(release.gold, "source_paths", return_value=paths),
            mock.patch.object(
                release.subprocess, "run", return_value=SimpleNamespace(stdout=REVISION)
            ) as git,
            mock.patch.object(release.gate, "require_context") as context,
            mock.patch.object(release.gate, "require_current_source") as current,
        ):
            release.require_source(release.ROOT, REVISION, True)
        self.assertEqual(git.call_count, 3)
        self.assertTrue(all(call.kwargs["check"] for call in git.call_args_list))
        self.assertEqual(git.call_args_list[1].args[0][-2:], list(paths))
        context.assert_called_once_with(REVISION)
        current.assert_called_once()
        for paths in ((), ("z", "a"), ("a", "a"), ("../other",), ["a"]):
            with (
                self.subTest(paths=paths),
                mock.patch.object(release.gold, "source_paths", return_value=paths),
                mock.patch.object(
                    release.subprocess, "run", return_value=SimpleNamespace(stdout=REVISION)
                ),
                self.assertRaises(release.pub.ReleaseError),
            ):
                release.require_source(release.ROOT, REVISION, False)
        with self.assertRaises(release.pub.ReleaseError):
            release.require_source(self.root, REVISION, False)
        with self.assertRaises(release.pub.ReleaseError):
            release.require_source(release.ROOT, "main", False)
        with mock.patch.object(release.gold, "__file__", str(self.base / "foreign.py")):
            with self.assertRaisesRegex(release.pub.ReleaseError, "outside"):
                release.require_source(release.ROOT, REVISION, False)
        with mock.patch.object(
            release.subprocess, "run", return_value=SimpleNamespace(stdout="f" * 40)
        ):
            with self.assertRaisesRegex(release.pub.ReleaseError, "checkout"):
                release.require_source(release.ROOT, REVISION, False)
        with (
            mock.patch.object(release.gold, "source_paths", return_value=("a",)),
            mock.patch.object(
                release.subprocess,
                "run",
                side_effect=[
                    SimpleNamespace(stdout=REVISION),
                    SimpleNamespace(),
                    subprocess.CalledProcessError(1, ["git", "diff"]),
                ],
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            release.require_source(release.ROOT, REVISION, False)

    def test_zip_extraction_preserves_complete_bytes_and_checks_crc(self):
        archive = self.base / "archive.zip"
        archive.write_bytes(self.zip_raw)
        bundle = self.base / "extracted"
        release.extract_export(archive, bundle)
        self.assertEqual(
            (bundle / "results_index.parquet").read_bytes(), self.bytes["results_index.parquet"]
        )
        self.assertEqual(json.loads((bundle / "output-manifest.json").read_bytes()), self.manifest)
        with self.assertRaises(release.pub.ReleaseError):
            release.extract_export(archive, bundle)
        corrupted = self.zip_raw.replace(
            self.bytes["results_index.parquet"], b"X" + self.bytes["results_index.parquet"][1:], 1
        )
        archive.write_bytes(corrupted)
        with self.assertRaises(zipfile.BadZipFile):
            release.extract_export(archive, self.base / "crc-failure")

    def test_zip_paths_special_members_ambiguities_encryption_and_bounds_fail_closed(self):
        symlink = zipfile.ZipInfo("linked")
        symlink.create_system = 3
        symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
        cases = (
            [("../outside", b"x")],
            [("/absolute", b"x")],
            [(".git/config", b"x")],
            [("a\\b", b"x")],
            [("a//b", b"x")],
            [("a", b"x"), ("A", b"y")],
            [(symlink, b"destination")],
            [("folder/", b"unexpected")],
        )
        for number, entries in enumerate(cases):
            archive = self.base / f"bad-{number}.zip"
            archive.write_bytes(zip_bytes(entries))
            with self.subTest(number=number), self.assertRaises(release.pub.ReleaseError):
                release.extract_export(archive, self.base / f"bad-{number}")
        archive = self.base / "ordinary.zip"
        archive.write_bytes(zip_bytes([("ordinary.txt", b"0123456789")]))
        with mock.patch.object(release, "MAX_TOTAL_BYTES", 2):
            with self.assertRaises(release.pub.ReleaseError):
                release.extract_export(archive, self.base / "large")
        with (
            mock.patch.object(release, "MAX_FILES", 0),
            self.assertRaises(release.pub.ReleaseError),
        ):
            release.extract_export(archive, self.base / "many")
        with mock.patch.object(release.time, "monotonic", side_effect=[0, 121]):
            with self.assertRaisesRegex(release.pub.ReleaseError, "timed out"):
                release.extract_export(archive, self.base / "timeout")
        member = zipfile.ZipInfo("ordinary.txt")
        member.flag_bits = 1
        member.file_size = 1
        with mock.patch.object(release.zipfile, "ZipFile") as factory:
            factory.return_value.__enter__.return_value.infolist.return_value = [member]
            with self.assertRaisesRegex(release.pub.ReleaseError, "encrypted"):
                release.extract_export(archive, self.base / "encrypted")
        self.assertFalse((self.base / "outside").exists())
        for name in ("many", "timeout", "encrypted", "large"):
            self.assertFalse((self.base / name).exists())

    def test_provider_verification_counts_cannot_be_replaced_by_flags(self):
        with mock.patch.object(
            release.scientific, "verify_export_providers", return_value=self.provider()
        ):
            self.assertEqual(release.provider_receipt(self.work, self.manifest), self.provider())
        for field, value in (
            ("schema_version", True),
            ("content_id", "0" * 64),
            ("source_revision", "main"),
            ("orchestration_run_id", RUN_ID + 1),
            ("orchestration_run_attempt", 1),
            ("actual_provider_receipts_verified", True),
            ("actual_provider_receipts_verified", 0),
            ("unique_provider_runs_verified", 0),
            ("unique_provider_runs_verified", 2),
            ("cache_authority", True),
        ):
            with (
                self.subTest(field=field, value=value),
                mock.patch.object(
                    release.scientific,
                    "verify_export_providers",
                    return_value={**self.provider(), field: value},
                ),
                self.assertRaises(release.pub.ReleaseError),
            ):
                release.provider_receipt(self.work, self.manifest)
        held = copy.deepcopy(self.manifest)
        held["index"]["status_counts"]["passed"] = 0
        verified = {
            **self.provider(),
            "actual_provider_receipts_verified": 0,
            "unique_provider_runs_verified": 0,
        }
        with mock.patch.object(
            release.scientific, "verify_export_providers", return_value=verified
        ):
            self.assertEqual(release.provider_receipt(self.work, held), verified)

    def test_dry_run_receives_exact_export_and_leaves_no_work_or_writer(self):
        self.prerequisites()
        with mock.patch("huggingface_hub.HfApi") as api:
            receipt = {}
            self.preserve(False, receipt)
        api.assert_not_called()
        self.assertEqual(receipt["status"], "dry_run_verified")
        self.assertEqual(receipt["source_artifact"]["sha256"], self.source["sha256"])
        self.assertEqual(len(receipt["objects"]), len(release.catalogue.FILES))
        self.assertEqual(receipt["typed_index_status_counts"], {"metadata_completed": 2})
        self.assertEqual(receipt["metadata_run_counts"], self.manifest["metadata"]["counts"])
        self.assertFalse(receipt["scientific_admission"])
        self.assertNotIn("commit", self.events)
        self.assertFalse(self.work.exists())

    def test_source_strict_provider_rechecks_precede_cas_and_complete_remote_receiving(self):
        self.prerequisites()

        def strict(revision):
            self.events.append("strict")
            self.assertEqual(revision, REVISION)
            return {"status": "passed"}

        with mock.patch.object(release.gate, "wait_for_strict", side_effect=strict):
            receipt = {}
            self.preserve(True, receipt)
        expected = [
            "source",
            "artifact-identity",
            "download",
            "typed-export",
            "provider-verification",
            "strict",
            "source",
            "artifact-identity",
            "provider-verification",
            "commit",
        ]
        self.assertEqual(self.events[: len(expected)], expected)
        self.assertEqual(self.events.count("remote-byte"), len(release.catalogue.FILES))
        self.assertEqual(receipt["hub_commit"], HUB_REVISION)
        remote = receipt["remote_qualification"]
        self.assertEqual(remote["actual_object_bytes_verified"], len(release.catalogue.FILES))
        self.assertEqual(remote["typed_index_rows"], 2)
        self.assertEqual(remote["typed_index_status_counts"], {"metadata_completed": 2})
        self.assertEqual(remote["metadata_run_counts"], self.manifest["metadata"]["counts"])
        self.assertFalse(remote["scientific_admission"])
        self.assertFalse(self.work.exists())

    def test_failed_strict_source_drift_or_changed_provider_never_constructs_writer(self):
        self.prerequisites()
        for name in ("strict", "source", "artifact", "providers"):
            with self.subTest(name=name):
                self.work = self.base / f"held-{name}"
                before = (
                    [None, release.gate.GateError("source changed")] if name == "source" else None
                )
                strict_error = release.gate.GateError("held") if name == "strict" else None
                changed = {**self.source, "artifact_id": self.source["artifact_id"] + 1}
                artifacts = (
                    [(self.source, ATTEMPT), (changed, ATTEMPT)] if name == "artifact" else None
                )
                providers = [self.provider(), {**self.provider(), "cache_authority": True}]
                with (
                    mock.patch.object(release, "require_source", side_effect=before),
                    mock.patch.object(release.gate, "wait_for_strict", side_effect=strict_error),
                    mock.patch.object(
                        release,
                        "source_artifact",
                        side_effect=artifacts,
                        return_value=(self.source, ATTEMPT),
                    ),
                    mock.patch.object(
                        release.scientific,
                        "verify_export_providers",
                        side_effect=providers if name == "providers" else None,
                        return_value=self.provider(),
                    ),
                    mock.patch("huggingface_hub.HfApi") as api,
                    mock.patch.object(release.pub, "commit_verified_payloads") as commit,
                    self.assertRaises(ValueError),
                ):
                    release.preserve(
                        self.root,
                        self.work,
                        REVISION,
                        RUN_ID,
                        True,
                        {},
                        dry_receipt=self.dry,
                        read_client=self.reader,
                    )
                api.assert_not_called()
                commit.assert_not_called()
                self.assertFalse(self.work.exists())

    def test_partial_occupied_family_is_rejected_and_complete_family_is_never_replaced(self):
        self.prerequisites()
        self.reader.get_paths_info.return_value = [object()]
        with (
            mock.patch.object(
                release.pub, "verify_remote", side_effect=release.pub.ReleaseError("partial")
            ),
            mock.patch.object(release.pub, "commit_verified_payloads") as commit,
            self.assertRaisesRegex(release.pub.ReleaseError, "partial"),
        ):
            self.preserve(True, {})
        commit.assert_not_called()
        self.assertFalse(self.work.exists())

        def verified(_api, repository, revision, payloads):
            self.assertEqual((repository, revision), (release.pub.HUB_REPOSITORY, HUB_PARENT))
            self.remember_payloads(payloads)
            return [{"status": "verified"} for _ in payloads]

        with (
            mock.patch.object(release.pub, "verify_remote", side_effect=verified),
            mock.patch.object(release.pub, "commit_verified_payloads") as commit,
            mock.patch.object(release.gate, "wait_for_strict") as strict,
        ):
            receipt = {}
            self.preserve(True, receipt)
        commit.assert_not_called()
        strict.assert_not_called()
        self.assertEqual(receipt["status"], "already_published_verified")
        self.assertEqual(receipt["hub_verified_revision"], HUB_PARENT)
        self.assertEqual(
            receipt["remote_qualification"]["actual_object_bytes_verified"],
            len(release.catalogue.FILES),
        )

    def test_new_occupation_after_strict_requires_complete_readback_without_commit(self):
        self.prerequisites()
        self.writer.get_paths_info.return_value = [object()]

        def verified(_api, _repository, _revision, payloads):
            self.remember_payloads(payloads)
            return []

        with (
            mock.patch.object(release.gate, "wait_for_strict", return_value={"status": "passed"}),
            mock.patch.object(release.pub, "verify_remote", side_effect=verified),
            mock.patch.object(release.pub, "commit_verified_payloads") as commit,
        ):
            receipt = {}
            self.preserve(True, receipt)
        commit.assert_not_called()
        self.assertEqual(receipt["status"], "already_published_verified")

    def test_dry_attempt_and_inventory_drift_stop_before_writer(self):
        self.prerequisites()
        initial = self.dry.read_bytes()
        previous = json.loads(initial)
        self.assertEqual(
            release.bind_dry_receipt(self.dry, previous), hashlib.sha256(initial).hexdigest()
        )
        for key, change in (
            ("status", "failed"),
            ("source_run_attempt", 1),
            ("objects", []),
            ("auxiliary_artifacts", {}),
            ("content_id", "f" * 64),
            ("scientific_admission", 0),
        ):
            self.dry.write_bytes(encoded({**previous, key: change}))
            with self.subTest(key=key), self.assertRaisesRegex(release.pub.ReleaseError, "dry"):
                self.preserve(True, {})
        self.assertNotIn("commit", self.events)
        self.assertFalse(self.work.exists())
        with self.assertRaisesRegex(release.pub.ReleaseError, "requires a dry receipt"):
            release.preserve(self.root, self.work, REVISION, RUN_ID, True, {})
        self.dry.write_bytes(initial)
        linked = self.base / "symlink"
        linked.symlink_to(self.dry)
        with self.assertRaisesRegex(release.pub.ReleaseError, "invalid Gold dry"):
            release.bind_dry_receipt(linked, previous)

    def test_early_failure_keeps_the_metadata_scope(self):
        path = self.base / "early.json"
        with (
            mock.patch.object(release, "require_source"),
            mock.patch.object(release, "source_artifact", side_effect=ValueError()),
        ):
            self.assertEqual(release.main(self.arguments(path)), 1)
        self.assertEqual(json.loads(path.read_bytes())["result_scope"], release.catalogue.SCOPE)

    def test_carrier_bytes_scope_disk_target_and_existing_work_are_checked(self):
        self.prerequisites()
        with (
            mock.patch.object(
                release.replay,
                "download_artifact",
                side_effect=lambda _source, path: path.write_bytes(b"bad"),
            ),
            self.assertRaises(release.pub.ReleaseError),
        ):
            self.preserve(False, {})
        self.assertFalse(self.work.exists())
        self.work.mkdir()
        marker = self.work / "keep"
        marker.write_text("owner data")
        with self.assertRaisesRegex(release.pub.ReleaseError, "already exists"):
            self.preserve(False, {})
        self.assertEqual(marker.read_text(), "owner data")
        self.work = self.root / "new"
        with self.assertRaisesRegex(release.pub.ReleaseError, "overlaps"):
            self.preserve(False, {})
        self.work = self.base / "low-disk"
        with mock.patch.object(release.shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
            with self.assertRaisesRegex(release.pub.ReleaseError, "free space"):
                self.preserve(False, {})
        for info in (
            SimpleNamespace(private=True, sha=HUB_PARENT),
            SimpleNamespace(private=False, sha="main"),
        ):
            self.reader.repo_info.return_value = info
            with self.assertRaises(release.pub.ReleaseError):
                release.target(self.reader)
        different = {**self.manifest, "orchestration_run_attempt": 1}
        with mock.patch.object(release.gold, "validate_export", return_value=different):
            with self.assertRaisesRegex(release.pub.ReleaseError, "different provider"):
                self.preserve(False, {})
        self.assertFalse(self.work.exists())

    def prepared_bundle(self):
        bundle = self.base / "prepared"
        bundle.mkdir(exist_ok=True)
        for name, raw in self.bytes.items():
            path = bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        (bundle / "output-manifest.json").write_bytes(encoded(self.manifest))
        return bundle

    def test_payload_and_remote_receiving_reconstruct_every_byte_and_typed_index(self):
        bundle = self.prepared_bundle()
        projection = mock.patch.object(
            release.catalogue, "verify_public", side_effect=self.check_projection
        )
        checked = projection.start()
        self.addCleanup(projection.stop)
        payloads = release.bundle_payloads(bundle, self.manifest)
        self.assertEqual(
            [p.path_in_repo for p in payloads], sorted(p.path_in_repo for p in payloads)
        )
        self.remember_payloads(payloads)
        with (
            mock.patch.object(release.pub, "public_download", side_effect=self.remote_download),
            mock.patch.object(release.gold, "validate_export", side_effect=self.checked_export),
            mock.patch.object(
                release.scientific, "verify_export_providers", side_effect=self.checked_providers
            ),
        ):
            output = self.base / "readback"
            observed = release.verify_immutable_export(
                payloads, self.manifest, HUB_REVISION, output
            )
            self.assertEqual(observed["actual_object_bytes_verified"], len(payloads))
            self.assertEqual(
                (output / "results_index.parquet").read_bytes(), self.bytes["results_index.parquet"]
            )
            self.assertEqual(checked.call_count, 2)
            self.assertEqual(self.events.count("provider-verification"), 0)
            first = self.remote_paths[payloads[0].path_in_repo]
            raw = first.read_bytes()
            first.write_bytes(b"X" + raw[1:])
            with self.assertRaises(release.pub.ReleaseError):
                release.verify_immutable_export(
                    payloads, self.manifest, HUB_REVISION, self.base / "wrong-bytes"
                )
            first.write_bytes(raw + b"x")
            with self.assertRaisesRegex(release.pub.ReleaseError, "size differs"):
                release.verify_immutable_export(
                    payloads, self.manifest, HUB_REVISION, self.base / "wrong-size"
                )
        self.remember_payloads(payloads)
        with (
            mock.patch.object(release.pub, "public_download", side_effect=self.remote_download),
            mock.patch.object(
                release.catalogue,
                "verify_public",
                side_effect=release.pub.ReleaseError("typed export differs"),
            ),
            self.assertRaisesRegex(release.pub.ReleaseError, "typed export differs"),
        ):
            release.verify_immutable_export(
                payloads, self.manifest, HUB_REVISION, self.base / "typed-drift"
            )
        with self.assertRaises(release.pub.ReleaseError):
            release.verify_immutable_export(payloads, self.manifest, "main", self.base / "mutable")
        with self.assertRaises(release.pub.ReleaseError):
            release.verify_immutable_export(payloads, self.manifest, HUB_REVISION, output)
        foreign = [replace(payloads[0], path_in_repo="another/path")]
        with self.assertRaisesRegex(release.pub.ReleaseError, "namespace"):
            release.verify_immutable_export(
                foreign, self.manifest, HUB_REVISION, self.base / "foreign"
            )
        with (
            mock.patch.object(release, "MAX_FILES", 1),
            self.assertRaises(release.pub.ReleaseError),
        ):
            release.bundle_payloads(bundle, self.manifest)
        with (
            mock.patch.object(release, "MAX_JSON_BYTES", 1),
            self.assertRaises(release.pub.ReleaseError),
        ):
            release.bundle_payloads(bundle, self.manifest)
        with self.assertRaises(release.pub.ReleaseError):
            release.bundle_payloads(bundle, {**self.manifest, "content_id": "wrong"})

    def test_actual_gold_module_coupling_keeps_two_synthetic_held_families_unadmitted(self):
        fixture_spec = importlib.util.spec_from_file_location(
            "gold_adapter_contract_fixtures",
            release.ROOT / "scripts/tests/test_gold_result_index.py",
        )
        assert fixture_spec is not None and fixture_spec.loader is not None
        fixtures = importlib.util.module_from_spec(fixture_spec)
        fixture_spec.loader.exec_module(fixtures)
        tasks = [
            fixtures.fixture_task(receiver, status="held")[0]
            for receiver in sorted(release.gold.CONSUMERS)
        ]
        by_consumer = {task["consumer"]: task for task in tasks}
        plan = fixtures.fixture_plan(tasks, execution_enabled=False)
        attempts = [
            {"receipt": fixtures.fixture_receipt(task, status="held"), "family_dir": None}
            for task in tasks
        ]
        bundle = self.base / "real-gold-contract"
        pa, pq = fixtures.arrow_boundary_double()

        def contract(receiver, root=release.ROOT):
            return by_consumer[receiver]

        with (
            mock.patch.object(release.gold, "arrow_libraries", return_value=(pa, pq)),
            mock.patch.object(release.scientific, "task_contract", side_effect=contract),
            mock.patch.object(release.scientific, "verify_provider_receipt") as provider,
            mock.patch.object(release.pub, "public_download", side_effect=self.remote_download),
        ):
            manifest = release.gold.write_export(plan, attempts, bundle)
            self.assertEqual(manifest["index"]["status_counts"]["held"], 2)
            self.assertEqual(manifest["index"]["status_counts"]["passed"], 0)
            self.assertEqual(manifest["index"]["status_counts"]["cached"], 0)
            self.assertEqual(
                release.provider_receipt(bundle, manifest)["actual_provider_receipts_verified"], 0
            )
            # Even an authentic all-held numerical carrier cannot be sent as public Gold.
            with self.assertRaisesRegex(release.pub.ReleaseError, "only the reviewed metadata"):
                release.bundle_payloads(bundle, manifest)
            provider.assert_not_called()

            index_path = bundle / release.gold.INDEX_NAME
            rows = json.loads(index_path.read_bytes()[4:-4])
            rows[0]["status"] = "passed"
            raw = b"PAR1" + release.gold.ep.canonical(rows) + b"PAR1"
            index_path.write_bytes(raw)
            pin = {"size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            for row in manifest["objects"]:
                if row["path"] == release.gold.INDEX_NAME:
                    row.update(pin)
            manifest["index"].update(pin)
            manifest["index"]["logical_rows_sha256"] = release.gold.digest(rows)
            manifest["index"]["status_counts"].update(held=1, passed=1)
            manifest["content_id"] = release.gold.digest(
                {key: value for key, value in manifest.items() if key != "content_id"}
            )
            (bundle / "output-manifest.json").write_bytes(release.gold.ep.canonical(manifest))
            with self.assertRaisesRegex(ValueError, "partial family"):
                release.gold.validate_export(bundle)
            with self.assertRaisesRegex(release.pub.ReleaseError, "only the reviewed metadata"):
                release.bundle_payloads(bundle, manifest)
            provider.assert_not_called()

    def test_readback_parent_symlink_is_rejected_before_directory_creation(self):
        parent = self.base / "linked-parent"
        outside = self.base / "outside"
        outside.mkdir()
        parent.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(release.pub.ReleaseError):
            release.verify_immutable_export([], self.manifest, HUB_REVISION, parent / "new")
        self.assertFalse((outside / "new").exists())

    def arguments(self, receipt, upload=False):
        args = [
            "--source-revision",
            REVISION,
            "--run-id",
            str(RUN_ID),
            "--work",
            str(self.work),
            "--receipt",
            str(receipt),
        ]
        if upload:
            args.extend(["--upload", "--dry-receipt", str(self.dry)])
        return args

    def test_cli_failure_preserves_observed_commit_and_sanitizes_untrusted_error_details(self):
        destination = self.base / "failure.json"

        def failure(_root, _work, _revision, _run_id, _upload, receipt, *, dry_receipt):
            receipt.update(status="published_verified", hub_commit=HUB_REVISION)
            raise RuntimeError("do-not-copy-internal-values")

        with mock.patch.object(release, "preserve", side_effect=failure):
            self.assertEqual(release.main(self.arguments(destination, True)), 1)
        observed = json.loads(destination.read_bytes())
        self.assertEqual(observed["hub_commit"], HUB_REVISION)
        self.assertEqual(observed["status"], "failed")
        self.assertEqual(observed["failure_type"], "RuntimeError")
        self.assertNotIn("do-not-copy", destination.read_text())
        self.assertFalse(observed["scientific_admission"])
        occupied = destination.read_bytes()
        with mock.patch.object(release, "preserve") as preserve:
            self.assertEqual(release.main(self.arguments(destination)), 1)
        preserve.assert_not_called()
        self.assertEqual(destination.read_bytes(), occupied)
        with mock.patch.object(release, "preserve") as preserve:
            self.assertEqual(release.main(self.arguments(release.ROOT / "untracked-gold.json")), 1)
        preserve.assert_not_called()
        with mock.patch.object(release, "preserve") as preserve:
            self.assertEqual(release.main(self.arguments(self.work / "receipt.json")), 1)
        preserve.assert_not_called()

    def test_actual_remote_failure_after_commit_cleans_work_and_retains_the_commit_receipt(self):
        self.prerequisites()
        destination = self.base / "post-commit-failure.json"

        def client(**options):
            self.events.append("reader" if options.get("token") is False else "writer")
            return self.reader if options.get("token") is False else self.writer

        def changed_download(repository, path, revision):
            selected = self.remote_download(repository, path, revision)
            raw = selected.read_bytes()
            selected.write_bytes(b"X" + raw[1:])
            return selected

        with (
            mock.patch.object(release, "ROOT", self.root),
            mock.patch.object(release.gate, "wait_for_strict", return_value={"status": "passed"}),
            mock.patch("huggingface_hub.HfApi", side_effect=client),
            mock.patch.object(release.pub, "public_download", side_effect=changed_download),
        ):
            self.assertEqual(release.main(self.arguments(destination, True)), 1)
        self.assertGreater(self.events.index("writer"), self.events.index("artifact-identity", 2))
        self.assertIn("commit", self.events)
        self.assertFalse(self.work.exists())
        observed = json.loads(destination.read_text())
        self.assertEqual(observed["status"], "failed")
        self.assertEqual(observed["hub_commit"], HUB_REVISION)
        self.assertEqual(observed["failure_type"], "ReleaseError")
        self.assertNotIn("remote_qualification", observed)
        self.assertFalse(observed["scientific_admission"])

    def test_receipt_competing_creation_parent_changes_and_bounds_preserve_owner_files(self):
        for scenario in ("competing", "symlink", "mkdir", "oversize"):
            parent = self.base / scenario
            outside = self.base / f"{scenario}-outside"
            outside.mkdir()
            destination = parent / "receipt.json"
            mkdir = Path.mkdir

            def complete(
                _root,
                _work,
                _revision,
                _run_id,
                _upload,
                receipt,
                *,
                dry_receipt,
                scenario=scenario,
                parent=parent,
                destination=destination,
                outside=outside,
            ):
                receipt.update(status="dry_run_verified")
                if scenario == "competing":
                    parent.mkdir()
                    destination.write_text("owner receipt")
                elif scenario == "symlink":
                    parent.symlink_to(outside, target_is_directory=True)
                elif scenario == "oversize":
                    receipt["extra"] = "x" * 1024

            def changed(
                path,
                *args,
                scenario=scenario,
                parent=parent,
                outside=outside,
                mkdir=mkdir,
                **kwargs,
            ):
                mkdir(path, *args, **kwargs)
                if scenario == "mkdir" and path == parent:
                    path.rmdir()
                    path.symlink_to(outside, target_is_directory=True)

            limit = 100 if scenario == "oversize" else release.MAX_JSON_BYTES
            with (
                self.subTest(scenario=scenario),
                mock.patch.object(release, "preserve", side_effect=complete),
                mock.patch.object(Path, "mkdir", autospec=True, side_effect=changed),
                mock.patch.object(release, "MAX_JSON_BYTES", limit),
            ):
                self.assertEqual(release.main(self.arguments(destination)), 1)
            self.assertFalse((outside / "receipt.json").exists())
            if scenario == "competing":
                self.assertEqual(destination.read_text(), "owner receipt")
        destination = self.base / "success.json"

        def complete(_root, _work, _revision, _run_id, _upload, receipt, *, dry_receipt):
            receipt.update(status="dry_run_verified")

        with mock.patch.object(release, "preserve", side_effect=complete):
            self.assertEqual(release.main(self.arguments(destination)), 0)
        self.assertEqual(json.loads(destination.read_text())["status"], "dry_run_verified")


if __name__ == "__main__":
    unittest.main()
