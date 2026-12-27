"""Synthetic receiving records exercise PXD scope without fetching original payloads."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import envenomation_archive as gate

ROOT = Path(__file__).resolve().parents[3]
DIRECTORY = "research/qualification/pxd016503-publication-2026-12-27/"
QUALIFIER = "research/qualification/pxd016503-byte-qualification-2026-12-27/"
REVIEW = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "pxd016503-inventory-review-2026-12-27.json"
)
RELEASE = "2026-12-27-pxd016503-originals"
PXD_COVERAGE = "research/qualification/envenomation-archive-2026-12-18/coverage-2026-12-27.json"


class PxdPreservationFixture(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.review = json.loads((ROOT / REVIEW).read_bytes())
        self.coverage = json.loads((ROOT / PXD_COVERAGE).read_bytes())
        self.manifest = json.loads(
            (ROOT / f"research/releases/{RELEASE}/manifest.json").read_bytes()
        )
        self.approval = json.loads((ROOT / (DIRECTORY + "file-release-review.json")).read_bytes())
        self.receiving = json.loads((ROOT / (DIRECTORY + "byte-receiving.json")).read_bytes())
        self.data = json.loads((ROOT / (QUALIFIER + "contract.json")).read_bytes())
        self.companion = json.loads((ROOT / (QUALIFIER + "companion-contract.json")).read_bytes())
        names = [
            self.review["prior_coverage"]["path"],
            QUALIFIER + "contract.json",
            QUALIFIER + "companion-contract.json",
            DIRECTORY + "source-map.json",
            gate.CATALOGUE_PATH,
        ]
        names.extend(
            item["path"] for item in self.coverage["evidence_files"] if item["path"] != REVIEW
        )
        for name in names:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        self.review["status"] = "approved_exact_public_preservation"
        self.manifest["preparation_status"] = "received_public_preservation"
        self.approval["status"] = "approved_exact_public_preservation"
        self.approval["release_decision"].update(
            status="approved_exact_public_preservation", public_copy_approved=True
        )
        self.receiving.update(
            status="received",
            conclusion="success",
            source_revision="a" * 40,
            source_tree="b" * 40,
            run_id=123,
            run_attempt=2,
            job_id=456,
        )
        self.receiving["artifact"] = {"id": 789, "size_bytes": 200, "sha256": "c" * 64}
        self.receiving["independent_review"]["status"] = "accepted"
        self.receiving["receipt"]["path"] = DIRECTORY + "synthetic-receipt.json"
        flags = {
            "contents_reviewed": False,
            "disclosure_approved": False,
            "publication": False,
            "scientific_admission": False,
            "full_source_backup_complete": False,
        }
        attempts = []
        by_id = {row["opaque_object_id"]: row for row in self.approval["files"]}
        for declaration in self.data["selection"]:
            key = declaration["opaque_object_id"]
            size = declaration["source_size_bytes"]
            checksum = hashlib.sha256(("synthetic:" + key).encode()).hexdigest()
            attempts.append(
                {
                    "opaque_object_id": key,
                    "source_record_sha256": declaration["source_record_sha256"],
                    "source_file_category": declaration["source_file_category"],
                    "source_checksum": declaration["source_checksum"],
                    "source_checksum_algorithm": None,
                    "status": "qualified",
                    "declared_bytes": size,
                    "file_bytes_at_cleanup": size,
                    "observed_sha256": checksum,
                    "computed_sha1": declaration["source_checksum"].lower(),
                    "provider_literal_matches_computed_sha1": True,
                    "download_attempted": True,
                    "temporary_object_removed": True,
                    "transferred_bytes": size,
                    "transfer_attempts": [{"received_bytes": size}],
                }
            )
            by_id[key].update(verified_size_bytes=size, verified_sha256=checksum)
            obj = next(
                item
                for item in self.manifest["objects"]
                if item.get("review_binding", {}).get("opaque_object_id") == key
            )
            obj.update(size_bytes=size, sha256=checksum)
        companion_sha = hashlib.sha256(b"synthetic companion").hexdigest()
        companion_seen = {
            **flags,
            "source_id": "PXD016503",
            "contract_sha256": self.review["contracts"]["companion"]["sha256"],
            "opaque_object_id": self.companion["opaque_object_id"],
            "status": "qualified",
            "source_selection_verified": True,
            "source_checksum_algorithm": "MD5",
            "source_checksum": self.companion["declared_checksum"],
            "computed_md5": self.companion["declared_checksum"],
            "declared_md5_matches": True,
            "source_file_credit": 0,
            "declared_bytes": 1330,
            "observed_bytes": 1330,
            "observed_sha256": companion_sha,
            "download_attempted": True,
            "temporary_object_removed": True,
            "transferred_bytes": 1330,
            "transfer_attempts": [{"received_bytes": 1330}],
        }
        self.approval["companion_review"].update(
            final_artifact_release_approved=True,
            verified_size_bytes=1330,
            verified_sha256=companion_sha,
            verified_md5=self.companion["declared_checksum"],
            exact_declared_md5_match=True,
        )
        companion_object = next(
            item
            for item in self.manifest["objects"]
            if item.get("source_url") == self.companion["source_url"]
        )
        companion_object.update(size_bytes=1330, sha256=companion_sha)
        responses = [
            {
                "source_url": identity["url"],
                "size_bytes": identity["size_bytes"],
                "sha256": identity["sha256"],
                "redirect_observed": False,
                "cache_reused": False,
            }
            for identity in (self.data["project_response"], self.data["files_response"])
        ]
        self.receipt = {
            "status": "fixed_native_subset_enumerated",
            "source_revision": self.receiving["source_revision"],
            "run_id": str(self.receiving["run_id"]),
            "run_attempt": str(self.receiving["run_attempt"]),
            "source_bindings": copy.deepcopy(self.receiving["qualification_source_bindings"]),
            "raw_metadata_cleanup_complete": True,
            "temporary_originals_cleanup_complete": True,
            "publication": False,
            "scientific_admission": False,
            "full_source_backup_complete": False,
            "provider_errors_disclosed": False,
            "filename_and_locations_disclosed": False,
            "records": [
                {
                    "source_id": "PXD016503",
                    "status": "complete_primary_response_enumerated",
                    "files": copy.deepcopy(self.data["selection"]),
                    "source_license_value_sha256": self.data["rights"][
                        "source_license_value_sha256"
                    ],
                    "metadata_responses": responses,
                }
            ],
            "payload_qualification": {
                **flags,
                "source_id": "PXD016503",
                "contract_sha256": self.review["contracts"]["data"]["sha256"],
                "status": "qualified",
                "qualified_count": 12,
                "qualified_bytes": 1_900_055_265,
                "provider_checksum_algorithm_explicit": False,
                "attempts": attempts,
            },
            "companion_qualification": companion_seen,
        }
        self.row = next(row for row in self.coverage["records"] if row["source_id"] == "PXD016503")
        self.row["files"] = [
            {
                "release_id": RELEASE,
                "path_in_repo": item["path_in_repo"],
                "size_bytes": item["size_bytes"],
                "sha256": item["sha256"],
            }
            for item in self.manifest["objects"]
            if item["kind"] == "external_source"
        ]
        self.review["source_coverage"][0]["selected_files"] = copy.deepcopy(self.row["files"])
        self.set_complete(False)
        self.enterContext(patch.dict(gate.HOSTED_MANIFESTS, {}, clear=False))

    def set_complete(self, complete):
        self.row["state"] = "complete" if complete else "pending"
        self.row["inventory"].update(complete=complete, expected_files=13 if complete else None)
        self.review["source_coverage"][0].update(
            state=self.row["state"],
            full_source_inventory_complete=complete,
            source_file_count=13 if complete else None,
        )

    def write(self, name, value):
        raw = (json.dumps(value, indent=2) + "\n").encode()
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        return {"path": name, "size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def sync(self):
        self.receiving["receipt"] = self.write(self.receiving["receipt"]["path"], self.receipt)
        self.review["byte_receiving"] = self.write(
            DIRECTORY + "byte-receiving.json", self.receiving
        )
        self.review["file_review"] = self.write(
            DIRECTORY + "file-release-review.json", self.approval
        )
        self.review["manifest"] = self.write(
            f"research/releases/{RELEASE}/manifest.json", self.manifest
        )
        gate.HOSTED_MANIFESTS[RELEASE] = self.review["manifest"]["sha256"]
        identity = self.write(REVIEW, self.review)
        self.row["evidence_sha256"] = identity["sha256"]
        for evidence in self.coverage["evidence_files"]:
            if evidence["path"] == REVIEW:
                evidence["sha256"] = identity["sha256"]
        self.write(PXD_COVERAGE, self.coverage)

    def receive(self):
        self.sync()
        return gate.pxd016503_transition(self.root, self.coverage["records"], self.review)

    def assert_rejected(self):
        with self.assertRaises((KeyError, TypeError, ValueError)):
            self.receive()


class PxdPreservationTests(PxdPreservationFixture):
    def test_data_and_deposit_denominators_stay_distinct(self):
        for complete in (False, True):
            with self.subTest(complete=complete):
                self.set_complete(complete)
                proof, paths = self.receive()
                self.assertEqual(
                    [
                        proof[key]
                        for key in ("data_originals", "provider_manifest_companions", "selected")
                    ],
                    [12, 1, 13],
                )
                self.assertEqual(proof["selected_bytes"], 1_900_056_595)
                self.assertEqual(proof["historical_selected"], 0)
                self.assertEqual(proof["historical_state"], "pending")
                self.assertIsNone(proof["historical_expected_files"])
                self.assertIs(proof["inventory_complete"], complete)
                self.assertEqual(len(paths), len(set(paths)))
                self.assertIn(self.receiving["receipt"]["path"], paths)
                self.assertFalse(self.review["scientific_admission"])
                self.assertFalse(self.review["whole_archive_complete"])

    def test_coverage_binds_nested_receipt_and_both_contracts(self):
        self.set_complete(True)
        self.sync()
        rows, paths = gate.read_coverage(
            self.root,
            (self.root / gate.CATALOGUE_PATH).read_bytes(),
            (self.root / PXD_COVERAGE).read_bytes(),
        )
        self.assertEqual(len(rows), 18)
        self.assertIn(DIRECTORY + "file-release-review.json", paths)
        self.assertIn(self.receiving["receipt"]["path"], paths)
        self.assertIn(QUALIFIER + "contract.json", paths)
        self.assertIn(QUALIFIER + "companion-contract.json", paths)
        self.assertEqual(sum(row["inventory"]["complete"] for row in rows), 1)

    def test_missing_companion_is_not_a_complete_deposit(self):
        self.row["files"] = [
            item for item in self.row["files"] if not item["path_in_repo"].endswith("/README.txt")
        ]
        self.assert_rejected()

    def test_duplicate_data_attempt_does_not_supply_the_missing_original(self):
        attempts = self.receipt["payload_qualification"]["attempts"]
        attempts[-1] = copy.deepcopy(attempts[0])
        self.assert_rejected()

    def test_original_measurements_compatibility_and_cleanup_are_required(self):
        original = copy.deepcopy(self.receipt)
        for key, value in (
            ("observed_sha256", "0" * 64),
            ("file_bytes_at_cleanup", 1),
            ("provider_literal_matches_computed_sha1", False),
            ("source_checksum_algorithm", "SHA-1"),
            ("computed_sha1", "0" * 40),
            ("temporary_object_removed", False),
            ("download_attempted", False),
            ("transferred_bytes", True),
            ("transfer_attempts", [{"received_bytes": True}]),
        ):
            with self.subTest(field=key):
                self.receipt = copy.deepcopy(original)
                self.receipt["payload_qualification"]["attempts"][0][key] = value
                self.assert_rejected()

    def test_companion_failure_cannot_rewrite_successful_twelve_object_result(self):
        original = copy.deepcopy(self.receipt)
        for key, value in (
            ("status", "held"),
            ("observed_bytes", 1329),
            ("computed_md5", "0" * 32),
            ("declared_md5_matches", False),
            ("source_file_credit", 1),
            ("source_selection_verified", False),
            ("temporary_object_removed", False),
        ):
            with self.subTest(field=key):
                self.receipt = copy.deepcopy(original)
                self.receipt["companion_qualification"][key] = value
                self.assert_rejected()
                self.assertEqual(self.receipt["payload_qualification"]["qualified_count"], 12)
                self.assertEqual(self.receipt["payload_qualification"]["status"], "qualified")

    def test_receiving_identity_and_admission_flags_are_required(self):
        original = copy.deepcopy(self.receiving)
        for key, value in (
            ("status", "pending_actual_hosted_byte_receiving"),
            ("source_revision", "d" * 40),
            ("run_attempt", True),
            ("scientific_admission", True),
        ):
            with self.subTest(field=key):
                self.receiving = copy.deepcopy(original)
                self.receiving[key] = value
                self.assert_rejected()

    def test_rebinding_both_receipts_cannot_change_the_qualified_source(self):
        path = "scripts/bronze_source_inventory.py"
        self.receiving["qualification_source_bindings"][path] = "e" * 64
        self.receipt["source_bindings"][path] = "e" * 64
        self.assert_rejected()

    def test_transient_byte_success_does_not_supply_public_copy_approval(self):
        self.approval["release_decision"]["public_copy_approved"] = False
        self.assert_rejected()

    def test_project_terms_must_match_the_reviewed_deposit(self):
        self.approval["source_terms_decision"]["project_declared_licence"] = "unreviewed"
        self.assert_rejected()

    def test_other_seventeen_source_decisions_cannot_change(self):
        other = next(row for row in self.coverage["records"] if row["source_id"] != "PXD016503")
        other["inventory"]["unresolved"] = "changed"
        self.assert_rejected()

    def test_historical_article_rights_cannot_be_inferred_from_cc0_data(self):
        self.row["inventory"]["rights_scope"]["article"] = "CC0"
        self.assert_rejected()

    def test_data_denominator_cannot_replace_deposit_object_denominator(self):
        self.set_complete(True)
        self.row["inventory"]["expected_files"] = 12
        self.assert_rejected()

    def test_an_allowlisted_url_cannot_be_substituted_for_another_original(self):
        objects = [row for row in self.manifest["objects"] if row["kind"] == "external_source"]
        objects[0]["source_url"], objects[1]["source_url"] = (
            objects[1]["source_url"],
            objects[0]["source_url"],
        )
        self.assert_rejected()

    def test_coverage_requires_the_exact_release_identity(self):
        self.row["files"][0]["release_id"] = "2026-12-26-bronze-inventory"
        self.assert_rejected()


if __name__ == "__main__":
    unittest.main()
