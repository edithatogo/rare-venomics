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
    validate_candidate_review,
)

SNAPSHOT = ROOT / "research/qualification/methylation-catalogue-2026-12-18/hub-observation.json"
CANDIDATES = SNAPSHOT.parent / "candidate-reviews/2026-12-20/reviewed-candidates.json"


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


class CandidateReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.review = json.loads(CANDIDATES.read_text())
        cls.report = reconcile(ROOT, json.loads(SNAPSHOT.read_text()))

    def reject_changes(self, changes):
        for path, value in changes:
            with self.subTest(path=path, value=value):
                review = copy.deepcopy(self.review)
                target = review
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    validate_candidate_review(review, self.report)

    def test_reviewed_ten_preserve_legacy_intake_and_count_denominators(self):
        before = copy.deepcopy(self.report)
        review = validate_candidate_review(self.review, self.report)
        rows = {row["accession"]: row for row in review["candidates"]}
        self.assertEqual(len(rows), 10)
        self.assertEqual(sum(len(row["source_files"]) for row in rows.values()), 53)
        self.assertEqual(self.report, before)
        self.assertEqual(self.report["intake_counts"], {"skip_exact": 20})
        self.assertNotIn("candidate_review", self.report)
        self.assertEqual(rows["GSE111629"]["counts"]["geo_assay_records"], 572)
        self.assertEqual(rows["GSE111629"]["counts"]["source_listed_idat_pairs"], 571)
        self.assertEqual(rows["GSE207605"]["counts"]["geo_assay_records"], 0)
        self.assertEqual(rows["GSE207605"]["counts"]["derived_source_observations"], 11910)
        self.assertEqual(rows["GSE207605"]["counts"]["selected_cpgs"], 2374)
        self.assertTrue(
            {"GSE40279", "GSE36054", "GSE42861"} <= set(rows["GSE207605"]["derivative_of"])
        )
        self.assertEqual(rows["GSE42861"]["source_files"][0]["layer"], "raw")
        references = {
            accession
            for accession, row in rows.items()
            if any(
                obj["filename"].endswith("_RAW.tar") and obj["layer"] == "metadata_reference_only"
                for obj in row["source_files"]
            )
        }
        self.assertEqual(
            references,
            {"GSE104451", "GSE52588", "GSE64495", "GSE106648", "GSE40279", "GSE36054"},
        )
        self.assertEqual(review["transfer_selection"], [])
        self.assertFalse(review["grants_scientific_admission"])
        self.assertFalse(review["grants_transfer_authority"])

    def test_schema_dates_and_observation_pins_cannot_be_ambiguous(self):
        self.reject_changes(
            [
                (["schema_version"], True),
                (["schema_version"], 2),
                (["record_type"], "release_manifest"),
                (["reviewed_on"], "20261218"),
                (["reviewed_on"], 20261218),
                (["reviewed_on"], "2026-02-30"),
                (["integrated_on"], "2026-12-17"),
                (["evidence"], []),
                (["evidence", "filename"], ""),
                (["evidence", "sha256"], "latest"),
                (["evidence", "sha256"], None),
                (["hub_observation", "repo_id"], "another/dataset"),
                (["hub_observation", "revision"], "main"),
                (["hub_observation", "revision"], None),
                (["hub_observation", "scope"], "all_payload_bytes"),
                (["hub_observation", "observed_on"], "2026-12-21"),
                (["candidates"], []),
                (["candidates"], {}),
                (["candidates", 0, "accession"], "GSM1"),
                (["candidates", 0, "accession"], None),
                (["candidates", 1, "accession"], "GSE97362"),
                (["candidates", 0, "modality"], "expression"),
                (["candidates", 0, "tissue"], ""),
            ]
        )
        for document in (None, [], {**self.review, "release_id": "unreviewed"}):
            with self.subTest(document_type=type(document)), self.assertRaises(ValueError):
                validate_candidate_review(document, self.report)

    def test_source_response_hashes_and_dates_are_metadata_only(self):
        prefix = ["candidates", 1, "source"]
        self.reject_changes(
            [
                (prefix + ["url"], "https://example.invalid/GSE104451"),
                (prefix + ["metadata_url"], self.review["candidates"][0]["source"]["metadata_url"]),
                (prefix + ["metadata_hash_scope"], "measurement_payload_bytes"),
                (prefix + ["metadata_sha256"], "a" * 40),
                (prefix + ["observed_at"], None),
                (prefix + ["observed_at"], "2026-12-18"),
                (prefix + ["observed_at"], "2026-12-19T00:00:00+00:00"),
                (prefix + ["updated_on"], "2026-12-19"),
            ]
        )

    def test_public_listing_cannot_grant_authority_or_override_existing_objects(self):
        file_prefix = ["candidates", 1, "source_files", 0]
        self.reject_changes(
            [
                (["grants_transfer_authority"], True),
                (["grants_transfer_authority"], 0),
                (["grants_scientific_admission"], True),
                (["grants_scientific_admission"], "false"),
                (["transfer_selection"], ["GSE104451"]),
                (["candidates", 0, "role"], "unregistered_candidate"),
                (["candidates", 1, "hub_presence"], "existing_reconciled_accession"),
                (["candidates", 1, "research_use_status"], "approved"),
                (["candidates", 1, "redistribution_status"], "approved"),
                (["candidates", 1, "access_status"], "controlled"),
                (["candidates", 1, "licence_evidence"], "public_URL"),
                (["candidates", 0, "licence_evidence"], None),
                (["candidates", 0, "licence_evidence"], float("nan")),
                (["candidates", 0, "licence_evidence"], ""),
                (["candidates", 1, "hold_reasons"], []),
                (file_prefix + ["verified_payload_sha256"], "a" * 64),
                (
                    file_prefix + ["verified_payload_sha256"],
                    self.review["candidates"][1]["source"]["metadata_sha256"],
                ),
                (["candidates", 0, "source_files", 0, "provider_size_bytes"], 1),
                (["candidates", 0, "source_files", 0, "layer"], "processed"),
            ]
        )
        # A locator that looks valid still cannot replace an already reconciled object.
        review = copy.deepcopy(self.review)
        obj = review["candidates"][0]["source_files"][0]
        obj["url"] = obj["url"].replace(obj["filename"], "GSE97362_other.tar")
        obj["filename"] = "GSE97362_other.tar"
        with self.assertRaisesRegex(ValueError, "override existing"):
            validate_candidate_review(review, self.report)

    def test_assay_counts_do_not_become_independent_people(self):
        prefix = ["candidates", 1, "counts"]
        self.reject_changes(
            [(prefix + ["geo_assay_records"], value) for value in (True, -1, "61", 61.0, None)]
            + [
                (prefix + ["source_listed_idat_channels"], None),
                (prefix + ["independent_participants"], 61),
                (prefix + ["source_listed_idat_pairs"], 1),
                (["candidates", 1, "group_counts"], []),
                (["candidates", 1, "group_counts", "controls"], None),
                (["candidates", 1, "group_counts", "controls"], 15),
                (["candidates", 1, "group_counts", "controls"], False),
                (["candidates", 4, "counts", "source_listed_idat_pairs"], 572),
                (["candidates", 4, "counts", "geo_assay_records"], 570),
            ]
        )

    def test_derivatives_cannot_become_new_full_methylomes(self):
        prefix = ["candidates", 9]
        self.reject_changes(
            [
                (prefix + ["feature_scope"], "array_methylome"),
                (prefix + ["counts", "selected_cpgs"], None),
                (prefix + ["counts", "selected_cpgs"], 2375),
                (prefix + ["counts", "derived_source_observations"], None),
                (prefix + ["counts", "derived_source_observations"], 11911),
                (prefix + ["counts", "geo_assay_records"], 11910),
                (prefix + ["counts", "source_listed_idat_channels"], 2),
                (prefix + ["derivative_of"], []),
                (prefix + ["derivative_of"], "GSE40279"),
                (prefix + ["derivative_of"], [1]),
                (prefix + ["derivative_of"], ["GSM1"]),
                (prefix + ["derivative_of"], ["GSE40279", "GSE40279"]),
                (prefix + ["derivative_of"], ["GSE207605"]),
                (prefix + ["source_files", 0, "layer"], "processed"),
                (["candidates", 1, "counts", "derived_source_observations"], 61),
                (["candidates", 1, "feature_scope"], "selected_age_cpgs"),
                (["candidates", 1, "counts", "selected_cpgs"], 2374),
            ]
        )

    def test_file_metadata_cannot_substitute_for_measurement_identity(self):
        prefix = ["candidates", 1]
        archive = prefix + ["archive_listing"]
        obj = prefix + ["source_files", 0]
        self.reject_changes(
            [
                (archive + ["url"], "https://example.invalid/filelist.txt"),
                (archive + ["metadata_sha256"], "unknown"),
                (archive + ["metadata_hash_scope"], "archive_payload_bytes"),
                (archive + ["reference_member_count"], True),
                (archive + ["reference_member_count"], -1),
                (archive + ["interpretation"], ""),
                (archive + ["interpretation"], None),
                (prefix + ["source_files"], []),
                (prefix + ["source_files"], {}),
                (obj + ["filename"], "../GSE104451_RAW.tar"),
                (obj + ["filename"], "GSE104451_/RAW.tar"),
                (obj + ["filename"], None),
                (obj + ["url"], "https://example.invalid/GSE104451_RAW.tar"),
                (obj + ["layer"], "unknown"),
                (obj + ["layer"], "raw"),
                (obj + ["description"], ""),
                (obj + ["description"], None),
                (obj + ["provider_size_bytes"], True),
                (obj + ["provider_size_bytes"], -1),
                (prefix + ["scientific_limits"], []),
                (prefix + ["scientific_limits"], [""]),
                (prefix + ["scientific_limits"], "unverified"),
            ]
        )
        review = copy.deepcopy(self.review)
        files = review["candidates"][1]["source_files"]
        files.append(copy.deepcopy(files[0]))
        with self.assertRaisesRegex(ValueError, "duplicate candidate file"):
            validate_candidate_review(review, self.report)

    def test_cli_appends_separate_review_identity_without_changing_legacy_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "candidate-reconciliation.json"
            command = [
                "methylation_catalogue_reconcile",
                "--snapshot",
                str(SNAPSHOT),
                "--candidate-review",
                str(CANDIDATES),
                "--out",
                str(output),
            ]
            with mock.patch.object(sys, "argv", command):
                self.assertEqual(main(), 0)
                with self.assertRaises(FileExistsError):
                    main()
            report = json.loads(output.read_text())
            section = report.pop("candidate_review")
            self.assertEqual(section["sha256"], hashlib.sha256(CANDIDATES.read_bytes()).hexdigest())
            self.assertEqual(section["document"], self.review)
            report.pop("observation_sha256")
            report.pop("code_sha256")
            self.assertEqual(report, self.report)

    def test_coherent_relabelling_cannot_expand_the_observed_batch(self):
        for append in (False, True):
            review = copy.deepcopy(self.review)
            row = copy.deepcopy(review["candidates"][1])
            original, replacement = row["accession"], "GSE999999"
            row["accession"] = replacement
            for key in ("url", "metadata_url"):
                row["source"][key] = row["source"][key].replace(original, replacement)
            base = f"https://ftp.ncbi.nlm.nih.gov/geo/series/GSE999nnn/{replacement}/suppl/"
            row["archive_listing"]["url"] = base + "filelist.txt"
            for obj in row["source_files"]:
                obj["filename"] = obj["filename"].replace(original, replacement)
                obj["url"] = base + obj["filename"]
            if append:
                review["candidates"].append(row)
            else:
                review["candidates"][1] = row
            with self.subTest(append=append), self.assertRaises(ValueError):
                validate_candidate_review(review, self.report)
        # Match a legacy expression accession's actual files and sizes while
        # falsely declaring its assay to be DNA methylation.
        review = copy.deepcopy(self.review)
        row = review["candidates"][0]
        original = row["accession"]
        rna = next(r for r in self.report["accessions"] if r["accession"] == "GSE152421")
        row["accession"] = "GSE152421"
        for key in ("url", "metadata_url"):
            row["source"][key] = row["source"][key].replace(original, "GSE152421")
        row["counts"].update(
            geo_assay_records=36, source_listed_idat_channels=0, source_listed_idat_pairs=0
        )
        row["group_counts"] = {}
        row["source_files"] = [
            {
                "filename": Path(obj["path_in_repo"]).name,
                "url": obj["source_url"],
                "layer": obj["artifact_class"],
                "provider_size_bytes": obj["size_bytes"],
                "verified_payload_sha256": None,
                "description": "Legacy source export",
            }
            for obj in rna["files"]
        ]
        with self.assertRaises(ValueError):
            validate_candidate_review(review, self.report)
        review = copy.deepcopy(self.review)
        review["candidates"].pop()
        with self.assertRaisesRegex(ValueError, "exact ten"):
            validate_candidate_review(review, self.report)
        report = copy.deepcopy(self.report)
        next(r for r in report["accessions"] if r["accession"] == "GSE97362")["assay"][
            "modality"
        ] = "expression"
        with self.assertRaisesRegex(ValueError, "override reconciled"):
            validate_candidate_review(self.review, report)

    def test_coherent_derivative_rewrite_and_lost_overlap_are_rejected(self):
        review = copy.deepcopy(self.review)
        derived = review["candidates"][9]
        derived["feature_scope"] = "array_methylome"
        derived["derivative_of"] = []
        derived["counts"].update(
            geo_assay_records=11910, selected_cpgs=None, derived_source_observations=None
        )
        for obj in derived["source_files"]:
            obj["layer"] = "processed"
        with self.assertRaisesRegex(ValueError, "classification cannot be rewritten"):
            validate_candidate_review(review, self.report)
        for parents in (
            [p for p in self.review["candidates"][9]["derivative_of"] if p != "GSE42861"],
            [
                "GSE999999" if p == "GSE42861" else p
                for p in self.review["candidates"][9]["derivative_of"]
            ],
        ):
            review = copy.deepcopy(self.review)
            review["candidates"][9]["derivative_of"] = parents
            with (
                self.subTest(parents=parents),
                self.assertRaisesRegex(ValueError, "source links differ"),
            ):
                validate_candidate_review(review, self.report)
        review = copy.deepcopy(self.review)
        review["candidates"][9]["derivative_of"] = [
            p for p in review["candidates"][9]["derivative_of"] if p != "GSE42861"
        ]
        review["candidates"][9]["source_files"] = [
            f
            for f in review["candidates"][9]["source_files"]
            if f["filename"] != "GSE207605_GSE42861.csv.gz"
        ]
        with self.assertRaisesRegex(ValueError, "source links differ"):
            validate_candidate_review(review, self.report)

    def test_nonfinite_review_does_not_leave_an_empty_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bad = root / "nonfinite.json"
            document = copy.deepcopy(self.review)
            document["candidates"][0]["licence_evidence"] = float("nan")
            bad.write_text(json.dumps(document))
            output = root / "new-output" / "report.json"
            command = [
                "methylation_catalogue_reconcile",
                "--snapshot",
                str(SNAPSHOT),
                "--candidate-review",
                str(bad),
                "--out",
                str(output),
            ]
            with mock.patch.object(sys, "argv", command), self.assertRaises(ValueError):
                main()
            self.assertFalse(output.parent.exists())

    def test_invalid_review_fails_before_creating_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bad = root / "invalid.json"
            document = copy.deepcopy(self.review)
            document["grants_scientific_admission"] = True
            bad.write_text(json.dumps(document))
            output = root / "new-output" / "report.json"
            command = [
                "methylation_catalogue_reconcile",
                "--snapshot",
                str(SNAPSHOT),
                "--candidate-review",
                str(bad),
                "--out",
                str(output),
            ]
            with mock.patch.object(sys, "argv", command), self.assertRaises(ValueError):
                main()
            self.assertFalse(output.parent.exists())


if __name__ == "__main__":
    unittest.main()
