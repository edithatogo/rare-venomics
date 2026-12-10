"""Invented admission/receiving records; process doubles are not R qualification."""

import csv
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cohort_inference as inference
import cohort_native_qc as qc
import test_cohort_m_receive as exchange_tests


class InferenceBoundary(unittest.TestCase):
    def setUp(self):
        self.exchange = exchange_tests.CandidateExchange(methodName="runTest")
        self.exchange.setUp()
        self.addCleanup(self.exchange.doCleanups)
        self.root = self.exchange.root
        self.candidate = self.exchange.run_receive()
        self.assertEqual(self.candidate["status"], "candidate_input_validated_no_inference")
        self.candidate_path = self.exchange.out / "receipt.local.json"
        for entry in self.candidate["studies"]:
            folder = self.exchange.out / entry["series"] / "native"
            with (folder / "audit.tsv").open() as stream:
                rows = list(csv.reader(stream, delimiter="\t"))
            for row in rows[1:3]:
                row[-2:] = ["TRUE", "TRUE"]
            self.exchange.write_table(folder / "audit.tsv", rows[0], rows[1:])
            values = inference.read_kv(folder / "receipt.tsv")
            values["audit_sha256"] = qc.digest(folder / "audit.tsv")
            self.write_kv(folder / "receipt.tsv", values)
            entry["output_sha256"] = {
                name: qc.digest(folder / name) for name in entry["output_sha256"]
            }
        self.exchange.write_json(self.candidate_path, self.candidate)
        self.protocol = self.root / "data/silver/protocol"
        self.protocol.mkdir()
        self.evidence = self.protocol / "invented-evidence.txt"
        self.evidence.write_text("Invented evidence only; no real scientific acceptance.\n")
        self.n1_path = self.protocol / "n1.tsv"
        self.admission = self.protocol / "admission.tsv"
        self.n1 = {
            **inference.N1_RULES,
            "analysis_id": "invented-boundary-test",
            "frozen_at_utc": "2026-01-01T00:00:00Z",
            "model": "primary",
            "rscript_sha256": qc.digest(self.exchange.runtime),
            **{f"{key}_sha256": qc.digest(path) for key, path in inference.source_paths().items()},
        }
        for role in ("discovery", "replication"):
            entry = next(
                row
                for row in self.candidate["studies"]
                if row["series"] == self.n1[f"{role}_series"]
            )
            self.n1[f"{role}_manifest_sha256"] = entry["manifest_sha256"]
        for key in inference.N1_EVIDENCE:
            path = self.candidate_path if key == "candidate" else self.evidence
            self.n1.update({f"{key}_path": str(path), f"{key}_sha256": qc.digest(path)})
        self.a = {
            **inference.ADMISSION_RULES,
            **{f"{key}_sha256": value for key, value in self.candidate["input_sha256"].items()},
            "candidate_sha256": qc.digest(self.candidate_path),
        }
        self.write_kv(self.n1_path, self.n1)
        for key in inference.ADMISSION_EVIDENCE:
            path = self.n1_path if key == "n1" else self.evidence
            self.a.update({f"{key}_path": str(path), f"{key}_sha256": qc.digest(path)})
        self.write_kv(self.admission, self.a)
        self.out = self.root / "data/silver/analysis"
        self.calls = []
        self.enterContext(patch.object(inference.subprocess, "run", self.native_double))

    def write_kv(self, path, values):
        self.exchange.write_table(path, ["key", "value"], values.items())

    def rebind(self):
        self.exchange.write_json(self.candidate_path, self.candidate)
        self.n1["candidate_sha256"] = qc.digest(self.candidate_path)
        self.write_kv(self.n1_path, self.n1)
        self.a["n1_sha256"] = qc.digest(self.n1_path)
        self.a["candidate_sha256"] = qc.digest(self.candidate_path)
        self.write_kv(self.admission, self.a)

    def native_double(self, command, **kwargs):
        role, output = command[4], Path(command[5])
        self.assertEqual(command[-2:], [qc.digest(self.admission), qc.digest(self.n1_path)])
        self.calls.append(role)
        output.mkdir()
        folder = self.exchange.out / self.n1[f"{role}_series"]
        shutil.copyfile(folder / "native/audit.tsv", output / "audit.tsv")
        (output / "session-info.txt").write_text("Invented process double; no R executed.\n")
        self.write_kv(
            output / "resources.tsv",
            {
                "scope": "native_R_process",
                "peak_rss_kib": "unknown",
                "source": "Linux_proc_self_status_VmHWM",
                "entry_elapsed_seconds": "0.1",
            },
        )
        with (output / "audit.tsv").open() as stream:
            eligible = list(csv.DictReader(stream, delimiter="\t"))
        values = {
            "contract_id": inference.CONTRACT,
            "status": "completed",
            "role": role,
            "manifest_sha256": self.n1[f"{role}_manifest_sha256"],
            "admission_sha256": qc.digest(self.admission),
            "n1_sha256": qc.digest(self.n1_path),
            "candidate_sha256": qc.digest(self.candidate_path),
            "R_version": "4.5.2",
            "limma_version": "3.66.0",
            "disease_effects_fitted": "true",
        }
        for family in ("primary", "sensitivity"):
            ids = [row["probe"] for row in eligible if row[family] == "TRUE"]
            self.exchange.write_table(
                output / f"{family}.tsv",
                inference.FIT_COLUMNS,
                [
                    [probe, 0.2, 0.4, 0.5, 7, 10, p, bh, -0.8, 1.2]
                    for probe, p, bh in zip(ids, (0.01, 0.2), (0.02, 0.2), strict=True)
                ],
            )
            values[f"{family}_features"] = str(len(ids))
        for name in (
            "primary.tsv",
            "sensitivity.tsv",
            "audit.tsv",
            "session-info.txt",
            "resources.tsv",
        ):
            values[f"{name}_sha256"] = qc.digest(output / name)
        self.write_kv(output / "receipt.tsv", values)
        return subprocess.CompletedProcess(command, 0)

    def run_inference(self, **kwargs):
        kwargs.setdefault("admission_sha256", qc.digest(self.admission))
        kwargs.setdefault("n1_sha256", qc.digest(self.n1_path))
        return inference.run(
            self.root, self.admission, self.out, str(self.exchange.runtime), **kwargs
        )

    def test_invocation_requires_independently_expected_governing_hashes(self):
        with self.assertRaises(TypeError):
            inference.run(self.root, self.admission, self.out, str(self.exchange.runtime))
        self.assertEqual(self.calls, [])
        self.assertFalse(self.out.exists())

    def test_changed_launcher_rejects_before_native_launch(self):
        self.exchange.runtime.write_text("#!/bin/sh\n# Changed after fixture qualification.\n")
        with self.assertRaises(ValueError):
            self.run_inference()
        self.assertEqual(self.calls, [])
        self.assertFalse(self.out.exists())

    def test_governing_hashes_reject_absent_malformed_and_mismatched_values(self):
        for key in ("admission_sha256", "n1_sha256"):
            for value in ("", "ABC", "0" * 64):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.run_inference(**{key: value})
        self.assertEqual(self.calls, [])
        self.assertFalse(self.out.exists())

    def test_changed_valid_decisions_cannot_replace_the_expected_records(self):
        admission_pin, n1_pin = qc.digest(self.admission), qc.digest(self.n1_path)
        self.a["review_path"] = str(self.protocol / "second-invented-review.txt")
        Path(self.a["review_path"]).write_text("Another well-formed invented decision.\n")
        self.a["review_sha256"] = qc.digest(Path(self.a["review_path"]))
        self.rebind()
        with self.assertRaisesRegex(ValueError, "expected"):
            self.run_inference(admission_sha256=admission_pin, n1_sha256=n1_pin)
        self.n1["analysis_id"] = "other-valid-invented-analysis"
        self.rebind()
        with self.assertRaisesRegex(ValueError, "expected"):
            self.run_inference(n1_sha256=n1_pin)
        self.assertEqual(self.calls, [])
        self.assertFalse(self.out.exists())

    def test_historical_received_producer_remains_bound_without_reassembly(self):
        historical = "561225ad5da4b1c3ff72c39977fd69da1defcb4c747b3364cdad2af2e2f1c9de"
        self.candidate["receiver_sha256"]["native"] = historical
        self.rebind()
        result = self.run_inference()
        self.assertEqual(result["status"], "completed_pending_independent_export_receiving")
        self.assertEqual(self.candidate["receiver_sha256"]["native"], historical)
        self.assertNotEqual(self.n1["native_consumer_sha256"], historical)

    def receiving(self):
        selection = self.out / "discovery-selection.tsv"
        values = inference.read_kv(selection)
        path = self.protocol / "invented-independent-receiving.tsv"
        self.write_kv(
            path,
            {
                "contract_id": inference.CONTRACT,
                "status": "independent_discovery_export_accepted",
                "n1_sha256": qc.digest(self.n1_path),
                "admission_sha256": qc.digest(self.admission),
                "selection_sha256": qc.digest(selection),
                "discovery_receipt_sha256": values["discovery_receipt_sha256"],
                "review_path": str(self.evidence),
                "review_sha256": qc.digest(self.evidence),
            },
        )
        return selection, path

    def test_discovery_stops_before_independent_receiving_then_explicit_replication(self):
        before = self.candidate_path.read_bytes()
        result = self.run_inference()
        self.assertEqual(result["status"], "completed_pending_independent_export_receiving")
        self.assertEqual(self.calls, ["discovery"])
        self.assertFalse(result["independent_export_acceptance"])
        self.assertFalse((self.out / "replication").exists())
        self.assertEqual(self.candidate_path.read_bytes(), before)
        self.assertEqual((self.out / "receipt.local.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o700)
        selection, receiving = self.receiving()
        self.out = self.root / "data/silver/replication-attempt"
        result = self.run_inference(
            role="replication", discovery_freeze=selection, independent_receiving=receiving
        )
        self.assertEqual(result["status"], "completed_pending_independent_export_receiving")
        self.assertEqual(self.calls, ["discovery", "replication"])
        self.assertFalse(result["region_inference"])
        self.assertFalse(result["pathway_inference"])
        with self.assertRaises(FileExistsError):
            self.run_inference(
                role="replication", discovery_freeze=selection, independent_receiving=receiving
            )

    def test_held_n1_semantics_or_source_fail_before_native_execution(self):
        original = dict(self.n1)
        for key in (
            *inference.N1_RULES,
            "analysis_id",
            "model",
            "native_consumer_sha256",
            "native_inference_sha256",
            "orchestrator_sha256",
        ):
            with self.subTest(key=key):
                self.n1 = {**original, key: "INVALID"}
                self.rebind()
                with self.assertRaises(ValueError):
                    self.run_inference()
                self.assertFalse(self.out.exists())
        self.n1 = {**original, "frozen_at_utc": "2999-01-01T00:00:00Z"}
        self.rebind()
        with self.assertRaises(ValueError):
            self.run_inference()
        self.assertEqual(self.calls, [])

    def test_held_admission_or_unbound_candidate_rejects(self):
        original = dict(self.a)
        for key in (*inference.ADMISSION_RULES, "manifest_sha256", "candidate_sha256"):
            self.a = {**original, key: "held"}
            self.write_kv(self.admission, self.a)
            with self.assertRaises(ValueError):
                self.run_inference()
        self.a = original
        self.write_kv(self.admission, self.a)
        for key, value in (
            ("scope", "synthetic_only"),
            ("status", "failed"),
            ("model", "array_row"),
            ("n1_frozen", True),
            ("family_readiness_report_only", False),
        ):
            original_value = self.candidate[key]
            self.candidate[key] = value
            self.rebind()
            with self.assertRaises(ValueError):
                self.run_inference()
            self.candidate[key] = original_value
        self.assertFalse(self.out.exists())

    def test_wrong_bundle_or_native_receipt_identity_rejects(self):
        original = self.candidate["studies"][0].copy()
        for key, value in (
            ("manifest_sha256", "0" * 64),
            ("status", "failed"),
            ("features", 1),
            ("R_version", "4.5.0"),
            ("bundle_sha256", {}),
        ):
            self.candidate["studies"][0] = {**original, key: value}
            self.rebind()
            with self.assertRaises(ValueError):
                self.run_inference()
        self.candidate["studies"][0] = original
        self.rebind()
        path = self.exchange.out / original["series"] / "M.tsv"
        path.write_text(path.read_text() + "tampered\n")
        with self.assertRaises(ValueError):
            self.run_inference()

    def test_evidence_and_schema_are_not_optional(self):
        original = self.admission.read_bytes()
        for content in (
            b"key\tvalue\nstatus\t\n",
            b"key\tvalue\nstatus\tx\nstatus\tx\n",
            b"key\tvalue\nstatus\tx\n",
        ):
            self.admission.write_bytes(content)
            with self.assertRaises(ValueError):
                self.run_inference()
        self.admission.write_bytes(original)
        self.evidence.write_text("changed evidence\n")
        with self.assertRaises(ValueError):
            self.run_inference()
        for path, pin in (
            (Path("relative"), "0" * 64),
            (self.evidence, "bad"),
            (self.protocol / "missing", "0" * 64),
        ):
            with self.assertRaises(ValueError):
                inference.bind_evidence(
                    {"review_path": str(path), "review_sha256": pin}, ("review",)
                )
        alias = self.protocol / "alias.tsv"
        alias.symlink_to(self.admission)
        with self.assertRaises(ValueError):
            inference.read_kv(alias)

    def test_private_route_and_role_and_required_resume_inputs(self):
        for role, kwargs in (
            ("other", {}),
            ("replication", {}),
            ("discovery", {"discovery_freeze": self.evidence}),
        ):
            with self.assertRaises(ValueError):
                self.run_inference(role=role, **kwargs)
        with (
            patch.object(inference.shutil, "which", return_value=None),
            self.assertRaises(ValueError),
        ):
            self.run_inference()
        with (
            patch.dict(
                os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted"}
            ),
            self.assertRaises(ValueError),
        ):
            self.run_inference()
        self.out = self.root / "public"
        with self.assertRaises(ValueError):
            self.run_inference()
        self.assertEqual(self.calls, [])

    def test_replication_rejects_held_or_unbound_independent_receiving(self):
        self.run_inference()
        selection, receiving = self.receiving()
        values = inference.read_kv(receiving)
        for key in (
            "status",
            "n1_sha256",
            "admission_sha256",
            "selection_sha256",
            "discovery_receipt_sha256",
        ):
            self.write_kv(receiving, {**values, key: "held"})
            with self.assertRaises(ValueError):
                inference.discovery_receiving(
                    selection,
                    receiving,
                    self.n1,
                    qc.digest(self.n1_path),
                    qc.digest(self.admission),
                )
        self.write_kv(receiving, values)
        discovery_receipt = self.out / "discovery/receipt.tsv"
        discovery_receipt.write_text(discovery_receipt.read_text() + "changed\tevidence\n")
        with self.assertRaises(ValueError):
            inference.discovery_receiving(
                selection, receiving, self.n1, qc.digest(self.n1_path), qc.digest(self.admission)
            )

    def test_replication_rechecks_actual_discovery_output_inventory_and_bytes(self):
        self.run_inference()
        selection, receiving = self.receiving()
        folder = self.out / "discovery"
        primary = folder / "primary.tsv"
        original = primary.read_bytes()
        primary.write_bytes(original + b"altered\n")
        with self.assertRaises(ValueError):
            inference.discovery_receiving(
                selection, receiving, self.n1, qc.digest(self.n1_path), qc.digest(self.admission)
            )
        primary.unlink()
        with self.assertRaises(ValueError):
            inference.discovery_receiving(
                selection, receiving, self.n1, qc.digest(self.n1_path), qc.digest(self.admission)
            )
        primary.write_bytes(original)
        extra = folder / "extra.txt"
        extra.touch()
        with self.assertRaises(ValueError):
            inference.discovery_receiving(
                selection, receiving, self.n1, qc.digest(self.n1_path), qc.digest(self.admission)
            )
        extra.unlink()
        self.assertIn(
            primary,
            inference.discovery_receiving(
                selection, receiving, self.n1, qc.digest(self.n1_path), qc.digest(self.admission)
            ),
        )

    def test_failed_process_or_timeout_preserves_unknown_fit_state(self):
        for number, error in enumerate(
            (subprocess.CompletedProcess([], 9), subprocess.TimeoutExpired("invented", 3600))
        ):
            self.out = self.root / f"data/silver/failed-{number}"
            kwargs = (
                {"side_effect": error} if isinstance(error, Exception) else {"return_value": error}
            )
            with patch.object(inference.subprocess, "run", **kwargs):
                result = self.run_inference()
            self.assertEqual(result["status"], "failed")
            self.assertIsNone(result["disease_effects_fitted"])
            self.assertTrue((self.out / "receipt.local.json").is_file())

    def test_output_receiving_rejects_bad_status_extra_files_and_tampering(self):
        self.run_inference()
        folder = self.out / "discovery"
        receipt_path = folder / "receipt.tsv"
        original = inference.read_kv(receipt_path)

        def receive():
            return inference.receive_native(
                folder, "discovery", self.n1, qc.digest(self.admission), qc.digest(self.n1_path)
            )

        self.write_kv(receipt_path, {**original, "role": "replication"})
        with self.assertRaises(ValueError):
            receive()
        self.write_kv(receipt_path, original)
        (folder / "extra.txt").touch()
        with self.assertRaises(ValueError):
            receive()
        (folder / "extra.txt").unlink()
        primary = folder / "primary.tsv"
        raw = primary.read_bytes()
        primary.write_bytes(raw + b"\n")
        with self.assertRaises(ValueError):
            receive()
        primary.write_bytes(raw)
        self.write_kv(receipt_path, {**original, "primary_features": "999"})
        with self.assertRaises(ValueError):
            receive()
        self.write_kv(receipt_path, original)
        audit = folder / "audit.tsv"
        audit.write_text(audit.read_text().replace("TRUE", "FALSE", 1))
        self.write_kv(receipt_path, {**original, "audit.tsv_sha256": qc.digest(audit)})
        with self.assertRaises(ValueError):
            receive()

    def test_native_result_domains_and_whole_family_bh(self):
        self.run_inference()
        path = self.out / "discovery/primary.tsv"
        with path.open() as stream:
            reader = csv.reader(stream, delimiter="\t")
            header, *original = list(reader)
        for column, value in (
            ("id", "synthetic-x"),
            ("effect", "NaN"),
            ("p", "-1"),
            ("bh", "0.01"),
            ("ordinary_se", "-1"),
            ("moderated_se", "0"),
            ("residual_df", "4"),
            ("moderated_df", "6"),
            ("ci_lower", "9"),
        ):
            rows = [list(row) for row in original]
            rows[0][header.index(column)] = value
            self.exchange.write_table(path, header, rows)
            with self.assertRaises(ValueError):
                inference.fit_rows(path)
        self.exchange.write_table(path, header, [original[0], original[0]])
        with self.assertRaises(ValueError):
            inference.fit_rows(path)
        self.exchange.write_table(path, header[:-1], [original[0][:-1]])
        with self.assertRaises(ValueError):
            inference.fit_rows(path)

    def test_changed_source_or_input_during_fit_keeps_failed_receipt(self):
        def changed(command, **kwargs):
            result = self.native_double(command, **kwargs)
            self.evidence.write_text("changed during numerical process\n")
            return result

        with patch.object(inference.subprocess, "run", changed):
            result = self.run_inference()
        self.assertEqual(result["status"], "failed")
        self.assertIs(result["disease_effects_fitted"], True)

    def test_admission_changed_during_preflight_rejects_before_fitting(self):
        original = inference.exchange.native_result

        def changed(*args, **kwargs):
            result = original(*args, **kwargs)
            self.admission.write_bytes(self.admission.read_bytes() + b"\n")
            return result

        with (
            patch.object(inference.exchange, "native_result", changed),
            self.assertRaises(ValueError),
        ):
            self.run_inference()
        self.assertEqual(self.calls, [])
        self.assertFalse(self.out.exists())

    def test_cli_reports_pending_receiving_success(self):
        with (
            patch.object(inference, "ROOT", self.root),
            patch.object(
                sys,
                "argv",
                [
                    "cohort_inference.py",
                    "--admission",
                    str(self.admission),
                    "--admission-sha256",
                    qc.digest(self.admission),
                    "--n1-sha256",
                    qc.digest(self.n1_path),
                    "--out",
                    str(self.out),
                    "--rscript",
                    str(self.exchange.runtime),
                ],
            ),
            self.assertRaises(SystemExit) as exit_info,
        ):
            inference.main()
        self.assertEqual(exit_info.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
