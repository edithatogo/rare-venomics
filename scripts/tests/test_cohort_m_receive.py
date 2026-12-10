"""Invented candidate exchange; process doubles are not native numerical evidence."""

import csv
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cohort_m_receive as exchange
import cohort_native_qc as qc
import post_qc_design as design
from test_cohort_native_qc import (
    INVENTED_DENOMINATOR_SHA256,
    INVENTED_IDS,
    process_double_output,
)
from test_post_qc_design import fixtures


class CandidateExchange(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.manifest = self.root / "manifest.json"
        self.qc_dir = self.root / "qc"
        self.decisions = self.root / "decisions.json"
        self.design = self.root / "data/silver/design.json"
        self.out = self.root / "data/silver/exchange"
        self.coordinates = self.root / "coordinates.tsv"
        self.runtime = self.root / "invented-rscript"
        self.runtime.write_text("# Process double, never native execution.\n")
        self.runtime.chmod(0o700)
        self.source = self.root / "research/qualification/t01-cohort-resolution-2026-12-08.json"
        self.m, self.i, self.q, self.d = fixtures()
        self.enterContext(patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}))
        self.enterContext(patch.object(qc, "DENOMINATOR", len(INVENTED_IDS)))
        self.enterContext(patch.object(qc, "DENOMINATOR_SHA256", INVENTED_DENOMINATOR_SHA256))
        self.write_table(
            self.coordinates,
            exchange.COORDINATE_COLUMNS,
            [
                [
                    probe,
                    "hg38",
                    "chr1",
                    2 * i + 1,
                    2 * i + 2,
                    "+",
                    2 * i,
                    2 * i + 2,
                    "chr1:0:1000",
                    "FALSE",
                    "same_anchor",
                ]
                for i, probe in enumerate(INVENTED_IDS)
            ],
        )
        self.coordinate_pin = self.enterContext(
            patch.object(exchange, "COORDINATE_SHA256", qc.digest(self.coordinates))
        )
        for attempt, decision in zip(self.q["assays"], self.d, strict=True):
            target = self.qc_dir / attempt["qc_key"]
            target.mkdir(parents=True)
            process_double_output(target)
            # Preserve unusual but valid literal native number serialization.
            probes = target / "probe-qc.tsv.gz"
            with gzip.open(probes, "rt") as stream:
                text = stream.read().replace("\t0\tFALSE", "\t-0.0000000000000000\tFALSE")
            with gzip.open(probes, "wt") as stream:
                stream.write(text)
            attempt.update(qc.native_outputs(target))
            decision["independent_review"] = True
        self.d[0]["decision"] = self.d[1]["decision"] = "exclude"
        self.bind()
        self.native = self.enterContext(
            patch.object(exchange.subprocess, "run", self.native_double)
        )

    @staticmethod
    def write_json(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = (json.dumps(value) + "\n").encode()
        path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    @staticmethod
    def write_table(path, header, rows):
        with path.open("w", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
            writer.writerow(header)
            writer.writerows(rows)

    def bind(self):
        mh = self.write_json(self.manifest, self.m)
        sh = self.write_json(self.source, {"candidate-cohort.local.json_sha256": mh})
        self.i.update(
            manifest_sha256=mh,
            source_receipt_sha256=sh,
            scientific_admission=False,
            duplicate_channel_groups=0,
            duplicate_pair_groups=0,
            selected_assays=40,
            selected_channels_crc_checked=80,
        )
        ih = self.write_json(self.qc_dir / "integrity/receipt.local.json", self.i)
        self.q.update(
            scope="private_selected_hm450_qc_execution",
            scientific_admission=False,
            sample_admission=False,
            n1_frozen=False,
            disease_effects_fitted=False,
            source_sha256={
                "manifest": mh,
                "source_receipt": sh,
                "native_qc": qc.digest(Path(qc.__file__).with_name("native_cohort_qc.R")),
                "binding": qc.digest(Path(qc.__file__)),
                "archive_preflight": qc.digest(Path(qc.preflight.__file__)),
            },
            integrity_receipt_sha256=ih,
        )
        qh = self.write_json(self.qc_dir / "receipt.local.json", self.q)
        self.write_json(
            self.decisions, {"manifest_sha256": mh, "qc_receipt_sha256": qh, "decisions": self.d}
        )
        self.design.unlink(missing_ok=True)
        design.receive(self.root, self.manifest, self.qc_dir, self.decisions, self.design)

    def native_double(self, command, **kwargs):
        self.assertEqual(command[3], "candidate-preflight")
        bundle, pin, output = Path(command[4]), command[5], Path(command[6])
        output.mkdir()
        with (bundle / "M.tsv").open() as stream:
            rows = list(csv.reader(stream, delimiter="\t"))
        samples = len(rows[0]) - 1
        self.write_table(
            output / "audit.tsv",
            [
                "probe",
                "eligible",
                "control_valid",
                "case_valid",
                "rank",
                "residual_df",
                "primary",
                "sensitivity",
            ],
            [[r[0], "TRUE", 0, 0, 0, 0, "FALSE", "FALSE"] for r in rows[1:]],
        )
        (output / "session-info.txt").write_text("Invented process double; no R ran.\n")
        values = {
            "scope": exchange.SCOPE,
            "status": "candidate_input_validated_no_inference",
            "manifest_sha256": pin,
            "audit_sha256": qc.digest(output / "audit.tsv"),
            "session_sha256": qc.digest(output / "session-info.txt"),
            "features": str(len(rows) - 1),
            "samples": str(samples),
            "R_version": "4.5.2",
            "family_readiness_report_only": "true",
            "scientific_admission": "false",
            "sample_admission": "false",
            "n1_frozen": "false",
            "disease_effects_fitted": "false",
        }
        self.write_table(output / "receipt.tsv", ["key", "value"], values.items())
        return subprocess.CompletedProcess(command, 0)

    def run_receive(self):
        return exchange.receive(
            self.root,
            self.manifest,
            self.qc_dir,
            self.decisions,
            self.design,
            self.coordinates,
            self.out,
            str(self.runtime),
        )

    def test_literal_m_axes_separate_studies_and_private_no_fit_receipt(self):
        result = self.run_receive()
        self.assertEqual(result["status"], "candidate_input_validated_no_inference")
        self.assertEqual([s["samples"] for s in result["studies"]], [20, 18])
        self.assertTrue(result["family_readiness_report_only"])
        for key in (
            "scientific_admission",
            "sample_admission",
            "n1_frozen",
            "disease_effects_fitted",
        ):
            self.assertIs(result[key], False)
        first = self.out / "GSE97362"
        with (first / "M.tsv").open() as stream:
            rows = list(csv.reader(stream, delimiter="\t"))
        self.assertEqual(rows[0][1:], [f"qc-{i:04d}" for i in range(3, 23)])
        self.assertEqual([r[0] for r in rows[1:]], INVENTED_IDS)
        self.assertEqual(rows[1][1:], ["-0.0000000000000000"] * 20)
        self.assertEqual(rows[3][1:], ["NA"] * 20)
        self.assertEqual((first / "M.tsv").stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.out.joinpath("receipt.local.json").stat().st_mode & 0o777, 0o600)
        self.assertIn(exchange.SCOPE, (first / "manifest.tsv").read_text())
        self.assertNotIn("invented-GSE", (first / "samples.tsv").read_text())
        before = qc.digest(first / "M.tsv")
        with self.assertRaises(FileExistsError):
            self.run_receive()
        self.assertEqual(qc.digest(first / "M.tsv"), before)

    def test_held_or_stale_adjudication_and_design_cannot_create_bundle(self):
        self.d[2]["decision"] = "hold"
        self.bind()
        with self.assertRaises(ValueError):
            self.run_receive()
        self.assertFalse(self.out.exists())
        self.d[2]["decision"] = "retain"
        self.bind()
        self.decisions.write_bytes(self.decisions.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            self.run_receive()
        self.bind()
        record = json.loads(self.design.read_text())
        record["studies"][0]["retained"] += 1
        self.write_json(self.design, record)
        with self.assertRaises(ValueError):
            self.run_receive()
        self.assertFalse(self.out.exists())

    def test_changed_native_bytes_and_corrupt_stream_rejected_without_native_call(self):
        path = self.qc_dir / "qc-0003/probe-qc.tsv.gz"
        original = path.read_bytes()
        for damaged in (original + b"unreviewed", original[:-8]):
            with self.subTest(damaged=len(damaged)):
                path.write_bytes(damaged)
                with patch.object(exchange.subprocess, "run") as native:
                    result = self.run_receive()
                self.assertEqual(result["status"], "failed")
                native.assert_not_called()
                self.assertTrue((self.out / "receipt.local.json").is_file())
                shutil.rmtree(self.out)
        path.write_bytes(original)

    def test_native_receipt_hash_mismatch_is_not_satisfied_by_rehashed_current_files(self):
        self.q["assays"][2]["output_sha256"]["probe-qc.tsv.gz"] = "0" * 64
        self.bind()
        with patch.object(exchange.subprocess, "run") as native:
            result = self.run_receive()
        self.assertEqual(result["status"], "failed")
        native.assert_not_called()

    def test_rebound_receipts_cannot_substitute_an_unqualified_qc_producer(self):
        self.q["source_sha256"]["native_qc"] = "0" * 64
        qh = self.write_json(self.qc_dir / "receipt.local.json", self.q)
        declared = json.loads(self.decisions.read_text())
        declared["qc_receipt_sha256"] = qh
        self.write_json(self.decisions, declared)
        self.design.unlink()
        design.receive(self.root, self.manifest, self.qc_dir, self.decisions, self.design)
        with self.assertRaisesRegex(ValueError, "producer identity"):
            self.run_receive()
        self.assertFalse(self.out.exists())

    def test_success_exit_with_an_undeclared_native_output_rejects(self):
        def extra_output(command, **kwargs):
            answer = self.native_double(command, **kwargs)
            (Path(command[6]) / "unexpected.tsv").write_text("undeclared output\n")
            return answer

        with patch.object(exchange.subprocess, "run", side_effect=extra_output):
            result = self.run_receive()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["error_type"], "ValueError")
        self.assertIs(result["disease_effects_fitted"], False)

    def test_interruption_retains_a_failed_private_attempt_and_propagates(self):
        with (
            patch.object(exchange.subprocess, "run", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.run_receive()
        result = json.loads((self.out / "receipt.local.json").read_text())
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["error_type"], "KeyboardInterrupt")
        self.assertIs(result["scientific_admission"], False)
        self.assertTrue((self.out / "GSE97362/M.tsv").is_file())
        self.assertEqual((self.out / "receipt.local.json").stat().st_mode & 0o777, 0o600)

    def test_reference_identity_and_private_paths_fail_closed(self):
        self.coordinates.write_bytes(self.coordinates.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            self.run_receive()
        self.assertFalse(self.out.exists())
        self.out = self.root / "public"
        with self.assertRaises(ValueError):
            self.run_receive()
        with patch.dict(
            os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted"}
        ):
            with self.assertRaises(ValueError):
                self.run_receive()

    def test_single_control_is_structurally_ready_but_outside_named_consumer_domain(self):
        for row in self.m["samples"][:22]:
            row["role"] = "case"
        self.m["samples"][2]["role"] = "control"
        self.bind()
        self.assertEqual(json.loads(self.design.read_text())["status"], "design_ready_for_review")
        with self.assertRaisesRegex(ValueError, "named consumer domain"):
            self.run_receive()
        self.assertFalse(self.out.exists())

    def test_rehashed_misaligned_reference_and_native_success_with_wrong_receipt_reject(self):
        rows = self.coordinates.read_text().splitlines()
        rows[1], rows[2] = rows[2], rows[1]
        self.coordinates.write_text("\n".join(rows) + "\n")
        with patch.object(exchange, "COORDINATE_SHA256", qc.digest(self.coordinates)):
            result = self.run_receive()
        self.assertEqual(result["status"], "failed")
        self.assertFalse((self.out / "GSE97362/native").exists())
        shutil.rmtree(self.out)
        rows[1], rows[2] = rows[2], rows[1]
        self.coordinates.write_text("\n".join(rows) + "\n")

        def wrong_receipt(command, **kwargs):
            answer = self.native_double(command, **kwargs)
            path = Path(command[6]) / "receipt.tsv"
            path.write_text(
                path.read_text().replace(
                    "disease_effects_fitted\tfalse", "disease_effects_fitted\ttrue"
                )
            )
            return answer

        with patch.object(exchange.subprocess, "run", side_effect=wrong_receipt):
            result = self.run_receive()
        self.assertEqual(result["status"], "failed")

    def test_cli_and_unavailable_runtime_preserve_private_no_fit_boundary(self):
        with (
            patch.object(exchange.shutil, "which", return_value=None),
            self.assertRaises(ValueError),
        ):
            self.run_receive()
        arguments = ["cohort_m_receive"]
        for name, path in (
            ("manifest", self.manifest),
            ("qc-dir", self.qc_dir),
            ("decisions", self.decisions),
            ("design-receipt", self.design),
            ("coordinates", self.coordinates),
            ("out", self.out),
            ("rscript", self.runtime),
        ):
            arguments.extend(["--" + name, str(path)])
        with (
            patch.object(exchange, "ROOT", self.root),
            patch.object(sys, "argv", arguments),
            self.assertRaises(SystemExit) as stopped,
        ):
            exchange.main()
        self.assertEqual(stopped.exception.code, 0)
        result = json.loads((self.out / "receipt.local.json").read_text())
        self.assertIs(result["disease_effects_fitted"], False)

    def test_native_failure_retains_attempt_and_input_change_after_execution_fails(self):
        with patch.object(
            exchange.subprocess, "run", return_value=subprocess.CompletedProcess([], 9)
        ):
            result = self.run_receive()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["studies"][0]["exit_code"], 9)
        self.assertTrue((self.out / "GSE97362/M.tsv").is_file())
        shutil.rmtree(self.out)

        def mutate(command, **kwargs):
            answer = self.native_double(command, **kwargs)
            path = self.qc_dir / "qc-0003/probe-qc.tsv.gz"
            path.write_bytes(path.read_bytes() + b"changed after parse")
            return answer

        with patch.object(exchange.subprocess, "run", side_effect=mutate):
            result = self.run_receive()
        self.assertEqual(result["status"], "failed")


if __name__ == "__main__":
    unittest.main()
