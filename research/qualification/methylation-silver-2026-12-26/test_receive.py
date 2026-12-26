"""Check the fixed read-only receiver without opening a network connection."""

import contextlib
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
        self.hosted = self.enterContext(patch.object(receive.projection, "hosted"))
        self.metadata = self.enterContext(patch.object(receive, "verify_metadata"))
        self.prefix = self.enterContext(patch.object(receive, "prefix", return_value=b"PAR1"))
        self.read = self.enterContext(
            patch.object(receive.projection, "query", return_value=self.record["query"])
        )
        self.index = self.enterContext(patch.object(receive, "read_index", return_value=50))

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
        self.index.assert_called_once_with(self.record["table_uris"]["source_index"], str(folder))
        self.assertEqual(result["objects_verified"], 8)
        self.assertEqual(result["source_index_rows"], 50)
        self.assertEqual(result["query"], self.record["query"])
        self.assertEqual(result["run_id"], "25")
        self.assertEqual(result["attempt"], "2")
        self.assertEqual(result["revision"], "a" * 40)
        self.assertEqual(result["range_response"], 206)
        self.assertTrue(result["readback_verified"])
        self.assertFalse(result["participant_measurements"])
        self.assertFalse(result["scientific_admission"])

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

    def test_noninteger_result_rejected(self):
        self.read.return_value = {**self.record["query"], "technical_keys": 17.0}
        with self.assertRaisesRegex(ValueError, "Different grouped query"):
            receive.check()
        self.read.return_value = self.record["query"]
        self.index.return_value = 50.0
        with self.assertRaisesRegex(ValueError, "Different file count"):
            receive.check()

    def test_fail_closed_and_no_exception_text(self):
        with (
            patch.object(receive.lake, "received_methylation", return_value=None),
            self.assertRaisesRegex(ValueError, "Missing receipt"),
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
                receive.projection, "query", return_value={**self.record["query"], "joined_rows": 1}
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
