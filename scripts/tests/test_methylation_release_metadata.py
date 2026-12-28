"""Check the fixed public cell-line metadata against Silver and the source catalogue."""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import a08_biocroissant_validator as validator
import assurance_metadata as metadata

ROOT = Path(__file__).resolve().parents[2]
QUALIFICATION = ROOT / "research/qualification"
SILVER = QUALIFICATION / "methylation-silver-2026-12-26"
PROFILE = QUALIFICATION / "release-metadata-readback-2026-12-27/cell-line-metadata.json"
CATALOGUE = ROOT / "research/releases/2026-12-08-catalogue-refresh/tables/datasets.jsonl"
REVISION = "e1ed5656abb5892102b2dc56f1bd9d7a497017cb"
NORMALIZATION = "e3dc8fe686638211a99181445e7846890d65905f782a8aee62bbf1d3b7231db2"
FOLDER = f"silver/methylation/gse299394/{NORMALIZATION}/"
BASE = f"https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/{REVISION}/{FOLDER}"


class CellLineMetadata(unittest.TestCase):
    def setUp(self) -> None:
        self.assertTrue(PROFILE.is_file(), "Missing reviewed metadata")
        raw = PROFILE.read_bytes()
        self.profile = json.loads(raw)
        # A duplicate key or an unreviewed free-text edit must not pass schema checks alone.
        self.assertEqual(
            raw, (json.dumps(self.profile, indent=2, ensure_ascii=False) + "\n").encode()
        )
        self.assertEqual(
            hashlib.sha256(raw).hexdigest(),
            "f141374b3d7c7718215d736a7174dd924f467f0b6e28d386d91b9056cfc68efe",
        )

    def test_strict_metadata_and_rights(self) -> None:
        report = validator.validate_croissant_document(
            self.profile, require_version=True, require_biocroissant=True
        )
        self.assertTrue(report.valid, report.findings)
        self.assertEqual(report.inline_row_count, 3)
        self.assertEqual(self.profile["@context"], metadata.CONTEXT)
        bio = self.profile["bioCroissant"]
        self.assertIs(bio["admits_real_cohorts"], False)
        self.assertIs(bio["promotes_a08"], False)
        self.assertIs(bio["rightsBoundary"]["codeAndDataRightsSeparated"], True)
        self.assertEqual(self.profile["license"], BASE + "NOTICE.md")
        self.assertEqual(bio["protocolReference"], BASE + "normalization.json")
        self.assertNotIn("distribution", self.profile)

    def test_one_series_and_observed_assay(self) -> None:
        records = (json.loads(line) for line in CATALOGUE.read_bytes().splitlines())
        (item,) = [row for row in records if row["accession"] == "GSE299394"]
        bio = self.profile["bioCroissant"]
        self.assertEqual([bio["organism"]["scientificName"]], item["organisms"])
        self.assertEqual(bio["organism"]["ncbiTaxonId"], "NCBITaxon:9606")
        self.assertEqual([bio["assayType"]], item["assay_types"])
        self.assertEqual(item["platform_accessions"], ["GPL21145"])
        self.assertIs(item["analysis_admitted"], False)
        self.assertIsNone(item["independent_participant_count"])

    def test_exact_public_subset(self) -> None:
        source = (SILVER / "normalization.json").read_bytes()
        self.assertEqual(hashlib.sha256(source).hexdigest(), NORMALIZATION)
        norm = json.loads(source)
        self.assertEqual((norm["scope"], norm["material"]), ("GSE299394", "engineered cell line"))
        publication = json.loads((SILVER / "publication-receiving.json").read_bytes())
        self.assertEqual(publication["scope"], "public_cell_line_projection_and_factual_index")
        self.assertIs(publication["scientific_admission"], False)
        self.assertEqual(publication["hub_repository"], "edithatogo/rare-omics-atlas")
        self.assertEqual(publication["hub_repository"], norm["source"]["hub_repository"])
        release = "2026-12-10-rare-disease-array-chromatin-originals"
        self.assertEqual(publication["source_release_id"], release)
        self.assertEqual(norm["source"]["release_id"], release)
        bronze = ROOT / "research/releases" / release
        manifest = (bronze / "manifest.json").read_bytes()
        self.assertEqual(publication["source_manifest_sha256"], norm["source"]["manifest_sha256"])
        self.assertEqual(
            hashlib.sha256((bronze / "NOTICE.md").read_bytes()).hexdigest(),
            norm["source"]["notice_sha256"],
        )
        self.assertEqual(
            hashlib.sha256(manifest).hexdigest(), publication["source_manifest_sha256"]
        )
        (original,) = [
            r
            for r in json.loads(manifest)["objects"]
            if r["path_in_repo"] == norm["source"]["path_in_repo"]
        ]
        self.assertEqual(original["sha256"], norm["source_sha256"])
        self.assertEqual(original["size_bytes"], norm["source_bytes"])
        self.assertEqual(original["source_url"], norm["source"]["source_url"])
        receipt = publication["publication"]
        self.assertEqual(receipt["release_id"], "silver-methylation-" + NORMALIZATION[:32])
        self.assertEqual(receipt["status"], "published_verified")
        self.assertEqual(receipt["normalization_id"], NORMALIZATION)
        self.assertEqual(receipt["hub_commit"], REVISION)
        self.assertEqual(publication["independent_readback"]["revision"], REVISION)
        for record in (norm, receipt):
            self.assertIs(record["participant_measurements"], False)
            self.assertIs(record["scientific_admission"], False)
        for value in norm["citation"].values():
            self.assertIn(value, self.profile["citeAs"])
        remote = receipt["remote_qualification"]
        self.assertEqual(remote["hub_revision"], REVISION)
        self.assertIs(remote["publication_verified"], True)
        self.assertEqual(remote["actual_object_bytes_verified"], 8)
        self.assertEqual(remote["query"]["technical_keys"], 17)
        self.assertEqual(remote["query"]["joined_rows"], norm["features"])
        self.assertEqual(norm["features"], 13922864)
        (records,) = self.profile["recordSet"]
        files = ["features.parquet", "sample_metadata.parquet", "feature_entity_map.parquet"]
        self.assertEqual(
            records["data"],
            [
                {
                    "tables/name": name,
                    "tables/sha256": norm["files"][name]["sha256"],
                    "tables/size_bytes": norm["files"][name]["size_bytes"],
                }
                for name in files
            ],
        )
        for name in [*files, "NOTICE.md", "normalization.json"]:
            path = FOLDER + name
            (pin,) = [r for r in receipt["objects"] if r["path_in_repo"] == path]
            (seen,) = [r for r in receipt["remote_objects"] if r["path_in_repo"] == path]
            self.assertEqual(seen["status"], "verified")
            method = "lfs_sha256" if name in files else "download_sha256"
            self.assertEqual(seen["verification_method"], method)
            self.assertEqual(seen["observed_hash"], pin["sha256"])
            self.assertEqual(seen["local_sha256"], pin["sha256"])
            self.assertEqual(seen["size_bytes"], pin["size_bytes"])
            if name in files:
                self.assertEqual({"path_in_repo": path, **norm["files"][name]}, pin)
            else:
                local = (SILVER / name).read_bytes()
                self.assertEqual(hashlib.sha256(local).hexdigest(), pin["sha256"])
                self.assertEqual(len(local), pin["size_bytes"])
