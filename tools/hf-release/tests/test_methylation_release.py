"""Negative and replay checks for the fixed methylation publication boundary."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import methylation_release as release  # noqa:E402


class TestTrustedInput(unittest.TestCase):
    def test_exact_dispatch_checkout_and_explicit_target(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            for relative in release.REVIEWED:
                (temp / relative).parent.mkdir(parents=True, exist_ok=True)
                (temp / relative).touch()
            with (
                patch.object(release, "ROOT", temp),
                patch.object(release.silver, "require_source") as guard,
                patch.object(release.gate, "require_context") as context,
                patch("subprocess.run") as call,
                patch.dict(
                    os.environ,
                    {
                        "GITHUB_EVENT_NAME": "workflow_dispatch",
                        "METHYLATION_TARGET": "hosted-methylation",
                    },
                ),
            ):
                release.require_source("a" * 40, True)
                guard.assert_called_once_with(temp, "a" * 40, True)
                context.assert_called_once_with("a" * 40)
                self.assertIn("--error-unmatch", call.call_args.args[0])
                (temp / release.REVIEWED[-1]).unlink()
                with self.assertRaisesRegex(ValueError, "unavailable"):
                    release.require_source("a" * 40, True)
                for key, value in (
                    ("GITHUB_EVENT_NAME", "push"),
                    ("METHYLATION_TARGET", "hosted-silver"),
                ):
                    with (
                        patch.dict(os.environ, {key: value}),
                        self.assertRaisesRegex(ValueError, "target"),
                    ):
                        release.require_source("a" * 40, True)

    def test_real_release_requires_reviewed_normalization_pin(self):
        source = release.PROFILE.read_bytes()
        self.assertEqual(hashlib.sha256(source).hexdigest(), release.PROFILE_SHA)
        profile = json.loads(source)
        self.assertEqual(profile["derivation_sha256"], release.derivation())
        self.assertEqual(profile["source_sha256"], release.SOURCE_SHA)
        self.assertEqual(set(profile["files"]), {*release.TABLES, "NOTICE.md"})
        self.assertEqual(profile["output_counts"]["unpaired_columns"], 0)
        self.assertEqual(profile["output_counts"]["samples"], 17)
        self.assertEqual(profile["output_counts"]["probe_classes"]["other"], 0)
        self.assertEqual(profile["query"]["joined_rows"], profile["output_counts"]["probes"] * 17)
        self.assertLess(sum(f["size_bytes"] for f in profile["files"].values()), release.LIMIT)
        self.assertFalse(profile["participant_measurements"])
        self.assertFalse(profile["scientific_admission"])

    def test_derivation_checks_all_reviewed_files(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            for f in release.DERIVATION:
                self.assertIn(f, release.REVIEWED)
                (temp / f).parent.mkdir(parents=True, exist_ok=True)
                (temp / f).write_bytes(b"sample")
            with patch.object(release, "ROOT", temp):
                identities = release.derivation()
                self.assertEqual(set(identities), set(release.DERIVATION))
                self.assertEqual(set(identities.values()), {hashlib.sha256(b"sample").hexdigest()})
                (temp / release.DERIVATION[0]).write_bytes(b"changed")
                self.assertNotEqual(identities, release.derivation())

    def test_projection_uses_only_checked_in_modules(self):
        modules = {
            name: Mock(__file__=str(release.ROOT / release.QUALIFICATION / (name + ".py")))
            for name in ("public_projection", "inspect_tables", "matrix")
        }
        main = modules["public_projection"]
        main.ms = SimpleNamespace(__file__=str(release.ROOT / "scripts/methylation_silver.py"))
        with (
            patch.dict(sys.modules, modules),
            patch.object(sys, "path", list(sys.path)),
        ):
            release.generate("work")
            main.generate.assert_called_once_with("work")
            release.receive_public([], "b" * 40, "out")
            main.receive_public.assert_called_once_with([], "b" * 40, "out")
            modules["matrix"].__file__ = "/unrelated/matrix.py"
            with self.assertRaisesRegex(ValueError, "projection code"):
                release.projection()


class TestMethylationRelease(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.rev = "a" * 40
        self.hub = "b" * 40
        self.work = self.root / "work"
        self.dry = self.root / "dry.json"
        self.upload = self.root / "published.json"
        self.reader = Mock()
        self.reader.repo_info.return_value = SimpleNamespace(private=False, sha=self.hub)
        self.reader.get_paths_info.return_value = []
        self.writer = Mock()
        self.query = {
            "row_limit": 18,
            "technical_keys": 17,
            "joined_rows": 51,
            "result_sha256": "d" * 64,
        }
        self.stats = {
            "features": 51,
            "probes": 3,
            "samples": 17,
            "unpaired_columns": 0,
            "measurement_cells": 102,
        }
        self.raws = {f: f.encode() for f in (*release.TABLES, "NOTICE.md")}
        self.files = {
            f: {"size_bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()}
            for f, v in self.raws.items()
        }
        self.profile = {
            "files": self.files,
            "source_sha256": release.SOURCE_SHA,
            "scope": "GSE299394",
            "participant_measurements": False,
            "scientific_admission": False,
            "features": 51,
            "profile": "methylation_source_observations_v1",
            "derivation_sha256": {"test.py": "e" * 64},
            "query": self.query,
            "output_counts": self.stats,
        }
        self.path = self.root / "normalization.json"
        self.path.write_text(json.dumps(self.profile))
        (self.root / "NOTICE.md").write_bytes(self.raws["NOTICE.md"])
        self.pin = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.mock("PROFILE_SHA", self.pin)
        self.mock("PROFILE", self.path)
        self.mock("require_source", Mock())
        self.identities = self.mock("derivation", Mock(return_value={"test.py": "e" * 64}))
        self.mock("generate", Mock(side_effect=self.build))
        self.mock("receive_public", Mock(return_value=self.query))
        self.publish = self.enterContext(
            patch.object(release.pub, "publish", side_effect=self.publish_success)
        )
        self.read = self.enterContext(
            patch.object(release.pub, "verify_remote", return_value=[{}] * 8)
        )
        self.wait = self.enterContext(
            patch.object(release.gate, "wait_for_strict", return_value={"status": "passed"})
        )
        self.enterContext(
            patch.object(
                release,
                "HfApi",
                side_effect=lambda **k: self.reader if k.get("token") is False else self.writer,
            )
        )

    def mock(self, k, v):
        return self.enterContext(patch.object(release, k, v))

    def build(self, work):
        work.mkdir()
        for name in release.TABLES:
            (work / name).write_bytes(self.raws[name])
        return {
            "stats": self.stats,
            "query": self.query,
            "files": {k: self.files[k] for k in release.TABLES},
        }

    def publish_success(self, api, manifest, objects, receipt, *, no_overwrite):
        self.assertTrue(no_overwrite)
        self.assertIs(api, self.writer)
        self.assertEqual(len(objects), 8)
        receipt.update(status="published_verified", hub_commit="c" * 40)

    def invoke(self, upload=False):
        args = [
            "--source-revision",
            self.rev,
            "--work",
            str(self.root / ("upload" if upload else "dry")),
            "--receipt",
            str(self.upload if upload else self.dry),
        ]
        return release.main(args + (["--upload", "--dry-receipt", str(self.dry)] if upload else []))

    def test_producer_identity_and_released_counts_are_bound(self):
        self.identities.return_value = {"test.py": "c" * 64}
        with self.assertRaisesRegex(ValueError, "release profile"):
            release.bundle(self.work, self.rev)
        self.assertFalse(self.work.exists())
        self.identities.return_value = {"test.py": "e" * 64}
        self.query["result_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "technical join"):
            release.bundle(self.work, self.rev)
        self.query["result_sha256"] = "d" * 64
        self.stats["probes"] = 99
        with self.assertRaisesRegex(ValueError, "technical join"):
            release.bundle(self.root / "counts", self.rev)
        self.assertFalse(self.publish.called)

    def test_dry_then_guarded_write(self):
        self.assertEqual(self.invoke(), 0)
        self.assertFalse(self.publish.called)
        self.assertFalse(self.wait.called)
        self.assertEqual(self.invoke(True), 0)
        self.wait.assert_called_once_with(self.rev)
        self.publish.assert_called_once()
        self.assertEqual(json.loads(self.upload.read_bytes())["status"], "published_verified")
        self.assertEqual(len(json.loads(self.upload.read_bytes())["objects"]), 8)
        self.assertEqual(self.invoke(True), 1)
        self.publish.assert_called_once()

    def test_dry_required_and_identical(self):
        self.assertEqual(self.invoke(True), 1)
        self.upload.unlink()
        self.assertEqual(self.invoke(), 0)
        d = json.loads(self.dry.read_bytes())
        d["objects"][0]["sha256"] = "1" * 64
        self.dry.write_text(json.dumps(d))
        self.assertEqual(self.invoke(True), 1)
        self.assertFalse(self.publish.called)

    def reject_dry(self, name, data):
        self.wait.reset_mock()
        self.publish.reset_mock()
        self.dry.write_bytes(data)
        receipt = self.root / f"{name}.json"
        self.assertEqual(
            release.main(
                [
                    "--source-revision",
                    self.rev,
                    "--work",
                    str(self.root / name),
                    "--receipt",
                    str(receipt),
                    "--upload",
                    "--dry-receipt",
                    str(self.dry),
                ]
            ),
            1,
        )
        result = json.loads(receipt.read_bytes())
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("dry_receipt_sha256", result)
        self.assertFalse(self.wait.called)
        self.assertFalse(self.publish.called)

    def test_dry_requires_exact_typed_receipt_for_this_destination(self):
        self.assertEqual(self.invoke(), 0)
        raw = self.dry.read_bytes()
        dry = json.loads(raw)

        def updated(**changes):
            return (json.dumps({**dry, **changes}, indent=2, sort_keys=True) + "\n").encode()

        self.assertEqual(raw, updated())
        for name, data in {
            "duplicate": raw.replace(b"{", b'{"status":"failed",', 1),
            "numeric": updated(scientific_admission=0),
            "unknown": updated(extra=True),
            "wrong-status": updated(status="already_published_verified"),
            "real-number": updated(schema_version=1.0),
            "changed-parent": updated(hub_parent_commit="a" * 40),
        }.items():
            with self.subTest(case=name):
                self.reject_dry(name, data)

    def test_occupied_dry_requires_observed_remote_inventory_and_query(self):
        self.reader.get_paths_info.return_value = [object()] * 8
        _, files, _ = release.bundle(self.work, self.rev)
        with patch.object(release.pipeline, "remote_bytes", return_value=files[-1].content):
            self.assertEqual(self.invoke(), 0)
            dry = json.loads(self.dry.read_bytes())
            for name, key, altered in [
                ("inventory", "remote_objects", []),
                ("query", "remote_qualification", {}),
                ("receipt-revision", "hub_verified_revision", "f" * 40),
                ("empty-status", "status", "dry_run_verified"),
            ]:
                with self.subTest(case=name):
                    self.reject_dry(
                        name,
                        (
                            json.dumps({**dry, key: altered}, sort_keys=True, indent=2) + "\n"
                        ).encode(),
                    )

    def test_occupied_requires_complete_immutable_verification(self):
        self.reader.get_paths_info.return_value = [object()] * 8
        _, files, _ = release.bundle(self.work, self.rev)
        self.enterContext(
            patch.object(release.pipeline, "remote_bytes", return_value=files[-1].content)
        )
        self.read.side_effect = ValueError("simulated incomplete inventory")
        self.assertEqual(self.invoke(), 1)
        self.dry.unlink()
        (self.root / "dry").rename(self.root / "first-attempt")
        self.read.side_effect = None
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(self.invoke(True), 0)
        self.assertEqual(
            json.loads(self.upload.read_bytes())["status"], "already_published_verified"
        )
        self.assertFalse(self.publish.called)
        self.assertEqual(release.receive_public.call_count, 2)

    def test_new_main_replays_the_verified_original_provenance_without_writing(self):
        prior = "e" * 40
        _, files, _ = release.bundle(self.work, prior)
        provenance = files[-1].content
        self.reader.get_paths_info.return_value = [object()] * 8
        with (
            patch.object(release.pipeline, "remote_bytes", return_value=provenance),
            patch.object(
                release, "producer_hash", return_value=json.loads(provenance)["publisher_sha256"]
            ) as check,
        ):
            self.assertEqual(self.invoke(), 0)
            self.assertEqual(self.invoke(True), 0)
            check.assert_called_with(prior, self.rev)
        result = json.loads(self.upload.read_bytes())
        self.assertEqual(result["source_revision"], self.rev)
        self.assertEqual(result["producer_revision"], prior)
        self.assertEqual(result["objects"][-1]["sha256"], files[-1].sha256)
        self.assertFalse(self.publish.called)

    def test_unrelated_or_altered_prior_producer_fails(self):
        prior = "e" * 40
        _, files, _ = release.bundle(self.work, prior)
        with (
            patch.object(release.pipeline, "remote_bytes", return_value=files[-1].content),
            patch("subprocess.run", side_effect=ValueError("not an ancestor")),
            self.assertRaises(ValueError),
        ):
            release.replay(self.reader, self.hub, files, self.rev)
        with (
            patch.object(release.pipeline, "remote_bytes", return_value=files[-1].content + b" "),
            patch.object(
                release,
                "producer_hash",
                return_value=json.loads(files[-1].content)["publisher_sha256"],
            ),
            self.assertRaisesRegex(ValueError, "provenance"),
        ):
            release.replay(self.reader, self.hub, files, self.rev)
        with patch("subprocess.run", return_value=SimpleNamespace(stdout=b"publisher")) as git:
            self.assertEqual(
                release.producer_hash(prior, self.rev), hashlib.sha256(b"publisher").hexdigest()
            )
            calls = [c.args[0] for c in git.call_args_list]
            self.assertIn("--is-ancestor", calls[0])
            self.assertIn(f"{release.QUALIFICATION}/normalization.json", calls[1])
            self.assertIn(prior + ":tools/hf-release/publisher.py", calls[2])

    def test_failed_remote_qualification_is_never_receiving(self):
        self.assertEqual(self.invoke(), 0)
        release.receive_public.return_value = {**self.query, "joined_rows": 50}
        self.assertEqual(self.invoke(True), 1)
        receipt = json.loads(self.upload.read_bytes())
        self.assertEqual(receipt["status"], "failed")
        self.assertIn("hub_commit", receipt)

    def test_pin_notice_extra_changed_and_occupied(self):
        for part in [
            "profile",
            "notice",
            "extra",
            "changed",
            "occupied",
            "private",
            "revision",
            "dryfailure",
        ]:
            with self.subTest(part=part), tempfile.TemporaryDirectory() as scratch:
                self.dry = Path(scratch) / "r.json"
                target = Path(scratch) / "generation"
                self.reader.repo_info.return_value = SimpleNamespace(
                    private=part == "private",
                    sha="main" if part == "revision" else self.hub,
                )
                if part == "occupied":
                    target.mkdir()
                if part == "profile":
                    self.path.write_bytes(b"{}")
                if part == "notice":
                    (self.root / "NOTICE.md").write_bytes(b"!")

                def altered(work, case=part):
                    result = self.build(work)
                    if case == "extra":
                        (work / "extra").touch()
                    if case == "changed":
                        (work / release.TABLES[0]).write_text("!")
                    if case == "dryfailure":
                        raise RuntimeError("private data")
                    return result

                release.generate.side_effect = altered
                self.assertEqual(
                    release.main(
                        [
                            "--source-revision",
                            self.rev,
                            "--work",
                            str(target),
                            "--receipt",
                            str(self.dry),
                        ]
                    ),
                    1,
                )
                self.assertNotIn("private data", self.dry.read_text())
                self.path.write_text(json.dumps(self.profile))
                (self.root / "NOTICE.md").write_bytes(self.raws["NOTICE.md"])
        self.assertFalse(self.publish.called)

    def test_strict_failure_prevents_write(self):
        self.assertEqual(self.invoke(), 0)
        self.wait.side_effect = release.gate.GateError("CI failed")
        self.assertEqual(self.invoke(True), 1)
        self.assertFalse(self.publish.called)
