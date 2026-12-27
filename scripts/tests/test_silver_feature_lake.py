#!/usr/bin/env python3
"""Tests for scripts/silver_feature_lake.py."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import silver_feature_lake as sfl  # noqa: E402


class TestSilverFeatureLake(unittest.TestCase):
    def test_real_repo_audit_and_plan(self) -> None:
        schemas = sfl.load_silver_schemas(ROOT)
        self.assertEqual(schemas["hub_repository"], "edithatogo/rare-omics-atlas")
        plan = sfl.plan_silver_layers(ROOT)
        self.assertEqual(plan["hub_repository"], "edithatogo/rare-omics-atlas")
        self.assertGreaterEqual(plan["table_count"], 20)
        self.assertTrue(plan["zero_local_retention"])
        for table in plan["tables"]:
            self.assertIsNone(table["duckdb_sample_query"])
            self.assertFalse(table["publication_verified"])
            self.assertFalse(table["scientific_admission"])
            self.assertEqual(table["feature_types"]["dataset_id"], "string")
        for mod in (
            "methylation",
            "expression",
            "proteomics",
            "clinical_aggregate",
            "pgx_reference",
        ):
            self.assertIn(mod, plan["modality_counts"])
        gse97362 = [t for t in plan["tables"] if t["dataset_id"] == "gse97362"]
        self.assertEqual([t["modality"] for t in gse97362], ["methylation"])
        pxd003403 = [t for t in plan["tables"] if t["dataset_id"] == "pxd003403"]
        self.assertEqual([t["modality"] for t in pxd003403], ["proteomics"])

    def test_public_silver_manifests_and_uris(self) -> None:
        plan = sfl.plan_silver_layers(ROOT)
        src = ROOT / sfl.MULTIMODAL_RECEIPT
        record = json.loads(src.read_bytes())
        self.assertEqual(len(sfl.received_publications()), 5)
        self.assertEqual(
            hashlib.sha256(src.read_bytes()).hexdigest(),
            "2b5b774308853c67d0404dfa9c262124b8a18f4b41ad46c870a313356254f332",
        )
        expected = {
            "expression": ("expression", 51975054632, "gse126575_venomseq", 4_825_344, 1),
            "pgx_reference": ("cpic", 51977204997, "cpic_diplotypes", 214_764, 3),
        }
        for modality, (name, run_id, dataset, rows, sources) in expected.items():
            ref = plan[f"received_{modality}"]
            (entry,) = [e for e in record["publications"] if e["producer"]["run_id"] == run_id]
            publication = entry["publication"]
            self.assertEqual(entry["target"], f"hosted-{name}-silver")
            self.assertEqual(ref["dataset_id"], dataset)
            self.assertEqual(ref["modality"], modality)
            self.assertEqual(ref["publication_run_id"], run_id)
            self.assertEqual(ref["joined_rows"], rows)
            self.assertEqual(ref["hub_revision"], publication["hub_commit"])
            self.assertEqual(ref["receipt_path"], sfl.MULTIMODAL_RECEIPT)
            self.assertEqual(ref["receipt_sha256"], hashlib.sha256(src.read_bytes()).hexdigest())
            self.assertEqual(ref["status"], "historical_publication_verified")
            self.assertEqual(ref["objects"], publication["objects"])
            self.assertEqual(len(ref["objects"]), 7)
            for key in ("fresh_execution", "scientific_admission", "participant_measurements"):
                self.assertIs(ref[key], False)
            for key in ("publication_verified", "remote_read_verified"):
                self.assertIs(ref[key], True)
            path = src.with_name(f"{name}-normalization.json")
            self.assertEqual(ref["normalization_path"], path.relative_to(ROOT).as_posix())
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), ref["normalization_id"])
            profile = json.loads(path.read_bytes())
            self.assertEqual(profile["query"], publication["local_query"])
            self.assertEqual(profile["query"], publication["remote_qualification"]["query"])
            prefix = f"hf://datasets/{record['hub_repository']}@{publication['hub_commit']}/"
            self.assertEqual(
                ref["table_uris"],
                {
                    table: f"{prefix}silver/{modality}/{dataset}/{ref['normalization_id']}/{table}.parquet"
                    for table in ("features", "sample_metadata", "feature_entity_map")
                },
            )
            self.assertEqual(
                {u.removeprefix(prefix) for u in ref["table_uris"].values()},
                {
                    r["path_in_repo"]
                    for r in ref["objects"]
                    if r["path_in_repo"].endswith(".parquet")
                },
            )
            self.assertEqual(len(ref["source_manifests"]), sources)
            for key, digest in ref["source_manifests"].items():
                filename = f"research/releases/{key}/manifest.json"
                self.assertEqual(hashlib.sha256((ROOT / filename).read_bytes()).hexdigest(), digest)
                self.assertEqual(profile["derivation_sha256"][filename], digest)
            self.assertNotEqual(ref["hub_revision"], ref["source_hub_revision"])
        cpic = plan["received_pgx_reference"]
        self.assertEqual(cpic["gene_drug_pairs_status"], "held_no_gene_drug_table")
        self.assertEqual(cpic["held_unpinned_hgnc_genes"], 16)
        self.assertEqual(plan["received_expression"]["held_no_pinned_entrez_map"], 25035)
        self.assertIn("2026-12-25-cpic-storage", cpic["source_manifests"])

    def test_fifth_receipt_requires_its_own_source_profile_and_exclusions(self) -> None:
        ref = sfl.received_publications(ROOT)["received_proteomics"]
        assert ref is not None
        path = Path(ref["receipt_path"])
        receipt = json.loads((ROOT / path).read_bytes())
        check = receipt["independent_remote_verification"]
        profile = path.with_name("proteomics-normalization.json")
        source = "2026-12-11-v02-animal-originals"
        manifest = Path(f"research/releases/{source}/manifest.json")
        self.assertEqual(ref["publication_run_id"], 52084566052)
        self.assertEqual(ref["hub_revision"], "b7f2229cf78d78644087c0ac40074fa8e7da0734")
        self.assertEqual(ref["normalization_path"], profile.as_posix())
        self.assertEqual(
            ref["normalization_id"], hashlib.sha256((ROOT / profile).read_bytes()).hexdigest()
        )
        self.assertEqual(
            ref["source_manifests"],
            {source: hashlib.sha256((ROOT / manifest).read_bytes()).hexdigest()},
        )
        self.assertEqual(ref["objects"], receipt["objects"])
        self.assertEqual(ref["held_no_pinned_uniprot_map"], 93)
        self.assertEqual(ref["joined_rows"], 1302)
        self.assertEqual(check["query"], json.loads((ROOT / profile).read_bytes())["query"])
        self.assertEqual(
            {f"{name}.parquet" for name in ref["table_uris"]}, set(check["table_row_counts"])
        )
        for key in ("scientific_admission", "participant_measurements", "fresh_execution"):
            self.assertIs(ref[key], False)
        for key in ("publication_verified", "remote_read_verified"):
            self.assertIs(ref[key], True)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIsNone(sfl.received_publications(root)["received_proteomics"])
            for file in (path, profile, manifest):
                (root / file).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / file, root / file)
            self.assertEqual(sfl.received_publications(root)["received_proteomics"], ref)
            for file in (path, profile, manifest):
                (root / file).write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    sfl.received_publications(root)
                shutil.copyfile(ROOT / file, root / file)
            gate = receipt["strict_gate"]
            objects = receipt["objects"]
            malformed = (
                {"participant_measurements": True},
                {"scientific_admission": True},
                {"status": "held"},
                {"strict_gate": {**gate, "strict_conclusion": "failure"}},
                {"strict_gate": {**gate, "strict_status": "in_progress"}},
                {"strict_gate": {**gate, "scientific_admission": True}},
                {"strict_gate": {**gate, "scientific_admission": 0}},
                {"objects": objects[:-1]},
                {"objects": objects[:-1] + [objects[-2]]},
                {"independent_remote_verification": {**check, "direct_byte_downloads_verified": 6}},
                {
                    "independent_remote_verification": {
                        **check,
                        "direct_byte_downloads_verified": 7.0,
                    }
                },
                {"independent_remote_verification": {**check, "total_objects": 7.0}},
                {"independent_remote_verification": {**check, "total_objects": 1}},
                *(
                    {"independent_remote_verification": {**check, key: value}}
                    for key in ("participant_rows", "control_matching_rows", "venom_gland_rows")
                    for value in (1, False, 0.0)
                ),
            )
            for case, changes in enumerate(malformed):
                raw = json.dumps({**receipt, **changes}).encode()
                (root / path).write_bytes(raw)
                with (
                    self.subTest(case=case, field=next(iter(changes))),
                    mock.patch.object(
                        sfl, "PROTEOMICS_RECEIPT_SHA256", hashlib.sha256(raw).hexdigest()
                    ),
                    self.assertRaisesRegex(ValueError, "proteomics"),
                ):
                    sfl.received_publications(root)

    def test_joint_receipt_requires_both_profiles_and_all_four_manifests(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIsNone(sfl.received_publications(root)["received_expression"])
            self.assertIsNone(sfl.received_publications(root)["received_pgx_reference"])
            src = Path(sfl.MULTIMODAL_RECEIPT)
            files = [src]
            for kind in ("expression", "cpic"):
                path = src.with_name(f"{kind}-normalization.json")
                files.append(path)
                files.extend(
                    Path(p)
                    for p in json.loads((ROOT / path).read_bytes())["derivation_sha256"]
                    if p.endswith("/manifest.json")
                )
            self.assertEqual(len(files), 7)
            for path in files:
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / path, root / path)
            expected = sfl.received_publications(ROOT)
            for name in ("received_expression", "received_pgx_reference"):
                self.assertEqual(sfl.received_publications(root)[name], expected[name])
            for path in files:
                with self.subTest(path=path):
                    raw = (root / path).read_bytes()
                    (root / path).write_bytes(raw + b" ")
                    with self.assertRaises(ValueError):
                        sfl.received_publications(root)
                    if path != src:
                        (root / path).unlink()
                        with self.assertRaises(ValueError):
                            sfl.received_publications(root)
                    (root / path).write_bytes(raw)

            # Even a newly pinned profile must account for the storage supplement.
            cpic = src.with_name("cpic-normalization.json")
            profile = json.loads((root / cpic).read_bytes())
            del profile["derivation_sha256"][
                "research/releases/2026-12-25-cpic-storage/manifest.json"
            ]
            raw = json.dumps(profile).encode()
            (root / cpic).write_bytes(raw)
            receipt = json.loads((root / src).read_bytes())
            (entry,) = [r for r in receipt["publications"] if r["target"] == "hosted-cpic-silver"]
            entry["publication"]["normalization_id"] = hashlib.sha256(raw).hexdigest()
            altered = json.dumps(receipt).encode()
            (root / src).write_bytes(altered)
            with mock.patch.object(
                sfl, "MULTIMODAL_RECEIPT_SHA256", hashlib.sha256(altered).hexdigest()
            ):
                with self.assertRaisesRegex(ValueError, "Incomplete cpic"):
                    sfl.received_publications(root)

    def test_received_public_aggregate_has_exact_materialized_reference(self) -> None:
        plan = sfl.plan_silver_layers(ROOT)
        ref = plan["received_public_aggregate"]
        self.assertEqual(ref["dataset_id"], sfl.AIHW_DATASET)
        self.assertEqual(ref["modality"], "clinical_aggregate")
        self.assertEqual(ref["status"], "historical_publication_verified")
        revision = "ad10e775599ae7c85226275ada3f26692ff28bec"
        normalization = "0f6c3f189dbb6072e680be8a6fd3b075af228741fb7bee9407c02d903d4e909f"
        self.assertEqual(ref["hub_revision"], revision)
        self.assertEqual(ref["normalization_id"], normalization)
        self.assertEqual(ref["publication_run_id"], 50564610729)
        self.assertTrue(ref["publication_verified"])
        self.assertTrue(ref["remote_read_verified"])
        self.assertFalse(ref["scientific_admission"])
        self.assertEqual(ref["biological_mapping"], "held_no_reviewed_ontology_mapping")
        self.assertEqual(ref["joined_rows"], 12)
        self.assertEqual(len(ref["objects"]), 8)
        prefix = (
            f"hf://datasets/edithatogo/rare-omics-atlas@{revision}/silver/"
            f"clinical_aggregate/{sfl.AIHW_DATASET}/{normalization}"
        )
        self.assertEqual(
            ref["table_uris"],
            {
                name: f"{prefix}/{name}.parquet"
                for name in ("features", "sample_metadata", "feature_entity_map")
            },
        )
        self.assertTrue(all(not t["publication_verified"] for t in plan["tables"]))
        self.assertTrue(all(not t["scientific_admission"] for t in plan["tables"]))

    def test_received_public_aggregate_requires_exact_retained_receipt(self) -> None:
        receipt = (
            "research/qualification/bronze-backup-reconciliation-2026-12-19/"
            "manual-publication-receiving-2026-12-20.json"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(sfl.received_public_aggregate(root))
            path = root / receipt
            path.mkdir(parents=True)
            with self.assertRaisesRegex(
                ValueError, "Invalid retained public aggregate receipt identity"
            ):
                sfl.received_public_aggregate(root)
            path.rmdir()
            shutil.copyfile(ROOT / receipt, path)
            self.assertEqual(
                sfl.received_public_aggregate(root), sfl.received_public_aggregate(ROOT)
            )
            changed = json.loads(path.read_text(encoding="utf-8"))
            changed["silver"]["scientific_admission"] = True
            path.write_text(json.dumps(changed), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "receipt identity"):
                sfl.received_public_aggregate(root)

    def test_cell_line_publication_and_recheck_match_both_provider_receipts(self) -> None:
        plan = sfl.plan_silver_layers(ROOT)
        ref = plan["received_methylation"]
        receipt_path = ROOT / ref["receipt_path"]
        record = json.loads(receipt_path.read_bytes())
        profile = json.loads(receipt_path.with_name("normalization.json").read_bytes())
        self.assertEqual(ref["dataset_id"], "gse299394")
        self.assertEqual(ref["source_release_id"], profile["source"]["release_id"])
        self.assertEqual(ref["source_manifest_sha256"], profile["source"]["manifest_sha256"])
        self.assertEqual(ref["publication_run_id"], 51935104915)
        self.assertEqual(ref["joined_rows"], 13922864)
        self.assertEqual(ref["technical_keys"], 17)
        for key in ("scientific_admission", "fresh_execution", "participant_measurements"):
            self.assertIs(ref[key], False)
        for key in ("remote_read_verified", "publication_verified"):
            self.assertIs(ref[key], True)
        self.assertTrue(all(t["publication_verified"] is False for t in plan["tables"]))
        revision = "e1ed5656abb5892102b2dc56f1bd9d7a497017cb"
        normalization = hashlib.sha256(
            receipt_path.with_name("normalization.json").read_bytes()
        ).hexdigest()
        self.assertEqual(ref["hub_revision"], revision)
        self.assertEqual(ref["normalization_id"], normalization)
        base = f"hf://datasets/edithatogo/rare-omics-atlas@{revision}/silver/methylation"
        self.assertEqual(
            ref["source_index_uri"], f"{base}/source_index/{normalization}/source_index.parquet"
        )
        self.assertEqual(
            ref["table_uris"],
            {
                name: f"{base}/gse299394/{normalization}/{name}.parquet"
                for name in ("features", "sample_metadata", "feature_entity_map")
            },
        )
        publication = record["publication"]
        self.assertEqual(len(ref["objects"]), 8)
        self.assertEqual(sum(o["size_bytes"] for o in ref["objects"]), 156194237)
        self.assertEqual(publication["remote_qualification"]["query"], profile["query"])
        rerun = record["recheck"]
        self.assertEqual(rerun["run_id"], 51935613170)
        verified = {k: v for k, v in publication.items() if k not in rerun["publication_omissions"]}
        verified.update(rerun["publication_changes"])
        self.assertEqual(verified["status"], "already_published_verified")
        self.assertEqual(verified["hub_verified_revision"], revision)
        for run, receipt in ((record["producer"], publication), (rerun, verified)):
            raw = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
            self.assertEqual(
                hashlib.sha256(raw).hexdigest(), run["artifacts"][1]["members"]["publication.json"]
            )

    def test_cell_line_reference_fails_closed_on_changed_or_linked_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(sfl.received_methylation(root))
            path = root / sfl.METHYLATION_RECEIPT
            path.parent.mkdir(parents=True)
            src = ROOT / sfl.METHYLATION_RECEIPT
            path.write_bytes(src.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "Changed retained"):
                sfl.received_methylation(root)
            path.unlink()
            path.symlink_to(src)
            with self.assertRaisesRegex(ValueError, "Invalid retained"):
                sfl.received_methylation(root)
            path.unlink()
            path.parent.rmdir()
            path.parent.symlink_to(src.parent, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "Invalid retained"):
                sfl.received_methylation(root)

    def test_glycomics_contract_preserves_zero_and_missing_values(self) -> None:
        schemas = sfl.load_silver_schemas(ROOT)
        spec = schemas["modalities"]["glycomics"]
        self.assertEqual(spec["anchor_entity_type"], "glycan")
        self.assertFalse(spec["embed_raw_matrix_in_graph"])
        row = {
            "dataset_id": "synthetic-glycomics",
            "sample_id": "synthetic-sample",
            "glycan_feature_id": "synthetic-feature",
            "glycan_value": 0.0,
            "glycan_unit": "arbitrary_unit",
            "observation_status": "observed",
        }
        sfl.validate_silver_record("glycomics", row, schemas)
        for status in ("below_quantification", "not_detected", "not_reported"):
            with self.subTest(status=status):
                sfl.validate_silver_record(
                    "glycomics",
                    {**row, "glycan_value": None, "observation_status": status},
                    schemas,
                )
        for changes in (
            {"glycan_value": None},
            {"glycan_value": -1.0},
            {"glycan_value": float("nan")},
            {"observation_status": "not_detected"},
            {"observation_status": "unknown"},
            {"glycan_unit": ""},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                sfl.validate_silver_record("glycomics", {**row, **changes}, schemas)

    def test_glycomics_does_not_promote_unqualified_structure_mapping(self) -> None:
        schemas = sfl.load_silver_schemas(ROOT)
        row = {
            "dataset_id": "synthetic-glycomics",
            "glycan_feature_id": "synthetic-feature",
            "source_label": "invented composition label",
            "glycan_composition": "invented composition",
            "glycan_structure": None,
            "glycan_structure_format": None,
            "glycan_resolution": "composition_only",
            "entity_id": None,
            "mapping_status": "unmapped",
        }
        sfl.validate_silver_record("glycomics", row, schemas, table="feature_map_columns")
        unresolved = {
            **row,
            "glycan_composition": None,
            "glycan_resolution": "unresolved",
            "mapping_status": "ambiguous",
        }
        sfl.validate_silver_record("glycomics", unresolved, schemas, table="feature_map_columns")
        reported = {
            **row,
            "glycan_resolution": "structure_reported",
            "glycan_structure": "invented source structure",
            "glycan_structure_format": "source_literal",
        }
        sfl.validate_silver_record("glycomics", reported, schemas, table="feature_map_columns")
        for changes in (
            {"glycan_composition": None},
            {"glycan_structure": "invented structure"},
            {"glycan_resolution": "structure_reported"},
            {"glycan_structure_format": "source_literal"},
            {"entity_id": "invented-identifier", "mapping_status": "mapped"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                sfl.validate_silver_record(
                    "glycomics", {**row, **changes}, schemas, table="feature_map_columns"
                )

    def test_area_context_catalogue_keeps_independent_held_tables(self) -> None:
        schemas = sfl.load_silver_schemas(ROOT)
        plan = sfl.plan_silver_layers(ROOT)
        area = plan["area_context"]
        self.assertEqual(area, schemas["area_context"])
        self.assertEqual(area["dataset_id"], "abs_sa3_2021")
        self.assertEqual(area["geography_vintage"], "ASGS2021")
        self.assertEqual(area["population_reference_year"], 2021)
        self.assertEqual(set(area["tables"]), {"population", "seifa"})
        self.assertTrue(area["different_denominator_support_preserved"])
        self.assertFalse(area["joined_tables"])
        self.assertFalse(area["current_erp_or_clinical_denominator"])
        self.assertFalse(area["publication_verified"])
        self.assertFalse(area["scientific_admission"])
        self.assertEqual(area["tables"]["population"]["rows"], 340)
        self.assertEqual(area["tables"]["seifa"]["rows"], 340)
        self.assertEqual(area["tables"]["population"]["nullable_columns"], [])
        self.assertEqual(
            area["tables"]["seifa"]["nullable_columns"],
            ["included_population_fraction", "share_below_900_in_included_population"],
        )
        self.assertTrue(all(t["dataset_id"] != "abs_sa3_2021" for t in plan["tables"]))

    def test_area_context_cannot_grant_publication_or_scientific_admission(self) -> None:
        for key in (
            "joined_tables",
            "current_erp_or_clinical_denominator",
            "publication_verified",
            "scientific_admission",
        ):
            schemas = sfl.load_silver_schemas(ROOT)
            schemas["area_context"][key] = True
            with (
                self.subTest(key=key),
                mock.patch.object(sfl, "_load_json_object", return_value=schemas),
                self.assertRaisesRegex(ValueError, "held area-context"),
            ):
                sfl.load_silver_schemas(ROOT)

    def test_area_context_rejects_malformed_table_metadata(self) -> None:
        for key, bad in (
            ("output_sha256", "unverified"),
            ("rows", True),
            ("nullable_columns", ["missing_column"]),
        ):
            schemas = sfl.load_silver_schemas(ROOT)
            schemas["area_context"]["tables"]["population"][key] = bad
            with (
                self.subTest(key=key),
                mock.patch.object(sfl, "_load_json_object", return_value=schemas),
                self.assertRaises(ValueError),
            ):
                sfl.load_silver_schemas(ROOT)

    def test_area_context_preserves_historical_schema_compatibility(self) -> None:
        schemas = sfl.load_silver_schemas(ROOT)
        del schemas["area_context"]
        with mock.patch.object(sfl, "_load_json_object", return_value=schemas):
            self.assertEqual(sfl.load_silver_schemas(ROOT), schemas)

    def test_area_context_rejects_incomplete_or_nonrecord_catalogue(self) -> None:
        for invalid in (None, []):
            schemas = sfl.load_silver_schemas(ROOT)
            schemas["area_context"] = invalid
            with (
                self.subTest(invalid=invalid),
                mock.patch.object(sfl, "_load_json_object", return_value=schemas),
                self.assertRaisesRegex(ValueError, "held area-context"),
            ):
                sfl.load_silver_schemas(ROOT)
        schemas = sfl.load_silver_schemas(ROOT)
        del schemas["area_context"]["tables"]["seifa"]
        with (
            mock.patch.object(sfl, "_load_json_object", return_value=schemas),
            self.assertRaisesRegex(ValueError, "held area-context"),
        ):
            sfl.load_silver_schemas(ROOT)

    def test_area_context_requires_table_records_and_string_geography(self) -> None:
        schemas = sfl.load_silver_schemas(ROOT)
        schemas["area_context"]["tables"]["population"] = []
        with (
            mock.patch.object(sfl, "_load_json_object", return_value=schemas),
            self.assertRaisesRegex(ValueError, "area-context table descriptor"),
        ):
            sfl.load_silver_schemas(ROOT)
        schemas = sfl.load_silver_schemas(ROOT)
        schemas["area_context"]["tables"]["population"]["column_types"]["geography_code"] = "int64"
        with (
            mock.patch.object(sfl, "_load_json_object", return_value=schemas),
            self.assertRaisesRegex(ValueError, "area-context geography code"),
        ):
            sfl.load_silver_schemas(ROOT)

    def test_validate_silver_record_happy_and_error_paths(self) -> None:
        schemas = sfl.load_silver_schemas(ROOT)
        valid_rec = {
            "dataset_id": "gse97362",
            "sample_id": "gsm001",
            "probe_id": "cg000001",
            "beta_value": 0.42,
            "gene_symbol": "KMT2D",
        }
        sfl.validate_silver_record("methylation", valid_rec, schemas)
        for number in (True, -0.1, 1.01, "0.42", float("nan"), float("inf")):
            with self.subTest(number=number), self.assertRaises(ValueError):
                sfl.validate_silver_record(
                    "methylation", {**valid_rec, "beta_value": number}, schemas
                )
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            sfl.validate_silver_record("methylation", {**valid_rec, "extra": [1]}, schemas)

        with self.assertRaisesRegex(ValueError, "Unsupported Silver modality"):
            sfl.validate_silver_record("unknown_mod", valid_rec, schemas)

        with self.assertRaisesRegex(ValueError, "forbidden"):
            sfl.validate_silver_record("methylation", {**valid_rec, "raw_matrix": [[1.0]]}, schemas)

        with self.assertRaisesRegex(ValueError, "Missing required"):
            sfl.validate_silver_record("methylation", {"dataset_id": "gse97362"}, schemas)

        with self.assertRaisesRegex(ValueError, "non-empty string"):
            sfl.validate_silver_record("methylation", {**valid_rec, "gene_symbol": "  "}, schemas)

    def test_scalar_contracts_and_commit_bound_queries(self):
        schemas = sfl.load_silver_schemas()
        row = dict(dataset_id="a", cohort_id="b", phenotype_id="c", denominator=2, count=0)
        sfl.validate_silver_record("clinical_aggregate", row, schemas)
        for invalid in (False, 1.5, 3, -1, 2**63):
            with self.assertRaises(ValueError):
                sfl.validate_silver_record("clinical_aggregate", {**row, "count": invalid}, schemas)
        for columns in (["undefined"], ["dataset_id", "dataset_id"]):
            with self.assertRaises(ValueError):
                sfl.table_types({"columns": columns}, "columns", schemas)
        with self.assertRaisesRegex(ValueError, "boolean"):
            sfl.validate_silver_record(
                "proteomics",
                dict(dataset_id="a", sample_id="b", taxon_id="c", venom_gland_flag=1),
                schemas,
                table="sample_metadata_columns",
            )
        rev = "a" * 40
        query = sfl.pinned_feature_query("methylation", "synthetic", rev)
        self.assertIn(f"@{rev}/silver/methylation/synthetic/features.parquet", query)
        self.assertTrue(query.endswith("LIMIT 100"))
        for args in (("m", "x", "main"), ("m", "a/b", rev), ("x'", "b", rev)):
            with self.assertRaises(ValueError):
                sfl.pinned_feature_query(*args)

    def test_received_aihw_projection_preserves_scope_and_unmapped_entities(self) -> None:
        normalized = sfl.aihw_silver_tables(ROOT)
        self.assertEqual(normalized["source"]["sha256"], sfl.AIHW_SHA256)
        self.assertEqual(normalized["source"]["revision"], sfl.AIHW_HUB_REVISION)
        self.assertEqual(normalized["source_cell_count"], 1366)
        self.assertEqual(normalized["suppression_literals_preserved"], 25)
        self.assertFalse(normalized["publication_verified"])
        self.assertFalse(normalized["scientific_admission"])
        self.assertEqual(
            normalized["other_modalities"],
            {
                name: "held_no_selected_source_contract"
                for name in (
                    "expression",
                    "glycomics",
                    "methylation",
                    "pgx_reference",
                    "proteomics",
                )
            },
        )
        tables = normalized["tables"]
        features, mappings = tables["features"], tables["feature_entity_map"]
        self.assertEqual(len(features), 12)
        self.assertEqual(sum(row["count"] for row in features), 2887)
        self.assertTrue(all(row["denominator"] == 2887 for row in features))
        self.assertEqual(
            {row["phenotype_id"] for row in features},
            {row["phenotype_id"] for row in mappings},
        )
        self.assertTrue(all(row["entity_id"] is None for row in mappings))
        self.assertTrue(
            all(row["mapping_status"] == "held_no_reviewed_ontology_mapping" for row in mappings)
        )
        self.assertTrue(all(row["source_sha256"] == sfl.AIHW_SHA256 for row in mappings))
        self.assertEqual(len(tables["sample_metadata"]), 1)
        self.assertIsNone(tables["sample_metadata"][0]["taxon_id"])
        self.assertIn("not unique people", tables["sample_metadata"][0]["outcome_scope"])
        # A source-native administrative category is never silently converted to HPO.
        self.assertTrue(all(row["phenotype_id"].startswith("AIHW:Table7:C") for row in mappings))

    def test_aihw_requires_exact_received_inputs_and_qualified_reader(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in (
                sfl.AIHW_SOURCE,
                sfl.AIHW_RELEASE + "/manifest.json",
                sfl.AIHW_RELEASE + "/NOTICE.md",
                sfl.SCHEMAS_PATH,
            ):
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
            self.assertEqual(sfl.aihw_silver_tables(root), sfl.aihw_silver_tables(ROOT))
            source = root / sfl.AIHW_SOURCE
            original = source.read_bytes()
            source.write_bytes(original + b"\n")
            with self.assertRaisesRegex(ValueError, "identity changed"):
                sfl.aihw_silver_tables(root)
            source.unlink()
            with self.assertRaisesRegex(ValueError, "Missing exact"):
                sfl.aihw_silver_tables(root)
            source.symlink_to(ROOT / sfl.AIHW_SOURCE)
            with self.assertRaisesRegex(ValueError, "Missing exact"):
                sfl.aihw_silver_tables(root)
        with mock.patch.object(sfl, "V01_READER_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "reader changed"):
                sfl.aihw_silver_tables(ROOT)

    def test_nullable_mappings_do_not_relax_other_fields(self) -> None:
        schemas = sfl.load_silver_schemas(ROOT)
        row = sfl.aihw_silver_tables(ROOT)["tables"]["feature_entity_map"][0]
        sfl.validate_silver_record("clinical_aggregate", row, schemas, table="feature_map_columns")
        for column in ("dataset_id", "phenotype_id", "mapping_status", "source_sha256"):
            with (
                self.subTest(column=column),
                self.assertRaisesRegex(ValueError, "Missing required"),
            ):
                sfl.validate_silver_record(
                    "clinical_aggregate",
                    {**row, column: None},
                    schemas,
                    table="feature_map_columns",
                )
        for invalid in (["entity_id"], {"columns": ["missing"]}, {"columns": ["entity_id"] * 2}):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "nullable"):
                sfl.table_types(
                    {"columns": ["entity_id"], "nullable_columns": invalid}, "columns", schemas
                )

    def test_proteomics_nullable_uniprot_accession_only(self) -> None:
        schemas = sfl.load_silver_schemas(ROOT)
        row = {
            "dataset_id": "bothrops_atrox_pntd0008299",
            "sample_id": "BATX_3",
            "peptide_id": "BATXCRISP1",
            "intensity": 101.36765888978279,
            "uniprot_accession": None,
        }
        sfl.validate_silver_record("proteomics", row, schemas, table="required_columns")
        sfl.validate_silver_record(
            "proteomics", {**row, "uniprot_accession": "P00001"}, schemas, table="required_columns"
        )
        for column in ("dataset_id", "sample_id", "peptide_id", "intensity"):
            with (
                self.subTest(column=column),
                self.assertRaisesRegex(ValueError, "Missing required"),
            ):
                sfl.validate_silver_record(
                    "proteomics", {**row, column: None}, schemas, table="required_columns"
                )
            missing = {k: v for k, v in row.items() if k != column}
            with (
                self.subTest(missing=column),
                self.assertRaisesRegex(ValueError, "Missing required"),
            ):
                sfl.validate_silver_record("proteomics", missing, schemas, table="required_columns")

    def test_cli_and_malformed_schema_branches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "silver-plan.json"
            self.assertEqual(sfl.main(["audit", "--root", str(ROOT)]), 0)
            self.assertEqual(sfl.main(["plan", "--root", str(ROOT), "--out", str(out_file)]), 0)
            self.assertTrue(out_file.is_file())
            self.assertEqual(sfl.main(["audit", "--root", str(Path(tmp) / "missing")]), 1)

            bad_root = Path(tmp) / "bad_repo"
            (bad_root / "research/registries").mkdir(parents=True)
            (bad_root / "research/registries/silver-layer-schemas.json").write_text(
                "[]", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "object"):
                sfl.load_silver_schemas(bad_root)

            (bad_root / "research/registries/silver-layer-schemas.json").write_text(
                json.dumps({"schema_version": 2}), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "schema_version"):
                sfl.load_silver_schemas(bad_root)

            (bad_root / "research/registries/silver-layer-schemas.json").write_text(
                json.dumps({"schema_version": 1, "hub_repository": ""}), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "structure"):
                sfl.load_silver_schemas(bad_root)

            (bad_root / "research/registries/silver-layer-schemas.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "hub_repository": "edithatogo/rare-omics-atlas",
                        "uri_template": "hf://{hub_repository}",
                        "duckdb_read_template": "SELECT 1",
                        "modalities": {"m": "bad"},
                        "anchor_ontologies": {"gene": ["HGNC"]},
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Invalid modality spec"):
                sfl.load_silver_schemas(bad_root)

            (bad_root / "research/registries/silver-layer-schemas.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "hub_repository": "edithatogo/rare-omics-atlas",
                        "uri_template": "hf://{hub_repository}",
                        "duckdb_read_template": "SELECT 1",
                        "modalities": {
                            "m": {
                                "required_columns": ["dataset_id"],
                                "sample_metadata_columns": ["dataset_id"],
                                "feature_id_column": "dataset_id",
                                "anchor_entity_type": "gene",
                                "embed_raw_matrix_in_graph": True,
                            }
                        },
                        "anchor_ontologies": {"gene": ["HGNC"]},
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "contract"):
                sfl.load_silver_schemas(bad_root)

            # Plan hub mismatch branch
            fake = Path(tmp) / "fake_repo"
            shutil.copytree(ROOT / "research/registries", fake / "research/registries")
            shutil.copytree(ROOT / "research/experiments", fake / "research/experiments")
            shutil.copytree(
                ROOT / "research/qualification/envenomation-archive-2026-12-18",
                fake / "research/qualification/envenomation-archive-2026-12-18",
            )
            catalogue_path = "research/releases/2026-12-18-envenomation-omics-intake/sources.json"
            (fake / catalogue_path).parent.mkdir(parents=True)
            shutil.copyfile(ROOT / catalogue_path, fake / catalogue_path)
            # The current coverage also binds reviewed evidence outside its own directory.
            archive = sfl.dbi.archive
            _, coverage_evidence = archive.read_coverage(
                ROOT,
                (ROOT / archive.CATALOGUE_PATH).read_bytes(),
                (ROOT / archive.COVERAGE_PATH).read_bytes(),
            )
            for relative in sorted(coverage_evidence):
                target = fake / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
            shutil.copytree(ROOT / "conductor/work-packages", fake / "conductor/work-packages")
            # Exercise all 5 inferred modalities + reference fallback
            (fake / "research/registries/silver-layer-schemas.json").write_text(
                (ROOT / "research/registries/silver-layer-schemas.json").read_text(
                    encoding="utf-8"
                ),
                encoding="utf-8",
            )
            (fake / "research/experiments/source-dispositions.json").write_text(
                json.dumps(
                    {
                        "datasets": [
                            {"accession": "DS-METH", "modality": "methylation 450k"},
                            {"accession": "DS-RNA", "modality": "RNA-seq transcriptomics"},
                            {"accession": "DS-VENOM", "modality": "venom proteomics"},
                            {"accession": "DS-CLIN", "modality": "clinical envenomation"},
                            {"accession": "DS-PGX", "modality": "CPIC pharmacogenomics"},
                            {"accession": "DS-UNRESOLVED", "source_context": "unspecified"},
                        ],
                        "additional_sources": [],
                    }
                ),
                encoding="utf-8",
            )
            multi_plan = sfl.plan_silver_layers(fake)
            self.assertIn("DS-UNRESOLVED", multi_plan["unresolved_datasets"])
            self.assertGreaterEqual(multi_plan["table_count"], 5)
            dispositions = fake / "research/experiments/source-dispositions.json"
            original = dispositions.read_text()
            duplicate = json.loads(original)
            duplicate["datasets"].append({"accession": "DS_METH", "modality": "methylation"})
            dispositions.write_text(json.dumps(duplicate))
            with self.assertRaisesRegex(ValueError, "Ambiguous"):
                sfl.plan_silver_layers(fake)
            dispositions.write_text(original)
            self.assertEqual(
                set(multi_plan["modality_counts"].keys()),
                {
                    "methylation",
                    "expression",
                    "proteomics",
                    "clinical_aggregate",
                    "pgx_reference",
                },
            )

            s_path = fake / "research/registries/silver-layer-schemas.json"
            s_data: dict[str, Any] = json.loads(s_path.read_text(encoding="utf-8"))
            s_data["hub_repository"] = "other/hub"
            s_path.write_text(json.dumps(s_data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "disagrees"):
                sfl.plan_silver_layers(fake)


if __name__ == "__main__":
    unittest.main()
