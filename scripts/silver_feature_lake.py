#!/usr/bin/env python3
"""Plan and validate per-modality Silver Parquet feature lake tables on Hugging Face."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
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
AIHW_RELEASE = "research/releases/2026-12-10-v01-aihw-animals"
AIHW_SOURCE = AIHW_RELEASE + "/aihw-animals-2021-22-aggregate-cells.csv"
AIHW_SHA256 = "65e5d6a91dd70324223b734247a98312a46554a348d69df8806a22be19a8b349"
AIHW_MANIFEST_SHA256 = "8203600f3149cb6f98694e80304c13c2d8776f70e4c6c3f672a312a48a7d7c0d"
AIHW_NOTICE_SHA256 = "2c5073541a38fcb9d958437b1399fbdb8a8b268a90c8d090c6f0c2652f2e67f5"
AIHW_HUB_REVISION = "c0c1c8816aa0f101a3cc147c472592c884ad8210"
V01_READER_SHA256 = "944860b91f47516a9d41fd7d485fff81ea1b7426c5ffc0943c2a7019c64324e2"
AIHW_DATASET = "aihw_animals_2021_22"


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
        for table in ("required_columns", "sample_metadata_columns", "feature_map_columns"):
            if table in spec:
                table_types(spec, table, schemas)
    if "area_context" in schemas:
        raw_area: object = schemas["area_context"]
        if not isinstance(raw_area, dict):
            raise ValueError("Invalid held area-context contract")
        area = cast(dict[str, Any], raw_area)
        raw_tables: object = area.get("tables")
        if (
            area.get("dataset_id") != "abs_sa3_2021"
            or area.get("scope") != "public_derived_area_context_only"
            or area.get("geography_type") != "SA3"
            or area.get("geography_vintage") != "ASGS2021"
            or area.get("population_reference_year") != 2021
            or area.get("different_denominator_support_preserved") is not True
            or any(
                area.get(key) is not False
                for key in (
                    "joined_tables",
                    "current_erp_or_clinical_denominator",
                    "publication_verified",
                    "scientific_admission",
                )
            )
            or not isinstance(raw_tables, dict)
        ):
            raise ValueError("Invalid held area-context contract")
        area_tables = cast(dict[str, Any], raw_tables)
        if set(area_tables) != {"population", "seifa"}:
            raise ValueError("Invalid held area-context contract")
        for name, raw_table in area_tables.items():
            if not isinstance(raw_table, dict):
                raise ValueError("Invalid area-context table descriptor")
            table = cast(dict[str, Any], raw_table)
            raw_columns: object = table.get("column_types")
            raw_nullable: object = table.get("nullable_columns")
            if (
                not isinstance(raw_columns, dict)
                or not isinstance(raw_nullable, list)
                or table.get("output") != f"{name}.parquet"
                or any(
                    type(table.get(key)) is not int or table[key] <= 0
                    for key in ("source_bytes", "output_bytes", "rows")
                )
                or any(
                    not isinstance(table.get(key), str)
                    or not re.fullmatch(r"[0-9a-f]{64}", table[key])
                    for key in ("source_sha256", "output_sha256")
                )
            ):
                raise ValueError("Invalid area-context table descriptor")
            columns = cast(dict[str, str], raw_columns)
            if columns.get("geography_code") != "string":
                raise ValueError("Invalid area-context geography code")
            table_types(
                {
                    "columns": list(columns),
                    "nullable_columns": {"columns": cast(list[object], raw_nullable)},
                },
                "columns",
                {"column_types": columns},
            )
    return schemas


def table_types(spec: dict[str, Any], table: str, schemas: dict[str, Any]) -> dict[str, str]:
    """Return the ordered scalar columns of a declared table."""
    columns = cast(list[str], spec[table])
    types = cast(dict[str, str], schemas.get("column_types", {}))
    if (
        not columns
        or len(set(columns)) != len(columns)
        or any(types.get(col) not in ("string", "float64", "int64", "bool") for col in columns)
    ):
        raise ValueError("Invalid Silver column types or duplicate columns")
    nullable_by_table = spec.get("nullable_columns", {})
    if not isinstance(nullable_by_table, dict):
        raise ValueError("Invalid Silver nullable columns")
    nullable = cast(dict[str, Any], nullable_by_table).get(table, [])
    if not isinstance(nullable, list):
        raise ValueError("Invalid Silver nullable columns")
    nullable_items = cast(list[object], nullable)
    if not all(isinstance(col, str) and col in columns for col in nullable_items) or len(
        set(cast(list[str], nullable_items))
    ) != len(nullable_items):
        raise ValueError("Invalid Silver nullable columns")
    return {col: types[col] for col in columns}


def validate_silver_record(
    modality: str,
    record: dict[str, Any],
    schemas: dict[str, Any],
    *,
    table: str = "required_columns",
) -> None:
    """Fail-closed validation of one Silver feature record."""
    modalities = cast(dict[str, Any], schemas["modalities"])
    if modality not in modalities:
        raise ValueError(f"Unsupported Silver modality: {modality!r}")
    for forbidden in FORBIDDEN_MATRIX_KEYS:
        if forbidden in record:
            raise ValueError(f"Raw dense matrix key forbidden in Silver record: {forbidden}")
    spec = cast(dict[str, Any], modalities[modality])
    types = table_types(spec, table, schemas)
    nullable = spec.get("nullable_columns", {}).get(table, [])
    for col, kind in types.items():
        if col in record and record[col] is None and col in nullable:
            continue
        if col not in record or record[col] is None:
            raise ValueError(f"Missing required Silver column {col!r} for {modality}")
        val = record[col]
        if kind == "string" and (not isinstance(val, str) or not val.strip()):
            raise ValueError(f"Silver column {col!r} must be a non-empty string")
        if kind == "float64" and (type(val) is not float or not math.isfinite(val)):
            raise ValueError(f"Expected finite float64 for {col}")
        if kind == "bool" and type(val) is not bool:
            raise ValueError(f"Expected boolean for {col}")
        if kind == "int64" and (type(val) is not int or not 0 <= val < 2**63):
            raise ValueError(f"Expected nonnegative int64 for {col}")
    if set(record) != set(types):
        raise ValueError("Unexpected Silver column")
    if "beta_value" in record and not 0 <= record["beta_value"] <= 1:
        raise ValueError("Beta fraction outside [0, 1]")
    if "count" in record and record["count"] > record["denominator"]:
        raise ValueError("Count exceeds denominator")

    if modality == "glycomics" and table == "required_columns":
        status = record["observation_status"]
        value = record["glycan_value"]
        if status == "observed":
            if value is None or value < 0:
                raise ValueError("Observed glycan quantity must be nonnegative")
        elif (
            status not in ("below_quantification", "not_detected", "not_reported")
            or value is not None
        ):
            raise ValueError("Invalid glycan observation status or quantity")
    if modality == "glycomics" and table == "feature_map_columns":
        resolution = record["glycan_resolution"]
        composition = record["glycan_composition"]
        structure = record["glycan_structure"]
        structure_format = record["glycan_structure_format"]
        if resolution == "composition_only":
            valid = composition is not None and structure is None and structure_format is None
        elif resolution == "structure_reported":
            valid = structure is not None and structure_format is not None
        elif resolution == "unresolved":
            valid = composition is None and structure is None and structure_format is None
        else:
            valid = False
        if not valid:
            raise ValueError("Glycan resolution disagrees with source evidence")
        # ponytail: hold identifier mappings until a real mapping consumer is qualified.
        if (
            record["mapping_status"] not in ("unmapped", "ambiguous")
            or record["entity_id"] is not None
        ):
            raise ValueError("Glycan entity mapping requires separate qualification")


def pinned_feature_query(modality: str, dataset_id: str, revision: str) -> str:
    """Render a bounded preview at an explicit Hub commit. The caller verifies admission."""
    if (
        not re.fullmatch(r"[a-z0-9_]+", dataset_id)
        or not re.fullmatch(r"[a-z0-9_]+", modality)
        or not re.fullmatch(r"[0-9a-f]{40}", revision)
    ):
        raise ValueError("Expected canonical Silver identifiers and immutable Hub revision")
    uri = f"hf://datasets/edithatogo/rare-omics-atlas@{revision}/silver/{modality}/{dataset_id}"
    return f"SELECT * FROM read_parquet('{uri}/features.parquet') LIMIT 100"


def aihw_silver_tables(root: Path = ROOT) -> dict[str, Any]:
    """Normalize the already received aggregate partition, preserving unmapped states."""
    import venomics_v01_results as v01

    def pinned(relative: str, expected: str) -> bytes:
        path = root / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing exact AIHW source")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("AIHW source identity changed")
        return raw

    raw = pinned(AIHW_SOURCE, AIHW_SHA256)
    manifest = json.loads(pinned(AIHW_RELEASE + "/manifest.json", AIHW_MANIFEST_SHA256))
    pinned(AIHW_RELEASE + "/NOTICE.md", AIHW_NOTICE_SHA256)
    reader = Path(v01.__file__).read_bytes()
    if hashlib.sha256(reader).hexdigest() != V01_READER_SHA256:
        raise ValueError("Qualified V01 aggregate reader changed")
    source = next(item for item in manifest["objects"] if item["source_path"] == AIHW_SOURCE)
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    if len(rows) != 1366 or sum(row["value"] == "n.p. " for row in rows) != 25:
        raise ValueError("AIHW source-cell or suppression denominator changed")
    selected = v01.australian_tables(raw)
    total = selected["venomous_administrative_case_total"]
    cohort = "australia_2021_22_published_injury_cases"
    features: list[dict[str, Any]] = []
    mappings: list[dict[str, Any]] = []
    for row in selected["Table7"]:
        feature = f"AIHW:Table7:C{row['source_row']}"
        features.append(
            {
                "dataset_id": AIHW_DATASET,
                "cohort_id": cohort,
                "phenotype_id": feature,
                "count": int(row["published_C_to_H"]["C"]),
                "denominator": total,
            }
        )
        mappings.append(
            {
                "dataset_id": AIHW_DATASET,
                "phenotype_id": feature,
                "entity_id": None,
                "mapping_status": "held_no_reviewed_ontology_mapping",
                "source_sheet": "Table7",
                "source_cell": f"C{row['source_row']}",
                "source_label": row["label"],
                "source_sha256": AIHW_SHA256,
            }
        )
    samples = [
        {
            "dataset_id": AIHW_DATASET,
            "cohort_id": cohort,
            "taxon_id": None,
            "outcome_scope": (
                "Published Australian injury hospitalisation cases in 2021-22 "
                "under AIHW exclusions; not unique people or clinical event microdata"
            ),
        }
    ]
    tables = {
        "features": ("required_columns", features),
        "sample_metadata": ("sample_metadata_columns", samples),
        "feature_entity_map": ("feature_map_columns", mappings),
    }
    schemas = load_silver_schemas(root)
    for table, records in tables.values():
        for record in records:
            validate_silver_record("clinical_aggregate", record, schemas, table=table)
    if len(features) != 12 or sum(record["count"] for record in features) != total:
        raise ValueError("AIHW complete published category partition changed")
    return {
        "schema_version": 1,
        "dataset_id": AIHW_DATASET,
        "modality": "clinical_aggregate",
        "scope": "received_public_aggregate_format_projection",
        "source": {
            "repo_id": manifest["repo_id"],
            "revision": AIHW_HUB_REVISION,
            "path": source["path_in_repo"],
            "size_bytes": len(raw),
            "sha256": AIHW_SHA256,
        },
        "source_manifest_sha256": AIHW_MANIFEST_SHA256,
        "source_notice_sha256": AIHW_NOTICE_SHA256,
        "qualified_reader_sha256": V01_READER_SHA256,
        "redistribution_basis": source["redistribution_basis"],
        "source_cell_count": len(rows),
        "suppression_literals_preserved": 25,
        "selected_feature_count": len(features),
        "published_denominator": total,
        "unit": "published_injury_hospitalisation_cases",
        "identifier_namespace": "AIHW published table/cell; no ontology assertion",
        "biological_mapping": "held_no_reviewed_ontology_mapping",
        "publication_verified": False,
        "scientific_admission": False,
        "other_modalities": {
            name: "held_no_selected_source_contract"
            for name in schemas["modalities"]
            if name != "clinical_aggregate"
        },
        "tables": {name: records for name, (_table, records) in tables.items()},
    }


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


def received_public_aggregate(root: Path = ROOT) -> dict[str, Any] | None:
    """Expose the exact historically verified public aggregate, not a fresh run."""
    receipt_path = (
        "research/qualification/bronze-backup-reconciliation-2026-12-19/"
        "manual-publication-receiving-2026-12-20.json"
    )
    path = root / receipt_path
    if not path.exists() and not path.is_symlink():
        return None
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid retained public aggregate receipt identity")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != "f5c193ef6fa293ea98976c0bf36bdb65be17a195676ba38d6664ec023061bb9b":
        raise ValueError("Changed retained public aggregate receipt identity")
    # Only the exact immutable, previously received record is accepted here.
    silver = json.loads(raw)["silver"]
    publication = silver["receipts"][0]["record"]
    revision = silver["hub_commit"]
    normalization = silver["normalization_id"]
    prefix = (
        f"hf://datasets/edithatogo/rare-omics-atlas@{revision}/silver/"
        f"clinical_aggregate/{AIHW_DATASET}/{normalization}"
    )
    return {
        "dataset_id": AIHW_DATASET,
        "modality": "clinical_aggregate",
        "status": "historical_publication_verified",
        "hub_revision": revision,
        "normalization_id": normalization,
        "publication_run_id": silver["workflow_run"]["run_id"],
        "publication_verified": silver["verification"]["publication_verified"],
        "remote_read_verified": silver["verification"]["remote_read_verified"],
        "scientific_admission": False,
        "biological_mapping": silver["biological_mapping"],
        "joined_rows": silver["verification"]["joined_rows"],
        "objects": publication["objects"],
        "table_uris": {
            name: f"{prefix}/{name}.parquet"
            for name in ("features", "sample_metadata", "feature_entity_map")
        },
        "receipt_path": receipt_path,
        "receipt_sha256": digest,
        "fresh_execution": False,
    }


METHYLATION_RECEIPT = "research/qualification/methylation-silver-2026-12-26/receiving.json"
METHYLATION_RECEIPT_SHA256 = "887cede848e3cbc4a8a1551a942cf453d2ad12e6da3e87386a699b22556f6f58"


def received_methylation(root: Path = ROOT) -> dict[str, Any] | None:
    """Expose the historically verified cell-line tables and file-level index only."""
    path = root / METHYLATION_RECEIPT
    if not path.exists() and not path.is_symlink():
        return None
    if not path.is_file() or path.is_symlink():
        raise ValueError("Invalid retained methylation receipt identity")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != METHYLATION_RECEIPT_SHA256:
        raise ValueError("Changed retained methylation receipt identity")
    proof = json.loads(raw)
    publication = proof["publication"]
    readback = publication["remote_qualification"]
    revision = readback["hub_revision"]
    prefix = f"hf://datasets/edithatogo/rare-omics-atlas@{revision}/"
    return {
        "dataset_id": "GSE299394",
        "source_accession": "GSE299394",
        "source_sha256": proof["source_sha256"],
        "modality": "methylation",
        "projection_profile": "methylation_source_observations_v1",
        "status": "historical_publication_verified",
        "hub_revision": revision,
        "normalization_id": publication["normalization_id"],
        "publication_run_id": proof["workflow_run"]["id"],
        "publication_verified": readback["publication_verified"],
        "remote_read_verified": readback["remote_read_verified"],
        "participant_measurements": False,
        "scientific_admission": False,
        "biological_mapping": "unmapped",
        "technical_keys": readback["query"]["technical_keys"],
        "joined_rows": readback["query"]["joined_rows"],
        "query": readback["query"],
        "source_index_rows": proof["source_index_rows"],
        "source_channels": {"beta_value": "fraction", "detection_p_value": "probability"},
        "sample_key": ["dataset_id", "source_sha256", "sample_id"],
        "probe_key": ["dataset_id", "source_sha256", "probe_id"],
        "objects": publication["objects"],
        "notice_uri": next(
            prefix + obj["path_in_repo"]
            for obj in publication["objects"]
            if obj["path_in_repo"].endswith("/NOTICE.md")
        ),
        "table_uris": {
            Path(row["path_in_repo"]).stem: prefix + row["path_in_repo"]
            for row in publication["objects"]
            if row["path_in_repo"].endswith(".parquet")
        },
        "receipt_path": METHYLATION_RECEIPT,
        "receipt_sha256": METHYLATION_RECEIPT_SHA256,
        "fresh_execution": False,
    }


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
                raise ValueError(f"Ambiguous Silver table identity: {table_key}")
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
                    "embed_raw_matrix_in_graph": False,
                }
            )

    tables.sort(key=lambda item: (item["modality"], item["dataset_id"]))
    modality_counts: dict[str, int] = {}
    for t in tables:
        t["publication_verified"] = False
        t["scientific_admission"] = False
        t["feature_types"] = table_types(
            modalities_spec[t["modality"]], "required_columns", schemas
        )
        t["duckdb_sample_query"] = None
        modality_counts[t["modality"]] = modality_counts.get(t["modality"], 0) + 1

    return {
        "schema_version": 1,
        "hub_repository": hub_repo,
        "table_count": len(tables),
        "modality_counts": modality_counts,
        "tables": tables,
        "area_context": schemas.get("area_context"),
        "received_public_aggregate": received_public_aggregate(root),
        "received_methylation": received_methylation(root),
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
