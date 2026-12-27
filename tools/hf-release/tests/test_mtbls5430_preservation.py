"""Synthetic metadata exercises the fourteen unchanged RAW groups without payload requests."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_mtbls9306_remaining_preservation import (
    REMAINING_COVERAGE,
    ROOT,
    RemainingRawPreservationFixture,
    gate,
)

GROUPED_DIRECTORY = "research/qualification/mtbls5430-raw-preservation-2026-12-27/"
GROUPED_REVIEW = gate.MTBLS5430_REVIEW_PATH
GROUPED_COVERAGE = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "coverage-pxd016503-mtbls9306-mtbls5430-2026-12-27.json"
)


class GroupedRawPreservationFixture(RemainingRawPreservationFixture):
    def setUp(self):
        super().setUp()
        super().remaining_sync()
        self.grouped_review = json.loads((ROOT / GROUPED_REVIEW).read_bytes())
        self.grouped_review["status"] = "approved_exact_public_preservation"
        self.grouped_map = json.loads(
            (ROOT / (GROUPED_DIRECTORY + "release-map.json")).read_bytes()
        )
        self.grouped_manifests = {}
        paths = [
            GROUPED_DIRECTORY + "file-release-review.json",
            self.grouped_map["provider_announcement_projection"]["path"],
        ]
        approval = json.loads((ROOT / paths[0]).read_bytes())
        paths.extend(binding["path"] for binding in approval["source_evidence"])
        for group in self.grouped_map["groups"]:
            manifest = json.loads((ROOT / group["manifest"]["path"]).read_bytes())
            manifest["preparation_status"] = "received_public_preservation"
            self.grouped_manifests[group["release_id"]] = manifest
            paths.append(group["notice"]["path"])
        for name in paths:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        self.grouped_coverage = copy.deepcopy(self.remaining_coverage)
        actual = json.loads((ROOT / GROUPED_COVERAGE).read_bytes())
        self.grouped_row = next(row for row in actual["records"] if row["source_id"] == "MTBLS5430")
        self.grouped_coverage["records"] = [
            self.grouped_row if row["source_id"] == "MTBLS5430" else row
            for row in self.grouped_coverage["records"]
        ]
        self.grouped_coverage["evidence_files"].append({"path": GROUPED_REVIEW, "sha256": "0" * 64})
        self.enterContext(
            patch.object(gate, "MTBLS5430_RELEASE_MAP_SHA256", gate.MTBLS5430_RELEASE_MAP_SHA256)
        )

    def grouped_sync(self):
        super().remaining_sync()
        self.grouped_review["prior_coverage"] = self.write(
            REMAINING_COVERAGE, self.remaining_coverage
        )
        for group in self.grouped_map["groups"]:
            binding = self.write(
                group["manifest"]["path"], self.grouped_manifests[group["release_id"]]
            )
            group["manifest"].update(binding)
            gate.HOSTED_MANIFESTS[group["release_id"]] = binding["sha256"]
        binding = self.write(GROUPED_DIRECTORY + "release-map.json", self.grouped_map)
        self.grouped_review["release_map"] = binding
        gate.MTBLS5430_RELEASE_MAP_SHA256 = binding["sha256"]
        identity = self.write(GROUPED_REVIEW, self.grouped_review)
        self.grouped_row["evidence_sha256"] = identity["sha256"]
        for binding in self.grouped_coverage["evidence_files"]:
            if binding["path"] == GROUPED_REVIEW:
                binding["sha256"] = identity["sha256"]
        self.write(GROUPED_COVERAGE, self.grouped_coverage)

    def grouped_receive(self):
        self.grouped_sync()
        return gate.mtbls5430_transition(
            self.root, self.grouped_coverage["records"], self.grouped_review
        )

    def assert_grouped_rejected(self):
        with self.assertRaises((KeyError, TypeError, ValueError)):
            self.grouped_receive()

    def first_manifest(self):
        return self.grouped_manifests[self.grouped_map["groups"][0]["release_id"]]


class GroupedRawPreservationTests(GroupedRawPreservationFixture):
    def test_exact_groups_retain_all_individual_receipts_and_predecessors(self):
        proof, paths = self.grouped_receive()
        self.assertEqual(proof["selected"], 164)
        self.assertEqual(proof["selected_bytes"], 51_490_431_664)
        self.assertEqual(proof["historical_selected"], 14)
        self.assertFalse(proof["inventory_complete"])
        self.assertEqual(proof["predecessor"]["selected"], 25)
        self.assertEqual(proof["predecessor"]["predecessor"]["selected"], 35)
        self.assertEqual(proof["predecessor"]["predecessor"]["predecessor"]["selected"], 13)
        self.assertIn(REMAINING_COVERAGE, paths)
        self.assertIn(self.receiving["receipt"]["path"], paths)
        self.assertIn(GROUPED_DIRECTORY + "provider-announcement-projection.json", paths)
        self.assertEqual(len(paths), len(set(paths)))
        originals = [
            obj
            for manifest in self.grouped_manifests.values()
            for obj in manifest["objects"]
            if obj["kind"] == "external_source"
        ]
        self.assertEqual(len(originals), 164)
        self.assertEqual(len({obj["sha256"] for obj in originals}), 164)
        attempts = {}
        for obj in originals:
            receipt = obj["review_binding"]["actual_receipt"]
            key = (receipt["run_id"], receipt["run_attempt"])
            attempts[key] = attempts.get(key, 0) + 1
        self.assertEqual(
            attempts,
            {
                (51887104092, 1): 59,
                (51908937384, 1): 41,
                (51930415568, 1): 10,
                (51932579042, 1): 53,
                (51932579042, 2): 1,
            },
        )

    def test_full_coverage_preserves_article_and_contact_scopes(self):
        self.grouped_sync()
        rows, paths = gate.read_coverage(
            self.root,
            (self.root / gate.CATALOGUE_PATH).read_bytes(),
            (self.root / GROUPED_COVERAGE).read_bytes(),
        )
        self.assertEqual(len(rows), 18)
        self.assertEqual(sum(len(row["files"]) for row in rows), 268)
        row = next(row for row in rows if row["source_id"] == "MTBLS5430")
        self.assertEqual(len(row["files"]), 178)
        self.assertEqual(self.grouped_review["scope"]["current_selected_deposit"], 177)
        self.assertEqual(self.grouped_review["scope"]["remaining_source_linked_deposit"], 1)
        self.assertIsNone(row["inventory"]["expected_files"])
        self.assertFalse(row["inventory"]["complete"])
        self.assertIn("contact TXT", row["inventory"]["unresolved"])
        self.assertEqual(len(row["inventory"]["pending_supplement_qualification"]), 0)
        self.assertIn(GROUPED_REVIEW, paths)

    def test_each_original_group_keeps_its_whole_file_bound_and_notice(self):
        _, paths = self.grouped_receive()
        self.assertEqual(len(self.grouped_map["groups"]), 14)
        self.assertEqual(
            [group["original_inventory_batch"] for group in self.grouped_map["groups"]],
            list(range(3, 17)),
        )
        for group in self.grouped_map["groups"]:
            with self.subTest(batch=group["original_inventory_batch"]):
                manifest = self.grouped_manifests[group["release_id"]]
                self.assertLessEqual(group["declared_object_bytes"], 4_000_000_000)
                self.assertGreater(group["metadata_headroom_bytes"], 0)
                self.assertEqual(len(manifest["objects"]), group["original_paths"] + 1)
                self.assertIn(group["manifest"]["path"], paths)
                self.assertIn(group["notice"]["path"], paths)

    def test_missing_duplicate_or_reordered_group_is_rejected(self):
        original = copy.deepcopy(self.grouped_map["groups"])
        alternatives = [
            original[:-1],
            [*original[:-1], copy.deepcopy(original[0])],
            [original[1], original[0], *original[2:]],
        ]
        for groups in alternatives:
            with self.subTest(groups=len(groups)):
                self.grouped_map["groups"] = copy.deepcopy(groups)
                self.assert_grouped_rejected()

    def test_manifest_member_order_cannot_be_changed(self):
        objects = self.first_manifest()["objects"]
        objects[0], objects[1] = objects[1], objects[0]
        self.assert_grouped_rejected()

    def test_original_batch_and_recovery_selector_remain_different_fields(self):
        obj = next(
            obj
            for manifest in self.grouped_manifests.values()
            for obj in manifest["objects"]
            if obj["kind"] == "external_source"
            and obj["review_binding"]["actual_receipt"]["batch"]
            != obj["review_binding"]["original_inventory_batch"]
        )
        obj["review_binding"]["actual_receipt"]["batch"] = obj["review_binding"][
            "original_inventory_batch"
        ]
        self.assert_grouped_rejected()

    def test_retry_success_cannot_be_assigned_to_the_failed_attempt(self):
        obj = next(
            obj
            for manifest in self.grouped_manifests.values()
            for obj in manifest["objects"]
            if obj["kind"] == "external_source"
            and obj["review_binding"]["actual_receipt"]["run_attempt"] == 2
        )
        obj["review_binding"]["actual_receipt"]["run_attempt"] = 1
        self.assert_grouped_rejected()

    def test_manifest_selection_and_source_review_cannot_be_rebound(self):
        original = copy.deepcopy(self.first_manifest())
        release = self.grouped_map["groups"][0]["release_id"]
        for field, value in (
            ("original_inventory_batch", 4),
            ("original_paths", 8),
            ("original_bytes", 1),
            ("whole_files_only", False),
            ("original_inventory_order_preserved", False),
        ):
            with self.subTest(field=field):
                self.grouped_manifests[release] = copy.deepcopy(original)
                self.first_manifest()["selection"][field] = value
                self.assert_grouped_rejected()
        self.grouped_manifests[release] = copy.deepcopy(original)
        self.first_manifest()["source_review"]["git_blob"] = "0" * 40
        self.assert_grouped_rejected()

    def test_changed_bytes_routes_decisions_and_opaque_flags_are_rejected(self):
        original = copy.deepcopy(self.first_manifest())
        release = self.grouped_map["groups"][0]["release_id"]
        for mutation in (
            lambda row: row.update(size_bytes=1),
            lambda row: row.update(sha256="f" * 64),
            lambda row: row.update(cache_path="other.raw"),
            lambda row: row.update(local_path="other.raw"),
            lambda row: row.update(md5="a" * 32),
            lambda row: row["review_binding"].update(original_inventory_batch=True),
            lambda row: row["review_binding"].update(decision="pending"),
            lambda row: row["review_binding"]["observed_screen"].update(contents_reviewed=True),
            lambda row: row["review_binding"]["actual_receipt"].update(run_attempt=True),
        ):
            with self.subTest(mutation=mutation):
                self.grouped_manifests[release] = copy.deepcopy(original)
                mutation(self.first_manifest()["objects"][0])
                self.assert_grouped_rejected()

    def test_pending_manifest_cannot_supply_received_group_credit(self):
        self.first_manifest()["preparation_status"] = "inactive_draft_awaiting_hosted_receiving"
        self.assert_grouped_rejected()

    def test_notice_bytes_and_headroom_remain_bound(self):
        group = self.grouped_map["groups"][0]
        notice = self.root / group["notice"]["path"]
        original = notice.read_bytes()
        notice.write_bytes(original + b"\n")
        self.assertNotEqual(
            hashlib.sha256(notice.read_bytes()).digest(), hashlib.sha256(original).digest()
        )
        self.assert_grouped_rejected()
        notice.write_bytes(original)
        group["metadata_headroom_bytes"] += 1
        self.assert_grouped_rejected()

    def test_contact_file_cannot_replace_a_reviewed_raw_original(self):
        approval = json.loads(
            (self.root / (GROUPED_DIRECTORY + "file-release-review.json")).read_bytes()
        )
        inventory = json.loads((self.root / approval["source_evidence"][0]["path"]).read_bytes())
        contact = next(
            row
            for row in inventory["files"]
            if row["source_id"] == "MTBLS5430"
            and row["format"] == "txt"
            and row["archive_disposition"] == "source_linked"
        )
        self.first_manifest()["objects"][0]["source_url"] = contact["url"]
        self.assert_grouped_rejected()

    def test_pinned_metadata_and_provider_projection_cannot_be_rewritten(self):
        projection = self.root / self.grouped_map["provider_announcement_projection"]["path"]
        original = projection.read_bytes()
        projection.write_bytes(original + b"\n")
        self.assert_grouped_rejected()
        projection.write_bytes(original)
        approval = json.loads(
            (self.root / (GROUPED_DIRECTORY + "file-release-review.json")).read_bytes()
        )
        metadata = self.root / approval["source_evidence"][0]["path"]
        metadata.write_bytes(metadata.read_bytes() + b"\n")
        self.assert_grouped_rejected()

    def test_prior_article_or_study_objects_cannot_be_replaced(self):
        original = copy.deepcopy(self.grouped_row["files"])
        for index in (0, 1, 13):
            with self.subTest(index=index):
                self.grouped_row["files"] = copy.deepcopy(original)
                self.grouped_row["files"][index]["sha256"] = "e" * 64
                self.assert_grouped_rejected()

    def test_other_seventeen_source_rows_remain_exact(self):
        original = copy.deepcopy(self.grouped_coverage)
        for source_id in ("MTBLS9306", "PXD016503", "PXD041548"):
            with self.subTest(source=source_id):
                self.grouped_coverage = copy.deepcopy(original)
                row = next(
                    row
                    for row in self.grouped_coverage["records"]
                    if row["source_id"] == source_id
                )
                row["inventory"]["unresolved"] = "changed"
                self.assert_grouped_rejected()

    def test_completed_source_adoption_does_not_claim_hosted_execution(self):
        original = copy.deepcopy(self.grouped_review["source_adoption"])
        for field, value in (
            ("decision", "pending_final_adoption"),
            ("source_commit", "0" * 40),
            ("hosted_execution_claimed", True),
        ):
            with self.subTest(field=field):
                self.grouped_review["source_adoption"] = copy.deepcopy(original)
                self.grouped_review["source_adoption"][field] = value
                self.assert_grouped_rejected()

    def test_prior_transition_and_companion_holds_remain_effective(self):
        self.remaining_review["status"] = "pending_hosted_receiving"
        self.assert_grouped_rejected()
        self.remaining_review["status"] = "approved_exact_public_preservation"
        self.receipt["companion_qualification"]["status"] = "held"
        self.assert_grouped_rejected()

    def test_full_inventory_and_scientific_admission_are_not_granted(self):
        self.grouped_row["state"] = "complete"
        self.grouped_row["inventory"].update(complete=True, expected_files=178)
        self.assert_grouped_rejected()
        self.grouped_row["state"] = "pending"
        self.grouped_row["inventory"].update(complete=False, expected_files=None)
        self.grouped_review["scientific_admission"] = True
        self.assert_grouped_rejected()

    def test_pending_transition_or_predecessor_cycle_is_rejected(self):
        self.grouped_review["status"] = "pending_hosted_receiving"
        self.assert_grouped_rejected()
        self.grouped_review["status"] = "approved_exact_public_preservation"
        self.grouped_sync()
        self.grouped_review["prior_coverage"]["path"] = GROUPED_COVERAGE
        with self.assertRaisesRegex(ValueError, "evidence path"):
            gate.mtbls5430_transition(
                self.root, self.grouped_coverage["records"], self.grouped_review
            )


if __name__ == "__main__":
    unittest.main()
