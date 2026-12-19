"""Adversarial controls for the fixed, evidence-only artifact preservation route."""

import hashlib
import importlib.util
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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/hf-release"))
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location(
    "replay_publisher", ROOT / "scripts/publish_limma_replay_evidence.py"
)
assert SPEC is not None and SPEC.loader is not None
replay = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(replay)
REVISION = "a" * 40
PARENT = "b" * 40
POPEN = subprocess.Popen


def archive_bytes(name="receipt.json", content=b'{"invented":true}\n', symlink=False):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_STORED) as archive:
        info = zipfile.ZipInfo(name)
        if symlink:
            info.create_system = 3
            info.external_attr = 0o120777 << 16
        archive.writestr(info, content)
    return stream.getvalue()


ZIP = archive_bytes()


def fixture():
    sources, objects = [], []
    for index, artifact_id in enumerate(replay.ARTIFACT_IDS):
        source = {
            "artifact_id": artifact_id,
            "artifact_name": f"rust-named-scale-{index}-{REVISION}",
            "repository": replay.gate.REPOSITORY,
            "repository_id": replay.gate.REPOSITORY_ID,
            "run_id": 10,
            "head_revision": REVISION,
            "checkout_revision": REVISION,
            "source_path": f"artifacts/source-{index}.zip",
            "size_bytes": len(ZIP),
            "sha256": hashlib.sha256(ZIP).hexdigest(),
            "zip_members": {"receipt.json": len(b'{"invented":true}\n')},
        }
        sources.append(source)
        objects.append(
            {
                "kind": "retained_artifact",
                "source_path": source["source_path"],
                "path_in_repo": f"releases/{replay.RELEASE_ID}/{source['source_path']}",
                "size_bytes": source["size_bytes"],
                "sha256": source["sha256"],
                "redistribution_basis": "Entirely invented test fixture",
            }
        )
    objects.append(
        {
            "kind": "metadata",
            "source_path": replay.RELEASE_DIR + "/NOTICE.md",
            "path_in_repo": f"releases/{replay.RELEASE_ID}/NOTICE.md",
            "size_bytes": 8,
            "sha256": hashlib.sha256(b"invented").hexdigest(),
            "redistribution_basis": "Entirely invented test fixture",
        }
    )
    return {
        "schema_version": 1,
        "repo_id": replay.pub.HUB_REPOSITORY,
        "release_id": replay.RELEASE_ID,
        "scientific_admission": False,
        "production_accepted": False,
        "consumer_stages": [],
        "source_artifacts": sources,
        "objects": objects,
    }


def provider(source):
    return {
        "id": source["artifact_id"],
        "name": source["artifact_name"],
        "size_in_bytes": source["size_bytes"],
        "digest": "sha256:" + source["sha256"],
        "expired": False,
        "workflow_run": {
            "id": source["run_id"],
            "repository_id": replay.gate.REPOSITORY_ID,
            "head_repository_id": replay.gate.REPOSITORY_ID,
            "head_sha": source["head_revision"],
        },
    }


class ContractTests(unittest.TestCase):
    def test_real_fixed_manifest_and_invented_contract_are_accepted(self):
        replay.read_contract((ROOT / replay.MANIFEST_PATH).read_bytes())
        manifest, sources = replay.read_contract(json.dumps(fixture()).encode())
        self.assertEqual(manifest["release_id"], replay.RELEASE_ID)
        self.assertEqual(tuple(source["artifact_id"] for source in sources), replay.ARTIFACT_IDS)

    def test_changed_admission_destinations_sources_and_resource_bounds_fail(self):
        mutations = [
            lambda d: d.update(scientific_admission=True),
            lambda d: d.update(production_accepted=True),
            lambda d: d.update(consumer_stages=["T07.backend"]),
            lambda d: d.update(release_id="other"),
            lambda d: d.update(source_artifacts=None),
            lambda d: d["source_artifacts"].__setitem__(0, []),
            lambda d: d["source_artifacts"][0].update(artifact_id=True),
            lambda d: d["source_artifacts"][0].update(repository="other/repo"),
            lambda d: d["source_artifacts"][0].update(size_bytes=replay.MAX_ARTIFACT_BYTES + 1),
            lambda d: d["source_artifacts"][0].update(head_revision="main"),
            lambda d: d["source_artifacts"][0].update(sha256="0"),
            lambda d: d["source_artifacts"][0].update(artifact_name="other"),
            lambda d: d["source_artifacts"][0].update(source_path="../escape.zip"),
            lambda d: d["source_artifacts"][0].update(source_path="other.zip"),
            lambda d: d["source_artifacts"][0].update(zip_members={}),
            lambda d: d["source_artifacts"][0].update(zip_members={"../escape": 1}),
            lambda d: d["source_artifacts"][0].update(zip_members={"source": True}),
            lambda d: d["source_artifacts"][0].update(
                zip_members={"source": replay.MAX_UNPACKED_BYTES + 1}
            ),
            lambda d: d["source_artifacts"].reverse(),
            lambda d: d["source_artifacts"][1].update(
                source_path=d["source_artifacts"][0]["source_path"]
            ),
            lambda d: d["objects"][0].update(path_in_repo="README.md"),
            lambda d: d["objects"][0].update(source_path="artifacts/unregistered.zip"),
            lambda d: d["objects"][0].update(size_bytes=1),
            lambda d: d["objects"][-1].update(source_path="conductor/policy/current.md"),
            lambda d: d["objects"][-1].update(size_bytes=replay.pub.SMALL_FILE + 1),
            lambda d: d["objects"].pop(0),
        ]
        for mutation in mutations:
            record = fixture()
            mutation(record)
            with self.subTest(record=record), self.assertRaises(replay.pub.ReleaseError):
                replay.read_contract(json.dumps(record).encode())

    def test_provider_exact_identity_expiry_type_run_and_repository_are_required(self):
        source = fixture()["source_artifacts"][0]
        replay.validate_provider(provider(source), source)
        for value in ([], {}, {**provider(source), "workflow_run": []}):
            with self.assertRaises(replay.pub.ReleaseError):
                replay.validate_provider(value, source)
        for field in ["id", "name", "size_in_bytes", "digest", "expired"]:
            altered = provider(source)
            altered[field] = True if field != "expired" else 0
            with self.subTest(field=field), self.assertRaises(replay.pub.ReleaseError):
                replay.validate_provider(altered, source)
        for field in ["id", "repository_id", "head_repository_id", "head_sha"]:
            altered = provider(source)
            altered["workflow_run"][field] = "different"
            with self.subTest(field=field), self.assertRaises(replay.pub.ReleaseError):
                replay.validate_provider(altered, source)

    def test_explicit_repository_parameters_do_not_change_the_legacy_contract(self):
        source = fixture()["source_artifacts"][0]
        source.update(repository="edithatogo/limma-rust", repository_id=1467383364)
        data = provider(source)
        data["workflow_run"].update(repository_id=1467383364, head_repository_id=1467383364)
        replay.validate_provider(data, source, repository_id=1467383364)
        with self.assertRaises(replay.pub.ReleaseError):
            replay.validate_provider(data, source)
        record = fixture()
        record["source_artifacts"][0] = source
        with self.assertRaises(replay.pub.ReleaseError):
            replay.read_contract(json.dumps(record).encode())
        with tempfile.TemporaryDirectory() as temp:
            for repository, repository_id in (
                (replay.gate.REPOSITORY, replay.gate.REPOSITORY_ID),
                ("edithatogo/limma-rust", True),
                ("../limma-rust", 1467383364),
            ):
                with (
                    self.subTest(repository=repository),
                    self.assertRaises(replay.pub.ReleaseError),
                ):
                    replay.download_artifact(
                        source,
                        Path(temp) / "unused",
                        repository=repository,
                        repository_id=repository_id,
                    )


class DownloadAndArchiveTests(unittest.TestCase):
    def download(self, data, *, return_code=0, timeout=False):
        source = fixture()["source_artifacts"][0]
        statement = (
            "import os,time; time.sleep(1)"
            if timeout
            else (f"import os; os.write(1, {data!r}); raise SystemExit({return_code})")
        )
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "archive.zip"
            with (
                patch.object(
                    replay.subprocess,
                    "run",
                    return_value=types.SimpleNamespace(
                        stdout=json.dumps(provider(source)).encode()
                    ),
                ),
                patch.object(
                    replay.subprocess,
                    "Popen",
                    side_effect=lambda *a, **k: POPEN([sys.executable, "-c", statement], **k),
                ),
                patch.object(replay, "DOWNLOAD_SECONDS", 0.05 if timeout else 5),
            ):
                replay.download_artifact(source, destination)
                self.assertEqual(destination.read_bytes(), data)

    def test_download_preserves_exact_bytes(self):
        self.download(ZIP)

    def test_explicit_repository_uses_the_same_bounded_transport(self):
        source = fixture()["source_artifacts"][0]
        source.update(repository="edithatogo/limma-rust", repository_id=1467383364)
        metadata = provider(source)
        metadata["workflow_run"].update(repository_id=1467383364, head_repository_id=1467383364)
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "archive.zip"
            with (
                patch.object(
                    replay.subprocess,
                    "run",
                    return_value=types.SimpleNamespace(stdout=json.dumps(metadata).encode()),
                ) as request,
                patch.object(
                    replay.subprocess,
                    "Popen",
                    side_effect=lambda *a, **k: POPEN(
                        [sys.executable, "-c", f"import os; os.write(1, {ZIP!r})"], **k
                    ),
                ),
            ):
                replay.download_artifact(
                    source,
                    destination,
                    repository="edithatogo/limma-rust",
                    repository_id=1467383364,
                )
                self.assertEqual(destination.read_bytes(), ZIP)
                self.assertIn("repos/edithatogo/limma-rust/", request.call_args.args[0][2])

    def test_oversize_failed_and_stalled_downloads_fail(self):
        for data, return_code, timeout in [
            (ZIP + b"x", 0, False),
            (ZIP[:-1], 0, False),
            (ZIP, 1, False),
            (b"", 0, True),
        ]:
            with (
                self.subTest(return_code=return_code, timeout=timeout),
                self.assertRaises(replay.pub.ReleaseError),
            ):
                self.download(data, return_code=return_code, timeout=timeout)

    def test_archive_inventory_crc_symlink_and_member_sizes_fail_closed(self):
        source = fixture()["source_artifacts"][0]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "archive.zip"
            path.write_bytes(ZIP)
            replay.validate_archive(path, source)
            cases = [
                archive_bytes("other"),
                archive_bytes(symlink=True),
                archive_bytes(content=b"different"),
            ]
            damaged = bytearray(ZIP)
            damaged[ZIP.index(b'{"invented":true}')] ^= 1
            cases.append(bytes(damaged))
            for data in cases:
                path.write_bytes(data)
                with self.subTest(data=data), self.assertRaises(replay.pub.ReleaseError):
                    replay.validate_archive(path, source)


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "checkout"
        self.work = Path(self.temp.name) / "work"
        self.root.mkdir()
        path = self.root / replay.MANIFEST_PATH
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(fixture()))
        (path.parent / "NOTICE.md").write_bytes(b"invented")
        self.api = types.SimpleNamespace(
            repo_info=lambda *a, **k: types.SimpleNamespace(private=False, sha=PARENT),
            get_paths_info=lambda *a, **k: [],
        )

    def run_preservation(self, source_check=None, download_bytes=ZIP):
        receipt = {"scientific_admission": False, "production_accepted": False}

        def download(source, destination):
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(download_bytes)

        def commit(api, repo, release, parent, additions, all_payloads, output):
            self.assertEqual(parent, PARENT)
            self.assertEqual(len(additions), 9)
            self.assertEqual(all_payloads, additions)
            self.assertFalse(output["scientific_admission"])
            self.assertFalse(output["production_accepted"])
            output["status"] = "published_verified"

        with (
            patch.object(replay, "require_source", side_effect=source_check) as guard,
            patch.object(replay, "HfApi", return_value=self.api),
            patch.object(replay, "download_artifact", side_effect=download) as transfer,
            patch.object(replay.pub, "commit_verified_payloads", side_effect=commit) as uploader,
        ):
            replay.preserve(self.root, self.work, REVISION, receipt)
            return receipt, guard.call_count, transfer.call_count, uploader.call_count

    def test_exact_complete_payload_uses_existing_publisher_once(self):
        receipt, guards, downloads, commits = self.run_preservation()
        self.assertEqual(receipt["status"], "published_verified")
        self.assertEqual((guards, downloads, commits), (2, 6, 1))

    def test_stale_source_recheck_and_corrupt_metadata_prevent_commit(self):
        with self.assertRaises(replay.pub.ReleaseError):
            self.run_preservation([None, replay.pub.ReleaseError("source advanced")])
        self.assertTrue(self.work.exists())
        self.work = Path(self.temp.name) / "new-work"
        (self.root / replay.RELEASE_DIR / "NOTICE.md").write_bytes(b"changed!")
        with self.assertRaises(replay.pub.ReleaseError):
            self.run_preservation()

    def test_changed_archive_bytes_prevent_publication(self):
        changed = bytearray(ZIP)
        changed[-1] ^= 1
        with self.assertRaises(replay.pub.ReleaseError):
            self.run_preservation(download_bytes=bytes(changed))

    def test_private_target_and_existing_work_fail_before_transfer(self):
        self.api.repo_info = lambda *a, **k: types.SimpleNamespace(private=True, sha=PARENT)
        with self.assertRaises(replay.pub.ReleaseError):
            self.run_preservation()
        self.api.repo_info = lambda *a, **k: types.SimpleNamespace(private=False, sha=PARENT)
        self.work.mkdir()
        with self.assertRaises(replay.pub.ReleaseError):
            self.run_preservation()

    def test_existing_release_is_verified_without_download_or_overwrite(self):
        self.api.get_paths_info = lambda *a, **k: [object()]
        prior = replay.pub.bytes_payload(f"releases/{replay.RELEASE_ID}/provenance.json", b"{}")
        with (
            patch.object(
                replay.pub, "verify_remote", return_value=[{"status": "verified"}]
            ) as verify,
            patch.object(replay.pipeline, "existing_provenance", return_value=prior),
        ):
            receipt, guards, downloads, commits = self.run_preservation()
            self.assertEqual(receipt["status"], "already_published_verified")
            self.assertEqual((guards, downloads, commits, verify.call_count), (2, 0, 0, 2))
        with patch.object(
            replay.pub, "verify_remote", side_effect=replay.pub.ReleaseError("partial release")
        ):
            with self.assertRaises(replay.pub.ReleaseError):
                self.run_preservation()

    def test_checkout_guard_requires_current_context_and_tracked_clean_sources(self):
        manifest, _ = replay.read_contract(json.dumps(fixture()).encode())
        with (
            patch.object(replay.gate, "require_context") as context,
            patch.object(replay.gate, "require_current_source") as current,
            patch.object(replay.subprocess, "run") as command,
        ):
            replay.require_source(self.root, REVISION, manifest)
            context.assert_called_once_with(REVISION)
            current.assert_called_once()
            self.assertEqual(command.call_count, 2)
            self.assertIn("--error-unmatch", command.call_args_list[0].args[0])
            self.assertIn("--quiet", command.call_args_list[1].args[0])

    def test_main_retains_controlled_failed_or_successful_receipt(self):
        for failure in (None, RuntimeError("must not appear in receipt")):
            receipt = Path(self.temp.name) / "receipt.json"

            def action(root, work, source, output, failure=failure):
                if failure:
                    raise failure
                output["status"] = "published_verified"

            with patch.object(replay, "preserve", side_effect=action):
                result = replay.main(
                    [
                        "--source-revision",
                        REVISION,
                        "--work",
                        str(self.work),
                        "--receipt",
                        str(receipt),
                    ]
                )
            output = json.loads(receipt.read_text())
            self.assertEqual(result, int(failure is not None))
            self.assertFalse(output["scientific_admission"])
            self.assertFalse(output["production_accepted"])
            self.assertNotIn("must not appear", receipt.read_text())


if __name__ == "__main__":
    unittest.main()
