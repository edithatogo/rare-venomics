"""Invented archive/process-double tests; these do not qualify native numerical QC."""

import csv
import gzip
import hashlib
import io
import json
import os
import runpy
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zlib
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cohort_native_qc as qc

INVENTED_IDS = [f"cg{index:08d}" for index in range(1, 9)]
INVENTED_DENOMINATOR = "".join(identity + "\n" for identity in INVENTED_IDS)
INVENTED_DENOMINATOR_SHA256 = hashlib.sha256(INVENTED_DENOMINATOR.encode()).hexdigest()
INVENTED_PROBES = [
    [INVENTED_IDS[0], ".01", ".5", ".5", "0", "FALSE", "FALSE", "TRUE"],
    [INVENTED_IDS[1], ".05", ".8", ".8", "2", "FALSE", "FALSE", "TRUE"],
    [INVENTED_IDS[2], "1", "NA", ".5", "NA", "TRUE", "TRUE", "FALSE"],
    [INVENTED_IDS[3], "NA", "NA", "NA", "NA", "FALSE", "TRUE", "FALSE"],
    [INVENTED_IDS[4], ".1", "NA", ".5", "NA", "FALSE", "TRUE", "FALSE"],
    [INVENTED_IDS[5], ".01", "NA", ".5", "NA", "FALSE", "TRUE", "FALSE"],
    [INVENTED_IDS[6], ".01", "NA", "NA", "NA", "FALSE", "FALSE", "FALSE"],
    [INVENTED_IDS[7], ".01", "0", "0", "NA", "FALSE", "FALSE", "FALSE"],
]


def table(path, header, rows):
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def probe_table(path, rows, header=None):
    with gzip.open(path, "wt", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(qc.PROBE_COLUMNS if header is None else header)
        writer.writerows(rows)


def process_double_output(path):
    """Structurally valid invented eight-row output; not native numerical evidence."""
    (path / "denominator.txt").write_text(INVENTED_DENOMINATOR)
    probe_table(path / "probe-qc.tsv.gz", INVENTED_PROBES)
    table(
        path / "probe-exclusions.tsv",
        ["reason", "marginal", "exclusive"],
        [
            (reason, marginal, exclusive)
            for reason, marginal, exclusive in zip(
                [*qc.REASONS, "valid"], [1, 1, 2, 4, 2, 1, 2], [1, 1, 1, 1, 1, 1, 2], strict=True
            )
        ],
    )
    table(
        path / "references.tsv",
        ["reference", "sha256"],
        [*qc.REFERENCE_SHA256.items(), ("eligible_ids", INVENTED_DENOMINATOR_SHA256)],
    )
    (path / "session-info.txt").write_text("Declared invented process double; not an R session.\n")
    table(
        path / "receipt.tsv",
        ["key", "value"],
        [
            ("scope", "assay_only_qc_no_inference"),
            ("status", "native_qc_completed"),
            ("scientific_admission", "false"),
            ("sample_admission", "false"),
            ("n1_frozen", "false"),
            ("disease_effects_fitted", "false"),
            ("fixed_denominator", "8"),
            ("valid_measurements", "2"),
            ("invalid_measurements", "6"),
            ("flagged_metrics", "1"),
        ],
    )
    table(
        path / "sample-screen.tsv",
        ["metric", "value", "reference_threshold", "flagged"],
        [
            (
                name,
                threshold if index == 0 else threshold + 0.001,
                threshold,
                "TRUE" if index == 0 else "FALSE",
            )
            for index, (name, threshold) in enumerate(qc.SCREEN_THRESHOLDS.items())
        ],
    )


class CohortNativeQC(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.out = self.root / "data/silver/attempt"
        self.source = self.root / "research/qualification"
        self.source.mkdir(parents=True)
        scripts = self.root / "scripts"
        scripts.mkdir()
        self.native = scripts / "native_cohort_qc.R"
        self.native.write_text("# Explicit invented process double; no native code executes.\n")
        self.manifest = self.root / "manifest.json"
        self.rows = []
        self.items = {}
        self.raw = {}
        for series, count in (("GSE97362", 22), ("GSE116300", 18)):
            items = []
            for index in range(count):
                assay = f"GSM0000000{index:03d}"
                names = [f"{assay}_00000_R01C01_{channel}.idat.gz" for channel in ("Grn", "Red")]
                self.rows.append(
                    {
                        "dataset_accession": series,
                        "assay_accession": assay,
                        "status": "held_candidate",
                        "phenotype": "invented-label",
                        "idat_urls": [f"https://example.invalid/{n}" for n in names],
                    }
                )
                for name in names:
                    raw = b"IDAT" + struct.pack("<qI", 3, 19) + (series + name).encode()
                    self.raw[(series, name)] = raw
                    items.append((name, gzip.compress(raw)))
            self.items[series] = items
        self.bind_archives()
        # Reverse declaration order: the receipt must still use stable series/assay order.
        self.manifest.write_text(
            json.dumps({"analysis_admitted": False, "samples": self.rows[::-1]})
        )
        (self.source / "t01-cohort-resolution-2026-12-08.json").write_text(
            json.dumps({"candidate-cohort.local.json_sha256": qc.digest(self.manifest)})
        )
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}).start()
        # Test-only identities keep repeated orchestration fixtures small. Production
        # has fixed constants and no command-line override for this eight-row scope.
        patch.object(qc, "DENOMINATOR", 8).start()
        patch.object(qc, "DENOMINATOR_SHA256", INVENTED_DENOMINATOR_SHA256).start()
        self.calls = []

    def bind_archives(self):
        pins = []
        for series, items in self.items.items():
            path = self.root / f"{series}_RAW.tar"
            with tarfile.open(path, "w") as tar:
                for name, payload in items:
                    member = tarfile.TarInfo(name)
                    member.size = len(payload)
                    tar.addfile(member, io.BytesIO(payload))
            pins.append(
                {
                    "accession": series,
                    "downloaded_bytes": path.stat().st_size,
                    "sha256": qc.digest(path),
                }
            )
        (self.source / "initial-source-receipt.json").write_text(json.dumps({"archives": pins}))

    def invoke(self, command, stdout, stderr, timeout, check):
        self.calls.append(command)
        self.assertEqual(len(command), 5)
        self.assertEqual(command[1:3], ["--vanilla", str(self.native)])
        self.assertEqual(Path(command[3]).name, "sample")
        self.assertEqual(stderr, subprocess.STDOUT)
        self.assertEqual(timeout, 1800)
        self.assertFalse(check)
        self.assertNotIn("invented-label", " ".join(command))
        self.assertNotIn("GSM", " ".join(command))
        self.assertNotIn("GSE", " ".join(command))
        for channel in ("Grn", "Red"):
            self.assertTrue(Path(command[3] + f"_{channel}.idat").read_bytes().startswith(b"IDAT"))
        stdout.write("declared process-double log\n")
        process_double_output(Path(command[4]))
        return subprocess.CompletedProcess(command, 0)

    def run_double(self, side_effect=None):
        with patch.object(qc.subprocess, "run", side_effect=side_effect or self.invoke):
            return qc.run(self.root, self.manifest, self.root, self.out, sys.executable)

    def assert_held(self, receipt):
        for field in (
            "scientific_admission",
            "sample_admission",
            "n1_frozen",
            "disease_effects_fitted",
        ):
            self.assertIs(receipt[field], False)

    def test_exact_selection_private_mapping_and_all_forty_dispatches(self):
        result = self.run_double()
        self.assertEqual(result["status"], "qc_execution_completed_pending_adjudication")
        self.assertEqual(len(self.calls), 40)
        self.assert_held(result)
        saved = json.loads((self.out / "receipt.local.json").read_text())
        self.assertEqual(saved, result)
        integrity = json.loads((self.out / "integrity/receipt.local.json").read_text())
        self.assertEqual(integrity["selected_channels_crc_checked"], 80)
        self.assertEqual(integrity["duplicate_pair_groups"], 0)
        self.assertFalse(integrity["person_identity_inferred"])
        selected = json.loads((self.out / "selection.local.json").read_text())
        self.assertEqual(selected["manifest_sha256"], qc.digest(self.manifest))
        for number, (job, assay) in enumerate(
            zip(selected["assays"], integrity["assays"], strict=True), 1
        ):
            self.assertEqual(job["qc_key"], f"qc-{number:04d}")
            self.assertEqual((job["series"], job["assay"]), (assay["series"], assay["assay"]))
            for channel, key in (("Grn", "green_sha256"), ("Red", "red_sha256")):
                path = Path(job["prefix"] + f"_{channel}.idat")
                self.assertEqual(qc.digest(path), assay[key])
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        for row in saved["assays"]:
            self.assertFalse(row["sample_admission"])
            self.assertEqual(row["flagged_metrics"], 1)
            self.assertEqual(set(row["retained_outputs"]), qc.NATIVE_FILES)
            self.assertEqual(row["log_sha256"], qc.digest(self.out / f"{row['qc_key']}.log"))
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o700)
        for name in ("selection.local.json", "receipt.local.json", "qc-0001.log"):
            self.assertEqual((self.out / name).stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            self.run_double()

    def test_partial_failures_keep_hashes_and_later_attempts(self):
        def failed(command, **kwargs):
            index = len(self.calls)
            if index < 2:
                self.calls.append(command)
                partial = Path(command[4]) / "partial.txt"
                partial.write_text(f"invented partial {index}\n")
                kwargs["stdout"].write("partial log\n")
                if index == 0:
                    return subprocess.CompletedProcess(command, 4)
                raise subprocess.TimeoutExpired(command, kwargs["timeout"])
            return self.invoke(command, **kwargs)

        result = self.run_double(failed)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(len(result["assays"]), 40)
        self.assertEqual(result["assays"][0]["exit_code"], 4)
        self.assertEqual(result["assays"][1]["error_type"], "TimeoutExpired")
        for row in result["assays"][:2]:
            self.assertEqual(row["status"], "failed")
            partial = self.out / row["qc_key"] / "partial.txt"
            self.assertEqual(row["retained_outputs"]["partial.txt"]["sha256"], qc.digest(partial))
            self.assertIn("log_sha256", row)
        self.assertEqual(result["assays"][-1]["status"], "native_qc_completed")
        self.assert_held(result)

    def test_exact_byte_duplicate_stops_before_native_calls(self):
        series = "GSE97362"
        name, payload = self.items[series][0]
        self.items[series][2] = (self.items[series][2][0], payload)
        self.bind_archives()
        result = self.run_double()
        self.assertEqual(result["status"], "duplicate_review_required")
        self.assertEqual(self.calls, [])
        self.assertFalse((self.out / "selection.local.json").exists())
        self.assert_held(result)

    def test_interrupt_binds_partial_attempt_and_propagates(self):
        def interrupted(command, **kwargs):
            self.calls.append(command)
            (Path(command[4]) / "partial.txt").write_text("invented interrupted output\n")
            kwargs["stdout"].write("interrupted process-double log\n")
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.run_double(interrupted)
        receipt = json.loads((self.out / "receipt.local.json").read_text())
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(len(receipt["assays"]), 1)
        self.assertEqual(len(self.calls), 1)
        attempt = receipt["assays"][0]
        self.assertEqual(attempt["status"], "failed")
        self.assertEqual(attempt["error_type"], "KeyboardInterrupt")
        partial = self.out / "qc-0001/partial.txt"
        self.assertEqual(attempt["retained_outputs"]["partial.txt"]["sha256"], qc.digest(partial))
        self.assertEqual(attempt["log_sha256"], qc.digest(self.out / "qc-0001.log"))
        self.assert_held(receipt)

    def test_changed_manifest_is_retained_failure_without_native_calls(self):
        self.manifest.write_text("{}")
        result = self.run_double()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(self.calls, [])
        self.assert_held(result)

    def test_runtime_and_private_output_boundary(self):
        with (
            patch.object(qc.shutil, "which", return_value=None),
            self.assertRaisesRegex(ValueError, "unavailable"),
        ):
            self.run_double()
        self.assertFalse(self.out.exists())
        for out in (self.root / "public", self.root / "data/silver"):
            with self.subTest(out=out), self.assertRaises(ValueError):
                qc.run(self.root, self.manifest, self.root, out, sys.executable)
        (self.root / "data").mkdir()
        (self.root / "data/silver").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.run_double()

    def test_route_rejects_hosted_and_pull_request_jobs(self):
        allowed = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REF": "refs/heads/main",
            "RUNNER_ENVIRONMENT": "self-hosted",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
        }
        with patch.dict(os.environ, allowed):
            qc.execution_route()
            for key, bad in (
                ("GITHUB_REF", "refs/pull/1/merge"),
                ("RUNNER_ENVIRONMENT", "github-hosted"),
                ("GITHUB_EVENT_NAME", "pull_request"),
            ):
                with patch.dict(os.environ, {key: bad}), self.assertRaises(ValueError):
                    qc.execution_route()

    def test_source_and_materialized_input_changes_cannot_complete(self):
        for kind in ("source", "input", "archive"):
            with self.subTest(kind=kind):
                self.out = self.out.with_name(kind)
                self.calls.clear()

                def mutate(command, kind=kind, **kwargs):
                    result = self.invoke(command, **kwargs)
                    if len(self.calls) == 1:
                        target = {
                            "source": self.native,
                            "input": Path(command[3] + "_Grn.idat"),
                            "archive": self.root / "GSE97362_RAW.tar",
                        }[kind]
                        target.write_text("changed during invocation")
                    return result

                result = self.run_double(mutate)
                self.assertEqual(result["status"], "failed")
                self.assert_held(result)
                self.assertEqual(len(result["assays"]), 40)
                if kind == "source":
                    self.assertEqual(len(self.calls), 1)
                    self.assertEqual(result["assays"][-1]["status"], "failed")

    def test_archive_change_after_preflight_does_not_materialize(self):
        original = qc.preflight.run

        def mutate(*args):
            original(*args)
            with (self.root / "GSE97362_RAW.tar").open("ab") as stream:
                stream.write(b"changed")

        with patch.object(qc.preflight, "run", side_effect=mutate):
            result = self.run_double()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(self.calls, [])
        self.assert_held(result)

    def test_native_schema_failure_does_not_abort_other_assays(self):
        def bad_first(command, **kwargs):
            result = self.invoke(command, **kwargs)
            if len(self.calls) == 1:
                path = Path(command[4]) / "receipt.tsv"
                path.write_text(
                    path.read_text().replace(
                        "scientific_admission\tfalse", "scientific_admission\ttrue"
                    )
                )
            return result

        result = self.run_double(bad_first)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["assays"][0]["status"], "failed")
        self.assertEqual(result["assays"][-1]["status"], "native_qc_completed")
        self.assert_held(result)

    def test_native_receipt_rejects_false_acceptance_and_bad_counts(self):
        cases = [
            ("key\tvalue", "key\tother"),
            ("scope\tassay_only_qc_no_inference", "scope"),
            ("scope\tassay_only_qc_no_inference", "scope\tassay_only_qc_no_inference\textra"),
            ("sample_admission\tfalse", "sample_admission\ttrue"),
            ("disease_effects_fitted\tfalse", "disease_effects_fitted\ttrue"),
            ("n1_frozen\tfalse", "n1_frozen\ttrue"),
            ("fixed_denominator\t8", "fixed_denominator\t7"),
            ("valid_measurements\t2", "valid_measurements\t-2"),
            ("invalid_measurements\t6", "invalid_measurements\t7"),
            ("flagged_metrics\t1", "flagged_metrics\t0"),
            ("valid_measurements\t2", "valid_measurements\tNaN"),
            ("flagged_metrics\t1", "flagged_metrics\t1\nflagged_metrics\t1"),
        ]
        for index, (old, new) in enumerate(cases):
            with self.subTest(index=index):
                directory = self.root / f"bad-receipt-{index}"
                directory.mkdir()
                process_double_output(directory)
                path = directory / "receipt.tsv"
                path.write_text(path.read_text().replace(old, new))
                with self.assertRaises(ValueError):
                    qc.native_outputs(directory)

    def test_native_screen_and_inventory_fail_closed(self):
        cases = [
            ("metric\tvalue", "metric\tother"),
            ("MU\t10.5\t10.5\tTRUE", "MU\t10.5\t10.5"),
            ("MU\t10.5\t10.5\tTRUE", "MU\t10.5\t10.5\tTRUE\textra"),
            ("MU\t10.5", "WRONG\t10.5"),
            ("MU\t10.5", "MU\tNaN"),
            ("MU\t10.5\t10.5\tTRUE", "MU\t10.5\t10.5\tFALSE"),
            ("MU\t10.5\t10.5\tTRUE", "MU\t10.5\t9.5\tTRUE"),
            ("DP\t0.951", "DP\t1.1"),
        ]
        for index, (old, new) in enumerate(cases):
            with self.subTest(index=index):
                directory = self.root / f"bad-screen-{index}"
                directory.mkdir()
                process_double_output(directory)
                path = directory / "sample-screen.tsv"
                before = path.read_text()
                self.assertIn(old, before)
                path.write_text(before.replace(old, new))
                with self.assertRaises(ValueError):
                    qc.native_outputs(directory)
        directory = self.root / "bad-inventory"
        directory.mkdir()
        process_double_output(directory)
        (directory / "unexpected").mkdir()
        with self.assertRaises(ValueError):
            qc.native_outputs(directory)
        self.assertEqual(
            qc.retained_outputs(directory)["unexpected"], {"unverified_entry": "ValueError"}
        )
        (directory / "unexpected").rmdir()
        (directory / "probe-qc.tsv.gz").unlink()
        (directory / "probe-qc.tsv.gz").symlink_to(self.manifest)
        with self.assertRaises(ValueError):
            qc.native_outputs(directory)
        self.assertEqual(
            qc.retained_outputs(directory)["probe-qc.tsv.gz"], {"unverified_entry": "ValueError"}
        )

    def serialized_fixture(self, name):
        directory = self.root / name
        directory.mkdir()
        process_double_output(directory)
        return directory

    def test_rejects_empty_or_corrupt_native_payloads(self):
        cases = [
            (name, b"")
            for name in (
                "denominator.txt",
                "probe-qc.tsv.gz",
                "probe-exclusions.tsv",
                "references.tsv",
                "session-info.txt",
            )
        ]
        cases.extend([("session-info.txt", b" \n\t"), ("probe-qc.tsv.gz", b"not a gzip stream")])
        for index, (name, content) in enumerate(cases):
            with self.subTest(name=name, index=index):
                directory = self.serialized_fixture(f"empty-{index}")
                (directory / name).write_bytes(content)
                with self.assertRaises((ValueError, OSError, EOFError, csv.Error, zlib.error)):
                    qc.native_outputs(directory)
        for kind in ("truncated", "bad-crc", "deflate", "quoted-receipt", "quoted-screen"):
            with self.subTest(kind=kind):
                directory = self.serialized_fixture(kind)
                path = directory / "probe-qc.tsv.gz"
                payload = bytearray(gzip.compress(gzip.decompress(path.read_bytes()), mtime=0))
                if kind == "truncated":
                    path.write_bytes(payload[:-1])
                elif kind == "bad-crc":
                    payload[-8] ^= 1
                    path.write_bytes(payload)
                elif kind == "deflate":
                    payload[10] = 6  # Reserved DEFLATE block type, after a standard gzip header.
                    path.write_bytes(payload)
                else:
                    name = "receipt.tsv" if kind == "quoted-receipt" else "sample-screen.tsv"
                    path = directory / name
                    before, final_cell = path.read_text().rstrip("\n").rsplit("\t", 1)
                    path.write_text(before + '\t"' + final_cell)
                with self.assertRaises((ValueError, OSError, EOFError, csv.Error, zlib.error)):
                    qc.native_outputs(directory)

    def test_probe_schema_domains_masks_and_validity(self):
        cells = [
            (0, 1, ""),
            (0, 1, "NaN"),
            (0, 1, "Inf"),
            (0, 1, "-0.01"),
            (0, 1, "1.01"),
            (0, 2, "1.1"),
            (0, 3, "-0.1"),
            (0, 4, "Inf"),
            (0, 5, "NA"),
            (0, 6, "false"),
            (0, 7, "1"),
            (0, 3, ".6"),
            (0, 5, "TRUE"),
            (0, 6, "TRUE"),
            (0, 7, "FALSE"),
            (0, 4, "NA"),
            (2, 4, "0"),
            (0, 1, ".050001"),
            (0, 1, "1"),
            (0, 2, "NA"),
        ]
        for index, (row, column, value) in enumerate(cells):
            with self.subTest(index=index, value=value):
                directory = self.serialized_fixture(f"invalid-probe-{index}")
                records = [record.copy() for record in INVENTED_PROBES]
                records[row][column] = value
                probe_table(directory / "probe-qc.tsv.gz", records)
                with self.assertRaises(ValueError):
                    qc.native_outputs(directory)
        for kind in (
            "missing-row",
            "extra-row",
            "duplicate-id",
            "reordered",
            "short-row",
            "long-row",
            "duplicate-column",
        ):
            with self.subTest(kind=kind):
                directory = self.serialized_fixture(kind)
                records = [record.copy() for record in INVENTED_PROBES]
                header = qc.PROBE_COLUMNS.copy()
                if kind == "missing-row":
                    records.pop()
                elif kind == "extra-row":
                    records.append(records[-1])
                elif kind == "duplicate-id":
                    records[1][0] = records[0][0]
                elif kind == "reordered":
                    records[0], records[1] = records[1], records[0]
                elif kind == "short-row":
                    records[0].pop()
                elif kind == "long-row":
                    records[0].append("extra")
                else:
                    header[-1] = header[-2]
                probe_table(directory / "probe-qc.tsv.gz", records, header)
                with self.assertRaises(ValueError):
                    qc.native_outputs(directory)

    def test_reference_and_exclusion_reconciliation(self):
        replacements = [
            ("references.tsv", "reference\tsha256", "reference\tother"),
            ("references.tsv", next(iter(qc.REFERENCE_SHA256.values())), "0" * 64),
            ("references.tsv", INVENTED_DENOMINATOR_SHA256, "0" * 64),
            (
                "probe-exclusions.tsv",
                "bead_or_missing_address\t1\t1",
                "bead_or_missing_address\t2\t1",
            ),
            (
                "probe-exclusions.tsv",
                "detection_above_threshold\t2\t1",
                "detection_above_threshold\t2\t2",
            ),
            ("probe-exclusions.tsv", "valid\t2\t2", "valid\t2\t1.5"),
            ("probe-exclusions.tsv", "valid\t2\t2", "valid\t2\t-2"),
            ("probe-exclusions.tsv", "processing_mask\t4\t1", "unexpected\t4\t1"),
            (
                "receipt.tsv",
                "valid_measurements\t2\ninvalid_measurements\t6",
                "valid_measurements\t3\ninvalid_measurements\t5",
            ),
        ]
        for index, (name, old, new) in enumerate(replacements):
            with self.subTest(index=index):
                directory = self.serialized_fixture(f"bad-reconciliation-{index}")
                path = directory / name
                self.assertIn(old, path.read_text())
                path.write_text(path.read_text().replace(old, new))
                with self.assertRaises(ValueError):
                    qc.native_outputs(directory)
        for name in ("references.tsv", "probe-exclusions.tsv"):
            for kind in ("missing", "duplicate", "reordered"):
                with self.subTest(name=name, kind=kind):
                    directory = self.serialized_fixture(name + "-" + kind)
                    path = directory / name
                    lines = path.read_text().splitlines(keepends=True)
                    if kind == "missing":
                        lines.pop()
                    elif kind == "duplicate":
                        lines.append(lines[-1])
                    else:
                        lines[1], lines[2] = lines[2], lines[1]
                    path.write_text("".join(lines))
                    with self.assertRaises(ValueError):
                        qc.native_outputs(directory)

    def test_serialization_failures_retain_later_attempts(self):
        kinds = ["bad-crc", "truncated", "csv", "deflate", "encoding"]

        def corrupt(command, **kwargs):
            result = self.invoke(command, **kwargs)
            index = len(self.calls) - 1
            if index < len(kinds):
                path = Path(command[4]) / "probe-qc.tsv.gz"
                payload = bytearray(gzip.compress(gzip.decompress(path.read_bytes()), mtime=0))
                kind = kinds[index]
                if kind == "bad-crc":
                    payload[-8] ^= 1
                    path.write_bytes(payload)
                elif kind == "truncated":
                    path.write_bytes(payload[:-1])
                elif kind == "csv":
                    path.write_bytes(gzip.compress(b'"unterminated header'))
                elif kind == "deflate":
                    payload[10] = 6
                    path.write_bytes(payload)
                else:
                    path.write_bytes(gzip.compress(b"\xff"))
            return result

        result = self.run_double(corrupt)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(len(result["assays"]), 40)
        self.assertEqual(
            [row["error_type"] for row in result["assays"][:5]],
            [
                gzip.BadGzipFile.__name__,
                EOFError.__name__,
                csv.Error.__name__,
                zlib.error.__name__,
                UnicodeDecodeError.__name__,
            ],
        )
        for row in result["assays"][:5]:
            self.assertEqual(row["status"], "failed")
            path = self.out / row["qc_key"] / "probe-qc.tsv.gz"
            self.assertEqual(row["retained_outputs"][path.name]["sha256"], qc.digest(path))
            self.assertIn("log_sha256", row)
        self.assertEqual(result["assays"][-1]["status"], "native_qc_completed")
        self.assert_held(result)

    def test_received_bytes_cannot_change_during_validation(self):
        directory = self.serialized_fixture("changed-output")
        original = qc.probe_outputs

        def change(path):
            counts = original(path)
            (path / "session-info.txt").write_text("changed after initial identity check\n")
            return counts

        with (
            patch.object(qc, "probe_outputs", side_effect=change),
            self.assertRaisesRegex(ValueError, "changed during"),
        ):
            qc.native_outputs(directory)

    def test_invented_denominator_is_not_a_production_override(self):
        directory = self.serialized_fixture("invented-production")
        with (
            patch.object(qc, "DENOMINATOR", 408966),
            patch.object(
                qc,
                "DENOMINATOR_SHA256",
                "1d413041ee2bee0666b42ccb0a50c5180a305a4684f1327559796ec67e5f2366",
            ),
            self.assertRaisesRegex(ValueError, "denominator identity"),
        ):
            qc.native_outputs(directory)

    def test_cli_exit_status_and_help_entrypoint(self):
        args = [
            "cohort_native_qc",
            "--manifest",
            "manifest.json",
            "--archive-dir",
            "archives",
            "--out",
            "data/silver/attempt",
        ]
        for status, expected in (("qc_execution_completed_pending_adjudication", 0), ("failed", 1)):
            with (
                patch.object(sys, "argv", args),
                patch.object(qc, "run", return_value={"status": status}) as receiver,
            ):
                with self.assertRaises(SystemExit) as caught:
                    qc.main()
                self.assertEqual(caught.exception.code, expected)
                self.assertEqual(
                    receiver.call_args.args[1:4],
                    (Path("manifest.json"), Path("archives"), Path("data/silver/attempt")),
                )
        with patch.object(sys, "argv", [args[0], "--help"]), redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                runpy.run_path(str(Path(qc.__file__)), run_name="__main__")
        self.assertEqual(caught.exception.code, 0)


SCREEN_COLUMNS = ["metric", "value", "reference_threshold", "flagged"]
SUMMARY_COLUMNS = [
    "assay_id",
    *SCREEN_COLUMNS,
    "detection_total",
    "detection_passing",
    "detection_missing",
]
TECHNICAL_ASSAYS = ("technical-z", "technical-a")
SHADOW_LIMIT = 65536


def shadow_summary(path):
    """Read only the two named aggregate screens, never a per-probe export."""
    if path.is_symlink() or not path.is_file():
        raise ValueError("shadow summary is not an ordinary file")
    with path.open("rb") as stream:
        raw = stream.read(SHADOW_LIMIT + 1)
    if len(raw) > SHADOW_LIMIT or b"\0" in raw:
        raise ValueError("shadow summary exceeds its text boundary")
    stream = io.StringIO(raw.decode("utf-8"), newline="")
    rows = list(qc.tsv_rows(stream, SUMMARY_COLUMNS))
    axes = [(assay, metric) for assay in TECHNICAL_ASSAYS for metric in qc.SCREEN_THRESHOLDS]
    if [(row[0], row[1]) for row in rows] != axes:
        raise ValueError("shadow summary assay or metric order differs")
    return raw, [dict(zip(SUMMARY_COLUMNS, row, strict=True)) for row in rows]


def screen_bytes(rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(SCREEN_COLUMNS)
    writer.writerows([row[key] for key in SCREEN_COLUMNS] for row in rows)
    return stream.getvalue().encode("utf-8")


def screen_counts(rows):
    counts = []
    for row in rows:
        tokens = [row[key] for key in SUMMARY_COLUMNS[-3:]]
        if any(not token.isascii() or not token.isdecimal() or len(token) > 7 for token in tokens):
            raise ValueError("invalid detection count token")
        counts.append(tuple(int(token) for token in tokens))
    total, passing, missing = counts[0]
    if (
        any(value != counts[0] for value in counts)
        or not 0 < total <= 1500000
        or passing + missing > total
        or float(rows[-1]["value"]) != passing / total
    ):
        raise ValueError("full native detection denominator or DP differs")
    return {"total": total, "passing": passing, "missing": missing}


def replay_screen_shadow(native_path, rust_path):
    """Exercise the actual screen receiver, then restore its native input bytes.

    The existing full-array oracle owns every locus and the two transport
    positions. This replay owns only their complete five-metric consumer
    projection. It changes no production selection, cohort or method.
    """
    native_raw, native_rows = shadow_summary(native_path)
    rust_raw, rust_rows = shadow_summary(rust_path)
    inputs = {
        "native": hashlib.sha256(native_raw).hexdigest(),
        "rust": hashlib.sha256(rust_raw).hexdigest(),
    }
    observations = []
    with tempfile.TemporaryDirectory(prefix="qc-screen-shadow-") as temporary:
        active = Path(temporary) / "sample-screen.tsv"
        for index, assay in enumerate(TECHNICAL_ASSAYS):
            left = native_rows[index * 5 : (index + 1) * 5]
            right = rust_rows[index * 5 : (index + 1) * 5]
            counts = screen_counts(left)
            if screen_counts(right) != counts:
                raise ValueError("Rust detection counts differ from the complete native universe")
            original, proposed = screen_bytes(left), screen_bytes(right)
            active.write_bytes(original)
            baseline = qc.read_sample_screen(active)
            stages = [
                {
                    "source": "native",
                    "sha256": qc.digest(active),
                    "flagged_metrics": [
                        row["metric"] for row in baseline if row["flagged"] == "TRUE"
                    ],
                }
            ]
            try:
                active.write_bytes(proposed)
                received = qc.read_sample_screen(active)
                errors = [
                    abs(float(a["value"]) - float(b["value"]))
                    for a, b in zip(baseline, received, strict=True)
                ]
                if max(errors) > 1e-12 or any(
                    a["metric"] != b["metric"]
                    or float(a["reference_threshold"]) != float(b["reference_threshold"])
                    or a["flagged"] != b["flagged"]
                    for a, b in zip(baseline, received, strict=True)
                ):
                    raise ValueError("downstream native/Rust screen comparison differs")
                stages.append(
                    {
                        "source": "rust-shadow",
                        "sha256": qc.digest(active),
                        "flagged_metrics": [
                            row["metric"] for row in received if row["flagged"] == "TRUE"
                        ],
                    }
                )
            finally:
                # Restoration applies to ordinary errors and KeyboardInterrupt;
                # process death cannot mutate the untouched source summaries.
                active.write_bytes(original)
                restored = qc.read_sample_screen(active)
                if active.read_bytes() != original or restored != baseline:
                    raise ValueError("native fallback restoration differs")
                stages.append(
                    {
                        "source": "restored-native",
                        "sha256": qc.digest(active),
                        "flagged_metrics": [
                            row["metric"] for row in restored if row["flagged"] == "TRUE"
                        ],
                    }
                )
            observations.append(
                {
                    "assay_id": assay,
                    "metrics": list(qc.SCREEN_THRESHOLDS),
                    "detection_counts": counts,
                    "maximum_absolute_value_error": max(errors),
                    "stages": stages,
                    "native_bytes_restored": True,
                }
            )
    if qc.digest(native_path) != inputs["native"] or qc.digest(rust_path) != inputs["rust"]:
        raise ValueError("shadow source summaries changed during receiving")
    return {
        "schema": "meth-qc-screen-shadow-v1",
        "scope": "complete_five_metric_downstream_screen_only",
        "status": "passed",
        "unique_original_technical_inputs": 1,
        "technical_transport_positions": 2,
        "input_sha256": inputs,
        "absolute_tolerance": 1e-12,
        "exact_thresholds_flags_and_detection_counts": True,
        "observations": observations,
        "whole_cohort_received": False,
        "scientific_admission": False,
        "sample_admission": False,
        "production_default_changed": False,
    }


def screen_shadow_cli(arguments):
    if len(arguments) != 3:
        raise ValueError("usage: --screen-shadow NATIVE_SUMMARY RUST_SUMMARY REPORT")
    native, rust = (Path(value).absolute() for value in arguments[:2])
    output = Path(arguments[2]).resolve()
    if output.exists() or any(
        output.is_relative_to(path.resolve().parent) for path in (native, rust)
    ):
        raise ValueError("shadow report must be new and outside the source summary directory")
    root = Path(qc.__file__).resolve().parents[1]
    paths = [
        "scripts/cohort_native_qc.py",
        "scripts/tests/test_cohort_native_qc.py",
        "tools/sesame-rs/crates/meth-qc/tests/native_array_oracle.R",
        ".github/workflows/native-methylaid-qc.yml",
    ]
    report: dict[str, object] = {
        "status": "failed",
        "scope": "complete_five_metric_downstream_screen_only",
        "scientific_admission": False,
        "sample_admission": False,
        "production_default_changed": False,
        "whole_cohort_received": False,
        "source_revision_reported_by_github": os.environ.get("GITHUB_SHA"),
        "python_version": sys.version,
    }
    try:
        if (
            os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
        ):
            raise ValueError("screen shadow execution requires the approved hosted runner")
        sources = {path: qc.digest(root / path) for path in paths}
        report["source_sha256"] = sources
        result = replay_screen_shadow(native, rust)
        if sources != {path: qc.digest(root / path) for path in paths}:
            raise ValueError("shadow receiver sources changed during execution")
        report.update(result)
    except (OSError, ValueError, csv.Error) as error:
        report["error_type"] = type(error).__name__
        report["error"] = str(error)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    return 0 if report["status"] == "passed" else 1


class SampleScreenShadowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        inputs = self.root / "inputs"
        inputs.mkdir()
        self.native = inputs / "native.tsv"
        self.rust = inputs / "rust.tsv"
        self.rows = [
            [
                assay,
                metric,
                str(value),
                str(qc.SCREEN_THRESHOLDS[metric]),
                "TRUE" if value <= qc.SCREEN_THRESHOLDS[metric] else "FALSE",
                "100",
                "96",
                "1",
            ]
            for assay in TECHNICAL_ASSAYS
            for metric, value in zip(
                qc.SCREEN_THRESHOLDS, [10.0, 12.0, 12.0, 13.0, 0.96], strict=True
            )
        ]
        table(self.native, SUMMARY_COLUMNS, self.rows)
        table(self.rust, SUMMARY_COLUMNS, self.rows)

    def observed_receiver(self, observed):
        original = qc.read_sample_screen

        def receive(path):
            observed.append(path.read_bytes())
            return original(path)

        return receive

    def test_actual_receiver_and_both_native_restorations(self):
        self.rows[0][2] = "10.0000000000001"
        table(self.rust, SUMMARY_COLUMNS, self.rows)
        before = self.native.read_bytes(), self.rust.read_bytes()
        observed = []
        with patch.object(qc, "read_sample_screen", side_effect=self.observed_receiver(observed)):
            report = replay_screen_shadow(self.native, self.rust)
        self.assertEqual(len(observed), 6)
        self.assertEqual(observed[0], observed[2])
        self.assertEqual(observed[3], observed[5])
        self.assertNotEqual(observed[0], observed[1])
        self.assertEqual(before, (self.native.read_bytes(), self.rust.read_bytes()))
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["unique_original_technical_inputs"], 1)
        self.assertEqual(report["technical_transport_positions"], 2)
        for row in report["observations"]:
            self.assertEqual(row["metrics"], ["MU", "OP", "BS", "HC", "DP"])
            self.assertEqual(row["detection_counts"], {"total": 100, "passing": 96, "missing": 1})
            self.assertEqual(
                [stage["source"] for stage in row["stages"]],
                ["native", "rust-shadow", "restored-native"],
            )
            self.assertTrue(row["native_bytes_restored"])
            self.assertLessEqual(row["maximum_absolute_value_error"], 1e-12)
            self.assertTrue(
                all(stage["flagged_metrics"] == ["MU", "BS", "HC"] for stage in row["stages"])
            )
        for key in (
            "whole_cohort_received",
            "scientific_admission",
            "sample_admission",
            "production_default_changed",
        ):
            self.assertFalse(report[key])

    def test_complete_named_schema_and_boundaries_fail(self):
        before = self.native.read_bytes()
        mutations = [
            lambda rows: rows[:-1],
            lambda rows: rows + [rows[0]],
            lambda rows: [rows[1], rows[0], *rows[2:]],
            lambda rows: [rows[0], rows[0], *rows[2:]],
            lambda rows: [
                [*row[:1], "unknown", *row[2:]] if i == 0 else row for i, row in enumerate(rows)
            ],
            lambda rows: [
                ["wrong-assay", *row[1:]] if i == 0 else row for i, row in enumerate(rows)
            ],
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                table(self.rust, SUMMARY_COLUMNS, mutate(self.rows))
                with self.assertRaises(ValueError):
                    replay_screen_shadow(self.native, self.rust)
                self.assertEqual(self.native.read_bytes(), before)
        for payload in (b"wrong\n", b"\0", b"x" * (SHADOW_LIMIT + 1), b"\xff"):
            self.rust.write_bytes(payload)
            with self.subTest(payload_bytes=len(payload)), self.assertRaises(ValueError):
                replay_screen_shadow(self.native, self.rust)
        self.rust.unlink()
        self.rust.symlink_to(self.native)
        with self.assertRaises(ValueError):
            replay_screen_shadow(self.native, self.rust)

    def test_bad_native_domain_and_candidate_denominators_fail(self):
        for column, token in (
            (5, "0"),
            (5, "101"),
            (6, "95"),
            (7, "9"),
            (5, "NA"),
            (5, "1500001"),
            (5, "99999999"),
            (5, "-1"),
        ):
            rows = [row.copy() for row in self.rows]
            for row in rows:
                row[column] = token
            table(self.rust, SUMMARY_COLUMNS, rows)
            with self.subTest(column=column, token=token), self.assertRaises(ValueError):
                replay_screen_shadow(self.native, self.rust)
        rows = [row.copy() for row in self.rows]
        rows[0][5] = "101"
        table(self.rust, SUMMARY_COLUMNS, rows)
        with self.assertRaises(ValueError):
            replay_screen_shadow(self.native, self.rust)
        table(self.rust, SUMMARY_COLUMNS, self.rows)
        rows = [row.copy() for row in self.rows]
        rows[4][2] = "NA"
        table(self.native, SUMMARY_COLUMNS, rows)
        with self.assertRaises(ValueError):
            replay_screen_shadow(self.native, self.rust)

    def test_candidate_rejection_and_interruption_restore_native(self):
        cases = (
            (2, "NA"),
            (2, "NaN"),
            (2, "inf"),
            (2, "10.00000001"),
            (3, "9.5"),
            (4, "FALSE"),
            (4, "true"),
        )
        for column, token in cases:
            rows = [row.copy() for row in self.rows]
            rows[0][column] = token
            table(self.rust, SUMMARY_COLUMNS, rows)
            observed = []
            with (
                self.subTest(column=column, token=token),
                patch.object(
                    qc, "read_sample_screen", side_effect=self.observed_receiver(observed)
                ),
                self.assertRaises(ValueError),
            ):
                replay_screen_shadow(self.native, self.rust)
            self.assertEqual(len(observed), 3)
            self.assertEqual(observed[0], observed[2])
        table(self.rust, SUMMARY_COLUMNS, self.rows)
        observed = []
        original = self.observed_receiver(observed)

        def interrupt(path):
            result = original(path)
            if len(observed) == 2:
                raise KeyboardInterrupt
            return result

        with patch.object(qc, "read_sample_screen", side_effect=interrupt):
            with self.assertRaises(KeyboardInterrupt):
                replay_screen_shadow(self.native, self.rust)
        self.assertEqual(len(observed), 3)
        self.assertEqual(observed[0], observed[2])

    def test_shared_parser_preserves_all_five_native_rules(self):
        target = self.root / "screen.tsv"
        rows = [row[1:5] for row in self.rows[:5]]
        table(target, SCREEN_COLUMNS, rows)
        self.assertEqual(
            [row["metric"] for row in qc.read_sample_screen(target)], list(qc.SCREEN_THRESHOLDS)
        )
        variants = [
            rows[:-1],
            rows + [rows[0]],
            [rows[1], rows[0], *rows[2:]],
            [rows[0], rows[0], *rows[2:]],
            [[*rows[0], "extra"], *rows[1:]],
            [rows[0][:-1], *rows[1:]],
        ]
        for variant in variants:
            table(target, SCREEN_COLUMNS, variant)
            with self.assertRaises(ValueError):
                qc.read_sample_screen(target)
        for token in ("NA", "NaN", "inf", "-0.1", "1.1"):
            changed = [row.copy() for row in rows]
            changed[-1][1] = token
            table(target, SCREEN_COLUMNS, changed)
            with self.subTest(token=token), self.assertRaises(ValueError):
                qc.read_sample_screen(target)

    def test_input_mutation_and_failed_fallback_are_not_accepted(self):
        observed = []
        original = self.observed_receiver(observed)

        def mutate(path):
            result = original(path)
            if len(observed) == 1:
                self.rust.write_bytes(self.rust.read_bytes() + b"\n")
            return result

        with patch.object(qc, "read_sample_screen", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "source summaries changed"):
                replay_screen_shadow(self.native, self.rust)
        table(self.rust, SUMMARY_COLUMNS, self.rows)
        observed.clear()

        def corrupt_restoration(path):
            result = original(path)
            if len(observed) == 3:
                path.write_text("changed restoration\n", encoding="utf-8")
            return result

        with patch.object(qc, "read_sample_screen", side_effect=corrupt_restoration):
            with self.assertRaisesRegex(ValueError, "fallback restoration differs"):
                replay_screen_shadow(self.native, self.rust)

    def test_hosted_cli_retains_success_and_failure_without_overwrite(self):
        arguments = [str(self.native), str(self.rust), str(self.root / "report.json")]
        hosted = {
            "GITHUB_ACTIONS": "true",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "GITHUB_SHA": "a" * 40,
        }
        with patch.dict(os.environ, hosted):
            self.assertEqual(screen_shadow_cli(arguments), 0)
        report = json.loads(Path(arguments[-1]).read_text())
        self.assertEqual(report["status"], "passed")
        self.assertEqual(len(report["source_sha256"]), 4)
        self.assertEqual(report["source_revision_reported_by_github"], "a" * 40)
        with self.assertRaises(ValueError):
            screen_shadow_cli(arguments)
        arguments[-1] = str(self.root / "failure.json")
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            self.assertEqual(screen_shadow_cli(arguments), 1)
        self.assertEqual(json.loads(Path(arguments[-1]).read_text())["status"], "failed")
        arguments[-1] = str(self.native.parent / "inside.json")
        with self.assertRaises(ValueError):
            screen_shadow_cli(arguments)
        with self.assertRaises(ValueError):
            screen_shadow_cli([])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--screen-shadow"]:
        raise SystemExit(screen_shadow_cli(sys.argv[2:]))
    unittest.main()
