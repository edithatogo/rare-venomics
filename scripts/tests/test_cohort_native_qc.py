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
