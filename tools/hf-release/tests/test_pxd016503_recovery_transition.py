"""Metadata-only recovery transition cases; no original bytes or network requests."""

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/hf-release"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import envenomation_archive as archive  # noqa: E402
import pxd016503_recovery_receiving as receiver  # noqa: E402
import test_pxd016503_recovery_receiving as receiving_fixture  # noqa: E402

DIRECTORY = receiver.DIRECTORY
RELEASE_ID = "2026-12-27-pxd016503-originals"
MANIFEST_PATH = f"research/releases/{RELEASE_ID}/manifest.json"


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class RecoveryArchiveTransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template = json.loads(
            (ROOT / DIRECTORY / "archive-transition.pending.json").read_bytes()
        )
        cls.approval_template = json.loads(
            (ROOT / DIRECTORY / "file-release-review.pending.json").read_bytes()
        )
        prior_path = cls.template["prior_coverage"]["path"]
        catalogue = (ROOT / archive.CATALOGUE_PATH).read_bytes()
        prior = (ROOT / prior_path).read_bytes()
        _, evidence = archive.read_coverage(ROOT, catalogue, prior)
        fixed_paths = {
            archive.CATALOGUE_PATH,
            prior_path,
            cls.template["source_review"]["path"],
            cls.template["source_map"]["path"],
            cls.template["manifest_template"]["path"],
            f"research/releases/{RELEASE_ID}/NOTICE.md",
            *evidence,
        }
        cls.fixed_metadata = {path: (ROOT / path).read_bytes() for path in fixed_paths}

    def setUp(self):
        # Reuse only the already reviewed synthetic metadata builder, never its test methods.
        self.receiving = receiving_fixture.RecoveryReceivingTests()
        self.addCleanup(self.receiving.doCleanups)
        self.receiving.setUp()
        self.root = self.receiving.root
        for path, raw in self.fixed_metadata.items():
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        self.review = copy.deepcopy(self.template)
        self.review.pop("preparation")
        self.review["status"] = "approved_exact_public_preservation"
        self.coverage = json.loads(self.fixed_metadata[self.review["prior_coverage"]["path"]])
        self.previous = copy.deepcopy(self.coverage["records"])
        self.row = next(row for row in self.coverage["records"] if row["source_id"] == "PXD016503")
        self.proof, _ = receiver.receive(self.root, self.receiving.binding)
        measured = {row["opaque_object_id"]: row for row in self.proof["objects"]}
        mapping = json.loads(self.fixed_metadata[self.review["source_map"]["path"]])["objects"]
        self.manifest = json.loads(self.fixed_metadata[self.review["manifest_template"]["path"]])
        self.manifest["preparation_status"] = "source_qualified_awaiting_publication"
        self.approval = copy.deepcopy(self.approval_template)
        self.approval.update(
            status="approved_exact_public_preservation",
            prepared_by="/root/synthetic_release_preparer",
            public_copy_approved=True,
        )
        self.approval["independent_review"].update(
            reviewer="/root/synthetic_release_reviewer",
            status="approved_exact_public_preservation",
        )
        selected = []
        for index, original in enumerate(mapping):
            if index < 12:
                opaque = original["review_binding"]["opaque_object_id"]
                observed = measured[opaque]
                role, size, checksum = "data_original", observed["size_bytes"], observed["sha256"]
            else:
                companion = self.proof["companion"]
                opaque = companion["opaque_object_id"]
                role, size, checksum = (
                    "provider_file_manifest_companion",
                    companion["declared_bytes"],
                    companion["observed_sha256"],
                )
            self.manifest["objects"][index].update(size_bytes=size, sha256=checksum)
            selected.append(
                {
                    "release_id": RELEASE_ID,
                    "path_in_repo": original["path_in_repo"],
                    "size_bytes": size,
                    "sha256": checksum,
                }
            )
            self.approval["objects"].append(
                {
                    "opaque_object_id": opaque,
                    "role": role,
                    "path_in_repo": original["path_in_repo"],
                    "size_bytes": size,
                    "sha256": checksum,
                    "contents_reviewed": False,
                    "public_copy_approved": True,
                }
            )
        self.row.update(evidence=archive.PXD016503_RECOVERY_REVIEW_PATH, files=selected)
        self.row["inventory"].update(
            known_registered_files=13,
            unresolved=archive.PXD016503_RECOVERY_UNRESOLVED,
        )
        self.review["source_coverage"] = [
            {
                "source_id": "PXD016503",
                "state": "pending",
                "full_source_inventory_complete": False,
                "source_file_count": None,
                "known_registered_originals": 13,
                "selected_files": selected,
                "rights_scope": self.row["inventory"]["rights_scope"],
                "unresolved": archive.PXD016503_RECOVERY_UNRESOLVED,
            }
        ]
        self.refresh()

    def write(self, path, value):
        raw = encoded(value)
        destination = self.root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
        return {"path": path, "size_bytes": len(raw), "sha256": digest(raw)}

    def refresh(self, *, approve=True):
        self.review["byte_receiving"] = self.receiving.binding
        self.review["manifest"] = self.write(MANIFEST_PATH, self.manifest)
        self.approval["byte_receiving"] = self.receiving.binding
        self.approval["manifest"] = self.review["manifest"]
        if approve:
            self.approval["independent_review"]["approved_projection_sha256"] = digest(
                receiver.encoded(
                    {
                        key: value
                        for key, value in self.approval.items()
                        if key != "independent_review"
                    }
                )
            )
        self.review["file_review"] = self.write(
            DIRECTORY + "file-release-review.json", self.approval
        )
        binding = self.write(archive.PXD016503_RECOVERY_REVIEW_PATH, self.review)
        self.row["evidence_sha256"] = binding["sha256"]
        self.coverage["evidence_files"] = [
            row
            for row in self.coverage["evidence_files"]
            if row["path"] != archive.PXD016503_RECOVERY_REVIEW_PATH
        ] + [{"path": binding["path"], "sha256": binding["sha256"]}]
        return encoded(self.coverage)

    def call(self):
        return archive.pxd016503_recovery_transition(
            self.root, self.coverage["records"], self.review
        )

    def test_real_receiver_and_predecessor_yield_only_the_thirteen_object_successor(self):
        result, paths = self.call()
        self.assertEqual(result["historical_selected"], 255)
        self.assertEqual(result["archive_selected"], 268)
        self.assertEqual(result["selected"], 13)
        self.assertEqual(result["selected_bytes"], 1_900_056_595)
        self.assertFalse(result["inventory_complete"])
        self.assertFalse(result["publication"])
        self.assertFalse(result["scientific_admission"])
        self.assertEqual(result["initial_failed_receipt_credit"], 0)
        for previous, current in zip(self.previous, self.coverage["records"], strict=True):
            if previous["source_id"] != "PXD016503":
                self.assertEqual(previous, current)
        self.assertEqual(self.row["state"], "pending")
        self.assertIsNone(self.row["inventory"]["expected_files"])
        self.assertIn(self.receiving.binding["path"], paths)
        self.assertTrue(
            all(row["receipt"]["path"] in paths for row in self.receiving.value["objects"])
        )
        self.assertIn(self.template["prior_coverage"]["path"], paths)
        self.assertIn(f"research/releases/{RELEASE_ID}/NOTICE.md", paths)
        catalogue = self.fixed_metadata[archive.CATALOGUE_PATH]
        received, closure = archive.read_coverage(self.root, catalogue, self.refresh())
        self.assertEqual(received, self.coverage["records"])
        self.assertTrue(set(paths).issubset(closure))

    def test_pending_template_is_rejected_without_receiving_credit(self):
        with self.assertRaisesRegex(ValueError, "pxd_recovery_transition_pending"):
            archive.pxd016503_recovery_transition(
                ROOT, self.coverage["records"], copy.deepcopy(self.template)
            )
        for key in ("publication", "scientific_admission", "whole_archive_complete"):
            with self.subTest(key=key):
                value = copy.deepcopy(self.review)
                value[key] = True
                with self.assertRaisesRegex(ValueError, "pxd_recovery_transition_pending"):
                    archive.pxd016503_recovery_transition(
                        self.root, self.coverage["records"], value
                    )

    def test_frozen_predecessor_and_source_basis_cannot_be_rebound(self):
        for key in ("prior_coverage", "source_review", "source_map", "manifest_template"):
            with self.subTest(key=key):
                value = copy.deepcopy(self.review)
                value[key]["sha256"] = "0" * 64
                with self.assertRaisesRegex(ValueError, "pxd_recovery_frozen_basis"):
                    archive.pxd016503_recovery_transition(
                        self.root, self.coverage["records"], value
                    )

    def test_every_other_source_row_remains_exact(self):
        for index, old in enumerate(self.previous):
            if old["source_id"] == "PXD016503":
                continue
            with self.subTest(source=old["source_id"]):
                rows = copy.deepcopy(self.coverage["records"])
                rows[index]["inventory"]["unresolved"] = "altered unrelated source"
                with self.assertRaisesRegex(ValueError, "pxd_recovery_predecessor"):
                    archive.pxd016503_recovery_transition(self.root, rows, self.review)

    def test_actual_receiver_rejects_a_failed_producer_even_with_rebound_envelopes(self):
        self.receiving.receipts[0]["source_after_validated"] = False
        self.receiving.receipt_bindings()
        self.receiving.companion_binding()
        self.receiving.refresh()
        self.refresh()
        with self.assertRaises(ValueError):
            self.call()

    def test_receiving_binding_cannot_use_a_changed_file(self):
        path = self.root / self.receiving.binding["path"]
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "pxd_evidence_size"):
            self.call()

    def test_manifest_routes_bytes_roles_order_and_scope_must_equal_the_fixed_template(self):
        original = copy.deepcopy(self.manifest)
        mutations = (
            ("route", lambda value: value["objects"][0].update(source_url="https://example.org/x")),
            ("digest", lambda value: value["objects"][0].update(sha256="0" * 64)),
            ("size", lambda value: value["objects"][0].update(size_bytes=1)),
            ("kind", lambda value: value["objects"][0].update(kind="metadata")),
            ("order", lambda value: value["objects"].reverse()),
            ("missing", lambda value: value["objects"].pop()),
            ("consumers", lambda value: value.update(consumers=["science"])),
            (
                "status",
                lambda value: value.update(preparation_status="received_public_preservation"),
            ),
        )
        for name, mutate in mutations:
            with self.subTest(name=name):
                self.manifest = copy.deepcopy(original)
                mutate(self.manifest)
                self.refresh()
                with self.assertRaisesRegex(ValueError, "pxd_recovery_manifest_identity"):
                    self.call()

    def test_notice_bytes_are_verified_without_reading_originals(self):
        path = self.root / f"research/releases/{RELEASE_ID}/NOTICE.md"
        original = path.read_bytes()
        path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        with self.assertRaisesRegex(ValueError, "pxd_recovery_notice_digest"):
            self.call()

    def test_release_approval_requires_an_independent_exact_projection(self):
        original = copy.deepcopy(self.approval["independent_review"])
        self.approval["independent_review"]["reviewer"] = self.approval["prepared_by"]
        self.refresh()
        with self.assertRaisesRegex(ValueError, "pxd_recovery_independent_release_review"):
            self.call()
        self.approval["independent_review"] = original
        self.approval["independent_review"]["approved_projection_sha256"] = "0" * 64
        self.refresh(approve=False)
        with self.assertRaisesRegex(ValueError, "pxd_recovery_independent_release_review"):
            self.call()

    def test_release_decision_cannot_relabel_measured_bytes_or_provider_algorithm(self):
        original = copy.deepcopy(self.approval)
        mutations = (
            lambda value: value["objects"][0].update(sha256="0" * 64),
            lambda value: value["objects"][-1].update(role="data_original"),
            lambda value: value["provider_checksum_algorithms"].update(data_originals="SHA1"),
            lambda value: value.update(contents_reviewed=True),
            lambda value: value.update(public_copy_approved=False),
            lambda value: value.update(scientific_admission=True),
        )
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                self.approval = copy.deepcopy(original)
                mutate(self.approval)
                self.refresh()
                with self.assertRaisesRegex(ValueError, "pxd_recovery_file_release_decision"):
                    self.call()

    def test_selected_row_cannot_gain_completeness_or_change_historical_article_scope(self):
        original = copy.deepcopy(self.row)
        mutations = (
            lambda value: value.update(state="complete"),
            lambda value: value["inventory"].update(complete=True, expected_files=13),
            lambda value: value["inventory"].update(rights_scope={"article": "granted"}),
            lambda value: value["inventory"].update(known_registered_files=12),
            lambda value: value["files"].pop(),
        )
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                self.row.clear()
                self.row.update(copy.deepcopy(original))
                mutate(self.row)
                self.refresh()
                with self.assertRaisesRegex(ValueError, "pxd_recovery_selected_source"):
                    self.call()

    def test_transition_review_bytes_are_bound_after_actual_receiving(self):
        path = self.root / archive.PXD016503_RECOVERY_REVIEW_PATH
        path.write_bytes(
            path.read_bytes().replace(b'"whole_archive_complete": false', b'"x": false')
        )
        with self.assertRaisesRegex(ValueError, "pxd_evidence_digest"):
            self.call()

    def test_historical_transition_and_live_selection_remain_unchanged(self):
        source = Path(archive.__file__).read_text(encoding="utf-8")
        start = source.index("def pxd016503_transition(")
        end = source.index("\ndef pxd016503_recovery_transition(", start)
        self.assertEqual(
            digest(source[start:end].encode()),
            "00314284285444627d0b8538bc03dd97d476fc19ff738d7e3229b6b81e928f94",
        )
        self.assertEqual(
            archive.COVERAGE_PATH,
            "research/qualification/envenomation-archive-2026-12-18/"
            "coverage-metabolights-raw-2026-12-27.json",
        )
        self.assertNotIn(RELEASE_ID, archive.HOSTED_MANIFESTS)
        self.assertEqual(
            digest((ROOT / MANIFEST_PATH).read_bytes()),
            "eb54824647a652c0c0e06828489c5ee12735068a31b737a9a428300f9bf99256",
        )
        self.assertEqual(sum(len(row["files"]) for row in self.previous), 255)


if __name__ == "__main__":
    unittest.main()
