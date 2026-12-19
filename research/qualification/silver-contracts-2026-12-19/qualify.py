"""Exercise the Silver contract with invented rows and emit aggregate evidence only."""

import hashlib
import json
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
    schemas = silver.load_silver_schemas()
    spec = schemas["modalities"]["methylation"]
    tables = {
        "features": (
            "required_columns",
            [
                ("synthetic", "sample_a", "probe_a", 0.0, "GENE_A"),
                ("synthetic", "sample_b", "probe_a", 1.0, "GENE_A"),
            ],
        ),
        "sample_metadata": (
            "sample_metadata_columns",
            [
                ("synthetic", "sample_a", "tissue_a", "group_a", "batch_a"),
                ("synthetic", "sample_b", "tissue_a", "group_b", "batch_a"),
            ],
        ),
        "feature_entity_map": (
            "feature_map_columns",
            [
                ("synthetic", "probe_a", "build_a", "confirmed", "entity_a", "GENE_A"),
                ("synthetic", "probe_a", "build_a", "uncertain", "entity_b", "GENE_A"),
                ("synthetic", "probe_a", "build_b", "confirmed", "entity_c", "GENE_A"),
            ],
        ),
    }
    evidence = {}
    with tempfile.TemporaryDirectory() as directory, duckdb.connect() as db:
        for name, (table, values) in tables.items():
            types = silver.table_types(spec, table, schemas)
            rows = [dict(zip(types, row, strict=True)) for row in values]
            for row in rows:
                silver.validate_silver_record("methylation", row, schemas, table=table)
            schema = pa.schema(
                [
                    pa.field(col, pa.type_for_alias(kind), nullable=False)
                    for col, kind in types.items()
                ]
            )
            path = Path(directory) / (name + ".parquet")
            pq.write_table(pa.Table.from_pylist(rows, schema), path, compression="zstd")
            restored = pq.read_table(path)
            if restored.schema != schema or restored.to_pylist() != rows:
                raise ValueError(f"Silver round trip changed {name}")
            db.read_parquet(str(path)).create_view(name)
            evidence[name] = {
                "columns": types,
                "rows": len(rows),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        joined = db.execute(
            """
            SELECT sample_id, entity_id, beta_value FROM features
            JOIN sample_metadata USING (dataset_id, sample_id)
            JOIN feature_entity_map USING (dataset_id, probe_id, gene_symbol)
            WHERE genome_build = ? AND mapping_status = 'confirmed'
            ORDER BY sample_id LIMIT 3
        """,
            ["build_a"],
        ).fetchall()
        if joined != [("sample_a", "entity_a", 0.0), ("sample_b", "entity_a", 1.0)]:
            raise ValueError("Silver join lost, multiplied or mislinked a synthetic observation")
    return {
        "scope": "synthetic_methylation_only",
        "pyarrow": pa.__version__,
        "duckdb": duckdb.__version__,
        "tables": evidence,
        "joined_rows": len(joined),
        "publication": False,
        "remote_read_verified": False,
        "scientific_admission": False,
    }


if __name__ == "__main__":
    print(json.dumps(qualify(), sort_keys=True, indent=2))
