"""Simulated delivery, cleanup and receipt minimization."""

import contextlib
import gzip
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import inspect_tables
import qualify


class TestQualification(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.file = self.root / "fixture.gz"
        self.raw = gzip.compress(b"ID_REF\tPRIVATE_FOR_TEST\ncg12345678\t0.12345678\n")
        self.plan = qualify.ms.plan()
        self.item = next(s for s in self.plan["objects"] if s["format"] == "array_matrix")
        self.item.update(
            size_bytes=len(self.raw),
            sha256=hashlib.sha256(self.raw).hexdigest(),
            profile={
                "channels": ["beta_value"],
                "layout": "single",
                "columns": 2,
                "corner": True,
                "delimiter": "tab",
                "shard": "test",
            },
        )

    def response(self, status=200, data=None):
        obj = io.BytesIO(self.raw if data is None else data)
        obj.status = status
        obj.headers = {"Content-Length": str(len(self.raw))}
        return obj

    def test_immutable_download(self):
        with mock.patch("urllib.request.urlopen", return_value=self.response()) as request:
            inspect_tables.receive(self.item, self.plan["hub_revision"], self.file)
        self.assertIn(self.plan["hub_revision"], request.call_args.args[0].full_url)
        self.assertEqual(self.file.read_bytes(), self.raw)
        with self.assertRaises(ValueError):
            inspect_tables.receive(self.item, self.plan["hub_revision"], self.file)
        for status, data in [
            (206, None),
            (200, self.raw + b"!"),
            (200, self.raw[:-1]),
            (200, self.raw[::-1]),
        ]:
            self.file.unlink(missing_ok=True)
            with mock.patch("urllib.request.urlopen", return_value=self.response(status, data)):
                with self.assertRaises((ValueError, inspect_tables.IncompleteRead)):
                    inspect_tables.receive(self.item, self.plan["hub_revision"], self.file)
            self.assertFalse(self.file.exists())

    def test_incomplete_transfer_retries_but_bad_identity_never_does(self):
        short = self.response(data=self.raw[:8])
        with (
            mock.patch("urllib.request.urlopen", side_effect=[short, self.response()]),
            mock.patch.object(inspect_tables.time, "sleep"),
        ):
            self.assertEqual(inspect_tables.fetch(self.item, "a" * 40, self.file), 2)
        self.file.unlink()
        with (
            mock.patch(
                "urllib.request.urlopen", return_value=self.response(data=self.raw[::-1])
            ) as call,
            self.assertRaises(ValueError),
        ):
            inspect_tables.fetch(self.item, "a" * 40, self.file)
        self.assertEqual(call.call_count, 1)
        self.assertFalse(self.file.exists())

    def test_no_source_labels_data_or_exception_leaks(self):
        with mock.patch("urllib.request.urlopen", return_value=self.response()):
            record = qualify.run_one(self.item, self.plan, self.root)
        self.assertFalse(any(self.root.iterdir()))
        self.assertEqual(record["status"], "verified")
        self.assertEqual(record["features"], 1)
        self.assertFalse(record["publication_verified"])
        for raw in ["PRIVATE_FOR_TEST", "0.12345678", "cg12345678"]:
            self.assertNotIn(raw, json.dumps(record))
        with (
            mock.patch.object(qualify, "fetch", side_effect=ValueError("PRIVATE_FOR_TEST")),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            record = qualify.run_one(self.item, self.plan, self.root)
        self.assertFalse(any(self.root.iterdir()))
        self.assertEqual(record["status"], "failed")
        self.assertNotIn("PRIVATE_FOR_TEST", str(record) + out.getvalue())

    def test_unexpected_fields_and_errors_do_not_enter_receipts(self):
        convert = qualify.matrix.convert

        def extra(*args):
            return convert(*args) | {"unreviewed": "PRIVATE_FOR_TEST"}

        for effect in (extra, qualify.matrix.ProjectionError("PRIVATE_FOR_TEST")):
            with (
                mock.patch("urllib.request.urlopen", return_value=self.response()),
                mock.patch.object(qualify.matrix, "convert", side_effect=effect),
            ):
                record = qualify.run_one(self.item, self.plan, self.root)
            self.assertFalse(any(self.root.iterdir()))
            self.assertEqual(record["status"], "failed")
            self.assertNotIn("PRIVATE_FOR_TEST", json.dumps(record))
            self.assertNotIn("unreviewed", record)

    def test_metadata_failure_is_sanitized_and_complete(self):
        with (
            mock.patch("sys.argv", ["qualify", "--shard", "core"]),
            mock.patch.dict(
                "os.environ",
                {
                    "GITHUB_SHA": "a" * 40,
                    "GITHUB_RUN_ID": "123",
                    "GITHUB_RUN_ATTEMPT": "1",
                    "RUNNER_TEMP": str(self.root),
                },
            ),
            mock.patch.object(qualify, "hosted"),
            mock.patch.object(
                qualify, "verify_metadata", side_effect=ValueError("PRIVATE_FOR_TEST")
            ),
            mock.patch.object(qualify, "run_one") as convert,
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            self.assertEqual(qualify.main(), 1)
        convert.assert_not_called()
        self.assertNotIn("PRIVATE_FOR_TEST", out.getvalue())
        doc = json.loads(out.getvalue())
        self.assertEqual(doc["shard"], "core")
        self.assertEqual(len(doc["tables"]), len(qualify.select(self.plan["objects"], "core")))
        for row in doc["tables"]:
            self.assertEqual(row["status"], "failed")
            self.assertEqual(row["failure_stage"], "metadata")
            self.assertFalse(row["publication_verified"])

    def test_shards_cover_every_processed_array_once(self):
        items = qualify.ms.plan()["objects"]
        matrices = {i["sha256"] for i in items if i["format"] == "array_matrix"}
        shards = [o["sha256"] for key in qualify.SHARDS for o in qualify.select(items, key)]
        self.assertEqual(len(shards), 24)
        self.assertEqual(set(shards), matrices)

    def test_cannot_fetch_public_sources_locally(self):
        with mock.patch.dict("os.environ", {}, clear=True), self.assertRaises(ValueError):
            qualify.hosted()
