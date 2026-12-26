"""Recheck the hosted handoff using only the retained technical receipts."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import check_replay as replay


class TestReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        proof = json.loads(Path(__file__).with_name("verified-matrices.json").read_bytes())
        cls.shards = proof["shards"]

    def test_each_file_and_measurement_is_bound_to_its_compressed_source(self):
        matrices = 0
        for packet in self.shards:
            for row in packet["receipt"]["tables"]:
                matrices += 1
                for table in replay.ms.PARQUET_FILES:
                    for field, value in (("sha256", "0" * 64), ("size_bytes", 1)):
                        altered = copy.deepcopy(row)
                        altered["files"][table][field] = value
                        with self.subTest(table=table, field=field), self.assertRaises(ValueError):
                            replay.compare([altered], [row])
                for key, bad in (
                    ("expanded_sha256", "a" * 64),
                    ("source_sha256", "b" * 64),
                    ("nulls", {}),
                    ("features", 0),
                    ("scientific_admission", 0),
                ):
                    with self.subTest(key=key), self.assertRaises(ValueError):
                        replay.compare([row | {key: bad}], [row])
                if "public_preflight" in row:
                    altered = copy.deepcopy(row)
                    altered["public_preflight"]["query"]["result_sha256"] = "0" * 64
                    with self.assertRaises(ValueError):
                        replay.compare([altered], [row])
                    replay.compare([row | {"public_preflight": {"status": "held"}}], [row])
                    with self.assertRaises(ValueError):
                        replay.compare(
                            [row | {"public_preflight": {"status": "held", "files": {}}}], [row]
                        )
        self.assertEqual(matrices, 24)
        rows = self.shards[0]["receipt"]["tables"]
        replay.compare(list(reversed(rows)), rows)
        for bad_rows in (rows[:-1], rows + rows[:1], [rows[1], *rows[1:]]):
            with self.assertRaises(ValueError):
                replay.compare(bad_rows, rows)

    def test_same_run_files_rechecked_after_structural_receiving(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            refs = {}
            for packet in self.shards:
                doc = copy.deepcopy(packet["receipt"])
                shard = doc["shard"]
                key = shard.replace("-", "_")
                row = doc["tables"][0]
                row["elapsed_ms"] += 1
                row["free_bytes_after"] += 1
                data = json.dumps(doc).encode()
                path = folder / f"methylation-{shard}.json"
                path.write_bytes(data)
                refs[key] = f"{packet['artifact_id']}:{replay.ms.digest(data)}"
            encoded = json.dumps(refs)
            replay.check_replay(folder, encoded)
            with patch.object(replay, "REFERENCE_SHA256", "0" * 64), self.assertRaises(ValueError):
                replay.check_replay(folder, encoded)
            row["files"]["features.parquet"]["sha256"] = "0" * 64
            replacement = json.dumps(doc).encode()
            path.write_bytes(replacement)
            with self.assertRaises(ValueError):
                replay.check_replay(folder, encoded)
            refs[key] = f"{packet['artifact_id']}:{replay.ms.digest(replacement)}"
            altered = json.dumps(refs)
            # Structural receipt validation alone accepts the substituted output.
            replay.ms.receive(
                replay.ms.plan(), altered, folder, doc["revision"], doc["run_id"], doc["attempt"]
            )
            with self.assertRaises(ValueError):
                replay.check_replay(folder, altered)
