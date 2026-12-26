"""Negative and replay checks for the fixed CPIC diplotype Silver publication boundary."""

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
import cpic_silver_release as release  # noqa: E402


class TestTrustedInput(unittest.TestCase):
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
                        "SILVER_TARGET": "hosted-cpic-silver",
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
                    ("SILVER_TARGET", "hosted-methylation"),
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
        self.assertNotIn(".github/workflows/publish-hf.yml", profile["derivation_sha256"])
        self.assertEqual(profile["source_manifest_set_sha256"], release.SOURCE_SHA)
        self.assertEqual(profile["hub_revision"], release.HUB_REVISION)
        self.assertEqual(profile["gene_drug_pairs_status"], "held_no_gene_drug_table")
        self.assertEqual(set(profile["files"]), {*release.TABLES, "NOTICE.md"})
        notice_bytes = release.NOTICE.read_bytes()
        self.assertEqual(
            hashlib.sha256(notice_bytes).hexdigest(), profile["files"]["NOTICE.md"]["sha256"]
        )
        self.assertEqual(len(notice_bytes), profile["files"]["NOTICE.md"]["size_bytes"])
        self.assertEqual(profile["rows"], 214764)
        self.assertEqual(profile["query"]["joined_rows"], 214764)
        self.assertEqual(profile["query"]["distinct_genes"], 16)
        self.assertEqual(profile["query"]["distinct_sources"], 32)
        self.assertEqual(profile["output_counts"]["mapped_hgnc_genes"], 0)
        self.assertEqual(profile["output_counts"]["held_unpinned_hgnc_genes"], 16)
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

    def test_projection_uses_only_checked_in_module(self) -> None:
        fake = Mock(__file__=str(release.ROOT / "scripts/cpic_silver.py"))
        with (
            patch.dict(sys.modules, {"cpic_silver": fake}),
            patch.object(sys, "path", list(sys.path)),
        ):
            release.generate(Path("work"))
            fake.generate.assert_called_once_with(Path("work"), root=release.ROOT)
            release.receive_public([], "b" * 40, Path("out"))
            fake.receive_public.assert_called_once_with(
                [], "b" * 40, Path("out"), root=release.ROOT
            )
            fake.__file__ = "/unrelated/cpic_silver.py"
            with self.assertRaisesRegex(ValueError, "CPIC Silver module"):
                release.projection()


class TestCpicSilverRelease(unittest.TestCase):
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
            "distinct_editions": 2,
            "distinct_genes": 16,
            "distinct_sources": 32,
            "joined_rows": 214764,
            "result_sha256": "d" * 64,
        }
        self.stats = {
            "editions": 2,
            "genes": 16,
            "held_unpinned_hgnc_genes": 16,
            "mapped_hgnc_genes": 0,
            "null_counts": {
                "activity_score_literal": 0,
                "ehr_priority_notation": 0,
                "phenotype_summary": 0,
            },
            "participant_measurements": False,
            "rows": 214764,
            "scientific_admission": False,
            "sources": 32,
        }
        self.raws = {f: f.encode() for f in (*release.TABLES, "NOTICE.md")}
        self.files = {
            f: {"size_bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()}
            for f, v in self.raws.items()
        }
        self.profile = {
            "schema_version": 1,
            "profile": "pgx_diplotype_reference_v1",
            "dataset_id": "cpic_diplotypes",
            "hub_repository": release.pub.HUB_REPOSITORY,
            "hub_revision": release.HUB_REVISION,
            "source_manifest_set_sha256": release.SOURCE_SHA,
            "gene_drug_pairs_status": "held_no_gene_drug_table",
            "participant_measurements": False,
            "scientific_admission": False,
            "rows": 214764,
            "derivation_sha256": {"test.py": "e" * 64},
            "query": self.query,
            "output_counts": self.stats,
            "files": self.files,
        }
        self.path = self.root / "cpic-normalization.json"
        self.path.write_text(json.dumps(self.profile), encoding="utf-8")
        self.notice_path = self.root / "cpic-NOTICE.md"
        self.notice_path.write_bytes(self.raws["NOTICE.md"])
        self.pin = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.mock("PROFILE_SHA", self.pin)
        self.mock("PROFILE", self.path)
        self.mock("NOTICE", self.notice_path)
        self.mock("require_source", Mock())
        self.identities = self.mock("derivation", Mock(return_value={"test.py": "e" * 64}))
        self.gen = self.mock("generate", Mock(side_effect=self.build))
        self.recv = self.mock("receive_public", Mock(return_value=self.query))
        self.publish = self.enterContext(
            patch.object(release.pub, "publish", side_effect=self.publish_success)
        )
        self.read = self.enterContext(
            patch.object(release.pub, "verify_remote", return_value=[{}] * 7)
        )
        self.wait = self.enterContext(
            patch.object(release.gate, "wait_for_strict", return_value={"status": "passed"})
        )

        def make_api(*, token: object = None) -> Mock:
            return self.reader if token is False else self.writer

        self.enterContext(patch.object(release, "HfApi", side_effect=make_api))

    def mock(self, k: str, v: object) -> object:
        return self.enterContext(patch.object(release, k, v))

    def build(self, work: Path) -> dict[str, object]:
        work.mkdir()
        for name in release.TABLES:
            (work / name).write_bytes(self.raws[name])
        return {
            "stats": self.stats,
            "query": self.query,
            "source_manifest_set_sha256": release.SOURCE_SHA,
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
        self.identities.return_value = {"test.py": "c" * 64}  # type: ignore[attr-defined]
        with self.assertRaisesRegex(ValueError, "release profile"):
            release.bundle(self.work, self.rev)
        self.assertFalse(self.work.exists())
        self.identities.return_value = {"test.py": "e" * 64}  # type: ignore[attr-defined]
        self.query["result_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "CPIC join"):
            release.bundle(self.work, self.rev)
        self.query["result_sha256"] = "d" * 64
        self.stats["genes"] = 99
        with self.assertRaisesRegex(ValueError, "CPIC join"):
            release.bundle(self.root / "counts", self.rev)
        self.assertFalse(self.publish.called)

    def test_dry_then_guarded_write(self) -> None:
        self.assertEqual(self.invoke(), 0)
        self.assertFalse(self.publish.called)
        self.assertFalse(self.wait.called)
        self.assertEqual(self.invoke(True), 0)
        self.wait.assert_called_once_with(self.rev)
        self.publish.assert_called_once()
        published = json.loads(self.upload.read_bytes())
        self.assertEqual(published["status"], "published_verified")
        self.assertEqual(len(published["objects"]), 7)
        self.assertTrue(
            all(
                obj["path_in_repo"].startswith(f"silver/pgx_reference/cpic_diplotypes/{self.pin}/")
                or obj["path_in_repo"].startswith(f"releases/silver-pgx-cpic-{self.pin[:32]}/")
                for obj in published["objects"]
            )
        )
        # Reusing receipt path fails closed.
        self.assertEqual(self.invoke(True), 1)
        self.publish.assert_called_once()

    def test_dry_required_and_identical(self) -> None:
        self.assertEqual(self.invoke(True), 1)
        self.upload.unlink()
        self.assertEqual(self.invoke(), 0)
        d = json.loads(self.dry.read_bytes())
        d["objects"][0]["sha256"] = "1" * 64
        self.dry.write_text(json.dumps(d), encoding="utf-8")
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

    def test_partial_occupied_family_rejected(self) -> None:
        self.reader.get_paths_info.return_value = [object()] * 3
        self.assertEqual(self.invoke(), 1)
        result = json.loads(self.dry.read_bytes())
        self.assertEqual(result["status"], "failed")
        self.assertFalse(self.publish.called)

    def test_occupied_dry_requires_observed_remote_inventory_and_query(self) -> None:
        self.reader.get_paths_info.return_value = [object()] * 7
        _, files, _ = release.bundle(self.work, self.rev)
        with patch.object(release.pipeline, "remote_bytes", return_value=files[-1].content):
            self.assertEqual(self.invoke(), 0)
            dry = json.loads(self.dry.read_bytes())
            cases: list[tuple[str, str, object]] = [
                ("inventory", "remote_objects", []),
                ("query", "remote_qualification", {}),
                ("receipt-revision", "hub_verified_revision", "f" * 40),
                ("empty-status", "status", "dry_run_verified"),
            ]
            for name, key, altered in cases:
                with self.subTest(case=name):
                    self.reject_dry(
                        name,
                        (
                            json.dumps({**dry, key: altered}, sort_keys=True, indent=2) + "\n"
                        ).encode(),
                    )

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
        self.assertEqual(self.recv.call_count, 2)  # type: ignore[attr-defined]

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
        with patch("subprocess.run", return_value=SimpleNamespace(stdout=b"publisher")) as git:
            self.assertEqual(
                release.producer_hash(prior, self.rev), hashlib.sha256(b"publisher").hexdigest()
            )
            calls = [c.args[0] for c in git.call_args_list]
            self.assertIn("--is-ancestor", calls[0])
            self.assertIn(f"{release.QUALIFICATION}/cpic-normalization.json", calls[1])
            self.assertIn(prior + ":tools/hf-release/publisher.py", calls[2])

    def test_failed_remote_qualification_is_never_receiving(self) -> None:
        self.assertEqual(self.invoke(), 0)
        self.recv.return_value = {**self.query, "joined_rows": 214763}  # type: ignore[attr-defined]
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
                        (work / release.TABLES[0]).write_text("!", encoding="utf-8")
                    if case == "dryfailure":
                        raise RuntimeError("private data")
                    return result

                self.gen.side_effect = altered  # type: ignore[attr-defined]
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
                self.assertNotIn("private data", self.dry.read_text(encoding="utf-8"))
                self.path.write_text(json.dumps(self.profile), encoding="utf-8")
                self.notice_path.write_bytes(self.raws["NOTICE.md"])
        self.assertFalse(self.publish.called)

    def test_strict_failure_prevents_write(self) -> None:
        self.assertEqual(self.invoke(), 0)
        self.wait.side_effect = release.gate.GateError("CI failed")
        self.assertEqual(self.invoke(True), 1)
        self.assertFalse(self.publish.called)

    def test_reviewed_includes_workflow_and_notice_checked_before_generate(self) -> None:
        self.assertIn(".github/workflows/publish-hf.yml", release.REVIEWED)
        self.assertNotIn(".github/workflows/publish-hf.yml", release.DERIVATION)
        self.notice_path.write_bytes(b"tampered notice")
        with self.assertRaisesRegex(ValueError, "NOTICE.md"):
            release.bundle(self.work, self.rev)
        self.gen.assert_not_called()  # type: ignore[attr-defined]
        self.assertFalse(self.work.exists())

    def test_upload_without_dry_receipt_and_receipt_overlap_rejected(self) -> None:
        # --upload without --dry-receipt fails closed.
        rc = release.main(
            [
                "--source-revision",
                self.rev,
                "--work",
                str(self.work),
                "--receipt",
                str(self.upload),
                "--upload",
            ]
        )
        self.assertEqual(rc, 1)
        result = json.loads(self.upload.read_bytes())
        self.assertEqual(result["status"], "failed")
        self.gen.assert_not_called()  # type: ignore[attr-defined]
        self.assertFalse(self.publish.called)

        # --receipt overlapping ROOT rejected without writing receipt.
        root_receipt = release.ROOT / "should-not-exist-cpic-receipt.json"
        rc_root = release.main(
            [
                "--source-revision",
                self.rev,
                "--work",
                str(self.work),
                "--receipt",
                str(root_receipt),
            ]
        )
        self.assertEqual(rc_root, 1)
        self.assertFalse(root_receipt.exists())

        # --receipt overlapping work rejected without writing receipt.
        work_receipt = self.work / "receipt.json"
        rc_work = release.main(
            [
                "--source-revision",
                self.rev,
                "--work",
                str(self.work),
                "--receipt",
                str(work_receipt),
            ]
        )
        self.assertEqual(rc_work, 1)
        self.assertFalse(work_receipt.exists())
        self.gen.assert_not_called()  # type: ignore[attr-defined]

    def test_producer_hash_diff_failure_rejected(self) -> None:
        import subprocess

        prior = "e" * 40
        _, files, _ = release.bundle(self.work, prior)
        provenance = files[-1].content
        assert isinstance(provenance, bytes)

        def fake_git(cmd: list[str], **_kwargs: object) -> SimpleNamespace:
            if "diff" in cmd:
                raise subprocess.CalledProcessError(1, cmd)
            return SimpleNamespace(stdout=b"publisher")

        with (
            patch("subprocess.run", side_effect=fake_git),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            release.producer_hash(prior, self.rev)
        with (
            patch.object(release.pipeline, "remote_bytes", return_value=provenance),
            patch("subprocess.run", side_effect=fake_git),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            release.replay(self.reader, self.hub, files, self.rev)


if __name__ == "__main__":
    unittest.main()
