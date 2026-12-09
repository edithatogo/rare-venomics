"""Invented archive/process-double tests; these do not qualify native numerical QC."""

import csv
import gzip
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
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cohort_native_qc as qc


def table(path, header, rows):
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def process_double_output(path):
    """Only the orchestration receipt schema is simulated, never numerical evidence."""
    for name in qc.NATIVE_FILES:
        (path / name).write_text("invented process-double output; not native QC\n")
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
            ("fixed_denominator", "408966"),
            ("valid_measurements", "2"),
            ("invalid_measurements", "408964"),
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
            ("fixed_denominator\t408966", "fixed_denominator\t408965"),
            ("valid_measurements\t2", "valid_measurements\t-2"),
            ("invalid_measurements\t408964", "invalid_measurements\t408965"),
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
