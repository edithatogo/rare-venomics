"""Synthetic metadata-only cases for the two finite PRIDE receiving dialects."""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
TOOLS = ROOT / "tools/hf-release"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
SPEC = importlib.util.spec_from_file_location(
    "pride_preservation_receiving", TOOLS / "pride_preservation_receiving.py"
)
assert SPEC is not None and SPEC.loader is not None
receiver = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(receiver)
Record = dict[str, Any]


def hashed(value: object) -> str:
    return receiver.pipeline.digest(receiver.encoded(value))


def flags() -> Record:
    return {key: False for key in receiver.ROW_FALSE_FIELDS}


class TestPridePreservationReceiving(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.contract = json.loads((ROOT / receiver.CONTRACT_PATH).read_bytes())
        bindings = [
            {"path": receiver.CONTRACT_PATH},
            self.contract["input"],
            *(row["qualification_contract"] for row in self.contract["sources"]),
        ]
        for binding in bindings:
            source = ROOT / binding["path"]
            target = self.root / binding["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        self.build("PXD021561")

    def write(self, name: str, value: object) -> Record:
        relative = receiver.DIRECTORY + "synthetic/" + name + ".json"
        raw = receiver.encoded(value)
        target = self.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        return {"path": relative, "size_bytes": len(raw), "sha256": receiver.pipeline.digest(raw)}

    def review(self, name: str, value: Record, kind: str) -> Record:
        projection = {key: item for key, item in value.items() if key != "independent_review"}
        return self.write(
            name,
            {
                "schema_version": 1,
                "record_type": kind,
                "source_id": self.source_id,
                "status": "approved",
                "actual_independent_review": True,
                "reviewer": "synthetic-independent-reviewer",
                "reviewed_projection_sha256": hashed(projection),
                **flags(),
            },
        )

    def build(self, source_id: str) -> None:
        self.source_id = source_id
        self.spec = next(row for row in self.contract["sources"] if row["source_id"] == source_id)
        self.data = json.loads(
            (self.root / self.spec["qualification_contract"]["path"]).read_bytes()
        )
        self.inputs = json.loads((self.root / self.contract["input"]["path"]).read_bytes())
        fixed = {
            row["path"]: row
            for row in [
                *self.contract["fixed_source_entries"],
                self.spec["qualification_contract"],
            ]
        }
        entries = {
            path: (
                {key: fixed[path][key] for key in ("git_blob", "size_bytes", "sha256")}
                if path in fixed
                else {"git_blob": "c" * 40, "size_bytes": 17, "sha256": hashed(path)}
            )
            for path in self.spec["source_binding_paths"]
        }
        self.tree = {
            "schema_version": 1,
            "record_type": "pride_received_source_tree",
            "representation": "received_github_tree_projection",
            "repository": "edithatogo/rare-venomics",
            "source_revision": "a" * 40,
            "source_tree": "b" * 40,
            "source_tree_entries": entries,
            "actual_source_tree_received": True,
            "reviewer": "synthetic-independent-reviewer",
            "evidence_sha256": hashed("synthetic-source-tree-observation"),
            **flags(),
        }
        self.admission = {
            "schema_version": 1,
            "record_type": "pride_producer_source_admission",
            "status": "independently_admitted",
            "source_id": source_id,
            "dialect": self.spec["dialect"],
            "receiver_contract_sha256": receiver.CONTRACT_SHA256,
            "qualification_contract_sha256": self.spec["qualification_contract"]["sha256"],
            "repository": "edithatogo/rare-venomics",
            "workflow_path": receiver.WORKFLOW,
            "event": "workflow_dispatch",
            "actual_final_source_reviewed": True,
            "actual_source_revision": "a" * 40,
            "actual_source_tree": "b" * 40,
            "source_bindings": {path: row["sha256"] for path, row in entries.items()},
            "source_tree_entries": entries,
            "prepared_by": "synthetic-preparer",
            **flags(),
        }
        self.receiving = {
            "schema_version": 1,
            "record_type": "pride_byte_receiving",
            "source_id": source_id,
            "status": "independently_received",
            "record_is_actual_receiving": True,
            "receiver_contract_sha256": receiver.CONTRACT_SHA256,
            "prepared_by": "synthetic-preparer",
            "jobs": [],
            "historical_receipts": [],
            "historical_receipt_credit": 0,
            **flags(),
        }
        self.receipts: list[Record] = []
        self.hosted: list[Record] = []
        count = 1 if source_id == "PXD021561" else self.data["selected_count"]
        for number in range(count):
            index = None if source_id == "PXD021561" else number
            run_id, attempt, job_id = 7000, 1, 8000 + number
            suffix = "" if index is None else f"-{source_id.lower()}-{index}"
            artifact = {
                "id": 9000 + number,
                "name": f"bronze-source-metadata-{'a' * 40}-{run_id}-{attempt}{suffix}",
                "size_bytes": 1234 + number,
                "sha256": hashed(["synthetic-artifact", source_id, index]),
                "expired": False,
            }
            job = {
                "object_index": index,
                "run_id": run_id,
                "run_attempt": attempt,
                "job_id": job_id,
                "run_conclusion": "success",
            }
            self.receiving["jobs"].append(job)
            self.receipts.append(self.producer_fixture(index))
            self.hosted.append(
                {
                    "schema_version": 1,
                    "record_type": "pride_hosted_artifact_receiving",
                    "actual_evidence_received": True,
                    "repository": "edithatogo/rare-venomics",
                    "workflow_path": receiver.WORKFLOW,
                    "event": "workflow_dispatch",
                    "source_revision": "a" * 40,
                    "source_tree": "b" * 40,
                    "source_bindings_sha256": None,
                    "source_id": source_id,
                    "object_index": index,
                    "run_id": run_id,
                    "run_attempt": attempt,
                    "job_id": job_id,
                    "run_status": "completed",
                    "run_conclusion": "success",
                    "job_status": "completed",
                    "job_conclusion": "success",
                    "job_name": "Receive fixed Bronze source metadata (synthetic)",
                    "artifact": artifact,
                    "archive_size_sha256_verified": True,
                    "all_member_crc32_verified": True,
                    "archive_member_count": 1,
                    "reviewer": "synthetic-independent-reviewer",
                    "upload_step": {
                        "representation": "received_upload_step_projection",
                        "job_id": job_id,
                        "artifact_id": artifact["id"],
                        "artifact_name": artifact["name"],
                        "artifact_sha256": artifact["sha256"],
                        "conclusion": "success",
                        "evidence_sha256": hashed(["synthetic-upload", number]),
                    },
                    **flags(),
                }
            )
        self.seal()

    def measured(self, pin: Record, *, exact: bool) -> Record:
        size = pin["source_size_bytes"]
        transfer: Record = {"number": 1, "received_bytes": size}
        if exact:
            transfer.update(
                response_status=200,
                response_content_length=size,
                elapsed_milliseconds=5,
                outcome="complete",
            )
        value: Record = {
            "opaque_object_id": pin["opaque_object_id"],
            "source_file_category": pin["source_file_category"],
            "role": pin["role"],
            "declared_bytes": size,
            "observed_bytes": size,
            "source_checksum_algorithm": "MD5",
            "status": "qualified",
            "download_attempted": True,
            "declared_md5_matches": True,
            "computed_md5": pin["declared_md5"],
            "observed_sha256": hashed(["synthetic-observed-object", pin["opaque_object_id"]]),
            "file_bytes_at_cleanup": size,
            "temporary_object_removed": True,
            "transfer_attempts": [transfer],
            "transferred_bytes": size,
        }
        if exact:
            value.update(
                source_identity_sha256=pin["source_identity_sha256"],
                declared_md5=pin["declared_md5"],
            )
        else:
            value["source_checksum"] = pin["declared_md5"]
        return value

    def producer_fixture(self, index: int | None) -> Record:
        data = self.data
        responses = [
            {
                "source_url": data["metadata_reference"][key]["url"],
                "size_bytes": data["metadata_reference"][key]["size_bytes"],
                "sha256": hashed(["synthetic-current-response", self.source_id, key]),
                "redirect_observed": False,
                "cache_reused": False,
            }
            for key in ("project", "files")
        ]
        files = [
            {
                "opaque_object_id": pin["opaque_object_id"],
                "source_record_sha256": hashed(["synthetic-current-row", pin["opaque_object_id"]]),
                "source_size_bytes": pin["source_size_bytes"],
                "source_checksum": None,
                "source_checksum_declared": False,
                "source_checksum_algorithm": None,
                "source_file_category": pin["source_file_category"],
                "filename_and_locations_disclosed": False,
                "download_verified": False,
            }
            for pin in data["objects"]
            if pin["source_file_category"] is not None
        ]
        metadata = {
            "source_id": self.source_id,
            "status": "complete_primary_response_enumerated",
            "source_file_count": data["indexed_count"],
            "catalogue_sha256": self.inputs["catalogue_sha256"],
            "source_license_value_sha256": receiver.pipeline.digest(
                receiver.native_encoded(data["rights"]["label"])
            ),
            "payloads_downloaded": True,
            "rights_review_complete": False,
            "source_path_disclosure_review_complete": False,
            "scientific_admission": False,
            "full_source_backup_complete": False,
            "files": files,
            "metadata_responses": copy.deepcopy(responses),
        }
        checksum_size = data["metadata_reference"]["checksum_inventory"]["size_bytes"]
        checksum: Record = {
            "size_bytes": checksum_size,
            "sha256": hashed(["synthetic-explicit-md5-inventory", self.source_id]),
            "wire_bytes_verified": True,
            "redirect_observed": False,
            "cache_reused": False,
        }
        if index is None:
            checksum["source_url"] = data["checksum_inventory_url"]
        else:
            checksum["metadata_kind"] = "explicit_md5_inventory"
        qualification: Record = {
            "source_id": self.source_id,
            "contract_sha256": self.spec["qualification_contract"]["sha256"],
            "source_selection_verified": True,
            "source_checksum_algorithm": "MD5",
            "status": "qualified",
            "native_selection_sha256": receiver.pipeline.digest(receiver.native_encoded(files)),
            "metadata_responses": responses,
            "checksum_inventory_response": checksum,
            "metadata_cleanup_complete": True,
            "metadata_transfer_attempts": [{"number": 1, "received_bytes": checksum_size}],
            "metadata_transferred_bytes": checksum_size,
            **flags(),
        }
        if index is None:
            pins = {row["opaque_object_id"]: row for row in data["objects"]}
            groups = []
            for group in data["groups"]:
                members = group["opaque_object_ids"]
                groups.append(
                    {
                        "group_id": group["group_id"],
                        "selected_count": group["selected_count"],
                        "selected_bytes": group["selected_bytes"],
                        "qualified_count": group["selected_count"],
                        "qualified_bytes": group["selected_bytes"],
                        "qualified_role_counts": {
                            role: sum(pins[key]["role"] == role for key in members)
                            for role in data["role_counts"]
                        },
                        "status": "qualified",
                        "attempts": [self.measured(pins[key], exact=False) for key in members],
                    }
                )
            qualification.update(
                selected_count=data["selected_count"],
                selected_bytes=data["selected_bytes"],
                qualified_count=data["selected_count"],
                qualified_bytes=data["selected_bytes"],
                role_counts=data["role_counts"],
                groups=groups,
            )
        else:
            pin = data["objects"][index]
            group = next(row for row in data["groups"] if index in row["object_indices"])
            qualification.update(
                object_index=index,
                indexed_objects=data["indexed_count"],
                selected_count=1,
                qualified_count=1,
                qualified_bytes=pin["source_size_bytes"],
                provider_checksum_algorithm_explicit=True,
                group_qualified=False,
                group_id=group["group_id"],
                group_selected_count=group["selected_count"],
                group_selected_bytes=group["selected_bytes"],
                qualified_role_counts={
                    role: int(role == pin["role"]) for role in data["role_counts"]
                },
                attempts=[self.measured(pin, exact=True)],
            )
            if self.source_id == "PXD021060":
                qualification.update(
                    record_type="fixed_pxd021060_object_qualification",
                    deposit_objects=data["selected_count"],
                )
            else:
                holds = data["held_checksum_declarations"]
                qualification.update(
                    record_type="fixed_pride_listed_subset_object_qualification",
                    listed_objects=data["selected_count"],
                    checksum_declared_objects=data["checksum_declared_count"],
                    unlocated_declaration_count=len(holds),
                    unlocated_qualified_count=0,
                    unlocated_declared_bytes=sum(row["source_size_bytes"] for row in holds),
                    checksum_declarations_verified=data["checksum_declared_count"],
                    unlocated_declarations_verified=len(holds),
                    taxonomy_discrepancy_retained=data["retained_holds"]["taxonomy"] is not None,
                    linked_modality_unresolved=(
                        data["retained_holds"]["linked_modality"] is not None
                    ),
                )
        records = []
        for source_id in self.inputs["source_ids"]:
            records.append(
                metadata
                if source_id == self.source_id
                else {
                    "source_id": source_id,
                    "status": (
                        "complete_primary_response_enumerated"
                        if source_id in self.inputs["native_pride_ids"]
                        else "not_enumerated_by_this_adapter"
                    ),
                }
            )
        receipt: Record = {
            "schema_version": 1,
            "inventory_id": self.inputs["inventory_id"],
            "status": "fixed_native_subset_enumerated",
            "source_revision": "a" * 40,
            "run_id": "7000",
            "run_attempt": "1",
            "source_bindings": copy.deepcopy(self.admission["source_bindings"]),
            "native_exit_code": 0,
            "native_timed_out": False,
            "native_runtime": "rustc 1.95.0 (1234567 2026-12-01)",
            "complete_primary_response_count": 7,
            "not_enumerated_source_count": 11,
            "raw_metadata_cleanup_complete": True,
            "temporary_originals_cleanup_complete": True,
            "provider_errors_disclosed": False,
            "filename_and_locations_disclosed": False,
            "records": records,
            self.spec["qualification_field"]: qualification,
            **{key: False for key in receiver.FALSE_FIELDS},
        }
        if index is not None:
            receipt.update(source_before_validated=True, source_after_validated=True)
            if self.source_id == "PXD021060":
                receipt["pxd021060_contract_sha256"] = self.spec["qualification_contract"]["sha256"]
            else:
                receipt.update(
                    listed_subset_source_id=self.source_id,
                    listed_subset_contract_sha256=self.spec["qualification_contract"]["sha256"],
                )
        return receipt

    def seal(self, *, sync_members: bool = True) -> None:
        self.admission["source_bindings_sha256"] = hashed(self.admission["source_bindings"])
        self.admission["source_tree_receipt"] = self.write("source-tree", self.tree)
        self.admission["independent_review"] = self.review(
            "source-review", self.admission, "pride_producer_source_review"
        )
        self.admission_binding = self.write("source-admission", self.admission)
        for index, (job, raw, actual) in enumerate(
            zip(self.receiving["jobs"], self.receipts, self.hosted, strict=True)
        ):
            job["producer_receipt"] = self.write(f"producer-{index}", raw)
            if sync_members:
                actual["member"] = {
                    "name": receiver.MEMBER,
                    "size_bytes": job["producer_receipt"]["size_bytes"],
                    "sha256": job["producer_receipt"]["sha256"],
                    "crc32": 123456,
                }
                actual["expanded_size_bytes"] = job["producer_receipt"]["size_bytes"]
            actual["source_bindings_sha256"] = self.admission["source_bindings_sha256"]
            job["hosted_evidence"] = self.write(f"hosted-{index}", actual)
        self.receiving["source_admission"] = self.admission_binding
        self.receiving["independent_review"] = self.review(
            "receiving-review", self.receiving, "pride_byte_receiving_review"
        )
        self.receiving_binding = self.write("receiving", self.receiving)

    def receive(self) -> tuple[Record, list[str]]:
        if self.source_id == "PXD021561":
            return receiver.receive_grouped(
                self.root, self.admission_binding, self.receiving_binding
            )
        return receiver.receive_matrix(
            self.root, self.source_id, self.admission_binding, self.receiving_binding
        )

    def qualification(self, index: int = 0) -> Record:
        return self.receipts[index][self.spec["qualification_field"]]

    def reject(self, code: str = "pride_") -> None:
        with self.assertRaisesRegex(receiver.ReceivingError, code):
            self.receive()

    def test_grouped_complete_receives_exact_objects_and_unpublished_groups(self) -> None:
        result, paths = self.receive()
        self.assertEqual(result["selected_count"], 34)
        self.assertEqual(result["selected_bytes"], 5_325_693_582)
        self.assertEqual(len(result["groups"]), 2)
        self.assertEqual(
            [row["opaque_object_id"] for row in result["objects"]],
            [row["opaque_object_id"] for row in self.data["objects"]],
        )
        self.assertEqual(
            [row["opaque_object_ids"] for row in result["groups"]],
            [row["opaque_object_ids"] for row in self.data["groups"]],
        )
        self.assertIn(receiver.CONTRACT_PATH, paths)
        self.assertEqual(paths, list(dict.fromkeys(paths)))
        self.assertFalse(result["redistribution_approved"])
        self.assertFalse(result["registered"])
        for group in result["groups"]:
            self.assertLessEqual(group["original_bytes"], 4_000_000_000)
            self.assertIsNone(group["notice_bytes"])
            self.assertIsNone(group["manifest_binding"])
            self.assertFalse(group["publication"])
        for key in receiver.ROW_FALSE_FIELDS:
            self.assertFalse(result[key])
            self.assertTrue(all(row[key] is False for row in result["objects"]))

    def test_all_four_matrix_sources_preserve_frozen_members_and_holds(self) -> None:
        for source_id, count in (
            ("PXD021060", 34),
            ("PXD056368", 35),
            ("PXD066016", 27),
            ("PXD073641", 42),
        ):
            with self.subTest(source_id=source_id):
                self.build(source_id)
                result, _ = self.receive()
                self.assertEqual(result["selected_count"], count)
                self.assertEqual(
                    [row["object_index"] for row in result["objects"]], list(range(count))
                )
                self.assertEqual(result["selected_bytes"], self.data["selected_bytes"])
                self.assertEqual(
                    result["held_checksum_declarations"],
                    self.data.get("held_checksum_declarations", []),
                )
                self.assertEqual(
                    result["retained_holds"],
                    self.data.get("retained_holds", {"linked_modality": None, "taxonomy": None}),
                )
                self.assertFalse(result["full_source_backup_complete"])
                self.assertFalse(result["scientific_admission"])

    def test_successful_jobs_in_failed_or_cancelled_matrix_run_remain_individual(self) -> None:
        self.build("PXD066016")
        for outcome in ("failure", "cancelled"):
            with self.subTest(outcome=outcome):
                for job, actual in zip(self.receiving["jobs"], self.hosted, strict=True):
                    job["run_conclusion"] = outcome
                    actual["run_conclusion"] = outcome
                self.seal()
                result, _ = self.receive()
                self.assertEqual(result["selected_count"], 27)
                self.assertFalse(result["publication"])

    def test_exact_restart_retry_accounting_is_retained(self) -> None:
        self.build("PXD021060")
        measured = self.qualification()["attempts"][0]
        size = measured["observed_bytes"]
        final = measured["transfer_attempts"][0]
        final["number"] = 2
        measured["transfer_attempts"].insert(
            0,
            {
                "number": 1,
                "received_bytes": 73,
                "response_status": 200,
                "response_content_length": size,
                "elapsed_milliseconds": 4,
                "outcome": "short_response",
            },
        )
        measured["transferred_bytes"] = size + 73
        self.seal()
        result, _ = self.receive()
        self.assertEqual(result["objects"][0]["transferred_bytes"], size + 73)
        self.assertEqual(result["objects"][0]["transfer_attempts"][0]["outcome"], "short_response")

    def test_explicit_metadata_retry_and_grouped_byte_retry_are_accounted(self) -> None:
        qualification = self.qualification()
        metadata_size = qualification["checksum_inventory_response"]["size_bytes"]
        qualification["metadata_transfer_attempts"] = [
            {"number": 1, "received_bytes": 12},
            {"number": 2, "received_bytes": metadata_size},
        ]
        qualification["metadata_transferred_bytes"] = metadata_size + 12
        measured = qualification["groups"][0]["attempts"][0]
        size = measured["observed_bytes"]
        measured["transfer_attempts"] = [
            {"number": 1, "received_bytes": 3},
            {"number": 2, "received_bytes": size},
        ]
        measured["transferred_bytes"] = size + 3
        self.seal()
        result, _ = self.receive()
        observed = next(
            row
            for row in result["objects"]
            if row["opaque_object_id"] == measured["opaque_object_id"]
        )
        self.assertEqual(observed["transferred_bytes"], size + 3)

    def test_pending_admission_and_receiving_are_not_executable(self) -> None:
        for target, key, value in (
            ("admission", "status", "pending"),
            ("admission", "actual_source_revision", None),
            ("admission", "actual_final_source_reviewed", False),
            ("receiving", "record_is_actual_receiving", False),
            ("receiving", "status", "pending"),
        ):
            with self.subTest(target=target, key=key):
                self.build("PXD021561")
                getattr(self, target)[key] = value
                self.seal()
                self.reject()

    def test_source_review_is_independent_and_covers_exact_projection(self) -> None:
        self.admission["prepared_by"] = "synthetic-independent-reviewer"
        self.seal()
        self.reject("pride_independent_review")
        self.build("PXD021561")
        self.admission["actual_source_revision"] = "d" * 40
        self.admission_binding = self.write("source-admission", self.admission)
        self.reject("pride_independent_review")

    def test_receiving_review_is_independent_and_covers_exact_jobs(self) -> None:
        self.receiving["prepared_by"] = "synthetic-independent-reviewer"
        self.seal()
        self.reject("pride_independent_review")
        self.build("PXD021561")
        self.receiving["jobs"][0]["job_id"] += 1
        self.receiving_binding = self.write("receiving", self.receiving)
        self.reject("pride_independent_review")

    def test_exact_historical_map_is_not_replaced_by_current_checkout(self) -> None:
        path = self.root / "scripts/bronze_source_inventory.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("different current source; no historical attribution\n")
        result, _ = self.receive()
        self.assertEqual(result["actual_source_revision"], "a" * 40)
        self.assertEqual(result["source_bindings_sha256"], self.admission["source_bindings_sha256"])
        self.receipts[0]["source_bindings"]["scripts/bronze_source_inventory.py"] = "d" * 64
        self.seal()
        self.reject("pride_producer_receipt")

    def test_source_map_missing_extra_and_invariant_rebinding_are_rejected(self) -> None:
        path = self.contract["input"]["path"]
        for mutation in ("missing", "extra", "invariant"):
            with self.subTest(mutation=mutation):
                self.build("PXD021561")
                if mutation == "missing":
                    del self.admission["source_bindings"][path]
                elif mutation == "extra":
                    self.admission["source_bindings"]["unreviewed.py"] = "d" * 64
                    self.admission["source_tree_entries"]["unreviewed.py"] = {
                        "git_blob": "e" * 40,
                        "size_bytes": 1,
                        "sha256": "d" * 64,
                    }
                else:
                    self.admission["source_bindings"][path] = "d" * 64
                    self.admission["source_tree_entries"][path]["sha256"] = "d" * 64
                self.seal()
                self.reject("pride_(source_map|fixed_source_entry)")

    def test_source_tree_and_actual_revision_must_agree(self) -> None:
        self.tree["source_tree"] = "d" * 40
        self.seal()
        self.reject("pride_actual_source_tree")
        self.build("PXD021561")
        self.hosted[0]["source_revision"] = "d" * 40
        self.seal()
        self.reject("pride_hosted_attribution")
        self.build("PXD021561")
        self.receipts[0]["source_revision"] = "d" * 40
        self.seal()
        self.reject("pride_producer_receipt")

    def test_complete_matrix_requires_each_index_once(self) -> None:
        self.build("PXD066016")
        self.receiving["jobs"].pop()
        self.receipts.pop()
        self.hosted.pop()
        self.seal()
        self.reject("pride_job_closure")
        self.build("PXD066016")
        self.receiving["jobs"][1]["object_index"] = 0
        self.hosted[1]["object_index"] = 0
        self.hosted[1]["artifact"]["name"] = self.hosted[0]["artifact"]["name"]
        self.hosted[1]["upload_step"]["artifact_name"] = self.hosted[0]["artifact"]["name"]
        self.seal()
        self.reject("pride_duplicate_index")

    def test_job_and_artifact_reuse_are_rejected(self) -> None:
        for key in ("job", "artifact"):
            with self.subTest(key=key):
                self.build("PXD066016")
                if key == "job":
                    self.receiving["jobs"][1]["job_id"] = self.receiving["jobs"][0]["job_id"]
                    self.hosted[1]["job_id"] = self.hosted[0]["job_id"]
                    self.hosted[1]["upload_step"]["job_id"] = self.hosted[0]["job_id"]
                else:
                    self.hosted[1]["artifact"]["id"] = self.hosted[0]["artifact"]["id"]
                    self.hosted[1]["upload_step"]["artifact_id"] = self.hosted[0]["artifact"]["id"]
                self.seal()
                self.reject("pride_duplicate_job_artifact")

    def test_group_membership_order_and_complete_outcomes_are_required(self) -> None:
        for mutation in ("reverse", "missing", "incomplete"):
            with self.subTest(mutation=mutation):
                self.build("PXD021561")
                group = self.qualification()["groups"][0]
                if mutation == "reverse":
                    group["attempts"].reverse()
                elif mutation == "missing":
                    group["attempts"].pop()
                else:
                    group["status"] = "incomplete"
                self.seal()
                self.reject("pride_grouped_membership")

    def test_failed_jobs_or_failed_uploads_never_receive_credit(self) -> None:
        for target in ("job", "upload"):
            with self.subTest(target=target):
                self.build("PXD021561")
                if target == "job":
                    self.hosted[0]["job_conclusion"] = "failure"
                else:
                    self.hosted[0]["upload_step"]["conclusion"] = "failure"
                self.seal()
                self.reject("pride_(hosted_attribution|upload_attribution)")

    def test_artifact_name_member_digest_and_crc_bound_are_exact(self) -> None:
        for mutation in ("name", "member", "crc", "expanded", "verified"):
            with self.subTest(mutation=mutation):
                self.build("PXD021561")
                actual = self.hosted[0]
                if mutation == "name":
                    actual["artifact"]["name"] += "-wrong"
                elif mutation == "member":
                    actual["member"]["sha256"] = "d" * 64
                elif mutation == "crc":
                    actual["member"]["crc32"] = 2**32
                elif mutation == "expanded":
                    actual["expanded_size_bytes"] += 1
                else:
                    actual["all_member_crc32_verified"] = False
                self.seal(sync_members=False)
                self.reject()

    def test_source_guards_and_distinct_grouped_dialect_are_enforced(self) -> None:
        self.build("PXD021060")
        for field in ("source_before_validated", "source_after_validated"):
            with self.subTest(field=field):
                self.receipts[0][field] = False
                self.seal()
                self.reject("pride_matrix_source_guards")
                self.receipts[0][field] = True
        self.build("PXD021561")
        self.receipts[0]["source_before_validated"] = True
        self.seal()
        self.reject("pride_grouped_source_guard_dialect")

    def test_foreign_qualification_and_native_failures_are_rejected(self) -> None:
        for key, value in (
            ("payload_qualification", {}),
            ("native_exit_code", 1),
            ("native_timed_out", True),
            ("failure_stage", "source_guard"),
            ("status", "failed"),
        ):
            with self.subTest(key=key):
                self.build("PXD021561")
                self.receipts[0][key] = value
                self.seal()
                self.reject("pride_producer_receipt")

    def test_native_denominator_and_source_order_are_not_waived(self) -> None:
        self.receipts[0]["records"].reverse()
        self.seal()
        self.reject("pride_native_source_set")
        self.build("PXD021561")
        target = next(
            row for row in self.receipts[0]["records"] if row["source_id"] == self.source_id
        )
        target["source_file_count"] += 1
        self.seal()
        self.reject("pride_native_selection")

    def test_current_metadata_is_joined_without_claiming_historical_wire_equality(self) -> None:
        actual = self.qualification()["metadata_responses"][0]["sha256"]
        historical = self.data["metadata_reference"]["project"]["sha256"]
        self.assertNotEqual(actual, historical)
        self.receive()
        self.qualification()["metadata_responses"][0]["sha256"] = "d" * 64
        self.seal()
        self.reject("pride_metadata_response_join")

    def test_native_opaque_membership_and_unlabelled_checksum_are_preserved(self) -> None:
        for mutation in ("opaque", "algorithm", "record_hash", "literal"):
            with self.subTest(mutation=mutation):
                self.build("PXD021561")
                target = next(
                    row for row in self.receipts[0]["records"] if row["source_id"] == self.source_id
                )
                row = target["files"][0]
                if mutation == "opaque":
                    row["opaque_object_id"] = "d" * 64
                elif mutation == "algorithm":
                    row["source_checksum_algorithm"] = "MD5"
                elif mutation == "record_hash":
                    row["source_record_sha256"] = None
                else:
                    row["source_checksum"] = "0" * 32
                    row["source_checksum_declared"] = True
                self.qualification()["native_selection_sha256"] = receiver.pipeline.digest(
                    receiver.native_encoded(target["files"])
                )
                self.seal()
                self.reject()

    def test_both_actual_checksums_exact_size_and_cleanup_are_required(self) -> None:
        for key, value in (
            ("computed_md5", "0" * 32),
            ("observed_sha256", None),
            ("observed_bytes", 1),
            ("declared_md5_matches", False),
            ("temporary_object_removed", False),
            ("file_bytes_at_cleanup", 1),
            ("download_attempted", False),
            ("status", "failed"),
        ):
            with self.subTest(key=key):
                self.build("PXD021561")
                self.qualification()["groups"][0]["attempts"][0][key] = value
                self.seal()
                self.reject()

    def test_incorrect_retry_shape_totals_and_outcomes_are_rejected(self) -> None:
        self.build("PXD021060")
        pristine = copy.deepcopy(self.qualification()["attempts"][0])
        for mutation in ("number", "total", "status", "outcome", "elapsed", "third"):
            with self.subTest(mutation=mutation):
                measured = copy.deepcopy(pristine)
                transfer = measured["transfer_attempts"][0]
                if mutation == "number":
                    transfer["number"] = 2
                elif mutation == "total":
                    measured["transferred_bytes"] += 1
                elif mutation == "status":
                    transfer["response_status"] = 302
                elif mutation == "outcome":
                    transfer["outcome"] = "short_response"
                elif mutation == "elapsed":
                    transfer["elapsed_milliseconds"] = True
                else:
                    measured["transfer_attempts"] *= 3
                self.qualification()["attempts"][0] = measured
                self.seal()
                self.reject()

    def test_metadata_selection_wire_identity_cleanup_and_retry_bounds_are_required(self) -> None:
        for mutation in ("selection", "wire", "cleanup", "size", "route", "transfer"):
            with self.subTest(mutation=mutation):
                self.build("PXD021561")
                qualification = self.qualification()
                if mutation == "selection":
                    qualification["source_selection_verified"] = False
                elif mutation == "wire":
                    qualification["checksum_inventory_response"]["wire_bytes_verified"] = False
                elif mutation == "cleanup":
                    qualification["metadata_cleanup_complete"] = False
                elif mutation == "size":
                    qualification["checksum_inventory_response"]["size_bytes"] = 16_385
                elif mutation == "route":
                    qualification["metadata_responses"][0]["source_url"] += "/wrong"
                else:
                    qualification["metadata_transfer_attempts"].insert(
                        0, {"number": 1, "received_bytes": 16_386}
                    )
                self.seal()
                self.reject()

    def test_raw_cleanup_and_all_publication_flags_remain_false(self) -> None:
        for key, value in (
            ("raw_metadata_cleanup_complete", False),
            ("temporary_originals_cleanup_complete", False),
            ("publication", True),
            ("scientific_admission", True),
            ("full_source_backup_complete", True),
        ):
            with self.subTest(key=key):
                self.build("PXD021561")
                self.receipts[0][key] = value
                self.seal()
                self.reject("pride_producer_receipt")
        for key in receiver.ROW_FALSE_FIELDS:
            with self.subTest(receiving_flag=key):
                self.build("PXD021561")
                self.receiving[key] = True
                self.seal()
                self.reject("pride_false_flags")

    def test_matrix_companions_are_distinct_and_do_not_invent_indexed_rows(self) -> None:
        self.build("PXD021060")
        result, _ = self.receive()
        companion = result["objects"][-1]
        self.assertEqual(companion["role"], "provider_notice")
        self.assertIsNone(companion["source_identity_sha256"])
        self.assertIsNone(companion["source_file_category"])
        self.assertEqual(len(result["objects"]), self.data["indexed_count"] + 1)
        self.qualification(33)["attempts"][0]["source_identity_sha256"] = "d" * 64
        self.seal()
        self.reject("pride_matrix_object_identity")

    def test_three_unlocated_declarations_and_taxonomy_hold_cannot_gain_credit(self) -> None:
        for source_id in ("PXD056368", "PXD066016", "PXD073641"):
            with self.subTest(source_id=source_id):
                self.build(source_id)
                self.qualification()["unlocated_qualified_count"] = 1
                self.seal()
                self.reject("pride_matrix_selection")
        self.build("PXD073641")
        self.qualification()["taxonomy_discrepancy_retained"] = False
        self.seal()
        self.reject("pride_matrix_selection")
        self.build("PXD056368")
        self.qualification()["linked_modality_unresolved"] = False
        self.seal()
        self.reject("pride_matrix_selection")

    def test_boolean_ids_and_conflicting_run_conclusions_are_rejected(self) -> None:
        self.receiving["jobs"][0]["job_id"] = True
        self.hosted[0]["job_id"] = True
        self.hosted[0]["upload_step"]["job_id"] = True
        self.seal()
        self.reject("pride_integer")
        self.build("PXD066016")
        self.receiving["jobs"][1]["run_conclusion"] = "failure"
        self.hosted[1]["run_conclusion"] = "failure"
        self.seal()
        self.reject("pride_run_conclusion_conflict")

    def test_historical_failed_receipts_are_retained_with_zero_credit(self) -> None:
        historical = self.write(
            "historical-failure",
            {
                "schema_version": 1,
                "status": "failed",
                "failure_stage": "source_guard",
                "source_revision": "e" * 40,
                "observed_bytes": 12,
                "publication": False,
            },
        )
        self.receiving["historical_receipts"] = [historical]
        self.seal()
        result, paths = self.receive()
        self.assertEqual(result["historical_receipts"], [historical])
        self.assertEqual(result["historical_receipt_credit"], 0)
        self.assertEqual(result["selected_count"], 34)
        self.assertIn(historical["path"], paths)
        self.receiving["historical_receipt_credit"] = 1
        self.seal()
        self.reject("pride_receiving_envelope")

    def test_history_cannot_alias_an_accepted_receipt(self) -> None:
        self.receiving["historical_receipts"] = [self.receiving["jobs"][0]["producer_receipt"]]
        self.seal()
        self.reject("pride_history_reuse")

    def test_bound_files_require_exact_bytes_and_safe_paths(self) -> None:
        binding = self.admission_binding
        path = self.root / binding["path"]
        path.write_bytes(path.read_bytes() + b" ")
        self.reject("pride_binding_size")
        self.build("PXD021561")
        self.admission_binding["sha256"] = "d" * 64
        self.reject("pride_binding_digest")
        self.build("PXD021561")
        self.admission_binding["path"] = receiver.DIRECTORY + "../../../outside.json"
        self.reject()

    def test_json_duplicate_nonfinite_and_size_bounds_reject_without_execution(self) -> None:
        for raw in (b'{"key":1,"key":2}', b'{"key":NaN}'):
            with self.subTest(raw=raw):
                name = receiver.DIRECTORY + "synthetic/invalid.json"
                (self.root / name).write_bytes(raw)
                self.admission_binding = {
                    "path": name,
                    "size_bytes": len(raw),
                    "sha256": receiver.pipeline.digest(raw),
                }
                self.reject("pride_receiving_shape")
        self.build("PXD021561")
        self.admission_binding["size_bytes"] = receiver.MAX_RECORD_BYTES + 1
        self.reject("pride_integer")

    def test_receipt_digest_remains_bound_after_hosted_review(self) -> None:
        name = self.receiving["jobs"][0]["producer_receipt"]["path"]
        path = self.root / name
        raw = path.read_bytes()
        path.write_bytes(raw.replace(b"qualified", b"qualifiex", 1))
        self.reject("pride_binding_digest")

    def test_unknown_source_and_cross_dialect_calls_are_rejected(self) -> None:
        with self.assertRaisesRegex(receiver.ReceivingError, "pride_matrix_source"):
            receiver.receive_matrix(
                self.root, "PXD021561", self.admission_binding, self.receiving_binding
            )
        with self.assertRaisesRegex(receiver.ReceivingError, "pride_receiving_shape"):
            receiver.receive(self.root, "PXD000000", self.admission_binding, self.receiving_binding)
        self.build("PXD021060")
        with self.assertRaisesRegex(receiver.ReceivingError, "pride_source_admission"):
            receiver.receive_grouped(self.root, self.admission_binding, self.receiving_binding)


if __name__ == "__main__":
    unittest.main()
