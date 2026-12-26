"""Negative and replay checks for the fixed VenomSeq expression Silver release boundary."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import expression_silver_release as release  # noqa: E402


class TestTrustedExpressionInput(unittest.TestCase):
    def test_exact_dispatch_checkout_and_explicit_target(self) -> None:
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
                        "SILVER_TARGET": "hosted-expression-silver",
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
                    ("SILVER_TARGET", "hosted-silver"),
                ):
                    with (
                        patch.dict(os.environ, {key: value}),
                        self.assertRaisesRegex(ValueError, "target"),
                    ):
                        release.require_source("a" * 40, True)

    def test_real_release_requires_reviewed_normalization_pin(self) -> None:
        source = release.PROFILE.read_bytes()
        self.assertEqual(hashlib.sha256(source).hexdigest(), release.PROFILE_SHA)
        profile = json.loads(source)
        self.assertEqual(profile["derivation_sha256"], release.derivation())
        self.assertEqual(profile["source_sha256"], release.SOURCE_SHA)
        self.assertEqual(profile["gsm_sha256"], release.GSM_SHA)
        self.assertEqual(set(profile["files"]), {*release.TABLES, "NOTICE.md"})
        notice = release.NOTICE.read_bytes()
        self.assertEqual(
            profile["files"]["NOTICE.md"],
            {"sha256": hashlib.sha256(notice).hexdigest(), "size_bytes": len(notice)},
        )
        self.assertEqual(profile["output_counts"]["samples"], 192)
        self.assertEqual(profile["output_counts"]["features"], 25132)
        self.assertEqual(profile["output_counts"]["rows"], 4825344)
        self.assertEqual(profile["output_counts"]["nonzero_rows"], 2273982)
        self.assertEqual(profile["output_counts"]["sum_raw_count"], 235049101)
        self.assertEqual(profile["output_counts"]["mapped_hgnc_pinned"], 5)
        self.assertEqual(profile["output_counts"]["ercc_spike_ins"], 92)
        self.assertEqual(profile["query"]["joined_rows"], 4825344)
        self.assertLess(sum(f["size_bytes"] for f in profile["files"].values()), release.LIMIT)
        self.assertFalse(profile["participant_measurements"])
        self.assertFalse(profile["scientific_admission"])

    def test_derivation_checks_all_reviewed_files(self) -> None:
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

    def test_producer_uses_only_checked_in_module(self) -> None:
        mod = Mock(__file__=str(release.ROOT / "scripts/expression_silver.py"))
        with (
            patch.dict(sys.modules, {"expression_silver": mod}),
            patch.object(sys, "path", list(sys.path)),
        ):
            release.generate(Path("/tmp/work"))
            mod.generate.assert_called_once_with(Path("/tmp/work"), root=release.ROOT)
            release.receive_public([], "b" * 40, Path("/tmp/out"))
            mod.receive_public.assert_called_once_with(
                [], "b" * 40, Path("/tmp/out"), root=release.ROOT
            )
            mod.__file__ = "/unrelated/expression_silver.py"
            with self.assertRaisesRegex(ValueError, "expression producer"):
                release.producer()


class TestExpressionSilverRelease(unittest.TestCase):
    def setUp(self) -> None:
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
            "joined_rows": 8,
            "nonzero_rows": 6,
            "sum_raw_count": 28,
            "samples": 2,
            "features": 4,
            "mapped_hgnc_pinned": 2,
            "ercc_spike_in": 1,
            "held_no_pinned_entrez_map": 1,
            "result_sha256": "d" * 64,
        }
        self.stats = {
            "samples": 2,
            "features": 4,
            "rows": 8,
            "nonzero_rows": 6,
            "sum_raw_count": 28,
            "negative_counts": 0,
            "ercc_spike_ins": 1,
            "mapped_hgnc_pinned": 2,
            "held_no_pinned_entrez_map": 1,
            "matched_exact": 1,
            "matched_zero_padded": 1,
            "treatment_labels": 2,
        }
        self.raws = {f: f.encode() for f in (*release.TABLES, "NOTICE.md")}
        self.files = {
            f: {"size_bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()}
            for f, v in self.raws.items()
        }
        self.profile = {
            "schema_version": 1,
            "source": {"hub_repository": release.pub.HUB_REPOSITORY},
            "files": self.files,
            "source_sha256": release.SOURCE_SHA,
            "gsm_sha256": release.GSM_SHA,
            "scope": "GSE126575",
            "dataset_id": "gse126575_venomseq",
            "profile": "expression_source_counts_v1",
            "count_unit": "raw_read_counts",
            "participant_measurements": False,
            "scientific_admission": False,
            "derivation_sha256": {"test.py": "e" * 64},
            "query": self.query,
            "output_counts": self.stats,
        }
        self.path = self.root / "expression-normalization.json"
        self.path.write_text(json.dumps(self.profile))
        self.notice_path = self.root / "expression-NOTICE.md"
        self.notice_path.write_bytes(self.raws["NOTICE.md"])
        self.pin = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.mock("PROFILE_SHA", self.pin)
        self.mock("PROFILE", self.path)
        self.mock("NOTICE", self.notice_path)
        self.mock("require_source", Mock())
        self.identities = self.mock("derivation", Mock(return_value={"test.py": "e" * 64}))
        self.generate_mock = self.mock("generate", Mock(side_effect=self.build))
        self.receive_mock = self.mock("receive_public", Mock(return_value=self.query))
        self.publish = self.enterContext(
            patch.object(release.pub, "publish", side_effect=self.publish_success)
        )
        self.read = self.enterContext(
            patch.object(release.pub, "verify_remote", return_value=[{}] * 7)
        )
        self.wait = self.enterContext(
            patch.object(release.gate, "wait_for_strict", return_value={"status": "passed"})
        )

        def hf_api(**kwargs: object) -> Mock:
            return self.reader if kwargs.get("token") is False else self.writer

        self.enterContext(patch.object(release, "HfApi", side_effect=hf_api))

    def mock(self, k: str, v: object) -> Mock:
        return cast(Mock, self.enterContext(patch.object(release, k, v)))

    def build(self, work: Path) -> dict[str, object]:
        work.mkdir()
        for name in release.TABLES:
            (work / name).write_bytes(self.raws[name])
        return {
            "stats": self.stats,
            "query": self.query,
            "files": {k: self.files[k] for k in release.TABLES},
        }

    def publish_success(
        self,
        api: object,
        manifest: object,
        objects: list[object],
        receipt: dict[str, object],
        *,
        no_overwrite: bool,
    ) -> None:
        self.assertTrue(no_overwrite)
        self.assertIs(api, self.writer)
        self.assertEqual(len(objects), 7)
        receipt.update(status="published_verified", hub_commit="c" * 40)

    def invoke(self, upload: bool = False) -> int:
        args = [
            "--source-revision",
            self.rev,
            "--work",
            str(self.root / ("upload" if upload else "dry")),
            "--receipt",
            str(self.upload if upload else self.dry),
        ]
        return release.main(args + (["--upload", "--dry-receipt", str(self.dry)] if upload else []))

    def test_producer_identity_and_released_counts_are_bound(self) -> None:
        self.identities.return_value = {"test.py": "c" * 64}
        with self.assertRaisesRegex(ValueError, "release profile"):
            release.bundle(self.work, self.rev)
        self.assertFalse(self.work.exists())
        self.identities.return_value = {"test.py": "e" * 64}
        self.query["result_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "technical join"):
            release.bundle(self.work, self.rev)
        self.query["result_sha256"] = "d" * 64
        self.stats["samples"] = 99
        with self.assertRaisesRegex(ValueError, "technical join"):
            release.bundle(self.root / "counts", self.rev)
        self.assertFalse(self.publish.called)

    def test_dry_then_guarded_write(self) -> None:
        self.assertEqual(self.invoke(), 0)
        self.assertFalse(self.publish.called)
        self.assertFalse(self.wait.called)
        self.assertEqual(self.invoke(True), 0)
        self.wait.assert_called_once_with(self.rev)
        self.publish.assert_called_once()
        data = json.loads(self.upload.read_bytes())
        self.assertEqual(data["status"], "published_verified")
        self.assertEqual(len(data["objects"]), 7)
        self.assertEqual(data["release_id"], "silver-expr-gse126575-" + self.pin[:26])
        self.assertTrue(
            data["objects"][0]["path_in_repo"].startswith(
                f"silver/expression/gse126575_venomseq/{self.pin}/"
            )
        )
        self.assertEqual(self.invoke(True), 1)
        self.publish.assert_called_once()

    def test_dry_required_and_identical(self) -> None:
        self.assertEqual(self.invoke(True), 1)
        self.upload.unlink()
        self.assertEqual(self.invoke(), 0)
        d = json.loads(self.dry.read_bytes())
        d["objects"][0]["sha256"] = "1" * 64
        self.dry.write_text(json.dumps(d))
        self.assertEqual(self.invoke(True), 1)
        self.assertFalse(self.publish.called)

    def reject_dry(self, name: str, data: bytes) -> None:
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

    def test_dry_requires_exact_typed_receipt(self) -> None:
        self.assertEqual(self.invoke(), 0)
        raw = self.dry.read_bytes()
        dry = json.loads(raw)

        def updated(**changes: object) -> bytes:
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

    def test_partial_occupied_family_fails_closed(self) -> None:
        self.reader.get_paths_info.return_value = [object()] * 3
        self.assertEqual(self.invoke(), 1)
        self.assertFalse(self.publish.called)

    def test_occupied_requires_complete_immutable_verification(self) -> None:
        self.reader.get_paths_info.return_value = [object()] * 7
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
        self.assertEqual(self.receive_mock.call_count, 2)

    def test_bundle_rejects_bad_schema_or_hub_repository(self) -> None:
        for label, bad_profile in (
            ("schema-2", {**self.profile, "schema_version": 2}),
            ("schema-bool", {**self.profile, "schema_version": True}),
            ("source-missing", {k: v for k, v in self.profile.items() if k != "source"}),
            ("source-repo", {**self.profile, "source": {"hub_repository": "other/repo"}}),
        ):
            with self.subTest(case=label):
                raw = json.dumps(bad_profile).encode()
                self.path.write_bytes(raw)
                with (
                    patch.object(release, "PROFILE_SHA", hashlib.sha256(raw).hexdigest()),
                    self.assertRaisesRegex(ValueError, "release profile"),
                ):
                    release.bundle(self.root / label, self.rev)
                self.assertFalse((self.root / label).exists())

    def test_occupied_dry_rejects_tampered_fields(self) -> None:
        self.reader.get_paths_info.return_value = [object()] * 7
        _, files, _ = release.bundle(self.root / "seed", self.rev)
        with patch.object(release.pipeline, "remote_bytes", return_value=files[-1].content):
            self.assertEqual(self.invoke(), 0)
            raw = self.dry.read_bytes()
            dry = json.loads(raw)

            def updated(**changes: object) -> bytes:
                return (json.dumps({**dry, **changes}, indent=2, sort_keys=True) + "\n").encode()

            for name, changes in (
                ("remote-objects", {"remote_objects": [{"tampered": True}]}),
                (
                    "remote-qualification",
                    {
                        "remote_qualification": {
                            **dry["remote_qualification"],
                            "scientific_admission": True,
                        }
                    },
                ),
                ("hub-verified-revision", {"hub_verified_revision": "f" * 40}),
                ("status", {"status": "dry_run_verified"}),
            ):
                with self.subTest(case=name):
                    self.reject_dry(name, updated(**changes))

    def test_upload_without_dry_receipt_fails_closed(self) -> None:
        receipt = self.root / "no-dry-receipt.json"
        self.assertEqual(
            release.main(
                [
                    "--source-revision",
                    self.rev,
                    "--work",
                    str(self.root / "no-dry-work"),
                    "--receipt",
                    str(receipt),
                    "--upload",
                ]
            ),
            1,
        )
        result = json.loads(receipt.read_bytes())
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failure_type"], "ReleaseError")
        self.assertFalse(self.wait.called)
        self.assertFalse(self.publish.called)

        dry_only = self.root / "dry-only-receipt.json"
        self.assertEqual(
            release.main(
                [
                    "--source-revision",
                    self.rev,
                    "--work",
                    str(self.root / "dry-only-work"),
                    "--receipt",
                    str(dry_only),
                    "--dry-receipt",
                    str(self.dry),
                ]
            ),
            1,
        )
        self.assertEqual(json.loads(dry_only.read_bytes())["status"], "failed")
        self.assertFalse(self.wait.called)
        self.assertFalse(self.publish.called)

    def test_new_main_replays_verified_original_provenance(self) -> None:
        prior = "e" * 40
        _, files, _ = release.bundle(self.work, prior)
        provenance = files[-1].content
        assert isinstance(provenance, bytes)
        self.reader.get_paths_info.return_value = [object()] * 7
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

    def test_unrelated_or_altered_prior_producer_fails(self) -> None:
        prior = "e" * 40
        _, files, _ = release.bundle(self.work, prior)
        provenance = files[-1].content
        assert isinstance(provenance, bytes)
        with (
            patch.object(release.pipeline, "remote_bytes", return_value=provenance),
            patch("subprocess.run", side_effect=ValueError("not an ancestor")),
            self.assertRaises(ValueError),
        ):
            release.replay(self.reader, self.hub, files, self.rev)
        with (
            patch.object(release.pipeline, "remote_bytes", return_value=provenance + b" "),
            patch.object(
                release,
                "producer_hash",
                return_value=json.loads(provenance)["publisher_sha256"],
            ),
            self.assertRaisesRegex(ValueError, "provenance"),
        ):
            release.replay(self.reader, self.hub, files, self.rev)
        with (
            patch(
                "subprocess.run",
                side_effect=[
                    SimpleNamespace(stdout=b""),
                    subprocess.CalledProcessError(1, ["git", "diff"]),
                ],
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            release.producer_hash(prior, self.rev)
        with patch("subprocess.run", return_value=SimpleNamespace(stdout=b"publisher")) as git:
            self.assertEqual(
                release.producer_hash(prior, self.rev), hashlib.sha256(b"publisher").hexdigest()
            )
            calls = [c.args[0] for c in git.call_args_list]
            self.assertIn("--is-ancestor", calls[0])
            self.assertIn(f"{release.QUALIFICATION}/expression-normalization.json", calls[1])
            self.assertIn(prior + ":tools/hf-release/publisher.py", calls[2])

    def test_failed_remote_qualification_fails_release(self) -> None:
        self.assertEqual(self.invoke(), 0)
        self.receive_mock.return_value = {**self.query, "joined_rows": 7}
        self.assertEqual(self.invoke(True), 1)
        receipt = json.loads(self.upload.read_bytes())
        self.assertEqual(receipt["status"], "failed")
        self.assertIn("hub_commit", receipt)

    def test_pin_notice_extra_changed_occupied_private_revision_dryfailure(self) -> None:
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
                    self.notice_path.write_bytes(b"!")

                def altered(work: Path, case: str = part) -> dict[str, object]:
                    result = self.build(work)
                    if case == "extra":
                        (work / "extra").touch()
                    if case == "changed":
                        (work / release.TABLES[0]).write_text("!")
                    if case == "dryfailure":
                        raise RuntimeError("private data")
                    return result

                self.generate_mock.side_effect = altered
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
                self.notice_path.write_bytes(self.raws["NOTICE.md"])
        self.assertFalse(self.publish.called)

    def test_strict_failure_prevents_write(self) -> None:
        self.assertEqual(self.invoke(), 0)
        self.wait.side_effect = release.gate.GateError("CI failed")
        self.assertEqual(self.invoke(True), 1)
        self.assertFalse(self.publish.called)


if __name__ == "__main__":
    unittest.main()
