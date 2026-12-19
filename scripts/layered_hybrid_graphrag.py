#!/usr/bin/env python3
"""Materialize and query the 4-layer Hybrid GraphRAG snapshot on Hugging Face."""

from __future__ import annotations

import argparse
import hashlib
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
import dense_encoder as dense  # noqa: E402
import silver_feature_lake as sfl  # noqa: E402
import study_graph_sources as sgs  # noqa: E402
from experiment_pipeline import reject_constant, unique  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EMBED_DIM = 32
DENSE_MODEL = "medembed-small-int8"
DENSE_BACKEND = "onnxruntime-cpu:medembed-small-int8"
_TOKEN_RE = re.compile(r"[a-z0-9]+")
HISTORICAL_VALIDATION_SCOPE = "structural_payload_only_requires_fixed_receiving"
HISTORICAL_RELEASES = {
    "first-results": "2026-12-11-venomics-first-results",
    "vit": "2026-12-11-venomics-vit-results",
}
MAX_SNAPSHOT_BYTES = 16 * 1024 * 1024
MAX_RECEIPT_BYTES = 256 * 1024
MAX_RECEIVED_RESULTS = 16
_GOLD_REQUIRED_FIELDS = (
    "cell_id",
    "tranche_id",
    "source_dataset_id",
    "target_dataset_id",
    "tier",
    "metric",
    "direction",
    "evidence_sha256",
)


def _canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _dense_vector(text: str, dim: int = EMBED_DIM) -> list[float]:
    vec = [0.0] * dim
    tokens = _tokenize(text)
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dim
        sign = 1.0 if (digest[2] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [round(v / norm, 6) for v in vec]


def _cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True))


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_") or "unknown"


def _build_indices(
    nodes_by_layer: dict[str, list[dict[str, Any]]],
) -> tuple[dict[str, Any], dict[str, list[float]]]:
    postings: dict[str, dict[str, int]] = {}
    doc_lengths: dict[str, int] = {}
    dense_vectors: dict[str, list[float]] = {}
    total_len = 0
    doc_count = 0

    for layer_name, nodes in sorted(nodes_by_layer.items()):
        for node in nodes:
            node_id = cast(str, node["id"])
            text = f"{node_id} {layer_name} {node.get('label', '')} {node.get('summary', '')}"
            tokens = _tokenize(text)
            doc_lengths[node_id] = len(tokens)
            total_len += len(tokens)
            doc_count += 1
            for tok in tokens:
                bucket = postings.setdefault(tok, {})
                bucket[node_id] = bucket.get(node_id, 0) + 1
            dense_vectors[node_id] = _dense_vector(text)

    avgdl = round(total_len / doc_count, 4) if doc_count else 0.0
    bm25_index = {
        "doc_count": doc_count,
        "avgdl": avgdl,
        "doc_lengths": dict(sorted(doc_lengths.items())),
        "postings": {tok: dict(sorted(df.items())) for tok, df in sorted(postings.items())},
    }
    return bm25_index, dict(sorted(dense_vectors.items()))


def build_layered_graphrag(root: Path = ROOT) -> dict[str, Any]:
    """Build the immutable 4-layer Hybrid GraphRAG snapshot (Layers 0-2 + Layer 3 schema)."""
    backup_audit = dbi.audit_backup_inventory(root)
    backup_plan = dbi.plan_backup_batch(root)
    silver_plan = sfl.plan_silver_layers(root)
    schemas = sfl.load_silver_schemas(root)
    public_graph = sgs.build_public_graph(root)

    pipeline_raw = json.loads(
        (root / "research/experiments/pipeline.json").read_text(encoding="utf-8")
    )
    releases = cast(list[dict[str, Any]], pipeline_raw["input_releases"])

    # Layer 0 — Provenance
    l0_nodes: list[dict[str, Any]] = []
    l0_edges: list[dict[str, Any]] = []
    for rel in releases:
        rel_id = cast(str, rel["id"])
        l0_nodes.append(
            {
                "id": f"release:{rel_id}",
                "kind": "hf_release",
                "label": rel_id,
                "mode": rel["mode"],
                "manifest_sha256": rel["manifest_sha256"],
                "owner_milestone": rel["owner_milestone"],
                "consumer_stages": rel.get("consumer_stages", []),
                "summary": f"HF release {rel_id} mode {rel['mode']} milestone {rel['owner_milestone']}",
            }
        )
    for tbl in cast(list[dict[str, Any]], silver_plan["tables"]):
        ds_id = cast(str, tbl["dataset_id"])
        ds_node_id = f"dataset:{tbl['modality']}:{ds_id}"
        l0_nodes.append(
            {
                "id": ds_node_id,
                "kind": "silver_dataset",
                "label": ds_id,
                "modality": tbl["modality"],
                "features_uri": tbl["features_uri"],
                "feature_types": tbl["feature_types"],
                "publication_verified": False,
                "summary": f"Silver dataset {ds_id} modality {tbl['modality']} {tbl['source_accession']}",
            }
        )
        l0_edges.append(
            {
                "source": ds_node_id,
                "target": f"hub:{backup_audit['hub_repository']}",
                "relation": "planned_in",
            }
        )
    l0_nodes.append(
        {
            "id": f"hub:{backup_audit['hub_repository']}",
            "kind": "hf_hub",
            "label": backup_audit["hub_repository"],
            "publish_count": len(backup_plan["publish_releases"]),
            "reuse_count": len(backup_plan["reuse_releases"]),
            "summary": f"Hugging Face hub {backup_audit['hub_repository']} medallion archive",
        }
    )

    # Layer 1 — Biological Anchors
    l1_anchors: dict[str, dict[str, Any]] = {}
    l1_edges: list[dict[str, Any]] = []
    ontologies = cast(dict[str, list[str]], schemas["anchor_ontologies"])
    for anchor_type, prefixes in sorted(ontologies.items()):
        aid = f"anchor:{anchor_type}:ontology_root"
        l1_anchors[aid] = {
            "id": aid,
            "kind": "ontology_anchor",
            "anchor_type": anchor_type,
            "label": f"{anchor_type} ({', '.join(prefixes)})",
            "prefixes": prefixes,
            "summary": f"Biological anchor {anchor_type} ontologies {' '.join(prefixes)}",
        }

    for tbl in cast(list[dict[str, Any]], silver_plan["tables"]):
        ds_node_id = f"dataset:{tbl['modality']}:{tbl['dataset_id']}"
        anchor_type = cast(str, tbl["anchor_entity_type"])
        aid = f"anchor:{anchor_type}:{tbl['modality']}"
        l1_anchors.setdefault(
            aid,
            {
                "id": aid,
                "kind": "modality_anchor",
                "anchor_type": anchor_type,
                "label": f"{tbl['modality']} -> {anchor_type}",
                "summary": f"Biological anchor {anchor_type} modality {tbl['modality']}",
            },
        )
        l1_edges.append(
            {
                "source": ds_node_id,
                "target": aid,
                "relation": "has_modality",
            }
        )

    # Layer 2 — Study & Clinical Context + Hybrid Indices
    l2_nodes: list[dict[str, Any]] = []
    l2_edges: list[dict[str, Any]] = []
    for node in cast(list[dict[str, Any]], public_graph["nodes"]):
        attrs = cast(dict[str, Any], node.get("attrs", {}))
        node_id = cast(str, node["id"])
        kind = cast(str, node["kind"])
        disease_ctx = str(attrs.get("disease_context") or attrs.get("measurement") or "")
        l2_nodes.append(
            {
                "id": node_id,
                "kind": kind,
                "label": str(attrs.get("accession") or attrs.get("assay_accession") or node_id),
                "attrs": attrs,
                "evidence": cast(list[str], node.get("evidence", [])),
                "summary": f"{kind} {node_id} {disease_ctx} {attrs.get('platform', '')}".strip(),
            }
        )
        if kind == "cohort":
            disease_slug = _slug(str(attrs.get("disease_context", "rare_disease")))
            aid = f"anchor:disease:{disease_slug}"
            l1_anchors.setdefault(
                aid,
                {
                    "id": aid,
                    "kind": "disease_anchor",
                    "anchor_type": "disease",
                    "label": str(attrs.get("disease_context", disease_slug)),
                    "summary": f"Disease anchor {attrs.get('disease_context', disease_slug)}",
                },
            )
            l1_edges.append(
                {
                    "source": node_id,
                    "target": aid,
                    "relation": "has_anchor_bridge",
                }
            )
    for link in cast(list[dict[str, Any]], public_graph["links"]):
        l2_edges.append(
            {
                "source": link["source"],
                "target": link["target"],
                "relation": link["relation"],
                "status": str(link.get("status", "")),
                "reason": str(link.get("reason", "")),
                "evidence": cast(list[str], link.get("evidence", [])),
            }
        )

    l0_nodes.sort(key=lambda n: n["id"])
    l0_edges.sort(key=lambda e: (e["source"], e["relation"], e["target"]))
    l1_nodes = sorted(l1_anchors.values(), key=lambda n: n["id"])
    l1_edges.sort(key=lambda e: (e["source"], e["relation"], e["target"]))
    l2_nodes.sort(key=lambda n: n["id"])
    l2_edges.sort(key=lambda e: (e["source"], e["relation"], e["target"]))

    bm25_index, dense_vectors = _build_indices(
        {
            "layer_0_provenance": l0_nodes,
            "layer_1_biological_anchors": l1_nodes,
            "layer_2_study_context": l2_nodes,
        }
    )

    layers: dict[str, Any] = {
        "layer_0_provenance": {"nodes": l0_nodes, "edges": l0_edges},
        "layer_1_biological_anchors": {"nodes": l1_nodes, "edges": l1_edges},
        "layer_2_study_context": {
            "nodes": l2_nodes,
            "edges": l2_edges,
            "evidence": cast(list[dict[str, Any]], public_graph["evidence"]),
            "evidence_count": len(cast(list[Any], public_graph["evidence"])),
            "bm25_index": bm25_index,
            "dense_vectors": dense_vectors,
        },
        "layer_3_gold_results": {
            "schema_version": 1,
            "edges": [],
            "receipts": [],
            "received_result_families": [],
            "received_result_validation_scope": HISTORICAL_VALIDATION_SCOPE,
        },
    }

    core: dict[str, Any] = {
        "schema_version": 1,
        "hub_repository": backup_audit["hub_repository"],
        "layers": layers,
    }
    return {
        **core,
        "snapshot_id": _canonical_sha256(core),
        "graph_complete": True,
        "scientific_admission": False,
        "zero_local_retention": True,
        "embedding_backend": "deterministic_hash_projection_v1",
    }


def input_graph_rev(snapshot: dict[str, Any]) -> str:
    """Hash only input Layers 0-2 so Layer 3 Gold writes do not bust caches."""
    layers = cast(dict[str, Any], snapshot["layers"])
    return _canonical_sha256(
        {
            "schema_version": snapshot.get("schema_version"),
            "hub_repository": snapshot.get("hub_repository"),
            "layer_0_provenance": layers.get("layer_0_provenance"),
            "layer_1_biological_anchors": layers.get("layer_1_biological_anchors"),
            "layer_2_study_context": layers.get("layer_2_study_context"),
        }
    )


def metadata_receipt(edge: dict[str, Any], graph_rev: str) -> dict[str, Any]:
    """Bind every metadata field to the exact input graph. This never admits results."""
    payload = {key: value for key, value in edge.items() if key != "evidence_sha256"}
    return {
        "cell_id": edge["cell_id"],
        "tranche_id": edge["tranche_id"],
        "tier": edge["tier"],
        "graph_rev": graph_rev,
        "scientific_admission": False,
        "evidence_sha256": _canonical_sha256({"graph_rev": graph_rev, "edge": payload}),
    }


def _gold_records(
    edges: list[dict[str, Any]], receipts: list[dict[str, Any]], graph_rev: str, datasets: set[str]
) -> dict[str, tuple[dict[str, Any], dict[str, Any]]]:
    records: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for raw in cast(list[object], edges):
        if not isinstance(raw, dict):
            raise ValueError("Invalid Gold edge")
        edge = cast(dict[str, Any], raw)
        if set(edge) != {*_GOLD_REQUIRED_FIELDS, "freeze_sha256"}:
            raise ValueError("Invalid Gold edge fields")
        for key in _GOLD_REQUIRED_FIELDS:
            if not isinstance(edge[key], str) or not edge[key].strip():
                raise ValueError(f"Invalid Gold edge field: {key}")
        cid, tier, freeze = edge["cell_id"], edge["tier"], edge["freeze_sha256"]
        if (
            not re.fullmatch("[0-9a-f]{64}", cid)
            or cid in records
            or edge["source_dataset_id"] not in datasets
            or edge["target_dataset_id"] not in datasets
            or edge["metric"] != "contract_readiness_concordance"
            or edge["direction"] != "unassessed_metadata_only"
            or tier not in ("exploratory_atlas", "confirmatory")
            or (tier == "exploratory_atlas" and freeze is not None)
            or (
                tier == "confirmatory"
                and (not isinstance(freeze, str) or not re.fullmatch("[0-9a-f]{64}", freeze))
            )
        ):
            raise ValueError("Invalid Gold edge identity or metadata scope")
        expected = metadata_receipt(edge, graph_rev)
        if edge["evidence_sha256"] != expected["evidence_sha256"]:
            raise ValueError("Invalid Gold edge evidence")
        records[cid] = (dict(edge), expected)
    if len(receipts) != len(records) or sorted(_canonical_sha256(r) for r in receipts) != sorted(
        _canonical_sha256(pair[1]) for pair in records.values()
    ):
        raise ValueError("Gold receipts do not match metadata edges")
    return records


def _is_digest(value: object, length: int = 64) -> bool:
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", value) is not None


def validate_dense_index(snapshot: dict[str, Any]) -> str | None:
    """Validate learned-vector identity and coverage; do not qualify retrieval or science."""
    layer = snapshot["layers"]["layer_2_study_context"]
    contract = layer.get("embedding_contract")
    if snapshot.get("embedding_backend") == "deterministic_hash_projection_v1":
        if contract is not None:
            raise ValueError("Hash fallback cannot claim a learned embedding contract")
        fallback = layer.get("dense_vectors")
        if not isinstance(fallback, dict) or any(
            not isinstance(vector, list)
            or len(cast(list[object], vector)) != EMBED_DIM
            or any(
                type(item) not in (int, float) or not math.isfinite(item)
                for item in cast(list[Any], vector)
            )
            for vector in cast(dict[str, object], fallback).values()
        ):
            raise ValueError("Hash fallback vectors must use their explicit finite dimensions")
        return None
    if snapshot.get("embedding_backend") != DENSE_BACKEND or not isinstance(contract, dict):
        raise ValueError("Unknown dense backend or missing embedding contract")
    contract = cast(dict[str, Any], contract)
    expected = {
        "backend",
        "model_key",
        "model_lock_sha256",
        "requirements_sha256",
        "model",
        "corpus_sha256",
        "encoder_sha256",
        "query_method_sha256",
        "quality_qualified",
        "scientific_admission",
    }
    if (
        set(contract) != expected
        or contract["backend"] != "onnxruntime-cpu"
        or contract["model_key"] != DENSE_MODEL
        or contract["model_lock_sha256"] != dense.MODEL_LOCK_SHA256
        or contract["requirements_sha256"] != dense.REQUIREMENTS_SHA256
        or contract["model"] != dense.load_model_lock(DENSE_MODEL)
        or not _is_digest(contract["corpus_sha256"])
        or contract["encoder_sha256"]
        != hashlib.sha256(Path(dense.__file__).read_bytes()).hexdigest()
        or contract["query_method_sha256"]
        != hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        or contract["quality_qualified"] is not False
        or contract["scientific_admission"] is not False
    ):
        raise ValueError("Learned embedding identity differs from the fixed model contract")
    ids = {
        node["id"]
        for name in ("layer_0_provenance", "layer_1_biological_anchors", "layer_2_study_context")
        for node in snapshot["layers"][name]["nodes"]
    }
    vectors = layer.get("dense_vectors")
    if not isinstance(vectors, dict) or set(cast(dict[str, object], vectors)) != ids:
        raise ValueError("Learned dense index must cover every input node exactly")
    for vector in cast(dict[str, object], vectors).values():
        validate_dense_vector(vector)
    return _canonical_sha256(contract)


def validate_dense_vector(value: object) -> list[float]:
    """Validate and return the finite unit vector required by the learned index."""
    if not isinstance(value, list) or len(cast(list[object], value)) != 384:
        raise ValueError("Learned vectors must have exactly 384 dimensions")
    values = cast(list[Any], value)
    if any(type(item) not in (int, float) or not math.isfinite(item) for item in values):
        raise ValueError("Learned vectors must contain finite numbers")
    result = [float(item) for item in values]
    if abs(math.hypot(*result) - 1.0) > 1e-4:
        raise ValueError("Learned vectors must have unit norm")
    return result


def _is_relative_object_path(value: object) -> bool:
    return (
        isinstance(value, str)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", value) is not None
        and not any(part in ("", ".", "..") for part in value.split("/"))
    )


def validate_historical_result(record: object) -> None:
    """Check shape and payload integrity only; fixed receiving establishes scientific evidence."""
    fields = {
        "schema_version",
        "record_type",
        "receiver",
        "release_id",
        "source",
        "registered_manifest",
        "protocol_sha256",
        "execution_sha256",
        "n2_sha256",
        "input_objects_sha256",
        "output_family_sha256",
        "outputs",
        "family",
        "result_scope",
        "fresh_numerical_execution",
        "scientific_admission",
        "payload_sha256",
    }
    if not isinstance(record, dict):
        raise ValueError("Invalid historical result fields")
    record = cast(dict[str, Any], record)
    if set(record) != fields:
        raise ValueError("Invalid historical result fields")
    if (
        type(record["schema_version"]) is not int
        or record["schema_version"] != 1
        or record["record_type"] != "verified_historical_result"
        or record["receiver"] not in ("first-results", "vit")
        or not isinstance(record["release_id"], str)
        or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", record["release_id"]) is None
        or record["result_scope"] != "historical_N2_accepted_complete_family"
        or record["fresh_numerical_execution"] is not False
        or record["scientific_admission"] is not False
    ):
        raise ValueError("Invalid historical result scope")
    release_id = HISTORICAL_RELEASES[record["receiver"]]
    if record["release_id"] != release_id:
        raise ValueError("Historical receiver release identity mismatch")
    for key in (
        "protocol_sha256",
        "execution_sha256",
        "n2_sha256",
        "input_objects_sha256",
        "output_family_sha256",
        "payload_sha256",
    ):
        if not _is_digest(record[key]):
            raise ValueError("Invalid historical evidence digest")
    source_raw = record["source"]
    if not isinstance(source_raw, dict):
        raise ValueError("Invalid historical immutable source")
    source = cast(dict[str, Any], source_raw)
    if (
        set(source) != {"repo_id", "revision", "path", "sha256", "size_bytes"}
        or source["repo_id"] != "edithatogo/rare-omics-atlas"
        or not _is_digest(source["revision"], 40)
        or source["path"] != f"releases/{release_id}/N2.json"
        or source["sha256"] != record["n2_sha256"]
        or type(source["size_bytes"]) is not int
        or not 0 < source["size_bytes"] < 2**63
    ):
        raise ValueError("Invalid historical immutable source")
    manifest_raw = record["registered_manifest"]
    if not isinstance(manifest_raw, dict):
        raise ValueError("Invalid historical registered manifest")
    manifest = cast(dict[str, Any], manifest_raw)
    if (
        set(manifest) != {"repository", "path", "sha256"}
        or manifest["repository"] != "edithatogo/rare-venomics"
        or manifest["path"] != f"research/releases/{release_id}/manifest.json"
        or not _is_digest(manifest["sha256"])
    ):
        raise ValueError("Invalid historical registered manifest")
    expected = 5 if record["receiver"] == "first-results" else 3
    family_raw = record["family"]
    if not isinstance(family_raw, dict):
        raise ValueError("Invalid historical complete output family")
    family = cast(dict[str, Any], family_raw)
    wanted_family = {
        "unit": "registered_output_objects",
        "expected": expected,
        "complete": expected,
        "held": 0,
        "failed": 0,
        "null": 0,
    }
    if family != wanted_family or any(
        type(family[key]) is not int for key in ("expected", "complete", "held", "failed", "null")
    ):
        raise ValueError("Invalid historical complete output family")
    outputs_raw = record["outputs"]
    if not isinstance(outputs_raw, list) or len(cast(list[object], outputs_raw)) != expected:
        raise ValueError("Invalid historical output inventory")
    outputs = cast(list[object], outputs_raw)
    paths: list[str] = []
    for item_raw in outputs:
        if not isinstance(item_raw, dict):
            raise ValueError("Invalid historical output object")
        item = cast(dict[str, Any], item_raw)
        if (
            set(item) != {"path", "size_bytes", "sha256"}
            or not _is_relative_object_path(item["path"])
            or not _is_digest(item["sha256"])
            or type(item["size_bytes"]) is not int
            or not 0 < item["size_bytes"] < 2**63
        ):
            raise ValueError("Invalid historical output object")
        paths.append(item["path"])
    if paths != sorted(set(paths)) or record["output_family_sha256"] != _canonical_sha256(outputs):
        raise ValueError("Historical output family identity mismatch")
    payload = {key: value for key, value in record.items() if key != "payload_sha256"}
    if record["payload_sha256"] != _canonical_sha256(payload):
        raise ValueError("Historical result payload integrity mismatch")


def _historical_records(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    selected: dict[str, dict[str, Any]] = {}
    for record in records:
        validate_historical_result(record)
        identity = _canonical_sha256(
            {key: record[key] for key in ("receiver", "release_id", "source")}
        )
        if identity in selected:
            raise ValueError("Duplicate historical result identity")
        selected[identity] = record
    return selected


def merge_historical_results(
    snapshot: dict[str, Any], results: list[dict[str, Any]]
) -> dict[str, Any]:
    """Retain received-source assertions without granting receiving or cache authority."""
    ok, errors = verify_graph_gate(snapshot)
    if not ok:
        raise ValueError("Graph gate failed: " + "; ".join(errors))
    updated = cast(dict[str, Any], json.loads(json.dumps(snapshot)))
    gold = updated["layers"]["layer_3_gold_results"]
    records = _historical_records(gold.get("received_result_families", []))
    for identity, record in _historical_records(results).items():
        if identity in records and records[identity] != record:
            raise ValueError("Contradictory historical result for an existing source")
        records[identity] = record
    gold["received_result_families"] = [records[key] for key in sorted(records)]
    gold["received_result_validation_scope"] = HISTORICAL_VALIDATION_SCOPE
    updated["snapshot_id"] = _canonical_sha256(
        {key: updated[key] for key in ("schema_version", "hub_repository", "layers")}
    )
    return updated


def _dataset_ids(snapshot: dict[str, Any]) -> set[str]:
    return {
        node["label"]
        for node in snapshot["layers"]["layer_0_provenance"]["nodes"]
        if node.get("kind") == "silver_dataset"
    }


def _identifier(item: object, field: str) -> str:
    if not isinstance(item, dict):
        return ""
    value = cast(dict[str, Any], item).get(field)
    return value if isinstance(value, str) and value.strip() else ""


def verify_graph_gate(snapshot: dict[str, Any]) -> tuple[bool, list[str]]:
    """Verify graph completeness, layer integrity, and snapshot_id before analysis."""
    errors: list[str] = []
    if snapshot.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    if snapshot.get("scientific_admission") is not False:
        errors.append("metadata graph cannot admit science")
    if snapshot.get("graph_complete") is not True:
        errors.append("graph_complete must be true")
    layers_raw = snapshot.get("layers")
    if not isinstance(layers_raw, dict):
        return False, [*errors, "layers must be a mapping"]
    layers = cast(dict[str, Any], layers_raw)

    for required_layer in (
        "layer_0_provenance",
        "layer_1_biological_anchors",
        "layer_2_study_context",
    ):
        layer_obj = layers.get(required_layer)
        if not isinstance(layer_obj, dict):
            errors.append(f"missing {required_layer}")
            continue
        layer_map = cast(dict[str, Any], layer_obj)
        nodes = layer_map.get("nodes")
        edges = layer_map.get("edges")
        if not isinstance(nodes, list) or not nodes:
            errors.append(f"{required_layer} nodes must be non-empty")
        if not isinstance(edges, list) or not edges:
            errors.append(f"{required_layer} edges must be non-empty")

    gold_raw = layers.get("layer_3_gold_results")
    if not isinstance(gold_raw, dict):
        errors.append("invalid layer_3_gold_results structure")
    else:
        gold_map = cast(dict[str, Any], gold_raw)
        if (
            gold_map.get("schema_version") != 1
            or not isinstance(gold_map.get("edges"), list)
            or not isinstance(gold_map.get("receipts"), list)
        ):
            errors.append("invalid layer_3_gold_results structure")
        if "received_result_families" in gold_map:
            raw_records = gold_map["received_result_families"]
            if (
                not isinstance(raw_records, list)
                or gold_map.get("received_result_validation_scope") != HISTORICAL_VALIDATION_SCOPE
            ):
                errors.append("Invalid historical receiving scope")
            else:
                try:
                    _historical_records(cast(list[dict[str, Any]], raw_records))
                except ValueError as exc:
                    errors.append(str(exc))

    if not errors:
        inputs = [
            layers[k]
            for k in ("layer_0_provenance", "layer_1_biological_anchors", "layer_2_study_context")
        ]
        nodes = [n for layer in inputs for n in layer["nodes"]]
        ids = {_identifier(node, "id") for node in nodes}
        if "" in ids or len(ids) != len(nodes):
            errors.append("invalid or duplicate graph node identity")
        elif any(
            _identifier(e, "source") not in ids or _identifier(e, "target") not in ids
            for layer in inputs
            for e in layer["edges"]
        ):
            errors.append("unresolved graph endpoint")
        else:
            gold = layers["layer_3_gold_results"]
            try:
                _gold_records(
                    gold["edges"],
                    gold["receipts"],
                    input_graph_rev(snapshot),
                    _dataset_ids(snapshot),
                )
            except ValueError as exc:
                errors.append(str(exc))

    if not errors:
        try:
            validate_dense_index(snapshot)
        except (ValueError, KeyError, TypeError) as exc:
            errors.append(str(exc))

    expected_id = _canonical_sha256(
        {
            "schema_version": snapshot.get("schema_version"),
            "hub_repository": snapshot.get("hub_repository"),
            "layers": layers,
        }
    )
    if snapshot.get("snapshot_id") != expected_id:
        errors.append("snapshot_id integrity mismatch")

    return len(errors) == 0, errors


def hybrid_query(
    snapshot: dict[str, Any],
    query_text: str,
    *,
    top_k: int = 5,
    layers: list[str] | None = None,
    query_vector: list[float] | None = None,
    embedding_identity: str | None = None,
) -> list[dict[str, Any]]:
    """Run deterministic BM25 + dense cosine + 1-hop neighbor retrieval."""
    ok, errs = verify_graph_gate(snapshot)
    if not ok:
        raise ValueError("Graph gate failed: " + "; ".join(errs))
    if top_k <= 0:
        raise ValueError("top_k must be positive")

    snap_layers = cast(dict[str, Any], snapshot["layers"])
    target_layers = layers or [
        "layer_0_provenance",
        "layer_1_biological_anchors",
        "layer_2_study_context",
    ]
    l2 = cast(dict[str, Any], snap_layers["layer_2_study_context"])
    bm25 = cast(dict[str, Any], l2["bm25_index"])
    postings = cast(dict[str, dict[str, int]], bm25["postings"])
    doc_lengths = cast(dict[str, int], bm25["doc_lengths"])
    dense_vectors = cast(dict[str, list[float]], l2["dense_vectors"])
    doc_count = max(1, int(bm25["doc_count"]))
    avgdl = max(1.0, float(bm25["avgdl"]))

    neighbors: dict[str, set[str]] = {}
    for lname in ("layer_0_provenance", "layer_1_biological_anchors", "layer_2_study_context"):
        for edge in cast(list[dict[str, Any]], snap_layers[lname]["edges"]):
            s = cast(str, edge["source"])
            t = cast(str, edge["target"])
            neighbors.setdefault(s, set()).add(t)
            neighbors.setdefault(t, set()).add(s)

    q_tokens = _tokenize(query_text)
    identity = validate_dense_index(snapshot)
    if identity is None:
        if query_vector is not None or embedding_identity is not None:
            raise ValueError("Cannot mix learned query vectors with the hash fallback")
        q_vec = _dense_vector(query_text)
    else:
        if embedding_identity != identity:
            raise ValueError("Dense query must use the exact indexed model and input contract")
        q_vec = validate_dense_vector(query_vector)
    k1 = 1.5
    b = 0.75
    hits: list[dict[str, Any]] = []

    for lname in target_layers:
        layer_obj = snap_layers.get(lname)
        if not isinstance(layer_obj, dict):
            raise ValueError(f"Unknown layer: {lname}")
        layer_map = cast(dict[str, Any], layer_obj)
        for node in cast(list[dict[str, Any]], layer_map.get("nodes", [])):
            nid = cast(str, node["id"])
            dl = doc_lengths.get(nid, 1)
            lex_score = 0.0
            for tok in q_tokens:
                df_map = postings.get(tok, {})
                tf = df_map.get(nid, 0)
                if tf == 0:
                    continue
                df = len(df_map)
                idf = math.log(1.0 + (doc_count - df + 0.5) / (df + 0.5))
                lex_score += idf * (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * dl / avgdl))
            vec_score = max(0.0, _cosine(q_vec, dense_vectors.get(nid, [])))
            combined = round(0.65 * lex_score + 0.35 * vec_score, 6)
            if combined > 0.0:
                hits.append(
                    {
                        "node_id": nid,
                        "layer": lname,
                        "kind": node.get("kind", ""),
                        "label": node.get("label", ""),
                        "score": combined,
                        "neighbors": sorted(neighbors.get(nid, set()))[:5],
                    }
                )

    hits.sort(key=lambda item: (-float(item["score"]), cast(str, item["node_id"])))
    return hits[:top_k]


def merge_gold_edges(
    snapshot: dict[str, Any],
    gold_edges: list[dict[str, Any]],
    receipts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return a new immutable snapshot with validated Layer 3 Gold edges merged."""
    ok, errs = verify_graph_gate(snapshot)
    if not ok:
        raise ValueError("Graph gate failed: " + "; ".join(errs))

    snap_copy = cast(dict[str, Any], json.loads(json.dumps(snapshot)))
    snap_copy_layers = cast(dict[str, Any], snap_copy["layers"])
    gold = cast(dict[str, Any], snap_copy_layers["layer_3_gold_results"])
    revision = input_graph_rev(snapshot)
    datasets = _dataset_ids(snapshot)
    records = _gold_records(gold["edges"], gold["receipts"], revision, datasets)
    for cid, pair in _gold_records(gold_edges, receipts or [], revision, datasets).items():
        if cid in records and records[cid] != pair:
            raise ValueError("Contradictory Gold evidence for an existing cell")
        records[cid] = pair
    gold["edges"] = [records[cid][0] for cid in sorted(records)]
    gold["receipts"] = [records[cid][1] for cid in sorted(records)]
    snap_copy["snapshot_id"] = _canonical_sha256(
        {
            "schema_version": snap_copy["schema_version"],
            "hub_repository": snap_copy["hub_repository"],
            "layers": snap_copy["layers"],
        }
    )
    return snap_copy


def _unlinked_path(path: Path) -> Path:
    absolute = path.absolute()
    if absolute.is_symlink() or absolute.resolve() != absolute:
        raise ValueError("Received-result paths must not contain symlinks or parent traversal")
    return absolute


def _read_bounded_object(path: Path, maximum: int) -> dict[str, Any]:
    path = _unlinked_path(path)
    if not path.is_file() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("Received-result input is missing, empty or oversized")
    with path.open("rb") as stream:
        raw = stream.read(maximum + 1)
    if len(raw) > maximum:
        raise ValueError("Received-result input exceeded its byte bound")
    value: object = json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)
    if not isinstance(value, dict):
        raise ValueError("Received-result JSON must be an object")
    return cast(dict[str, Any], value)


def merge_received_files(snapshot_path: Path, receipt_paths: list[Path], output: Path) -> None:
    """Receive bounded JSON assertions into a new graph file; do not rerun source receiving."""
    if not 1 <= len(receipt_paths) <= MAX_RECEIVED_RESULTS:
        raise ValueError("Expected one to sixteen received-result files")
    output = _unlinked_path(output)
    if output.exists():
        raise ValueError("Received-result output must be a new file")
    snapshot = _read_bounded_object(snapshot_path, MAX_SNAPSHOT_BYTES)
    records = [_read_bounded_object(path, MAX_RECEIPT_BYTES) for path in receipt_paths]
    updated = merge_historical_results(snapshot, records)
    previous = snapshot["layers"]["layer_3_gold_results"].get("received_result_families", [])
    received = updated["layers"]["layer_3_gold_results"]["received_result_families"]
    if len(received) != len(previous) + len(records):
        raise ValueError("Duplicate received-result evidence is already present")
    serialized = json.dumps(updated, indent=2, sort_keys=True, allow_nan=False)
    payload = (serialized + "\n").encode("utf-8")
    if len(payload) > MAX_SNAPSHOT_BYTES:
        raise ValueError("Received-result output exceeds the snapshot byte bound")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(payload)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "verify-gate", "query", "merge-received"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--received-result", type=Path, action="append", default=[])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--query", default="Kabuki methylation")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args(argv)

    try:
        if args.command == "merge-received":
            if args.snapshot is None or args.out is None:
                raise ValueError("--snapshot and --out are required for merge-received")
            merge_received_files(args.snapshot, args.received_result, args.out)
            return 0
        if args.received_result:
            raise ValueError("--received-result requires merge-received")
        if args.command == "build":
            result: Any = build_layered_graphrag(args.root)
        elif args.command == "verify-gate":
            if args.snapshot is None or not args.snapshot.is_file():
                raise ValueError("--snapshot file is required for verify-gate")
            snap = json.loads(args.snapshot.read_text(encoding="utf-8"))
            ok, errs = verify_graph_gate(snap)
            if not ok:
                raise ValueError("; ".join(errs))
            result = {"graph_complete": True, "snapshot_id": snap["snapshot_id"]}
        else:
            snap = (
                json.loads(args.snapshot.read_text(encoding="utf-8"))
                if args.snapshot is not None
                else build_layered_graphrag(args.root)
            )
            result = {"results": hybrid_query(snap, args.query, top_k=args.top_k)}
    except (ValueError, json.JSONDecodeError, OSError, RecursionError) as exc:
        print(f"Layered Hybrid GraphRAG error: {exc}", file=sys.stderr)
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
