"""Invented process-double checks; no native or scientific qualification is claimed."""

import json
import os
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cohort_qc_orchestration as orchestration
import test_cohort_native_qc as native_fixture


class CohortOrchestration(unittest.TestCase):
    bind_archives = native_fixture.CohortNativeQC.bind_archives

    def setUp(self):
        native_fixture.CohortNativeQC.setUp(self)
        self.prepared = self.root / "data/silver/prepared"
        self.cache = self.root / "data/silver/qc-cache"
        self.aggregate = self.root / "data/silver/qc"
        self.calls = []
        self.lock = threading.Lock()
        self.runtime_bytes = b"Invented runtime session; no R execution.\n"
        self.prepare_sha256 = "0" * 64

    def invoke(self, command, **kwargs):
        if command[2] == "-e":
            self.assertEqual(command[3], orchestration.RUNTIME_PROBE)
            return subprocess.CompletedProcess(command, 0, self.runtime_bytes, b"")
        with self.lock:
            self.calls.append(command)
        self.assertEqual(command[1:3], ["--vanilla", str(self.native)])
        self.assertEqual(kwargs["timeout"], 1800)
        self.assertFalse(kwargs["check"])
        kwargs["stdout"].write("Invented native process output.\n")
        output = Path(command[4])
        native_fixture.process_double_output(output)
        for path in output.iterdir():
            path.chmod(0o600)
        return subprocess.CompletedProcess(command, 0)

    def freeze(self):
        result = orchestration.prepare(
            self.root, self.manifest, self.root, self.prepared, sys.executable
        )
        self.assertEqual(result["status"], "prepared")
        self.prepare_sha256 = result["prepare_sha256"]
        saved = self.prepared / "prepare.local.json"
        self.assertEqual(self.prepare_sha256, orchestration.qc.digest(saved))
        self.assertNotIn("prepare_sha256", json.loads(saved.read_text()))
        return self.prepared / "prepare.local.json"

    def run_qc(self, prepared):
        return orchestration.run(
            self.root,
            prepared,
            self.cache,
            self.aggregate,
            expected_prepare_sha256=self.prepare_sha256,
        )

    def test_whole40_freeze_parallel_groups_private_assembly_and_exact_reuse(self):
        barrier = threading.Barrier(2, timeout=5)

        def concurrent(command, **kwargs):
            if command[2] != "-e" and Path(command[4]).name in {"qc-0001", "qc-0023"}:
                barrier.wait()
            return self.invoke(command, **kwargs)

        with patch.object(orchestration.subprocess, "run", side_effect=concurrent):
            prepared = self.freeze()
            result = self.run_qc(prepared)
            self.assertEqual(result["status"], "qc_execution_completed_pending_adjudication")
            self.assertEqual(len(self.calls), 40)
            self.assertEqual(
                [r["qc_key"] for r in result["assays"]], [f"qc-{n:04d}" for n in range(1, 41)]
            )
            self.assertEqual([len(c["assays"]) for c in result["cohorts"]], [22, 18])
            self.assertTrue(all(not c["reused"] for c in result["cohorts"]))
            self.assertTrue(all(c["flagged_metrics"] == 1 for c in result["assays"]))
            for key in orchestration.FLAGS:
                self.assertIs(result[key], False)
            saved = json.loads((self.aggregate / "receipt.local.json").read_text())
            self.assertEqual(saved, result)
            for path in self.aggregate.rglob("*"):
                self.assertEqual(path.stat().st_mode & 0o777, 0o700 if path.is_dir() else 0o600)
            original_hashes = [r["output_sha256"] for r in result["assays"]]
            self.aggregate = self.aggregate.with_name("qc-reused")
            again = self.run_qc(prepared)
            self.assertEqual(again["status"], "qc_execution_completed_pending_adjudication")
            self.assertEqual(len(self.calls), 40)
            self.assertTrue(all(c["reused"] for c in again["cohorts"]))
            self.assertEqual([r["output_sha256"] for r in again["assays"]], original_hashes)

    def test_failed_cohort_keeps_other_complete_cache_and_retry_reuses_it(self):
        def fail_one(command, **kwargs):
            if command[2] != "-e" and Path(command[4]).name == "qc-0001":
                with self.lock:
                    self.calls.append(command)
                kwargs["stdout"].write("Invented failed process.\n")
                return subprocess.CompletedProcess(command, 7)
            return self.invoke(command, **kwargs)

        with patch.object(orchestration.subprocess, "run", side_effect=fail_one):
            prepared = self.freeze()
            result = self.run_qc(prepared)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(len(result["assays"]), 40)
        self.assertEqual(len(self.calls), 40)
        self.assertEqual(result["cohorts"][0]["status"], "failed")
        self.assertIn(".attempt-", result["cohorts"][0]["cache_path"])
        self.assertEqual(
            result["cohorts"][1]["status"], "qc_execution_completed_pending_adjudication"
        )
        self.assertTrue(Path(result["cohorts"][0]["cache_path"]).is_dir())
        self.aggregate = self.aggregate.with_name("qc-retry")
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            again = self.run_qc(prepared)
        self.assertEqual(again["status"], "qc_execution_completed_pending_adjudication")
        self.assertEqual(len(self.calls), 62)
        self.assertEqual([c["reused"] for c in again["cohorts"]], [False, True])

    def test_corrupt_completed_cache_is_held_without_overwrite_or_rerun(self):
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            prepared = self.freeze()
            result = self.run_qc(prepared)
            cache = Path(result["cohorts"][0]["cache_path"])
            bad = cache / "qc-0001/session-info.txt"
            bad.write_text("changed retained output\n")
            self.aggregate = self.aggregate.with_name("qc-corrupt")
            again = self.run_qc(prepared)
        self.assertEqual(again["status"], "failed")
        self.assertEqual(len(self.calls), 40)
        self.assertEqual(bad.read_text(), "changed retained output\n")
        self.assertEqual(again["cohorts"][0]["error_type"], "ValueError")
        self.assertTrue(again["cohorts"][1]["reused"])

    def test_frozen_input_or_runtime_drift_prevents_cache_use(self):
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            prepared = self.freeze()
            self.runtime_bytes += b"Changed runtime.\n"
            with self.assertRaisesRegex(ValueError, "runtime environment"):
                self.run_qc(prepared)
            self.runtime_bytes = b"Invented runtime session; no R execution.\n"
            self.native.write_text("changed producer\n")
            with self.assertRaisesRegex(ValueError, "source or runtime bytes"):
                self.run_qc(prepared)
        self.assertFalse(self.aggregate.exists())
        self.assertEqual(self.calls, [])

    def test_channel_change_fails_whole_selection_before_native_execution(self):
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            prepared = self.freeze()
            (self.prepared / "inputs/qc-0001/sample_Grn.idat").write_text("changed")
            with self.assertRaisesRegex(ValueError, "materialized channel"):
                self.run_qc(prepared)
        self.assertEqual(self.calls, [])

    def test_preparation_rejects_subset_and_duplicates_without_native_qc(self):
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            self.manifest.write_text(
                json.dumps({"analysis_admitted": False, "samples": self.rows[:22]})
            )
            (self.source / "t01-cohort-resolution-2026-12-08.json").write_text(
                json.dumps(
                    {"candidate-cohort.local.json_sha256": orchestration.qc.digest(self.manifest)}
                )
            )
            result = orchestration.prepare(
                self.root, self.manifest, self.root, self.prepared, sys.executable
            )
            self.assertEqual(result["status"], "failed")
            self.prepare_sha256 = result["prepare_sha256"]
            with self.assertRaisesRegex(ValueError, "preparation has not passed"):
                self.run_qc(self.prepared / "prepare.local.json")
        self.assertEqual(self.calls, [])

    def test_duplicate_channel_review_remains_held_without_materialization(self):
        series = "GSE97362"
        name, payload = self.items[series][0]
        self.items[series][2] = (self.items[series][2][0], payload)
        self.bind_archives()
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            result = orchestration.prepare(
                self.root, self.manifest, self.root, self.prepared, sys.executable
            )
        self.assertEqual(result["status"], "duplicate_review_required")
        self.assertFalse((self.prepared / "inputs").exists())
        self.assertEqual(self.calls, [])

    def test_tampered_preparation_inventory_and_environment_fail_closed(self):
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            prepared = self.freeze()
            original = prepared.read_bytes()
            for field in ("assays", "environment", "integrity_receipt_sha256"):
                with self.subTest(field=field):
                    value = json.loads(original)
                    if field == "assays":
                        value[field] = list(reversed(value[field]))
                    elif field == "environment":
                        value[field]["machine"] = "invented-other-machine"
                    else:
                        value[field] = "0" * 64
                    prepared.write_text(json.dumps(value))
                    with self.assertRaises(ValueError):
                        self.run_qc(prepared)
            prepared.write_bytes(original)
        self.assertEqual(self.calls, [])
        self.assertFalse(self.aggregate.exists())

    def test_rehashed_changed_producer_is_rejected_before_any_runtime_invocation(self):
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            prepared = self.freeze()
        self.native.write_text("changed producer with self-rehashed receipt\n")
        value = json.loads(prepared.read_text())
        value["source_sha256"]["native_qc"] = orchestration.qc.digest(self.native)
        prepared.write_text(json.dumps(value))
        with patch.object(orchestration.subprocess, "run") as native:
            with self.assertRaisesRegex(ValueError, "independently expected SHA-256"):
                self.run_qc(prepared)
            native.assert_not_called()
        self.assertFalse(self.aggregate.exists())
        self.assertFalse(self.cache.exists())

    def test_cache_false_success_and_nonprivate_permissions_cannot_be_reused(self):
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            prepared = self.freeze()
            result = self.run_qc(prepared)
            directory = Path(result["cohorts"][0]["cache_path"])
            receipt = directory / "receipt.local.json"
            original = receipt.read_bytes()
            value = json.loads(original)
            value["scientific_admission"] = True
            receipt.write_text(json.dumps(value))
            self.aggregate = self.aggregate.with_name("qc-false-success")
            held = self.run_qc(prepared)
            self.assertEqual(held["status"], "failed")
            self.assertEqual(held["cohorts"][0]["error_type"], "ValueError")
            receipt.write_bytes(original)
            receipt.chmod(0o644)
            self.aggregate = self.aggregate.with_name("qc-nonprivate")
            held = self.run_qc(prepared)
            self.assertEqual(held["status"], "failed")
            self.assertEqual(held["cohorts"][0]["error_type"], "ValueError")
        self.assertEqual(len(self.calls), 40)

    def test_cache_cohort_schema_and_per_assay_admission_are_revalidated(self):
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            prepared = self.freeze()
            result = self.run_qc(prepared)
            path = Path(result["cohorts"][0]["cache_path"]) / "receipt.local.json"
            original = path.read_bytes()
            for field in ("schema_version", "series", "sample_admission"):
                with self.subTest(field=field):
                    value = json.loads(original)
                    if field == "sample_admission":
                        value["assays"][0][field] = True
                    elif field == "schema_version":
                        value[field] = True
                    else:
                        value[field] = "GSE000000"
                    path.write_text(json.dumps(value))
                    self.aggregate = self.aggregate.with_name("invalid-cache-" + field)
                    held = self.run_qc(prepared)
                    self.assertEqual(held["status"], "failed")
                    self.assertEqual(held["cohorts"][0]["error_type"], "ValueError")
                    self.assertTrue(held["cohorts"][1]["reused"])
            path.write_bytes(original)
        self.assertEqual(len(self.calls), 40)

    def test_linked_cache_parent_cannot_redirect_private_outputs(self):
        outside = self.root / "outside-cache"
        outside.mkdir()
        self.cache.mkdir(parents=True, mode=0o700)
        (self.cache / "GSE97362").symlink_to(outside, target_is_directory=True)
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            prepared = self.freeze()
            result = self.run_qc(prepared)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["cohorts"][0]["reason"], "linked cohort cache parent is forbidden")
        self.assertEqual(list(outside.iterdir()), [])
        self.assertEqual(len(self.calls), 18)
        self.assertEqual(
            result["cohorts"][1]["status"], "qc_execution_completed_pending_adjudication"
        )

    def test_input_mutation_during_native_run_cannot_commit_completed_cache(self):
        changed = False

        def mutate(command, **kwargs):
            nonlocal changed
            completed = self.invoke(command, **kwargs)
            if command[2] != "-e" and not changed:
                changed = True
                Path(command[3] + "_Grn.idat").write_text("changed during invocation")
            return completed

        with patch.object(orchestration.subprocess, "run", side_effect=mutate):
            prepared = self.freeze()
            result = self.run_qc(prepared)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["error_type"], "ValueError")
        self.assertTrue(any(c["status"] == "failed" for c in result["cohorts"]))
        self.assertTrue(
            any(
                c["status"] == "qc_execution_completed_pending_adjudication"
                for c in result["cohorts"]
            )
        )
        failed_dirs = list(self.cache.glob("*/*.attempt-*"))
        self.assertEqual(len(failed_dirs), 1)
        failed = json.loads((failed_dirs[0] / "receipt.local.json").read_text())
        self.assertEqual(failed["status"], "failed")

    def test_private_path_and_hosted_route_rejected_before_runtime_call(self):
        with patch.object(orchestration.subprocess, "run", side_effect=self.invoke):
            with self.assertRaisesRegex(ValueError, "private ignored"):
                orchestration.prepare(
                    self.root, self.manifest, self.root, self.root / "public", sys.executable
                )
            with patch.dict(
                os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted"}
            ):
                with self.assertRaisesRegex(ValueError, "public hosted"):
                    orchestration.prepare(
                        self.root, self.manifest, self.root, self.prepared, sys.executable
                    )
                with self.assertRaisesRegex(ValueError, "public hosted"):
                    self.run_qc(self.prepared / "prepare.local.json")
        self.assertFalse(self.prepared.exists())

    def test_missing_native_runtime_and_failed_fingerprint_are_not_success(self):
        with patch.object(orchestration.shutil, "which", return_value=None):
            with self.assertRaisesRegex(ValueError, "unavailable"):
                orchestration.prepare(self.root, self.manifest, self.root, self.prepared)
        with patch.object(
            orchestration.subprocess,
            "run",
            return_value=subprocess.CompletedProcess([], 1, b"", b""),
        ):
            with self.assertRaisesRegex(ValueError, "fingerprint unavailable"):
                orchestration.prepare(
                    self.root, self.manifest, self.root, self.prepared, sys.executable
                )
        self.assertFalse(self.prepared.exists())


if __name__ == "__main__":
    unittest.main()
