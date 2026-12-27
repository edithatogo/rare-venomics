"""Exact metadata fixtures exercise the ordered RAW successor without payload requests."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_pxd_preservation import PXD_COVERAGE, ROOT, PxdPreservationFixture, gate

RAW_RELEASE = "2026-12-27-mtbls9306-raw-originals"
RAW_REVIEW = gate.MTBLS9306_REVIEW_PATH
RAW_DIRECTORY = "research/qualification/mtbls9306-raw-preservation-2026-12-27/"
RAW_COVERAGE = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "coverage-pxd016503-mtbls9306-2026-12-27.json"
)


class RawPreservationFixture(PxdPreservationFixture):
    def setUp(self):
        super().setUp()
        super().sync()
        self.raw_review = json.loads((ROOT / RAW_REVIEW).read_bytes())
        self.raw_review["status"] = "approved_exact_public_preservation"
        self.raw_manifest = json.loads(
            (ROOT / f"research/releases/{RAW_RELEASE}/manifest.json").read_bytes()
        )
        self.raw_manifest["preparation_status"] = "received_public_preservation"
        self.raw_coverage = copy.deepcopy(self.coverage)
        actual = json.loads((ROOT / RAW_COVERAGE).read_bytes())
        self.raw_row = next(row for row in actual["records"] if row["source_id"] == "MTBLS9306")
        self.raw_coverage["records"] = [
            self.raw_row if row["source_id"] == "MTBLS9306" else row
            for row in self.raw_coverage["records"]
        ]
        self.raw_coverage["evidence_files"].append({"path": RAW_REVIEW, "sha256": "0" * 64})
        paths = [
            RAW_DIRECTORY + "file-release-review.json",
            f"research/releases/{RAW_RELEASE}/NOTICE.md",
            *(binding["path"] for binding in self.raw_review["metadata"].values()),
        ]
        for name in paths:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())

    def raw_sync(self):
        super().sync()
        self.raw_review["prior_coverage"] = self.write(PXD_COVERAGE, self.coverage)
        manifest_path = f"research/releases/{RAW_RELEASE}/manifest.json"
        self.raw_review["manifest"] = self.write(manifest_path, self.raw_manifest)
        gate.HOSTED_MANIFESTS[RAW_RELEASE] = self.raw_review["manifest"]["sha256"]
        identity = self.write(RAW_REVIEW, self.raw_review)
        self.raw_row["evidence_sha256"] = identity["sha256"]
        for binding in self.raw_coverage["evidence_files"]:
            if binding["path"] == RAW_REVIEW:
                binding["sha256"] = identity["sha256"]
        self.write(RAW_COVERAGE, self.raw_coverage)

    def raw_receive(self):
        self.raw_sync()
        return gate.mtbls9306_transition(self.root, self.raw_coverage["records"], self.raw_review)

    def assert_raw_rejected(self):
        with self.assertRaises((KeyError, TypeError, ValueError)):
            self.raw_receive()


class RawPreservationTests(RawPreservationFixture):
    def test_exact_addition_retains_duplicate_payload_paths_and_predecessor(self):
        proof, paths = self.raw_receive()
        self.assertEqual(proof["selected"], 35)
        self.assertEqual(proof["selected_bytes"], 3_171_514_960)
        self.assertEqual(proof["historical_selected"], 10)
        self.assertFalse(proof["inventory_complete"])
        self.assertEqual(proof["predecessor"]["selected"], 13)
        self.assertEqual(proof["predecessor"]["data_originals"], 12)
        self.assertEqual(proof["predecessor"]["provider_manifest_companions"], 1)
        self.assertIn(PXD_COVERAGE, paths)
        self.assertIn(self.receiving["receipt"]["path"], paths)
        self.assertIn(RAW_DIRECTORY + "file-release-review.json", paths)
        self.assertEqual(len(paths), len(set(paths)))
        originals = [
            row for row in self.raw_manifest["objects"] if row["kind"] == "external_source"
        ]
        self.assertEqual(len(originals), 35)
        self.assertEqual(len({row["sha256"] for row in originals}), 32)

    def test_full_coverage_receives_both_stages_without_completing_the_mouse_study(self):
        self.raw_sync()
        rows, paths = gate.read_coverage(
            self.root,
            (self.root / gate.CATALOGUE_PATH).read_bytes(),
            (self.root / RAW_COVERAGE).read_bytes(),
        )
        self.assertEqual(len(rows), 18)
        self.assertEqual(sum(len(row["files"]) for row in rows), 79)
        mouse = next(row for row in rows if row["source_id"] == "MTBLS9306")
        self.assertEqual(len(mouse["files"]), 45)
        self.assertIsNone(mouse["inventory"]["expected_files"])
        self.assertFalse(mouse["inventory"]["complete"])
        self.assertEqual(len(mouse["inventory"]["pending_supplement_qualification"]), 1)
        self.assertIn(PXD_COVERAGE, paths)
        self.assertIn(RAW_REVIEW, paths)

    def test_successor_cannot_rewrite_the_pxd_stage_or_another_source(self):
        original = copy.deepcopy(self.raw_coverage)
        for key in ("PXD016503", "MTBLS5430"):
            with self.subTest(source=key):
                self.raw_coverage = copy.deepcopy(original)
                row = next(row for row in self.raw_coverage["records"] if row["source_id"] == key)
                row["inventory"]["unresolved"] = "changed"
                self.assert_raw_rejected()

    def test_duplicate_payloads_cannot_be_deduplicated_out_of_the_locator_inventory(self):
        seen = set()
        objects = []
        for row in self.raw_manifest["objects"]:
            if row["kind"] == "external_source":
                if row["sha256"] in seen:
                    continue
                seen.add(row["sha256"])
            objects.append(row)
        self.raw_manifest["objects"] = objects
        self.assert_raw_rejected()

    def test_historical_measurement_group_cannot_replace_the_actual_recovery_batch(self):
        obj = next(
            row
            for row in self.raw_manifest["objects"]
            if row["kind"] == "external_source"
            and row["review_binding"]["actual_receipt"]["run_id"] == 51908937384
        )
        obj["review_binding"]["actual_receipt"]["batch"] = 1
        self.assert_raw_rejected()

    def test_changed_bytes_routes_and_opaque_screen_are_rejected(self):
        original = copy.deepcopy(self.raw_manifest)
        for mutation in (
            lambda row: row.update(size_bytes=1),
            lambda row: row.update(sha256="f" * 64),
            lambda row: row.update(cache_path="other.raw"),
            lambda row: row.update(local_path="other.raw"),
            lambda row: row.update(md5="a" * 32),
            lambda row: row["review_binding"]["observed_screen"].update(contents_reviewed=True),
            lambda row: row["review_binding"].update(scientific_admission=True),
            lambda row: row["review_binding"]["actual_receipt"].update(run_attempt=True),
        ):
            with self.subTest(mutation=mutation):
                self.raw_manifest = copy.deepcopy(original)
                mutation(self.raw_manifest["objects"][0])
                self.assert_raw_rejected()

    def test_rebinding_old_source_linked_flags_cannot_replace_the_new_review(self):
        binding = self.raw_review["metadata"]["source_inventory"]
        doc = json.loads((self.root / binding["path"]).read_bytes())
        url = self.raw_manifest["objects"][0]["source_url"]
        row = next(row for row in doc["files"] if row["url"] == url)
        row.update(public_copy_approved=True, archive_disposition="approved_for_preservation")
        self.raw_review["metadata"]["source_inventory"] = self.write(binding["path"], doc)
        self.assert_raw_rejected()

    def test_source_notice_bytes_remain_required(self):
        notice = self.root / f"research/releases/{RAW_RELEASE}/NOTICE.md"
        original = notice.read_bytes()
        notice.write_bytes(original + b"\n")
        self.assertNotEqual(
            hashlib.sha256(notice.read_bytes()).digest(), hashlib.sha256(original).digest()
        )
        self.assert_raw_rejected()

    def test_old_article_selection_and_hold_cannot_be_removed(self):
        self.raw_row["files"] = self.raw_row["files"][1:]
        self.assert_raw_rejected()

    def test_raw_tranche_does_not_establish_whole_source_completeness(self):
        self.raw_row["state"] = "complete"
        self.raw_row["inventory"].update(complete=True, expected_files=45)
        self.assert_raw_rejected()

    def test_pxd_companion_hold_prevents_receiving_the_ordered_successor(self):
        self.receipt["companion_qualification"]["status"] = "held"
        self.assert_raw_rejected()

    def test_pending_raw_transition_is_not_an_approved_source_decision(self):
        self.raw_review["status"] = "pending_hosted_receiving"
        self.assert_raw_rejected()

    def test_predecessor_path_cannot_expand_or_cycle(self):
        self.raw_sync()
        self.raw_review["prior_coverage"]["path"] = RAW_COVERAGE
        with self.assertRaisesRegex(ValueError, "evidence path"):
            gate.mtbls9306_transition(self.root, self.raw_coverage["records"], self.raw_review)


if __name__ == "__main__":
    unittest.main()
