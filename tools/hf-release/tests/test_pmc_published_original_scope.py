"""Synthetic metadata cases for the three fixed PMC public-inventory scopes."""

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/hf-release"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import envenomation_archive as archive  # noqa: E402
import pride_preservation_receiving as receiving  # noqa: E402
import test_pride_preservation_transition as pride_fixture  # noqa: E402
import test_pxd016503_recovery_transition as pxd_fixture  # noqa: E402

DIRECTORY = archive.PMC_SCOPE_DIRECTORY
SOURCES = archive.PMC_SCOPE_SOURCES
STATUS = "approved_exact_published_original_scope"


def encoded(value):
    return receiving.encoded(value)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def approve(value):
    projection = {key: item for key, item in value.items() if key != "independent_review"}
    checksum = digest(encoded(projection))
    value["independent_review"]["approved_projection_sha256"] = checksum
    root_review = value["independent_review"].get("root_adoption")
    if isinstance(root_review, dict):
        root_review["approved_projection_sha256"] = checksum


class PMCPublishedOriginalScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pxd_fixture.RecoveryArchiveTransitionTests.setUpClass()
        cls.template = json.loads((ROOT / archive.PMC_SCOPE_TEMPLATE["path"]).read_bytes())
        fixed = {
            archive.PMC_SCOPE_TEMPLATE["path"],
            cls.template["source_catalogue"]["path"],
            cls.template["scope_review"]["path"],
            cls.template["historical_source_inventory"]["binding"]["path"],
            cls.template["historical_immutable_storage"]["path"],
        }
        cls.fixed_metadata = {path: (ROOT / path).read_bytes() for path in fixed}

    def setUp(self):
        # Reuse only the existing synthetic builder and its real receiving validators.
        self.pxd = pxd_fixture.RecoveryArchiveTransitionTests()
        self.addCleanup(self.pxd.doCleanups)
        self.pxd.setUp()
        self.root = self.pxd.root
        self.copy_fixed_metadata()
        self.previous = copy.deepcopy(self.pxd.coverage)
        self.build()

    def copy_fixed_metadata(self):
        for path, raw in self.fixed_metadata.items():
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)

    def write(self, path, value):
        raw = encoded(value)
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        return {"path": path, "size_bytes": len(raw), "sha256": digest(raw)}

    def basis(self):
        return {
            "pending_template": archive.PMC_SCOPE_TEMPLATE,
            "catalogue": self.review["source_catalogue"],
            "scope_review": self.review["scope_review"],
            "historical_storage": self.storage_binding,
            "prior_coverage": self.review["prior_coverage"],
            "predecessor_receiving": self.review["predecessor_receiving"],
            "predecessor_commit": self.review["predecessor_commit"],
            "predecessor_tree": self.review["predecessor_tree"],
            "predecessor_source_bindings": self.predecessor["source_bindings"],
        }

    def build(self):
        self.review = copy.deepcopy(self.template)
        self.review["status"] = STATUS
        self.review["pending_fields"] = []
        self.review["scope_review"]["root_scope_adoption"] = True
        self.review["adoption_boundary"].update(
            record_is_inactive=False,
            current_archive_runtime_accepts_this_record=True,
        )
        self.review["prior_coverage"] = self.write(
            DIRECTORY + "synthetic-prior-coverage.json", self.previous
        )
        self.review["predecessor_commit"] = "1" * 40
        self.review["predecessor_tree"] = "2" * 40
        self.review["other_source_preservation"]["immediate_predecessor_rows"] = [
            copy.deepcopy(row)
            for row in self.previous["records"]
            if row["source_id"] not in SOURCES
        ]
        self.storage_binding = {
            key: self.review["historical_immutable_storage"][key]
            for key in ("path", "git_blob", "size_bytes", "sha256")
        }
        self.storage = json.loads((self.root / self.storage_binding["path"]).read_bytes())
        self.review["immutable_readback"] = copy.deepcopy(self.storage_binding)
        self.review["immutable_readback_requirement"]["hub_revision"] = self.storage["hub_revision"]
        archive_raw = (ROOT / "tools/hf-release/envenomation_archive.py").read_bytes()
        self.predecessor = {
            "schema_version": 1,
            "record_type": "pmc_scope_predecessor_receiving",
            "status": "received",
            "repository": "edithatogo/rare-venomics",
            "coverage": copy.deepcopy(self.review["prior_coverage"]),
            "source_revision": "1" * 40,
            "source_tree": "2" * 40,
            "coverage_git_blob": "3" * 40,
            "actual_immutable_source_received": True,
            "actual_immediate_predecessor_received": True,
            "source_bindings": {
                "catalogue": copy.deepcopy(self.review["source_catalogue"]),
                "coverage": {**self.review["prior_coverage"], "git_blob": "3" * 40},
                "archive_source": {
                    "path": "tools/hf-release/envenomation_archive.py",
                    "git_blob": "4" * 40,
                    "size_bytes": len(archive_raw),
                    "sha256": digest(archive_raw),
                },
            },
            "prepared_by": "synthetic-predecessor-preparer",
            "independent_review": {
                "reviewer": "synthetic-predecessor-reviewer",
                "status": "received",
                "actual_independent_review": True,
                "approved_projection_sha256": None,
            },
            "publication": False,
            "scientific_admission": False,
            "broader_study_inventory_complete": False,
        }
        self.review["independent_review"] = {
            "reviewer": "synthetic-scope-reviewer",
            "status": STATUS,
            "actual_independent_review": True,
            "approved_projection_sha256": None,
            "root_adoption": {
                "reviewer": "/root",
                "status": STATUS,
                "actual_root_adoption": True,
                "approved_projection_sha256": None,
                "source_ids": list(SOURCES),
                "finite_scope_explicit": True,
                "clinical_and_rights_unchanged": True,
                "broader_study_inventory_complete": False,
                "source_bindings": None,
            },
        }
        self.refresh_predecessor()
        self.coverage = copy.deepcopy(self.previous)
        declarations = {row["source_id"]: row for row in self.review["source_coverage"]}
        for row in self.coverage["records"]:
            if row["source_id"] not in SOURCES:
                continue
            old_inventory = copy.deepcopy(row["inventory"])
            declared = declarations[row["source_id"]]
            row.update(state="complete", evidence=archive.PMC_SCOPE_REVIEW_PATH)
            row["inventory"] = {
                "complete": True,
                "expected_files": 1,
                "known_registered_files": 1,
                "scope": archive.PMC_SCOPE_NAME,
                "article_version": declared["article_version"],
                "rights_scope": copy.deepcopy(old_inventory["rights_scope"]),
                "published_supplement_inventory": copy.deepcopy(
                    old_inventory["published_supplement_inventory"]
                ),
                "pending_supplement_qualification": copy.deepcopy(
                    old_inventory["pending_supplement_qualification"]
                ),
                "unresolved": (
                    "No named public original remains unaccounted for within the "
                    "reviewed article-version scope."
                ),
                "broader_study_inventory": old_inventory,
                "scope_review": copy.deepcopy(self.review["scope_review"]),
                "immutable_storage": copy.deepcopy(self.storage_binding),
                "scientific_admission": False,
            }
        self.seal()

    def refresh_predecessor(self, *, approve_review=True):
        if approve_review:
            approve(self.predecessor)
        self.review["predecessor_receiving"] = self.write(
            archive.PMC_SCOPE_PREDECESSOR_PATH, self.predecessor
        )
        self.review["independent_review"]["root_adoption"]["source_bindings"] = self.basis()

    def seal(self, *, approve_review=True):
        if approve_review:
            approve(self.review)
        binding = self.write(archive.PMC_SCOPE_REVIEW_PATH, self.review)
        for row in self.coverage["records"]:
            if row["source_id"] in SOURCES:
                row["evidence_sha256"] = binding["sha256"]
        self.coverage["evidence_files"] = [
            *self.previous["evidence_files"],
            {"path": archive.PMC_SCOPE_REVIEW_PATH, "sha256": binding["sha256"]},
        ]
        self.coverage["pmc_published_original_scope"] = binding
        return binding

    def call(self):
        return archive.pmc_published_original_scope_transition(
            self.root, self.coverage, self.review
        )

    def read(self):
        return archive.read_coverage(
            self.root,
            (self.root / archive.CATALOGUE_PATH).read_bytes(),
            encoded(self.coverage),
        )

    def use_raw_predecessor(self):
        binding = copy.deepcopy(self.pxd.review["prior_coverage"])
        self.previous = json.loads((self.root / binding["path"]).read_bytes())
        self.build()
        self.review["prior_coverage"] = binding
        self.predecessor["coverage"] = copy.deepcopy(binding)
        self.predecessor["source_bindings"]["coverage"] = {**binding, "git_blob": "3" * 40}
        self.refresh_predecessor()
        self.seal()
        return binding

    def later_pride(self):
        pride_fixture.PridePreservationTransitionTests.setUpClass()
        fixture = pride_fixture.PridePreservationTransitionTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.root = fixture.root
        self.copy_fixed_metadata()
        self.previous = copy.deepcopy(fixture.pxd.coverage)
        self.build()
        pmc_coverage = copy.deepcopy(self.coverage)
        fixture.previous = pmc_coverage
        fixture.build("PXD021060")
        return fixture, pmc_coverage

    def test_three_public_inventories_complete_with_broader_history_unchanged(self):
        # The received storage receipt must retain the original representation identity.
        self.assertEqual(
            self.storage["scope_review_sha256"],
            self.review["scope_review"]["historical_representation"]["sha256"],
        )
        self.assertNotEqual(
            self.storage["scope_review_sha256"], self.review["scope_review"]["sha256"]
        )
        result, paths = self.call()
        self.assertEqual(result["source_ids"], list(SOURCES))
        self.assertEqual(result["complete_published_original_sources"], 3)
        self.assertEqual(result["published_original_count"], 3)
        self.assertEqual(result["published_original_bytes"], 2_140_310)
        self.assertEqual(result["archive_selected"], 268)
        self.assertEqual(result["selected_added"], 0)
        for key in (
            "broader_study_inventory_complete",
            "publication",
            "scientific_admission",
            "whole_archive_complete",
        ):
            self.assertIs(result[key], False)
        old = {row["source_id"]: row for row in self.previous["records"]}
        for row in self.coverage["records"]:
            before = old[row["source_id"]]
            self.assertEqual(row["files"], before["files"])
            if row["source_id"] not in SOURCES:
                self.assertEqual(row, before)
                continue
            self.assertEqual(row["inventory"]["expected_files"], 1)
            self.assertEqual(row["inventory"]["scope"], archive.PMC_SCOPE_NAME)
            self.assertEqual(row["inventory"]["broader_study_inventory"], before["inventory"])
            self.assertIsNone(before["inventory"]["expected_files"])
            self.assertIs(before["inventory"]["complete"], False)
        self.assertIn(self.storage_binding["path"], paths)

    def test_read_coverage_receives_exact_scope_and_full_prior_evidence(self):
        rows, paths = self.read()
        self.assertEqual(rows, self.coverage["records"])
        for path in (
            archive.PMC_SCOPE_TEMPLATE["path"],
            archive.PMC_SCOPE_REVIEW_PATH,
            archive.PMC_SCOPE_PREDECESSOR_PATH,
            self.storage_binding["path"],
            archive.PXD016503_RECOVERY_REVIEW_PATH,
        ):
            self.assertIn(path, paths)
        self.assertEqual(
            sum(len(row["files"]) for row in rows),
            sum(len(row["files"]) for row in self.previous["records"]),
        )

    def test_legacy_raw_predecessor_keeps_its_unknown_counts(self):
        legacy = pxd_fixture.RecoveryArchiveTransitionTests.template["prior_coverage"]["path"]
        rows, _ = archive.read_coverage(
            ROOT,
            (ROOT / archive.CATALOGUE_PATH).read_bytes(),
            (ROOT / legacy).read_bytes(),
        )
        for row in rows:
            if row["source_id"] in SOURCES:
                self.assertEqual(row["state"], "pending")
                self.assertIs(row["inventory"]["complete"], False)
                self.assertIsNone(row["inventory"]["expected_files"])

    def test_scope_adoption_accepts_the_exact_received_raw_predecessor(self):
        binding = self.use_raw_predecessor()
        result, paths = self.call()
        rows, _ = self.read()
        current = {row["source_id"]: row for row in rows}
        self.assertEqual(result["archive_selected"], 255)
        self.assertEqual(result["selected_added"], 0)
        self.assertEqual(result["complete_published_original_sources"], 3)
        self.assertIn(binding["path"], paths)
        self.assertEqual(sum(len(row["files"]) for row in rows), 255)
        self.assertEqual(current["PXD016503"]["state"], "pending")
        self.assertEqual(current["PXD016503"]["files"], [])
        for row in self.previous["records"]:
            if row["source_id"] not in SOURCES:
                self.assertEqual(current[row["source_id"]], row)
            else:
                self.assertEqual(current[row["source_id"]]["inventory"]["expected_files"], 1)
                self.assertEqual(
                    current[row["source_id"]]["inventory"]["broader_study_inventory"],
                    row["inventory"],
                )
        self.assertFalse(result["whole_archive_complete"])
        self.assertFalse(result["publication"])
        self.assertFalse(result["scientific_admission"])

    def test_raw_predecessor_requires_the_exact_path_size_and_bytes(self):
        binding = self.use_raw_predecessor()
        raw = (self.root / binding["path"]).read_bytes()
        for change in ("relocated", "reserialized"):
            with self.subTest(change=change):
                candidate = copy.deepcopy(binding)
                if change == "relocated":
                    candidate["path"] = DIRECTORY + "unapproved-prior-coverage.json"
                    candidate_raw = raw
                else:
                    candidate_raw = raw + b" "
                (self.root / candidate["path"]).write_bytes(candidate_raw)
                candidate.update(size_bytes=len(candidate_raw), sha256=digest(candidate_raw))
                self.review["prior_coverage"] = candidate
                self.predecessor["coverage"] = copy.deepcopy(candidate)
                self.predecessor["source_bindings"]["coverage"] = {
                    **candidate,
                    "git_blob": "3" * 40,
                }
                self.refresh_predecessor()
                self.seal()
                with self.assertRaisesRegex(ValueError, "pmc_scope_received_predecessor"):
                    self.call()

    def test_raw_predecessor_still_requires_actual_receiving_and_root_adoption(self):
        self.use_raw_predecessor()
        self.predecessor["actual_immediate_predecessor_received"] = False
        self.refresh_predecessor()
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_actual_predecessor"):
            self.call()
        self.predecessor["actual_immediate_predecessor_received"] = True
        self.refresh_predecessor()
        self.review["independent_review"]["root_adoption"]["actual_root_adoption"] = False
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_root_adoption"):
            self.call()

    def test_later_fixed_pxd_recovery_still_needs_its_predecessor_rebinding(self):
        self.use_raw_predecessor()
        scoped = {row["source_id"]: row for row in self.coverage["records"]}
        self.pxd.coverage["records"] = [
            copy.deepcopy(scoped[row["source_id"]]) if row["source_id"] in SOURCES else row
            for row in self.pxd.coverage["records"]
        ]
        with self.assertRaisesRegex(ValueError, "pxd_recovery_predecessor"):
            self.pxd.call()

    def test_pending_and_flag_only_promotion_cannot_supply_receiving(self):
        for promoted in (False, True):
            with self.subTest(promoted=promoted):
                value = copy.deepcopy(self.template)
                if promoted:
                    value["status"] = STATUS
                    value["scope_review"]["root_scope_adoption"] = True
                with self.assertRaisesRegex(ValueError, "pmc_scope_not_adopted"):
                    archive.pmc_published_original_scope_transition(self.root, self.coverage, value)

    def test_scope_versions_identities_counts_rights_and_metadata_are_frozen(self):
        saved = copy.deepcopy(self.review)
        changes = (
            ("article_version", "PMC6563188.2"),
            ("source_id", "PMC9503785"),
            ("inventory_scope", "whole_source_raw_processed_and_supplements"),
            ("expected_files", 2),
            ("inventory_complete", False),
        )
        for key, value in changes:
            with self.subTest(key=key):
                self.review = copy.deepcopy(saved)
                self.review["source_coverage"][0][key] = value
                self.seal()
                with self.assertRaisesRegex(ValueError, "pmc_scope_frozen_proposal"):
                    self.call()
        self.review = copy.deepcopy(saved)
        self.review["source_coverage"][0]["article_metadata"]["sha256"] = "0" * 64
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_frozen_proposal"):
            self.call()
        self.review = copy.deepcopy(saved)
        self.review["clinical_and_rights_preservation"]["fields"][0]["analysis_admitted"] = True
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_frozen_proposal"):
            self.call()

    def test_fixed_source_documents_require_their_exact_bytes(self):
        paths = (
            archive.PMC_SCOPE_TEMPLATE["path"],
            self.review["scope_review"]["path"],
            self.review["historical_source_inventory"]["binding"]["path"],
            archive.CATALOGUE_PATH,
            self.storage_binding["path"],
        )
        for path in paths:
            with self.subTest(path=path):
                target = self.root / path
                original = target.read_bytes()
                target.write_bytes(original + b" ")
                try:
                    with self.assertRaises(ValueError):
                        self.call()
                finally:
                    target.write_bytes(original)

    def test_actual_predecessor_requires_both_receiving_flags(self):
        for key in ("actual_immutable_source_received", "actual_immediate_predecessor_received"):
            with self.subTest(key=key):
                self.predecessor[key] = False
                self.refresh_predecessor()
                self.seal()
                with self.assertRaisesRegex(ValueError, "pmc_scope_actual_predecessor"):
                    self.call()
                self.predecessor[key] = True

    def test_predecessor_commit_tree_and_source_binding_cannot_be_substituted(self):
        saved = copy.deepcopy(self.predecessor)
        for key in ("source_revision", "source_tree"):
            with self.subTest(key=key):
                self.predecessor = copy.deepcopy(saved)
                self.predecessor[key] = "f" * 40
                self.refresh_predecessor()
                self.seal()
                with self.assertRaisesRegex(ValueError, "pmc_scope_actual_predecessor"):
                    self.call()
        self.predecessor = copy.deepcopy(saved)
        self.predecessor["source_bindings"]["archive_source"]["path"] = "scripts/unreviewed.py"
        self.refresh_predecessor()
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_predecessor_source_bindings"):
            self.call()

    def test_root_adoption_must_explicitly_bind_scope_and_rights(self):
        original = copy.deepcopy(self.review["independent_review"]["root_adoption"])
        for key, value in (
            ("actual_root_adoption", False),
            ("finite_scope_explicit", False),
            ("clinical_and_rights_unchanged", False),
            ("reviewer", "synthetic-other-writer"),
            ("source_ids", list(SOURCES)[:-1]),
        ):
            with self.subTest(key=key):
                self.review["independent_review"]["root_adoption"] = copy.deepcopy(original)
                self.review["independent_review"]["root_adoption"][key] = value
                self.seal()
                with self.assertRaisesRegex(ValueError, "pmc_scope_root_adoption"):
                    self.call()

    def test_root_adoption_cannot_rebind_the_reviewed_source_map(self):
        self.review["independent_review"]["root_adoption"]["source_bindings"]["catalogue"] = {}
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_root_adoption"):
            self.call()

    def test_independent_review_cannot_be_self_approval_or_stale_projection(self):
        for reviewer in (self.review["preparation_review"]["author"], "/root"):
            with self.subTest(reviewer=reviewer):
                self.review["independent_review"]["reviewer"] = reviewer
                self.seal()
                with self.assertRaises(ValueError):
                    self.call()
        self.review["independent_review"]["reviewer"] = "synthetic-scope-reviewer"
        self.seal()
        self.review["independent_review"]["approved_projection_sha256"] = "0" * 64
        self.seal(approve_review=False)
        with self.assertRaisesRegex(ValueError, "pmc_scope_independent_review"):
            self.call()

    def test_predecessor_review_requires_a_distinct_exact_projection(self):
        self.predecessor["independent_review"]["reviewer"] = self.predecessor["prepared_by"]
        self.refresh_predecessor()
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_independent_review"):
            self.call()
        self.predecessor["independent_review"]["reviewer"] = "synthetic-predecessor-reviewer"
        self.refresh_predecessor()
        self.predecessor["source_tree"] = "f" * 40
        self.refresh_predecessor(approve_review=False)
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_independent_review"):
            self.call()

    def test_current_representation_cannot_rebind_changed_public_identifiers(self):
        scope_binding = self.review["scope_review"]
        target = self.root / scope_binding["path"]
        raw = target.read_bytes().replace(b"S-EPMC6563188", b"S-EPMC6563189")
        self.assertNotEqual(raw, target.read_bytes())
        target.write_bytes(raw)
        scope_binding.update(size_bytes=len(raw), sha256=digest(raw), git_blob="f" * 40)
        template = copy.deepcopy(self.template)
        template["scope_review"].update(size_bytes=len(raw), sha256=digest(raw), git_blob="f" * 40)
        template_binding = self.write(archive.PMC_SCOPE_TEMPLATE["path"], template)
        # Rebind only synthetic inputs; real identity, predecessor and storage guards remain.
        with mock.patch.dict(archive.PMC_SCOPE_TEMPLATE, template_binding):
            self.refresh_predecessor()
            self.seal()
            with self.assertRaisesRegex(ValueError, "pmc_scope_representation"):
                self.call()

    def test_existing_immutable_readback_cannot_be_replaced_by_metadata_or_another_revision(self):
        original = copy.deepcopy(self.review["immutable_readback"])
        self.review["immutable_readback"]["sha256"] = "0" * 64
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_readback_binding"):
            self.call()
        self.review["immutable_readback"] = original
        self.review["immutable_readback_requirement"]["hub_revision"] = "f" * 40
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_historical_immutable_readback"):
            self.call()

    def test_each_of_the_fifteen_other_rows_remains_exact(self):
        saved = copy.deepcopy(self.coverage)
        for index, row in enumerate(saved["records"]):
            if row["source_id"] in SOURCES:
                continue
            with self.subTest(source_id=row["source_id"]):
                self.coverage = copy.deepcopy(saved)
                self.coverage["records"][index]["inventory"]["unresolved"] = "changed"
                with self.assertRaisesRegex(ValueError, "pmc_scope_other_sources"):
                    self.call()

    def test_broader_study_unknowns_cannot_be_promoted_or_deleted(self):
        for change in ("promote", "delete"):
            with self.subTest(change=change):
                self.build()
                row = next(r for r in self.coverage["records"] if r["source_id"] == SOURCES[0])
                if change == "promote":
                    row["inventory"]["broader_study_inventory"]["complete"] = True
                    row["inventory"]["broader_study_inventory"]["expected_files"] = 1
                else:
                    del row["inventory"]["broader_study_inventory"]
                with self.assertRaisesRegex(ValueError, "pmc_scope_exact_successor"):
                    self.call()

    def test_original_selection_and_rights_cannot_change(self):
        for change in ("file", "rights", "scope"):
            with self.subTest(change=change):
                self.build()
                row = next(r for r in self.coverage["records"] if r["source_id"] == SOURCES[0])
                if change == "file":
                    row["files"][0]["sha256"] = "0" * 64
                elif change == "rights":
                    row["inventory"]["rights_scope"] = {"redistribution": "unreviewed"}
                else:
                    row["inventory"]["scope"] = "all_unpublished_study_outputs"
                with self.assertRaisesRegex(ValueError, "pmc_scope_exact_successor"):
                    self.call()

    def test_missing_duplicate_or_unrecognised_sources_cannot_enter_coverage(self):
        original = copy.deepcopy(self.coverage)
        changes = (
            original["records"][:-1],
            [*original["records"], copy.deepcopy(original["records"][0])],
            [{**original["records"][0], "source_id": "PMC0000000"}, *original["records"][1:]],
        )
        for records in changes:
            with self.subTest(count=len(records)):
                self.coverage = copy.deepcopy(original)
                self.coverage["records"] = records
                with self.assertRaises(ValueError):
                    self.call()

    def test_transition_marker_is_required_and_fixed(self):
        saved = copy.deepcopy(self.coverage)
        del self.coverage["pmc_published_original_scope"]
        with self.assertRaisesRegex(ValueError, "PMC scope selection lacks"):
            self.read()
        self.coverage = copy.deepcopy(saved)
        self.coverage["pmc_published_original_scope"]["path"] = DIRECTORY + "other.json"
        with self.assertRaisesRegex(ValueError, "PMC scope transition lacks its fixed review"):
            self.read()

    def test_prior_evidence_cannot_be_dropped_reordered_or_rebound(self):
        saved = copy.deepcopy(self.coverage)
        for change in ("drop", "reverse", "digest"):
            with self.subTest(change=change):
                self.coverage = copy.deepcopy(saved)
                if change == "drop":
                    self.coverage["evidence_files"].pop(0)
                elif change == "reverse":
                    self.coverage["evidence_files"][:-1] = list(
                        reversed(self.coverage["evidence_files"][:-1])
                    )
                else:
                    self.coverage["evidence_files"][0]["sha256"] = "0" * 64
                with self.assertRaises(ValueError):
                    self.read()

    def test_same_scope_cannot_be_applied_twice_or_recurse_into_itself(self):
        self.review["prior_coverage"] = self.write(
            DIRECTORY + "synthetic-already-adopted.json", self.coverage
        )
        self.predecessor["coverage"] = copy.deepcopy(self.review["prior_coverage"])
        self.predecessor["source_bindings"]["coverage"] = {
            **self.review["prior_coverage"],
            "git_blob": self.predecessor["coverage_git_blob"],
        }
        self.refresh_predecessor()
        self.seal()
        with self.assertRaisesRegex(ValueError, "pmc_scope_duplicate_transition"):
            self.call()

    def test_later_pride_transition_recursively_preserves_the_pmc_ancestor(self):
        fixture, before = self.later_pride()
        result, _ = fixture.call()
        self.assertEqual(result["historical_selected"], 268)
        self.assertEqual(result["archive_selected"], 302)
        rows, paths = fixture.read()
        old = {row["source_id"]: row for row in before["records"]}
        for row in rows:
            if row["source_id"] in SOURCES:
                self.assertEqual(row, old[row["source_id"]])
                self.assertEqual(row["inventory"]["expected_files"], 1)
        self.assertIn(archive.PMC_SCOPE_REVIEW_PATH, paths)
        self.assertIn(self.storage_binding["path"], paths)

    def test_stale_pmc_marker_cannot_override_a_newer_pride_transition(self):
        fixture, _ = self.later_pride()
        fixture.read()
        entry = next(
            row
            for row in fixture.coverage["evidence_files"]
            if row["path"] == archive.PMC_SCOPE_REVIEW_PATH
        )
        fixture.coverage["evidence_files"] = [
            row
            for row in fixture.coverage["evidence_files"]
            if row["path"] != archive.PMC_SCOPE_REVIEW_PATH
        ] + [entry]
        with self.assertRaisesRegex(ValueError, "pmc_scope_other_sources"):
            fixture.read()

    def test_retained_pmc_ancestor_cannot_bypass_missing_later_receiving(self):
        fixture, _ = self.later_pride()
        del fixture.coverage["pride_preservation_transition"]
        with self.assertRaisesRegex(ValueError, "PMC scope ancestor lacks"):
            fixture.read()

    def test_immutable_reconcile_keeps_independent_success_and_global_incompleteness(self):
        self.read()
        rows = self.coverage["records"]
        releases = sorted({item["release_id"] for row in rows for item in row["files"]})
        plan = {"release_ids": releases, "sources": rows}
        revision = self.storage["hub_revision"]
        receipts = {}
        for row in rows:
            if row["source_id"] not in SOURCES:
                continue
            for obj in row["files"]:
                receipt = receipts.setdefault(
                    obj["release_id"],
                    {
                        "release_id": obj["release_id"],
                        "status": "remote_verified",
                        "hub_revision": revision,
                        "remote_objects": [],
                    },
                )
                receipt["remote_objects"].append(
                    {
                        "path_in_repo": obj["path_in_repo"],
                        "status": "verified",
                        "size_bytes": obj["size_bytes"],
                        "observed_hash": obj["sha256"],
                    }
                )
        result = archive.reconcile(plan, list(receipts.values()), revision)
        statuses = {row["source_id"]: row["status"] for row in result["sources"]}
        self.assertTrue(all(statuses[source_id] == "fully_archived" for source_id in SOURCES))
        self.assertIs(result["complete"], False)
        self.assertIs(result["scientific_admission"], False)
        first = next(row for row in rows if row["source_id"] == SOURCES[0])["files"][0]
        receipts[first["release_id"]]["remote_objects"] = [
            row
            for row in receipts[first["release_id"]]["remote_objects"]
            if row["path_in_repo"] != first["path_in_repo"]
        ]
        partial = archive.reconcile(plan, list(receipts.values()), revision)
        statuses = {row["source_id"]: row["status"] for row in partial["sources"]}
        self.assertEqual(statuses[SOURCES[0]], "transfer_failed")
        self.assertEqual(statuses[SOURCES[1]], "fully_archived")
        self.assertEqual(statuses[SOURCES[2]], "fully_archived")

    def test_scope_adoption_adds_no_publication_or_scientific_permission(self):
        saved = copy.deepcopy(self.review)
        for key in ("publication", "scientific_admission", "broader_study_inventory_complete"):
            with self.subTest(key=key):
                self.review = copy.deepcopy(saved)
                self.review[key] = True
                self.seal()
                with self.assertRaisesRegex(ValueError, "pmc_scope_not_adopted"):
                    self.call()


if __name__ == "__main__":
    unittest.main()
