"""Negative controls for the fixed GraphRAG publication boundary."""

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
spec = importlib.util.spec_from_file_location("graph_release", BASE / "graph_release.py")
assert spec is not None and spec.loader is not None
release = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = release
spec.loader.exec_module(release)

REVISION = "a" * 40
IDENTITY = "b" * 64
HUB_REVISION = "c" * 40


class GraphPublication(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.root = self.base / "source"
        self.root.mkdir()
        self.work = self.base / "output"
        self.cold = self.base / "cold.json"
        self.warm = self.base / "warm.json"
        self.cold.write_text('{"fixture":"cold"}')
        self.warm.write_text('{"fixture":"warm"}')
        self.change = lambda manifest, work: None
        self.tracked = mock.patch.object(release, "require_tracked_sources")
        self.tracked.start()
        self.addCleanup(self.tracked.stop)
        self.reader = mock.Mock()
        self.reader.repo_info.return_value = SimpleNamespace(private=False, sha=HUB_REVISION)
        self.reader.get_paths_info.return_value = []

    def tearDown(self):
        self.temp.cleanup()

    def generated(self, root, work, revision, cold, warm):
        self.assertEqual((root, revision), (self.root, REVISION))
        self.assertEqual(cold, {"fixture": "cold"})
        self.assertEqual(warm, {"fixture": "warm"})
        work.mkdir()
        objects = []
        for name in sorted(release.FILES):
            data = (name + "\n").encode()
            (work / name).write_bytes(data)
            objects.append(
                {
                    "kind": "retained_artifact",
                    "source_path": name,
                    "path_in_repo": "graphrag/" + IDENTITY + "/" + name,
                    "size_bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "redistribution_basis": "Invented publication-boundary fixture",
                }
            )
        manifest = {
            "schema_version": 1,
            "repo_id": release.pub.HUB_REPOSITORY,
            "source_repository": release.pub.REPOSITORY,
            "release_id": "graphrag-" + IDENTITY[:32],
            "objects": objects,
        }
        self.change(manifest, work)
        (work / "manifest.json").write_text(json.dumps(manifest) + "\n")
        return {
            "snapshot_id": IDENTITY,
            "source_revision": revision,
            "scientific_admission": False,
            "node_vector_rows": 2,
            "source_paths": ["conductor/work-packages/example.json"],
            "qualification": {
                "vectors": {"fixture": [1.0]},
                "maximum_absolute_replay_difference": 0.0,
                "query_index_parity": [],
                "query_index_parity_scope": "same_model_cold_offline_replay_not_relevance_quality",
                "cold_receipt_sha256": "c" * 64,
                "warm_receipt_sha256": "d" * 64,
                "cold_observations": {"elapsed_seconds": 1.0},
                "warm_observations": {"elapsed_seconds": 0.5},
                "quality_qualified": False,
                "scientific_admission": False,
            },
        }

    def prepare(self):
        return release.prepare_bundle(self.root, self.work, REVISION, self.cold, self.warm)

    def observed_remote(self):
        return {
            "schema_version": 1,
            "hub_revision": HUB_REVISION,
            "snapshot_id": IDENTITY,
            "publication_verified": True,
            "remote_read_verified": True,
            "actual_object_bytes_verified": 9,
            "joined_rows": 2,
            "row_limit": 2049,
            "scientific_admission": False,
        }

    def preserve(self, upload, receipt):
        return release.preserve(
            self.root,
            self.work,
            REVISION,
            self.cold,
            self.warm,
            upload,
            receipt,
            read_api=self.reader,
        )

    def arguments(self, destination, upload=False):
        args = [
            "--source-revision",
            REVISION,
            "--work",
            str(self.work),
            "--cold-receipt",
            str(self.cold),
            "--warm-receipt",
            str(self.warm),
            "--receipt",
            str(destination),
        ]
        if upload:
            args.append("--upload")
        return args

    def test_dynamic_source_inventory_requires_all_paths_tracked(self):
        self.tracked.stop()
        candidate = {"source_paths": ["conductor/work-packages/example.json"]}
        with mock.patch.object(release.subprocess, "run") as run:
            release.require_tracked_sources(self.root, candidate)
        self.assertEqual(run.call_args.args[0][-1], candidate["source_paths"][0])
        with (
            mock.patch.object(
                release.subprocess,
                "run",
                side_effect=subprocess.CalledProcessError(1, ["git"]),
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            release.require_tracked_sources(self.root, candidate)
        for paths in ([], ["../x"], ["b", "a"], ["a", "a"], [1]):
            with self.subTest(paths=paths), self.assertRaises(release.pub.ReleaseError):
                release.require_tracked_sources(self.root, {"source_paths": paths})

    def test_encoder_observation_scope_and_size_are_checked(self):
        value = self.generated(
            self.root, self.work, REVISION, {"fixture": "cold"}, {"fixture": "warm"}
        )
        observed = release.qualification_observations(value)
        self.assertNotIn("vectors", observed)
        value["qualification"]["quality_qualified"] = True
        with self.assertRaisesRegex(release.pub.ReleaseError, "scope"):
            release.qualification_observations(value)
        value["qualification"]["quality_qualified"] = False
        value["qualification"]["warm_observations"] = {"text": "x" * (1024 * 1024)}
        with self.assertRaisesRegex(release.pub.ReleaseError, "bound"):
            release.qualification_observations(value)

    def test_complete_bundle_is_hashed_by_existing_publisher(self):
        with mock.patch.object(release.graph, "generate", side_effect=self.generated):
            manifest, payloads, candidate = self.prepare()
        self.assertEqual(len(payloads), 9)
        self.assertEqual(len(candidate["publication_objects"]), 9)
        self.assertEqual({o["source_path"] for o in manifest["objects"]}, release.FILES)

    def test_inventory_namespace_and_exact_bytes_reject_tampering(self):
        def extra(manifest, work):
            (work / "unexpected.txt").write_text("unexpected")

        def missing(manifest, work):
            (work / "NOTICE.md").unlink()

        def symlink(manifest, work):
            (work / "NOTICE.md").unlink()
            (work / "NOTICE.md").symlink_to(work / "graph.json")

        def changed(manifest, work):
            (work / "graph.json").write_text("changed bytes")

        def destination(manifest, work):
            manifest["objects"][0]["path_in_repo"] = "gold/unreviewed.json"

        def identity(manifest, work):
            manifest["release_id"] = "wrong-release"

        def duplicate(manifest, work):
            manifest["objects"][1] = manifest["objects"][0].copy()

        def kind(manifest, work):
            manifest["objects"][0]["kind"] = "metadata"

        for change in (extra, missing, symlink, changed, destination, identity, duplicate, kind):
            with self.subTest(change=change.__name__):
                self.work = self.base / change.__name__
                self.change = change
                with (
                    mock.patch.object(release.graph, "generate", side_effect=self.generated),
                    self.assertRaises(release.pub.ReleaseError),
                ):
                    self.prepare()

    def test_bounds_overlap_and_existing_outputs_are_rejected(self):
        with mock.patch.object(release.graph, "generate", side_effect=self.generated):
            with mock.patch.object(release, "MAX_RELEASE_BYTES", 1):
                with self.assertRaisesRegex(release.pub.ReleaseError, "bound"):
                    self.prepare()
        self.work = self.root / "overlap"
        with self.assertRaisesRegex(release.pub.ReleaseError, "overlaps"):
            self.prepare()
        self.work = self.base / "already"
        self.work.mkdir()
        with self.assertRaisesRegex(release.pub.ReleaseError, "already exists"):
            self.prepare()

    def test_encoder_receipts_require_distinct_bounded_canonical_objects(self):
        for value in ('{"a":1,"a":2}', '{"a":NaN}', "[]"):
            self.cold.write_text(value)
            with self.subTest(value=value), self.assertRaises(release.pub.ReleaseError):
                release.read_encoder_receipt(self.cold, self.work)
        self.cold.write_text("{}")
        with (
            mock.patch.object(release, "MAX_ENCODER_RECEIPT_BYTES", 1),
            self.assertRaisesRegex(release.pub.ReleaseError, "bound"),
        ):
            release.read_encoder_receipt(self.cold, self.work)
        with self.assertRaisesRegex(release.pub.ReleaseError, "same file"):
            release.prepare_bundle(self.root, self.work, REVISION, self.cold, self.cold)
        self.cold.unlink()
        self.cold.symlink_to(self.warm)
        with self.assertRaisesRegex(release.pub.ReleaseError, "symlink"):
            release.read_encoder_receipt(self.cold, self.work)

    def test_source_and_dirty_checkout_are_rejected_before_generation(self):
        with self.assertRaises(release.pub.ReleaseError):
            release.require_source(release.ROOT, "main", False)
        with self.assertRaises(release.pub.ReleaseError):
            release.require_source(self.root, REVISION, False)
        with (
            mock.patch.object(
                release.subprocess, "run", return_value=SimpleNamespace(stdout="d" * 40)
            ),
            self.assertRaisesRegex(release.pub.ReleaseError, "differs from checkout"),
        ):
            release.require_source(release.ROOT, REVISION, False)
        with (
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
            release.require_source(release.ROOT, REVISION, True)

    def test_dry_run_does_not_construct_writer_or_wait_for_upload_gate(self):
        with (
            mock.patch.object(release, "require_source"),
            mock.patch.object(release.graph, "generate", side_effect=self.generated),
            mock.patch.object(release.pub, "publish") as publish,
            mock.patch.object(release.gate, "wait_for_strict") as strict,
            mock.patch("huggingface_hub.HfApi") as api,
        ):
            receipt = {}
            self.preserve(False, receipt)
        publish.assert_not_called()
        strict.assert_not_called()
        api.assert_not_called()
        self.assertEqual(receipt["status"], "dry_run_verified")
        observed = receipt["encoder_qualification"]
        self.assertNotIn("vectors", observed)
        self.assertEqual(observed["cold_observations"], {"elapsed_seconds": 1.0})
        self.assertFalse(observed["quality_qualified"])

    def test_upload_requires_strict_and_new_source_check_before_existing_publisher(self):
        events = []

        def source(root, revision, upload):
            events.append("source")

        def strict(revision):
            events.append("strict")
            return {"status": "passed"}

        def published(api, manifest, payloads, receipt, **kwargs):
            events.append("publish")
            self.assertTrue(kwargs["no_overwrite"])
            receipt.update(status="published_verified", hub_commit=HUB_REVISION)

        with (
            mock.patch.object(release, "require_source", side_effect=source),
            mock.patch.object(release.graph, "generate", side_effect=self.generated),
            mock.patch.object(release.gate, "wait_for_strict", side_effect=strict),
            mock.patch.object(release.pub, "publish", side_effect=published),
            mock.patch.object(release.graph, "qualify_remote", return_value=self.observed_remote()),
        ):
            receipt = {}
            self.preserve(True, receipt)
        self.assertEqual(events, ["source", "strict", "source", "publish"])
        self.assertTrue(receipt["remote_qualification"]["remote_read_verified"])
        self.assertFalse(receipt["scientific_admission"])

    def test_failed_strict_never_writes(self):
        with (
            mock.patch.object(release, "require_source"),
            mock.patch.object(release.graph, "generate", side_effect=self.generated),
            mock.patch.object(
                release.gate, "wait_for_strict", side_effect=release.gate.GateError("held")
            ),
            mock.patch.object(release.pub, "publish") as publish,
            self.assertRaises(release.gate.GateError),
        ):
            self.preserve(True, {})
        publish.assert_not_called()

    def test_occupied_release_requires_exact_complete_readback_and_is_never_replaced(self):
        self.reader.get_paths_info.return_value = [object()]
        with (
            mock.patch.object(release, "require_source"),
            mock.patch.object(release.graph, "generate", side_effect=self.generated),
            mock.patch.object(
                release.pub, "verify_remote", side_effect=release.pub.ReleaseError("partial")
            ),
            mock.patch.object(release.pub, "publish") as publish,
            self.assertRaisesRegex(release.pub.ReleaseError, "partial"),
        ):
            self.preserve(True, {})
        publish.assert_not_called()
        self.work = self.base / "identical"
        with (
            mock.patch.object(release, "require_source"),
            mock.patch.object(release.graph, "generate", side_effect=self.generated),
            mock.patch.object(release.pub, "verify_remote", return_value=[]),
            mock.patch.object(release.graph, "qualify_remote", return_value=self.observed_remote()),
            mock.patch.object(release.pub, "publish") as publish,
        ):
            receipt = {}
            self.preserve(True, receipt)
        publish.assert_not_called()
        self.assertEqual(receipt["status"], "already_published_verified")

    def test_remote_flags_do_not_replace_complete_identity_and_join_contract(self):
        candidate = {"snapshot_id": IDENTITY, "node_vector_rows": 2}
        for field, value in (
            ("hub_revision", "main"),
            ("snapshot_id", "0" * 64),
            ("actual_object_bytes_verified", 8),
            ("joined_rows", True),
            ("row_limit", 2),
            ("scientific_admission", True),
            ("remote_read_verified", False),
        ):
            result = {**self.observed_remote(), field: value}
            with (
                self.subTest(field=field),
                mock.patch.object(release.graph, "qualify_remote", return_value=result),
                self.assertRaises(release.pub.ReleaseError),
            ):
                release.remote_receipt(self.root, candidate, {"hub_commit": HUB_REVISION})
        with self.assertRaises(release.pub.ReleaseError):
            release.remote_receipt(self.root, candidate, {"hub_commit": "main"})

    def test_receipt_is_exclusive_and_cannot_replace_encoder_input(self):
        destination = self.base / "receipt.json"
        destination.write_text("previous")
        args = self.arguments(destination)
        with mock.patch.object(release, "preserve") as preserve:
            self.assertEqual(release.main(args), 1)
            preserve.assert_not_called()
        self.assertEqual(destination.read_text(), "previous")
        args[-1] = str(self.cold)
        with mock.patch.object(release, "preserve") as preserve:
            self.assertEqual(release.main(args), 1)
            preserve.assert_not_called()

    def test_source_advance_after_strict_cannot_construct_writer_or_publish(self):
        with (
            mock.patch.object(
                release,
                "require_source",
                side_effect=[None, release.gate.GateError("publication source advanced")],
            ) as source,
            mock.patch.object(release.graph, "generate", side_effect=self.generated),
            mock.patch.object(
                release.gate, "wait_for_strict", return_value={"status": "passed"}
            ) as strict,
            mock.patch("huggingface_hub.HfApi") as api,
            mock.patch.object(release.pub, "publish") as publish,
            self.assertRaisesRegex(release.gate.GateError, "source advanced"),
        ):
            self.preserve(True, {})
        self.assertEqual(source.call_count, 2)
        strict.assert_called_once_with(REVISION)
        api.assert_not_called()
        publish.assert_not_called()

    def test_remote_readback_failure_retains_observed_commit_in_failed_receipt(self):
        destination = self.base / "remote-failure.json"

        def published(api, manifest, payloads, receipt, **kwargs):
            self.assertTrue(kwargs["no_overwrite"])
            receipt.update(status="published_verified", hub_commit=HUB_REVISION)

        with (
            mock.patch.object(release, "ROOT", self.root),
            mock.patch.object(release, "require_source"),
            mock.patch.object(release.graph, "generate", side_effect=self.generated),
            mock.patch.object(release.gate, "wait_for_strict", return_value={"status": "passed"}),
            mock.patch("huggingface_hub.HfApi", return_value=self.reader),
            mock.patch.object(release.pub, "publish", side_effect=published) as publish,
            mock.patch.object(
                release.graph,
                "qualify_remote",
                side_effect=release.pub.ReleaseError("remote graph bytes differ"),
            ) as remote,
        ):
            self.assertEqual(release.main(self.arguments(destination, upload=True)), 1)
        publish.assert_called_once()
        remote.assert_called_once()
        observed = json.loads(destination.read_text())
        self.assertEqual(observed["status"], "failed")
        self.assertEqual(observed["hub_commit"], HUB_REVISION)
        self.assertEqual(observed["failure_type"], "ReleaseError")
        self.assertFalse(observed["scientific_admission"])
        self.assertNotIn("remote_qualification", observed)

    def test_receipt_created_during_operation_is_not_overwritten(self):
        destination = self.base / "concurrent.json"

        def completed(*args):
            args[-1].update(status="dry_run_verified")
            destination.write_text("concurrent receipt")

        with mock.patch.object(release, "preserve", side_effect=completed):
            self.assertEqual(release.main(self.arguments(destination)), 1)
        self.assertEqual(destination.read_text(), "concurrent receipt")

    def test_receipt_parent_changed_during_operation_is_rejected(self):
        parent = self.base / "receipt-parent"
        parent.mkdir()
        other = self.base / "other-parent"
        other.mkdir()
        destination = parent / "receipt.json"

        def completed(*args):
            args[-1].update(status="dry_run_verified")
            parent.rmdir()
            parent.symlink_to(other, target_is_directory=True)

        with mock.patch.object(release, "preserve", side_effect=completed):
            self.assertEqual(release.main(self.arguments(destination)), 1)
        self.assertFalse((other / "receipt.json").exists())

    def test_receipt_parent_is_rechecked_after_mkdir(self):
        parent = self.base / "late-parent"
        other = self.base / "late-other"
        other.mkdir()
        destination = parent / "receipt.json"
        mkdir = Path.mkdir

        def changed(path, *args, **kwargs):
            mkdir(path, *args, **kwargs)
            if path == parent:
                path.rmdir()
                path.symlink_to(other, target_is_directory=True)

        def completed(*args):
            args[-1].update(status="dry_run_verified")

        with (
            mock.patch.object(release, "preserve", side_effect=completed),
            mock.patch.object(Path, "mkdir", autospec=True, side_effect=changed),
        ):
            self.assertEqual(release.main(self.arguments(destination)), 1)
        self.assertTrue(parent.is_symlink())
        self.assertFalse((other / "receipt.json").exists())

    def test_failed_operation_records_only_safe_error_type(self):
        destination = self.base / "failure.json"
        args = self.arguments(destination)
        with mock.patch.object(release, "preserve", side_effect=RuntimeError("private detail")):
            self.assertEqual(release.main(args), 1)
        result = json.loads(destination.read_text())
        self.assertEqual(result["failure_type"], "RuntimeError")
        self.assertNotIn("private detail", destination.read_text())


if __name__ == "__main__":
    unittest.main()
