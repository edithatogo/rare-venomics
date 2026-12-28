"""Gold index validation, complete-family receiving and typed storage boundaries."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import gold_result_index as gold  # noqa: E402


def fixture_task(receiver="vit", status="ready"):
    names = (
        ["excluded-features.csv", "feature-response.csv", "receipt.json"]
        if receiver == "vit"
        else [
            "bothrops/results.json",
            "t06/excluded-features.csv",
            "t06/feature-response.csv",
            "t06/receipt.json",
            "v01/results.json",
        ]
    )
    payloads = {name: (name + "\n").encode() for name in names}
    outputs = [
        {"path": name, "size_bytes": len(raw), "sha256": gold.ep.digest(raw)}
        for name, raw in sorted(payloads.items())
    ]
    software = {"files": {}, "runtime": {"python": "3.15.2"}}
    inputs = [
        {
            "repo_id": gold.ep.HUB_REPOSITORY,
            "revision": "a" * 40,
            "path": "bronze/fixed.csv",
            "size_bytes": 1,
            "sha256": "b" * 64,
        }
    ]
    qualification = {
        "lane": receiver,
        "original_freeze_sha256": gold.vreq.ORIGINAL_FREEZES[receiver],
        "execution_addendum_sha256": "c" * 64,
        "new_scientific_freeze": False,
    }
    binding = {
        "consumer": receiver,
        "tier": "confirmatory_frozen",
        "admission_scope": "existing_frozen_replay_only",
        "input_objects_sha256": gold.digest(inputs),
        "software_sha256": gold.digest(software),
        "protocol_sha256": gold.vreq.ORIGINAL_FREEZES[receiver],
        "parameters_sha256": "d" * 64,
        "historical_contract_sha256": "e" * 64,
        "execution_qualification": qualification,
    }
    return {
        "consumer": receiver,
        "cell_id": gold.digest(binding),
        "binding": binding,
        "software": software,
        "inputs": inputs,
        "expected_outputs": outputs,
        "status": status,
        "reason_codes": ["qualification_held"] if status == "held" else [],
        "n1_revision": "f" * 40,
        "numerical_protocol_sha256": "0" * 64,
    }, payloads


def fixture_receipt(task, status="passed", attempt="attempt-1"):
    expected = len(task["expected_outputs"])
    complete = status in gold.SUCCESS
    return {
        "schema_version": 1,
        "record_type": "scientific_family_attempt",
        "consumer": task["consumer"],
        "cell_id": task["cell_id"],
        "binding": task["binding"],
        "source_revision": "1" * 40,
        "attempt_id": attempt,
        "status": status,
        "family": {
            "expected": expected,
            "complete": expected if complete else 0,
            "held": expected if status in {"held", "missing"} else 0,
            "failed": expected if status == "failed" else 0,
            "null": 0,
            "unit": "registered_output_objects",
        },
        "outputs": task["expected_outputs"] if complete else [],
        "output_family_sha256": gold.digest(task["expected_outputs"]) if complete else None,
        "fresh_numerical_execution": status == "passed",
        "scientific_admission": False,
        "reason_codes": [] if complete else ["held_by_scientific_gate"],
        "result_scope": "verified_frozen_replay" if complete else "unexecuted",
        "provider_verification": "fixed_workflow_source_and_complete_family",
        "workflow_run_id": 23 if complete else None,
        "workflow_run_attempt": 1 if complete else None,
        "strict_run_id": 24,
        "strict_run_attempt": 1,
        "artifact_archive_sha256": "9" * 64,
        "provider_artifact": {
            "artifact_id": 33,
            "artifact_name": (
                ("venomics-vit-results" if task["consumer"] == "vit" else "venomics-first-results")
                + "-"
                + "1" * 40
                + "-23"
            ),
            "size_bytes": 64,
            "sha256": "9" * 64,
            "created_at": "2026-12-19T01:30:00Z",
            "run_started_at": "2026-12-19T01:00:00Z",
            "workflow_run_id": 23,
            "workflow_run_attempt": 1,
        },
    }


def fixture_plan(tasks, execution_enabled=False):
    content = {
        "schema_version": 1,
        "record_type": "fixed_scientific_plan",
        "source_revision": "1" * 40,
        "orchestration_run_id": 25,
        "orchestration_run_attempt": 1,
        "execution_enabled": execution_enabled,
        "execute_frozen_replays_requested": execution_enabled,
        "metadata_plan_sha256": "2" * 64,
        "scientific_admission": False,
        "scope": "existing_frozen_replays_and_explicit_unregistered_holds",
        "tasks": tasks,
        "held_factorial_cells": [],
        "registered_family_count": len(tasks),
        "ready_family_count": sum(task["status"] == "ready" for task in tasks),
    }
    return {**content, "payload_sha256": gold.digest(content)}


def write_family(directory, payloads):
    directory.mkdir(parents=True)
    for name, raw in payloads.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)


class Schema:
    def __init__(self, fields, metadata):
        self.fields, self.metadata = fields, metadata

    def equals(self, other, check_metadata=True):
        return self.fields == other.fields and (
            not check_metadata or self.metadata == other.metadata
        )


class Table:
    def __init__(self, rows, schema):
        self.rows, self.schema, self.num_rows = rows, schema, len(rows)

    def to_pylist(self):
        return self.rows


def arrow_boundary_double():
    """Unit-test IO double; the workflow separately exercises actual PyArrow Parquet."""
    pa = SimpleNamespace(
        field=lambda name, kind, nullable: (name, kind, nullable),
        schema=lambda fields, metadata: Schema(fields, metadata),
        int32=lambda: "int32",
        int64=lambda: "int64",
        string=lambda: "string",
        bool_=lambda: "bool",
        Table=SimpleNamespace(from_pylist=lambda rows, schema: Table(rows, schema)),
        __version__=gold.PYARROW_VERSION,
    )

    def write_table(table, stream, **_kwargs):
        stream.write(b"PAR1" + gold.ep.canonical(table.rows) + b"PAR1")

    def read_table(path):
        raw = Path(path).read_bytes()
        return Table(json.loads(raw[4:-4]), gold.arrow_schema(pa))

    pq = SimpleNamespace(write_table=write_table, read_table=read_table)

    def parquet_file(path):
        table = pq.read_table(path)
        metadata = SimpleNamespace(
            num_rows=table.num_rows,
            num_row_groups=1,
            row_group=lambda _number: SimpleNamespace(
                num_rows=table.num_rows, total_byte_size=Path(path).stat().st_size
            ),
        )
        return SimpleNamespace(schema_arrow=table.schema, metadata=metadata, read=lambda: table)

    pq.ParquetFile = parquet_file
    return pa, pq


class GoldResultIndexTests(unittest.TestCase):
    def setUp(self):
        self.task, self.payloads = fixture_task()
        self.receipt = fixture_receipt(self.task)
        self.row = gold.row_for_receipt(self.receipt)

    def test_source_closure_includes_both_freezes_and_complete_historical_families(self):
        paths = gold.source_paths(ROOT)
        self.assertEqual(paths, tuple(sorted(set(paths))))
        self.assertTrue(set(gold.CODE) <= set(paths))
        self.assertIn("scripts/dense_encoder.py", paths)
        self.assertIn("scripts/graphrag_snapshot.py", paths)
        self.assertIn(
            "research/qualification/silver-multimodality-2026-12-26/verify_public_keys.py", paths
        )
        self.assertIn(".github/workflows/venomics-vit-results.yml", paths)
        self.assertIn("research/analyses/venomics-first-results-2026-12-11/v01/n1.json", paths)
        for lane, count in gold.CONSUMERS.items():
            release = str(gold.vreq.LANES[lane]["release"])
            self.assertEqual(sum(name.startswith(release + "/payloads/") for name in paths), count)

    def test_typed_row_complete_denominator_and_scope(self):
        self.assertEqual(gold.validate_row(self.row), self.row)
        self.assertEqual(
            gold.row_for_receipt(fixture_receipt(self.task, "cached"))["fresh_numerical_execution"],
            False,
        )
        for status in ("held", "failed", "missing"):
            row = gold.row_for_receipt(fixture_receipt(self.task, status))
            self.assertIsNone(row["output_family_sha256"])
            self.assertEqual(row["complete_outputs"], 0)
        mutations = {
            "schema_version": True,
            "consumer": "arbitrary-script",
            "tier": "exploratory",
            "status": "metadata_passed",
            "attempt_id": "../bad",
            "binding_sha256": "a" * 64,
            "source_revision": "main",
            "complete_outputs": 2,
            "expected_outputs": 4,
            "workflow_run_id": 0,
            "workflow_run_attempt": True,
            "fresh_numerical_execution": False,
            "receipt_path": "elsewhere.json",
            "reason_codes_json": '["not_complete"]',
            "output_family_sha256": "invalid",
        }
        for key, value in mutations.items():
            with self.subTest(key=key), self.assertRaises((ValueError, KeyError)):
                gold.validate_row({**self.row, key: value})
        held = gold.row_for_receipt(fixture_receipt(self.task, "held"))
        for delta in (
            {"output_family_sha256": "a" * 64},
            {"fresh_numerical_execution": True},
            {"reason_codes_json": "[]"},
            {"workflow_run_id": False},
            {"held_outputs": -1},
            {"reason_codes_json": '[ "hold" ]'},
        ):
            with self.assertRaises(ValueError):
                gold.validate_row({**held, **delta})
        with self.assertRaises(ValueError):
            gold.validate_row({"execution_scope": "metadata_only", "status": "passed"})

    def test_source_oracle_denominator_is_closed(self):
        expected = {row["path"]: row for row in self.task["expected_outputs"]}
        with mock.patch.object(gold.vreq, "historical_outputs", return_value=expected):
            self.assertEqual(gold.expected_outputs("vit"), self.task["expected_outputs"])
            with self.assertRaises(ValueError):
                gold.expected_outputs("first-results")
        with self.assertRaises(ValueError):
            gold.expected_outputs("other")
        arrow = SimpleNamespace(__version__=gold.PYARROW_VERSION)
        with mock.patch.object(gold.importlib, "import_module", side_effect=[arrow, "parquet"]):
            self.assertEqual(gold.arrow_libraries(), (arrow, "parquet"))
        with mock.patch.object(
            gold.importlib, "import_module", return_value=SimpleNamespace(__version__="unqualified")
        ):
            with self.assertRaises(ValueError):
                gold.arrow_libraries()

    def test_parquet_boundary_schema_hash_and_logical_order(self):
        pa, pq = arrow_boundary_double()
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(gold, "arrow_libraries", return_value=(pa, pq)),
        ):
            path = Path(tmp) / gold.INDEX_NAME
            receipt = gold.write_index([self.row], path)
            self.assertEqual(receipt["rows"], 1)
            self.assertEqual(
                gold.read_index(path, receipt["sha256"], receipt["size_bytes"]), [self.row]
            )
            with self.assertRaises(ValueError):
                gold.write_index([self.row], path)
            with self.assertRaises(ValueError):
                gold.write_index([], Path(tmp) / "empty.parquet")
            with self.assertRaises(ValueError):
                gold.write_index([self.row, self.row], Path(tmp) / "duplicates.parquet")
            with self.assertRaises(ValueError):
                gold.read_index(path, "0" * 64, receipt["size_bytes"])
            with self.assertRaises(ValueError):
                gold.read_index(path, receipt["sha256"], True)
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                gold.read_index(path, receipt["sha256"], receipt["size_bytes"])

    def test_parquet_reader_rejects_schema_and_row_denominator(self):
        pa, pq = arrow_boundary_double()
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(gold, "arrow_libraries", return_value=(pa, pq)),
        ):
            path = Path(tmp) / gold.INDEX_NAME
            raw = b"PAR1testPAR1"
            path.write_bytes(raw)
            pin = gold.ep.digest(raw)
            schema = gold.arrow_schema(pa)
            other = copy.deepcopy(self.row)
            other["attempt_id"] = "attempt-2"
            other["receipt_path"] = f"receipts/{other['cell_id']}/attempt-2.json"
            bad_tables = [
                Table([self.row], Schema([], {})),
                Table([], schema),
                Table([self.row] * (gold.MAX_ROWS + 1), schema),
                Table([self.row, self.row], schema),
                Table([other, self.row], schema),
            ]
            for table in bad_tables:
                with (
                    mock.patch.object(pq, "read_table", return_value=table),
                    self.assertRaises(ValueError),
                ):
                    gold.read_index(path, pin, len(raw))

    def test_parquet_metadata_blocks_expansion_before_materializing_any_table(self):
        pa, pq = arrow_boundary_double()
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(gold, "arrow_libraries", return_value=(pa, pq)),
        ):
            path = Path(tmp) / "metadata.parquet"
            path.write_bytes(b"bounded compressed bytes")
            digest = gold.ep.digest(path.read_bytes())
            read = mock.Mock()
            for rows, groups, group_rows, size in (
                (gold.MAX_ROWS + 1, 1, 1, 1),
                (1, gold.MAX_ROWS + 1, 1, 1),
                (1, 1, 1, gold.MAX_INDEX_DECODED_BYTES + 1),
                (2, 1, 1, 1),
                (1, 1, 0, 1),
                (1, 1, 1, 0),
            ):
                metadata = SimpleNamespace(
                    num_rows=rows,
                    num_row_groups=groups,
                    row_group=lambda _number, group_rows=group_rows, size=size: SimpleNamespace(
                        num_rows=group_rows, total_byte_size=size
                    ),
                )
                file = SimpleNamespace(
                    metadata=metadata, schema_arrow=gold.arrow_schema(pa), read=read
                )
                with (
                    mock.patch.object(pq, "ParquetFile", return_value=file),
                    self.assertRaises(ValueError),
                ):
                    gold.read_index(path, digest, path.stat().st_size)
                read.assert_not_called()

    def test_complete_bytes_not_approval_flags_establish_result_receiving(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(gold, "expected_outputs", return_value=self.task["expected_outputs"]),
        ):
            family = Path(tmp) / "family"
            write_family(family, self.payloads)
            self.assertEqual(gold.validate_receipt(self.receipt, self.task, family), self.row)
            for delta in (
                {"schema_version": True},
                {"artifact_archive_sha256": "0" * 64},
                {"strict_run_attempt": True},
                {"scientific_admission": True},
                {"cell_id": "a" * 64},
                {"outputs": self.receipt["outputs"][:-1]},
                {"output_family_sha256": "b" * 64},
                {"result_scope": "new_science"},
                {"provider_verification": True},
            ):
                with self.assertRaises(ValueError):
                    gold.validate_receipt({**self.receipt, **delta}, self.task, family)
            with self.assertRaises(ValueError):
                gold.validate_receipt(self.receipt, {**self.task, "status": "held"}, family)
            with self.assertRaises(ValueError):
                gold.validate_receipt(self.receipt, self.task, None)
            (family / "extra.txt").write_bytes(b"extra")
            with self.assertRaises(ValueError):
                gold.validate_receipt(self.receipt, self.task, family)
            (family / "extra.txt").unlink()
            first = family / self.task["expected_outputs"][0]["path"]
            first.write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                gold.validate_receipt(self.receipt, self.task, family)
            held = fixture_receipt(self.task, "held")
            with self.assertRaises(ValueError):
                gold.validate_receipt({**held, "outputs": self.receipt["outputs"]}, self.task, None)

    def test_export_inventory_retains_attempts_and_rejects_mutation(self):
        pa, pq = arrow_boundary_double()
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(gold, "arrow_libraries", return_value=(pa, pq)),
            mock.patch.object(gold, "expected_outputs", return_value=self.task["expected_outputs"]),
        ):
            root = Path(tmp)
            family = root / "family"
            write_family(family, self.payloads)
            failed = fixture_receipt(self.task, "failed", "attempt-0")
            export = root / "export"
            manifest = gold.write_export(
                fixture_plan([self.task], execution_enabled=True),
                [
                    {"receipt": failed, "family_dir": None},
                    {"receipt": self.receipt, "family_dir": family},
                ],
                export,
            )
            self.assertEqual(manifest["index"]["status_counts"]["failed"], 1)
            self.assertEqual(manifest["index"]["status_counts"]["passed"], 1)
            self.assertEqual(gold.validate_export(export, source_revision="1" * 40), manifest)
            for i, tasks in enumerate(
                ([self.task, fixture_task("first-results")[0]], [self.task, self.task])
            ):
                with self.assertRaisesRegex(ValueError, "task coverage"):
                    gold.write_export(
                        fixture_plan(tasks, execution_enabled=True),
                        [{"receipt": failed}],
                        root / f"partial-{i}",
                    )
            with self.assertRaisesRegex(ValueError, "disabled"):
                gold.write_export(
                    fixture_plan([self.task]),
                    [{"receipt": self.receipt, "family_dir": family}],
                    root / "disabled",
                )
            with self.assertRaises(ValueError):
                gold.validate_export(export, source_revision="2" * 40)
            with self.assertRaises(ValueError):
                gold.write_export(fixture_plan([self.task]), [], root / "empty")
            with self.assertRaises(ValueError):
                gold.write_export(fixture_plan([self.task]), [{"receipt": self.receipt}], export)
            extra = export / "unregistered.json"
            extra.write_text("{}")
            with self.assertRaises(ValueError):
                gold.validate_export(export)
            extra.unlink()
            receipt_path = export / self.row["receipt_path"]
            receipt_path.write_text("{}")
            with self.assertRaises(ValueError):
                gold.validate_export(export)

    def test_file_boundaries_reject_links_and_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "valid.json").write_text('{"value":1}')
            self.assertEqual(gold.strict(root / "valid.json"), {"value": 1})
            (root / "link.json").symlink_to(root / "valid.json")
            with self.assertRaises(ValueError):
                gold.file_record(root, "link.json")
            with mock.patch.object(
                Path, "stat", return_value=SimpleNamespace(st_size=gold.MAX_BYTES + 1)
            ):
                with mock.patch.object(gold, "regular", return_value=root / "valid.json"):
                    with self.assertRaises(ValueError):
                        gold.file_record(root, "valid.json")
