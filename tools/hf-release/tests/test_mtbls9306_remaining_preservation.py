"""Exact metadata fixtures bind the remaining RAW tranche to both prior source decisions."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_mtbls9306_preservation import RAW_COVERAGE, ROOT, RawPreservationFixture, gate

REMAINING_RELEASE = "2026-12-27-mtbls9306-raw-remaining"
REMAINING_REVIEW = gate.MTBLS9306_REMAINING_REVIEW_PATH
REMAINING_DIRECTORY = "research/qualification/mtbls9306-raw-remaining-2026-12-27/"
REMAINING_COVERAGE = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "coverage-pxd016503-mtbls9306-all-raw-2026-12-27.json"
)


class RemainingRawPreservationFixture(RawPreservationFixture):
    def setUp(self):
        super().setUp()
        super().raw_sync()
        self.remaining_review = json.loads((ROOT / REMAINING_REVIEW).read_bytes())
        self.remaining_review["status"] = "approved_exact_public_preservation"
        self.remaining_manifest = json.loads(
            (ROOT / f"research/releases/{REMAINING_RELEASE}/manifest.json").read_bytes()
        )
        self.remaining_manifest["preparation_status"] = "received_public_preservation"
        self.remaining_coverage = copy.deepcopy(self.raw_coverage)
        actual = json.loads((ROOT / REMAINING_COVERAGE).read_bytes())
        self.remaining_row = next(
            row for row in actual["records"] if row["source_id"] == "MTBLS9306"
        )
        self.remaining_coverage["records"] = [
            self.remaining_row if row["source_id"] == "MTBLS9306" else row
            for row in self.remaining_coverage["records"]
        ]
        self.remaining_coverage["evidence_files"].append(
            {"path": REMAINING_REVIEW, "sha256": "0" * 64}
        )
        paths = [
            REMAINING_DIRECTORY + "file-release-review.json",
            f"research/releases/{REMAINING_RELEASE}/NOTICE.md",
            *(binding["path"] for binding in self.remaining_review["metadata"].values()),
        ]
        for name in paths:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())

    def remaining_sync(self):
        super().raw_sync()
        self.remaining_review["prior_coverage"] = self.write(RAW_COVERAGE, self.raw_coverage)
        manifest_path = f"research/releases/{REMAINING_RELEASE}/manifest.json"
        self.remaining_review["manifest"] = self.write(manifest_path, self.remaining_manifest)
        gate.HOSTED_MANIFESTS[REMAINING_RELEASE] = self.remaining_review["manifest"]["sha256"]
        identity = self.write(REMAINING_REVIEW, self.remaining_review)
        self.remaining_row["evidence_sha256"] = identity["sha256"]
        for binding in self.remaining_coverage["evidence_files"]:
            if binding["path"] == REMAINING_REVIEW:
                binding["sha256"] = identity["sha256"]
        self.write(REMAINING_COVERAGE, self.remaining_coverage)

    def remaining_receive(self):
        self.remaining_sync()
        return gate.mtbls9306_remaining_transition(
            self.root, self.remaining_coverage["records"], self.remaining_review
        )

    def assert_remaining_rejected(self):
        with self.assertRaises((KeyError, TypeError, ValueError)):
            self.remaining_receive()


class RemainingRawPreservationTests(RemainingRawPreservationFixture):
    def test_exact_addition_retains_duplicate_payload_paths_and_predecessor(self):
        proof, paths = self.remaining_receive()
        self.assertEqual(proof["selected"], 25)
        self.assertEqual(proof["selected_bytes"], 2_417_216_811)
        self.assertEqual(proof["historical_selected"], 45)
        self.assertFalse(proof["inventory_complete"])
        self.assertEqual(proof["predecessor"]["selected"], 35)
        self.assertEqual(proof["predecessor"]["predecessor"]["selected"], 13)
        self.assertEqual(proof["predecessor"]["data_originals"], 35)
        self.assertEqual(proof["predecessor"]["provider_manifest_companions"], 0)
        self.assertIn(RAW_COVERAGE, paths)
        self.assertIn(self.receiving["receipt"]["path"], paths)
        self.assertIn(REMAINING_DIRECTORY + "file-release-review.json", paths)
        self.assertEqual(len(paths), len(set(paths)))
        originals = [
            row for row in self.remaining_manifest["objects"] if row["kind"] == "external_source"
        ]
        self.assertEqual(len(originals), 25)
        self.assertEqual(len({row["sha256"] for row in originals}), 22)

    def test_full_coverage_receives_both_stages_without_completing_the_mouse_study(self):
        self.remaining_sync()
        rows, paths = gate.read_coverage(
            self.root,
            (self.root / gate.CATALOGUE_PATH).read_bytes(),
            (self.root / REMAINING_COVERAGE).read_bytes(),
        )
        self.assertEqual(len(rows), 18)
        self.assertEqual(sum(len(row["files"]) for row in rows), 104)
        mouse = next(row for row in rows if row["source_id"] == "MTBLS9306")
        self.assertEqual(len(mouse["files"]), 70)
        self.assertIsNone(mouse["inventory"]["expected_files"])
        self.assertFalse(mouse["inventory"]["complete"])
        self.assertIn("two ZIP files and the contact TXT", mouse["inventory"]["unresolved"])
        self.assertEqual(len(mouse["inventory"]["pending_supplement_qualification"]), 1)
        self.assertIn(RAW_COVERAGE, paths)
        self.assertIn(REMAINING_REVIEW, paths)

    def test_successor_cannot_rewrite_the_pxd_stage_or_another_source(self):
        original = copy.deepcopy(self.remaining_coverage)
        for key in ("PXD016503", "MTBLS5430"):
            with self.subTest(source=key):
                self.remaining_coverage = copy.deepcopy(original)
                row = next(
                    row for row in self.remaining_coverage["records"] if row["source_id"] == key
                )
                row["inventory"]["unresolved"] = "changed"
                self.assert_remaining_rejected()

    def test_duplicate_payloads_cannot_be_deduplicated_out_of_the_locator_inventory(self):
        seen = set()
        objects = []
        for row in self.remaining_manifest["objects"]:
            if row["kind"] == "external_source":
                if row["sha256"] in seen:
                    continue
                seen.add(row["sha256"])
            objects.append(row)
        self.remaining_manifest["objects"] = objects
        self.assert_remaining_rejected()

    def test_historical_measurement_group_cannot_replace_the_actual_recovery_batch(self):
        obj = next(
            row
            for row in self.remaining_manifest["objects"]
            if row["kind"] == "external_source"
            and row["review_binding"]["actual_receipt"]["run_id"] == 51908937384
        )
        obj["review_binding"]["actual_receipt"]["batch"] = 2
        self.assert_remaining_rejected()

    def test_changed_bytes_routes_and_opaque_screen_are_rejected(self):
        original = copy.deepcopy(self.remaining_manifest)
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
                self.remaining_manifest = copy.deepcopy(original)
                mutation(self.remaining_manifest["objects"][0])
                self.assert_remaining_rejected()

    def test_rebinding_old_source_linked_flags_cannot_replace_the_new_review(self):
        binding = self.remaining_review["metadata"]["source_inventory"]
        doc = json.loads((self.root / binding["path"]).read_bytes())
        url = self.remaining_manifest["objects"][0]["source_url"]
        row = next(row for row in doc["files"] if row["url"] == url)
        row.update(public_copy_approved=True, archive_disposition="approved_for_preservation")
        self.remaining_review["metadata"]["source_inventory"] = self.write(binding["path"], doc)
        self.assert_remaining_rejected()

    def test_source_notice_bytes_remain_required(self):
        notice = self.root / f"research/releases/{REMAINING_RELEASE}/NOTICE.md"
        original = notice.read_bytes()
        notice.write_bytes(original + b"\n")
        self.assertNotEqual(
            hashlib.sha256(notice.read_bytes()).digest(), hashlib.sha256(original).digest()
        )
        self.assert_remaining_rejected()

    def test_old_article_selection_and_hold_cannot_be_removed(self):
        self.remaining_row["files"] = self.remaining_row["files"][1:]
        self.assert_remaining_rejected()

    def test_raw_tranche_does_not_establish_whole_source_completeness(self):
        self.remaining_row["state"] = "complete"
        self.remaining_row["inventory"].update(complete=True, expected_files=70)
        self.assert_remaining_rejected()

    def test_pxd_companion_hold_prevents_receiving_the_ordered_successor(self):
        self.receipt["companion_qualification"]["status"] = "held"
        self.assert_remaining_rejected()

    def test_pending_raw_transition_is_not_an_approved_source_decision(self):
        self.remaining_review["status"] = "pending_hosted_receiving"
        self.assert_remaining_rejected()

    def test_predecessor_path_cannot_expand_or_cycle(self):
        self.remaining_sync()
        self.remaining_review["prior_coverage"]["path"] = REMAINING_COVERAGE
        with self.assertRaisesRegex(ValueError, "evidence path"):
            gate.mtbls9306_remaining_transition(
                self.root, self.remaining_coverage["records"], self.remaining_review
            )

    def test_first_tranche_pending_review_blocks_the_second(self):
        self.raw_review["status"] = "pending_hosted_receiving"
        self.assert_remaining_rejected()

    def test_first_tranche_originals_remain_exact_and_payload_sets_stay_distinct(self):
        self.remaining_receive()
        before = [
            row for row in self.raw_manifest["objects"] if row["kind"] == "external_source"
        ]
        after = [
            row
            for row in self.remaining_manifest["objects"]
            if row["kind"] == "external_source"
        ]
        self.assertFalse(
            {row["source_url"] for row in before} & {row["source_url"] for row in after}
        )
        self.assertEqual(len({row["sha256"] for row in [*before, *after]}), 54)
        self.remaining_row["files"][10]["sha256"] = "f" * 64
        self.assert_remaining_rejected()


if __name__ == "__main__":
    unittest.main()
