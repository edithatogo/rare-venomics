"""Fixed public catalogue retrieval check. The encoder sees questions without judgments."""

from __future__ import annotations

import hashlib
import json
import os
import re
import resource
import sys
import time
from pathlib import Path
from statistics import fmean

import graphrag_snapshot as snap
from graphrag_snapshot import dense, graph, require

CASES = Path(__file__).with_name("cases.json")
CASE_SHA256 = "8a1eb97c2df52415a6886800634bf9df2d91583b84f327d20c2eed7760721daa"
METHODS = ("identifier_sql", "file_traversal", "lexical", "dense", "hybrid")
FILE_ID = re.compile(r"\bfile[.][0-9a-f]{24}\b")
K = 5


def frozen():
    raw = dense.read_bounded(CASES, 32768)
    require(hashlib.sha256(raw).hexdigest() == CASE_SHA256, "unreviewed cases")
    return dense.parse_json_object(raw)


def inputs(cases, identity):
    return snap.query_inputs(
        identity,
        [{"id": row["id"], "title": "", "current_text": row["text"]} for row in cases["cases"]],
    )


def allowed_links(snapshot, cases):
    """Bind both the candidate descriptions and directed citations supplied to the readers."""
    layers = snapshot["layers"]
    sources = graph._citations(layers["layer_2_study_context"], snap.ROOT)
    nodes = {node["id"]: node for key in graph.INPUT_LAYERS for node in layers[key]["nodes"]}
    records, links = [], {}
    for key in cases["candidate_ids"]:
        files = []
        for edge in sources.get(key, []):
            if edge["relation"] == "cohort_file":
                files.append(edge["target"])
                links[key, edge["target"]] = [item["id"] for item in edge["evidence"]]
        records.append({"id": key, "summary": nodes[key]["summary"], "listed_files": files})
    raw = (json.dumps(records, indent=2) + "\n").encode()
    require(hashlib.sha256(raw).hexdigest() == cases["candidate_list_sha256"], "catalogue changed")
    return links


def shortlist(snapshot, db, text, vector, identity, allowed, links):
    """Rank before consulting either reader. File lookup follows confirmed cohort-file edges."""
    ids = re.findall(r"\b(?:release:[a-z0-9-]+|cohort[.]GSE[0-9]+)\b", text)
    files = FILE_ID.findall(text)
    output = {}
    for method in METHODS:
        start = time.perf_counter()
        if method == "identifier_sql":
            rows = db.execute(
                "SELECT node_id FROM nodes WHERE node_id IN (SELECT unnest(?::VARCHAR[])) ORDER BY node_id",
                [ids],
            )
            ranking = [row[0] for row in rows.fetchall()]
        elif method == "file_traversal":
            ranking = sorted(
                {key for key, file in links if file in files and (not ids or key in ids)}
            )
        else:
            hits = graph.hybrid_query(
                snapshot,
                text,
                mode=method,
                top_k=snap.MAX_NODES,
                **(
                    {}
                    if method == "lexical"
                    else {"query_vector": vector, "embedding_identity": identity}
                ),
            )
            ranking = [hit["node_id"] for hit in hits]
        kept = [key for key in ranking if key in allowed][:K]
        citations = [
            {"source": key, "target": file, "evidence": links[key, file]}
            for key in kept
            for file in files
            if (key, file) in links and (not ids or key in ids)
        ]
        output[method] = {
            "ids": kept,
            "citations": citations,
            "seconds": time.perf_counter() - start,
        }
    return output


def score(cases, rankings, links):
    """Keep confirmed negatives in their own denominator. All emitted paths must have support."""
    require(list(rankings) == [q["id"] for q in cases["cases"]], "incomplete query set")
    require(all(set(rows) == set(METHODS) for rows in rankings.values()), "incomplete method set")
    ids = cases["candidate_ids"]
    summary = {}
    for split in ("development", "holdout"):
        summary[split] = {}
        for method in METHODS:
            positives, negatives, seconds = [], [], []
            cited = possible = 0
            for q in cases["cases"]:
                if q["split"] != split:
                    continue
                require(q["reader_a"] == q["reader_b"], "unresolved judgment")
                relevant = {ids[i - 1] for i in q["reader_a"]}
                row = rankings[q["id"]][method]
                hits = row["ids"]
                require(
                    len(set(hits)) == len(hits) <= K and set(hits) <= set(ids), "invalid ranking"
                )
                seconds.append(row["seconds"])
                files = FILE_ID.findall(q["text"])
                expected = [
                    {"source": key, "target": file, "evidence": links[key, file]}
                    for key in hits
                    for file in files
                    if (key, file) in links and key in relevant
                ]
                require(row["citations"] == expected, "missing or unsupported citation")
                possible += len(relevant) if files else 0
                cited += sum(item["source"] in relevant for item in expected)
                if not relevant:
                    negatives.append(bool(hits))
                    continue
                count = len(set(hits) & relevant)
                rr = next((1 / i for i, key in enumerate(hits, 1) if key in relevant), 0)
                positives.append((count / len(relevant), count / K, rr))
            recall, precision, mrr = map(fmean, zip(*positives, strict=True))
            summary[split][method] = {
                "positive_queries": len(positives),
                "no_answer_queries": len(negatives),
                "no_answer_false_positives": sum(negatives),
                "recall_at_5": recall,
                "precision_at_5": precision,
                "mrr_at_5": mrr,
                "cited_relevant_files": cited,
                "requested_file_links": possible,
                "unsupported_citations": 0,
                "mean_seconds": fmean(seconds),
                "max_seconds": max(seconds),
            }
    return summary


def evaluate(work, revision):
    start = time.perf_counter()
    dry = snap.read_record(work / "evidence/dry-run.json")
    require(
        dry["source_revision"] == revision
        and dry["scientific_admission"] is False
        and dry["status"] in {"dry_run_verified", "already_published_verified"},
        "unqualified graph",
    )
    graph_id = dry["snapshot_id"]
    for name in ("graph.json", "nodes.parquet"):
        raw = dense.read_bounded(work / "candidate" / name, snap.MAX_OBJECT_BYTES)
        pin = {
            "path_in_repo": f"graphrag/{graph_id}/{name}",
            "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
        require(dry["objects"].count(pin) == 1, "changed candidate")
    snapshot = snap.read_record(work / "candidate/graph.json")
    require(
        snapshot["snapshot_id"] == graph_id and graph.verify_graph_gate(snapshot)[0],
        "invalid graph",
    )
    identity = graph.validate_dense_index(snapshot)
    require(identity is not None, "learned index required")
    cases = frozen()
    links = allowed_links(snapshot, cases)
    corpus, queries = inputs(cases, identity)
    receipt = snap.read_record(work / "inputs/queries-offline.json")
    vectors = snap.encoder_vectors(
        {"corpus": corpus, "queries": queries}, receipt, True, snap.ROOT
    )["queries"]
    diagnostics = receipt["diagnostics"]
    require(diagnostics["truncated_chunks"] == 0, "query was truncated")
    _, _, duckdb = snap._libraries()
    with duckdb.connect(config={"threads": "2"}) as db:
        db.read_parquet(str(work / "candidate/nodes.parquet")).create_view("nodes")
        rankings = {
            q["id"]: shortlist(
                snapshot,
                db,
                q["text"],
                vectors[q["id"]],
                identity,
                set(cases["candidate_ids"]),
                links,
            )
            for q in cases["cases"]
        }
    summary = score(cases, rankings, links)
    limits = cases["thresholds"]
    lexical, hybrid = (summary["holdout"][k] for k in ("lexical", "hybrid"))
    elapsed = time.perf_counter() - start + diagnostics["elapsed_seconds"]
    peak = max(
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024, diagnostics["peak_rss_bytes"]
    )
    clears = (
        hybrid["recall_at_5"] - lexical["recall_at_5"] >= limits["recall_gain"]
        and hybrid["mrr_at_5"] - lexical["mrr_at_5"] >= limits["mrr_gain"]
        and hybrid["precision_at_5"] - lexical["precision_at_5"] >= limits["minimum_precision_gain"]
        and hybrid["no_answer_false_positives"] <= limits["no_answer_false_positives"]
        and hybrid["unsupported_citations"] <= limits["unsupported_citations"]
        and elapsed <= limits["total_seconds"]
        and peak <= limits["peak_process_bytes"]
    )
    return {
        "schema_version": 1,
        "scope": cases["scope"],
        "source_revision": revision,
        "snapshot_id": graph_id,
        "embedding_identity": identity,
        "cases_sha256": CASE_SHA256,
        "encoder_receipt_sha256": receipt["receipt_sha256"],
        "encoder_diagnostics": diagnostics,
        "total_seconds": elapsed,
        "peak_process_bytes": peak,
        "summary": summary,
        "rankings": rankings,
        "hybrid_clears_prespecified_margin": clears,
        "default_changed": False,
        "scientific_admission": False,
        "clinical_admission": False,
        "publication": False,
    }


if __name__ == "__main__":
    work = Path(os.environ["GRAPH_WORK"])
    if sys.argv[1:] == ["encode"]:
        identity = graph.validate_dense_index(snap.read_record(work / "candidate/graph.json"))
        require(identity is not None, "learned index required")
        corpus, queries = inputs(frozen(), identity)
        encoded = dense.encode(
            corpus, queries, work / "model-cache", graph.DENSE_MODEL, offline=True
        )
        snap._write(work / "inputs/queries-offline.json", snap.canonical(encoded) + b"\n")
    elif sys.argv[1:] == ["score"]:
        report = evaluate(work, os.environ["SOURCE_REVISION"])
        payload = snap.canonical(report) + b"\n"
        require(len(payload) <= 131072, "oversized ranking report")
        snap._write(work / "evidence/catalogue-relevance.json", payload)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
            print(f"sha256={hashlib.sha256(payload).hexdigest()}", file=out)
    else:
        raise SystemExit("Expected encode or score")
