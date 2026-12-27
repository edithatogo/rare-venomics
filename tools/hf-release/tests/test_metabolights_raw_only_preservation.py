"""Metadata-only regressions keep qualified RAW preservation independent of PXD."""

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
import envenomation_archive as gate  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
DIRECTORY = "research/qualification/envenomation-archive-2026-12-18/"
BASELINE = DIRECTORY + "coverage-2026-12-26.json"
COVERAGES = (
    DIRECTORY + "coverage-mtbls9306-raw-first-2026-12-27.json",
    DIRECTORY + "coverage-mtbls9306-raw-all-2026-12-27.json",
    DIRECTORY + "coverage-metabolights-raw-2026-12-27.json",
)
REVIEWS = (
    gate.MTBLS9306_RAW_ONLY_REVIEW_PATH,
    gate.MTBLS9306_REMAINING_RAW_ONLY_REVIEW_PATH,
    gate.MTBLS5430_RAW_ONLY_REVIEW_PATH,
)
RECEIVERS = (
    gate.mtbls9306_raw_only_transition,
    gate.mtbls9306_remaining_raw_only_transition,
    gate.mtbls5430_raw_only_transition,
)
PUBLICATION_MAP = (
    "research/qualification/mtbls5430-raw-preservation-2026-12-27/publication-map.json"
)


class RawOnlyFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="RAW metadata fixture ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.coverages = [json.loads((ROOT / name).read_bytes()) for name in COVERAGES]
        self.reviews = [json.loads((ROOT / name).read_bytes()) for name in REVIEWS]
        self.release_map = json.loads((ROOT / PUBLICATION_MAP).read_bytes())
        self.manifests = {}
        paths = {gate.CATALOGUE_PATH, BASELINE, *COVERAGES, *REVIEWS, PUBLICATION_MAP}
        for coverage in self.coverages:
            paths.update(binding["path"] for binding in coverage["evidence_files"])
        for review in self.reviews:
            paths.add(review["file_review"]["path"])
        for review in self.reviews[:2]:
            paths.update(binding["path"] for binding in review["metadata"].values())
            paths.add(review["manifest"]["path"])
        approval = json.loads((ROOT / self.reviews[2]["file_review"]["path"]).read_bytes())
        paths.update(binding["path"] for binding in approval["source_evidence"])
        paths.add(self.release_map["original_source_proposal"]["path"])
        paths.add(self.release_map["provider_announcement_projection"]["path"])
        paths.update(group["manifest"]["path"] for group in self.release_map["groups"])
        manifest_paths = [review["manifest"]["path"] for review in self.reviews[:2]]
        manifest_paths.extend(group["manifest"]["path"] for group in self.release_map["groups"])
        for name in manifest_paths:
            manifest = json.loads((ROOT / name).read_bytes())
            self.manifests[manifest["release_id"]] = manifest
            paths.update(
                obj["source_path"] for obj in manifest["objects"] if obj["kind"] == "metadata"
            )
        for name in paths:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        self.enterContext(patch.dict(gate.HOSTED_MANIFESTS))
        self.enterContext(
            patch.object(gate, "MTBLS5430_ACTIVE_MAP_SHA256", gate.MTBLS5430_ACTIVE_MAP_SHA256)
        )

    def binding(self, name):
        raw = (self.root / name).read_bytes()
        return {"path": name, "size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def write(self, name, document):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        return self.binding(name)

    def sync(self):
        for review in self.reviews[:2]:
            name = review["manifest"]["path"]
            release = name.split("/")[-2]
            review["manifest"] = self.write(name, self.manifests[release])
            gate.HOSTED_MANIFESTS[release] = review["manifest"]["sha256"]
        for group in self.release_map["groups"]:
            binding = self.write(group["manifest"]["path"], self.manifests[group["release_id"]])
            group["manifest"].update(binding)
            gate.HOSTED_MANIFESTS[group["release_id"]] = binding["sha256"]
        self.reviews[2]["release_map"] = self.write(PUBLICATION_MAP, self.release_map)
        gate.MTBLS5430_ACTIVE_MAP_SHA256 = self.reviews[2]["release_map"]["sha256"]
        prior = self.binding(BASELINE)
        identities = {}
        for name, coverage, review, review_name in zip(
            COVERAGES, self.coverages, self.reviews, REVIEWS, strict=True
        ):
            review["prior_coverage"] = prior
            identities[review_name] = self.write(review_name, review)
            for binding in coverage["evidence_files"]:
                if binding["path"] in identities:
                    binding["sha256"] = identities[binding["path"]]["sha256"]
            for row in coverage["records"]:
                if row["evidence"] in identities:
                    row["evidence_sha256"] = identities[row["evidence"]]["sha256"]
            prior = self.write(name, coverage)

    def receive(self, stage=2):
        self.sync()
        return RECEIVERS[stage](self.root, self.coverages[stage]["records"], self.reviews[stage])

    def read_current(self):
        self.sync()
        return gate.read_coverage(
            self.root,
            (self.root / gate.CATALOGUE_PATH).read_bytes(),
            (self.root / COVERAGES[2]).read_bytes(),
        )

    def assert_rejected(self, stage=2):
        with self.assertRaises((KeyError, TypeError, ValueError)):
            self.receive(stage)

    def first_manifest(self):
        return self.manifests["2026-12-27-mtbls9306-raw-originals"]


class RawOnlyPreservationTests(RawOnlyFixture):
    def test_exact_three_stage_chain_keeps_the_unselected_pxd_baseline(self):
        proof, paths = self.receive()
        self.assertEqual(proof["selected"], 164)
        self.assertEqual(proof["predecessor"]["selected"], 25)
        first = proof["predecessor"]["predecessor"]
        self.assertEqual(first["selected"], 35)
        self.assertIsNone(first["predecessor"])
        self.assertIn(BASELINE, paths)
        self.assertIn(self.release_map["original_source_proposal"]["path"], paths)
        baseline = json.loads((self.root / BASELINE).read_bytes())
        original = next(row for row in baseline["records"] if row["source_id"] == "PXD016503")
        rows, _ = self.read_current()
        self.assertEqual(sum(len(row["files"]) for row in rows), 255)
        self.assertEqual(next(row for row in rows if row["source_id"] == "PXD016503"), original)
        self.assertEqual(original["files"], [])
        self.assertIsNone(original["inventory"]["expected_files"])
        self.assertFalse(original["inventory"]["complete"])

    def test_pxd_draft_receiving_is_neither_required_nor_consulted(self):
        name = "research/qualification/pxd016503-publication-2026-12-27/byte-receiving.json"
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"not a received PXD record")
        with patch.object(
            gate, "pxd016503_transition", side_effect=AssertionError("PXD consulted")
        ):
            rows, paths = self.read_current()
        self.assertEqual(sum(len(row["files"]) for row in rows), 255)
        self.assertNotIn(name, paths)
        self.assertNotIn("2026-12-27-pxd016503-originals", gate.HOSTED_MANIFESTS)

    def test_each_stage_preserves_every_other_source(self):
        originals = copy.deepcopy(self.coverages)
        for stage, source in enumerate(("MTBLS9306", "MTBLS9306", "MTBLS5430")):
            for other in ("PXD016503", "MTBLS5430" if source == "MTBLS9306" else "MTBLS9306"):
                with self.subTest(stage=stage, source=other):
                    self.coverages = copy.deepcopy(originals)
                    row = next(
                        row for row in self.coverages[stage]["records"] if row["source_id"] == other
                    )
                    row["inventory"]["unresolved"] = "changed"
                    self.assert_rejected(stage)

    def test_fixed_baseline_cannot_be_rebound_to_an_edited_historical_document(self):
        baseline = json.loads((self.root / BASELINE).read_bytes())
        baseline["unreviewed"] = True
        self.write(BASELINE, baseline)
        with self.assertRaisesRegex(ValueError, "exact historical unselected PXD baseline"):
            self.receive(0)

    def test_first_predecessor_path_cannot_select_the_old_pxd_snapshot(self):
        self.sync()
        self.reviews[0]["prior_coverage"]["path"] = DIRECTORY + "coverage-2026-12-27.json"
        with self.assertRaisesRegex(ValueError, "evidence path"):
            RECEIVERS[0](self.root, self.coverages[0]["records"], self.reviews[0])

    def test_pending_or_scientifically_admitted_manifest_is_not_received(self):
        release = "2026-12-27-mtbls9306-raw-originals"
        original = copy.deepcopy(self.first_manifest())
        for field, value in (
            ("preparation_status", "inactive_draft_awaiting_hosted_receiving"),
            ("scientific_admission", True),
            ("publication_verified", True),
        ):
            with self.subTest(field=field):
                self.manifests[release] = copy.deepcopy(original)
                self.first_manifest()[field] = value
                self.assert_rejected(0)

    def test_immutable_source_decision_cannot_be_replaced_by_rebound_bytes(self):
        name = self.reviews[0]["file_review"]["path"]
        approval = json.loads((self.root / name).read_bytes())
        approval["rights"]["cc0"] = True
        self.reviews[0]["file_review"] = self.write(name, approval)
        with self.assertRaisesRegex(ValueError, "exact public preservation review differs"):
            self.receive(0)

    def test_publication_map_preserves_the_original_group_and_notice_boundary(self):
        original = copy.deepcopy(self.release_map["groups"])
        for mutation in (
            lambda groups: groups.reverse(),
            lambda groups: groups[0].update(original_inventory_batch=4),
            lambda groups: groups[0]["notice"].update(size_bytes=1),
        ):
            with self.subTest(mutation=mutation):
                self.release_map["groups"] = copy.deepcopy(original)
                mutation(self.release_map["groups"])
                with self.assertRaisesRegex(
                    ValueError, "original group, order, notice or byte bound"
                ):
                    self.receive()

    def test_manifest_receipt_and_opaque_review_remain_exact(self):
        release = "2026-12-27-mtbls9306-raw-originals"
        original = copy.deepcopy(self.first_manifest())
        for mutation in (
            lambda row: row["review_binding"]["actual_receipt"].update(run_attempt=99),
            lambda row: row["review_binding"]["observed_screen"].update(contents_reviewed=True),
            lambda row: row.update(size_bytes=1),
            lambda row: row.update(sha256="f" * 64),
        ):
            with self.subTest(mutation=mutation):
                self.manifests[release] = copy.deepcopy(original)
                mutation(self.first_manifest()["objects"][0])
                self.assert_rejected(0)

    def test_source_notice_bytes_are_required_before_any_publication_credit(self):
        name = "research/releases/2026-12-27-mtbls9306-raw-originals/NOTICE.md"
        path = self.root / name
        path.write_bytes(path.read_bytes() + b"\n")
        self.assert_rejected(0)

    def test_duplicate_payload_paths_cannot_be_removed_from_the_source_selection(self):
        seen = set()
        selected = []
        for row in self.first_manifest()["objects"]:
            if row["kind"] == "external_source":
                if row["sha256"] in seen:
                    continue
                seen.add(row["sha256"])
            selected.append(row)
        self.first_manifest()["objects"] = selected
        self.assert_rejected(0)

    def test_additive_raw_receiving_cannot_promote_whole_source_completeness(self):
        row = next(row for row in self.coverages[2]["records"] if row["source_id"] == "MTBLS5430")
        row["state"] = "complete"
        row["inventory"].update(complete=True, expected_files=178)
        self.assert_rejected()

    def test_old_article_selection_remains_separate_and_exact(self):
        row = next(row for row in self.coverages[1]["records"] if row["source_id"] == "MTBLS9306")
        row["files"] = row["files"][1:]
        self.assert_rejected(1)


if __name__ == "__main__":
    unittest.main()
