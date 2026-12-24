"""Hosted qualification of invented glycomics tables only; no source acquisition."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import silver_feature_lake as silver  # noqa: E402


def qualify():
    revision = os.environ.get("GITHUB_SHA", "")
    checkout = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or not re.fullmatch(r"[0-9a-f]{40}", revision)
        or checkout != revision
    ):
        raise ValueError("Expected exact GitHub Actions checkout")

    schemas = silver.load_silver_schemas(ROOT)
    spec = schemas["modalities"]["glycomics"]
    # Invented identifiers deliberately overlap across the two datasets.
    # Values and units are test literals, not biological measurements.
    tables = {
        "features": (
            "required_columns",
            [
                ("fixture_a", "sample_a", "feature_a", 0.0, "relative_unit", "observed"),
                ("fixture_a", "sample_a", "feature_b", None, "relative_unit",
                 "below_quantification"),
                ("fixture_b", "sample_a", "feature_a", 7.0, "concentration_unit",
                 "observed"),
                ("fixture_b", "sample_a", "feature_b", None, "concentration_unit",
                 "not_reported"),
            ],
        ),
        "sample_metadata": (
            "sample_metadata_columns",
            [
                ("fixture_a", "sample_a", None, "group_a", "platform_a", None),
                ("fixture_b", "sample_a", "tissue_b", None, "platform_b", "batch_b"),
            ],
        ),
        "feature_entity_map": (
            "feature_map_columns",
            [
                ("fixture_a", "feature_a", "label_a", "invented composition",
                 None, None, "composition_only", None, "unmapped"),
                ("fixture_a", "feature_b", "label_b", None, None, None,
                 "unresolved", None, "ambiguous"),
                ("fixture_b", "feature_a", "label_c", None, "invented structure",
                 "source_literal", "structure_reported", None, "unmapped"),
                ("fixture_b", "feature_b", "label_d", "another invented composition",
                 None, None, "composition_only", None, "unmapped"),
            ],
        ),
    }
    evidence = {}
    with tempfile.TemporaryDirectory() as directory, duckdb.connect() as db:
        for name, (contract, values) in tables.items():
            types = silver.table_types(spec, contract, schemas)
            nullable = spec.get("nullable_columns", {}).get(contract, [])
            rows = [dict(zip(types, row, strict=True)) for row in values]
            for row in rows:
                silver.validate_silver_record("glycomics", row, schemas, table=contract)
            schema = pa.schema([
                pa.field(col, pa.type_for_alias(kind), nullable=col in nullable)
                for col, kind in types.items()
            ])
            path = Path(directory) / (name + ".parquet")
            pq.write_table(pa.Table.from_pylist(rows, schema), path, compression="zstd")
            restored = pq.read_table(path)
            if restored.schema != schema or restored.to_pylist() != rows:
                raise ValueError(f"Glycomics typed round trip changed {name}")
            db.read_parquet(str(path)).create_view(name)
            evidence[name] = {
                "column_types": types,
                "nullable_columns": nullable,
                "rows": len(rows),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "size_bytes": path.stat().st_size,
            }
        joined = db.execute(
            """
            SELECT f.dataset_id, f.sample_id, f.glycan_feature_id, f.glycan_value,
                   f.glycan_unit, f.observation_status, s.platform,
                   m.glycan_resolution, m.mapping_status, m.entity_id
            FROM features f
            JOIN sample_metadata s USING (dataset_id, sample_id)
            JOIN feature_entity_map m USING (dataset_id, glycan_feature_id)
            ORDER BY f.dataset_id, f.sample_id, f.glycan_feature_id
            """
        ).fetchall()
        expected = [
            ("fixture_a", "sample_a", "feature_a", 0.0, "relative_unit", "observed",
             "platform_a", "composition_only", "unmapped", None),
            ("fixture_a", "sample_a", "feature_b", None, "relative_unit",
             "below_quantification", "platform_a", "unresolved", "ambiguous", None),
            ("fixture_b", "sample_a", "feature_a", 7.0, "concentration_unit", "observed",
             "platform_b", "structure_reported", "unmapped", None),
            ("fixture_b", "sample_a", "feature_b", None, "concentration_unit",
             "not_reported", "platform_b", "composition_only", "unmapped", None),
        ]
        if joined != expected:
            raise ValueError("Glycomics join lost, multiplied or mislinked invented rows")
    return {
        "schema_version": 1,
        "scope": "synthetic_glycomics_only",
        "source_revision": revision,
        "schema_sha256": hashlib.sha256((ROOT / silver.SCHEMAS_PATH).read_bytes()).hexdigest(),
        "validator_sha256": hashlib.sha256(Path(silver.__file__).read_bytes()).hexdigest(),
        "qualifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "pyarrow": pa.__version__,
        "duckdb": duckdb.__version__,
        "tables": evidence,
        "joined_rows": len(joined),
        "synthetic_dataset_count": 2,
        "publication_verified": False,
        "remote_read_verified": False,
        "scientific_admission": False,
    }


if __name__ == "__main__":
    print(json.dumps(qualify(), sort_keys=True, indent=2, allow_nan=False))
