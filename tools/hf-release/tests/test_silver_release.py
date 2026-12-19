"""Boundary tests for the single reviewed Silver publication adapter."""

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
spec = importlib.util.spec_from_file_location("silver_release", BASE / "silver_release.py")
assert spec is not None and spec.loader is not None
silver = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = silver
spec.loader.exec_module(silver)

REVISION = "a" * 40
IDENTITY = "b" * 64


class SilverPublication(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "source"
        self.root.mkdir()
        self.work = Path(self.temporary.name) / "output"
        self.change = lambda manifest, work: None

    def tearDown(self):
        self.temporary.cleanup()

    def generated(self, root, work, revision):
        self.assertEqual((root, revision), (self.root, REVISION))
        work.mkdir()
        objects = []
        for name in sorted(silver.FILES):
            data = (name + "\n").encode()
            (work / name).write_bytes(data)
            objects.append(
                {
                    "kind": "retained_artifact",
                    "source_path": name,
                    "path_in_repo": "silver/clinical_aggregate/aihw_animals_2021_22/"
                    + IDENTITY
                    + "/"
                    + name,
                    "size_bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "redistribution_basis": "Invented boundary-test fixture",
                }
            )
        manifest = {
            "schema_version": 1,
            "repo_id": silver.pub.HUB_REPOSITORY,
            "source_repository": silver.pub.REPOSITORY,
            "release_id": "silver-aihw-" + IDENTITY[:32],
            "objects": objects,
        }
        self.change(manifest, work)
        (work / "manifest.json").write_text(json.dumps(manifest) + "\n")
        return {"normalization_id": IDENTITY, "scientific_admission": False}

    def test_exact_generated_family_uses_existing_payload_verification(self):
        with mock.patch.object(silver, "generate", side_effect=self.generated):
            manifest, payloads, generated = silver.prepare_bundle(self.root, self.work, REVISION)
        self.assertEqual(len(payloads), 8)
        self.assertEqual(manifest["release_id"], "silver-aihw-" + IDENTITY[:32])
        self.assertFalse(generated["scientific_admission"])
        self.assertEqual({o["source_path"] for o in manifest["objects"]}, silver.FILES)

    def test_rejects_existing_output_and_source_overlap(self):
        self.work.mkdir()
        with self.assertRaisesRegex(silver.pub.ReleaseError, "already exists"):
            silver.prepare_bundle(self.root, self.work, REVISION)
        with self.assertRaisesRegex(silver.pub.ReleaseError, "overlaps"):
            silver.prepare_bundle(self.root, self.root / "new", REVISION)

    def test_rejects_extra_missing_symlink_and_modified_bytes(self):
        def extra(manifest, work):
            (work / "unexpected.txt").write_text("extra")

        def missing(manifest, work):
            (work / "NOTICE.md").unlink()

        def symlink(manifest, work):
            (work / "NOTICE.md").unlink()
            (work / "NOTICE.md").symlink_to(work / "source-cells.csv")

        def tamper(manifest, work):
            (work / "NOTICE.md").write_text("modified")

        for change in (extra, missing, symlink, tamper):
            with self.subTest(change=change.__name__), tempfile.TemporaryDirectory() as temp:
                self.work = Path(temp) / "output"
                self.change = change
                with (
                    mock.patch.object(silver, "generate", side_effect=self.generated),
                    self.assertRaises(silver.pub.ReleaseError),
                ):
                    silver.prepare_bundle(self.root, self.work, REVISION)

    def test_rejects_wrong_namespace_external_source_and_false_hash(self):
        def destination(manifest, work):
            manifest["objects"][0]["path_in_repo"] = "gold/unreviewed.json"

        def release(manifest, work):
            manifest["release_id"] = "unreviewed"

        def extras(manifest, work):
            manifest["objects"][0]["local_path"] = "other"

        def wrong_hash(manifest, work):
            manifest["objects"][0]["sha256"] = "0" * 64

        def wrong_kind(manifest, work):
            manifest["objects"][0]["kind"] = "metadata"

        for change in (destination, release, extras, wrong_hash, wrong_kind):
            with self.subTest(change=change.__name__), tempfile.TemporaryDirectory() as temp:
                self.work = Path(temp) / "output"
                self.change = change
                with (
                    mock.patch.object(silver, "generate", side_effect=self.generated),
                    self.assertRaises(silver.pub.ReleaseError),
                ):
                    silver.prepare_bundle(self.root, self.work, REVISION)

    def test_source_identity_and_dirty_checkout_fail_before_generation(self):
        with self.assertRaisesRegex(silver.pub.ReleaseError, "source revision"):
            silver.require_source(silver.ROOT, "main", False)
        with self.assertRaisesRegex(silver.pub.ReleaseError, "root differs"):
            silver.require_source(self.root, REVISION, False)
        with (
            mock.patch.object(
                silver.subprocess,
                "run",
                return_value=SimpleNamespace(stdout="c" * 40 + "\n"),
            ),
            self.assertRaisesRegex(silver.pub.ReleaseError, "differs from checkout"),
        ):
            silver.require_source(silver.ROOT, REVISION, False)
        responses = [
            SimpleNamespace(stdout=REVISION + "\n"),
            SimpleNamespace(),
            subprocess.CalledProcessError(1, ["git", "diff"]),
        ]
        with (
            mock.patch.object(silver.subprocess, "run", side_effect=responses),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            silver.require_source(silver.ROOT, REVISION, True)

    def test_upload_requires_context_and_strict_before_existing_client(self):
        receipt = {}
        reader = mock.Mock()
        reader.repo_info.return_value = SimpleNamespace(private=False, sha="d" * 40)
        reader.get_paths_info.return_value = []
        writer = mock.Mock()

        def published(api, manifest, payloads, receipt, **kwargs):
            receipt.update(status="published_verified", hub_commit="d" * 40)

        with (
            mock.patch.object(silver, "require_source") as source,
            mock.patch.object(silver, "generate", side_effect=self.generated),
            mock.patch.object(
                silver.gate, "wait_for_strict", return_value={"status": "passed"}
            ) as strict,
            mock.patch.object(silver.pub, "publish", side_effect=published) as publish,
            mock.patch.object(
                silver, "qualify_remote", return_value={"remote_read_verified": True}
            ),
        ):
            silver.preserve(
                self.root,
                self.work,
                REVISION,
                True,
                receipt,
                read_api=reader,
                write_api=writer,
            )
        self.assertEqual(source.call_count, 2)
        strict.assert_called_once_with(REVISION)
        self.assertIs(publish.call_args.args[0], writer)
        self.assertTrue(publish.call_args.kwargs["no_overwrite"])
        self.assertFalse(receipt["scientific_admission"])

    def test_dry_run_and_identical_release_do_not_write(self):
        for occupied in (False, True):
            with self.subTest(occupied=occupied), tempfile.TemporaryDirectory() as temp:
                self.work = Path(temp) / "output"
                receipt = {}
                reader = mock.Mock()
                reader.repo_info.return_value = SimpleNamespace(private=False, sha="d" * 40)
                reader.get_paths_info.return_value = [object()] if occupied else []
                with (
                    mock.patch.object(silver, "require_source"),
                    mock.patch.object(silver, "generate", side_effect=self.generated),
                    mock.patch.object(
                        silver.pub, "verify_remote", return_value=[{"status": "verified"}]
                    ) as remote,
                    mock.patch.object(silver.pub, "publish") as publish,
                    mock.patch.object(
                        silver, "qualify_remote", return_value={"remote_read_verified": True}
                    ) as remote_query,
                    mock.patch.object(silver.gate, "wait_for_strict") as strict,
                ):
                    silver.preserve(self.root, self.work, REVISION, False, receipt, read_api=reader)
                publish.assert_not_called()
                strict.assert_not_called()
                self.assertEqual(remote.call_count, int(occupied))
                self.assertEqual(remote_query.call_count, int(occupied))
                self.assertEqual(
                    receipt["status"],
                    "already_published_verified" if occupied else "dry_run_verified",
                )

    def test_partial_or_changed_remote_release_is_never_replaced(self):
        receipt = {}
        reader = mock.Mock()
        reader.repo_info.return_value = SimpleNamespace(private=False, sha="d" * 40)
        reader.get_paths_info.return_value = [object()]
        with (
            mock.patch.object(silver, "require_source"),
            mock.patch.object(silver, "generate", side_effect=self.generated),
            mock.patch.object(
                silver.pub,
                "verify_remote",
                side_effect=silver.pub.ReleaseError("remote mismatch"),
            ),
            mock.patch.object(silver.pub, "publish") as publish,
            self.assertRaisesRegex(silver.pub.ReleaseError, "remote mismatch"),
        ):
            silver.preserve(self.root, self.work, REVISION, True, receipt, read_api=reader)
        publish.assert_not_called()

    def test_private_target_does_not_expand_access(self):
        reader = mock.Mock()
        reader.repo_info.return_value = SimpleNamespace(private=True, sha="d" * 40)
        with (
            mock.patch.object(silver, "require_source"),
            mock.patch.object(silver, "generate", side_effect=self.generated),
            mock.patch.object(silver.pub, "publish") as publish,
            self.assertRaisesRegex(silver.pub.ReleaseError, "existing public"),
        ):
            silver.preserve(self.root, self.work, REVISION, True, {}, read_api=reader)
        publish.assert_not_called()

    def test_source_guard_requires_clean_tracked_exact_revision_and_context(self):
        responses = [
            SimpleNamespace(stdout=REVISION + "\n"),
            SimpleNamespace(),
            SimpleNamespace(),
        ]
        with (
            mock.patch.object(silver.subprocess, "run", side_effect=responses) as run,
            mock.patch.object(silver.gate, "require_context") as context,
            mock.patch.object(silver.gate, "require_current_source") as current,
        ):
            silver.require_source(silver.ROOT, REVISION, True)
        self.assertEqual(run.call_count, 3)
        context.assert_called_once_with(REVISION)
        self.assertEqual(current.call_args.args[0], REVISION)
        with (
            mock.patch.object(silver.pub, "__file__", str(self.root / "publisher.py")),
            self.assertRaisesRegex(silver.pub.ReleaseError, "outside"),
        ):
            silver.require_source(silver.ROOT, REVISION, False)

    def test_reviewed_module_loading_and_remote_receipt_contract(self):
        generator = self.root / silver.GENERATOR
        generator.parent.mkdir(parents=True)
        generator.write_text(
            "def generate(root, work, revision):\n"
            "    return {'normalization_id': 'fixture', 'scientific_admission': False}\n"
            "def qualify_remote(candidate, revision, root):\n"
            "    return {'schema_version': 1, "
            "'normalization_id': candidate['normalization_id'], "
            "'hub_revision': revision, 'remote_read_verified': True, "
            "'scientific_admission': False, 'publication_verified': True, "
            "'actual_object_bytes_verified': 6, 'joined_rows': 12, 'row_limit': 13}\n"
        )
        candidate = silver.generate(self.root, self.work, REVISION)
        receipt = {"hub_commit": REVISION}
        silver.remote_receipt(self.root, candidate, receipt)
        self.assertTrue(receipt["remote_qualification"]["remote_read_verified"])
        with self.assertRaisesRegex(silver.pub.ReleaseError, "readback revision"):
            silver.remote_receipt(self.root, candidate, {})
        with (
            mock.patch.object(
                silver,
                "qualifier",
                return_value=SimpleNamespace(
                    qualify_remote=lambda *a: {"remote_read_verified": False}
                ),
            ),
            self.assertRaisesRegex(silver.pub.ReleaseError, "incomplete"),
        ):
            silver.qualify_remote(self.root, candidate, REVISION)
        with (
            mock.patch.object(
                silver, "qualifier", return_value=SimpleNamespace(generate=lambda *a: [])
            ),
            self.assertRaisesRegex(silver.pub.ReleaseError, "generator result"),
        ):
            silver.generate(self.root, self.work, REVISION)
        with (
            mock.patch.object(silver.importlib.util, "spec_from_file_location", return_value=None),
            self.assertRaisesRegex(silver.pub.ReleaseError, "unavailable"),
        ):
            silver.qualifier(self.root)

    def test_command_receipts_retain_failures_without_overwriting_source(self):
        receipt_path = self.root.parent / "receipt.json"
        args = [
            "--source-revision",
            REVISION,
            "--work",
            str(self.work),
            "--receipt",
            str(receipt_path),
        ]
        with mock.patch.object(silver, "preserve", side_effect=silver.pub.ReleaseError("held")):
            self.assertEqual(silver.main(args), 1)
        receipt = json.loads(receipt_path.read_text())
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["reason"], "held")
        original = receipt_path.read_bytes()
        with mock.patch.object(silver, "preserve") as preserve:
            self.assertEqual(silver.main(args), 1)
        preserve.assert_not_called()
        self.assertEqual(receipt_path.read_bytes(), original)
        receipt_path.unlink()
        with mock.patch.object(
            silver,
            "preserve",
            side_effect=lambda root, work, revision, upload, receipt: receipt.update(
                status="dry_run_verified"
            ),
        ):
            self.assertEqual(silver.main(args), 0)
        self.assertEqual(json.loads(receipt_path.read_text())["status"], "dry_run_verified")
        with mock.patch.object(silver, "preserve") as preserve:
            self.assertEqual(
                silver.main(
                    [
                        "--source-revision",
                        REVISION,
                        "--work",
                        str(self.work),
                        "--receipt",
                        str(silver.ROOT / "unreviewed-receipt.json"),
                    ]
                ),
                1,
            )
        preserve.assert_not_called()

    def test_limits_and_invalid_generated_identity_fail_closed(self):
        for result in ({}, {"normalization_id": IDENTITY, "scientific_admission": True}):
            with (
                self.subTest(result=result),
                mock.patch.object(silver, "generate", return_value=result),
                self.assertRaises(silver.pub.ReleaseError),
            ):
                silver.prepare_bundle(self.root, self.work, REVISION)

        def oversized(manifest, work):
            (work / "NOTICE.md").write_bytes(b"x" * (silver.MAX_OBJECT_BYTES + 1))

        self.change = oversized
        with (
            mock.patch.object(silver, "generate", side_effect=self.generated),
            self.assertRaisesRegex(silver.pub.ReleaseError, "exceeds bound"),
        ):
            silver.prepare_bundle(self.root, self.work, REVISION)

    def test_remote_qualification_requires_actual_complete_bounded_receiving(self):
        candidate = {"normalization_id": IDENTITY}
        complete = {
            "schema_version": 1,
            "normalization_id": IDENTITY,
            "hub_revision": REVISION,
            "publication_verified": True,
            "remote_read_verified": True,
            "actual_object_bytes_verified": 6,
            "joined_rows": 12,
            "row_limit": 13,
            "scientific_admission": False,
        }
        changes = (
            {"schema_version": True},
            {"normalization_id": "c" * 64},
            {"hub_revision": "d" * 40},
            {"publication_verified": False},
            {"remote_read_verified": False},
            {"actual_object_bytes_verified": 5},
            {"actual_object_bytes_verified": 6.0},
            {"joined_rows": 11},
            {"row_limit": 12},
            {"scientific_admission": True},
        )
        for change in changes:
            result = {**complete, **change}
            module = SimpleNamespace(qualify_remote=mock.Mock(return_value=result))
            with (
                self.subTest(change=change),
                mock.patch.object(silver, "qualifier", return_value=module),
                self.assertRaisesRegex(silver.pub.ReleaseError, "incomplete"),
            ):
                silver.qualify_remote(self.root, candidate, REVISION)
        module = SimpleNamespace(qualify_remote=mock.Mock(return_value=complete))
        with mock.patch.object(silver, "qualifier", return_value=module):
            self.assertEqual(silver.qualify_remote(self.root, candidate, REVISION), complete)

    def test_failed_strict_gate_never_calls_writer(self):
        reader = mock.Mock()
        reader.repo_info.return_value = SimpleNamespace(private=False, sha="d" * 40)
        reader.get_paths_info.return_value = []
        with (
            mock.patch.object(silver, "require_source"),
            mock.patch.object(silver, "generate", side_effect=self.generated),
            mock.patch.object(
                silver.gate, "wait_for_strict", side_effect=silver.gate.GateError("held")
            ),
            mock.patch.object(silver.pub, "publish") as publish,
            self.assertRaisesRegex(silver.gate.GateError, "held"),
        ):
            silver.preserve(self.root, self.work, REVISION, True, {}, read_api=reader)
        publish.assert_not_called()

    def test_receipt_created_during_work_is_preserved(self):
        destination = self.root.parent / "receipt.json"
        original = b"another receipt\n"

        def concurrent_receipt(root, work, revision, upload, receipt):
            destination.write_bytes(original)
            receipt.update(status="dry_run_verified")

        args = [
            "--source-revision",
            REVISION,
            "--work",
            str(self.work),
            "--receipt",
            str(destination),
        ]
        with mock.patch.object(silver, "preserve", side_effect=concurrent_receipt):
            self.assertEqual(silver.main(args), 1)
        self.assertEqual(destination.read_bytes(), original)

    def test_receipt_parent_symlink_is_rechecked_after_work(self):
        destination = self.root.parent / "receipts" / "receipt.json"
        preserved = self.root / "receipt.json"
        original = b"existing source evidence\n"
        preserved.write_bytes(original)

        def changed_parent(root, work, revision, upload, receipt):
            destination.parent.symlink_to(self.root, target_is_directory=True)
            receipt.update(status="dry_run_verified")

        args = [
            "--source-revision",
            REVISION,
            "--work",
            str(self.work),
            "--receipt",
            str(destination),
        ]
        with mock.patch.object(silver, "preserve", side_effect=changed_parent):
            self.assertEqual(silver.main(args), 1)
        self.assertEqual(preserved.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
