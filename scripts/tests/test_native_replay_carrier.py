"""Exercise the fixed carrier without a network client, Hub, or reference data."""

import hashlib
import io
import json
import runpy
import stat
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import native_replay_carrier as module


class ReplayCarrierTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.work = self.root / "work"
        self.start(patch.dict(module.PRODUCER, {}))
        self.start(patch.object(module.qc, "CARRIER_COUNT", 2))
        self.start(patch.object(module.qc, "CARRIER_EXPANDED", 6))
        self.pins = module.PRODUCER
        repository = {"id": self.pins["repository_id"], "full_name": self.pins["repository"]}
        self.producer = {
            "id": self.pins["run_id"],
            "run_attempt": 1,
            "path": self.pins["workflow_path"],
            "head_sha": self.pins["source_revision"],
            "head_branch": "main",
            "event": "push",
            "status": "completed",
            "conclusion": "success",
            "repository": repository,
            "head_repository": repository.copy(),
        }
        self.artifact = {
            **module.qc.CARRIER_TRANSPORT,
            "workflow_run": module.qc.CARRIER_RUN,
            "expires_at": "2099-12-01T00:00:00Z",
        }
        self.prepare()
        self.api = self.start(patch.object(module.subprocess, "run", side_effect=self.reply))
        self.download = self.start(
            patch.object(module.ref.replay, "download_artifact", side_effect=self.write_archive)
        )

    def start(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def prepare(self, names=("a", "b"), link=False):
        buf = io.BytesIO()
        with warnings.catch_warnings(), zipfile.ZipFile(buf, "w") as z:
            warnings.filterwarnings("ignore", message="Duplicate name", category=UserWarning)
            for n in names:
                item = zipfile.ZipInfo(n)
                if link:
                    item.external_attr = stat.S_IFLNK << 16
                z.writestr(item, b"abc")
        self.data = buf.getvalue()
        digest = hashlib.sha256(self.data).hexdigest()
        self.pins.update(sha256=digest, size_bytes=len(self.data))
        self.artifact.update(digest="sha256:" + digest, size_in_bytes=len(self.data))

    def write_archive(self, source, path):
        self.assertEqual(source["head_revision"], self.producer["head_sha"])
        self.assertEqual(source["artifact_id"], self.pins["artifact_id"])
        path.write_bytes(self.data)

    def reply(self, args, *, capture_output, timeout, check):
        self.assertTrue(capture_output and check)
        self.assertEqual(timeout, 30)
        self.assertEqual(args[:2], ["gh", "api"])
        endpoint = f"repos/{self.pins['repository']}/actions/"
        responses = {
            endpoint + f"runs/{self.pins['run_id']}/attempts/1": self.producer,
            endpoint + f"artifacts/{self.pins['artifact_id']}": self.artifact,
        }
        return subprocess.CompletedProcess(args, 0, stdout=json.dumps(responses[args[2]]).encode())

    def test_cli_replay_requires_a_fresh_directory(self):
        self.work.mkdir()
        with (
            patch.object(sys, "argv", [module.__file__, str(self.work)]),
            self.assertRaises(FileExistsError),
        ):
            runpy.run_path(module.__file__, run_name="__main__")
        self.api.assert_not_called()
        self.download.assert_not_called()

    def test_index_only_and_separate_consumer_evidence(self):
        with patch.object(zipfile.ZipFile, "read", side_effect=AssertionError("inflated")):
            module.receive(self.work)
        report = json.loads((self.work / "carrier-check.json").read_bytes())
        self.assertEqual(report["status"], "verified")
        self.assertEqual(report["role"], "replacement_carrier_only")
        self.assertEqual(report["requested"], self.pins)
        for key in ("scientific_admission", "publication", "original_archive_received"):
            self.assertIs(report[key], False)
        self.assertEqual(
            json.loads((self.work / "native-transport.json").read_bytes()), self.artifact
        )
        self.assertEqual((self.work / "native.zip").read_bytes(), self.data)
        with self.assertRaises(FileExistsError):
            module.receive(self.work)
        self.download.assert_called_once()
        self.assertEqual(self.api.call_count, 2)

    def reject(self, stage, key, kind=ValueError):
        work = self.root / key
        with self.assertRaises(kind):
            module.receive(work)
        self.assertEqual([p.name for p in work.iterdir()], ["carrier-check.json"])
        raw = (work / "carrier-check.json").read_text()
        self.assertNotIn("transient detail", raw)
        observed = json.loads(raw)
        self.assertEqual(observed["stage"], stage)
        self.assertEqual(observed["status"], "failed")
        self.assertIn("error_type", observed)
        self.assertNotIn("expires_at", observed)

    def test_wrong_run_stops_before_io(self):
        for field, value in (
            ("run_attempt", True),
            ("conclusion", "failure"),
            ("event", "pull_request"),
            ("head_repository", {}),
            ("path", "unreviewed.yml"),
            ("head_sha", "0" * 40),
        ):
            with self.subTest(key=field), patch.dict(self.producer, {field: value}):
                self.reject("producer", field)
        self.download.assert_not_called()

    def test_failed_download_does_not_leave_bytes(self):
        def fail(_, path):
            path.write_bytes(b"incomplete")
            raise TimeoutError("transient detail")

        self.download.side_effect = fail
        self.reject("download", "partial", TimeoutError)

    def test_original_digest_and_full_index_required(self):
        self.data = self.data[:-1] + b"z"
        self.reject("archive", "changed")
        for name, pair in (
            ("dup", ("a", "a")),
            ("dir", ("a/", "b")),
            ("one", ("a",)),
            ("non_relative", ("../a", "b")),
        ):
            self.prepare(pair)
            self.reject("archive", name)
        self.prepare(link=True)
        self.reject("archive", "link")
        self.prepare()
        with patch.object(module.qc, "CARRIER_EXPANDED", 7):
            self.reject("archive", "expanded")
        with patch.object(module.ref, "MAX_MEMBER", 2):
            self.reject("archive", "large")

    def test_readback_is_live_and_matches_the_reviewed_artifact(self):
        for i, (field, value) in enumerate(
            (
                ("id", True),
                ("workflow_run", {}),
                ("expired", True),
                ("size_in_bytes", 0),
                ("name", "different"),
                ("digest", "sha256:" + "0" * 64),
                ("expires_at", "2025-01-01T00:00:00Z"),
                ("expires_at", "2099-01-01T00:00:00"),
            )
        ):
            with self.subTest(field=field), patch.dict(self.artifact, {field: value}):
                self.reject("readback", f"readback-{i}")


if __name__ == "__main__":
    unittest.main()
