"""Check the fixed read-only receiver without opening a network connection."""

import contextlib
import hashlib
import io
import json
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

import duckdb
import pyarrow.parquet as pq
import receive


class TestReadbackSelection(unittest.TestCase):
    def test_reader_only_changes_avoid_matrix_regeneration(self):
        workflow = (
            receive.lake.ROOT / ".github/workflows/reusable-silver-normalize.yml"
        ).read_text()
        selector = (
            workflow.split("id: methylation\n", 1)[1]
            .split("run: |\n", 1)[1]
            .split("\n      - ", 1)[0]
        )
        # Simulate git's exact exit codes for changed, unchanged and invalid diffs.
        git = """
        git() {
            [[ "$1 $2 $3 $4 $5" == "diff --quiet HEAD^1 HEAD --" ]] || return 128
            shift 5
            for file in "$@"; do
                [[ "$file" != "$FAIL" ]] || return 128
                [[ "$file" != "$CHANGE" ]] || return 1
            done
            return 0
        }
        """
        reader = "scripts/silver_feature_lake.py"
        converter = "scripts/methylation_silver.py"
        both = ["run=true", "readback=true"]
        for event, change, fail, expected in [
            ("workflow_dispatch", "", "", both),
            ("pull_request", "other.py", "", []),
            ("pull_request", converter, "", both),
            ("pull_request", reader, "", ["readback=true"]),
            ("pull_request", "", reader, None),
            ("pull_request", "", converter, None),
        ]:
            with (
                self.subTest(event=event, change=change, fail=fail),
                tempfile.TemporaryDirectory() as tmp,
            ):
                output = Path(tmp) / "outputs"
                output.touch()
                done = subprocess.run(
                    ["bash", "-c", git + textwrap.dedent(selector)],
                    cwd=tmp,
                    env={
                        "GITHUB_EVENT_NAME": event,
                        "CHANGE": change,
                        "FAIL": fail,
                        "GITHUB_OUTPUT": str(output),
                    },
                    check=False,
                    timeout=10,
                    capture_output=True,
                )
                self.assertEqual(done.returncode == 0, expected is not None)
                self.assertEqual(output.read_text().splitlines(), expected or [])
        step = workflow.split("id: methylation-public\n", 1)[1].split("\n      - ", 1)[0]
        self.assertIn("if: steps.methylation.outputs.readback == 'true'", step)
        self.assertIn("receive.py", step)


class TestReceived(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "GITHUB_SHA": "a" * 40,
                    "GITHUB_RUN_ID": "25",
                    "GITHUB_RUN_ATTEMPT": "2",
                    "RUNNER_TEMP": self.temp,
                },
                clear=True,
            )
        )
        self.record = receive.lake.received_methylation()
        self.file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "plan.json"
        self.enterContext(patch.object(receive, "PLAN", self.file))
        self.file.write_text(json.dumps({"received_methylation": self.record}))
        self.proof = json.loads((receive.DIRECTORY / "publication-receiving.json").read_bytes())
        self.expected = self.proof["publication"]["remote_qualification"]["query"]
        self.hosted = self.enterContext(patch.object(receive.projection, "hosted"))
        self.metadata = self.enterContext(patch.object(receive, "verify_metadata"))
        self.prefix = self.enterContext(patch.object(receive, "prefix", return_value=b"PAR1"))
        self.read = self.enterContext(
            patch.object(receive.projection, "query", return_value=self.expected)
        )
        self.controls = receive.read_controls
        self.index = self.enterContext(patch.object(receive, "read_controls", return_value=50))

    def test_fixed_reader_and_minimized_result(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(receive.main(), 0)
        result = json.loads(output.getvalue())
        self.hosted.assert_called_once_with()
        self.metadata.assert_called_once_with(self.record["objects"], self.record["hub_revision"])
        self.prefix.assert_called_once()
        self.assertIn(
            "/resolve/" + self.record["hub_revision"] + "/", self.prefix.call_args.args[0]
        )
        self.assertEqual(self.prefix.call_args.args[2], 4)
        self.read.assert_called_once()
        args, kwargs = self.read.call_args
        folder = Path(kwargs["temporary"])
        self.assertTrue(folder.is_relative_to(Path(self.temp)))
        self.assertFalse(folder.exists())
        self.assertIs(kwargs["remote"], True)
        self.assertEqual(
            args[0],
            [
                self.record["table_uris"][name]
                for name in ("features", "sample_metadata", "feature_entity_map")
            ],
        )
        self.index.assert_called_once_with(
            self.record["source_index_uri"],
            self.record["table_uris"]["sample_metadata"],
            str(folder),
        )
        self.assertEqual(result["objects_verified"], 8)
        self.assertEqual(result["source_index_rows"], 50)
        self.assertEqual(result["table_dataset_id"], "GSE299394")
        self.assertEqual(result["source_sha256"], receive.projection.DIGEST)
        self.assertEqual(result["query"], self.expected)
        self.assertEqual(result["run_id"], "25")
        self.assertEqual(result["attempt"], "2")
        self.assertEqual(result["revision"], "a" * 40)
        self.assertEqual(result["range_response"], 206)
        self.assertEqual(result["plan_sha256"], hashlib.sha256(self.file.read_bytes()).hexdigest())
        self.assertTrue(result["readback_verified"])
        self.assertFalse(result["participant_measurements"])
        self.assertFalse(result["scientific_admission"])

    @staticmethod
    def public_samples():
        source = receive.projection.public_source(receive.projection.ms.plan())
        return receive.projection.matrix.samples(
            source, ["GPL21145"], [[i, i + 17] for i in range(17)]
        )

    def test_exact_public_sample_linkage(self):
        samples = self.public_samples()
        path = Path(self.temp) / "samples.parquet"
        with duckdb.connect() as db:
            for valid in (samples, samples.take(list(reversed(range(17))))):
                pq.write_table(valid, path)
                receive.check_sample_scope(db, str(path))

    def test_read_controls_requires_pairs_before_index(self):
        samples = self.public_samples()
        sample_path = Path(self.temp) / "samples.parquet"
        index_path = Path(self.temp) / "index.parquet"
        index = receive.projection.source_index(receive.projection.ms.plan())
        pq.write_table(index, index_path)
        # Use real local Parquet queries and skip only HTTP extension setup.
        with duckdb.connect() as db, patch.object(duckdb, "connect") as connect:
            remote = connect.return_value.__enter__.return_value
            remote.read_parquet.side_effect = db.read_parquet
            pq.write_table(samples, sample_path)
            self.assertEqual(self.controls(str(index_path), str(sample_path), self.temp), 50)
            remote.read_parquet.reset_mock()
            pq.write_table(samples.take([0] * 17), sample_path)
            with self.assertRaisesRegex(ValueError, "Different public sample linkage"):
                self.controls(str(index_path), str(sample_path), self.temp)
            remote.read_parquet.assert_called_once_with(str(sample_path))

    def test_changed_public_sample_table(self):
        pa = receive.projection.pa
        samples = self.public_samples()

        def change(name, values, dtype=None):
            index = samples.schema.get_field_index(name)
            return samples.set_column(
                index, name, pa.array(values, type=dtype or samples.schema.field(name).type)
            )

        positions = samples["source_columns"].to_pylist()
        swapped = [[2, 20], [3, 19], *positions[2:]]
        cases = {
            "missing fields": samples.select(["dataset_id", "source_sha256"]),
            "extra field": samples.append_column("extra", pa.nulls(17, pa.string())),
            "missing row": samples.slice(1),
            "extra row": samples.take([*range(17), 0]),
            "duplicate row": samples.take([0, *range(16)]),
            "case": change("dataset_id", ["gse299394"] * 17),
            "source": change("source_sha256", ["a" * 64] * 17),
            "ID": change("sample_id", samples["sample_id"].to_pylist()[::-1]),
            "platform": change("platform", ["unknown"] * 17),
            "status": change("linkage", ["unpaired_column"] * 17),
            "partners": change("source_columns", swapped),
            "channel order": change("source_columns", [[19, 2], *positions[1:]]),
            "duplicate position": change("source_columns", [[2, 20], *positions[1:]]),
            "null position": change("source_columns", [[2, None], *positions[1:]]),
            "column type": change("source_columns", positions, pa.list_(pa.int64())),
            **{k: change(k, ["x"] + [None] * 16) for k in ("tissue", "condition", "batch")},
        }
        path = Path(self.temp) / "samples.parquet"
        with duckdb.connect() as db:
            for name, table in cases.items():
                with self.subTest(case=name):
                    pq.write_table(table, path)
                    with self.assertRaises(ValueError):
                        receive.check_sample_scope(db, str(path))

    def test_exact_index_in_duckdb(self):
        table = receive.projection.source_index(receive.projection.ms.plan())
        with duckdb.connect() as db:
            for index, data in enumerate([table, table.slice(1), table.take([0] * 50)]):
                path = Path(self.temp) / f"example-{index}.parquet"
                pq.write_table(data, path, compression="zstd")
                if index == 0:
                    self.assertEqual(receive.check_index(db, str(path)), 50)
                else:
                    with self.assertRaisesRegex(ValueError, "Different public index"):
                        receive.check_index(db, str(path))

    def test_no_transfer_for_modified_or_inconsistent_destinations(self):
        self.file.write_text('{"received_methylation":{},"received_methylation":null}')
        with self.assertRaisesRegex(ValueError, "Repeated JSON key"):
            receive.check()
        self.file.write_text(json.dumps({"received_methylation": None}))
        with self.assertRaisesRegex(ValueError, "Missing or inconsistent"):
            receive.check()
        changes = [
            ("dataset_id", "GSE299394"),
            ("modality", "unexpected"),
            ("status", "planned"),
            ("source_release_id", "other"),
            ("source_manifest_sha256", "0" * 64),
            ("receipt_path", "other.json"),
            ("source_index_uri", "other.parquet"),
            ("table_uris", {**self.record["table_uris"], "features": "other.parquet"}),
            ("hub_revision", "main"),
            ("objects", self.record["objects"][:-1]),
            ("normalization_id", "other"),
            ("receipt_sha256", "0" * 64),
            ("publication_run_id", False),
            ("joined_rows", float(self.record["joined_rows"])),
            ("technical_keys", 17.0),
            ("publication_verified", False),
            ("remote_read_verified", False),
            ("participant_measurements", True),
            ("scientific_admission", True),
            ("fresh_execution", True),
        ]
        self.assertEqual(set(self.record), {key for key, _ in changes})
        changes.append(("unreviewed_extra", "unexpected"))
        for name, value in changes:
            entry = self.record | {name: value}
            self.file.write_text(json.dumps({"received_methylation": entry}))
            with self.subTest(field=name):
                with self.assertRaisesRegex(ValueError, "inconsistent"):
                    receive.check()
                # Simulate the producer and its own resolver sharing the same mistake.
                with (
                    patch.object(receive.lake, "received_methylation", return_value=entry),
                    self.assertRaisesRegex(ValueError, "Unreviewed publication"),
                ):
                    receive.check()
        self.file.unlink()
        self.file.symlink_to(receive.DIRECTORY / "publication-receiving.json")
        with self.assertRaisesRegex(ValueError, "Invalid plan"):
            receive.check()
        self.metadata.assert_not_called()
        self.prefix.assert_not_called()
        self.read.assert_not_called()
        self.index.assert_not_called()

    def test_both_dry_checks_match_their_published_digests(self):
        first = self.proof["publication"]
        repeat = self.proof["recheck"]
        again = {k: v for k, v in first.items() if k not in repeat["publication_omissions"]}
        again.update(repeat["publication_changes"])
        # The first dry run had an empty destination. The second already
        # included verification of the occupied release.
        for run, final in [(self.proof["producer"], first), (repeat, again)]:
            dry = {k: v for k, v in final.items() if k not in {"strict_gate", "dry_receipt_sha256"}}
            if final is first:
                for field in (
                    "hub_commit",
                    "hub_commit_url",
                    "remote_qualification",
                    "remote_objects",
                ):
                    del dry[field]
                dry["status"] = "dry_run_verified"
            raw = (json.dumps(dry, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), final["dry_receipt_sha256"])
            self.assertEqual(
                final["dry_receipt_sha256"], run["artifacts"][1]["members"]["dry-run.json"]
            )

    def test_noninteger_result_rejected(self):
        self.read.return_value = {**self.expected, "technical_keys": 17.0}
        with self.assertRaisesRegex(ValueError, "Different grouped query"):
            receive.check()
        self.read.return_value = self.expected
        self.index.return_value = 50.0
        with self.assertRaisesRegex(ValueError, "Different file count"):
            receive.check()

    def test_fail_closed_and_no_exception_text(self):
        with (
            patch.object(receive.lake, "received_methylation", return_value=None),
            self.assertRaisesRegex(ValueError, "Missing or inconsistent"),
        ):
            receive.check()
        with (
            patch.object(receive, "prefix", return_value=b"----"),
            self.assertRaisesRegex(ValueError, "Different Parquet"),
        ):
            receive.check()
        self.read.assert_not_called()
        with (
            patch.object(
                receive.projection, "query", return_value={**self.expected, "joined_rows": 1}
            ),
            self.assertRaisesRegex(ValueError, "Different grouped query"),
        ):
            receive.check()
        self.index.return_value = 49
        with self.assertRaisesRegex(ValueError, "Different file count"):
            receive.check()
        self.read.side_effect = RuntimeError("PRIVATE_REDIRECT")
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            self.assertEqual(receive.main(), 1)
        self.assertEqual(
            json.loads(output.getvalue()),
            {"readback_verified": False, "failure_type": "RuntimeError"},
        )
        self.assertFalse(list(Path(self.temp).iterdir()))


if __name__ == "__main__":
    unittest.main()
