"""Source identity, duplicate avoidance and modality boundaries for catalogue replay."""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from methylation_catalogue_reconcile import (  # noqa: E402
    ROOT,
    artifact_class,
    intake_plan,
    main,
    modality,
    reconcile,
)

SNAPSHOT = ROOT / "research/qualification/methylation-catalogue-2026-12-18/hub-observation.json"


class CatalogueReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = json.loads(SNAPSHOT.read_text())

    def object(self, path="bronze/geo/GSE1/original.tar", digest="a" * 64):
        return {
            "path_in_repo": path,
            "size_bytes": 10,
            "sha256": digest,
            "release_id": "approved",
            "redistribution_basis": "exact source-reviewed bytes",
        }

    def test_actual_frozen_snapshot_and_adnp_reference_hold(self):
        report = reconcile(ROOT, self.snapshot)
        self.assertEqual(report["intake_counts"], {"skip_exact": 20})
        self.assertEqual(len(report["accessions"]), 11)
        self.assertFalse(report["publication_performed"])
        adnp = next(a for a in report["accessions"] if a["accession"] == "GSE152427")
        self.assertEqual(adnp["status"], ["held", "processed"])
        self.assertEqual(len(adnp["files"]), 1)
        self.assertEqual(adnp["missing_or_held"][0]["artifact_class"], "metadata_reference_only")
        self.assertEqual(
            adnp["files"][0]["verification"]["tier"], "immutable_LFS_metadata_hash_and_size"
        )
        self.assertFalse(adnp["files"][0]["verification"]["fresh_binary_readback"])

    def test_missing_approved_file_and_duplicate_planned_content(self):
        first = self.object()
        second = self.object("bronze/geo/GSE2/duplicate.tar")
        result = intake_plan([first, second, first], [], {"approved"})
        self.assertEqual(
            [r["action"] for r in result], ["copy_approved_missing", "reuse_after_planned_copy"]
        )
        self.assertEqual(result[1]["prerequisite_path"], first["path_in_repo"])
        self.assertEqual(result[1]["reason"], "copy_prerequisite_unexecuted")
        self.assertNotIn("reuse_path", result[1])

    def test_present_exact_and_elsewhere_duplicate(self):
        source = self.object()
        alias = self.object("bronze/geo/GSE2/alias.tar")
        result = intake_plan([source, alias], [source], {"approved"})
        self.assertEqual([r["action"] for r in result], ["skip_exact", "skip_duplicate"])

    def test_unapproved_missing_and_missing_rights_remain_held(self):
        obj = self.object()
        self.assertEqual(intake_plan([obj], [], set())[0]["action"], "hold")
        obj["redistribution_basis"] = ""
        self.assertEqual(intake_plan([obj], [], {"approved"})[0]["action"], "hold")

    def test_existing_mismatch_is_never_overwritten(self):
        obj = self.object()
        remote = self.object(digest="b" * 64)
        self.assertEqual(
            intake_plan([obj], [remote], {"approved"})[0]["reason"],
            "existing_path_hash_or_size_mismatch_no_overwrite",
        )
        remote["sha256"] = None
        self.assertEqual(
            intake_plan([obj], [remote], {"approved"})[0]["reason"],
            "present_but_content_identity_unverified",
        )

    def test_manifest_path_collision_blocks_both_versions(self):
        result = intake_plan([self.object(), self.object(digest="b" * 64)], [], {"approved"})
        self.assertTrue(all(r["action"] == "hold" for r in result))
        with self.assertRaisesRegex(ValueError, "Duplicate remote"):
            intake_plan([], [self.object(), self.object()], set())

    def test_invalid_paths_and_hashes(self):
        for path in ("", "/tmp/input", "../outside", "bronze/../outside", "a//b"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                intake_plan([self.object(path)], [], {"approved"})
        for update in (
            {"size_bytes": True},
            {"size_bytes": -1},
            {"sha256": None},
            {"sha256": "latest"},
        ):
            with self.subTest(update=update), self.assertRaises(ValueError):
                intake_plan([{**self.object(), **update}], [], {"approved"})

    def test_raw_names_and_epigenomics_are_not_methylation_evidence(self):
        self.assertEqual(
            artifact_class("GSE97362", "bronze/geo/GSE97362/GSE97362_RAW.tar")[0], "raw"
        )
        for accession in ("GSE199836", "GSE289158", "GSE152421"):
            with self.subTest(accession=accession):
                self.assertEqual(artifact_class(accession, f"{accession}_RAW.tar")[0], "processed")
        cases = [
            (["Methylation profiling by array"], "DNA_methylation"),
            (["Expression profiling by array"], "expression"),
            (
                ["Genome binding/occupancy profiling by high throughput sequencing"],
                "chromatin_marks_or_occupancy",
            ),
            (["Top-down proteomics"], "proteomics"),
            (["epigenomics", "genomic reference"], "not_explicitly_documented"),
        ]
        for labels, expected in cases:
            self.assertEqual(modality(labels), expected)

    def test_mutable_hub_revision_and_wrong_dataset_rejected(self):
        for key, value in (("sha", "main"), ("id", "another/dataset")):
            snapshot = copy.deepcopy(self.snapshot)
            snapshot["hub"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                reconcile(ROOT, snapshot)

    def test_incomplete_tree_and_unpinned_metadata_rejected(self):
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["tree_listings"][0]["completeness"]["hasMore"] = True
        with self.assertRaisesRegex(ValueError, "incomplete"):
            reconcile(ROOT, snapshot)
        for completeness in ({"hasMore": False, "truncated": True}, {}):
            snapshot = copy.deepcopy(self.snapshot)
            snapshot["tree_listings"][0]["completeness"] = completeness
            with (
                self.subTest(completeness=completeness),
                self.assertRaisesRegex(ValueError, "incomplete"),
            ):
                reconcile(ROOT, snapshot)
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["lfs_metadata"][0]["request_url"] = (
            "https://huggingface.co/api/datasets/other/tree/main"
        )
        with self.assertRaisesRegex(ValueError, "Unpinned"):
            reconcile(ROOT, snapshot)

    def test_manifest_text_or_catalogue_corruption_rejected(self):
        for section in ("documents", "catalogue"):
            snapshot = copy.deepcopy(self.snapshot)
            row = snapshot[section][0] if section == "documents" else snapshot[section]
            row["content"] += " "
            with self.subTest(section=section), self.assertRaises(ValueError):
                reconcile(ROOT, snapshot)
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["documents"][0]["oid"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "Git object"):
            reconcile(ROOT, snapshot)

    def test_lfs_metadata_mismatch_missing_and_content_failure(self):
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["lfs_metadata"][0]["items"][0]["size"] += 1
        with self.assertRaisesRegex(ValueError, "disagree"):
            reconcile(ROOT, snapshot)
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["lfs_metadata"][0]["items"] = []
        with self.assertRaisesRegex(ValueError, "Missing LFS"):
            reconcile(ROOT, snapshot)
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["lfs_metadata"][0]["items"][0]["lfs"]["oid"] = "b" * 64
        report = reconcile(ROOT, snapshot)
        self.assertEqual(report["intake_counts"], {"hold": 1, "skip_exact": 19})

    def test_leaf_lfs_identity_requires_mapping_integer_size_and_sha(self):
        original = self.snapshot["lfs_metadata"][0]["items"][0]["lfs"]
        for name, value in (
            ("absent", None),
            ("null", None),
            ("not_mapping", []),
            ("missing_size", {"oid": original["oid"]}),
            ("mismatched_size", {**original, "size": original["size"] + 1}),
            ("boolean_size", {**original, "size": True}),
            ("floating_size", {**original, "size": float(original["size"])}),
            ("missing_hash", {"size": original["size"]}),
            ("invalid_hash", {**original, "oid": "latest"}),
        ):
            with self.subTest(case=name), self.assertRaises(ValueError):
                snapshot = copy.deepcopy(self.snapshot)
                row = snapshot["lfs_metadata"][0]["items"][0]
                if name == "absent":
                    del row["lfs"]
                else:
                    row["lfs"] = value
                reconcile(ROOT, snapshot)

    def test_full_provenance_cannot_be_replaced_by_a_matching_manifest_hash(self):
        for change in (
            {"objects": []},
            {"objects": None},
            {"schema_version": True},
            {"release_id": "different"},
            {"source_repository": "https://example.invalid/other"},
            {"source_commit_url": "https://example.invalid/other"},
            {"source_revision": None},
            {"publisher_sha256": "latest"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                snapshot = copy.deepcopy(self.snapshot)
                doc = next(
                    row
                    for row in snapshot["documents"]
                    if row["path"] == "releases/2026-12-08-geo-originals/provenance.json"
                )
                value = json.loads(doc["content"])
                value.update(change)
                raw = (json.dumps(value, indent=2) + "\n").encode()
                # Preserve internally valid observed text identity. The full
                # release/provenance binding must independently reject it.
                doc.update(
                    content=raw.decode(),
                    size=len(raw),
                    oid=hashlib.sha1(
                        f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False
                    ).hexdigest(),
                )
                reconcile(ROOT, snapshot)

    def test_cli_writes_once_and_never_overwrites_a_run(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "reconciliation.json"
            command = [
                sys.executable,
                str(ROOT / "scripts/methylation_catalogue_reconcile.py"),
                "--snapshot",
                str(SNAPSHOT),
                "--out",
                str(output),
            ]
            result = subprocess.run(command, capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(output.read_text())
            self.assertEqual(len(report["observation_sha256"]), 64)
            result = subprocess.run(command, capture_output=True, check=False)
            self.assertNotEqual(result.returncode, 0)
            command[-1] = str(Path(directory) / "direct.json")
            with mock.patch.object(sys, "argv", command[1:]):
                self.assertEqual(main(), 0)

    def test_snapshot_completeness_and_local_manifest_agreement(self):
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["documents"].append(snapshot["documents"][0])
        with self.assertRaisesRegex(ValueError, "Duplicate or incomplete"):
            reconcile(ROOT, snapshot)
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["tree_listings"][0]["items"].append(snapshot["tree_listings"][0]["items"][0])
        with self.assertRaisesRegex(ValueError, "Duplicate accession"):
            reconcile(ROOT, snapshot)
        with mock.patch.object(Path, "read_bytes", return_value=b"changed"):
            with self.assertRaisesRegex(ValueError, "Local and immutable"):
                reconcile(ROOT, self.snapshot)

    def test_changed_venomics_labels_require_new_review(self):
        original_read = Path.read_bytes

        def changed(path):
            raw = original_read(path)
            return raw + b" " if path.name == "v02-source-feasibility.json" else raw

        with mock.patch.object(Path, "read_bytes", changed):
            with self.assertRaisesRegex(ValueError, "Venomics source labels changed"):
                reconcile(ROOT, self.snapshot)


if __name__ == "__main__":
    unittest.main()
