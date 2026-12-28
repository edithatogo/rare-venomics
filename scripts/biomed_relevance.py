#!/usr/bin/env python3
"""Reproduce the fixed public metadata comparison. No clinical or triage decisions."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import dense_encoder as encoder
import dense_retrieval as retrieval
from t05_n2_incremental_info import paired_cluster_bootstrap_ci

Record = dict[str, Any]
ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "research/qualification/biomed-relevance-2026-12-28"
FREEZE = "e7e83cfa9ab4cd84964881c0ec842fa50aff6b987cf5be5b16e8a3a0397bc408"
METHODS = ("minilm", "bge-small", "medembed-small-int8")


def checked(path: Path, digest: str) -> bytes:
    data = encoder.read_bounded(path, encoder.MAX_INPUT_BYTES)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Frozen input changed: {path.name}")
    return data


def load_study() -> Record:
    """Verify the exact review, analysis plan, public record map and model locks."""
    freeze = encoder.parse_json_object(checked(PANEL / "freeze.json", FREEZE))
    data: Record = {}
    for name, digest in freeze["inputs"].items():
        # Preserve the original prompt byte for byte under its plain-text archive name.
        path = "review-rules.txt" if name == "review-rules.md" else name
        raw = checked(PANEL / path, digest)
        if name.endswith(".json"):
            data[Path(name).stem] = encoder.parse_json_object(raw)
    for key, source in data["sources"]["evidence_paths"].items():
        records = encoder.parse_json_object(checked(ROOT / source["path"], source["sha256"]))
        rows = records[source["array"]]
        for ref in data["sources"]["documents"]:
            if ref["source"] != key:
                continue
            row = rows[ref["row"]]
            if key == "hpo":
                if ref["link"] != row["source_url"] or ref["byte_end_exclusive"] > row["bytes"]:
                    raise ValueError("Ontology locator mismatch")
            elif ref["doi"] != row.get("identifiers", row)["doi"]:
                raise ValueError("Publication locator mismatch")
    checked(Path(encoder.__file__), freeze["encoder_sha256"])
    checked(ROOT / "scripts/t05_n2_incremental_info.py", freeze["bootstrap_sha256"])
    checked(encoder.MODEL_LOCK, freeze["model_lock_sha256"])
    checked(encoder.REQUIREMENTS, freeze["requirements_sha256"])
    data["freeze"] = freeze
    return data


def prepare(study: Record) -> tuple[Record, Record]:
    """Only the fixed card text, bare questions and their opaque IDs reach the encoder."""
    panel = study["panel"]
    corpus = retrieval.sealed(
        {"schema_version": 1, "documents": panel["documents"]}, "corpus_sha256"
    )
    items = [{"id": q["id"], "title": q["question"], "current_text": ""} for q in panel["queries"]]
    queries = retrieval.sealed({"schema_version": 1, "items": items}, "queries_sha256")
    return corpus, queries


def measure(folder: Path, model: str) -> None:
    """Use the existing locked encoder in fresh processes. Keep vectors local."""
    if model not in METHODS or encoder.load_model_lock(model)["gated"] is not False:
        raise ValueError("Unsupported model")
    encoder.reject_symlinks(folder)
    corpus, queries = prepare(load_study())
    folder.mkdir(parents=True, exist_ok=False)
    retrieval.write_json(folder / "corpus.json", corpus)
    retrieval.write_json(folder / "queries.json", queries)
    durations: Record = {}
    for phase in ("cold", "warm"):
        command = [
            sys.executable,
            "-B",
            "-W",
            "error",
            encoder.__file__,
            "--corpus",
            str(folder / "corpus.json"),
            "--queries",
            str(folder / "queries.json"),
            "--cache-dir",
            str(folder / "cache"),
            "--model",
            model,
            "--output",
            str(folder / f"{phase}.json"),
        ]
        start = time.perf_counter()
        subprocess.run(
            command + (["--offline"] if phase == "warm" else []), check=True, timeout=600
        )
        durations[phase] = time.perf_counter() - start
    retrieval.write_json(folder / "wall.json", durations)


def same(left: object, right: object) -> bool:
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False
    )


def positive(value: Any) -> bool:
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def replay(study: Record, folder: Path, model: str) -> tuple[list[Record], Record]:
    """Reconstruct both complete rankings. Report no text or vectors."""
    corpus, queries = prepare(study)
    wall = retrieval.read_json(folder / "wall.json")
    spec = encoder.load_model_lock(model)
    if model not in METHODS or spec["gated"] is not False:
        raise ValueError("Unsupported model")
    versions = dict(
        line.split(" ")[0].split("==") for line in encoder.REQUIREMENTS.read_text().splitlines()
    )
    documents = [row["id"] for row in corpus["documents"]]
    questions = [row["id"] for row in queries["items"]]
    size = len(documents) + len(questions)
    records: Record = {}
    runs: Record = {}
    rankings: list[list[Record]] = []
    counts = {
        "document_chunks",
        "query_chunks",
        "truncated_chunks",
        "maximum_original_chunk_tokens",
        "tokens_before_truncation",
        "tokens_after_truncation",
    }
    allowed = counts | {
        "runtime_identity",
        "runtime_versions",
        "cache",
        "peak_rss_scope",
        "elapsed_seconds",
        "inference_seconds",
        "peak_rss_bytes",
    }
    for phase in ("cold", "warm"):
        receipt = retrieval.read_json(folder / f"{phase}.json")
        lock = receipt["embedding_spec"]
        if (
            set(lock)
            != set(spec) | {"backend", "model_lock_sha256", "requirements_sha256", "chunking"}
            or not same({key: lock[key] for key in spec}, spec)
            or any(set(v) != {"id", "vector"} for v in receipt["documents"] + receipt["queries"])
            or lock["backend"] != "onnxruntime-cpu"
            or lock["model_lock_sha256"] != encoder.MODEL_LOCK_SHA256
            or lock["requirements_sha256"] != encoder.REQUIREMENTS_SHA256
            or not same(
                lock["chunking"],
                {
                    "method": "paragraph_order_whitespace",
                    "max_words": encoder.CHUNK_WORDS,
                    "input": "title_then_current_text",
                    "aggregation": "mean_of_l2_chunk_vectors_then_l2",
                },
            )
            or receipt["quality_qualified"] is not False
            or receipt["quality_holds"]
            != ["held_out_real_cases_not_qualified", "onnx_reference_numerics_not_qualified"]
            or [x["id"] for x in receipt["documents"]] != documents
            or [x["id"] for x in receipt["queries"]] != questions
        ):
            raise ValueError("Receipt identity mismatch")
        offline = phase == "warm"
        diagnostics: Record = receipt["diagnostics"]
        if set(diagnostics) != allowed:
            raise ValueError("Unexpected diagnostic fields")
        diag: Record = {key: diagnostics[key] for key in sorted(allowed)}
        if (
            diag["peak_rss_scope"] != "process_high_water_mark"
            or type(diag["peak_rss_bytes"]) is not int
            or any(type(diag[key]) is not int for key in counts)
            or (offline and any(diag[key] != runs["cold"]["diagnostics"][key] for key in counts))
        ):
            raise ValueError("Invalid counts, memory scope or replay token mismatch")
        pins = [{"name": k, **p, "hit": offline} for k, p in spec["assets"].items()]
        if not same(diag["cache"], {"offline": offline, "assets": pins}):
            raise ValueError("Cache or downloaded asset mismatch")
        identity = diag["runtime_identity"]
        if (
            not same(diag["runtime_versions"], versions)
            or identity != {"python": "3.12.16", "platform": "linux", "architecture": "x86_64"}
            or not all(
                positive(v)
                for v in (
                    wall[phase],
                    diag["elapsed_seconds"],
                    diag["inference_seconds"],
                    diag["peak_rss_bytes"],
                )
            )
            or not wall[phase] >= diag["elapsed_seconds"] >= diag["inference_seconds"]
        ):
            raise ValueError("Unexpected runtime or resource measurement")
        if (
            (diag["document_chunks"], diag["query_chunks"]) != (len(documents), len(questions))
            or diag["truncated_chunks"] != 0
            or diag["tokens_before_truncation"] != diag["tokens_after_truncation"]
            or not 0 < diag["maximum_original_chunk_tokens"] <= spec["max_tokens"]
            or not size
            <= diag["tokens_before_truncation"]
            <= size * diag["maximum_original_chunk_tokens"]
        ):
            raise ValueError("Unexpected tokenization or truncation hold")
        order, _ = retrieval.rank_candidates(corpus, queries, receipt, top_k=len(documents))
        if any(r["exact_ids"] or r["unresolved_package_ids"] for r in order):
            raise ValueError("Panel must have no explicit package IDs")
        rankings.append(order)
        records[phase] = receipt
        runs[phase] = {
            "receipt_sha256": receipt["receipt_sha256"],
            "wall_seconds": wall[phase],
            "records_per_second": size / wall[phase],
            "document_vectors_json_bytes": len(
                json.dumps(receipt["documents"], separators=(",", ":")).encode()
            ),
            "diagnostics": diag,
        }
    cold, warm = records["cold"], records["warm"]
    maximum = max(
        abs(a - b)
        for group in ("documents", "queries")
        for left, right in zip(cold[group], warm[group], strict=True)
        for a, b in zip(left["vector"], right["vector"], strict=True)
    )
    tolerance = study["protocol"]["execution"]["max_replay_absolute_difference"]
    if maximum > tolerance or rankings[0] != rankings[1]:
        raise ValueError("Cold and offline ranks or vectors differ")
    return rankings[0], {
        "runs": runs,
        "spec": spec,
        "maximum_absolute_difference": maximum,
        "ranking_sha256": retrieval.content_digest({"orders": rankings[0]}, "digest"),
        "document_index_float32_bytes": len(documents) * spec["dimensions"] * 4,
        "asset_bytes": sum(pin["size_bytes"] for pin in spec["assets"].values()),
    }


def score(ranking: list[str], judgment: Record) -> Record:
    """Count questions, so two hard alternatives in one answer count only once."""
    relevant: set[str] = set(judgment["relevant"])
    foils = set(judgment["foils"])
    top = ranking[:10]
    if len(set(top)) != len(top) or relevant & foils or judgment["unjudged"]:
        raise ValueError("Expected unique results and complete, disjoint judgments")
    alternatives = [i for i, key in enumerate(top, 1) if key in foils]
    result: Record = {
        "candidates": bool(top),
        "foil_at_1": 1 in alternatives,
        "foil_at_10": bool(alternatives),
    }
    if not relevant:
        return result
    ranks = [i for i, key in enumerate(top, 1) if key in relevant]
    ideal = math.fsum(1 / math.log2(k + 2) for k in range(min(10, len(relevant))))
    return {
        **result,
        "ndcg_at_10": math.fsum(1 / math.log2(k + 1) for k in ranks) / ideal,
        "recall_at_5": sum(i <= 5 for i in ranks) / len(relevant),
        "recall_at_10": len(ranks) / len(relevant),
        "mrr_at_10": 1 / ranks[0] if ranks else 0.0,
        "first_source_matches": 1 in ranks,
        "foil_ahead": bool(alternatives and (not ranks or alternatives[0] < ranks[0])),
    }


def summarize(rows: list[Record], bootstrap: Record) -> Record:
    eligible = [r for r in rows if "ndcg_at_10" in r]
    absent = [r for r in rows if "ndcg_at_10" not in r]
    groups: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in eligible:
        groups[row["stream"], row["group"]].append(row["delta"])
    paired = None
    if len(groups) >= 2:
        ordered = [groups[key] for key in sorted(groups)]
        paired = paired_cluster_bootstrap_ci(
            [math.fsum(group) for group in ordered],
            unit_sizes=[len(group) for group in ordered],
            seed=bootstrap["seed"],
            n_replicates=bootstrap["replicates"],
        )
    return {
        "queries": len(rows),
        "answerable": len(eligible),
        "answerable_groups": len(groups),
        "unjudged_positions": 0,
        "no_match": len(absent),
        "no_match_with_candidates": sum(r["candidates"] for r in absent),
        "no_match_foil_at_1": sum(r["foil_at_1"] for r in absent),
        "no_match_foil_at_10": sum(r["foil_at_10"] for r in absent),
        "all_foil_at_1": sum(r["foil_at_1"] for r in rows),
        "all_foil_at_10": sum(r["foil_at_10"] for r in rows),
        "foil_ahead": sum(r["foil_ahead"] for r in eligible),
        "means": {
            key: math.fsum(r[key] for r in eligible) / len(eligible)
            for key in (
                "ndcg_at_10",
                "recall_at_5",
                "recall_at_10",
                "mrr_at_10",
                "first_source_matches",
                "delta",
            )
        }
        if eligible
        else {},
        "paired_ndcg_vs_lexical": paired,
    }


def evaluate(study: Record, candidates: dict[str, dict[str, list[str]]]) -> Record:
    """Reproduce every pooled and stratified result using only the top ten IDs."""
    queries = study["panel"]["queries"]
    meta = study["sources"]["queries"]
    truth = study["judgments"]["judgments"]
    documents = {d["id"] for d in study["panel"]["documents"]}
    methods = {"lexical", *METHODS, *(name + "+lexical" for name in METHODS)}
    if set(candidates) != methods:
        raise ValueError("Missing or unexpected retrieval arm")
    expected = {q["id"] for q in queries}
    results: Record = {}
    for method in sorted(methods):
        ranks = candidates[method]
        if type(ranks) is not dict or set(ranks) != expected:
            raise ValueError("Query coverage mismatch")
        subsets: dict[str, list[Record]] = defaultdict(list)
        for q, source, judgment in zip(queries, meta, truth, strict=True):
            key, task = q["id"], q["task"]
            ids = ranks[key]
            if (
                key != source["id"]
                or key != judgment["id"]
                or type(ids) is not list
                or len(ids) > 10
                or (method != "lexical" and len(ids) != 10)
                or set(ids) - documents
            ):
                raise ValueError("Ranking or question identity mismatch")
            outcome = score(ids, judgment)
            if "ndcg_at_10" in outcome:
                base = score(candidates["lexical"][key], judgment)
                outcome["delta"] = outcome["ndcg_at_10"] - base["ndcg_at_10"]
            stream = source["stream"]
            for label in ("all", stream, task, f"{stream}/{task}"):
                subsets[label].append({**source, **outcome})
        results[method] = {
            label: summarize(records, study["protocol"]["quality"]["bootstrap"])
            for label, records in sorted(subsets.items())
        }
    return results


def report(folder: Path) -> Record:
    study = load_study()
    corpus, queries = prepare(study)
    candidates: dict[str, dict[str, list[str]]] = {}
    observations: Record = {}
    for model in METHODS:
        order, observations[model] = replay(study, folder / model, model)
        for key, method in (
            ("lexical", "lexical"),
            ("dense", model),
            ("hybrid", model + "+lexical"),
        ):
            ranks = {row["id"]: row[key][:10] for row in order}
            if method in candidates and candidates[method] != ranks:
                raise ValueError("Lexical control changed between runs")
            candidates[method] = ranks
    return retrieval.sealed(
        {
            "schema_version": 1,
            "freeze_sha256": FREEZE,
            "corpus_sha256": corpus["corpus_sha256"],
            "queries_sha256": queries["queries_sha256"],
            "ranking_source_sha256": hashlib.sha256(
                Path(retrieval.__file__).read_bytes()
            ).hexdigest(),
            "resources": observations,
            "candidates": candidates,
            "metrics": evaluate(study, candidates),
            "numerical_reference_qualified": False,
            "scientific_admission": False,
            "model_promoted": False,
            "writes_enabled": False,
        },
        "report_sha256",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    run = actions.add_parser("measure", help="Encode fixed public text from an empty cache")
    run.add_argument("--model", required=True, choices=METHODS)
    run.add_argument("--folder", type=Path, required=True)
    process = actions.add_parser("report", help="Compare the six local receipts offline")
    process.add_argument("--folder", type=Path, required=True)
    process.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "measure":
        measure(args.folder / args.model, args.model)
    else:
        retrieval.write_json(args.output, report(args.folder))


if __name__ == "__main__":
    main()
