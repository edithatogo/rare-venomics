"""Synthetic controls for the exact two-member reference retention boundary."""

import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/hf-release"))
sys.path.insert(0, str(ROOT / "scripts"))
import reference_evidence as ref  # noqa: E402

REVISION = "a" * 40
PARENT = "b" * 40
NOTICE = b"Invented fixture notice; no real source payload.\n"


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def archive_bytes(contents):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_STORED) as archive:
        for name, data in contents.items():
            archive.writestr(name, data)
    return stream.getvalue()


class ReferenceEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root = self.base / "checkout"
        self.root.mkdir()
        self.work = self.base / "work"
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.contents = {
            ref.GENE_PAIRS: (
                b"cpg\tentrezid\tsymbol\talias\tgroup\n"
                b"cg00000001\t1\tGENE1\t\tTSS200\n"
                b"cg00000002\t2\tGENE2\tALIAS2\tBody\n"
            ),
            ref.DENOMINATOR: b"cg00000001\ncg00000002\ncg00000003\n",
            "annotation-source-notices.tsv": ref.NATIVE_NOTICES.encode(),
            "reference-objects.tsv": (
                "EHID\tTitle\tserialized_rds_sha256\n"
                + "".join(
                    f"EH{index}\t{title}\t{'1' * 64}\n"
                    for index, title in enumerate(
                        (
                            "HM450.address",
                            "HM450.probeInfo",
                            "idatSignature",
                            "KYCG.HM450.Mask.20220123",
                        ),
                        1,
                    )
                )
            ).encode(),
            "sample-private.txt": b"UNSELECTED PRIVATE CARRIER SENTINEL\n",
        }
        self.source = dict(ref.SOURCE)
        self.stack.enter_context(patch.object(ref, "SOURCE", self.source))
        self.stack.enter_context(
            patch.object(
                ref,
                "MEMBERS",
                {
                    name: (len(self.contents[name]), digest(self.contents[name]))
                    for name in (ref.GENE_PAIRS, ref.DENOMINATOR)
                },
            )
        )
        self.stack.enter_context(patch.object(ref, "ROWS", {ref.GENE_PAIRS: 2, ref.DENOMINATOR: 3}))
        self.rebuild_archive()
        self.manifest = {
            "schema_version": 1,
            "repo_id": ref.pub.HUB_REPOSITORY,
            "release_id": ref.RELEASE_ID,
            "source_artifact": dict(self.source),
            "scientific_admission": False,
            "production_accepted": False,
            "consumer_stages": [],
            "objects": [
                {
                    "kind": "retained_artifact",
                    "source_path": "selected/" + name,
                    "path_in_repo": f"{ref.PREFIX}/{name}",
                    "size_bytes": size,
                    "sha256": sha,
                    "redistribution_basis": "Invented fixture bytes only",
                }
                for name, (size, sha) in ref.MEMBERS.items()
            ],
        }
        self.manifest["objects"].append(
            {
                "kind": "metadata",
                "source_path": ref.NOTICE_PATH,
                "path_in_repo": f"releases/{ref.RELEASE_ID}/NOTICE.md",
                "size_bytes": len(NOTICE),
                "sha256": digest(NOTICE),
                "redistribution_basis": "Invented fixture notice",
            }
        )
        self.review = {
            "schema_version": 1,
            "execution_mode": "actual_independent_review",
            "reviewer": "independent-fixture-reviewer",
            "implementation_owner": "fixture-implementer",
            "notice_sha256": digest(NOTICE),
            "source_artifact_sha256": self.source["sha256"],
            "member_names": list(ref.MEMBERS),
            "decision": "rights_hold",
            "checks": {name: name != "resource_redistribution" for name in ref.CHECKS},
        }
        self.write_contract()

    def rebuild_archive(self):
        self.archive = archive_bytes(self.contents)
        self.source.update(
            size_bytes=len(self.archive),
            sha256=digest(self.archive),
            member_count=len(self.contents),
        )

    def write_contract(self):
        self.raw = encoded(self.manifest)
        self.review["manifest_sha256"] = digest(self.raw)
        self.review_raw = encoded(self.review)
        for relative, data in (
            (ref.MANIFEST_PATH, self.raw),
            (ref.REVIEW_PATH, self.review_raw),
            (ref.NOTICE_PATH, NOTICE),
        ):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def accept_synthetic_review(self):
        self.review.update(
            decision="accepted_exact_members",
            checks=dict.fromkeys(ref.CHECKS, True),
        )
        self.write_contract()

    def producer(self):
        return {
            "id": self.source["run_id"],
            "run_attempt": self.source["run_attempt"],
            "path": self.source["workflow_path"],
            "head_sha": self.source["source_revision"],
            "head_branch": "main",
            "event": "push",
            "status": "completed",
            "conclusion": "success",
            "repository": {
                "id": self.source["repository_id"],
                "full_name": self.source["repository"],
            },
            "head_repository": {
                "id": self.source["repository_id"],
                "full_name": self.source["repository"],
            },
        }

    def network(self, occupied=False):
        self.guard = self.stack.enter_context(patch.object(ref, "require_source"))
        self.strict = self.stack.enter_context(
            patch.object(ref.gate, "wait_for_strict", return_value={"status": "passed"})
        )
        self.run = self.stack.enter_context(
            patch.object(
                ref.subprocess,
                "run",
                return_value=types.SimpleNamespace(stdout=encoded(self.producer())),
            )
        )

        def download(source, destination):
            self.assertEqual(source["artifact_id"], self.source["artifact_id"])
            self.assertEqual(source["sha256"], digest(self.archive))
            destination.write_bytes(self.archive)

        self.download = self.stack.enter_context(
            patch.object(ref.replay, "download_artifact", side_effect=download)
        )
        self.api = Mock()
        self.api.repo_info.return_value = types.SimpleNamespace(private=False, sha=PARENT)
        self.api.get_paths_info.return_value = [object()] if occupied else []
        self.api_factory = self.stack.enter_context(
            patch("huggingface_hub.HfApi", return_value=self.api)
        )
        self.commit = self.stack.enter_context(patch.object(ref.pub, "commit_verified_payloads"))

    @staticmethod
    def load_publisher_test_module(filename):
        spec = importlib.util.spec_from_file_location(
            "reference_publisher_order_fixture",
            ROOT / "tools/hf-release/tests" / filename,
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_import_order_preserves_the_canonical_replay_error_identity(self):
        canonical = ref.pub
        self.assertIs(sys.modules["publisher"], canonical)
        self.assertIs(ref.replay.pub, canonical)
        with patch.dict(sys.modules, {"publisher": canonical}):
            for filename, attribute in (
                ("test_publisher.py", "publisher"),
                ("test_publisher_receipt.py", "PUBLISHER"),
            ):
                with self.subTest(module=filename):
                    publisher_tests = self.load_publisher_test_module(filename)
                    self.assertIs(getattr(publisher_tests, attribute), canonical)
                    self.assertIs(sys.modules["publisher"], canonical)
                    self.assertIs(ref.replay.pub, canonical)
                    with self.assertRaisesRegex(canonical.ReleaseError, "identity fixture"):
                        ref.require(False, "identity fixture")

    def test_publisher_loader_rejects_a_cached_module_from_a_different_source(self):
        canonical = ref.pub
        for filename in ("test_publisher.py", "test_publisher_receipt.py"):
            for source in (None, str(self.base / "other-publisher.py")):
                foreign = types.ModuleType("publisher")
                if source is not None:
                    foreign.__file__ = source
                with (
                    self.subTest(module=filename, source=source),
                    patch.dict(sys.modules, {"publisher": foreign}),
                ):
                    with self.assertRaisesRegex(ImportError, "different source path"):
                        self.load_publisher_test_module(filename)
                    self.assertIs(sys.modules["publisher"], foreign)
                self.assertIs(sys.modules["publisher"], canonical)

    def test_fixed_contract_and_independent_hold_are_bound(self):
        manifest, review = ref.read_contract(self.raw, self.review_raw, NOTICE)
        self.assertEqual(len(manifest["objects"]), 3)
        with self.assertRaisesRegex(ref.pub.ReleaseError, "remain held"):
            ref.require_approval(review)
        self.accept_synthetic_review()
        ref.require_approval(self.review)
        for change in (
            {"execution_mode": "self_attestation"},
            {"reviewer": "fixture-implementer"},
            {"reviewer": ""},
            {"implementation_owner": None},
            {"checks": dict.fromkeys(ref.CHECKS, False)},
        ):
            with self.subTest(change=change), self.assertRaises(ref.pub.ReleaseError):
                ref.require_approval({**self.review, **change})

    def test_changed_member_identity_admission_notice_and_review_fail(self):
        cases = (
            lambda value: value.update(release_id="unreviewed"),
            lambda value: value.update(scientific_admission=True),
            lambda value: value.update(production_accepted=True),
            lambda value: value.update(consumer_stages=["scientific"]),
            lambda value: value["source_artifact"].update(run_attempt=True),
            lambda value: value["source_artifact"].update(artifact_id=1),
            lambda value: value["objects"][0].update(source_path="private-carrier.zip"),
            lambda value: value["objects"][0].update(sha256="0" * 64),
            lambda value: value["objects"][0].update(path_in_repo="bronze/whole-archive.zip"),
            lambda value: value["objects"][2].update(sha256="0" * 64),
            lambda value: value["objects"][2].update(source_path="unreviewed.md"),
            lambda value: value["objects"].append(value["objects"][0]),
        )
        for mutate in cases:
            value = json.loads(self.raw)
            mutate(value)
            changed = encoded(value)
            review = {**self.review, "manifest_sha256": digest(changed)}
            with self.subTest(mutate=mutate), self.assertRaises(ref.pub.ReleaseError):
                ref.read_contract(changed, encoded(review), NOTICE)
        for change in (
            {"schema_version": True},
            {"manifest_sha256": "0" * 64},
            {"notice_sha256": "0" * 64},
            {"source_artifact_sha256": "0" * 64},
            {"member_names": [ref.GENE_PAIRS]},
            {"decision": "approved"},
            {"checks": {"resource_redistribution": True}},
            {"checks": dict.fromkeys(ref.CHECKS, 1)},
        ):
            with self.subTest(change=change), self.assertRaises(ref.pub.ReleaseError):
                ref.read_contract(self.raw, encoded({**self.review, **change}), NOTICE)
        with self.assertRaises(ref.pub.ReleaseError):
            ref.read_contract(self.raw, self.review_raw[:-2] + b', "schema_version": 1}', NOTICE)

    def test_producer_run_and_repository_must_match(self):
        ref.validate_run(self.producer())
        for change in (
            {"run_attempt": True},
            {"id": 1},
            {"path": "other.yml"},
            {"head_sha": REVISION},
            {"head_branch": "draft"},
            {"event": "pull_request"},
            {"status": "in_progress"},
            {"conclusion": "failure"},
            {"head_repository": {"id": self.source["repository_id"], "full_name": "fork/repo"}},
            {"repository": None},
        ):
            with self.subTest(change=change), self.assertRaises(ref.pub.ReleaseError):
                ref.validate_run({**self.producer(), **change})

    def companion(self):
        self.stack.enter_context(
            patch.dict("os.environ", {"GITHUB_EVENT_NAME": "workflow_dispatch"})
        )
        self.stack.enter_context(patch.object(ref.gate, "require_context"))
        self.current = self.stack.enter_context(patch.object(ref.gate, "require_current_source"))
        alternative = {
            **self.source,
            "run_id": 12,
            "artifact_id": 13,
            "artifact_name": "later",
            "source_revision": "d" * 40,
            "expanded_bytes": sum(len(v) for v in self.contents.values()),
        }
        self.stack.enter_context(patch.object(ref, "COMPARISON", alternative))
        self.stack.enter_context(
            patch.object(ref, "RESOURCE_SHA256", digest(self.contents["reference-objects.tsv"]))
        )
        self.network()
        self.run.return_value.stdout = encoded({**self.producer(), "id": 12, "head_sha": "d" * 40})
        self.download.side_effect = lambda source, path: path.write_bytes(self.archive)
        return alternative

    def test_independent_comparison_reads_only_four_members_and_never_publishes(self):
        other = self.companion()
        self.accept_synthetic_review()
        record = {}
        names = []
        read = zipfile.ZipFile.open

        def watch(archive, name, *args, **kwargs):
            names.append(name)
            return read(archive, name, *args, **kwargs)

        with patch.object(zipfile.ZipFile, "open", watch):
            ref.compare(self.root, self.work, REVISION, record)
        self.assertEqual(set(names), set(self.contents) - {"sample-private.txt"})
        self.assertEqual(record["status"], "comparison_verified")
        self.assertFalse(record["private_archive_verified"])
        self.assertFalse(record["publication"])
        self.assertEqual(record["compared_artifact"], other)
        self.assertEqual(record["original_artifact_id"], self.source["artifact_id"])
        self.assertEqual(record["member_checks"]["denominator_rows"], 3)
        self.assertEqual(
            [v["sha256"] for v in record["members"]],
            [digest(self.contents[n]) for n in ref.MEMBERS],
        )
        self.assertEqual(self.download.call_args.args[0]["artifact_id"], 13)
        self.assertEqual(self.download.call_args.args[0]["head_revision"], "d" * 40)
        self.assertFalse(self.work.exists())
        self.assertNotIn("SENTINEL", str(record))
        self.api_factory.assert_not_called()
        self.commit.assert_not_called()

    def test_comparison_requires_exact_producer_inventory_and_resource_receipt(self):
        other = self.companion()
        for field, bad in (
            ("source_revision", REVISION),
            ("run_id", 3),
            ("size_bytes", 1),
            ("sha256", "f" * 64),
            ("member_count", 1),
            ("expanded_bytes", 1),
        ):
            with self.subTest(field=field), patch.dict(other, {field: bad}):
                with self.assertRaises(ref.pub.ReleaseError):
                    ref.compare(self.root, self.work, REVISION, {})
                self.assertFalse(self.work.exists())
        with (
            patch.object(ref, "RESOURCE_SHA256", "f" * 64),
            self.assertRaises(ref.pub.ReleaseError),
        ):
            ref.compare(self.root, self.work, REVISION, {})
        self.assertFalse(self.work.exists())
        self.work.mkdir()
        owner = self.work / "owner"
        owner.touch()
        with self.assertRaises(ref.pub.ReleaseError):
            ref.compare(self.root, self.work, REVISION, {})
        self.assertTrue(owner.exists())
        self.api_factory.assert_not_called()

    def test_comparison_must_stay_on_manually_selected_current_main(self):
        self.companion()
        with (
            patch.dict("os.environ", {"GITHUB_EVENT_NAME": "pull_request"}),
            self.assertRaises(ref.pub.ReleaseError),
        ):
            ref.compare(self.root, self.work, REVISION, {})
        self.download.assert_not_called()
        self.current.side_effect = [None, ref.gate.GateError("stale main")]
        receipt = {}
        with self.assertRaises(ref.gate.GateError):
            ref.compare(self.root, self.work, REVISION, receipt)
        self.assertNotIn("status", receipt)
        self.assertFalse(self.work.exists())
        self.commit.assert_not_called()

    def test_comparison_rejects_unsafe_unselected_entries(self):
        other = self.companion()
        self.contents["../escape"] = b"ignored"
        self.archive = archive_bytes(self.contents)
        other.update(
            member_count=len(self.contents),
            size_bytes=len(self.archive),
            expanded_bytes=sum(len(v) for v in self.contents.values()),
            sha256=digest(self.archive),
        )
        with self.assertRaises(ref.pub.ReleaseError):
            ref.compare(self.root, self.work, REVISION, {})
        self.assertFalse(self.work.exists())

    def test_comparison_command_excludes_upload_and_unknown_producers(self):
        self.companion()
        out = self.base / "proof.json"
        args = ["--source-revision", REVISION, "--work", str(self.work), "--receipt", str(out)]
        for flags in (
            ["--compare-run", "13"],
            ["--compare-run", "12", "--upload"],
            ["--private-readback", "copy.zip", "--upload"],
            ["--private-readback", "copy.zip", "--compare-run", "12"],
            ["--private-original-readback", "first.zip", "--upload"],
            ["--private-original-readback", "first.zip", "--compare-run", "12"],
            ["--private-original-readback", "first.zip", "--private-readback", "copy.zip"],
        ):
            with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
                ref.main(args + flags)
            self.assertFalse(out.exists())
        with patch.object(ref, "ROOT", self.root):
            self.assertEqual(ref.main(args + ["--compare-run", "12"]), 0)
        self.assertEqual(json.loads(out.read_bytes())["status"], "comparison_verified")
        self.api_factory.assert_not_called()
        self.commit.assert_not_called()

    def private_args(self, carrier, out, *, original=False):
        args = ["--source-revision", REVISION, "--work", str(self.work), "--receipt", str(out)]
        mode = "--private-original-readback" if original else "--private-readback"
        return args + [mode, str(carrier)]

    def test_original_custody_uses_only_the_bound_archive_and_extracts_nothing(self):
        self.network()
        carrier = self.base / "retained-original.zip"
        out = self.base / "original.json"
        data = archive_bytes({"hidden-name.txt": b"PRIVATE SENTINEL"})
        carrier.write_bytes(data)
        original = dict(ref.ORIGINAL, size_bytes=len(data), sha256=digest(data), member_count=1)
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(ref, "ROOT", self.root),
            patch.object(ref, "ORIGINAL", original),
            patch.object(ref, "require_checkout") as checked,
            patch.object(ref, "inspection_manifest") as manifest,
            patch.object(ref, "qualify") as selected,
            patch.object(ref.replay, "validate_archive", wraps=ref.replay.validate_archive) as crc,
        ):
            self.assertEqual(ref.main(self.private_args(carrier, out, original=True)), 0)
        self.assertEqual(checked.call_count, 2)
        crc.assert_called_once()
        manifest.assert_not_called()
        selected.assert_not_called()
        for op in (self.run, self.download, self.strict, self.api_factory, self.commit):
            op.assert_not_called()
        record = json.loads(out.read_bytes())
        self.assertEqual(record["status"], "private_original_readback_verified")
        self.assertTrue(record["private_archive_verified"])
        self.assertEqual(record["artifact_id"], 15303996739)
        self.assertEqual(record["archive_run_id"], 46244370477)
        self.assertEqual(record["archive_source_revision"], original["source_revision"])
        self.assertEqual(record["archive_size_bytes"], len(data))
        self.assertEqual(record["archive_sha256"], digest(data))
        self.assertEqual(record["unique_members_crc_verified"], 1)
        self.assertEqual(record["transfer_credit"], 0)
        self.assertFalse(record["publication"] or record["scientific_admission"])
        self.assertFalse(record["whole_archive_publication"] or record["production_accepted"])
        for key in ("release_id", "manifest_sha256", "members", "review_decision"):
            self.assertNotIn(key, record)
        for excluded in (carrier.name, str(self.base), "hidden-name", "SENTINEL"):
            self.assertNotIn(excluded, out.read_text())
        self.assertEqual(carrier.read_bytes(), data)
        self.assertFalse(self.work.exists())

    def test_private_receipt_never_echoes_an_invalid_revision(self):
        carrier = self.base / "retained.zip"
        for original in (False, True):
            out = self.base / f"invalid-{original}.json"
            args = self.private_args(carrier, out, original=original)
            args[1] = str(carrier)
            with patch.object(ref, "private_readback") as read:
                self.assertEqual(ref.main(args), 1)
                read.assert_not_called()
            record = json.loads(out.read_bytes())
            self.assertEqual(record["status"], "failed")
            self.assertNotIn("source_revision", record)
            self.assertNotIn(str(self.base), out.read_text())
            self.assertEqual("release_id" in record, not original)

    def test_original_readback_rejects_wrong_carrier_corruption_ci_and_changes(self):
        carrier = self.base / "historical.zip"
        self.assertEqual(ref.main(self.private_args(carrier, carrier, original=True)), 1)
        self.assertFalse(carrier.exists())
        data = archive_bytes({"hidden-name.txt": b"PRIVATE SENTINEL"})
        corrupt = data.replace(b"SENTINEL", b"CORRUPT!")
        renamed = data.replace(b"hidden-name.txt", b"hidden\x00name.txt")
        self.assertNotEqual(corrupt, data)
        self.assertNotEqual(renamed, data)
        check = ref.check_index

        def changed(*args):
            check(*args)
            carrier.write_bytes(b"changed")

        for case, content, expected, count, env in (
            ("other", self.archive, data, 1, {}),
            ("corrupt", corrupt, corrupt, 1, {}),
            ("truncated-name", renamed, renamed, 1, {}),
            ("count", data, data, 2, {}),
            ("actions", data, data, 1, {"GITHUB_ACTIONS": "true"}),
            ("ci", data, data, 1, {"CI": "true"}),
            ("changed", data, data, 1, {}),
        ):
            carrier.write_bytes(content)
            out = self.base / f"{case}.json"
            original = dict(
                ref.ORIGINAL, size_bytes=len(expected), sha256=digest(expected), member_count=count
            )
            inspect = changed if case == "changed" else check
            with (
                self.subTest(case=case),
                patch.dict(os.environ, env, clear=True),
                patch.object(ref, "ROOT", self.root),
                patch.object(ref, "ORIGINAL", original),
                patch.object(ref, "require_checkout") as checkout,
                patch.object(ref, "check_index", side_effect=inspect),
            ):
                self.assertEqual(ref.main(self.private_args(carrier, out, original=True)), 1)
                self.assertEqual(checkout.call_count, 0 if env else 1)
                record = json.loads(out.read_bytes())
                self.assertEqual(record["status"], "failed")
                self.assertFalse(record["private_archive_verified"])
                self.assertNotIn("release_id", record)
                self.assertNotIn("members", record)
                for excluded in (carrier.name, str(self.base), "hidden-name", "SENTINEL"):
                    self.assertNotIn(excluded, out.read_text())
                self.assertFalse(self.work.exists())

    def test_private_readback_in_place_is_offline_bounded_and_cannot_grant_rights(self):
        self.network()
        carrier = self.base / "owner-location.zip"
        carrier.write_bytes(self.archive)
        out = self.base / "readback.json"
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(ref, "ROOT", self.root),
            patch.object(ref, "require_checkout") as checked,
        ):
            self.assertEqual(ref.main(self.private_args(carrier, out)), 0)
        self.assertEqual(checked.call_count, 2)
        record = json.loads(out.read_bytes())
        self.assertEqual(record["status"], "private_readback_verified")
        self.assertTrue(record["private_archive_verified"])
        self.assertRegex(record["checked_at_utc"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertEqual(record["archive_sha256"], digest(self.archive))
        self.assertEqual(record["archive_size_bytes"], len(self.archive))
        self.assertEqual(record["unique_members_crc_verified"], len(self.contents))
        self.assertEqual(record["manifest_sha256"], digest(self.raw))
        self.assertEqual(record["review_decision"], "rights_hold")
        self.assertEqual(record["transfer_credit"], 0)
        self.assertFalse(record["publication"] or record["scientific_admission"])
        self.assertEqual(
            record["members"],
            [dict(name=n, size_bytes=size, sha256=sha) for n, (size, sha) in ref.MEMBERS.items()],
        )
        for excluded in (carrier.name, str(self.base), "sample-private", "SENTINEL", "GENE1"):
            self.assertNotIn(excluded, out.read_text())
        self.assertEqual(carrier.read_bytes(), self.archive)
        self.assertFalse(self.work.exists())
        for call in (self.run, self.download, self.strict, self.api_factory, self.commit):
            call.assert_not_called()

    def test_private_readback_rejects_repacked_or_misplaced_zip_ci_and_checkout_drift(self):
        carrier = self.base / "private.zip"
        linked = self.base / "link.zip"
        linked.symlink_to(carrier)
        inside = self.root / "tracked.zip"
        inside.write_bytes(self.archive)
        altered = dict(self.contents)
        altered["sample-private.txt"] = b"X" * len(altered["sample-private.txt"])
        repacked = archive_bytes(altered)
        self.assertEqual(len(repacked), len(self.archive))
        for case, path, data, env, checks in (
            ("repacked", carrier, repacked, {}, 1),
            ("linked", linked, self.archive, {}, 1),
            ("inside", inside, self.archive, {}, 1),
            ("actions", carrier, self.archive, {"GITHUB_ACTIONS": "true"}, 0),
            ("ci", carrier, self.archive, {"CI": "true"}, 0),
            ("checkout-drift", carrier, self.archive, {}, 2),
        ):
            carrier.write_bytes(data)
            out = self.base / f"{case}.json"
            with (
                self.subTest(case=case),
                patch.dict(os.environ, env, clear=True),
                patch.object(ref, "ROOT", self.root),
                patch.object(
                    ref, "require_checkout", side_effect=[None, ValueError("PRIVATE")]
                ) as guard,
                patch.object(ref, "receive_carrier") as receiver,
            ):
                self.assertEqual(ref.main(self.private_args(path, out)), 1)
                receiver.assert_not_called()
                self.assertEqual(guard.call_count, checks)
                record = json.loads(out.read_bytes())
                self.assertFalse(record["private_archive_verified"])
                self.assertEqual(record["status"], "failed")
                self.assertNotIn("members", record)
                self.assertNotIn("PRIVATE", out.read_text())
                self.assertNotIn(str(self.base), out.read_text())
                self.assertEqual(carrier.read_bytes(), data)
                self.assertFalse(self.work.exists())

    def test_readback_preserves_a_missing_input_path_and_rechecks_original_bytes(self):
        carrier = self.base / "retained.zip"
        out = self.base / "proof.json"
        self.assertEqual(ref.main(self.private_args(carrier, carrier)), 1)
        self.assertFalse(carrier.exists())
        carrier.write_bytes(self.archive)
        qualify = ref.qualify

        def changed(*args):
            result = qualify(*args)
            carrier.write_bytes(b"changed")
            return result

        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(ref, "ROOT", self.root),
            patch.object(ref, "require_checkout"),
            patch.object(ref, "qualify", side_effect=changed),
        ):
            self.assertEqual(ref.main(self.private_args(carrier, out)), 1)
        self.assertFalse(json.loads(out.read_bytes())["private_archive_verified"])
        self.assertFalse(self.work.exists())
        self.assertEqual(carrier.read_bytes(), b"changed")

    def test_only_two_exact_members_leave_carrier(self):
        archive = self.base / "carrier.zip"
        archive.write_bytes(self.archive)
        selected = self.base / "selected"
        payloads, checks = ref.qualify(archive, selected, self.manifest)
        self.assertEqual({path.name for path in selected.iterdir()}, set(ref.MEMBERS))
        self.assertEqual(len(payloads), 2)
        self.assertEqual(checks["denominator_rows"], 3)
        self.assertEqual(checks["gene_pair_rows"], 2)
        self.assertEqual(len(checks["source_resources"]), 4)
        self.assertIs(checks["whole_archive_publication"], False)
        for payload in payloads:
            self.assertNotIn(b"PRIVATE CARRIER SENTINEL", payload.content.read_bytes())

    def test_archive_identity_bounds_support_and_unsafe_names_fail(self):
        mutations = (
            "wrong_digest",
            "wrong_size",
            "member_count",
            "expanded_limit",
            "member_limit",
            "support_limit",
            "native_notices",
            "resource_schema",
            "resource_identity",
            "unsafe_member",
            "selected_hash",
        )
        for case in mutations:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                contents = dict(self.contents)
                source = dict(self.source)
                if case == "native_notices":
                    contents["annotation-source-notices.tsv"] = b"wrong\n"
                if case == "resource_schema":
                    contents["reference-objects.tsv"] = b"EHID\tTitle\nEH1\tHM450.address\n"
                if case == "resource_identity":
                    contents["reference-objects.tsv"] = contents["reference-objects.tsv"].replace(
                        b"HM450.address", b"unknown"
                    )
                if case == "unsafe_member":
                    contents["../escape.txt"] = b"outside"
                if case == "selected_hash":
                    contents[ref.GENE_PAIRS] = contents[ref.GENE_PAIRS].replace(b"GENE1", b"OTHER")
                blob = archive_bytes(contents)
                source.update(size_bytes=len(blob), sha256=digest(blob), member_count=len(contents))
                if case == "wrong_digest":
                    source["sha256"] = "0" * 64
                if case == "wrong_size":
                    source["size_bytes"] += 1
                if case == "member_count":
                    source["member_count"] += 1
                path = root / "carrier.zip"
                path.write_bytes(blob)
                with ExitStack() as context:
                    context.enter_context(patch.object(ref, "SOURCE", source))
                    if case == "expanded_limit":
                        context.enter_context(patch.object(ref, "MAX_UNPACKED", 1))
                    if case == "member_limit":
                        context.enter_context(patch.object(ref, "MAX_MEMBER", 1))
                    if case == "support_limit":
                        context.enter_context(patch.object(ref, "SUPPORT_LIMIT", 1))
                    with self.assertRaises(ref.pub.ReleaseError):
                        ref.qualify(path, root / "selected", self.manifest)
                self.assertFalse((root.parent / "escape.txt").exists())

    def test_reference_fields_reject_participant_columns_order_duplicates_and_counts(self):
        cases = (
            (ref.DENOMINATOR, b"cg00000002\ncg00000001\ncg00000003\n"),
            (ref.DENOMINATOR, b"cg00000001\ncg00000001\ncg00000003\n"),
            (ref.DENOMINATOR, b"participant\ncg00000002\ncg00000003\n"),
            (ref.DENOMINATOR, b"cg00000001\n"),
            (ref.DENOMINATOR, self.contents[ref.DENOMINATOR] + b"cg00000004\n"),
            (
                ref.GENE_PAIRS,
                self.contents[ref.GENE_PAIRS].replace(b"\tgroup\n", b"\tparticipant\n"),
            ),
            (ref.GENE_PAIRS, self.contents[ref.GENE_PAIRS].replace(b"cg00000002", b"cg99999999")),
            (ref.GENE_PAIRS, self.contents[ref.GENE_PAIRS].replace(b"\t2\t", b"\tpatient-2\t")),
            (ref.GENE_PAIRS, self.contents[ref.GENE_PAIRS].splitlines(keepends=True)[0]),
            (
                ref.GENE_PAIRS,
                self.contents[ref.GENE_PAIRS] + b"cg00000003\t3\tG3\t\tBody\n",
            ),
        )
        for name, changed in cases:
            with (
                self.subTest(name=name, changed=changed),
                tempfile.TemporaryDirectory() as directory,
            ):
                root = Path(directory)
                for member in ref.MEMBERS:
                    (root / member).write_bytes(
                        changed if member == name else self.contents[member]
                    )
                with self.assertRaises(ref.pub.ReleaseError):
                    ref.validate_fields(root)

    def test_dry_qualification_has_no_authentication_and_cleans_carrier(self):
        self.network()
        receipt = {}
        ref.preserve(self.root, self.work, REVISION, False, receipt)
        self.assertEqual(receipt["status"], "dry_run_verified")
        self.assertFalse(receipt["public_review_checks_passed"])
        self.assertEqual(receipt["public_payload_count"], 6)
        self.assertFalse(self.work.exists())
        self.api_factory.assert_called_once_with(token=False)
        self.commit.assert_not_called()
        self.strict.assert_not_called()
        self.assertEqual(self.guard.call_count, 2)
        self.assertNotIn("sample-private.txt", json.dumps(receipt))
        self.assertNotIn("PRIVATE CARRIER SENTINEL", json.dumps(receipt))

    def test_held_upload_stops_before_hub_download_or_strict_wait(self):
        self.network()
        with self.assertRaisesRegex(ref.pub.ReleaseError, "remain held"):
            ref.preserve(self.root, self.work, REVISION, True, {})
        self.api_factory.assert_not_called()
        self.download.assert_not_called()
        self.commit.assert_not_called()
        self.strict.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_accepted_synthetic_release_uses_existing_publisher_with_six_exact_payloads(self):
        self.accept_synthetic_review()
        self.network()
        captured = {}

        def commit(api, repo, release_id, parent, additions, all_payloads, receipt):
            self.assertIs(api, self.api)
            self.assertEqual(
                (repo, release_id, parent), (ref.pub.HUB_REPOSITORY, ref.RELEASE_ID, PARENT)
            )
            self.assertEqual(additions, all_payloads)
            captured.update(
                {
                    payload.path_in_repo: payload.content.read_bytes()
                    if isinstance(payload.content, Path)
                    else payload.content
                    for payload in additions
                }
            )
            receipt["status"] = "published_verified"

        self.commit.side_effect = commit
        receipt = {}
        ref.preserve(self.root, self.work, REVISION, True, receipt)
        self.assertEqual(receipt["status"], "published_verified")
        self.assertEqual(len(captured), 6)
        self.assertEqual(captured[f"{ref.PREFIX}/{ref.GENE_PAIRS}"], self.contents[ref.GENE_PAIRS])
        self.assertEqual(captured[ref.REVIEW_DESTINATION], self.review_raw)
        self.assertFalse(any(path.endswith(".zip") for path in captured))
        self.assertFalse(any(b"PRIVATE CARRIER SENTINEL" in data for data in captured.values()))
        self.strict.assert_called_once_with(REVISION)
        self.assertEqual(self.api_factory.call_count, 2)
        self.assertFalse(self.work.exists())

    def test_failures_never_publish_and_clean_only_created_work(self):
        self.accept_synthetic_review()
        self.network()
        self.strict.side_effect = ref.pub.ReleaseError("strict failure")
        with self.assertRaises(ref.pub.ReleaseError):
            ref.preserve(self.root, self.work, REVISION, True, {})
        self.api_factory.assert_not_called()
        self.strict.side_effect = None
        self.download.side_effect = ref.pub.ReleaseError("expired artifact")
        with self.assertRaises(ref.pub.ReleaseError):
            ref.preserve(self.root, self.work, REVISION, True, {})
        self.assertFalse(self.work.exists())
        self.commit.assert_not_called()
        self.work.mkdir()
        sentinel = self.work / "preserve-existing.txt"
        sentinel.write_bytes(b"existing owner content")
        with self.assertRaises(ref.pub.ReleaseError):
            ref.preserve(self.root, self.work, REVISION, True, {})
        self.assertEqual(sentinel.read_bytes(), b"existing owner content")

    def test_source_drift_after_qualification_prevents_commit_and_cleans_files(self):
        self.accept_synthetic_review()
        self.network()
        self.guard.side_effect = [None, ref.pub.ReleaseError("source changed")]
        with self.assertRaises(ref.pub.ReleaseError):
            ref.preserve(self.root, self.work, REVISION, True, {})
        self.commit.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_existing_remote_release_is_verified_without_expired_source_download(self):
        self.accept_synthetic_review()
        self.network(occupied=True)
        prior = ref.pub.bytes_payload(f"releases/{ref.RELEASE_ID}/provenance.json", b"prior")
        with (
            patch.object(ref.pub, "verify_remote", return_value=[]) as verify,
            patch.object(ref.pipeline, "existing_provenance", return_value=prior) as provenance,
        ):
            receipt = {}
            ref.preserve(self.root, self.work, REVISION, True, receipt)
        self.assertEqual(receipt["status"], "already_published_verified")
        self.assertEqual(receipt["hub_verified_revision"], PARENT)
        self.assertEqual(verify.call_count, 2)
        provenance.assert_called_once()
        self.run.assert_not_called()
        self.download.assert_not_called()
        self.commit.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_partial_or_conflicting_remote_release_cannot_fall_back_to_replacement(self):
        self.accept_synthetic_review()
        self.network(occupied=True)
        with (
            patch.object(
                ref.pub, "verify_remote", side_effect=ref.pub.ReleaseError("missing member")
            ),
            self.assertRaises(ref.pub.ReleaseError),
        ):
            ref.preserve(self.root, self.work, REVISION, True, {})
        self.download.assert_not_called()
        self.commit.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_external_work_and_receipt_paths_protect_sources_and_owner_files(self):
        self.network()
        for work in (self.root / "work", self.base / "alias"):
            if work.name == "alias":
                work.symlink_to(self.root, target_is_directory=True)
            with self.subTest(work=work), self.assertRaises(ref.pub.ReleaseError):
                ref.preserve(self.root, work, REVISION, False, {})
        receipt = self.base / "existing.json"
        receipt.write_bytes(b"owner")
        for destination in (
            receipt,
            self.root / ref.MANIFEST_PATH,
            self.work / "receipt.json",
            self.root / ".." / "checkout" / "receipt.json",
        ):
            with (
                patch.object(ref, "ROOT", self.root),
                self.subTest(destination=destination),
                self.assertRaises(ref.pub.ReleaseError),
            ):
                ref.main(
                    [
                        "--source-revision",
                        REVISION,
                        "--work",
                        str(self.work),
                        "--receipt",
                        str(destination),
                    ]
                )
        self.assertEqual(receipt.read_bytes(), b"owner")
        self.assertEqual((self.root / ref.MANIFEST_PATH).read_bytes(), self.raw)
        self.api_factory.assert_not_called()

    def test_cli_emits_bounded_failure_and_success_receipts(self):
        for failure in (False, True):
            receipt = self.base / f"receipt-{failure}.json"

            def preserve(root, work, revision, upload, record, failure=failure):
                self.assertEqual(
                    (root, work, revision, upload), (self.root, self.work, REVISION, False)
                )
                if failure:
                    raise ref.pub.ReleaseError("PRIVATE ERROR CONTENT SHOULD NOT BE EXPOSED")
                record["status"] = "dry_run_verified"

            with (
                patch.object(ref, "ROOT", self.root),
                patch.object(ref, "preserve", side_effect=preserve),
            ):
                code = ref.main(
                    [
                        "--source-revision",
                        REVISION,
                        "--work",
                        str(self.work),
                        "--receipt",
                        str(receipt),
                    ]
                )
            self.assertEqual(code, int(failure))
            record = json.loads(receipt.read_text())
            self.assertFalse(record["scientific_admission"])
            self.assertFalse(record["whole_archive_publication"])
            self.assertNotIn("PRIVATE ERROR", receipt.read_text())
            if failure:
                self.assertEqual(record["failure_type"], "ReleaseError")

    def test_receipt_created_during_work_is_preserved(self):
        destination = self.base / "receipt.json"

        def competing_writer(*args):
            destination.write_bytes(b"owner receipt")

        with (
            patch.object(ref, "ROOT", self.root),
            patch.object(ref, "preserve", side_effect=competing_writer),
        ):
            code = ref.main(
                [
                    "--source-revision",
                    REVISION,
                    "--work",
                    str(self.work),
                    "--receipt",
                    str(destination),
                ]
            )
        self.assertEqual(code, 1)
        self.assertEqual(destination.read_bytes(), b"owner receipt")

    def test_receipt_parent_symlink_introduced_during_work_is_rejected(self):
        outside = self.base / "owner"
        outside.mkdir()
        parent = self.base / "receipts"
        destination = parent / "nested" / "result.json"

        def swap_parent(*args):
            parent.symlink_to(outside, target_is_directory=True)

        with (
            patch.object(ref, "ROOT", self.root),
            patch.object(ref, "preserve", side_effect=swap_parent),
        ):
            code = ref.main(
                [
                    "--source-revision",
                    REVISION,
                    "--work",
                    str(self.work),
                    "--receipt",
                    str(destination),
                ]
            )
        self.assertEqual(code, 1)
        self.assertFalse((outside / "nested").exists())
        self.assertTrue(parent.is_symlink())

    def test_exclusive_receipt_open_preserves_file_created_after_final_check(self):
        destination = self.base / "receipt.json"
        original_open = Path.open

        def appear(path, mode="r", *args, **kwargs):
            if path == destination and mode == "x":
                with original_open(path, "wb") as stream:
                    stream.write(b"competing writer")
            return original_open(path, mode, *args, **kwargs)

        with (
            patch.object(ref, "ROOT", self.root),
            patch.object(ref, "preserve"),
            patch.object(Path, "open", appear),
        ):
            code = ref.main(
                [
                    "--source-revision",
                    REVISION,
                    "--work",
                    str(self.work),
                    "--receipt",
                    str(destination),
                ]
            )
        self.assertEqual(code, 1)
        self.assertEqual(destination.read_bytes(), b"competing writer")


class RealContractAndSourceTests(unittest.TestCase):
    def test_original_carrier_matches_the_frozen_historical_identity(self):
        directory = ROOT / "research/qualification/native-carrier-replay-2026-12-27"
        record = json.loads((directory / "qualification.json").read_bytes())["original_identity"]
        self.assertEqual(
            record,
            {
                "artifact_id": ref.ORIGINAL["artifact_id"],
                "run_id": ref.ORIGINAL["run_id"],
                "source_revision": ref.ORIGINAL["source_revision"],
                "actual_bytes": ref.ORIGINAL["size_bytes"],
                "actual_sha256": ref.ORIGINAL["sha256"],
                "safe_members": ref.ORIGINAL["member_count"],
            },
        )

    def test_real_notice_manifest_and_source_specific_hold(self):
        manifest, review = ref.read_contract(
            (ROOT / ref.MANIFEST_PATH).read_bytes(),
            (ROOT / ref.REVIEW_PATH).read_bytes(),
            (ROOT / ref.NOTICE_PATH).read_bytes(),
        )
        self.assertEqual(sum(obj["size_bytes"] for obj in manifest["objects"][:2]), 16896512)
        self.assertEqual(review["decision"], "rights_hold")
        self.assertFalse(review["checks"]["resource_redistribution"])
        self.assertFalse(review["checks"]["notices_complete"])
        with self.assertRaises(ref.pub.ReleaseError):
            ref.require_approval(review)

    def test_hosted_checkout_guards_and_current_main_gate(self):
        environment = {
            "GITHUB_ACTIONS": "true",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_OS": "Linux",
            "GITHUB_REPOSITORY": ref.gate.REPOSITORY,
            "GITHUB_REPOSITORY_ID": str(ref.gate.REPOSITORY_ID),
        }
        with (
            patch.dict(os.environ, environment, clear=True),
            patch.object(ref.subprocess, "check_output", return_value=REVISION + "\n") as head,
            patch.object(ref.subprocess, "run") as git,
            patch.object(ref.gate, "require_context") as context,
            patch.object(ref.gate, "require_current_source") as current,
        ):
            ref.require_source(ROOT, REVISION, False)
            context.assert_not_called()
            current.assert_not_called()
            ref.require_source(ROOT, REVISION, True)
            context.assert_called_once_with(REVISION)
            current.assert_called_once()
            self.assertEqual(git.call_count, 4)
            with self.assertRaises(ref.pub.ReleaseError):
                ref.require_source(ROOT.parent, REVISION, False)
            with patch.object(ref.pub, "__file__", str(ROOT.parent / "publisher.py")):
                with self.assertRaises(ref.pub.ReleaseError):
                    ref.require_source(ROOT, REVISION, False)
            with patch.dict(os.environ, {"RUNNER_ENVIRONMENT": "self-hosted"}):
                with self.assertRaises(ref.pub.ReleaseError):
                    ref.require_source(ROOT, REVISION, False)
            head.return_value = "c" * 40
            with self.assertRaises(ref.pub.ReleaseError):
                ref.require_source(ROOT, REVISION, False)
            head.return_value = REVISION
            git.side_effect = subprocess.CalledProcessError(1, ["git"])
            with self.assertRaises(subprocess.CalledProcessError):
                ref.require_source(ROOT, REVISION, False)


if __name__ == "__main__":
    unittest.main()
