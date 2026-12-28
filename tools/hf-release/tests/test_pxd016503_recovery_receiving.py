"""Historical job metadata and synthetic fixtures contain no original file bytes."""

import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/hf-release"))
SPEC = importlib.util.spec_from_file_location(
    "pxd016503_recovery_receiving",
    ROOT / "tools/hf-release/pxd016503_recovery_receiving.py",
)
assert SPEC is not None and SPEC.loader is not None
receiver = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(receiver)

DIRECTORY = receiver.DIRECTORY
REVIEWER = "/root/synthetic_receiving_reviewer"
PREPARER = "/root/synthetic_receiving_preparer"
REVISION = "a" * 40


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def projection(value):
    return json.dumps(
        {key: value[key] for key in receiver.PROJECTION_FIELDS},
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


class RecoveryReceivingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.contract = json.loads((ROOT / receiver.CONTRACT_PATH).read_bytes())
        self.value = json.loads((ROOT / DIRECTORY / "receiving-template.json").read_bytes())
        fixed_paths = [
            receiver.CONTRACT_PATH,
            *[entry["path"] for entry in self.contract["original_contracts"].values()],
            self.contract["initial_failed_receipt"]["path"],
            (
                "research/qualification/bronze-backup-reconciliation-2026-12-19/"
                "source-metadata-input.json"
            ),
        ]
        for path in fixed_paths:
            destination = self.root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / path).read_bytes())
        self.initial = json.loads(
            (self.root / self.contract["initial_failed_receipt"]["path"]).read_bytes()
        )
        self.value.update(
            status="independently_received",
            record_is_actual_receiving=True,
            prepared_by=PREPARER,
            actual_qualifying_revisions=[REVISION],
            accepted_object_count=12,
            accepted_companion_count=1,
        )
        self.receipts = []
        self.jobs = []
        self.companion_sha256 = digest(b"synthetic companion identity, not original bytes")
        for index, row in enumerate(self.value["objects"]):
            self.make_object(index, row)
        self.attributions = {
            "schema_version": 1,
            "record_type": "pxd016503_recovery_job_artifact_attribution",
            "status": "independently_received",
            "source_id": "PXD016503",
            "reviewer": REVIEWER,
            "jobs": self.jobs,
            "source_revisions": [self.source_revision()],
        }
        self.review = {
            "schema_version": 1,
            "record_type": "pxd016503_recovery_independent_review",
            "status": "approved_actual_receiving",
            "source_id": "PXD016503",
            "source_bindings_sha256": receiver.SOURCE_BINDINGS_SHA256,
            "reviewer": REVIEWER,
            "approved_projection_sha256": None,
            "publication": False,
            "scientific_admission": False,
            "full_source_backup_complete": False,
        }
        self.receipt_bindings()
        self.companion_binding()
        self.binding = self.refresh()

    def source_revision(self, revision=REVISION):
        bundle = self.contract["source_bundle"]
        return {
            "source_revision": revision,
            "git_tree": "b" * 40,
            "source_bindings": copy.deepcopy(bundle["source_bindings"]),
            "source_bindings_sha256": receiver.SOURCE_BINDINGS_SHA256,
            "source_git_blobs": {entry["path"]: entry["git_blob"] for entry in bundle["files"]},
            "verified_by": REVIEWER,
            "source_tree_received": True,
        }

    def make_object(self, index, row):
        size = row["declared_bytes"]
        checksum = digest(f"synthetic measured identity {index}".encode())
        artifact = {
            "id": 2000 + index,
            "name": f"bronze-source-metadata-{REVISION}-100-1-pxd016503-{index}",
            "size_bytes": 20_000 + index,
            "sha256": digest(f"synthetic archive identity {index}".encode()),
        }
        row.update(
            actual_source_revision=REVISION,
            run_id=100,
            run_attempt=1,
            job_id=1000 + index,
            job_status="completed",
            job_conclusion="success",
            run_conclusion="success",
            artifact=artifact,
            observed_bytes=size,
            observed_sha256=checksum,
            computed_sha1=row["source_checksum"].lower(),
            source_before_validated=True,
            source_after_validated=True,
            cleanup_verified=True,
            accepted=True,
        )
        row["receipt"]["path"] = DIRECTORY + f"receipts/object-{index:02d}.json"
        receipt = copy.deepcopy(self.initial)
        for key in ("failure", "failure_stage", "error_code", "payload_qualification"):
            receipt.pop(key, None)
        receipt.update(
            status="fixed_native_subset_enumerated",
            source_revision=REVISION,
            run_id="100",
            run_attempt="1",
            source_before_validated=True,
            source_after_validated=True,
            recovery_contract_sha256=self.contract["original_contracts"]["recovery"]["sha256"],
            source_bindings=copy.deepcopy(self.contract["source_bundle"]["source_bindings"]),
        )
        attempt = {
            key: row[key]
            for key in (
                "opaque_object_id",
                "source_record_sha256",
                "source_file_category",
                "source_checksum",
                "source_checksum_algorithm",
                "declared_bytes",
                "observed_sha256",
                "computed_sha1",
            )
        }
        attempt.update(
            status="qualified",
            download_attempted=True,
            temporary_object_removed=True,
            file_bytes_at_cleanup=size,
            provider_literal_matches_computed_sha1=True,
            transferred_bytes=size,
            transfer_attempts=[
                {
                    "number": 1,
                    "received_bytes": size,
                    "response_status": 200,
                    "response_content_length": size,
                    "elapsed_milliseconds": 1000,
                    "outcome": "complete",
                }
            ],
        )
        receipt["pxd016503_recovery"] = {
            "source_id": "PXD016503",
            "record_type": "fixed_pxd016503_object_recovery",
            "contract_sha256": self.contract["original_contracts"]["recovery"]["sha256"],
            "data_contract_sha256": self.contract["original_contracts"]["data"]["sha256"],
            "object_index": index,
            "indexed_objects": 12,
            "selected_count": 1,
            "status": "qualified",
            "qualified_count": 1,
            "qualified_bytes": size,
            "provider_checksum_algorithm_explicit": False,
            "attempts": [attempt],
            **dict.fromkeys(receiver.ROW_FALSE_FIELDS, False),
        }
        receipt["companion_qualification"].update(
            observed_sha256=self.companion_sha256,
            transfer_attempts=[{"number": 1, "received_bytes": 1330}],
            transferred_bytes=1330,
        )
        self.receipts.append(receipt)
        self.jobs.append(self.job(row))

    def job(self, row):
        artifact = row["artifact"]
        return {
            "object_index": row["object_index"],
            "repository": "edithatogo/rare-venomics",
            "workflow_path": ".github/workflows/reusable-discovery-intake.yml",
            "event": "workflow_dispatch",
            "source_revision": row["actual_source_revision"],
            "run_id": row["run_id"],
            "run_attempt": row["run_attempt"],
            "job_id": row["job_id"],
            "run_status": "completed",
            "run_conclusion": row["run_conclusion"],
            "job_status": "completed",
            "job_conclusion": "success",
            "job_name": f"Receive fixed Bronze source metadata ({row['object_index']})",
            "artifact_id": artifact["id"],
            "artifact_name": artifact["name"],
            "artifact_size_bytes": artifact["size_bytes"],
            "artifact_sha256": artifact["sha256"],
            "artifact_expired": False,
            "member_name": "bronze-source-inventory-receipt.json",
            "member_size_bytes": None,
            "member_sha256": None,
            "reviewer": REVIEWER,
            "upload_step": {
                "job_id": row["job_id"],
                "artifact_id": artifact["id"],
                "artifact_name": artifact["name"],
                "artifact_sha256": artifact["sha256"],
                "conclusion": "success",
                "representation": "received_upload_step_projection",
                "evidence_sha256": digest(f"synthetic upload projection {row['job_id']}".encode()),
            },
        }

    def write(self, path, value):
        raw = encoded(value)
        destination = self.root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
        return {"path": path, "size_bytes": len(raw), "sha256": digest(raw)}

    def receipt_bindings(self):
        for index, row in enumerate(self.value["objects"]):
            binding = self.write(row["receipt"]["path"], self.receipts[index])
            row["receipt"].update(binding)
            self.jobs[index]["member_size_bytes"] = binding["size_bytes"]
            self.jobs[index]["member_sha256"] = binding["sha256"]

    def companion_binding(self):
        observations = []
        for row, receipt in zip(self.value["objects"], self.receipts, strict=True):
            companion = receipt["companion_qualification"]
            observations.append(
                {
                    "object_index": row["object_index"],
                    "run_id": row["run_id"],
                    "run_attempt": row["run_attempt"],
                    "job_id": row["job_id"],
                    "receipt_sha256": row["receipt"]["sha256"],
                    "observed_bytes": companion["observed_bytes"],
                    "observed_sha256": companion["observed_sha256"],
                    "transferred_bytes": companion["transferred_bytes"],
                    "transfer_attempts": copy.deepcopy(companion["transfer_attempts"]),
                }
            )
        self.value["companion_identity"].update(
            observed_sha256=self.companion_sha256,
            accepted_job_observations=observations,
            agrees_across_twelve_accepted_jobs=True,
        )

    def refresh(self):
        self.value["attribution"] = self.write(
            DIRECTORY + "job-artifact-attribution.json", self.attributions
        )
        self.review["approved_projection_sha256"] = digest(projection(self.value))
        self.value["independent_receiving_review"] = self.write(
            DIRECTORY + "independent-receiving-review.json", self.review
        )
        self.binding = self.write(DIRECTORY + "byte-receiving.json", self.value)
        return self.binding

    def receive(self):
        return receiver.receive(self.root, self.refresh())

    def reject(self, code):
        with self.assertRaisesRegex(receiver.ReceivingError, "^" + code + "$"):
            self.receive()

    def test_valid_twelve_jobs_yield_thirteen_identities_without_activation(self):
        proof, paths = self.receive()
        self.assertEqual(
            (
                proof["data_object_count"],
                proof["companion_object_count"],
                proof["selected_object_count"],
                proof["selected_bytes"],
            ),
            (12, 1, 13, 1_900_056_595),
        )
        self.assertEqual([row["object_index"] for row in proof["objects"]], list(range(12)))
        self.assertEqual(len(proof["companion"]["accepted_job_observations"]), 12)
        self.assertEqual(proof["initial_failed_receipt_credit"], 0)
        self.assertIsNone(proof["deposit_inventory_decision"])
        for key in receiver.FALSE_FIELDS:
            self.assertIs(proof[key], False)
        self.assertEqual(len(paths), len(set(paths)))
        self.assertIn(self.contract["initial_failed_receipt"]["path"], paths)
        self.assertTrue(all(row["provider_checksum_algorithm"] is None for row in proof["objects"]))

    def test_successful_jobs_preserve_failed_or_cancelled_run_conclusions(self):
        for index, (row, receipt) in enumerate(
            zip(self.value["objects"], self.receipts, strict=True)
        ):
            conclusion = "failure" if index < 6 else "cancelled"
            run_id = 101 if index < 6 else 102
            row.update(run_id=run_id, run_conclusion=conclusion)
            row["artifact"]["name"] = (
                f"bronze-source-metadata-{REVISION}-{run_id}-1-pxd016503-{index}"
            )
            receipt["run_id"] = str(run_id)
            self.jobs[index] = self.job(row)
        self.receipt_bindings()
        self.companion_binding()
        proof, _ = self.receive()
        self.assertEqual(
            {row["actual_receipt"]["run_conclusion"] for row in proof["objects"]},
            {"failure", "cancelled"},
        )
        self.assertTrue(
            all(row["actual_receipt"]["job_conclusion"] == "success" for row in proof["objects"])
        )

    def test_missing_index_is_not_complete(self):
        self.value["objects"].pop()
        self.reject("pxd_twelve_unique_jobs")

    def test_duplicate_index_is_not_complete(self):
        self.value["objects"][11]["object_index"] = 10
        self.reject("pxd_twelve_unique_jobs")

    def test_boolean_negative_and_out_of_range_indices_are_rejected(self):
        for value in (True, -1, 12, "0"):
            with self.subTest(value=value):
                self.value["objects"][0]["object_index"] = value
                self.reject("pxd_integer")

    def test_duplicate_job_artifact_and_receipt_are_rejected(self):
        for key in ("job", "artifact", "receipt"):
            with self.subTest(key=key):
                original = copy.deepcopy(self.value["objects"][1])
                if key == "job":
                    self.value["objects"][1]["job_id"] = self.value["objects"][0]["job_id"]
                elif key == "artifact":
                    self.value["objects"][1]["artifact"]["id"] = self.value["objects"][0][
                        "artifact"
                    ]["id"]
                else:
                    self.value["objects"][1]["receipt"]["path"] = self.value["objects"][0][
                        "receipt"
                    ]["path"]
                self.reject("pxd_twelve_unique_jobs")
                self.value["objects"][1] = original

    def test_legacy_or_rebound_receiving_source_map_is_rejected(self):
        original = copy.deepcopy(self.value["qualification_source_bindings"])
        for change in ("legacy12", "legacy13", "rebound", "extra"):
            with self.subTest(change=change):
                changed = copy.deepcopy(original)
                if change == "legacy12":
                    for path in list(changed)[:2]:
                        del changed[path]
                elif change == "legacy13":
                    del changed[next(iter(changed))]
                elif change == "rebound":
                    changed["scripts/acquisition_batch.py"] = "0" * 64
                else:
                    changed["invented/source.py"] = "0" * 64
                self.value["qualification_source_bindings"] = changed
                self.value["qualification_source_bindings_sha256"] = digest(
                    json.dumps(changed, sort_keys=True, separators=(",", ":")).encode()
                )
                self.reject("pxd_receiving_not_accepted")
        self.value["qualification_source_bindings"] = original
        self.value["qualification_source_bindings_sha256"] = receiver.SOURCE_BINDINGS_SHA256

    def test_actual_source_tree_is_required_independently_of_receipt_claims(self):
        entry = self.attributions["source_revisions"][0]
        for key, value in (
            ("source_tree_received", False),
            ("source_git_blobs", {}),
            ("source_bindings", {}),
            ("verified_by", PREPARER),
        ):
            with self.subTest(key=key):
                original = entry[key]
                entry[key] = value
                self.reject("pxd_source_tree_attribution")
                entry[key] = original

    def test_initial_failed_receipt_cannot_supply_a_recovery_object(self):
        original = self.contract["initial_failed_receipt"]
        row = self.value["objects"][0]
        row["receipt"].update(
            path=original["path"], size_bytes=original["size_bytes"], sha256=original["sha256"]
        )
        self.jobs[0].update(
            member_size_bytes=original["size_bytes"], member_sha256=original["sha256"]
        )
        self.reject("pxd_initial_failure_not_recovery")

    def test_job_attribution_cannot_be_replaced_by_internal_success(self):
        actual = self.jobs[0]
        for key, value in (
            ("job_conclusion", "failure"),
            ("source_revision", "c" * 40),
            ("run_attempt", 2),
            ("artifact_id", 9999),
            ("member_sha256", "0" * 64),
            ("artifact_expired", True),
            ("event", "pull_request"),
        ):
            with self.subTest(key=key):
                original = actual[key]
                actual[key] = value
                self.reject("pxd_job_artifact_attribution")
                actual[key] = original

    def test_upload_step_must_link_the_actual_job_and_artifact(self):
        self.jobs[0]["upload_step"]["artifact_id"] = self.jobs[1]["artifact_id"]
        self.reject("pxd_upload_attribution")

    def test_same_run_attempt_cannot_have_conflicting_terminal_outcomes(self):
        self.value["objects"][1]["run_conclusion"] = "failure"
        self.jobs[1]["run_conclusion"] = "failure"
        self.reject("pxd_inconsistent_run_metadata")

    def test_source_before_after_cleanup_and_native_failure_are_rejected(self):
        original = copy.deepcopy(self.receipts[0])
        for key, value in (
            ("source_before_validated", False),
            ("source_after_validated", False),
            ("raw_metadata_cleanup_complete", False),
            ("temporary_originals_cleanup_complete", False),
            ("native_exit_code", 1),
            ("native_timed_out", True),
            ("scientific_admission", True),
        ):
            with self.subTest(key=key):
                self.receipts[0] = copy.deepcopy(original)
                self.receipts[0][key] = value
                self.receipt_bindings()
                self.companion_binding()
                self.reject("pxd_producer_receipt")

    def test_per_job_source_map_cannot_substitute_current_source_claims(self):
        self.receipts[0]["source_bindings"]["scripts/bronze_source_inventory.py"] = "0" * 64
        self.receipt_bindings()
        self.companion_binding()
        self.reject("pxd_producer_receipt")

    def test_wrong_opaque_identity_and_provider_algorithm_are_rejected(self):
        attempt = self.receipts[0]["pxd016503_recovery"]["attempts"][0]
        original = copy.deepcopy(attempt)
        for key, value in (
            ("opaque_object_id", "0" * 64),
            ("source_record_sha256", "0" * 64),
            ("source_checksum_algorithm", "SHA1"),
            ("declared_bytes", True),
            ("temporary_object_removed", False),
            ("file_bytes_at_cleanup", 1),
        ):
            with self.subTest(key=key):
                attempt.clear()
                attempt.update(copy.deepcopy(original))
                attempt[key] = value
                self.receipt_bindings()
                self.companion_binding()
                self.reject("pxd_object_identity")

    def test_missing_fresh_sha256_and_sha1_incompatibility_are_rejected(self):
        attempt = self.receipts[0]["pxd016503_recovery"]["attempts"][0]
        attempt["observed_sha256"] = None
        self.receipt_bindings()
        self.companion_binding()
        self.reject("pxd_receiving_shape")
        attempt["observed_sha256"] = self.value["objects"][0]["observed_sha256"]
        attempt["computed_sha1"] = "0" * 40
        self.value["objects"][0]["computed_sha1"] = "0" * 40
        self.receipt_bindings()
        self.companion_binding()
        self.reject("pxd_object_checksums")

    def test_partial_first_transfer_and_success_retain_total_and_final_bytes(self):
        attempt = self.receipts[0]["pxd016503_recovery"]["attempts"][0]
        first = copy.deepcopy(attempt["transfer_attempts"][0])
        first.update(received_bytes=1234, outcome="short_response")
        attempt["transfer_attempts"][0]["number"] = 2
        attempt["transfer_attempts"].insert(0, first)
        attempt["transferred_bytes"] += 1234
        self.receipt_bindings()
        self.companion_binding()
        proof, _ = self.receive()
        row = proof["objects"][0]
        self.assertEqual(row["transferred_bytes"], row["size_bytes"] + 1234)
        self.assertEqual(
            [entry["received_bytes"] for entry in row["transfer_attempts"]],
            [1234, row["size_bytes"]],
        )

    def test_transfer_sum_and_retry_cap_are_enforced(self):
        attempt = self.receipts[0]["pxd016503_recovery"]["attempts"][0]
        attempt["transferred_bytes"] += 1
        self.receipt_bindings()
        self.companion_binding()
        self.reject("pxd_transfer_total")
        attempt["transferred_bytes"] -= 1
        attempt["transfer_attempts"] *= 3
        self.receipt_bindings()
        self.companion_binding()
        self.reject("pxd_transfer_attempt_count")

    def test_transfer_diagnostics_are_closed_and_typed(self):
        transfer = self.receipts[0]["pxd016503_recovery"]["attempts"][0]["transfer_attempts"][0]
        transfer["source_url"] = "SYNTHETIC-NONLOCATOR"
        self.receipt_bindings()
        self.companion_binding()
        self.reject("pxd_transfer_diagnostic_fields")
        transfer.pop("source_url")
        transfer["elapsed_milliseconds"] = True
        self.receipt_bindings()
        self.companion_binding()
        self.reject("pxd_integer")

    def test_companion_must_be_present_consistent_and_separate(self):
        original = copy.deepcopy(self.receipts[0]["companion_qualification"])
        self.receipts[0].pop("companion_qualification")
        self.receipt_bindings()
        self.reject("pxd_receiving_shape")
        self.receipts[0]["companion_qualification"] = copy.deepcopy(original)
        self.receipts[0]["companion_qualification"]["observed_sha256"] = "0" * 64
        self.receipt_bindings()
        self.companion_binding()
        self.reject("pxd_companion_identity_disagreement")
        self.receipts[0]["companion_qualification"] = copy.deepcopy(original)
        self.receipts[0]["companion_qualification"]["source_file_credit"] = 1
        self.receipt_bindings()
        self.companion_binding()
        self.reject("pxd_companion_qualification")

    def test_native_project_rights_and_all_twelve_rows_remain_bound(self):
        original = copy.deepcopy(self.receipts[0]["records"])
        for change in ("project", "rights", "selection"):
            with self.subTest(change=change):
                self.receipts[0]["records"] = copy.deepcopy(original)
                metadata = next(
                    row for row in self.receipts[0]["records"] if row["source_id"] == "PXD016503"
                )
                if change == "project":
                    metadata["metadata_responses"][0]["sha256"] = "0" * 64
                    expected = "pxd_provider_response_identity"
                elif change == "rights":
                    metadata["source_license_value_sha256"] = "0" * 64
                    expected = "pxd_native_selection"
                else:
                    metadata["files"].pop()
                    expected = "pxd_native_selection"
                self.receipt_bindings()
                self.companion_binding()
                self.reject(expected)

    def test_preparer_cannot_supply_the_independent_receiving_approval(self):
        self.review["reviewer"] = PREPARER
        self.reject("pxd_independent_receiving_review")

    def test_pending_receiving_and_scientific_promotion_are_rejected(self):
        self.value["record_is_actual_receiving"] = False
        self.reject("pxd_receiving_not_accepted")
        self.value["record_is_actual_receiving"] = True
        self.value["scientific_admission"] = True
        self.reject("pxd_receiving_not_accepted")

    def test_independent_review_must_cover_exact_selected_projection(self):
        self.review["status"] = "awaiting_actual_receiving"
        self.reject("pxd_independent_receiving_review")
        self.review["status"] = "approved_actual_receiving"
        self.refresh()
        self.review["approved_projection_sha256"] = "0" * 64
        self.value["independent_receiving_review"] = self.write(
            DIRECTORY + "independent-receiving-review.json", self.review
        )
        binding = self.write(DIRECTORY + "byte-receiving.json", self.value)
        with self.assertRaisesRegex(receiver.ReceivingError, "^pxd_independent_receiving_review$"):
            receiver.receive(self.root, binding)

    def test_bound_receipt_edit_cannot_reuse_accepted_digest(self):
        row = self.value["objects"][0]
        path = self.root / row["receipt"]["path"]
        raw = path.read_bytes()
        path.write_bytes(b" " + raw[1:])
        with self.assertRaisesRegex(receiver.ReceivingError, "^pxd_evidence_digest$"):
            receiver.receive(self.root, self.binding)

    def test_duplicate_json_keys_fail_even_after_hash_rebinding(self):
        raw = b'{"schema_version":1,"schema_version":1}'
        path = self.root / self.binding["path"]
        path.write_bytes(raw)
        binding = {**self.binding, "size_bytes": len(raw), "sha256": digest(raw)}
        with self.assertRaisesRegex(receiver.ReceivingError, "^pxd_receiving_shape$"):
            receiver.receive(self.root, binding)

    def test_receipt_path_must_stay_in_the_fixed_new_directory(self):
        self.value["objects"][0]["receipt"]["path"] = "research/unrelated.json"
        self.reject("pxd_evidence_path")

    def test_inventory_decision_is_separate_from_receipt_acceptance(self):
        self.value["deposit_inventory_decision"] = {"complete": True}
        self.reject("pxd_inventory_decision_separate")

    def test_inactive_template_is_not_receiving_evidence(self):
        value = json.loads((ROOT / DIRECTORY / "receiving-template.json").read_bytes())
        binding = self.write(DIRECTORY + "byte-receiving.json", value)
        with self.assertRaisesRegex(receiver.ReceivingError, "^pxd_receiving_not_accepted$"):
            receiver.receive(self.root, binding)


class HistoricalReceiptTests(unittest.TestCase):
    """Only the metadata of these completed jobs is used here."""

    def setUp(self):
        self.name = DIRECTORY + "byte-receiving.json"
        self.raw = (ROOT / self.name).read_bytes()
        self.binding = {
            "path": self.name,
            "sha256": receiver.HISTORICAL_RECEIPT_SHA256,
            "size_bytes": len(self.raw),
        }
        self.proof, self.paths = receiver.receive(ROOT, self.binding)

    def test_bound_jobs_preserve_every_earlier_observation(self):
        self.assertEqual(self.proof["source_bindings_sha256"], receiver.HISTORICAL_SOURCE_SHA256)
        self.assertEqual(
            self.proof["actual_qualifying_revisions"],
            ["2687a141c0eead1806b767577c95b108ba53b8f0"],
        )
        self.assertEqual(len(self.paths), 41)
        self.assertEqual(len(set(self.paths)), 41)
        self.assertIn(receiver.CONTRACT_PATH, self.paths)
        self.assertIn(receiver.HISTORICAL_CONTRACT_PATH, self.paths)
        entries = self.proof["objects"]
        self.assertEqual([item["object_index"] for item in entries], list(range(12)))
        self.assertEqual(len({item["actual_receipt"]["job_id"] for item in entries}), 12)
        self.assertEqual(sum(item["size_bytes"] for item in entries), 1_900_055_265)
        self.assertEqual(self.proof["selected_bytes"], 1_900_056_595)
        self.assertEqual(self.proof["companion"]["source_file_credit"], 0)
        self.assertEqual(self.proof["initial_failed_receipt_credit"], 0)
        self.assertIsNone(self.proof["deposit_inventory_decision"])
        for name in (*receiver.FALSE_FIELDS, "contents_reviewed"):
            self.assertIs(self.proof[name], False)
        value = json.loads(self.raw)
        earlier = value["superseded_or_failed_recovery_observations"]
        self.assertEqual(len(earlier), 19)
        self.assertTrue(all(item["credit"] == 0 for item in earlier))
        paths = [row["receipt"]["path"] for row in earlier + value["objects"]]
        self.assertEqual(len(set(paths)), 31)
        self.assertTrue(set(paths).issubset(self.paths))

    def test_rewriting_history_cannot_select_the_new_contract(self):
        value = json.loads(self.raw)
        value["superseded_or_failed_recovery_observations"].clear()
        content = encoded(value)
        root = self.copy_evidence()
        (root / self.name).write_bytes(content)
        forged = {**self.binding, "sha256": digest(content), "size_bytes": len(content)}
        with self.assertRaisesRegex(receiver.ReceivingError, "^pxd_receiving_not_accepted$"):
            receiver.receive(root, forged)
        with self.assertRaisesRegex(receiver.ReceivingError, "^pxd_evidence_size$"):
            receiver.receive(root, self.binding)

    def test_every_input_is_required_under_the_reviewed_pin(self):
        root = self.copy_evidence()
        self.assertEqual(receiver.receive(root, self.binding)[0], self.proof)
        for relative in self.paths:
            with self.subTest(path=relative):
                path = root / relative
                content = path.read_bytes()
                path.write_bytes(bytes([content[0] ^ 1]) + content[1:])
                with self.assertRaisesRegex(receiver.ReceivingError, "^pxd_evidence_digest$"):
                    receiver.receive(root, self.binding)
                path.write_bytes(content)

    def copy_evidence(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        for relative in self.paths:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())
        return root


if __name__ == "__main__":
    unittest.main()
