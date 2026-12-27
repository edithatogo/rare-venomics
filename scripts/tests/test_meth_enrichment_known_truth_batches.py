#!/usr/bin/env python3
"""Engineering controls for fixed EN07 assembly; these fixtures are not native evidence."""

# SPDX-FileCopyrightText: Rare Venomics contributors
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import copy
import tempfile
import unittest
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from unittest.mock import patch

import meth_enrichment_known_truth_batches as batches

# Independently stated frozen cells, including literal boundary case IDs.
CELLS = (
    ("balanced-null-threshold", "1", "1", "threshold", 512),
    ("density-null-threshold", "2", "1", "threshold", 512),
    ("shared-null-threshold", "3", "1", "threshold", 512),
    ("combined-null-threshold", "4", "1", "threshold", 512),
    ("combined-null-top", "4", "1", "top", 512),
    ("combined-weak-threshold", "4", "2", "threshold", 128),
    ("combined-strong-threshold", "4", "5", "threshold", 128),
    ("combined-weak-top", "4", "2", "top", 128),
    ("combined-strong-top", "4", "5", "top", 128),
)
TERMS = (
    "block-01",
    "block-02",
    "block-03",
    "block-04",
    "block-05",
    "block-06",
    "block-07",
    "block-08",
    "overlap",
    "high",
    "low",
)
ENVIRONMENT = {
    "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
    "GITHUB_REPOSITORY_ID": "1234",
    "GITHUB_SHA": "1" * 40,
    "EN07_EVENT_HEAD_SHA": "2" * 40,
    "GITHUB_RUN_ID": "5678",
    "GITHUB_RUN_ATTEMPT": "1",
    "REFERENCE_IMAGE": "bioconductor/bioconductor_docker@sha256:"
    "67ab741591c5cd068f8993ca5f0371794c300da9cc5e0b3b2c1c90c9058e4c6f",
}


def table(header: Iterable[str], rows: Iterable[Iterable[str]]) -> bytes:
    return ("\t".join(header) + "\n" + "".join("\t".join(row) + "\n" for row in rows)).encode()


def expected_plan() -> list[tuple[str, ...]]:
    result: list[tuple[str, ...]] = []
    for replicate in range(1, 513):
        for name, layout, effect, selector, count in CELLS:
            if replicate <= count:
                result.append(
                    (
                        f"{name}--{replicate:04d}",
                        name,
                        layout,
                        effect,
                        selector,
                        str(replicate),
                    )
                )
    return result


def manifest(files: batches.NativeFiles) -> None:
    files["sha256sums.txt"] = "".join(
        f"{batches.digest(value)}  {name}\n"
        for name, value in sorted(files.items())
        if name != "sha256sums.txt"
    ).encode()


def fixture_files(index: int, identity: batches.Metadata) -> batches.NativeFiles:
    plan = expected_plan()
    owned = [row for row in plan if int(row[5]) in range(index + 1, 513, 8)]
    # Unparsed scientific tables are conspicuously invented. The real Rust
    # scientific receiver is never replaced by this execution-contract fixture.
    files = {name: b"invented_engineering_fixture\n" for name in batches.COMMON_FILES}
    files["packages.tsv"] = table(
        ("package", "version"),
        (
            ("missMethyl", "1.44.0"),
            ("BiasedUrn", "2.0.12"),
            ("limma", "3.66.0"),
            ("org.Hs.eg.db", "3.22.0"),
        ),
    )
    for name in ("flat", "mapped", "pwf", "gsameth"):
        files[f"native-function-{name}.R"] = f"# invented {name} fixture\n".encode()
    functions = {
        name: batches.digest(files[f"native-function-{name}.R"])
        for name in ("flat", "mapped", "pwf", "gsameth")
    }
    files["native-functions.tsv"] = table(("name", "sha256"), functions.items())
    files["planned.tsv"] = table(batches.PLAN_HEADER, plan)
    files["planned-results.tsv"] = table(
        ("case_id", "set_id"),
        ((row[0], term) for row in plan for term in TERMS),
    )
    files["assigned-cases.tsv"] = table(batches.PLAN_HEADER, owned)
    files["assigned-results.tsv"] = table(
        ("case_id", "set_id"),
        ((row[0], term) for row in owned for term in TERMS),
    )
    genes = [str(1000 + i) for i in range(128)]
    files["identities.tsv"] = table(
        ("ordinal", "gene", "symbol"),
        ((str(i + 1), gene, f"INVENTED{i + 1}") for i, gene in enumerate(genes)),
    )
    data: dict[str, list[tuple[str, ...]]] = {name: [] for name in batches.DYNAMIC_HEADERS}
    for number, row in enumerate(owned):
        case = row[0]
        status = (
            ("computed", "native_error", "undefined_native")[number]
            if number < 3
            else "budget_not_run"
        )
        reason = "none" if status == "computed" else "invented_failure"
        if status == "budget_not_run":
            reason = "prespecified_540_second_soft_budget"
        else:
            data["selected.tsv"].append((case, "cg00000001"))
            data["truth-genes.tsv"].extend(
                (case, gene, "TRUE", "8", "8", "1", "0.050000000000000003") for gene in genes
            )
        data["case-status.tsv"].append(
            (
                case,
                "0" if status == "budget_not_run" else "1",
                status,
                reason,
            )
        )
        values = (
            ("NA",) * 6
            if status == "budget_not_run"
            else (
                "1.0000000000000000",
                "1",
                "1",
                "1.0000000000000002",
                "0.00010000000000000001",
                "0.0011000000000000001",
            )
        )
        data["native-results.tsv"].extend(
            (case, term, "64" if term in ("high", "low") else "16", *values, status)
            for term in TERMS
        )
    for name, header in batches.DYNAMIC_HEADERS.items():
        files[name] = table(header, data[name])
    metadata: batches.Metadata = {
        "schema": "meth-enrichment-known-truth-v1",
        "planned_cases": "3072",
        "planned_set_results": "33792",
        "soft_budget_seconds": "540",
        "outer_budget_seconds": "600",
        "generator_sha256": identity["generator_sha256"],
        "launcher_sha256": identity["launcher_sha256"],
        "R_version": "4.5.2",
        "org_Hs_eg_db_sqlite_sha256": "a" * 64,
        "native_calls": "3",
        "native_computed": "1",
        "execution_mode": "disjoint_batch",
        "batch_index": str(index),
        "batch_count": "8",
        "partition_rule": "replicate_minus_one_modulo_8",
        "assigned_cases": "384",
        "assigned_set_results": "4224",
        "budget_scope": "per_native_R_invocation",
        **dict.fromkeys(batches.HOLDS, "false"),
    }
    files["metadata.tsv"] = table(("key", "value"), metadata.items())
    manifest(files)
    return files


class FixedBatchAssemblyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.collection_directory = self.directory / "collection"
        self.output_directory = self.directory / "assembled"
        self.collection_directory.mkdir()
        self.environment = patch.dict("os.environ", ENVIRONMENT)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.identity = batches.expected_identity()
        self.files = [fixture_files(index, self.identity) for index in range(8)]
        native: batches.JsonObject = {
            "R_version": "4.5.2",
            "packages": {
                "missMethyl": "1.44.0",
                "BiasedUrn": "2.0.12",
                "limma": "3.66.0",
                "org.Hs.eg.db": "3.22.0",
            },
            "functions": {
                name: batches.digest(self.files[0][f"native-function-{name}.R"])
                for name in ("flat", "mapped", "pwf", "gsameth")
            },
            "org_Hs_eg_db_sqlite_sha256": "a" * 64,
            "installed_packages_sha256": "b" * 64,
            "repositories_sha256": "c" * 64,
        }
        self.anchor: batches.JsonObject = {
            "schema": "meth-enrichment-known-truth-native-anchor-v1",
            "identity": copy.deepcopy(self.identity),
            "native": native,
        }
        anchor_bytes = batches.canonical_json(self.anchor)
        self.collection: batches.JsonObject = {
            "schema": "meth-enrichment-known-truth-collection-v1",
            "identity": copy.deepcopy(self.identity),
            "reference": {
                "outcome": "success",
                "artifact_id": "9000",
                "sha256": batches.digest(anchor_bytes),
                "size_bytes": len(anchor_bytes),
            },
            "batches": [],
        }
        for index in range(8):
            self.collection["batches"].append(
                {
                    "schema": "meth-enrichment-known-truth-batch-receipt-v1",
                    "identity": copy.deepcopy(self.identity),
                    "batch_index": index,
                    "batch_count": 8,
                    "planned_cases": 384,
                    "planned_results": 4224,
                    "status": "ready",
                    "native_exit_code": 0,
                    "native": copy.deepcopy(native),
                    "payload": {
                        "artifact_id": str(10000 + index),
                        "sha256": batches.digest(f"invented transport {index}".encode()),
                        "size_bytes": 1234,
                        "files": [],
                    },
                }
            )
        self.refresh()

    def refresh(self) -> None:
        for index, files in enumerate(self.files):
            manifest(files)
            self.collection["batches"][index]["payload"]["files"] = [
                {"name": name, "size_bytes": len(value), "sha256": batches.digest(value)}
                for name, value in sorted(files.items())
            ]

    def write(self) -> None:
        (self.collection_directory / "collection.json").write_bytes(
            batches.canonical_json(self.collection)
        )
        (self.collection_directory / "native-reference-anchor.json").write_bytes(
            batches.canonical_json(self.anchor)
        )
        for index, files in enumerate(self.files):
            directory = self.collection_directory / f"batch-{index}"
            directory.mkdir(exist_ok=True)
            for name, value in files.items():
                (directory / name).write_bytes(value)

    def receive(self) -> batches.JsonObject:
        self.write()
        return batches.assemble(self.collection_directory, self.output_directory)

    def replace_metadata(self, index: int, key: str, value: str) -> None:
        metadata = batches.key_values(self.files[index]["metadata.tsv"], ("key", "value"))
        metadata[key] = value
        self.files[index]["metadata.tsv"] = table(("key", "value"), metadata.items())
        self.refresh()

    def test_fixed_partition_and_paired_cells_cover_exact_frozen_axes(self) -> None:
        self.assertEqual(batches.frozen_plan(), expected_plan())
        partitions = [batches.assigned_plan(index) for index in range(8)]
        self.assertEqual([len(part) for part in partitions], [384] * 8)
        all_ids = [row[0] for part in partitions for row in part]
        self.assertEqual(len(all_ids), 3072)
        self.assertEqual(len(set(all_ids)), 3072)
        self.assertEqual(len(all_ids) * len(TERMS), 33792)
        for index, part in enumerate(partitions):
            counts = Counter(row[1] for row in part)
            self.assertEqual(
                [counts[cell[0]] for cell in CELLS],
                [64, 64, 64, 64, 64, 16, 16, 16, 16],
            )
            for row in part:
                self.assertIn(int(row[5]), range(index + 1, 513, 8))
        for replicate, owner in ((1, 0), (8, 7), (9, 0), (128, 7), (512, 7)):
            case = f"combined-null-top--{replicate:04d}"
            self.assertIn(case, {row[0] for row in partitions[owner]})
        for replicate in range(1, 129):
            owners = {
                index
                for name, *_ in CELLS[3:]
                for index, part in enumerate(partitions)
                if any(row[0] == f"{name}--{replicate:04d}" for row in part)
            }
            self.assertEqual(len(owners), 1)

    def test_valid_assembly_preserves_raw_rows_and_honest_missingness(self) -> None:
        before = copy.deepcopy(self.files)
        receipt = self.receive()
        self.assertEqual(receipt["native_calls"], 24)
        self.assertEqual(receipt["native_computed"], 8)
        self.assertTrue(receipt["execution_records_complete"])
        self.assertFalse(receipt["native_computation_complete"])
        self.assertFalse(receipt["prior_attempts_included"])
        self.assertEqual(
            receipt["scientific_assessment"],
            "pending_existing_full_family_rust_receiver",
        )
        metadata = batches.key_values(
            (self.output_directory / "metadata.tsv").read_bytes(),
            ("key", "value"),
        )
        self.assertEqual(metadata["execution_mode"], "assembled_disjoint_batches")
        self.assertEqual(metadata["budget_scope"], "per_native_R_invocation")
        self.assertEqual(metadata["planned_cases"], "3072")
        self.assertEqual(metadata["native_calls"], "24")
        self.assertEqual(metadata["native_computed"], "8")
        self.assertEqual(metadata["generator_sha256"], self.identity["generator_sha256"])
        self.assertEqual(metadata["assembly_generator_sha256"], self.identity["assembler_sha256"])
        for hold in batches.HOLDS:
            self.assertEqual(metadata[hold], "false")
            self.assertFalse(receipt[hold])
        for index, files in enumerate(before):
            self.assertEqual(
                batches.load_batch(self.collection_directory / f"batch-{index}"),
                files,
            )
        grouped: dict[str, list[bytes]] = {}
        for files in before:
            for fields, line in batches.tsv(
                files["native-results.tsv"],
                batches.DYNAMIC_HEADERS["native-results.tsv"],
            ):
                grouped.setdefault(fields[0], []).append(line)
        expected = (
            "\t".join(batches.DYNAMIC_HEADERS["native-results.tsv"]) + "\n"
        ).encode() + b"".join(line for row in expected_plan() for line in grouped[row[0]])
        self.assertEqual((self.output_directory / "native-results.tsv").read_bytes(), expected)
        self.assertIn(b"0.00010000000000000001", expected)
        statuses = batches.tsv(
            (self.output_directory / "case-status.tsv").read_bytes(),
            batches.DYNAMIC_HEADERS["case-status.tsv"],
        )
        counts = Counter(fields[2] for fields, _ in statuses)
        self.assertEqual(
            counts,
            {"computed": 8, "native_error": 8, "undefined_native": 8, "budget_not_run": 3048},
        )
        self.assertEqual(
            (self.output_directory / "streams.tsv").read_bytes(),
            before[0]["streams.tsv"],
        )

    def test_missing_batch_receipt_is_rejected(self) -> None:
        self.collection["batches"].pop()
        with self.assertRaisesRegex(ValueError, "eight batch receipts"):
            self.receive()

    def test_missing_downloaded_payload_is_rejected_even_with_eight_receipts(self) -> None:
        self.write()
        directory = self.collection_directory / "batch-7"
        for path in directory.iterdir():
            path.unlink()
        directory.rmdir()
        with self.assertRaisesRegex(ValueError, "missing or unexpected members"):
            batches.assemble(self.collection_directory, self.output_directory)
        self.assertFalse(self.output_directory.exists())

    def test_duplicate_batch_index_and_reused_provider_identity_are_rejected(self) -> None:
        self.collection["batches"][7]["batch_index"] = 6
        with self.assertRaisesRegex(ValueError, "batch index"):
            self.receive()
        self.collection["batches"][7]["batch_index"] = 7
        self.collection["batches"][7]["payload"]["artifact_id"] = "9000"
        with self.assertRaisesRegex(ValueError, "artifact identity"):
            self.receive()

    def test_source_attempt_and_actual_helper_bindings_are_enforced(self) -> None:
        original = copy.deepcopy(self.collection)
        for key, value in (
            ("source_revision", "3" * 40),
            ("run_attempt", "2"),
            ("generator_sha256", "d" * 64),
            ("assembler_sha256", "e" * 64),
        ):
            with self.subTest(key=key):
                self.collection = copy.deepcopy(original)
                self.collection["batches"][2]["identity"][key] = value
                with self.assertRaisesRegex(ValueError, "source/run/attempt"):
                    self.receive()
        self.collection = original
        self.replace_metadata(0, "generator_sha256", "f" * 64)
        with self.assertRaisesRegex(ValueError, "current native helper"):
            self.receive()

    def test_common_stream_interval_and_native_body_changes_cannot_mix(self) -> None:
        original = copy.deepcopy(self.files)
        for name in ("streams.tsv", "intervals.tsv", "native-function-gsameth.R"):
            with self.subTest(name=name):
                self.files = copy.deepcopy(original)
                self.files[1][name] += b"changed\n"
                self.refresh()
                with self.assertRaisesRegex(ValueError, "common native input|body/hash"):
                    self.receive()

    def test_native_database_and_installation_closure_must_match_original_anchor(self) -> None:
        for key in (
            "org_Hs_eg_db_sqlite_sha256",
            "installed_packages_sha256",
            "repositories_sha256",
        ):
            with self.subTest(key=key):
                before = self.collection["batches"][0]["native"][key]
                self.collection["batches"][0]["native"][key] = "d" * 64
                with self.assertRaisesRegex(ValueError, "runtime differs"):
                    self.receive()
                self.collection["batches"][0]["native"][key] = before

    def test_false_native_counts_are_not_repaired_by_assembly(self) -> None:
        self.replace_metadata(0, "native_calls", "4")
        with self.assertRaisesRegex(ValueError, "false batch native_calls"):
            self.receive()
        self.replace_metadata(0, "native_calls", "3")
        self.replace_metadata(0, "native_computed", "2")
        with self.assertRaisesRegex(ValueError, "false batch native_computed"):
            self.receive()

    def test_off_partition_duplicate_missing_and_partial_family_rows_are_rejected(self) -> None:
        original = copy.deepcopy(self.files)
        mutations = (
            (
                "case-status.tsv",
                self.files[1]["case-status.tsv"].splitlines(keepends=True)[1],
                "off-partition",
            ),
            (
                "selected.tsv",
                self.files[0]["selected.tsv"].splitlines(keepends=True)[1],
                "duplicate selected",
            ),
            (
                "case-status.tsv",
                self.files[0]["case-status.tsv"].splitlines(keepends=True)[1],
                "duplicate owned",
            ),
        )
        for name, extra, expected_error in mutations:
            with self.subTest(name=name, expected_error=expected_error):
                self.files = copy.deepcopy(original)
                self.files[0][name] += extra
                self.refresh()
                with self.assertRaisesRegex(ValueError, expected_error):
                    self.receive()
        for name, expected_error in (
            ("case-status.tsv", "missing or duplicate owned"),
            ("native-results.tsv", "11-set family"),
            ("truth-genes.tsv", "native gene axis"),
        ):
            with self.subTest(missing=name):
                self.files = copy.deepcopy(original)
                lines = self.files[0][name].splitlines(keepends=True)
                self.files[0][name] = b"".join(lines[:1] + lines[2:])
                self.refresh()
                with self.assertRaisesRegex(ValueError, expected_error):
                    self.receive()

    def test_unrun_cases_cannot_acquire_native_values(self) -> None:
        lines = self.files[0]["native-results.tsv"].splitlines(keepends=True)
        fields = lines[34].decode().rstrip("\n").split("\t")
        self.assertEqual(fields[9], "budget_not_run")
        fields[7] = "0.5"
        lines[34] = ("\t".join(fields) + "\n").encode()
        self.files[0]["native-results.tsv"] = b"".join(lines)
        self.refresh()
        with self.assertRaisesRegex(ValueError, "unrun case contains native results"):
            self.receive()

    def test_assigned_ledgers_cannot_drop_or_reassign_cases(self) -> None:
        self.files[0]["assigned-cases.tsv"] = self.files[1]["assigned-cases.tsv"]
        self.refresh()
        with self.assertRaisesRegex(ValueError, "assigned case"):
            self.receive()

    def test_provider_inventory_and_raw_manifest_are_independently_checked(self) -> None:
        self.collection["batches"][0]["payload"]["files"][0]["sha256"] = "d" * 64
        with self.assertRaisesRegex(ValueError, "payload member size/hash"):
            self.receive()
        self.refresh()
        self.files[0]["intervals.tsv"] += b"unmanifested change\n"
        with self.assertRaisesRegex(ValueError, "native hash mismatch"):
            self.receive()

    def test_unavailable_native_batch_cannot_be_replaced_with_synthetic_rows(self) -> None:
        self.collection["batches"][0]["status"] = "unavailable"
        self.collection["batches"][0]["native_exit_code"] = 124
        with self.assertRaisesRegex(ValueError, "unavailable native batch"):
            self.receive()
        self.assertFalse(self.output_directory.exists())

    def test_input_file_and_output_bounds_reject_without_overwriting(self) -> None:
        self.write()
        with patch.object(batches, "MAX_FILE_BYTES", 16):
            with self.assertRaisesRegex(ValueError, "input exceeds byte cap"):
                batches.assemble(self.collection_directory, self.output_directory)
        with patch.object(batches, "MAX_OUTPUT_BYTES", 16):
            with self.assertRaisesRegex(ValueError, "assembled output exceeds byte cap"):
                batches.assemble(self.collection_directory, self.output_directory)
        self.output_directory.mkdir()
        sentinel = self.output_directory / "preserve.txt"
        sentinel.write_text("existing output")
        with self.assertRaisesRegex(ValueError, "output must be empty"):
            batches.assemble(self.collection_directory, self.output_directory)
        self.assertEqual(sentinel.read_text(), "existing output")


if __name__ == "__main__":
    unittest.main()
