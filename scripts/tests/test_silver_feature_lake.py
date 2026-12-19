#!/usr/bin/env python3
"""Tests for scripts/silver_feature_lake.py."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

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
