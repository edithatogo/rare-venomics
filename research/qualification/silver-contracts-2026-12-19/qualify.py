"""Qualify synthetic contracts and the fixed, previously received AIHW aggregate projection."""

import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tools/hf-release"))
import publisher  # noqa: E402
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


TABLE_CONTRACTS = {
    "features": "required_columns",
    "sample_metadata": "sample_metadata_columns",
    "feature_entity_map": "feature_map_columns",
}
GENERATED_FILES = (
    "features.parquet",
    "sample_metadata.parquet",
    "feature_entity_map.parquet",
    "source-cells.csv",
    "NOTICE.md",
    "normalization.json",
)
MAX_OBJECT_BYTES = 128 * 1024
MAX_RELEASE_BYTES = 256 * 1024
JOIN_SQL = """
    SELECT phenotype_id, count, denominator, entity_id, mapping_status
    FROM features JOIN sample_metadata USING (dataset_id, cohort_id)
    JOIN feature_entity_map USING (dataset_id, phenotype_id)
    ORDER BY phenotype_id LIMIT 13
"""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def write_json(path, value):
    with path.open("xb") as stream:
        stream.write(json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n")


def expected_join(normalized):
    maps = {row["phenotype_id"]: row for row in normalized["tables"]["feature_entity_map"]}
    return [
        (row["phenotype_id"], row["count"], row["denominator"],
         maps[row["phenotype_id"]]["entity_id"], maps[row["phenotype_id"]]["mapping_status"])
        for row in sorted(normalized["tables"]["features"], key=lambda row: row["phenotype_id"])
    ]


def generate(root: Path, output_dir: Path, source_revision: str) -> dict:
    """Create a fixed six-object candidate; only the existing trusted publisher may upload it."""
    if not re.fullmatch(r"[0-9a-f]{40}", source_revision):
        raise ValueError("Expected exact source revision")
    normalized = silver.aihw_silver_tables(root)
    schemas = silver.load_silver_schemas(root)
    spec = schemas["modalities"]["clinical_aggregate"]
    basis = {
        "schema_version": 1,
        "source_revision": source_revision,
        "source": normalized["source"],
        "source_manifest_sha256": normalized["source_manifest_sha256"],
        "source_notice_sha256": normalized["source_notice_sha256"],
        "schema_sha256": hashlib.sha256((root / silver.SCHEMAS_PATH).read_bytes()).hexdigest(),
        "adapter_sha256": hashlib.sha256(Path(silver.__file__).read_bytes()).hexdigest(),
        "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "qualified_reader_sha256": normalized["qualified_reader_sha256"],
        "pyarrow": pa.__version__,
        "duckdb": duckdb.__version__,
        "parameters": {"projection": "AIHW_Table7_exclusive_12_categories", "parquet_compression": "zstd"},
    }
    normalization_id = hashlib.sha256(canonical(basis)).hexdigest()
    prefix = f"silver/clinical_aggregate/{silver.AIHW_DATASET}/{normalization_id}"
    output_dir.mkdir(parents=True, exist_ok=False)
    evidence = {}
    with duckdb.connect() as db:
        for name, contract in TABLE_CONTRACTS.items():
            types = silver.table_types(spec, contract, schemas)
            nullable = spec.get("nullable_columns", {}).get(contract, [])
            rows = normalized["tables"][name]
            schema = pa.schema([
                pa.field(col, pa.type_for_alias(kind), nullable=col in nullable)
                for col, kind in types.items()
            ])
            path = output_dir / f"{name}.parquet"
            pq.write_table(pa.Table.from_pylist(rows, schema), path, compression="zstd")
            restored = pq.read_table(path)
            if restored.schema != schema or restored.to_pylist() != rows:
                raise ValueError(f"AIHW typed round trip changed {name}")
            db.read_parquet(str(path)).create_view(name)
            evidence[name] = {
                "rows": len(rows),
                "column_types": types,
                "nullable_columns": nullable,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "size_bytes": path.stat().st_size,
            }
        joined = db.execute(JOIN_SQL).fetchall()
    if joined != expected_join(normalized):
        raise ValueError("AIHW join lost, multiplied or incorrectly mapped source categories")
    for name, source in (
        ("source-cells.csv", silver.AIHW_SOURCE),
        ("NOTICE.md", silver.AIHW_RELEASE + "/NOTICE.md"),
    ):
        with (output_dir / name).open("xb") as stream:
            stream.write((root / source).read_bytes())
    qualification = {
        "scope": normalized["scope"],
        "source_cell_count": normalized["source_cell_count"],
        "suppression_literals_preserved": normalized["suppression_literals_preserved"],
        "selected_feature_count": normalized["selected_feature_count"],
        "published_denominator": normalized["published_denominator"],
        "unit": normalized["unit"],
        "identifier_namespace": normalized["identifier_namespace"],
        "biological_mapping": normalized["biological_mapping"],
        "other_modalities": normalized["other_modalities"],
        "joined_rows": len(joined),
        "tables": evidence,
        "publication_verified": False,
        "remote_read_verified": False,
        "scientific_admission": False,
    }
    write_json(output_dir / "normalization.json", {
        "normalization_id": normalization_id, "identity_basis": basis, **qualification,
    })
    objects = []
    for name in GENERATED_FILES:
        path = output_dir / name
        size = path.stat().st_size
        if not 0 < size <= MAX_OBJECT_BYTES:
            raise ValueError("AIHW candidate exceeds fixed small-object bound")
        objects.append({
            "kind": "retained_artifact",
            "source_path": name,
            "path_in_repo": f"{prefix}/{name}",
            "size_bytes": size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "redistribution_basis": normalized["redistribution_basis"],
        })
    if sum(item["size_bytes"] for item in objects) > MAX_RELEASE_BYTES:
        raise ValueError("AIHW candidate exceeds fixed release bound")
    manifest = {
        "schema_version": 1,
        "repo_id": publisher.HUB_REPOSITORY,
        "source_repository": publisher.REPOSITORY,
        "release_id": f"silver-aihw-{normalization_id[:32]}",
        "objects": objects,
    }
    write_json(output_dir / "manifest.json", manifest)
    manifest_bytes = (output_dir / "manifest.json").read_bytes()
    payloads = publisher.prepare(
        publisher.read_manifest(manifest_bytes), manifest_bytes,
        output_dir, output_dir, False, source_revision,
    )
    return {
        "manifest": manifest,
        "normalization_id": normalization_id,
        "output_dir": str(output_dir),
        "qualification": qualification,
        "prepared_payload_count": len(payloads),
        "publication_verified": False,
        "scientific_admission": False,
    }


def qualify_remote(candidate: dict, hub_revision: str, root: Path = ROOT) -> dict:
    """Read only fixed, regenerated small objects at an exact public Hub commit."""
    from huggingface_hub import HfApi

    if not re.fullmatch(r"[0-9a-f]{40}", hub_revision):
        raise ValueError("Expected exact immutable Hub revision")
    output_dir = Path(candidate["output_dir"])
    manifest_bytes = (output_dir / "manifest.json").read_bytes()
    manifest = publisher.read_manifest(manifest_bytes)
    if manifest != candidate["manifest"]:
        raise ValueError("Candidate manifest changed before remote qualification")
    expected_names = list(GENERATED_FILES)
    if [obj["source_path"] for obj in manifest["objects"]] != expected_names:
        raise ValueError("Unexpected AIHW publication family")
    if any(not 0 < obj["size_bytes"] <= MAX_OBJECT_BYTES for obj in manifest["objects"]):
        raise ValueError("AIHW remote object exceeds bounded qualification")
    if sum(obj["size_bytes"] for obj in manifest["objects"]) > MAX_RELEASE_BYTES:
        raise ValueError("AIHW remote release exceeds bounded qualification")
    payloads = [publisher.verify_file(output_dir / obj["source_path"], obj) for obj in manifest["objects"]]
    observed = publisher.verify_remote(HfApi(token=False), manifest["repo_id"], hub_revision, payloads)
    # Also read every fixed small object, including LFS-backed files, to prove actual bytes.
    for payload in payloads:
        path = publisher.public_download(manifest["repo_id"], payload.path_in_repo, hub_revision)
        with path.open("rb") as stream:
            raw = stream.read(payload.size_bytes + 1)
        if len(raw) != payload.size_bytes or hashlib.sha256(raw).hexdigest() != payload.sha256:
            raise ValueError("AIHW remote bytes differ from the qualified candidate")
    urls = {}
    with duckdb.connect() as db:
        db.execute("INSTALL httpfs")
        db.execute("LOAD httpfs")
        db.execute("SET http_timeout=30")
        for obj in manifest["objects"]:
            name = Path(obj["source_path"]).stem
            if name not in TABLE_CONTRACTS:
                continue
            url = f"https://huggingface.co/datasets/{manifest['repo_id']}/resolve/{hub_revision}/{obj['path_in_repo']}"
            urls[name] = url
            db.read_parquet(url).create_view(name)
        joined = db.execute(JOIN_SQL).fetchall()
    normalized = silver.aihw_silver_tables(root)
    if joined != expected_join(normalized):
        raise ValueError("Immutable remote Silver join differs from exact source partition")
    return {
        "schema_version": 1,
        "scope": normalized["scope"],
        "normalization_id": candidate["normalization_id"],
        "hub_revision": hub_revision,
        "objects": observed,
        "actual_object_bytes_verified": len(payloads),
        "duckdb_remote_urls": urls,
        "duckdb_query": JOIN_SQL.strip(),
        "joined_rows": len(joined),
        "row_limit": 13,
        "publication_verified": True,
        "remote_read_verified": True,
        "biological_mapping": normalized["biological_mapping"],
        "scientific_admission": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--source-revision")
    parser.add_argument("--hub-revision")
    args = parser.parse_args()
    if args.output_dir is None:
        if args.source_revision or args.hub_revision:
            parser.error("--output-dir is required for source or Hub qualification")
        result = qualify()
    else:
        if args.source_revision is None:
            parser.error("--source-revision is required")
        result = generate(args.root, args.output_dir, args.source_revision)
        if args.hub_revision:
            result["remote_qualification"] = qualify_remote(result, args.hub_revision, args.root)
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
