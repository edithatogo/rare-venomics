"""Fixed public catalogue retrieval check. The encoder sees questions without judgments."""

from __future__ import annotations

import hashlib
import json
import os
import re
import resource
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from statistics import fmean
from typing import Any

import graphrag_snapshot as snap
from graphrag_snapshot import Record, dense, graph, require

Links = dict[tuple[str, str], list[str]]
Terms = dict[str, set[str]]

CASES = Path(__file__).with_name("cases.json")
CASE_SHA256 = "8a1eb97c2df52415a6886800634bf9df2d91583b84f327d20c2eed7760721daa"
CONFIRMATION_SHA256 = "0215bb4034acc43b2c75221ca34e91c8547d5104b03a6074bf177eec21075043"
METHODS = ("identifier_sql", "file_traversal", "lexical", "dense", "hybrid")
COMPARISON = (*METHODS, "conjunction")
SOURCE_ID = re.compile(r"\b(?:release:[a-z0-9-]+|cohort[.]GSE[0-9]+)\b")
FILE_ID = re.compile(r"\bfile[.][0-9a-f]{24}\b")
K = 5


def frozen() -> Record:
    raw = dense.read_bounded(CASES, 32768)
    require(hashlib.sha256(raw).hexdigest() == CASE_SHA256, "unreviewed cases")
    return dense.parse_json_object(raw)


def confirmation(cases: Record) -> Record:
    raw = dense.read_bounded(CASES.with_name("confirmation.json"), 32768)
    require(hashlib.sha256(raw).hexdigest() == CONFIRMATION_SHA256, "unreviewed confirmation")
    extra = dense.parse_json_object(raw)
    require(
        extra["previous_cases_sha256"] == CASE_SHA256
        and extra["candidate_list_sha256"] == cases["candidate_list_sha256"],
        "confirmation catalogue changed",
    )
    return dict(extra, candidate_ids=cases["candidate_ids"])


def inputs(
    cases: Record, identity: str, additional: Sequence[Record] = ()
) -> tuple[Record, Record]:
    return snap.query_inputs(
        identity,
        [
            {"id": row["id"], "title": "", "current_text": row["text"]}
            for row in (*cases["cases"], *additional)
        ],
    )


def catalogue(snapshot: Record, cases: Record) -> tuple[Links, Terms]:
    """Bind both the candidate descriptions and directed citations supplied to the readers."""
    layers = snapshot["layers"]
    sources = graph.confirmed_citations(layers["layer_2_study_context"], snap.ROOT)
    nodes = {node["id"]: node for key in graph.INPUT_LAYERS for node in layers[key]["nodes"]}
    records: list[Record] = []
    links: Links = {}
    for key in cases["candidate_ids"]:
        files: list[str] = []
        for edge in sources.get(key, []):
            if edge["relation"] == "cohort_file":
                files.append(edge["target"])
                links[key, edge["target"]] = [item["id"] for item in edge["evidence"]]
        records.append({"id": key, "summary": nodes[key]["summary"], "listed_files": files})
    raw = (json.dumps(records, indent=2) + "\n").encode()
    require(hashlib.sha256(raw).hexdigest() == cases["candidate_list_sha256"], "catalogue changed")
    return links, {r["id"]: set(graph.tokenize(r["summary"])) for r in records}


def conjunction(text: str, terms: Terms, links: Links) -> list[str]:
    """Require every explicit ID, listed link and recognized term in one public record."""
    ids, files = set(SOURCE_ID.findall(text)), FILE_ID.findall(text)
    words = graph.tokenize(FILE_ID.sub(" ", SOURCE_ID.sub(" ", text)))
    known = set[str]().union(*terms.values())
    required = {token for token in words if token in known or any(c.isdigit() for c in token)} - {
        "and",
        "with",
    }
    if not (ids or files or required):
        return []
    return sorted(
        key
        for key, description in terms.items()
        if ids <= {key} and required <= description and all((key, file) in links for file in files)
    )


def shortlist(
    snapshot: Record,
    db: Any,
    text: str,
    vector: list[float],
    identity: str | None,
    allowed: set[str],
    links: Links,
    terms: Terms | None = None,
) -> Record:
    """Rank before consulting either reader. File lookup follows confirmed cohort-file edges."""
    ids = SOURCE_ID.findall(text)
    files = dict.fromkeys(FILE_ID.findall(text))
    output: Record = {}
    for method in METHODS if terms is None else COMPARISON:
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
        elif method == "conjunction":
            if terms is None:
                raise ValueError("missing catalogue terms")
            ranking = conjunction(text, terms, links)
        else:
            hits = graph.hybrid_query(
                snapshot,
                text,
                mode=method,
                top_k=snap.MAX_NODES,
                query_vector=None if method == "lexical" else vector,
                embedding_identity=None if method == "lexical" else identity,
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


def score(cases: Record, rankings: Record, links: Links, *, confirm: bool = False) -> Record:
    """Keep confirmed negatives in their own denominator. All emitted paths must have support."""
    require(list(rankings) == [q["id"] for q in cases["cases"]], "incomplete query set")
    methods = COMPARISON if confirm else METHODS
    require(all(set(rows) == set(methods) for rows in rankings.values()), "incomplete method set")
    ids = cases["candidate_ids"]
    summary: Record = {}
    for split in ("development", "holdout"):
        summary[split] = {}
        for method in methods:
            positives: list[tuple[float, float, float]] = []
            negatives: list[bool] = []
            seconds: list[float] = []
            cited = possible = irrelevant = 0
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
                files = dict.fromkeys(FILE_ID.findall(q["text"]))
                named = SOURCE_ID.findall(q["text"])
                # In the second set a genuine file link can fail another requested qualifier.
                permitted = (set(named) if named else set(ids)) if confirm else relevant
                expected = [
                    {"source": key, "target": file, "evidence": links[key, file]}
                    for key in hits
                    for file in files
                    if (key, file) in links and key in permitted
                ]
                require(row["citations"] == expected, "missing or unsupported citation")
                possible += len(relevant) * len(files)
                cited += sum(item["source"] in relevant for item in expected)
                irrelevant += sum(item["source"] not in relevant for item in expected)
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
            if confirm:
                summary[split][method]["irrelevant_citations"] = irrelevant
    return summary


def passes_confirmation(scores: Record) -> bool:
    exact, hybrid = scores["conjunction"], scores["hybrid"]
    return (
        exact["unsupported_citations"] == exact["irrelevant_citations"] == 0
        and exact["no_answer_false_positives"] == 0 < hybrid["no_answer_false_positives"]
        and all(
            exact[k] >= hybrid[k]
            for k in ("recall_at_5", "precision_at_5", "mrr_at_5", "cited_relevant_files")
        )
    )


def evaluate(work: Path, revision: str) -> Record:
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
    if identity is None:
        raise ValueError("learned index required")
    cases = frozen()
    extra = confirmation(cases)
    links, terms = catalogue(snapshot, cases)
    corpus, queries = inputs(cases, identity, extra["cases"])
    receipt = snap.read_record(work / "inputs/queries-offline.json")
    vectors = snap.encoder_vectors(
        {"corpus": corpus, "queries": queries}, receipt, True, snap.ROOT
    )["queries"]
    diagnostics = receipt["diagnostics"]
    require(diagnostics["truncated_chunks"] == 0, "query was truncated")
    _, _, duckdb = snap.projection_libraries()
    with duckdb.connect(config={"threads": "2"}) as db:
        db.read_parquet(str(work / "candidate/nodes.parquet")).create_view("nodes")

        def rank(group: Record, labels: Terms | None = None) -> Record:
            return {
                q["id"]: shortlist(
                    snapshot, db, q["text"], vectors[q["id"]], identity, set(terms), links, labels
                )
                for q in group["cases"]
            }

        rankings = rank(cases)
        followup = rank(extra, terms)
    summary = score(cases, rankings, links)
    comparison = score(extra, followup, links, confirm=True)
    limits = cases["thresholds"]
    lexical, hybrid = (summary["holdout"][k] for k in ("lexical", "hybrid"))
    elapsed = time.perf_counter() - start + diagnostics["elapsed_seconds"]
    peak = max(
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024, diagnostics["peak_rss_bytes"]
    )
    within_budget = elapsed <= limits["total_seconds"] and peak <= limits["peak_process_bytes"]
    clears = (
        hybrid["recall_at_5"] - lexical["recall_at_5"] >= limits["recall_gain"]
        and hybrid["mrr_at_5"] - lexical["mrr_at_5"] >= limits["mrr_gain"]
        and hybrid["precision_at_5"] - lexical["precision_at_5"] >= limits["minimum_precision_gain"]
        and hybrid["no_answer_false_positives"] <= limits["no_answer_false_positives"]
        and hybrid["unsupported_citations"] <= limits["unsupported_citations"]
        and within_budget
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
        "confirmation": {
            "cases_sha256": CONFIRMATION_SHA256,
            "rankings": followup,
            "summary": comparison,
            "meets_criteria": within_budget and passes_confirmation(comparison["holdout"]),
        },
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
        if identity is None:
            raise ValueError("learned index required")
        cases = frozen()
        corpus, queries = inputs(cases, identity, confirmation(cases)["cases"])
        encoded = dense.encode(
            corpus, queries, work / "model-cache", graph.DENSE_MODEL, offline=True
        )
        snap.write_object(work / "inputs/queries-offline.json", snap.canonical(encoded) + b"\n")
    elif sys.argv[1:] == ["score"]:
        report = evaluate(work, os.environ["SOURCE_REVISION"])
        payload = snap.canonical(report) + b"\n"
        require(len(payload) <= 131072, "oversized ranking report")
        snap.write_object(work / "evidence/catalogue-relevance.json", payload)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as out:
            print(f"sha256={hashlib.sha256(payload).hexdigest()}", file=out)
    else:
        raise SystemExit("Expected encode or score")
