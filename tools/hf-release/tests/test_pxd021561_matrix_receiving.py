"""Synthetic complete receiving for the fixed PXD021561 recovery matrix."""

from __future__ import annotations

import copy
import json
import unittest
from typing import Any

import test_pride_preservation_receiving as fixtures

receiver = fixtures.receiver
ROOT = fixtures.ROOT
Record = dict[str, Any]


class TestPxd021561MatrixReceiving(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = fixtures.TestPridePreservationReceiving("runTest")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.mode = json.loads((ROOT / receiver.PXD021561_RECOVERY["path"]).read_bytes())
        for binding in (receiver.PXD021561_RECOVERY, self.mode["initial_failed_receipt"]):
            source = ROOT / binding["path"]
            target = self.fixture.root / binding["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        self.convert_to_matrix()

    def convert_to_matrix(self) -> None:
        fixed = self.fixture
        original = copy.deepcopy(fixed.receipts[0])
        qualification = original.pop("pxd021561_qualification")
        for key in ("groups", "role_counts", "selected_bytes"):
            qualification.pop(key)
        hosted_template = copy.deepcopy(fixed.hosted[0])
        fixed.spec = {
            **fixed.spec,
            "dialect": receiver.PXD021561_DIALECT,
            "qualification_field": "pxd021561_recovery",
            "source_binding_paths": self.mode["source_binding_paths"],
            "recovery_contract_sha256": receiver.PXD021561_RECOVERY["sha256"],
        }
        entries = copy.deepcopy(fixed.admission["source_tree_entries"])
        entries[receiver.PXD021561_RECOVERY["path"]] = {
            key: receiver.PXD021561_RECOVERY[key] for key in ("git_blob", "size_bytes", "sha256")
        }
        fixed.tree["source_tree_entries"] = copy.deepcopy(entries)
        fixed.admission.update(
            dialect=receiver.PXD021561_DIALECT,
            receiver_contract_sha256=receiver.PXD021561_RECOVERY["sha256"],
            source_tree_entries=entries,
            source_bindings={path: row["sha256"] for path, row in entries.items()},
        )
        fixed.receiving.update(
            receiver_contract_sha256=receiver.PXD021561_RECOVERY["sha256"],
            historical_receipts=[copy.deepcopy(self.mode["initial_failed_receipt"])],
            jobs=[],
        )
        fixed.receipts, fixed.hosted = [], []
        for index, pin in enumerate(fixed.data["objects"]):
            group = next(
                row
                for row in fixed.data["groups"]
                if pin["opaque_object_id"] in row["opaque_object_ids"]
            )
            current = copy.deepcopy(qualification)
            current.update(
                record_type="fixed_pxd021561_object_qualification",
                object_index=index,
                indexed_objects=32,
                deposit_objects=34,
                selected_count=1,
                qualified_count=1,
                qualified_bytes=pin["source_size_bytes"],
                provider_checksum_algorithm_explicit=True,
                group_qualified=False,
                group_id=group["group_id"],
                group_selected_count=group["selected_count"],
                group_selected_bytes=group["selected_bytes"],
                qualified_role_counts={
                    role: int(role == pin["role"]) for role in fixed.data["role_counts"]
                },
                attempts=[fixed.measured(pin, exact=True)],
            )
            receipt = copy.deepcopy(original)
            receipt.update(
                source_bindings=copy.deepcopy(fixed.admission["source_bindings"]),
                source_before_validated=True,
                source_after_validated=True,
                pxd021561_recovery_contract_sha256=receiver.PXD021561_RECOVERY["sha256"],
                pxd021561_recovery=current,
            )
            job = {
                "object_index": index,
                "run_id": 7000,
                "run_attempt": 1,
                "job_id": 8000 + index,
                "run_conclusion": "success",
            }
            hosted = copy.deepcopy(hosted_template)
            artifact = hosted["artifact"]
            artifact.update(
                id=9000 + index,
                name=f"bronze-source-metadata-{'a' * 40}-7000-1-pxd021561-{index}",
                size_bytes=1234 + index,
                sha256=fixtures.hashed(["synthetic-recovery-artifact", index]),
            )
            hosted.update(object_index=index, job_id=job["job_id"])
            hosted["upload_step"].update(
                job_id=job["job_id"],
                artifact_id=artifact["id"],
                artifact_name=artifact["name"],
                artifact_sha256=artifact["sha256"],
                evidence_sha256=fixtures.hashed(["synthetic-recovery-upload", index]),
            )
            fixed.receiving["jobs"].append(job)
            fixed.receipts.append(receipt)
            fixed.hosted.append(hosted)
        fixed.seal()

    def receive(self) -> tuple[Record, list[str]]:
        fixed = self.fixture
        return receiver.receive_matrix(
            fixed.root, "PXD021561", fixed.admission_binding, fixed.receiving_binding
        )

    def reject(self, code: str) -> None:
        with self.assertRaisesRegex(receiver.ReceivingError, code):
            self.receive()

    def test_all_34_objects_receive_two_frozen_groups_without_release_credit(self) -> None:
        result, paths = self.receive()
        self.assertEqual(result["selected_count"], 34)
        self.assertEqual(result["selected_bytes"], 5_325_693_582)
        self.assertEqual([row["original_count"] for row in result["groups"]], [23, 11])
        self.assertEqual(
            [row["original_bytes"] for row in result["groups"]],
            [2_597_537_052, 2_728_156_530],
        )
        self.assertEqual([row["object_index"] for row in result["objects"]], list(range(34)))
        self.assertEqual(len(self.fixture.admission["source_bindings"]), 14)
        self.assertIn(receiver.PXD021561_RECOVERY["path"], paths)
        self.assertIn(self.mode["initial_failed_receipt"]["path"], paths)
        for key in (
            "registered",
            "redistribution_approved",
            "contents_reviewed",
            "disclosure_approved",
            "publication",
            "scientific_admission",
            "full_source_backup_complete",
        ):
            self.assertFalse(result[key])
        for group in result["groups"]:
            self.assertIsNone(group["notice_bytes"])
            self.assertIsNone(group["manifest_binding"])
            self.assertFalse(group["registered"])

    def test_both_provider_manifests_remain_distinct_from_32_indexed_objects(self) -> None:
        result, _ = self.receive()
        notices = [result["objects"][index] for index in (8, 21)]
        self.assertEqual([row["size_bytes"] for row in notices], [4466, 3896])
        self.assertEqual([row["role"] for row in notices], ["provider_manifest"] * 2)
        self.assertTrue(all(row["source_identity_sha256"] is None for row in notices))
        self.assertNotEqual(notices[0]["opaque_object_id"], notices[1]["opaque_object_id"])
        self.assertTrue(
            all(row["provider_checksum_algorithm"] == "MD5" for row in result["objects"])
        )
        self.assertEqual(len({row["job_id"] for row in result["objects"]}), 34)

    def test_old_grouped_receiving_remains_valid_and_dialects_cannot_substitute(self) -> None:
        fixed = self.fixture
        with self.assertRaisesRegex(receiver.ReceivingError, "pride_source_admission"):
            receiver.receive_grouped(fixed.root, fixed.admission_binding, fixed.receiving_binding)
        fixed.build("PXD021561")
        result, _ = fixed.receive()
        self.assertEqual(result["selected_count"], 34)
        self.assertEqual(len(fixed.receiving["jobs"]), 1)
        self.reject("pride_matrix_source")

    def test_missing_matrix_job_cannot_receive_a_partial_source(self) -> None:
        fixed = self.fixture
        fixed.receiving["jobs"].pop()
        fixed.receipts.pop()
        fixed.hosted.pop()
        fixed.seal()
        self.reject("pride_job_closure")

    def test_duplicate_slot_is_rejected_even_with_distinct_job_and_artifact(self) -> None:
        fixed = self.fixture
        fixed.receiving["jobs"][1]["object_index"] = 0
        fixed.hosted[1]["object_index"] = 0
        name = fixed.hosted[0]["artifact"]["name"]
        fixed.hosted[1]["artifact"]["name"] = name
        fixed.hosted[1]["upload_step"]["artifact_name"] = name
        fixed.receipts[1] = copy.deepcopy(fixed.receipts[0])
        fixed.seal()
        self.reject("pride_duplicate_index")

    def test_duplicate_hosted_job_or_artifact_cannot_supply_two_objects(self) -> None:
        fixed = self.fixture
        snapshots = copy.deepcopy((fixed.receiving, fixed.receipts, fixed.hosted))
        for field in ("job", "artifact"):
            with self.subTest(field=field):
                fixed.receiving, fixed.receipts, fixed.hosted = copy.deepcopy(snapshots)
                if field == "job":
                    value = fixed.receiving["jobs"][0]["job_id"]
                    fixed.receiving["jobs"][1]["job_id"] = value
                    fixed.hosted[1]["job_id"] = value
                    fixed.hosted[1]["upload_step"]["job_id"] = value
                else:
                    value = fixed.hosted[0]["artifact"]["id"]
                    fixed.hosted[1]["artifact"]["id"] = value
                    fixed.hosted[1]["upload_step"]["artifact_id"] = value
                fixed.seal()
                self.reject("pride_duplicate_job_artifact")

    def test_failed_job_or_incomplete_qualification_does_not_receive(self) -> None:
        fixed = self.fixture
        fixed.hosted[0]["job_conclusion"] = "failure"
        fixed.seal()
        self.reject("pride_hosted_attribution")
        fixed.hosted[0]["job_conclusion"] = "success"
        fixed.qualification(0)["status"] = "failed"
        fixed.seal()
        self.reject("pride_qualification_header")

    def test_individually_successful_jobs_preserve_their_failed_run_context(self) -> None:
        fixed = self.fixture
        for job, hosted in zip(fixed.receiving["jobs"], fixed.hosted, strict=True):
            job["run_conclusion"] = "failure"
            hosted["run_conclusion"] = "failure"
        fixed.seal()
        result, _ = self.receive()
        self.assertEqual(result["selected_count"], 34)
        self.assertTrue(all(row["job_conclusion"] == "success" for row in fixed.hosted))
        self.assertTrue(all(row["run_conclusion"] == "failure" for row in fixed.hosted))
        fixed.receiving["jobs"][1]["run_conclusion"] = "success"
        fixed.hosted[1]["run_conclusion"] = "success"
        fixed.seal()
        self.reject("pride_run_conclusion_conflict")

    def test_each_original_needs_exact_size_md5_sha256_and_cleanup(self) -> None:
        fixed = self.fixture
        original = copy.deepcopy(fixed.qualification(0)["attempts"][0])
        cases = (
            ("observed_bytes", original["observed_bytes"] - 1, "pride_measurement"),
            ("computed_md5", "0" * 32, "pride_measurement"),
            ("observed_sha256", None, "pride_receiving_shape"),
            ("temporary_object_removed", False, "pride_measurement"),
            ("source_identity_sha256", "0" * 64, "pride_matrix_object_identity"),
        )
        for field, value, code in cases:
            with self.subTest(field=field):
                fixed.qualification(0)["attempts"][0] = {**original, field: value}
                fixed.seal()
                self.reject(code)

    def test_retry_byte_totals_remain_separate_from_final_object_size(self) -> None:
        fixed = self.fixture
        attempt = fixed.qualification(0)["attempts"][0]
        complete = copy.deepcopy(attempt["transfer_attempts"][0])
        complete["number"] = 2
        attempt["transfer_attempts"] = [
            {
                "number": 1,
                "received_bytes": 4,
                "response_status": 200,
                "response_content_length": attempt["declared_bytes"],
                "elapsed_milliseconds": 3,
                "outcome": "short_response",
            },
            complete,
        ]
        attempt["transferred_bytes"] = attempt["declared_bytes"] + 4
        fixed.seal()
        result, _ = self.receive()
        self.assertEqual(result["objects"][0]["transferred_bytes"], attempt["declared_bytes"] + 4)
        self.assertEqual(result["objects"][0]["size_bytes"], attempt["declared_bytes"])
        attempt["transferred_bytes"] -= 1
        fixed.seal()
        self.reject("pride_transfer_accounting")

    def test_both_current_source_guards_and_recovery_contract_are_required(self) -> None:
        fixed = self.fixture
        original = copy.deepcopy(fixed.receipts[0])
        for field, value, code in (
            ("source_before_validated", False, "pride_matrix_source_guards"),
            ("source_after_validated", False, "pride_matrix_source_guards"),
            ("pxd021561_recovery_contract_sha256", "0" * 64, "pride_matrix_contract"),
        ):
            with self.subTest(field=field):
                fixed.receipts[0] = {**copy.deepcopy(original), field: value}
                fixed.seal()
                self.reject(code)

    def test_fourteenth_source_entry_is_required_with_its_exact_fixed_identity(self) -> None:
        fixed = self.fixture
        path = receiver.PXD021561_RECOVERY["path"]
        entry = fixed.admission["source_tree_entries"].pop(path)
        checksum = fixed.admission["source_bindings"].pop(path)
        fixed.tree["source_tree_entries"].pop(path)
        for receipt in fixed.receipts:
            receipt["source_bindings"].pop(path)
        fixed.seal()
        self.reject("pride_source_map")
        fixed.admission["source_tree_entries"][path] = {**entry, "sha256": "0" * 64}
        fixed.admission["source_bindings"][path] = "0" * 64
        fixed.tree["source_tree_entries"][path] = {**entry, "sha256": "0" * 64}
        for receipt in fixed.receipts:
            receipt["source_bindings"][path] = "0" * 64
        fixed.seal()
        self.reject("pride_fixed_source_entry")
        self.assertEqual(checksum, receiver.PXD021561_RECOVERY["sha256"])

    def test_exact_initial_failure_is_retained_once_with_zero_credit(self) -> None:
        fixed = self.fixture
        initial = self.mode["initial_failed_receipt"]
        raw = (fixed.root / initial["path"]).read_bytes()
        self.assertEqual(len(raw), initial["size_bytes"])
        self.assertEqual(receiver.pipeline.digest(raw), initial["sha256"])
        failed = json.loads(raw)["pxd021561_qualification"]
        self.assertEqual(failed["qualified_count"], 0)
        self.assertEqual(failed["status"], "incomplete")
        result, _ = self.receive()
        self.assertEqual(result["historical_receipts"], [initial])
        self.assertEqual(result["historical_receipt_credit"], 0)
        self.assertNotIn(
            initial["path"], {row["producer_receipt"]["path"] for row in result["objects"]}
        )
        fixed.receiving["historical_receipts"] = []
        fixed.seal()
        self.reject("pride_initial_failure_required")
        fixed.receiving["historical_receipts"] = [initial, initial]
        fixed.seal()
        self.reject("pride_initial_failure_required")

    def test_initial_failure_cannot_be_substituted_as_a_successful_matrix_job(self) -> None:
        fixed = self.fixture
        fixed.receipts[0] = json.loads(
            (fixed.root / self.mode["initial_failed_receipt"]["path"]).read_bytes()
        )
        fixed.seal()
        self.reject("pride_producer_receipt")

    def test_history_credit_cannot_increase_the_34_object_aggregate(self) -> None:
        self.fixture.receiving["historical_receipt_credit"] = 1
        self.fixture.seal()
        self.reject("pride_receiving_envelope")

    def test_upload_identity_and_member_bytes_remain_independently_bound(self) -> None:
        fixed = self.fixture
        original = copy.deepcopy(fixed.hosted[0])
        fixed.hosted[0]["upload_step"]["artifact_id"] += 1
        fixed.seal()
        self.reject("pride_upload_attribution")
        fixed.hosted[0] = original
        fixed.hosted[0]["member"]["sha256"] = "0" * 64
        fixed.seal(sync_members=False)
        self.reject("pride_hosted_attribution")

    def test_receiving_review_is_bound_to_the_exact_complete_projection(self) -> None:
        fixed = self.fixture
        fixed.receiving["jobs"][0]["run_conclusion"] = "failure"
        fixed.receiving_binding = fixed.write("receiving", fixed.receiving)
        self.reject("pride_independent_review")

    def test_other_four_matrix_sources_keep_their_original_contract(self) -> None:
        fixed = self.fixture
        for source_id in ("PXD021060", "PXD056368", "PXD066016", "PXD073641"):
            with self.subTest(source_id=source_id):
                fixed.build(source_id)
                result, _ = fixed.receive()
                self.assertEqual(result["source_id"], source_id)
                self.assertEqual(result["selected_count"], fixed.data["selected_count"])
                self.assertEqual(
                    fixed.admission["receiver_contract_sha256"], receiver.CONTRACT_SHA256
                )
                self.assertNotIn(
                    receiver.PXD021561_RECOVERY["path"], fixed.admission["source_bindings"]
                )


if __name__ == "__main__":
    unittest.main()
