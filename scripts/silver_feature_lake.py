#!/usr/bin/env python3
"""Plan and validate per-modality Silver Parquet feature lake tables on Hugging Face."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, cast

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dataset_backup_inventory as dbi  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS_PATH = "research/registries/silver-layer-schemas.json"
DISPOSITIONS_PATH = "research/experiments/source-dispositions.json"
FORBIDDEN_MATRIX_KEYS = frozenset({"raw_matrix", "beta_matrix", "expression_matrix"})
_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slug(value: str) -> str:
    return _SLUG_RE.sub("_", value.lower()).strip("_") or "unknown"


def _load_json_object(root: Path, rel_path: str) -> dict[str, Any]:
    path = root / rel_path
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or invalid JSON file: {rel_path}")
    data: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"JSON root must be an object: {rel_path}")
    return cast(dict[str, Any], data)


def load_silver_schemas(root: Path = ROOT) -> dict[str, Any]:
    """Load and validate research/registries/silver-layer-schemas.json."""
    schemas = _load_json_object(root, SCHEMAS_PATH)
    if schemas.get("schema_version") != 1:
        raise ValueError("Unsupported silver-layer-schemas schema_version")
    hub_repo = schemas.get("hub_repository")
    uri_template = schemas.get("uri_template")
    duckdb_template = schemas.get("duckdb_read_template")
    modalities_raw = schemas.get("modalities")
    ontologies_raw = schemas.get("anchor_ontologies")
    if (
        not isinstance(hub_repo, str)
        or not hub_repo
        or not isinstance(uri_template, str)
        or not isinstance(duckdb_template, str)
        or not isinstance(modalities_raw, dict)
        or not modalities_raw
        or not isinstance(ontologies_raw, dict)
        or not ontologies_raw
    ):
        raise ValueError("Invalid silver-layer-schemas structure")

    modalities = cast(dict[str, Any], modalities_raw)
    for mod_name, spec_raw in modalities.items():
        if not isinstance(spec_raw, dict):
            raise ValueError(f"Invalid modality spec for {mod_name!r}")
        spec = cast(dict[str, Any], spec_raw)
        req_cols = spec.get("required_columns")
        sample_cols = spec.get("sample_metadata_columns")
        feat_col = spec.get("feature_id_column")
        anchor_type = spec.get("anchor_entity_type")
        if (
            not isinstance(req_cols, list)
            or not req_cols
            or not isinstance(sample_cols, list)
            or not sample_cols
            or not isinstance(feat_col, str)
            or not feat_col
            or not isinstance(anchor_type, str)
            or not anchor_type
            or spec.get("embed_raw_matrix_in_graph") is not False
        ):
            raise ValueError(f"Invalid Silver modality contract: {mod_name}")
    return schemas


def validate_silver_record(
    modality: str,
    record: dict[str, Any],
    schemas: dict[str, Any],
) -> None:
    """Fail-closed validation of one Silver feature record."""
    modalities = cast(dict[str, Any], schemas["modalities"])
    if modality not in modalities:
        raise ValueError(f"Unsupported Silver modality: {modality!r}")
    for forbidden in FORBIDDEN_MATRIX_KEYS:
        if forbidden in record:
            raise ValueError(f"Raw dense matrix key forbidden in Silver record: {forbidden}")
    spec = cast(dict[str, Any], modalities[modality])
    required_columns = cast(list[str], spec["required_columns"])
    for col in required_columns:
        if col not in record or record[col] is None:
            raise ValueError(f"Missing required Silver column {col!r} for {modality}")
        if col.endswith("_id") or col in {"gene_symbol", "star_allele", "cpic_level"}:
            val = record[col]
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"Silver identifier column {col!r} must be a non-empty string")


def _infer_dataset_modalities(dataset: dict[str, Any]) -> list[str]:
    text_blob = " ".join(
        str(dataset.get(k, "")).lower()
        for k in (
            "accession",
            "source_context",
            "modality",
            "assay_type",
            "condition",
            "stream",
            "title",
            "notes",
        )
    )
    inferred: list[str] = []
    if "methyl" in text_blob or "cpg" in text_blob or "450k" in text_blob or "epic" in text_blob:
        inferred.append("methylation")
    if "rna" in text_blob or "expr" in text_blob or "transcript" in text_blob:
        inferred.append("expression")
    if "venom" in text_blob or "proteom" in text_blob or "mass" in text_blob or "pxd" in text_blob:
        inferred.append("proteomics")
    if "clinical" in text_blob or "envenom" in text_blob or "v01" in text_blob:
        inferred.append("clinical_aggregate")
    if "cpic" in text_blob or "pgx" in text_blob or "pharmacogen" in text_blob:
        inferred.append("pgx_reference")
    return inferred


def plan_silver_layers(root: Path = ROOT) -> dict[str, Any]:
    """Build deterministic Silver feature lake table descriptors and DuckDB HF URIs."""
    schemas = load_silver_schemas(root)
    backup_audit = dbi.audit_backup_inventory(root)
    if backup_audit["hub_repository"] != schemas["hub_repository"]:
        raise ValueError("Silver hub_repository disagrees with dataset_backup_inventory")

    dispositions = _load_json_object(root, DISPOSITIONS_PATH)
    datasets_raw = dispositions.get("datasets")
    if not isinstance(datasets_raw, list):
        raise ValueError("source-dispositions.json datasets must be a list")
    datasets = cast(list[dict[str, Any]], datasets_raw)

    hub_repo = cast(str, schemas["hub_repository"])
    uri_template = cast(str, schemas["uri_template"])
    duckdb_template = cast(str, schemas["duckdb_read_template"])
    modalities_spec = cast(dict[str, Any], schemas["modalities"])

    tables: list[dict[str, Any]] = []
    unresolved_datasets: list[str] = []
    seen_ids: set[str] = set()
    for idx, ds in enumerate(datasets):
        raw_id = ds.get("accession") or ds.get("id") or f"dataset_{idx:03d}"
        dataset_id = _slug(str(raw_id))
        modalities = _infer_dataset_modalities(ds)
        if not modalities:
            unresolved_datasets.append(str(raw_id))
            continue
        for mod in modalities:
            if mod not in modalities_spec:
                continue
            spec = cast(dict[str, Any], modalities_spec[mod])
            table_key = f"{mod}:{dataset_id}"
            if table_key in seen_ids:
                continue
            seen_ids.add(table_key)
            features_uri = uri_template.format(
                hub_repository=hub_repo,
                modality=mod,
                dataset_id=dataset_id,
                table="features",
            )
            sample_uri = uri_template.format(
                hub_repository=hub_repo,
                modality=mod,
                dataset_id=dataset_id,
                table="sample_metadata",
            )
            anchor_uri = uri_template.format(
                hub_repository=hub_repo,
                modality=mod,
                dataset_id=dataset_id,
                table="feature_entity_map",
            )
            tables.append(
                {
                    "dataset_id": dataset_id,
                    "descriptor_kind": "dataset",
                    "source_accession": str(raw_id),
                    "modality": mod,
                    "anchor_entity_type": spec["anchor_entity_type"],
                    "feature_id_column": spec["feature_id_column"],
                    "features_uri": features_uri,
                    "sample_metadata_uri": sample_uri,
                    "feature_entity_map_uri": anchor_uri,
                    "duckdb_sample_query": duckdb_template.format(uri=features_uri),
                    "embed_raw_matrix_in_graph": False,
                }
            )

    # Ensure every stream modality configured in backup inventory has at least a reference descriptor.
    stream_modalities = cast(dict[str, list[str]], backup_audit.get("stream_modalities", {}))
    for stream_name, mods in sorted(stream_modalities.items()):
        for mod in mods:
            if mod not in modalities_spec:
                continue
            if any(t["modality"] == mod for t in tables):
                continue
            spec = cast(dict[str, Any], modalities_spec[mod])
            dataset_id = _slug(f"{stream_name}_{mod}_reference")
            features_uri = uri_template.format(
                hub_repository=hub_repo,
                modality=mod,
                dataset_id=dataset_id,
                table="features",
            )
            tables.append(
                {
                    "dataset_id": dataset_id,
                    "descriptor_kind": "stream_reference",
                    "source_accession": dataset_id,
                    "modality": mod,
                    "anchor_entity_type": spec["anchor_entity_type"],
                    "feature_id_column": spec["feature_id_column"],
                    "features_uri": features_uri,
                    "sample_metadata_uri": uri_template.format(
                        hub_repository=hub_repo,
                        modality=mod,
                        dataset_id=dataset_id,
                        table="sample_metadata",
                    ),
                    "feature_entity_map_uri": uri_template.format(
                        hub_repository=hub_repo,
                        modality=mod,
                        dataset_id=dataset_id,
                        table="feature_entity_map",
                    ),
                    "duckdb_sample_query": duckdb_template.format(uri=features_uri),
                    "embed_raw_matrix_in_graph": False,
                }
            )

    tables.sort(key=lambda item: (item["modality"], item["dataset_id"]))
    modality_counts: dict[str, int] = {}
    for t in tables:
        modality_counts[t["modality"]] = modality_counts.get(t["modality"], 0) + 1

    return {
        "schema_version": 1,
        "hub_repository": hub_repo,
        "table_count": len(tables),
        "modality_counts": modality_counts,
        "tables": tables,
        "unresolved_datasets": sorted(unresolved_datasets),
        "zero_local_retention": True,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("audit", "plan"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "audit":
            schemas = load_silver_schemas(args.root)
            result: dict[str, Any] = {
                "schema_version": 1,
                "hub_repository": schemas["hub_repository"],
                "modalities": sorted(cast(dict[str, Any], schemas["modalities"]).keys()),
                "zero_local_retention": True,
            }
        else:
            result = plan_silver_layers(args.root)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"Silver feature lake error: {exc}", file=sys.stderr)
        return 1

    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
