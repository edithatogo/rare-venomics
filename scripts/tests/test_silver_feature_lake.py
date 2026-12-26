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

    def test_received_methylation_has_immutable_cell_line_and_index_only(self) -> None:
        result = sfl.plan_silver_layers(ROOT)
        received = result["received_methylation"]
        self.assertEqual(received["hub_revision"], "e1ed5656abb5892102b2dc56f1bd9d7a497017cb")
        self.assertEqual(
            received["normalization_id"],
            "e3dc8fe686638211a99181445e7846890d65905f782a8aee62bbf1d3b7231db2",
        )
        self.assertEqual(received["dataset_id"], "GSE299394")
        self.assertEqual(received["source_index_rows"], 50)
        self.assertEqual(
            received["source_sha256"],
            "f49d39854f7560a194aef5c1e46f28ef06f804b1e79e70a2694cb21f0e2d37db",
        )
        self.assertEqual(received["status"], "historical_publication_verified")
        self.assertEqual(received["technical_keys"], 17)
        self.assertEqual(received["joined_rows"], 13922864)
        self.assertTrue(received["publication_verified"])
        self.assertTrue(received["remote_read_verified"])
        self.assertFalse(received["participant_measurements"])
        self.assertFalse(received["scientific_admission"])
        self.assertFalse(received["fresh_execution"])
        self.assertEqual(received["biological_mapping"], "unmapped")
        self.assertEqual(len(received["objects"]), 8)
        prefix = f"hf://datasets/edithatogo/rare-omics-atlas@{received['hub_revision']}/silver/methylation"
        self.assertEqual(
            received["notice_uri"], f"{prefix}/gse299394/{received['normalization_id']}/NOTICE.md"
        )
        names = ("features", "sample_metadata", "feature_entity_map", "source_index")
        self.assertEqual(set(received["table_uris"]), set(names))
        for name in names:
            directory = "source_index" if name == "source_index" else "gse299394"
            self.assertEqual(
                received["table_uris"][name],
                f"{prefix}/{directory}/{received['normalization_id']}/{name}.parquet",
            )
        self.assertTrue(all(not t["publication_verified"] for t in result["tables"]))
        self.assertEqual(result["received_public_aggregate"], sfl.received_public_aggregate(ROOT))

    def test_received_methylation_rejects_changed_or_linked_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIsNone(sfl.received_methylation(root))
            receipt = root / sfl.METHYLATION_RECEIPT
            receipt.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "receipt identity"):
                sfl.received_methylation(root)
            receipt.rmdir()
            receipt.symlink_to(ROOT / sfl.METHYLATION_RECEIPT)
            with self.assertRaisesRegex(ValueError, "receipt identity"):
                sfl.received_methylation(root)
            receipt.unlink()
            shutil.copyfile(ROOT / sfl.METHYLATION_RECEIPT, receipt)
            self.assertEqual(sfl.received_methylation(root), sfl.received_methylation(ROOT))
            changed = json.loads(receipt.read_bytes())
            changed["publication"]["participant_measurements"] = True
            receipt.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, "receipt identity"):
                sfl.received_methylation(root)

    def test_methylation_remote_evidence_binds_all_eight_objects(self) -> None:
        path = ROOT / sfl.METHYLATION_RECEIPT
        receipt = json.loads(path.read_bytes())
        record = sfl.received_methylation(ROOT)
        self.assertIsNotNone(record)
        profile = json.loads(path.with_name("normalization.json").read_bytes())
        pub = receipt["publication"]
        self.assertEqual(receipt["workflow_run"]["head_sha"], pub["source_revision"])
        self.assertEqual(receipt["workflow_run"]["target"], "hosted-methylation")
        self.assertEqual(receipt["workflow_run"]["conclusion"], "success")
        self.assertEqual(pub["strict_gate"]["status"], "passed")
        self.assertEqual(pub["strict_gate"]["source_revision"], pub["source_revision"])
        self.assertEqual(pub["strict_gate"]["strict_conclusion"], "success")
        self.assertEqual(pub["status"], "published_verified")
        self.assertEqual(pub["hub_commit"], record["hub_revision"])
        self.assertFalse(pub["participant_measurements"])
        self.assertFalse(pub["scientific_admission"])
        self.assertEqual(pub["remote_qualification"]["actual_object_bytes_verified"], 8)
        self.assertEqual(pub["local_query"], profile["query"])
        self.assertEqual(record["query"], profile["query"])
        self.assertEqual(record["source_sha256"], profile["source_sha256"])
        self.assertEqual(record["source_channels"], profile["contract"]["channel_units"])
        for key in ("sample_key", "probe_key"):
            self.assertEqual(record[key], profile["contract"][key])
        expected = {obj["path_in_repo"]: obj for obj in record["objects"]}
        remote = {obj["path_in_repo"]: obj for obj in pub["remote_objects"]}
        self.assertEqual(len(remote), 8)
        self.assertEqual(len(pub["remote_objects"]), 8)
        self.assertEqual(remote.keys(), expected.keys())
        for key, obj in expected.items():
            self.assertEqual(remote[key]["observed_hash"], obj["sha256"])
            self.assertEqual(remote[key]["local_sha256"], obj["sha256"])
            self.assertEqual(remote[key]["size_bytes"], obj["size_bytes"])
            self.assertEqual(remote[key]["status"], "verified")
            filename = Path(key).name
            if filename in profile["files"]:
                self.assertEqual(obj["sha256"], profile["files"][filename]["sha256"])
            elif filename == "normalization.json":
                self.assertEqual(obj["sha256"], record["normalization_id"])
            else:
                self.assertIn(filename, ("manifest.json", "provenance.json"))
        profile_path = path.with_name("normalization.json")
        self.assertEqual(
            hashlib.sha256(profile_path.read_bytes()).hexdigest(), pub["normalization_id"]
        )
        self.assertEqual(pub["release_id"], "silver-methylation-" + pub["normalization_id"][:32])
        controls = {
            f"releases/{pub['release_id']}/{name}.json" for name in ("manifest", "provenance")
        }
        uris = {v.split(record["hub_revision"] + "/", 1)[1] for v in record["table_uris"].values()}
        uris.add(record["notice_uri"].split(record["hub_revision"] + "/", 1)[1])
        uris.add(f"silver/methylation/gse299394/{pub['normalization_id']}/normalization.json")
        self.assertEqual(set(expected), uris | controls)
        self.assertEqual(
            pub["strict_gate"]["strict_run_id"], receipt["release_source"]["strict_push"]["id"]
        )
        again = receipt["replay"]
        self.assertEqual(again["status"], "already_published_verified")
        self.assertEqual(again["dry_run_status"], "already_published_verified")
        self.assertTrue(again["identical_objects_and_verification"])
        self.assertFalse(again["new_hub_commit"])
        self.assertEqual(
            again["remote_qualification"]["hub_revision"], again["hub_verified_revision"]
        )
        self.assertEqual(again["remote_qualification"]["query"], record["query"])
        self.assertEqual(again["release_id"], pub["release_id"])
        self.assertEqual(again["workflow_run"]["conclusion"], "success")
        self.assertNotEqual(again["workflow_run"]["id"], receipt["workflow_run"]["id"])
        self.assertNotEqual(again["artifact"]["id"], receipt["artifact"]["id"])

    def test_methylation_replay_reconstructs_original_receipt_bytes(self) -> None:
        proof = json.loads((ROOT / sfl.METHYLATION_RECEIPT).read_bytes())
        first = proof["publication"]
        again = proof["replay"]
        # Rebuild both dry checks and the second publisher record from the
        # original object list. The repeat verified an occupied destination.
        initial = {
            key: value
            for key, value in first.items()
            if key
            not in {
                "hub_commit",
                "hub_commit_url",
                "remote_objects",
                "remote_qualification",
                "strict_gate",
                "dry_receipt_sha256",
            }
        }
        initial["status"] = proof["dry_run_status"]
        repeated = {
            **initial,
            "status": again["dry_run_status"],
            "hub_parent_commit": again["hub_verified_revision"],
            "hub_verified_revision": again["hub_verified_revision"],
            "remote_objects": first["remote_objects"],
            "remote_qualification": again["remote_qualification"],
        }
        replay = {
            **repeated,
            "status": again["status"],
            "dry_receipt_sha256": again["dry_receipt_sha256"],
            "strict_gate": again["strict_gate"],
        }
        for record, dry, write in ((proof, initial, first), (again, repeated, replay)):
            for filename, content, pin in [
                ("dry-run.json", dry, write["dry_receipt_sha256"]),
                ("publication.json", write, record["publication_receipt_sha256"]),
            ]:
                encoded = (
                    json.dumps(content, sort_keys=True, indent=2, allow_nan=False) + "\n"
                ).encode()
                self.assertEqual(hashlib.sha256(encoded).hexdigest(), pin)
                self.assertEqual(record["artifact"]["members_sha256"][filename], pin)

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
