"""Synthetic metadata cases for the finite PRIDE archive receiving caller."""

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
import pride_preservation_receiving as receiver  # noqa: E402
import publisher as pub  # noqa: E402
import test_pride_preservation_receiving as receiving_fixture  # noqa: E402
import test_pxd016503_recovery_transition as pxd_fixture  # noqa: E402

DIRECTORY = archive.PRIDE_PRESERVATION_DIRECTORY
CENSUS = "research/qualification/pride-remaining-source-census-2026-12-27/census.json"


def encoded(value):
    return receiver.encoded(value)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def base_review(source_id, kind):
    return {
        "schema_version": 1,
        "record_type": kind,
        "source_id": source_id,
        "status": "approved_exact_public_preservation",
        "prepared_by": "synthetic-preparer",
        "independent_review": {
            "reviewer": "synthetic-independent-reviewer",
            "status": "approved_exact_public_preservation",
            "actual_independent_review": True,
            "approved_projection_sha256": None,
        },
        "contents_reviewed": False,
        "publication": False,
        "scientific_admission": False,
        "full_source_backup_complete": False,
    }


def approve(value):
    projection = {key: item for key, item in value.items() if key != "independent_review"}
    value["independent_review"]["approved_projection_sha256"] = digest(encoded(projection))


class PridePreservationTransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pxd_fixture.RecoveryArchiveTransitionTests.setUpClass()
        cls.templates = json.loads((ROOT / archive.PRIDE_MANIFEST_TEMPLATES["path"]).read_bytes())
        cls.census = json.loads((ROOT / CENSUS).read_bytes())
        cls.pending = json.loads(
            (ROOT / DIRECTORY / "archive-transition-template.json").read_bytes()
        )

    def setUp(self):
        # Use both approved builders and their real validators; execute no child test methods.
        self.pxd = pxd_fixture.RecoveryArchiveTransitionTests()
        self.addCleanup(self.pxd.doCleanups)
        self.pxd.setUp()
        self.root = self.pxd.root
        self.receiving = receiving_fixture.TestPridePreservationReceiving()
        self.addCleanup(self.receiving.doCleanups)
        self.receiving.setUp()
        fixed = [
            receiver.CONTRACT_PATH,
            self.receiving.contract["input"]["path"],
            *(row["qualification_contract"]["path"] for row in self.receiving.contract["sources"]),
            archive.PRIDE_MANIFEST_TEMPLATES["path"],
        ]
        for path in fixed:
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / path).read_bytes())
        self.receiving.root = self.root
        self.previous = copy.deepcopy(self.pxd.coverage)
        self.allowed_urls = []
        self.build("PXD021060")

    def write(self, path, value):
        raw = encoded(value)
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        return {"path": path, "size_bytes": len(raw), "sha256": digest(raw)}

    def write_review(self, suffix, value):
        approve(value)
        return self.write(DIRECTORY + self.source_id.lower() + "-" + suffix + ".json", value)

    def build(self, source_id):
        self.source_id = source_id
        prefix = DIRECTORY + source_id.lower() + "-synthetic-"
        self.receiving.write = lambda name, value: self.write(prefix + name + ".json", value)
        self.receiving.build(source_id)
        self.proof, _ = self.receiving.receive()
        self.data = self.receiving.data
        self.review = copy.deepcopy(
            next(
                item["transition"]
                for item in self.pending["sources"]
                if item["source_id"] == source_id
            )
        )
        self.review.update(base_review(source_id, "pride_selected_preservation_transition"))
        self.review_path = DIRECTORY + source_id.lower() + "-archive-transition-review.json"
        self.review["prior_coverage"] = self.write(
            DIRECTORY + source_id.lower() + "-synthetic-prior-coverage.json", self.previous
        )
        self.predecessor = {
            **base_review(source_id, "pride_archive_predecessor_receiving"),
            "repository": "edithatogo/rare-venomics",
            "coverage": self.review["prior_coverage"],
            "source_revision": "1" * 40,
            "source_tree": "2" * 40,
            "coverage_git_blob": "3" * 40,
            "actual_immutable_source_received": True,
            "actual_immediate_predecessor_received": True,
        }
        publisher_raw = (ROOT / "tools/hf-release/publisher.py").read_bytes()
        self.publisher = {
            "path": "tools/hf-release/publisher.py",
            "git_blob": "6" * 40,
            "size_bytes": len(publisher_raw),
            "sha256": digest(publisher_raw),
        }
        self.publisher_review = {
            **base_review(source_id, "pride_archive_publisher_source_review"),
            "repository": "edithatogo/rare-venomics",
            "source_binding": self.publisher,
            "source_revision": "4" * 40,
            "source_tree": "5" * 40,
            "actual_immutable_source_received": True,
            "exact_locator_and_manifest_boundary_reviewed": True,
        }
        self.locators = {
            **base_review(source_id, "pride_selected_locator_review"),
            "objects": [],
        }
        census = next(item for item in self.census["records"] if item["source_id"] == source_id)
        names = {
            digest(item["filename"].encode()): item["filename"]
            for item in census["publicly_listed_subset"]["objects"]
        }
        self.urls = []
        for obj in self.data["objects"]:
            opaque = obj["opaque_object_id"]
            url = self.data["provider_base_url"] + names[obj["name_sha256"]]
            self.urls.append(url)
            self.allowed_urls.append(url)
            self.locators["objects"].append(
                {
                    "opaque_object_id": opaque,
                    "name_sha256": obj["name_sha256"],
                    "source_url": url,
                    "cache_path": f"pride/{source_id}/{opaque}",
                    "local_path": f"pride/{source_id}/{opaque}",
                    "path_in_repo": f"bronze/pride/{source_id}/{opaque}",
                    "source_url_reviewed": True,
                    "destination_reviewed": True,
                    "public_label_reviewed": True,
                }
            )
        self.decision = {
            **base_review(source_id, "pride_selected_file_preservation_review"),
            "rights_and_disclosure_reviewed": True,
            "public_copy_approved": True,
            "rights_review_binding": self.data["rights"],
            "held_checksum_declarations": self.proof["held_checksum_declarations"],
            "retained_holds": self.proof["retained_holds"],
            "redistribution_basis": "Synthetic reviewed project CC0 preservation decision.",
            "groups": [],
            "objects": [],
        }
        self.manifests = copy.deepcopy(
            [item for item in self.templates["releases"] if item["source_id"] == source_id]
        )
        measured = {item["opaque_object_id"]: item for item in self.proof["objects"]}
        self.selected = {}
        decisions = {}
        for manifest, group in zip(self.manifests, self.data["groups"], strict=True):
            release_id = manifest["release_id"]
            notice_path = f"research/releases/{release_id}/NOTICE.md"
            notice_raw = f"# Synthetic notice\n\n{source_id} {group['group_id']}.\n".encode()
            target = self.root / notice_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(notice_raw)
            self.decision["groups"].append(
                {
                    "group_id": group["group_id"],
                    "release_id": release_id,
                    "manifest_path": f"research/releases/{release_id}/manifest.json",
                    "public_copy_approved": True,
                    "notice_reviewed": True,
                    "original_count": group["selected_count"],
                    "original_bytes": group["selected_bytes"],
                    "notice": {
                        "path": notice_path,
                        "size_bytes": len(notice_raw),
                        "sha256": digest(notice_raw),
                        "redistribution_basis": "Synthetic author-owned notice.",
                    },
                }
            )
            manifest.update(
                preparation_status="source_qualified_awaiting_publication",
                locator_and_destination_review_approved=True,
            )
            for obj in manifest["objects"][:-1]:
                opaque = obj["review_binding"]["opaque_object_id"]
                observed = measured[opaque]
                locator = next(
                    item for item in self.locators["objects"] if item["opaque_object_id"] == opaque
                )
                obj.update(
                    source_url=locator["source_url"],
                    size_bytes=observed["size_bytes"],
                    sha256=observed["sha256"],
                    redistribution_basis=self.decision["redistribution_basis"],
                )
                self.selected[opaque] = archive.file_reference({**obj, "release_id": release_id})
                decisions[opaque] = {
                    "opaque_object_id": opaque,
                    "name_sha256": observed["name_sha256"],
                    "source_identity_sha256": observed["source_identity_sha256"],
                    "role": observed["role"],
                    "source_file_category": observed["source_file_category"],
                    "group_id": group["group_id"],
                    "release_id": release_id,
                    "path_in_repo": obj["path_in_repo"],
                    "size_bytes": observed["size_bytes"],
                    "sha256": observed["sha256"],
                    "provider_checksum_algorithm": "MD5",
                    "computed_md5": observed["computed_md5"],
                    "contents_reviewed": False,
                    "public_copy_approved": True,
                }
            notice = self.decision["groups"][-1]["notice"]
            manifest["objects"][-1].update(
                source_path=notice_path,
                size_bytes=notice["size_bytes"],
                sha256=notice["sha256"],
                redistribution_basis=notice["redistribution_basis"],
            )
        self.decision["objects"] = [
            decisions[item["opaque_object_id"]] for item in self.data["objects"]
        ]
        self.coverage = copy.deepcopy(self.previous)
        self.row = next(item for item in self.coverage["records"] if item["source_id"] == source_id)
        self.row["files"] += [
            self.selected[item["opaque_object_id"]] for item in self.data["objects"]
        ]
        self.row["inventory"]["known_registered_files"] += self.data["selected_count"]
        self.row["evidence"] = self.review_path
        self.review["source_coverage"] = [
            {
                "source_id": source_id,
                "state": self.row["state"],
                "full_source_inventory_complete": False,
                "source_file_count": None,
                "known_registered_originals": self.row["inventory"]["known_registered_files"],
                "selected_files": copy.deepcopy(self.row["files"]),
                "rights_scope": self.row["inventory"]["rights_scope"],
                "unresolved": self.row["inventory"]["unresolved"],
            }
        ]
        inventory = self.row["inventory"]
        supplement = inventory["published_supplement_inventory"]
        self.review["published_supplement_inventories"] = [supplement] if supplement else []
        self.review["reviewed_pending_supplements"] = inventory["pending_supplement_qualification"]
        self.refresh()

    def refresh(self):
        self.review["source_admission"] = self.receiving.admission_binding
        self.review["byte_receiving"] = self.receiving.receiving_binding
        self.review["approved_publisher_source"] = self.publisher
        self.review["predecessor_receipt"] = self.write_review("predecessor", self.predecessor)
        self.review["publisher_source_receipt"] = self.write_review(
            "publisher-source", self.publisher_review
        )
        common = {
            "source_admission": self.receiving.admission_binding,
            "byte_receiving": self.receiving.receiving_binding,
            "qualification_contract": self.proof["qualification_contract"],
            "received_identity_sha256": digest(encoded(self.proof)),
            "approved_publisher_source": self.publisher,
        }
        self.locators.update(common)
        self.review["reviewed_locator_map"] = self.write_review("locators", self.locators)
        self.decision.update(common)
        self.decision["reviewed_locator_map"] = self.review["reviewed_locator_map"]
        self.review["file_release_review"] = self.write_review("file-review", self.decision)
        self.review["group_manifests"] = []
        for manifest in self.manifests:
            for obj in manifest["objects"][:-1]:
                obj["review_binding"].update(
                    actual_byte_receiving=self.review["byte_receiving"],
                    file_release_review=self.review["file_release_review"],
                    reviewed_locator_map=self.review["reviewed_locator_map"],
                )
            binding = self.write(
                f"research/releases/{manifest['release_id']}/manifest.json", manifest
            )
            self.review["group_manifests"].append(
                {"group_id": manifest["original_group_id"], "binding": binding}
            )
        self.seal_transition()

    def seal_transition(self):
        approve(self.review)
        binding = self.write(self.review_path, self.review)
        self.row["evidence_sha256"] = binding["sha256"]
        self.coverage["evidence_files"] = [
            *self.previous["evidence_files"],
            {"path": self.review_path, "sha256": binding["sha256"]},
        ]
        self.coverage["pride_preservation_transition"] = binding

    def call(self):
        # Simulate only future literal registration; every receiving validator remains real.
        with mock.patch.object(
            pub, "REVIEWED_DATA_SOURCES", (*pub.REVIEWED_DATA_SOURCES, *self.allowed_urls)
        ):
            return archive.pride_preservation_transition(self.root, self.coverage, self.review)

    def read(self):
        with mock.patch.object(
            pub, "REVIEWED_DATA_SOURCES", (*pub.REVIEWED_DATA_SOURCES, *self.allowed_urls)
        ):
            return archive.read_coverage(
                self.root, (self.root / archive.CATALOGUE_PATH).read_bytes(), encoded(self.coverage)
            )

    def test_complete_matrix_subset_preserves_the_real_recovery_predecessor(self):
        result, paths = self.call()
        self.assertEqual(result["historical_selected"], 268)
        self.assertEqual(result["selected_added"], 34)
        self.assertEqual(result["archive_selected"], 302)
        self.assertEqual(result["selected_bytes"], 25_685_635_044)
        self.assertEqual(len(result["groups"]), 8)
        self.assertTrue(
            all(item["release_bytes"] <= archive.BATCH_LIMIT for item in result["groups"])
        )
        for key in (
            "inventory_complete",
            "publication",
            "scientific_admission",
            "full_source_backup_complete",
            "whole_archive_complete",
        ):
            self.assertIs(result[key], False)
        rows, read_paths = self.read()
        self.assertEqual(rows, self.coverage["records"])
        self.assertTrue(set(paths) <= set(read_paths))
        old = {item["source_id"]: item for item in self.previous["records"]}
        for row in rows:
            if row["source_id"] != self.source_id:
                self.assertEqual(row, old[row["source_id"]])
        self.assertEqual(len(old["PXD016503"]["files"]), 13)

    def test_serial_source_receiving_preserves_the_immediate_selected_predecessor(self):
        self.call()
        first = copy.deepcopy(self.coverage)
        self.previous = first
        self.build("PXD056368")
        result, _ = self.call()
        self.assertEqual(result["historical_selected"], 302)
        self.assertEqual(result["selected_added"], 35)
        self.assertEqual(result["archive_selected"], 337)
        old = {item["source_id"]: item for item in first["records"]}
        rows, _ = self.read()
        for row in rows:
            if row["source_id"] != "PXD056368":
                self.assertEqual(row, old[row["source_id"]])
        self.assertEqual(len(result["held_checksum_declarations"]), 1)
        self.assertEqual(result["retained_holds"]["linked_modality"]["source_id"], "MTBLS11304")

    def test_listed_sources_keep_unlocated_and_taxonomy_holds(self):
        for source_id in ("PXD066016", "PXD073641"):
            with self.subTest(source_id=source_id):
                self.build(source_id)
                result, _ = self.call()
                self.assertEqual(
                    result["held_checksum_declarations"], self.data["held_checksum_declarations"]
                )
                self.assertEqual(result["retained_holds"], self.data["retained_holds"])
                self.assertFalse(result["inventory_complete"])
                self.assertIsNone(self.row["inventory"]["expected_files"])

    def test_all_five_frozen_group_templates_keep_exact_membership_and_notice_headroom(self):
        total, group_count = 0, 0
        for spec in self.receiving.contract["sources"]:
            data = json.loads((ROOT / spec["qualification_contract"]["path"]).read_bytes())
            templates = [
                row for row in self.templates["releases"] if row["source_id"] == spec["source_id"]
            ]
            self.assertEqual(len(templates), spec["group_count"])
            for group, template in zip(data["groups"], templates, strict=True):
                self.assertEqual(
                    [obj["review_binding"]["opaque_object_id"] for obj in template["objects"][:-1]],
                    group["opaque_object_ids"],
                )
                self.assertLessEqual(group["selected_bytes"] + 65536, archive.BATCH_LIMIT)
            total += data["selected_count"]
            group_count += len(templates)
        self.assertEqual((total, group_count), (172, 25))

    def test_pending_templates_cannot_supply_approval(self):
        for item in self.pending["sources"]:
            with self.subTest(source_id=item["source_id"]), self.assertRaises(ValueError):
                archive.pride_preservation_transition(self.root, self.coverage, item["transition"])

    def test_missing_actual_object_job_cannot_be_replaced_by_file_review(self):
        self.receiving.receiving["jobs"].pop()
        self.receiving.receipts.pop()
        self.receiving.hosted.pop()
        self.receiving.seal()
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_job_closure"):
            self.call()

    def test_missing_or_reordered_group_manifest_is_rejected(self):
        saved = copy.deepcopy(self.review["group_manifests"])
        for changed in (saved[:-1], list(reversed(saved))):
            with self.subTest(groups=len(changed)):
                self.review["group_manifests"] = changed
                self.seal_transition()
                with self.assertRaisesRegex(ValueError, "pride_archive_complete_manifests"):
                    self.call()

    def test_source_or_contract_mismatch_is_rejected(self):
        self.review["qualification_contract"] = {
            **self.review["qualification_contract"],
            "sha256": "0" * 64,
        }
        self.seal_transition()
        with self.assertRaisesRegex(ValueError, "pride_archive_fixed_basis"):
            self.call()
        self.review["source_id"] = "PXD016503"
        self.seal_transition()
        with self.assertRaisesRegex(ValueError, "pride_archive_source"):
            self.call()

    def test_manifest_bytes_and_digest_must_equal_received_objects(self):
        obj = self.manifests[0]["objects"][0]
        saved = copy.deepcopy(obj)
        for key, changed in (("size_bytes", obj["size_bytes"] + 1), ("sha256", "0" * 64)):
            with self.subTest(field=key):
                obj.clear()
                obj.update(copy.deepcopy(saved))
                obj[key] = changed
                self.refresh()
                with self.assertRaisesRegex(ValueError, "pride_archive_manifest_identity"):
                    self.call()

    def test_duplicate_or_changed_locator_rows_are_rejected(self):
        saved = copy.deepcopy(self.locators["objects"])
        changed = copy.deepcopy(saved)
        changed[-1] = copy.deepcopy(changed[0])
        for rows in (changed, list(reversed(saved))):
            with self.subTest(last=rows[-1]["opaque_object_id"]):
                self.locators["objects"] = rows
                self.refresh()
                with self.assertRaisesRegex(ValueError, "pride_archive_locator_closure"):
                    self.call()

    def test_unreviewed_locator_labels_and_destinations_are_rejected(self):
        row = self.locators["objects"][0]
        for key in ("source_url_reviewed", "destination_reviewed", "public_label_reviewed"):
            with self.subTest(field=key):
                row[key] = False
                self.refresh()
                with self.assertRaisesRegex(ValueError, "pride_archive_reviewed_locator"):
                    self.call()
                row[key] = True

    def test_locator_cannot_change_the_exact_filename_or_provider(self):
        row = self.locators["objects"][0]
        saved = row["source_url"]
        for changed in (saved + "?redirect=1", saved.rsplit("/", 1)[0] + "/different.raw"):
            with self.subTest(url=changed):
                row["source_url"] = changed
                self.refresh()
                with self.assertRaisesRegex(ValueError, "pride_archive_reviewed_locator"):
                    self.call()

    def test_release_and_file_preservation_require_actual_approval(self):
        for field in ("rights_and_disclosure_reviewed", "public_copy_approved"):
            with self.subTest(field=field):
                self.decision[field] = False
                self.refresh()
                with self.assertRaisesRegex(ValueError, "pride_archive_file_review"):
                    self.call()
                self.decision[field] = True
        self.decision["groups"][0]["public_copy_approved"] = False
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_archive_release_approval"):
            self.call()

    def test_notice_requires_review_and_exact_bounded_bytes(self):
        group = self.decision["groups"][0]
        group["notice_reviewed"] = False
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_archive_release_approval"):
            self.call()
        group["notice_reviewed"] = True
        group["notice"]["sha256"] = "0" * 64
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_archive_notice_digest_or_budget"):
            self.call()
        group["notice"]["size_bytes"] = 65537
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_integer"):
            self.call()

    def test_actual_independent_review_cannot_be_self_approval(self):
        self.decision["independent_review"]["reviewer"] = self.decision["prepared_by"]
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_archive_independent_review"):
            self.call()
        self.decision["independent_review"]["reviewer"] = "synthetic-independent-reviewer"
        self.review["independent_review"]["actual_independent_review"] = False
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_archive_independent_review"):
            self.call()

    def test_actual_predecessor_requires_immutable_independent_receiving(self):
        self.predecessor["actual_immediate_predecessor_received"] = False
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_archive_actual_predecessor"):
            self.call()
        self.predecessor["actual_immediate_predecessor_received"] = True
        self.predecessor["source_revision"] = None
        self.refresh()
        with self.assertRaises(ValueError):
            self.call()

    def test_predecessor_bytes_are_bound_before_recursive_reading(self):
        path = self.root / self.review["prior_coverage"]["path"]
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "pride_binding_size"):
            self.call()

    def test_current_producer_bytes_cannot_replace_historical_admission(self):
        path = self.root / "scripts/bronze_source_inventory.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"# A different current producer is not historical receiving evidence.\n")
        result, _ = self.call()
        self.assertEqual(result["selected_added"], 34)
        self.assertEqual(
            self.proof["actual_source_revision"],
            self.receiving.admission["actual_source_revision"],
        )

    def test_unregistered_publisher_literal_still_rejects_the_manifest(self):
        literals = tuple(url for url in pub.REVIEWED_DATA_SOURCES if url not in self.urls)
        with mock.patch.object(pub, "REVIEWED_DATA_SOURCES", literals):
            with self.assertRaisesRegex(pub.ReleaseError, "unsupported external source"):
                archive.pride_preservation_transition(self.root, self.coverage, self.review)

    def test_publisher_source_requires_its_separate_immutable_review(self):
        self.publisher_review["actual_immutable_source_received"] = False
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_archive_publisher_source"):
            self.call()

    def test_every_prior_reference_and_other_source_row_is_preserved(self):
        saved = copy.deepcopy(self.coverage)
        for change in ("prior_file", "other_hold", "extra_top_level", "selected_duplicate"):
            with self.subTest(change=change):
                self.coverage = copy.deepcopy(saved)
                pxd = next(
                    row for row in self.coverage["records"] if row["source_id"] == "PXD016503"
                )
                if change == "prior_file":
                    pxd["files"].pop()
                elif change == "other_hold":
                    pxd["inventory"]["unresolved"] = "Removed"
                elif change == "extra_top_level":
                    self.coverage["unreviewed_new_scope"] = True
                else:
                    target = next(
                        row
                        for row in self.coverage["records"]
                        if row["source_id"] == self.source_id
                    )
                    target["files"].append(copy.deepcopy(target["files"][0]))
                with self.assertRaisesRegex(ValueError, "pride_archive_predecessor_preservation"):
                    self.call()

    def test_history_cannot_be_dropped_and_latest_marker_cannot_be_omitted(self):
        evidence = self.coverage["evidence_files"]
        self.coverage["evidence_files"] = evidence[1:]
        with self.assertRaisesRegex(ValueError, "pride_archive_history_append"):
            self.call()
        self.coverage["evidence_files"] = evidence
        self.coverage.pop("pride_preservation_transition")
        with self.assertRaisesRegex(ValueError, "latest transition marker"):
            self.read()

    def test_same_source_cannot_be_added_twice_or_recurse_through_itself(self):
        self.call()
        self.previous = copy.deepcopy(self.coverage)
        self.build(self.source_id)
        with self.assertRaisesRegex(ValueError, "pride_archive_history_append"):
            self.call()

    def test_selected_completeness_does_not_promote_whole_source_state(self):
        self.row["state"] = "complete"
        self.row["inventory"]["complete"] = True
        self.row["inventory"]["expected_files"] = self.data["selected_count"]
        with self.assertRaisesRegex(ValueError, "pride_archive_predecessor_preservation"):
            self.call()

    def test_unlocated_and_linked_modality_holds_cannot_be_removed_by_a_review(self):
        self.build("PXD056368")
        self.decision["held_checksum_declarations"] = []
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_archive_file_review"):
            self.call()
        self.decision["held_checksum_declarations"] = self.data["held_checksum_declarations"]
        self.decision["retained_holds"] = {"linked_modality": None, "taxonomy": None}
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_archive_file_review"):
            self.call()

    def test_held_declaration_cannot_be_added_to_the_approved_files(self):
        self.build("PXD073641")
        self.decision["objects"].append(
            {
                "opaque_object_id": self.data["held_checksum_declarations"][0]["opaque_object_id"],
                "public_copy_approved": True,
            }
        )
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pride_archive_complete_file_decisions"):
            self.call()

    def test_old_recovery_and_raw_predecessor_paths_remain_usable(self):
        result, _ = self.pxd.call()
        self.assertEqual(result["historical_selected"], 255)
        self.assertEqual(result["archive_selected"], 268)
        prior_path = self.pxd.review["prior_coverage"]["path"]
        rows, _ = archive.read_coverage(
            self.root,
            (self.root / archive.CATALOGUE_PATH).read_bytes(),
            (self.root / prior_path).read_bytes(),
        )
        self.assertEqual(sum(len(row["files"]) for row in rows), 255)
        self.assertEqual(next(row for row in rows if row["source_id"] == "PXD016503")["files"], [])

    def test_received_proof_projection_cannot_be_rebound_to_other_source_evidence(self):
        self.locators["received_identity_sha256"] = "0" * 64
        self.review["reviewed_locator_map"] = self.write_review("locators", self.locators)
        self.decision["reviewed_locator_map"] = self.review["reviewed_locator_map"]
        self.review["file_release_review"] = self.write_review("file-review", self.decision)
        self.seal_transition()
        with self.assertRaisesRegex(ValueError, "pride_archive_file_review"):
            self.call()


if __name__ == "__main__":
    unittest.main()
