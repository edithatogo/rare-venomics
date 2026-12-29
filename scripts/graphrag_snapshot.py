#!/usr/bin/env python3
"""Export and receive bounded public graph metadata with a pinned biomedical CPU index.

Embeddings nominate source records. They cannot admit biological links, results,
clinical claims or execution. The frozen publisher remains the only upload path.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import math
import re
import struct
import sys
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tools/hf-release"))

import dense_encoder as dense  # noqa: E402
import layered_hybrid_graphrag as graph  # noqa: E402
import publisher as pub  # noqa: E402

Record = dict[str, Any]
DIRECTORY = "research/qualification/graphrag-snapshot-2026-12-19"
GENERATED_FILES = (
    "graph.json",
    "nodes.parquet",
    "edges.parquet",
    "lexical-index.parquet",
    "dense-index.parquet",
    "embedding.json",
    "NOTICE.md",
)
MAX_OBJECT_BYTES = 16 * 1024 * 1024
MAX_RELEASE_BYTES = 48 * 1024 * 1024
MAX_ENCODER_RECEIPT_BYTES = 64 * 1024 * 1024
MAX_NODES = 2048
MAX_EDGES = 16384
MAX_POSTINGS = 131072
MAX_SOURCE_FILES = 1024
ROW_LIMIT = MAX_NODES + 1
PYARROW_VERSION = "26.0.1"
DUCKDB_VERSION = "2.0.1"
ENCODER_PYTHON = "3.12.16"
REPLAY_TOLERANCE = 1e-6
LAYERS = graph.INPUT_LAYERS
CODE = (
    "scripts/graphrag_snapshot.py",
    "scripts/layered_hybrid_graphrag.py",
    "scripts/dense_encoder.py",
    "scripts/dataset_backup_inventory.py",
    "scripts/silver_feature_lake.py",
    *graph.genes.SOURCES,
    *graph.sfl.PROBE_SOURCES,
    "scripts/study_graph_sources.py",
    "scripts/experiment_pipeline.py",
    "scripts/named_artifact_receiving.py",
    "scripts/model_eval.py",
    "scripts/publisher_strict_gate.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/envenomation_archive.py",
    graph.dbi.archive.CATALOGUE_PATH,
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    "tools/dense-retrieval/model-lock.json",
    "tools/triage-reranker/requirements-linux-x64-py312.lock",
    "research/registries/dataset-backup-inventory.json",
    "research/registries/silver-layer-schemas.json",
    "research/experiments/pipeline.json",
    "research/experiments/source-dispositions.json",
    "research/study-evidence/studies.json",
    "LICENSE",
    DIRECTORY + "/model-source.json",
    DIRECTORY + "/model-NOTICE.txt",
    DIRECTORY + "/model-BGE-LICENSE.txt",
)
REDISTRIBUTION = (
    "Public repository-authored metadata projection and retrieval index; Apache-2.0 "
    "code/model and retained MIT/derivative notices. Original dataset, ontology and "
    "publication rights are preserved in linked evidence and are not expanded. "
    "No source matrices, model weights, abstracts or private row identities are included."
)
JOIN_SQL = (
    "SELECT n.node_id, d.vector FROM nodes AS n "
    "JOIN dense_index AS d USING (node_id) ORDER BY n.node_id LIMIT 2049"
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")


def digest(value: object) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def read_record(path: Path, maximum: int = MAX_OBJECT_BYTES) -> Record:
    raw = dense.read_bounded(path, maximum)
    result = dense.parse_json_object(raw)
    canonical(result)
    return result


def _file(root: Path, relative: str, maximum: int = MAX_OBJECT_BYTES) -> bytes:
    require(
        bool(re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", relative))
        and not any(part in (".", "..") for part in relative.split("/")),
        "source path is not a bounded relative file",
    )
    return dense.read_bounded(root / relative, maximum)


def source_inventory(root: Path) -> list[Record]:
    """Bind the complete finite source set consulted by the existing graph builder."""
    names: set[str] = set(CODE)
    inventory = read_record(root / graph.dbi.INVENTORY_PATH)
    names.update(
        inventory[field]
        for field in ("pipeline_manifest", "source_dispositions", "envenomation_coverage")
    )
    names.update(row["current_pin"] for row in inventory["external_snapshots"].values())
    coverage = read_record(root / inventory["envenomation_coverage"])
    names.update(row["path"] for row in coverage["evidence_files"])
    for ref in graph.sfl.received_publications(root).values():
        if ref is not None:
            names.add(ref["receipt_path"])
            if "normalization_path" in ref:
                names.add(ref["normalization_path"])
                names.update(
                    f"research/releases/{release}/manifest.json"
                    for release in ref["source_manifests"]
                )
    studies = read_record(root / graph.sgs.PLAN)
    names.update(row["path"] for row in studies["evidence"])
    packages = root / "conductor/work-packages"
    dense.reject_symlinks(packages)
    names.update(path.relative_to(root).as_posix() for path in packages.glob("*.json"))
    require(len(names) <= MAX_SOURCE_FILES, "source inventory exceeds its fixed bound")
    result: list[Record] = []
    total = 0
    for name in sorted(names):
        raw = _file(root, name, 4 * 1024 * 1024)
        total += len(raw)
        require(total <= MAX_ENCODER_RECEIPT_BYTES, "source metadata exceeds its bound")
        result.append(
            {"path": name, "size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        )
    return result


def prepare_inputs(root: Path, source_revision: str) -> Record:
    """Build sealed public node texts; no model, matrix or network access occurs here."""
    require(bool(re.fullmatch("[0-9a-f]{40}", source_revision)), "exact source revision required")
    snapshot = graph.build_layered_graphrag(root)
    ok, errors = graph.verify_graph_gate(snapshot)
    require(ok, "source graph gate failed: " + "; ".join(errors))
    sources = source_inventory(root)
    documents: list[Record] = []
    for name in LAYERS:
        for node in snapshot["layers"][name]["nodes"]:
            documents.append(
                {
                    "id": node["id"],
                    "title": str(node.get("label", "")),
                    "text": f"{node['id']} {name} {node.get('summary', '')}",
                }
            )
    documents.sort(key=lambda row: row["id"])
    require(0 < len(documents) <= MAX_NODES, "graph node count exceeds its fixed bound")
    require(len({row["id"] for row in documents}) == len(documents), "duplicate graph node")
    corpus: Record = {
        "schema_version": 1,
        "source_revision": source_revision,
        "source_graph_sha256": snapshot["snapshot_id"],
        "sources_sha256": digest(sources),
        "scope": "public_graph_metadata_only",
        "documents": documents,
    }
    corpus["corpus_sha256"] = dense.content_digest(corpus, "corpus_sha256")
    queries: Record = {
        "schema_version": 1,
        "source_revision": source_revision,
        "source_graph_sha256": snapshot["snapshot_id"],
        "scope": "synthetic_schema_queries_without_relevance_judgments",
        "items": [
            {"id": "phenotype", "title": "", "current_text": "rare disease methylation phenotype"},
            {
                "id": "provenance",
                "title": "",
                "current_text": "immutable source licence and checksum",
            },
            {"id": "clinical", "title": "", "current_text": "clinical aggregate hospitalisation"},
        ],
    }
    queries["queries_sha256"] = dense.content_digest(queries, "queries_sha256")
    return {"snapshot": snapshot, "corpus": corpus, "queries": queries, "sources": sources}


def _expected_spec() -> Record:
    return {
        **dense.load_model_lock(graph.DENSE_MODEL),
        "backend": "onnxruntime-cpu",
        "model_lock_sha256": dense.MODEL_LOCK_SHA256,
        "requirements_sha256": dense.REQUIREMENTS_SHA256,
        "chunking": {
            "method": "paragraph_order_whitespace",
            "max_words": dense.CHUNK_WORDS,
            "input": "title_then_current_text",
            "aggregation": "mean_of_l2_chunk_vectors_then_l2",
        },
    }


def _runtime_versions(root: Path) -> dict[str, str]:
    versions: dict[str, str] = {}
    runtime = _file(root, "tools/triage-reranker/requirements-linux-x64-py312.lock")
    for line in runtime.decode().splitlines():
        match = re.fullmatch(r"([\w.-]+)==([^ ]+) --hash=sha256:[0-9a-f]{64}", line)
        require(match is not None, "invalid reviewed encoder runtime")
        assert match is not None
        name, version = match.groups()
        versions[name] = version
    return versions


def _vectors(rows: object, identities: list[str]) -> dict[str, list[float]]:
    require(isinstance(rows, list), "encoder vectors must be a list")
    result: dict[str, list[float]] = {}
    for item in cast(list[object], rows):
        require(isinstance(item, dict), "invalid vector record")
        row = cast(Record, item)
        require(set(row) == {"id", "vector"}, "invalid vector record")
        identity = row["id"]
        require(identity in identities and identity not in result, "unknown or duplicate vector")
        result[identity] = graph.validate_dense_vector(row["vector"])
    require(set(result) == set(identities), "incomplete encoder vector family")
    return result


def encoder_vectors(
    prepared: Record, receipt: Record, offline: bool, root: Path
) -> dict[str, dict[str, list[float]]]:
    """Check one encoder run, including its exact inputs, model, runtime and vector coverage."""
    spec = _expected_spec()
    expected_runtime = _runtime_versions(root)
    require(
        set(receipt)
        == {
            "schema_version",
            "corpus_sha256",
            "queries_sha256",
            "embedding_spec",
            "documents",
            "queries",
            "quality_qualified",
            "quality_holds",
            "diagnostics",
            "receipt_sha256",
        }
        and type(receipt.get("schema_version")) is int
        and receipt.get("schema_version") == 1
        and receipt.get("receipt_sha256") == dense.content_digest(receipt, "receipt_sha256")
        and receipt.get("embedding_spec") == spec
        and receipt.get("quality_qualified") is False,
        "encoder receipt identity or qualification scope differs",
    )
    for key, source in (("corpus_sha256", "corpus"), ("queries_sha256", "queries")):
        require(receipt.get(key) == prepared[source][key], "stale graph encoder input")
    raw_diagnostics: object = receipt["diagnostics"]
    require(isinstance(raw_diagnostics, dict), "encoder observations must be an object")
    diagnostics = cast(Record, raw_diagnostics)
    require(
        set(diagnostics)
        == {
            "truncated_chunks",
            "maximum_original_chunk_tokens",
            "tokens_before_truncation",
            "tokens_after_truncation",
            "document_chunks",
            "query_chunks",
            "elapsed_seconds",
            "inference_seconds",
            "peak_rss_bytes",
            "peak_rss_scope",
            "runtime_versions",
            "runtime_identity",
            "cache",
        }
        and diagnostics["peak_rss_scope"] == "process_high_water_mark",
        "encoder observation fields differ",
    )
    require(
        diagnostics["runtime_versions"] == expected_runtime
        and diagnostics["runtime_identity"]
        == {"python": ENCODER_PYTHON, "platform": "linux", "architecture": "x86_64"},
        "encoder runtime differs from the qualified execution contract",
    )
    raw_cache: object = diagnostics["cache"]
    require(isinstance(raw_cache, dict), "encoder cache observations must be an object")
    cache = cast(Record, raw_cache)
    expected_assets = [
        {"name": name, **pin, "hit": offline} for name, pin in spec["assets"].items()
    ]
    require(
        set(cache) == {"offline", "assets"}
        and cache["offline"] is offline
        and cache["assets"] == expected_assets,
        "complete cold/offline asset verification is required",
    )
    for key in ("elapsed_seconds", "inference_seconds", "peak_rss_bytes"):
        value = diagnostics[key]
        require(
            type(value) in (int, float) and math.isfinite(value) and value >= 0,
            "invalid observed encoder resource metric",
        )
    require(
        diagnostics["elapsed_seconds"] >= diagnostics["inference_seconds"]
        and diagnostics["peak_rss_bytes"] > 0,
        "encoder resource accounting differs",
    )
    for field in (
        "truncated_chunks",
        "maximum_original_chunk_tokens",
        "tokens_before_truncation",
        "tokens_after_truncation",
        "document_chunks",
        "query_chunks",
    ):
        require(
            type(diagnostics[field]) is int and diagnostics[field] >= 0,
            "invalid token accounting",
        )
    for group, source, field in (
        ("documents", "corpus", "text"),
        ("queries", "queries", "current_text"),
    ):
        rows = prepared[source]["documents" if group == "documents" else "items"]
        count = sum(len(dense.split_chunks(row["title"], row[field])) for row in rows)
        key = "document_chunks" if group == "documents" else "query_chunks"
        require(diagnostics[key] == count, "encoder chunk coverage differs")
    holds = ["held_out_real_cases_not_qualified", "onnx_reference_numerics_not_qualified"]
    if diagnostics["truncated_chunks"]:
        holds.append("token_truncation_observed")
    require(receipt["quality_holds"] == holds, "encoder holds differ")
    require(
        diagnostics["tokens_after_truncation"] <= diagnostics["tokens_before_truncation"],
        "encoder truncation accounting differs",
    )
    return {
        "documents": _vectors(
            receipt["documents"], [row["id"] for row in prepared["corpus"]["documents"]]
        ),
        "queries": _vectors(
            receipt["queries"], [row["id"] for row in prepared["queries"]["items"]]
        ),
    }


def validate_encoder_pair(prepared: Record, cold: Record, warm: Record, root: Path) -> Record:
    """Reconcile every fixed input, asset and vector; receipt flags never suffice."""
    vectors = [
        encoder_vectors(prepared, cold, False, root),
        encoder_vectors(prepared, warm, True, root),
    ]
    maximum = max(
        abs(left - right)
        for group in ("documents", "queries")
        for identity in vectors[0][group]
        for left, right in zip(
            vectors[0][group][identity], vectors[1][group][identity], strict=True
        )
    )
    require(maximum <= REPLAY_TOLERANCE, "offline vector replay differs")
    converted = {
        identity: [struct.unpack("<f", struct.pack("<f", value))[0] for value in vector]
        for identity, vector in sorted(vectors[0]["documents"].items())
    }
    for vector in converted.values():
        graph.validate_dense_vector(vector)
    indexed = _snapshot(prepared, converted, root)
    identity = graph.validate_dense_index(indexed)
    query_checks: list[Record] = []
    for item in prepared["queries"]["items"]:
        results = [
            graph.hybrid_query(
                indexed,
                item["current_text"],
                query_vector=family["queries"][item["id"]],
                embedding_identity=identity,
            )
            for family in vectors
        ]
        require(
            [row["node_id"] for row in results[0]] == [row["node_id"] for row in results[1]],
            "cold/offline hybrid query ranks differ",
        )
        require(
            all(
                abs(left["score"] - right["score"]) <= 2 * REPLAY_TOLERANCE
                for left, right in zip(results[0], results[1], strict=True)
            ),
            "cold/offline hybrid query scores differ",
        )
        query_checks.append({"query_id": item["id"], "results": results[0]})
    return {
        "vectors": converted,
        "maximum_absolute_replay_difference": maximum,
        "query_index_parity": query_checks,
        "query_index_parity_scope": "same_model_cold_offline_replay_not_relevance_quality",
        "cold_receipt_sha256": cold["receipt_sha256"],
        "warm_receipt_sha256": warm["receipt_sha256"],
        "cold_observations": cold["diagnostics"],
        "warm_observations": warm["diagnostics"],
        "quality_qualified": False,
        "scientific_admission": False,
    }


def projection_libraries() -> tuple[Any, Any, Any]:
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    db = importlib.import_module("duckdb")
    require(
        pa.__version__ == PYARROW_VERSION and db.__version__ == DUCKDB_VERSION,
        "serializer runtime differs",
    )
    return pa, pq, db


def _contract(corpus: Record) -> Record:
    return {
        "backend": "onnxruntime-cpu",
        "model_key": graph.DENSE_MODEL,
        "model_lock_sha256": dense.MODEL_LOCK_SHA256,
        "requirements_sha256": dense.REQUIREMENTS_SHA256,
        "model": dense.load_model_lock(graph.DENSE_MODEL),
        "corpus_sha256": corpus["corpus_sha256"],
        "encoder_sha256": hashlib.sha256(Path(dense.__file__).read_bytes()).hexdigest(),
        "query_method_sha256": hashlib.sha256(Path(graph.__file__).read_bytes()).hexdigest(),
        "quality_qualified": False,
        "scientific_admission": False,
    }


def _basis(prepared: Record, vectors: dict[str, list[float]], root: Path) -> Record:
    return {
        "schema_version": 1,
        "source_repository": "edithatogo/rare-venomics",
        "source_revision": prepared["corpus"]["source_revision"],
        "source_graph_sha256": prepared["snapshot"]["snapshot_id"],
        "sources": prepared["sources"],
        "model_lock_sha256": dense.MODEL_LOCK_SHA256,
        "encoder_requirements_sha256": dense.REQUIREMENTS_SHA256,
        "encoder_runtime": {
            "python": ENCODER_PYTHON,
            "platform": "linux",
            "architecture": "x86_64",
            "packages": _runtime_versions(root),
        },
        "serialization": {
            "pyarrow": PYARROW_VERSION,
            "duckdb": DUCKDB_VERSION,
            "compression": "zstd",
        },
        "vector_format": "float32_little_endian_384_l2",
        "dense_vectors_sha256": digest(vectors),
        "method": "existing_graph_bm25_plus_fixed_medembed_cls_l2_chunk_mean_v1",
        "clinical_admission": False,
        "scientific_admission": False,
    }


def _snapshot(prepared: Record, vectors: dict[str, list[float]], root: Path) -> Record:
    snapshot = copy.deepcopy(prepared["snapshot"])
    layer = snapshot["layers"]["layer_2_study_context"]
    layer["dense_vectors"] = vectors
    layer["embedding_contract"] = _contract(prepared["corpus"])
    layer["snapshot_identity"] = _basis(prepared, vectors, root)
    snapshot["embedding_backend"] = graph.DENSE_BACKEND
    snapshot["snapshot_id"] = digest(
        {key: snapshot[key] for key in ("schema_version", "hub_repository", "layers")}
    )
    ok, errors = graph.verify_graph_gate(snapshot)
    require(ok, "learned graph gate failed: " + "; ".join(errors))
    return snapshot


def _table_rows(snapshot: Record) -> dict[str, list[Record]]:
    l2 = snapshot["layers"]["layer_2_study_context"]
    bm25 = l2["bm25_index"]
    nodes: list[Record] = []
    edges: list[Record] = []
    for layer in LAYERS:
        for node in snapshot["layers"][layer]["nodes"]:
            nodes.append(
                {
                    "node_id": node["id"],
                    "layer": layer,
                    "kind": str(node["kind"]),
                    "label": str(node.get("label", "")),
                    "summary": str(node.get("summary", "")),
                    "document_length": bm25["doc_lengths"][node["id"]],
                    "record_json": canonical(node).decode(),
                }
            )
        for edge in snapshot["layers"][layer]["edges"]:
            edges.append(
                {
                    "layer": layer,
                    "source": edge["source"],
                    "relation": edge["relation"],
                    "target": edge["target"],
                    "record_json": canonical(edge).decode(),
                }
            )
    lexical = [
        {"token": token, "node_id": identity, "term_frequency": frequency}
        for token, postings in sorted(bm25["postings"].items())
        for identity, frequency in sorted(postings.items())
    ]
    require(
        0 < len(nodes) <= MAX_NODES and len(edges) <= MAX_EDGES and len(lexical) <= MAX_POSTINGS,
        "graph table family exceeds its bound",
    )
    return {
        "nodes.parquet": sorted(nodes, key=lambda row: row["node_id"]),
        "edges.parquet": sorted(
            edges,
            key=lambda row: (row["layer"], row["source"], row["relation"], row["target"]),
        ),
        "lexical-index.parquet": lexical,
        "dense-index.parquet": [
            {"node_id": identity, "vector": vector}
            for identity, vector in sorted(l2["dense_vectors"].items())
        ],
    }


def _schemas(pa: Any) -> dict[str, Any]:
    string = pa.string()
    return {
        "nodes.parquet": pa.schema(
            [
                pa.field("node_id", string, nullable=False),
                pa.field("layer", string, nullable=False),
                pa.field("kind", string, nullable=False),
                pa.field("label", string, nullable=False),
                pa.field("summary", string, nullable=False),
                pa.field("document_length", pa.int32(), nullable=False),
                pa.field("record_json", string, nullable=False),
            ]
        ),
        "edges.parquet": pa.schema(
            [
                pa.field(name, string, nullable=False)
                for name in ("layer", "source", "relation", "target", "record_json")
            ]
        ),
        "lexical-index.parquet": pa.schema(
            [
                pa.field("token", string, nullable=False),
                pa.field("node_id", string, nullable=False),
                pa.field("term_frequency", pa.int32(), nullable=False),
            ]
        ),
        "dense-index.parquet": pa.schema(
            [
                pa.field("node_id", string, nullable=False),
                pa.field("vector", pa.list_(pa.float32(), 384), nullable=False),
            ]
        ),
    }


def _embedding_record(snapshot: Record) -> Record:
    layer = snapshot["layers"]["layer_2_study_context"]
    return {
        "schema_version": 1,
        "snapshot_id": snapshot["snapshot_id"],
        "embedding_contract": layer["embedding_contract"],
        "identity_basis": layer["snapshot_identity"],
        "node_vector_rows": len(layer["dense_vectors"]),
        "cache_replay_tolerance": REPLAY_TOLERANCE,
        "graph_gate_scope": "metadata_structure_only",
        "independent_retrieval_qualified": False,
        "numerical_reference_qualified": False,
        "scientific_admission": False,
    }


def _notice(root: Path) -> bytes:
    introduction = (
        "# Public graph metadata and biomedical retrieval index\n\n"
        "This generated snapshot preserves source metadata and admission holds. "
        "Similarity is a retrieval aid, not biological identity or clinical evidence. "
        "No original matrix, model weight, source abstract or private row is copied. "
        "Linked original sources retain their own rights. The model's publisher "
        "reference check is not an independent repository qualification.\n\n"
    )
    return (
        introduction.encode()
        + _file(root, DIRECTORY + "/model-NOTICE.txt")
        + b"\n\n"
        + _file(root, DIRECTORY + "/model-BGE-LICENSE.txt")
        + b"\n\n"
        + _file(root, "LICENSE")
    )


def write_object(path: Path, raw: bytes) -> None:
    require(0 < len(raw) <= MAX_OBJECT_BYTES, "generated graph object exceeds its bound")
    dense.reject_symlinks(path)
    with path.open("xb") as stream:
        stream.write(raw)


def _payload_identity(payloads: list[pub.Payload]) -> list[Record]:
    return [
        {"path_in_repo": item.path_in_repo, "size_bytes": item.size_bytes, "sha256": item.sha256}
        for item in payloads
    ]


def generate(
    root: Path, output_dir: Path, source_revision: str, cold_receipt: Record, warm_receipt: Record
) -> Record:
    """Generate seven closed payloads; only the existing publisher may authenticate/upload."""
    prepared = prepare_inputs(root, source_revision)
    execution = validate_encoder_pair(prepared, cold_receipt, warm_receipt, root)
    snapshot = _snapshot(prepared, execution["vectors"], root)
    pa, pq, _ = projection_libraries()
    rows, schemas = _table_rows(snapshot), _schemas(pa)
    dense.reject_symlinks(output_dir)
    require(
        output_dir.absolute().resolve() == output_dir.absolute()
        and not output_dir.resolve().is_relative_to(root.resolve()),
        "output path must be external and canonical",
    )
    output_dir.mkdir(parents=True, exist_ok=False)
    write_object(output_dir / "graph.json", canonical(snapshot) + b"\n")
    write_object(output_dir / "embedding.json", canonical(_embedding_record(snapshot)) + b"\n")
    write_object(output_dir / "NOTICE.md", _notice(root))
    for name, records in rows.items():
        table = pa.Table.from_pylist(records, schema=schemas[name])
        path = output_dir / name
        with path.open("xb") as stream:
            pq.write_table(table, stream, compression="zstd")
        require(path.stat().st_size <= MAX_OBJECT_BYTES, "graph Parquet object exceeds bound")
        restored = pq.read_table(path)
        require(
            restored.schema == schemas[name] and restored.to_pylist() == records,
            "typed graph round trip differs",
        )
    prefix = f"graphrag/{snapshot['snapshot_id']}"
    objects: list[Record] = []
    for name in GENERATED_FILES:
        raw = dense.read_bounded(output_dir / name, MAX_OBJECT_BYTES)
        objects.append(
            {
                "kind": "retained_artifact",
                "source_path": name,
                "path_in_repo": f"{prefix}/{name}",
                "size_bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "redistribution_basis": REDISTRIBUTION,
            }
        )
    require(
        sum(item["size_bytes"] for item in objects) <= MAX_RELEASE_BYTES,
        "graph release exceeds bound",
    )
    manifest: Record = {
        "schema_version": 1,
        "repo_id": pub.HUB_REPOSITORY,
        "source_repository": pub.REPOSITORY,
        "release_id": f"graphrag-{snapshot['snapshot_id'][:32]}",
        "objects": objects,
    }
    manifest_raw = canonical(manifest) + b"\n"
    write_object(output_dir / "manifest.json", manifest_raw)
    validated = pub.read_manifest(manifest_raw)
    payloads = pub.prepare(validated, manifest_raw, output_dir, output_dir, False, source_revision)
    identity = _payload_identity(payloads)
    return {
        "schema_version": 1,
        "source_revision": source_revision,
        "snapshot_id": snapshot["snapshot_id"],
        "manifest": manifest,
        "output_dir": str(output_dir),
        "node_vector_rows": len(rows["nodes.parquet"]),
        "source_paths": [row["path"] for row in prepared["sources"]],
        "row_limit": ROW_LIMIT,
        "publication_objects": identity,
        "publication_payload_sha256": digest(identity),
        "qualification": execution,
        "publication_verified": False,
        "remote_read_verified": False,
        "scientific_admission": False,
    }


def validate_candidate(candidate: Record, root: Path = ROOT) -> tuple[Record, list[pub.Payload]]:
    output = Path(candidate["output_dir"])
    dense.reject_symlinks(output)
    require(
        {path.name for path in output.iterdir()} == {*GENERATED_FILES, "manifest.json"},
        "graph output family contains missing or extra files",
    )
    manifest_raw = dense.read_bounded(output / "manifest.json", MAX_OBJECT_BYTES)
    manifest = pub.read_manifest(manifest_raw)
    require(manifest == candidate["manifest"], "graph candidate manifest changed")
    identity = candidate["snapshot_id"]
    require(bool(re.fullmatch("[0-9a-f]{64}", identity)), "invalid graph snapshot identity")
    require(
        manifest["release_id"] == f"graphrag-{identity[:32]}"
        and [item.get("source_path") for item in manifest["objects"]] == list(GENERATED_FILES),
        "graph manifest release or closed family differs",
    )
    for item in manifest["objects"]:
        require(
            item["kind"] == "retained_artifact"
            and item["path_in_repo"] == f"graphrag/{identity}/{item.get('source_path')}"
            and 0 < item["size_bytes"] <= MAX_OBJECT_BYTES,
            "graph object contract differs",
        )
    require(
        sum(item["size_bytes"] for item in manifest["objects"]) <= MAX_RELEASE_BYTES,
        "graph release exceeds bound",
    )
    payloads = pub.prepare(
        manifest, manifest_raw, output, output, False, candidate["source_revision"]
    )
    require(
        len(payloads) == 9
        and candidate["publication_objects"] == _payload_identity(payloads)
        and candidate["publication_payload_sha256"] == digest(_payload_identity(payloads)),
        "complete graph publication identity differs",
    )
    snapshot = read_record(output / "graph.json")
    ok, errors = graph.verify_graph_gate(snapshot)
    require(
        ok and snapshot["snapshot_id"] == identity,
        "graph structure differs: " + "; ".join(errors),
    )
    prepared = prepare_inputs(root, candidate["source_revision"])
    require(
        candidate["source_paths"] == [row["path"] for row in prepared["sources"]],
        "graph source path inventory differs",
    )
    vectors = snapshot["layers"]["layer_2_study_context"]["dense_vectors"]
    require(
        snapshot == _snapshot(prepared, vectors, root),
        "graph source, method or model binding differs",
    )
    require(
        read_record(output / "embedding.json") == _embedding_record(snapshot),
        "embedding record differs",
    )
    require(_file(output, "NOTICE.md") == _notice(root), "graph notices differ")
    pa, pq, _ = projection_libraries()
    rows, schemas = _table_rows(snapshot), _schemas(pa)
    for name, expected in rows.items():
        parquet = pq.ParquetFile(output / name)
        require(
            parquet.metadata.num_rows == len(expected)
            and sum(
                parquet.metadata.row_group(i).total_byte_size
                for i in range(parquet.metadata.num_row_groups)
            )
            <= MAX_ENCODER_RECEIPT_BYTES,
            "graph Parquet expansion exceeds bound",
        )
        table = parquet.read()
        require(
            table.schema == schemas[name] and table.to_pylist() == expected,
            "graph typed table differs",
        )
    require(
        candidate["node_vector_rows"] == len(rows["nodes.parquet"])
        and type(candidate["node_vector_rows"]) is int
        and candidate["row_limit"] == ROW_LIMIT,
        "graph node/vector denominator differs",
    )
    return snapshot, payloads


def qualify_remote(candidate: Record, hub_revision: str, root: Path = ROOT) -> Record:
    """Read every prepared byte, including manifest/provenance, then query immutable Parquet."""
    require(bool(re.fullmatch("[0-9a-f]{40}", hub_revision)), "immutable Hub commit required")
    snapshot, payloads = validate_candidate(candidate, root)
    _, _, duckdb = projection_libraries()
    api = importlib.import_module("huggingface_hub").HfApi(token=False)
    observed = pub.verify_remote(api, pub.HUB_REPOSITORY, hub_revision, payloads)
    for payload in payloads:
        require(payload.size_bytes <= MAX_OBJECT_BYTES, "remote graph object exceeds bound")
        path = pub.public_download(pub.HUB_REPOSITORY, payload.path_in_repo, hub_revision)
        with path.open("rb") as stream:
            raw = stream.read(payload.size_bytes + 1)
        require(
            len(raw) == payload.size_bytes and hashlib.sha256(raw).hexdigest() == payload.sha256,
            "immutable remote graph bytes differ",
        )
    prefix = (
        f"https://huggingface.co/datasets/{pub.HUB_REPOSITORY}/resolve/{hub_revision}"
        f"/graphrag/{candidate['snapshot_id']}"
    )
    urls = {"nodes": prefix + "/nodes.parquet", "dense_index": prefix + "/dense-index.parquet"}
    with duckdb.connect() as db:
        db.execute("INSTALL httpfs")
        db.execute("LOAD httpfs")
        db.execute("SET http_timeout=30")
        for name, url in urls.items():
            db.read_parquet(url).create_view(name)
        joined = db.execute(JOIN_SQL).fetchall()
    expected = [
        (identity, vector)
        for identity, vector in sorted(
            snapshot["layers"]["layer_2_study_context"]["dense_vectors"].items()
        )
    ]
    require(
        joined == expected and len(joined) == candidate["node_vector_rows"],
        "remote graph join differs",
    )
    return {
        "schema_version": 1,
        "hub_revision": hub_revision,
        "snapshot_id": candidate["snapshot_id"],
        "publication_payload_sha256": candidate["publication_payload_sha256"],
        "objects": observed,
        "actual_object_bytes_verified": len(payloads),
        "joined_rows": len(joined),
        "node_vector_rows": candidate["node_vector_rows"],
        "row_limit": ROW_LIMIT,
        "duckdb_remote_urls": urls,
        "duckdb_query": JOIN_SQL,
        "publication_verified": True,
        "remote_read_verified": True,
        "independent_retrieval_qualified": False,
        "numerical_reference_qualified": False,
        "scientific_admission": False,
    }


def query_inputs(identity: str, items: list[Record]) -> tuple[Record, Record]:
    """Prepare offline query vectors against the same learned index, without labels."""
    corpus: Record = {"schema_version": 1, "documents": []}
    corpus["corpus_sha256"] = dense.content_digest(corpus, "corpus_sha256")
    queries = {
        "schema_version": 1,
        "items": items,
        "indexed_embedding_identity": identity,
    }
    queries["queries_sha256"] = dense.content_digest(queries, "queries_sha256")
    return corpus, queries


def query(
    snapshot: Record,
    text: str,
    cache: Path,
    *,
    offline: bool = True,
    top_k: int = 5,
    mode: str = "hybrid",
    evidence_root: Path | None = None,
) -> Record:
    """Encode the query with the same fixed model; never project hashes into a learned index."""
    require(0 < len(text.encode()) <= 4096, "query exceeds its bound")
    require(mode in ("dense", "hybrid"), "learned query requires a vector ranking mode")
    ok, errors = graph.verify_graph_gate(snapshot)
    require(ok, "query graph gate failed: " + "; ".join(errors))
    identity = graph.validate_dense_index(snapshot)
    if identity is None:
        raise ValueError("learned-query route requires the learned biomedical index")
    corpus, queries = query_inputs(identity, [{"id": "query", "title": "", "current_text": text}])
    receipt = dense.encode(corpus, queries, cache, graph.DENSE_MODEL, offline)
    require(receipt["embedding_spec"] == _expected_spec(), "query model differs from index")
    vector = _vectors(receipt["queries"], ["query"])["query"]
    return {
        "snapshot_id": snapshot["snapshot_id"],
        "embedding_identity": identity,
        "query_sha256": queries["queries_sha256"],
        "mode": mode,
        "results": graph.hybrid_query(
            snapshot,
            text,
            top_k=top_k,
            query_vector=vector,
            embedding_identity=identity,
            mode=mode,
            evidence_root=evidence_root,
        ),
        "independent_retrieval_qualified": False,
        "scientific_admission": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare-inputs", "generate", "query"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--source-revision")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--cold-receipt", type=Path)
    parser.add_argument("--warm-receipt", type=Path)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--query", default="")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--mode", choices=("dense", "hybrid"), default="hybrid")
    parser.add_argument("--with-evidence", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "query":
            if args.snapshot is None or args.cache_dir is None:
                raise ValueError("snapshot/cache required")
            result = query(
                read_record(args.snapshot),
                args.query,
                args.cache_dir,
                offline=args.offline,
                top_k=args.top_k,
                mode=args.mode,
                evidence_root=args.root if args.with_evidence else None,
            )
        else:
            if args.output_dir is None or args.source_revision is None:
                raise ValueError("output/revision required")
            if args.command == "prepare-inputs":
                prepared = prepare_inputs(args.root, args.source_revision)
                dense.reject_symlinks(args.output_dir)
                require(
                    args.output_dir.absolute().resolve() == args.output_dir.absolute()
                    and not args.output_dir.resolve().is_relative_to(args.root.resolve()),
                    "input export path must be external and canonical",
                )
                args.output_dir.mkdir(parents=True, exist_ok=False)
                for name, value in (
                    ("graph-input.json", prepared["snapshot"]),
                    ("corpus.json", prepared["corpus"]),
                    ("queries.json", prepared["queries"]),
                ):
                    write_object(args.output_dir / name, canonical(value) + b"\n")
                result = {
                    "source_revision": args.source_revision,
                    "corpus": str(args.output_dir / "corpus.json"),
                    "queries": str(args.output_dir / "queries.json"),
                    "source_graph_sha256": prepared["snapshot"]["snapshot_id"],
                    "scientific_admission": False,
                }
            else:
                if args.cold_receipt is None or args.warm_receipt is None:
                    raise ValueError("both receipts required")
                require(
                    args.cold_receipt.absolute() != args.warm_receipt.absolute(),
                    "distinct encoder receipts required",
                )
                result = generate(
                    args.root,
                    args.output_dir,
                    args.source_revision,
                    read_record(args.cold_receipt, MAX_ENCODER_RECEIPT_BYTES),
                    read_record(args.warm_receipt, MAX_ENCODER_RECEIPT_BYTES),
                )
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
        return 0
    except (ValueError, OSError, KeyError, TypeError, ImportError) as error:
        print(f"Graph snapshot error: {type(error).__name__}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
