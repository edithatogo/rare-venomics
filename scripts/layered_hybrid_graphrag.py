#!/usr/bin/env python3
"""Materialize and query the 4-layer Hybrid GraphRAG snapshot on Hugging Face."""

from __future__ import annotations

import argparse
import copy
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
import silver_gene_identifiers as genes  # noqa: E402
import study_graph_sources as sgs  # noqa: E402
from experiment_pipeline import reject_constant, unique  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INPUT_LAYERS = ("layer_0_provenance", "layer_1_biological_anchors", "layer_2_study_context")
HUB_REPOSITORY = "edithatogo/rare-omics-atlas"
STUDY_PLAN_SHA256 = "d7d6607adb55248e91ba0fdd955fffa3bac952d7175712a98fa29321d5e946e6"
QUERY_MODES = ("identifier", "lexical", "dense", "hybrid")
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


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _dense_vector(text: str, dim: int = EMBED_DIM) -> list[float]:
    vec = [0.0] * dim
    tokens = tokenize(text)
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
            tokens = tokenize(text)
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


def _study_context(root: Path) -> dict[str, Any]:
    """Project the pinned public catalogue in the same order for building and citing."""
    public_graph = sgs.build_public_graph(root)
    l2_nodes: list[dict[str, Any]] = []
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
    links = cast(list[dict[str, Any]], public_graph["links"])
    evidence = cast(list[dict[str, Any]], public_graph["evidence"])
    return {
        "nodes": sorted(l2_nodes, key=lambda node: node["id"]),
        "edges": sorted(links, key=lambda edge: (edge["source"], edge["relation"], edge["target"])),
        "evidence": evidence,
        "evidence_count": len(evidence),
    }


def _verified_study(layer: dict[str, Any], root: Path) -> dict[str, Any]:
    """Check public records against their sources independently of the search indexes."""
    study = _study_context(root)
    if not any(
        row["path"] == sgs.PLAN and row["sha256"] == STUDY_PLAN_SHA256 for row in study["evidence"]
    ) or _canonical_sha256(study) != _canonical_sha256({key: layer.get(key) for key in study}):
        raise ValueError("Public study evidence differs from the reviewed catalogue")
    return study


def _provenance(root: Path, silver_plan: dict[str, Any]) -> dict[str, Any]:
    """Reconstruct Layer 0 from the current pipeline, catalogue and pinned receipts."""
    backup_plan = dbi.plan_backup_batch(root)
    pipeline_raw = json.loads(
        (root / "research/experiments/pipeline.json").read_text(encoding="utf-8")
    )
    releases = cast(list[dict[str, Any]], pipeline_raw["input_releases"])

    # Layer 0 — Provenance
    l0_nodes: list[dict[str, Any]] = []
    l0_edges: list[dict[str, Any]] = []
    # One copy per publication. The first source ID is a storage convention,
    # not a ranking of contributors to the same public projection.
    by_source: dict[str, tuple[str, str, dict[str, Any]]] = {}
    for key in sfl.PUBLICATION_KEYS:
        ref = silver_plan.get(key)
        if not ref:
            raise ValueError("Missing reviewed Silver publication receipt")
        manifests = ref.get("source_manifests")
        if manifests is None:
            manifests = {ref["source_release_id"]: ref["source_manifest_sha256"]}
        anchor = min(manifests)
        for source, digest in manifests.items():
            if source in by_source:
                raise ValueError("Duplicated Silver source release")
            by_source[source] = (anchor, digest, ref)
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
        if rel_id not in by_source:
            continue
        anchor, digest, ref = by_source.pop(rel_id)
        if (
            rel["manifest_sha256"] != digest
            or rel["manifest"] != f"research/releases/{rel_id}/manifest.json"
        ):
            raise ValueError("Silver source manifest differs from its retained receipt")
        if rel_id != anchor:
            l0_nodes[-1]["received_silver_anchor"] = f"release:{anchor}"
            continue
        l0_nodes[-1]["received_silver"] = ref
        # Preserve the frozen catalogue text. New evidence changes provenance only.
        labels = {
            "clinical_aggregate": "AIHW Silver public aggregate",
            "methylation": "GSE299394 Silver cell line and factual file index",
        }
        if scope := labels.get(ref["modality"]):
            l0_nodes[-1]["summary"] += f" {scope} with verified historical readback"
    if by_source:
        raise ValueError("Silver source release absent from the pipeline")
    for release in l0_nodes:
        if release.get("received_silver", {}).get("modality") == "methylation":
            release["public_probe_coverage"] = sfl.probe_coverage(root, release["received_silver"])
    for tbl in cast(list[dict[str, Any]], silver_plan["tables"]):
        ds_id = cast(str, tbl["dataset_id"])
        ds_node_id = f"dataset:{tbl['modality']}:{ds_id}"
        l0_nodes.append(
            {
                "id": ds_node_id,
                "kind": "silver_dataset",
                "descriptor_kind": tbl["descriptor_kind"],
                "label": ds_id,
                "modality": tbl["modality"],
                "features_uri": tbl["features_uri"],
                "sample_metadata_uri": tbl["sample_metadata_uri"],
                "feature_entity_map_uri": tbl["feature_entity_map_uri"],
                "feature_types": tbl["feature_types"],
                "publication_verified": False,
                "summary": f"Silver dataset {ds_id} modality {tbl['modality']} {tbl['source_accession']}",
            }
        )
        l0_edges.append(
            {
                "source": ds_node_id,
                "target": f"hub:{backup_plan['hub_repository']}",
                "relation": "planned_in",
            }
        )
    l0_nodes.append(
        {
            "id": f"hub:{backup_plan['hub_repository']}",
            "kind": "hf_hub",
            "label": backup_plan["hub_repository"],
            "publish_count": len(backup_plan["publish_releases"]),
            "reuse_count": len(backup_plan["reuse_releases"]),
            "summary": f"Hugging Face hub {backup_plan['hub_repository']} medallion archive",
        }
    )

    l0_nodes.sort(key=lambda n: n["id"])
    l0_edges.sort(key=lambda e: (e["source"], e["relation"], e["target"]))
    return {"nodes": l0_nodes, "edges": l0_edges}


def _anchors(root: Path, silver_plan: dict[str, Any], study: dict[str, Any]) -> dict[str, Any]:
    schemas = sfl.load_silver_schemas(root)
    # Layer 1 — Biological Anchors
    l1_anchors: dict[str, dict[str, Any]] = {}
    l1_edges = genes.edges(root, silver_plan)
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

    for node in study["nodes"]:
        attrs = node["attrs"]
        node_id = node["id"]
        if node["kind"] == "cohort":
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

    l1_nodes = sorted(l1_anchors.values(), key=lambda n: n["id"])
    l1_edges.sort(key=lambda e: (e["source"], e["relation"], e["target"]))

    return {"nodes": l1_nodes, "edges": l1_edges}


def build_layered_graphrag(root: Path = ROOT) -> dict[str, Any]:
    """Build the immutable 4-layer Hybrid GraphRAG snapshot (Layers 0-2 + Layer 3 schema)."""
    silver_plan = sfl.plan_silver_layers(root)
    study = _study_context(root)

    provenance = _provenance(root, silver_plan)

    anchors = _anchors(root, silver_plan, study)
    bm25_index, dense_vectors = _build_indices(
        {
            "layer_0_provenance": provenance["nodes"],
            "layer_1_biological_anchors": anchors["nodes"],
            "layer_2_study_context": study["nodes"],
        }
    )

    layers: dict[str, Any] = {
        "layer_0_provenance": provenance,
        "layer_1_biological_anchors": anchors,
        "layer_2_study_context": {
            **study,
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
        "hub_repository": silver_plan["hub_repository"],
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
    ids = {node["id"] for name in INPUT_LAYERS for node in snapshot["layers"][name]["nodes"]}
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
        or source["repo_id"] != HUB_REPOSITORY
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


def _declares_probe_coverage(item: object) -> bool:
    """The only permitted occurrence is in the reconstructed public provenance."""
    if isinstance(item, dict):
        fields = cast(dict[str, Any], item)
        return "public_probe_coverage" in fields or any(
            _declares_probe_coverage(v) for v in fields.values()
        )
    if isinstance(item, (list, tuple)):
        return any(map(_declares_probe_coverage, cast(list[object] | tuple[object, ...], item)))
    return False


def _dataset_ids(snapshot: dict[str, Any]) -> set[str]:
    labels: set[str] = set()
    if any(
        "received_silver" in node or "received_silver_anchor" in node
        for layer in INPUT_LAYERS[1:]
        for node in snapshot["layers"][layer]["nodes"]
    ):
        raise ValueError("Silver publication belongs only to Layer 0 provenance")
    provenance = snapshot["layers"]["layer_0_provenance"]
    public = snapshot.get("hub_repository") == HUB_REPOSITORY
    remainder = {k: v for k, v in snapshot.items() if k != "layers"}
    remainder["layers"] = {
        k: v for k, v in snapshot["layers"].items() if not public or k != "layer_0_provenance"
    }
    if _declares_probe_coverage(remainder):
        raise ValueError("Silver probe coverage belongs only to the reviewed public release")
    for layer in INPUT_LAYERS:
        if any("identifier_index" in node for node in snapshot["layers"][layer]["nodes"]):
            raise ValueError("Silver identifier index belongs only on reviewed edges")
        if public and layer == "layer_1_biological_anchors":
            continue
        if any(
            edge.get("relation") == genes.RELATION or "identifier_index" in edge
            for edge in snapshot["layers"][layer]["edges"]
        ):
            raise ValueError("Silver identifier index outside the reviewed gene anchor")
    if public:
        plan = sfl.plan_silver_layers(ROOT)
        study = _verified_study(snapshot["layers"]["layer_2_study_context"], ROOT)
        anchors = _anchors(ROOT, plan, study)
        if _canonical_sha256(snapshot["layers"]["layer_1_biological_anchors"]) != _canonical_sha256(
            anchors
        ):
            raise ValueError("Layer 1 anchors differ from the catalogue")
        expected = _provenance(ROOT, plan)
        if _canonical_sha256(provenance) != _canonical_sha256(expected):
            raise ValueError(
                "Silver dataset identity or release provenance differs from the catalogue"
            )
    elif any(
        "received_silver" in n
        or "received_silver_anchor" in n
        or n.get("kind") in ("silver_dataset", "hf_release", "hf_hub")
        for n in provenance["nodes"]
    ):
        raise ValueError("Silver provenance uses an unexpected Hub repository")
    for node in provenance["nodes"]:
        if node.get("kind") == "silver_dataset":
            label = _identifier(node, "label")
            if not label or label in labels or node.get("publication_verified") is not False:
                raise ValueError("invalid or duplicate Silver dataset identity")
            labels.add(label)
    return labels


def _identifier(item: object, field: str) -> str:
    if not isinstance(item, dict):
        return ""
    value = cast(dict[str, Any], item).get(field)
    return value if isinstance(value, str) and value.strip() else ""


def verify_graph_gate(snapshot: dict[str, Any]) -> tuple[bool, list[str]]:
    """Verify graph completeness, layer integrity, and snapshot_id before analysis."""
    errors: list[str] = []
    if type(snapshot.get("schema_version")) is not int or snapshot["schema_version"] != 1:
        errors.append("schema_version must be 1")
    if snapshot.get("scientific_admission") is not False:
        errors.append("metadata graph cannot admit science")
    if snapshot.get("graph_complete") is not True:
        errors.append("graph_complete must be true")
    layers_raw = snapshot.get("layers")
    if not isinstance(layers_raw, dict):
        return False, [*errors, "layers must be a mapping"]
    layers = cast(dict[str, Any], layers_raw)

    for required_layer in INPUT_LAYERS:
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
            type(gold_map.get("schema_version")) is not int
            or gold_map["schema_version"] != 1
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
        inputs = [layers[k] for k in INPUT_LAYERS]
        nodes = [n for layer in inputs for n in layer["nodes"]]
        ids = {_identifier(node, "id") for node in nodes}
        if "" in ids or len(ids) != len(nodes):
            errors.append("invalid or duplicate graph node identity")
        elif dangling := [
            edge
            for layer in inputs
            for edge in layer["edges"]
            if _identifier(edge, "source") not in ids or _identifier(edge, "target") not in ids
        ]:
            errors.append("unresolved graph endpoint")
            if any(_identifier(edge, "relation") == genes.RELATION for edge in dangling):
                errors.append("Silver dataset identifier evidence has a missing endpoint")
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
            identity = validate_dense_index(snapshot)
            bm25, fallback = _build_indices({key: layers[key]["nodes"] for key in INPUT_LAYERS})
            index = layers["layer_2_study_context"]
            evidence = index.get("evidence", [])
            if not isinstance(evidence, list):
                raise ValueError("Invalid study evidence inventory")
            inventory = cast(list[object], evidence)
            evidence_ids = {_identifier(row, "id") for row in inventory}
            count = index.get("evidence_count", len(evidence_ids))
            if (
                "" in evidence_ids
                or len(evidence_ids) != len(inventory)
                or type(count) is not int
                or count != len(evidence_ids)
            ):
                raise ValueError("Invalid or repeated study evidence identity")
            if _canonical_sha256(index.get("bm25_index")) != _canonical_sha256(bm25):
                errors.append("BM25 index differs from input nodes")
            if identity is None and _canonical_sha256(index["dense_vectors"]) != _canonical_sha256(
                fallback
            ):
                errors.append("Hash fallback differs from input nodes")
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


def confirmed_citations(layer: dict[str, Any], root: Path) -> dict[str, list[dict[str, Any]]]:
    """A valid snapshot checksum alone does not establish source support."""
    study = _verified_study(layer, root)
    evidence = {row["id"]: row for row in study["evidence"]}
    citations: dict[str, list[dict[str, Any]]] = {}
    for edge in study["edges"]:
        if edge["status"] == "confirmed" and edge["evidence"]:
            citations.setdefault(edge["source"], []).append(
                {
                    "source": edge["source"],
                    "relation": edge["relation"],
                    "target": edge["target"],
                    "evidence": [evidence[key] for key in edge["evidence"]],
                }
            )
    return citations


def hybrid_query(
    snapshot: dict[str, Any],
    query_text: str,
    *,
    top_k: int = 5,
    layers: list[str] | None = None,
    query_vector: list[float] | None = None,
    embedding_identity: str | None = None,
    mode: str = "hybrid",
    evidence_root: Path | None = None,
) -> list[dict[str, Any]]:
    """Rank metadata and optionally resolve directed links to pinned public sources."""
    ok, errs = verify_graph_gate(snapshot)
    if not ok:
        raise ValueError("Graph gate failed: " + "; ".join(errs))
    if type(top_k) is not int or top_k <= 0:
        raise ValueError("top_k must be positive")
    if mode not in QUERY_MODES:
        raise ValueError("Unknown retrieval mode")

    snap_layers = cast(dict[str, Any], snapshot["layers"])
    target_layers = INPUT_LAYERS if layers is None else layers
    if any(name not in INPUT_LAYERS for name in target_layers) or len(set(target_layers)) != len(
        target_layers
    ):
        raise ValueError("Unknown layer or repeated selection")
    l2 = cast(dict[str, Any], snap_layers["layer_2_study_context"])
    bm25 = cast(dict[str, Any], l2["bm25_index"])
    postings = cast(dict[str, dict[str, int]], bm25["postings"])
    doc_lengths = cast(dict[str, int], bm25["doc_lengths"])
    dense_vectors = cast(dict[str, list[float]], l2["dense_vectors"])
    doc_count = max(1, int(bm25["doc_count"]))
    avgdl = max(1.0, float(bm25["avgdl"]))

    citations = confirmed_citations(l2, evidence_root) if evidence_root is not None else None
    sources = {source["id"] for source in l2.get("evidence", [])}
    neighbors: dict[str, set[str]] = {}
    for lname in INPUT_LAYERS:
        for edge in cast(list[dict[str, Any]], snap_layers[lname]["edges"]):
            if lname == "layer_2_study_context":
                refs = edge.get("evidence")
                if (
                    edge.get("status") != "confirmed"
                    or not isinstance(refs, list)
                    or not refs
                    or not all(
                        isinstance(ref, str) and ref in sources for ref in cast(list[object], refs)
                    )
                ):
                    continue
            elif "status" in edge and edge["status"] != "confirmed":
                continue
            s = cast(str, edge["source"])
            t = cast(str, edge["target"])
            neighbors.setdefault(s, set()).add(t)
            neighbors.setdefault(t, set()).add(s)

    q_tokens = tokenize(query_text) if mode in ("lexical", "hybrid") else []
    identity = validate_dense_index(snapshot)
    q_vec = None
    if mode in ("identifier", "lexical"):
        if query_vector is not None or embedding_identity is not None:
            raise ValueError("This retrieval mode does not accept query vectors")
    elif identity is None:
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
        layer_map = cast(dict[str, Any], snap_layers[lname])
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
            vec_score = 0.0 if q_vec is None else max(0.0, _cosine(q_vec, dense_vectors[nid]))
            combined = round(
                {
                    "identifier": float(nid == query_text),
                    "lexical": lex_score,
                    "dense": vec_score,
                    "hybrid": 0.65 * lex_score + 0.35 * vec_score,
                }[mode],
                6,
            )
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
                if "public_probe_coverage" in node:
                    hits[-1]["public_probe_coverage"] = copy.deepcopy(node["public_probe_coverage"])

    hits.sort(key=lambda item: (-float(item["score"]), cast(str, item["node_id"])))
    hits = hits[:top_k]
    if citations is not None:
        for hit in hits:
            hit["citations"] = citations.get(hit["node_id"], [])[:5]
    return hits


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
    parser.add_argument(
        "command", choices=("build", "verify-gate", "query", "merge-received", "verify-genes")
    )
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--received-result", type=Path, action="append", default=[])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--query", default="Kabuki methylation")
    identifiers = parser.add_mutually_exclusive_group()
    identifiers.add_argument("--hgnc", help="Exact HGNC identifier for verify-genes")
    identifiers.add_argument("--expression-id", help="Exact Entrez or ERCC key for verify-genes")
    identifiers.add_argument("--cpic-symbol", help="Exact reference symbol for verify-genes")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--mode", choices=QUERY_MODES, default="hybrid")
    parser.add_argument("--with-evidence", action="store_true")
    args = parser.parse_args(argv)

    try:
        requested = (args.hgnc, args.expression_id, args.cpic_symbol)
        if any(v is not None for v in requested) and args.command != "verify-genes":
            raise ValueError("Identifier lookup requires verify-genes")
        if args.command == "merge-received":
            if args.snapshot is None or args.out is None:
                raise ValueError("--snapshot and --out are required for merge-received")
            merge_received_files(args.snapshot, args.received_result, args.out)
            return 0
        if args.received_result:
            raise ValueError("--received-result requires merge-received")
        if args.command == "build":
            result: Any = build_layered_graphrag(args.root)
        elif args.command == "verify-genes":
            if args.snapshot is None or args.root != ROOT:
                raise ValueError("verify-genes requires --snapshot and the reviewed checkout")
            if args.out and _unlinked_path(args.out).exists():
                raise ValueError("Identifier output must be a new file")
            snap = _read_bounded_object(args.snapshot, MAX_SNAPSHOT_BYTES)
            ok, errs = verify_graph_gate(snap)
            if not ok or snap.get("hub_repository") != HUB_REPOSITORY:
                raise ValueError("Expected the verified public metadata graph")
            result = {
                "snapshot_id": snap["snapshot_id"],
                "input_graph_rev": input_graph_rev(snap),
                **genes.verify(*requested),
            }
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
            result = {
                "results": hybrid_query(
                    snap,
                    args.query,
                    top_k=args.top_k,
                    mode=args.mode,
                    evidence_root=args.root if args.with_evidence else None,
                )
            }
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
