"""Simulated delivery, cleanup and receipt minimization."""

import contextlib
import gzip
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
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

        # Control only the qualifier's disk reading. Conversion and cleanup use real scratch.
        self.disk = self.enterContext(
            mock.patch.object(qualify, "shutil", autospec=True)
        ).disk_usage
        self.disk.return_value = SimpleNamespace(free=qualify.ms.RESERVE + 3 * len(self.raw) + 1)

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

    def observe_scratch(self, before, after):
        readings = iter((before, after))
        observations = []

        def measure(scratch):
            empty = not any(scratch.iterdir())
            converted = all((scratch / "out" / table).is_file() for table in qualify.matrix.TABLES)
            observations.append((empty, converted))
            return SimpleNamespace(free=next(readings))

        self.disk.side_effect = measure
        return observations

    def test_scratch_reserve_before_and_after_conversion(self):
        reserve = 2 * 1024**3
        required = reserve + 3 * len(self.raw)
        for before, after, stage in (
            (required - 1, reserve, "space"),
            (required, reserve - 1, "inventory"),
            (required, reserve, None),
            (required + 1, reserve + 1, None),
        ):
            with self.subTest(before=before, after=after):
                self.disk.reset_mock()
                observations = self.observe_scratch(before, after)
                with mock.patch("urllib.request.urlopen", return_value=self.response()) as request:
                    record = qualify.run_one(self.item, self.plan, self.root)
                self.assertFalse(any(self.root.iterdir()))
                self.assertEqual(record["free_bytes_before"], before)
                self.assertFalse(record["publication_verified"])
                self.assertFalse(record["scientific_admission"])
                self.assertEqual(
                    observations,
                    [(True, False)] if stage == "space" else [(True, False), (False, True)],
                )
                scratch = self.disk.call_args_list[0].args[0]
                self.assertEqual(scratch.parent, self.root)
                self.assertFalse(scratch.exists())
                if stage == "space":
                    request.assert_not_called()
                    self.disk.assert_called_once_with(scratch)
                    self.assertNotIn("free_bytes_after", record)
                else:
                    request.assert_called_once()
                    self.assertEqual(self.disk.call_args_list, [mock.call(scratch)] * 2)
                    self.assertEqual(record["free_bytes_after"], after)
                if stage:
                    self.assertEqual(record["status"], "failed")
                    self.assertEqual(record["failure_stage"], stage)
                    self.assertTrue({"files", "features", "samples"}.isdisjoint(record))
                    for value in ("PRIVATE_FOR_TEST", "0.12345678", "cg12345678"):
                        self.assertNotIn(value, json.dumps(record))
                else:
                    self.assertEqual(record["status"], "verified")
                    qualify.ms.validate_conversion(self.item, record)
                    for key, minimum in (
                        ("free_bytes_before", required),
                        ("free_bytes_after", reserve),
                    ):
                        with self.assertRaises(ValueError):
                            qualify.ms.validate_conversion(self.item, record | {key: minimum - 1})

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
            mock.patch.object(
                qualify, "fetch", side_effect=ValueError("PRIVATE_FOR_TEST")
            ) as fetch,
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            record = qualify.run_one(self.item, self.plan, self.root)
        self.assertFalse(any(self.root.iterdir()))
        self.assertEqual(record["status"], "failed")
        fetch.assert_called_once()
        self.assertEqual(record["failure_stage"], "download")
        self.assertNotIn("PRIVATE_FOR_TEST", str(record) + out.getvalue())

    def test_unexpected_fields_and_errors_do_not_enter_receipts(self):
        convert = qualify.matrix.convert

        def extra(*args):
            return convert(*args) | {"unreviewed": "PRIVATE_FOR_TEST"}

        for effect, stage, kind in (
            (extra, "receipt", "technical"),
            (qualify.matrix.ProjectionError("PRIVATE_FOR_TEST"), "convert", "projection"),
            (MemoryError("PRIVATE_FOR_TEST"), "convert", "memory"),
            (qualify.duckdb.OutOfMemoryException("PRIVATE_FOR_TEST"), "convert", "memory"),
            (OSError("PRIVATE_FOR_TEST"), "convert", "io"),
        ):
            with (
                mock.patch("urllib.request.urlopen", return_value=self.response()),
                mock.patch.object(qualify.matrix, "convert", side_effect=effect) as call,
            ):
                record = qualify.run_one(self.item, self.plan, self.root)
            self.assertFalse(any(self.root.iterdir()))
            self.assertEqual(record["status"], "failed")
            call.assert_called_once()
            self.assertEqual(record["failure_stage"], stage)
            self.assertEqual(record["failure_type"], kind)
            self.assertNotIn("PRIVATE_FOR_TEST", json.dumps(record))
            self.assertNotIn("unreviewed", record)

    def test_technical_success_keeps_a_public_hold(self):
        # Exercise the preflight branch with invented bytes. Keep the real projection guard.
        self.assertNotEqual(self.item["sha256"], qualify.public_projection.DIGEST)
        with (
            mock.patch("urllib.request.urlopen", return_value=self.response()),
            mock.patch.object(qualify.ms, "PUBLIC_SOURCE", self.item["sha256"]),
            mock.patch.object(
                qualify.public_projection, "check", wraps=qualify.public_projection.check
            ) as check,
        ):
            record = qualify.run_one(self.item, self.plan, self.root)
        check.assert_called_once()
        self.assertEqual(check.call_args.args[1:3], (self.plan, self.item))
        self.assertEqual(record["status"], "verified")
        self.assertEqual(record["public_preflight"], {"status": "held"})
        self.assertFalse(record["publication_verified"])
        self.assertFalse(record["scientific_admission"])
        self.assertNotIn("PRIVATE_FOR_TEST", json.dumps(record))
        self.assertFalse(any(self.root.iterdir()))

    def test_shard_keeps_the_failure_and_checks_the_next_matrix(self):
        self.item["profile"]["shard"] = "core"
        blocked = self.item | {"filename": "blocked.gz", "sha256": "a" * 64}
        plan = self.plan | {"objects": [blocked, self.item]}
        reserve = qualify.ms.RESERVE
        required = reserve + 3 * len(self.raw)
        self.disk.side_effect = [SimpleNamespace(free=n) for n in (required - 1, required, reserve)]
        with (
            mock.patch("sys.argv", ["qualify", "--shard", "core"]),
            mock.patch.dict("os.environ", self.run_env()),
            mock.patch.object(qualify, "hosted"),
            mock.patch.object(qualify.ms, "plan", return_value=plan),
            mock.patch.object(qualify, "verify_metadata") as check,
            mock.patch.object(qualify.pa, "set_cpu_count"),
            mock.patch("urllib.request.urlopen", return_value=self.response()) as request,
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            self.assertEqual(qualify.main(), 1)
            plan["objects"] = []
            with self.assertRaisesRegex(ValueError, "empty_shard"):
                qualify.main()
        check.assert_called_once_with([blocked, self.item], plan["hub_revision"])
        request.assert_called_once()
        doc = json.loads(out.getvalue())
        first, second = doc["tables"]
        self.assertEqual((first["status"], first["failure_stage"]), ("failed", "space"))
        self.assertEqual(first["source_sha256"], blocked["sha256"])
        self.assertEqual(
            (second["status"], second["source_sha256"]), ("verified", self.item["sha256"])
        )
        self.assertFalse(doc["participant_publication"])
        self.assertFalse(doc["scientific_admission"])
        self.assertNotIn("PRIVATE_FOR_TEST", out.getvalue())
        self.assertFalse(any(self.root.iterdir()))

    def run_env(self):
        return {
            "GITHUB_SHA": "a" * 40,
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "1",
            "RUNNER_TEMP": str(self.root),
        }

    def test_metadata_failure_is_sanitized_and_complete(self):
        with (
            mock.patch("sys.argv", ["qualify", "--shard", "core"]),
            mock.patch.dict("os.environ", self.run_env()),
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
