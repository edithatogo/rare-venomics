#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay the frozen public advisory panel using the existing offline CPU caches."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

import advisory_reference_evaluation as reference
import advisory_reranker as reranker
import advisory_triage as triage
import dense_encoder as encoder
import dense_retrieval as dense

STUDY = Path(__file__).resolve().parents[1] / "research/qualification/advisory-public-2026-12-27"
INPUTS = ("snapshot.json", "protocol.json", "judgments.json", "inventory.json", "reference.json")
FROZEN = "c599490ac5307b34dbf12cefc6b3133c73b109d094ded9cb184f201560597639"
RESULTS = ("embeddings.json", "lexical-scores.json", "hybrid-scores.json", "comparison.json")
Record = dict[str, Any]


def read_protocol(directory: Path) -> Record:
    """Verify all five original inputs before preparing or scoring any cases."""
    raw = {name: encoder.read_bounded(directory / name, triage.MAX_JSON_BYTES) for name in INPUTS}
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in raw.items()}
    if triage.json_sha256(hashes) != FROZEN:
        raise ValueError("Frozen public inputs changed")
    return {key.removesuffix(".json"): encoder.parse_json_object(data) for key, data in raw.items()}


def consensus(left: Record, right: Record) -> Record:
    decisions: Record = {}
    for kind in triage.KINDS:
        a, b = left[kind], right[kind]
        if a is None or b is None or sorted(a) != sorted(b):
            decisions[kind] = {"status": "unresolved", "relevant_ids": []}
        else:
            decisions[kind] = {"status": "positive" if a else "none", "relevant_ids": sorted(a)}
    return decisions


def original_request(inputs: Record, root: Path) -> Record:
    """Bind the reference to both reviews, current-text snapshots and historical catalogue."""
    policy, frozen, inventory = inputs["protocol"], inputs["reference"], inputs["inventory"]
    snapshot = inputs["snapshot"]
    catalogue = triage.load_json(root / "conductor/triage-candidates.json")
    manifest = triage.load_json(root / "conductor/work-packages.json")
    if triage.json_sha256(manifest) != triage.json_sha256(
        {
            "schema_version": 1,
            "repository": policy["repository"],
            "packages_dir": "conductor/work-packages",
        }
    ):
        raise ValueError("Unexpected package catalogue")
    request = triage.prepare(snapshot, root, catalogue, top_k=policy["shortlist_per_kind"])
    if (
        catalogue != inventory["catalogue"]
        or request["package_sources"] != inventory["package_sources"]
        or request["input_sha256"] != policy["snapshot_sha256"]
        or triage.json_sha256(inventory) != policy["inventory_sha256"]
        or frozen["temporal_cutoffs"] != policy["temporal_cutoffs"]
        or inputs["judgments"]["judged_at"] != frozen["frozen_at"]
    ):
        raise ValueError("Inventory or observation identity differs")
    for item, case, panel, record in zip(
        request["items"],
        policy["case_register"],
        inputs["judgments"]["items"],
        frozen["records"],
        strict=True,
    ):
        first, second = panel["reviews"]
        if (
            item["id"] != case["item_id"]
            or item["id"] != panel["item_id"]
            or record
            != {
                "item_id": item["id"],
                "case_sha256": reference.case_digest(item),
                "split": case["split"],
                "family_id": case["family_id"],
                "judgments": consensus(first, second),
            }
        ):
            raise ValueError("Reference differs from blinded reviews or partition")
    return request


def check_runtime(details: Record, dense_model: bool) -> None:
    """Verify receipt declarations without requiring the model runtime for readback."""
    identity = details["runtime_identity"] if dense_model else details
    versions = details["runtime_versions" if dense_model else "versions"]
    lock = encoder.read_bounded(encoder.REQUIREMENTS, 32 * 1024)
    expected = dict(row.split(" ", 1)[0].split("==", 1) for row in lock.decode().splitlines())
    peak = details["peak_rss_bytes" if dense_model else "process_peak_rss_bytes"]
    elapsed, inference = details["elapsed_seconds"], details["inference_seconds"]
    if (
        hashlib.sha256(lock).hexdigest() != encoder.REQUIREMENTS_SHA256
        or (identity["python"], identity["platform"], identity["architecture"])
        != ("3.12.16", "linux", "x86_64")
        or versions != expected
        or type(peak) is not int
        or peak <= 0
        or type(elapsed) not in (float, int)
        or type(inference) not in (float, int)
        or not 0 < inference <= elapsed < float("inf")
    ):
        raise ValueError("Unexpected runtime or resource evidence")


def check_scores(request: Record, scores: Record) -> None:
    meta = scores["metadata"]
    check_runtime(meta, False)
    count = meta["tokenization"]["truncated_pairs"]
    if (
        scores["model_id"] != reranker.MODEL_ID
        or scores["model_revision"] != reranker.MODEL_REVISION
        or scores["backend"] != reranker.BACKEND
        or meta["model_executed"] is not True
        or meta["offline"] is not True
        or meta["asset_sha256"] != {name: pin["sha256"] for name, pin in reranker.ASSETS.items()}
        or meta["model_lock_sha256"] != reranker.load_model_lock(reranker.MODEL_LOCK)
        or meta["requirements_lock_sha256"] != reranker.REQUIREMENTS_SHA256
        or meta["advisory_only"] is not True
        or meta["calibration"] != "not_established"
        or meta["score_semantics"] != reranker.SCORE_SEMANTICS
        or type(meta["pair_count"]) is not int
        or meta["pair_count"] != request["pair_count"]
        or type(count) is not int
        or not 0 <= count <= request["pair_count"]
        or meta["max_tokens"] != reranker.MAX_TOKENS
        or meta["repository_accuracy"] != "not_established"
        or any(
            meta[key] != request[key]
            for key in ("input_sha256", "catalogue_sha256", "packages_sha256")
        )
    ):
        raise ValueError("Reranker identity or scope differs")


def hybrid_request(inputs: Record, root: Path, embedded: Record) -> Record:
    spec = encoder.load_model_lock("bge-small")
    check_runtime(embedded["diagnostics"], True)
    observed = embedded["embedding_spec"]
    cache = embedded["diagnostics"]["cache"]
    assets = [{"name": name, **pin, "hit": True} for name, pin in spec["assets"].items()]
    if (
        any(observed.get(k) != v for k, v in spec.items())
        or observed["backend"] != "onnxruntime-cpu"
        or observed["model_lock_sha256"] != encoder.MODEL_LOCK_SHA256
        or observed["requirements_sha256"] != encoder.REQUIREMENTS_SHA256
        or cache["offline"] is not True
        or any(entry["hit"] is not True for entry in cache["assets"])
        or sorted(cache["assets"], key=lambda row: row["name"])
        != sorted(assets, key=lambda row: row["name"])
        or embedded["quality_qualified"] is not False
    ):
        raise ValueError("Dense identity or offline cache differs")
    return triage.prepare(
        inputs["snapshot"],
        root,
        inputs["inventory"]["catalogue"],
        top_k=inputs["protocol"]["shortlist_per_kind"],
        dense_embeddings=embedded,
        catalogue_path=root / "conductor/triage-candidates.json",
    )


def compare(
    inputs: Record,
    baseline: Record,
    hybrid: Record | None,
    original_scores: Record | None,
    hybrid_scores: Record | None,
) -> Record:
    """Preserve observable shortlists when a backend leaves a comparison incomplete."""
    policy = inputs["protocol"]
    methods: list[Record] = []
    unavailable: list[str] = []
    for name, request, ordering, scores in zip(
        policy["methods"],
        (baseline, baseline, hybrid, hybrid),
        ("lexical", "model", "lexical", "model"),
        (None, original_scores, None, hybrid_scores),
        strict=True,
    ):
        reason = None
        if request is None:
            reason = "Dense encoding unavailable"
        elif ordering == "model":
            if scores is None:
                reason = "Reranking unavailable"
            else:
                check_scores(request, scores)
        if reason:
            unavailable.append(name)
        methods.append(
            {
                "id": name,
                "ordering": ordering,
                "request": request,
                "score_receipt": scores,
                "unavailable_reason": reason,
            }
        )
    # Keep each paired evaluation inside the existing input size limit.
    pairs = [
        reference.evaluate(
            inputs["reference"], inputs["inventory"], [methods[0], method], top_k=policy["top_k"]
        )
        for method in methods[1:]
    ]
    return {
        "schema_version": 1,
        "frozen_inputs_sha256": FROZEN,
        "inventory_revision": policy["inventory_revision"],
        "method_order": policy["methods"],
        "complete": not unavailable,
        "unavailable_methods": unavailable,
        "paired_against": policy["methods"][0],
        "comparisons": pairs,
        "maintainer_corrections": None,
        "independent_quality_qualified": False,
        "label_writing_qualified": False,
        "writes_performed": False,
        "scientific_acceptance": False,
    }


def execute(root: Path, directory: Path, cache: Path | None) -> None:
    encoder.reject_symlinks(directory)
    inputs = read_protocol(STUDY)
    baseline = original_request(inputs, root)
    embeddings_path, original_path, hybrid_path, report_path = [
        directory / name for name in RESULTS
    ]
    if cache is None:
        if (
            directory.is_symlink()
            or any(p.is_symlink() for p in directory.iterdir())
            or {p.name for p in directory.iterdir()} != set(RESULTS)
        ):
            raise ValueError("Unexpected snapshot output inventory")
        vectors = dense.read_json(embeddings_path)
    else:
        directory.mkdir(parents=True, exist_ok=False)
        data = triage.prepare_dense_inputs(
            inputs["snapshot"], root, root / "conductor/triage-candidates.json"
        )
        if data is None:
            raise ValueError("Expected nonempty dense inputs")
        try:
            vectors = encoder.encode(
                *data, cache / "advisory-dense-model", "bge-small", offline=True
            )
        except Exception as exc:
            # Native CPU backends use extension-specific exceptions. A partial
            # report fails the job. Never catch validation or output errors here.
            print(f"Dense encoding failed ({type(exc).__name__})", file=sys.stderr)
            vectors = None
        else:
            dense.write_json(embeddings_path, vectors)
    hybrid = None if vectors is None else hybrid_request(inputs, root, vectors)
    scores: list[Record | None] = []
    for path, request in ((original_path, baseline), (hybrid_path, hybrid)):
        if request is None:
            scores.append(None)
            continue
        if cache is not None:
            try:
                result = reranker.score_request(
                    request, cache / "advisory-triage-model", offline=True
                )
            except Exception as exc:
                print(f"Reranking failed for {path.name} ({type(exc).__name__})", file=sys.stderr)
                scores.append(None)
                continue
            dense.write_json(path, result)
        scores.append(dense.read_json(path))
    comparison = compare(inputs, baseline, hybrid, scores[0], scores[1])
    if cache is not None:
        dense.write_json(report_path, comparison)
    if not comparison["complete"]:
        raise ValueError("Incomplete public panel, retained for diagnostics")
    if triage.json_sha256(dense.read_json(report_path)) != triage.json_sha256(comparison):
        raise ValueError("Public comparison differs from replay")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory-root", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline-cache", type=Path)
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    try:
        execute(args.inventory_root, args.output_dir, args.offline_cache)
    except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        print(f"Public snapshot unavailable ({type(exc).__name__})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
