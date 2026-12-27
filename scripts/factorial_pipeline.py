#!/usr/bin/env python3
"""Content-addressed incremental factorial planner and gated tranche runner."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import itertools
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, cast

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import experiment_pipeline as ep  # noqa: E402
import gold_result_index as gold  # noqa: E402
import layered_hybrid_graphrag as lhg  # noqa: E402
import venomics_requalification as vreq  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TRANCHES_PATH = "research/registries/analysis-tranches.json"
_HEX_64_RE = re.compile(r"^[0-9a-f]{64}$")


def _canonical_sha256(obj: Any) -> str:
    return ep.digest(ep.canonical(obj))


def load_analysis_tranches(root: Path = ROOT) -> dict[str, Any]:
    """Load and validate research/registries/analysis-tranches.json."""
    path = root / TRANCHES_PATH
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or invalid JSON file: {TRANCHES_PATH}")
    raw: object = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=ep.unique,
        parse_constant=ep.reject_constant,
    )
    if not isinstance(raw, dict):
        raise ValueError("analysis-tranches.json root must be an object")
    cfg = cast(dict[str, Any], raw)
    if type(cfg.get("schema_version")) is not int or cfg["schema_version"] != 1:
        raise ValueError("Unsupported analysis-tranches schema_version")
    tranches_raw = cfg.get("tranches")
    if not isinstance(tranches_raw, list) or not tranches_raw:
        raise ValueError("analysis-tranches.json tranches must be a non-empty list")
    max_jobs = cfg.get("max_matrix_jobs")
    shard_size = cfg.get("default_shard_size")
    if (
        type(max_jobs) is not int
        or not 1 <= max_jobs <= 256
        or type(shard_size) is not int
        or not 1 <= shard_size <= 256
    ):
        raise ValueError("max_matrix_jobs and default_shard_size must be positive integers")
    concurrency = cfg.get("max_concurrent_jobs", min(max_jobs, 20))
    if type(concurrency) is not int or not 1 <= concurrency <= max_jobs:
        raise ValueError("max_concurrent_jobs must fit the bounded matrix")
    seen: set[str] = set()
    for t_raw in cast(list[Any], tranches_raw):
        if not isinstance(t_raw, dict):
            raise ValueError("Tranche entry must be an object")
        t = cast(dict[str, Any], t_raw)
        tid = t.get("id")
        mode = t.get("mode")
        mods = t.get("required_modalities")
        mod_values = cast(list[object], mods) if isinstance(mods, list) else []
        if (
            not isinstance(tid, str)
            or re.fullmatch(r"[a-z][a-z0-9_]{0,63}", tid) is None
            or tid in seen
            or mode not in ("single_dataset", "pairwise")
            or not isinstance(mods, list)
            or not mod_values
            or any(not isinstance(mod, str) or not mod for mod in mod_values)
            or len(mod_values) != len(set(mod_values))
            or not isinstance(t.get("version"), str)
            or not t["version"]
            or type(t.get("supports_confirmatory_freeze")) is not bool
            or not isinstance(t.get("default_params", {}), dict)
        ):
            raise ValueError(f"Invalid tranche specification: {tid!r}")
        seen.add(tid)
    return cfg


def compute_cell_id(
    tranche_id: str,
    tranche_version: str,
    params: dict[str, Any],
    input_sha256s: list[str],
    graph_rev: str,
    *,
    execution_binding: dict[str, Any] | None = None,
) -> str:
    """Compute content-addressed cell identifier for incremental execution."""
    return _canonical_sha256(
        {
            "tranche_id": tranche_id,
            "tranche_version": tranche_version,
            "params": params,
            "input_sha256s": sorted(input_sha256s),
            "graph_rev": graph_rev,
            "execution_binding": execution_binding,
        }
    )


def extract_datasets(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    l0 = snapshot["layers"]["layer_0_provenance"]
    datasets: list[dict[str, Any]] = []
    for node in cast(list[dict[str, Any]], l0["nodes"]):
        if node.get("kind") == "silver_dataset":
            datasets.append(
                {
                    "node_id": cast(str, node["id"]),
                    "dataset_id": cast(str, node["label"]),
                    "descriptor_kind": node.get("descriptor_kind"),
                    "modality": str(node.get("modality", "")),
                    "input_sha256": _canonical_sha256(node),
                }
            )
    datasets.sort(key=lambda d: d["dataset_id"])

    return datasets


def plan_factorial_cells(
    snapshot: dict[str, Any],
    tranches_cfg: dict[str, Any],
    *,
    existing_cell_ids: set[str] | None = None,
    shard_size: int | None = None,
    tier: str = "exploratory_atlas",
    freeze_sha256: str | None = None,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Plan gated, content-addressed factorial cells and shards."""
    ok, errs = lhg.verify_graph_gate(snapshot)
    if not ok:
        raise ValueError("Graph gate failed before factorial planning: " + "; ".join(errs))

    if tier not in ("exploratory_atlas", "confirmatory"):
        raise ValueError(f"Unsupported execution tier: {tier!r}")
    if tier == "confirmatory" and (
        not isinstance(freeze_sha256, str) or not _HEX_64_RE.fullmatch(freeze_sha256)
    ):
        raise ValueError("confirmatory tier requires a 64-char lowercase hex freeze_sha256")
    if tier == "exploratory_atlas" and freeze_sha256 is not None:
        raise ValueError("exploratory tier cannot use a freeze")
    cached = existing_cell_ids or set()
    prior = {edge["cell_id"]: edge for edge in snapshot["layers"]["layer_3_gold_results"]["edges"]}
    if not cached <= prior.keys():
        raise ValueError("Cache lacks graph-bound Gold evidence")
    eff_shard_size = (
        shard_size if shard_size is not None else int(tranches_cfg["default_shard_size"])
    )
    if type(eff_shard_size) is not int or not 1 <= eff_shard_size <= 256:
        raise ValueError("shard_size must be positive")
    max_matrix_jobs = int(tranches_cfg["max_matrix_jobs"])

    graph_rev = lhg.input_graph_rev(snapshot)
    execution_binding = source_contract(root)
    datasets = extract_datasets(snapshot)
    ep.require(
        any(d["descriptor_kind"] == "dataset" for d in datasets),
        "No Silver datasets in the input graph",
    )
    tranches = cast(list[dict[str, Any]], tranches_cfg["tranches"])

    cells: list[dict[str, Any]] = []
    status_counts: dict[str, int] = {
        "scheduled": 0,
        "skipped_cached": 0,
        "held": 0,
        "not_applicable": 0,
    }

    for tranche in tranches:
        tid = cast(str, tranche["id"])
        tver = cast(str, tranche["version"])
        mode = cast(str, tranche["mode"])
        req_mods = set(cast(list[str], tranche["required_modalities"]))
        params = {
            **cast(dict[str, Any], tranche.get("default_params", {})),
            "tier": tier,
            "freeze_sha256": freeze_sha256,
        }

        if mode == "single_dataset":
            for ds in datasets:
                cid = compute_cell_id(
                    tid,
                    tver,
                    params,
                    [ds["input_sha256"]],
                    graph_rev,
                    execution_binding=execution_binding,
                )
                if ds["modality"] not in req_mods:
                    status = "not_applicable"
                    reason = f"modality {ds['modality']!r} not in {sorted(req_mods)}"
                elif ds["descriptor_kind"] != "dataset":
                    status = "held"
                    reason = "stream reference lacks a dataset"
                elif tier == "confirmatory" and not tranche["supports_confirmatory_freeze"]:
                    status = "held"
                    reason = "tranche does not support confirmatory execution"
                elif cid in cached:
                    status = "skipped_cached"
                    reason = "existing Gold index entry"
                else:
                    status = "scheduled"
                    reason = "ready"
                status_counts[status] += 1
                cells.append(
                    {
                        "cell_id": cid,
                        "tranche_id": tid,
                        "tranche_version": tver,
                        "mode": mode,
                        "source_dataset_id": ds["dataset_id"],
                        "target_dataset_id": ds["dataset_id"],
                        "status": status,
                        "reason": reason,
                    }
                )
        else:
            for left, right in itertools.combinations(datasets, 2):
                cid = compute_cell_id(
                    tid,
                    tver,
                    params,
                    [left["input_sha256"], right["input_sha256"]],
                    graph_rev,
                    execution_binding=execution_binding,
                )
                if left["modality"] not in req_mods or right["modality"] not in req_mods:
                    status = "not_applicable"
                    reason = "incompatible dataset modality for pairwise tranche"
                elif tier == "confirmatory" and not tranche["supports_confirmatory_freeze"]:
                    status = "held"
                    reason = "tranche does not support confirmatory execution"
                else:
                    # Version 1 contains modality and cohort labels, but no reviewed
                    # dataset-pair mappings. No setting can supply missing evidence.
                    status = "held"
                    reason = "no reviewed dataset-pair linkage in the metadata snapshot"
                status_counts[status] += 1
                cells.append(
                    {
                        "cell_id": cid,
                        "tranche_id": tid,
                        "tranche_version": tver,
                        "mode": mode,
                        "source_dataset_id": left["dataset_id"],
                        "target_dataset_id": right["dataset_id"],
                        "status": status,
                        "reason": reason,
                    }
                )

    for cell in cells:
        if cell["status"] == "skipped_cached":
            edge = prior[cell["cell_id"]]
            if (
                edge["tier"] != tier
                or edge["freeze_sha256"] != freeze_sha256
                or any(
                    edge[k] != cell[k]
                    for k in ("tranche_id", "source_dataset_id", "target_dataset_id")
                )
            ):
                raise ValueError("Cached Gold metadata differs from planned cell")

    shards: list[dict[str, Any]] = []
    for tranche in tranches:
        tid = cast(str, tranche["id"])
        scheduled_ids = [
            c["cell_id"] for c in cells if c["tranche_id"] == tid and c["status"] == "scheduled"
        ]
        if not scheduled_ids:
            continue
        chunks = [
            scheduled_ids[i : i + eff_shard_size]
            for i in range(0, len(scheduled_ids), eff_shard_size)
        ]
        shard_count = len(chunks)
        for idx, chunk in enumerate(chunks):
            shards.append(
                {
                    "tranche_id": tid,
                    "shard_index": idx,
                    "shard_count": shard_count,
                    "cell_ids": chunk,
                }
            )

    if len(shards) > max_matrix_jobs:
        raise ValueError(f"Shard count {len(shards)} exceeds max_matrix_jobs {max_matrix_jobs}")

    plan: dict[str, Any] = {
        "schema_version": 1,
        "graph_rev": graph_rev,
        "execution_binding": execution_binding,
        "tranches_sha256": _canonical_sha256(tranches_cfg),
        "execution_scope": "metadata_only",
        "max_concurrent_jobs": tranches_cfg.get("max_concurrent_jobs", min(max_matrix_jobs, 20)),
        "tier": tier,
        "freeze_sha256": freeze_sha256,
        "total_cells": len(cells),
        "status_counts": status_counts,
        "shard_size": eff_shard_size,
        "shard_count": len(shards),
        "shards": shards,
        "cells": cells,
    }
    return {**plan, "plan_sha256": _canonical_sha256(plan)}


def execute_shard(
    snapshot: dict[str, Any],
    plan: dict[str, Any],
    *,
    tranche_id: str,
    shard_index: int = 0,
    root: Path = ROOT,
    tier: str = "exploratory_atlas",
    freeze_sha256: str | None = None,
    attempt_id: str = "attempt-1",
    include_snapshot: bool = True,
) -> dict[str, Any]:
    """Execute metadata work only; scientific consumers keep their fixed workflows."""
    ep.identifier(attempt_id)
    if tier not in ("exploratory_atlas", "confirmatory"):
        raise ValueError(f"Unsupported execution tier: {tier!r}")
    if tier == "confirmatory" and (
        not isinstance(freeze_sha256, str) or _HEX_64_RE.fullmatch(freeze_sha256) is None
    ):
        raise ValueError("confirmatory tier requires a 64-char lowercase hex freeze_sha256")

    if plan["tier"] != tier or plan["freeze_sha256"] != freeze_sha256:
        raise ValueError("Tier or freeze differs from plan")
    if plan["graph_rev"] != lhg.input_graph_rev(snapshot):
        raise ValueError("Stale input graph")
    cells = cast(list[dict[str, Any]], plan["cells"])
    cached = {c["cell_id"] for c in cells if c["status"] == "skipped_cached"}
    expected = plan_factorial_cells(
        snapshot,
        load_analysis_tranches(root),
        existing_cell_ids=cached,
        shard_size=plan["shard_size"],
        tier=tier,
        freeze_sha256=freeze_sha256,
        root=root,
    )
    if ep.canonical(plan) != ep.canonical(expected):
        raise ValueError("Changed factorial plan")
    return _shard_receipt(snapshot, plan, tranche_id, shard_index, attempt_id, include_snapshot)


def _shard_receipt(
    snapshot: dict[str, Any],
    plan: dict[str, Any],
    tranche_id: str,
    shard_index: int,
    attempt_id: str,
    include_snapshot: bool,
) -> dict[str, Any]:
    """Materialize one metadata receipt after the caller verifies the complete plan."""
    tier = plan["tier"]
    freeze_sha256 = plan["freeze_sha256"]
    selected = [c for c in plan["cells"] if tranche_id == "all" or c["tranche_id"] == tranche_id]
    if (
        not selected
        or type(shard_index) is not int
        or shard_index < 0
        or (tranche_id == "all" and shard_index != 0)
    ):
        raise ValueError("Unknown tranche or shard")
    matching_shards = [
        s
        for s in plan["shards"]
        if tranche_id == "all"
        or (s["tranche_id"] == tranche_id and s["shard_index"] == shard_index)
    ]
    if not matching_shards and (shard_index or any(c["status"] == "scheduled" for c in selected)):
        raise ValueError("Unknown tranche or shard")
    scheduled = {c["cell_id"]: c for c in selected if c["status"] == "scheduled"}
    gold_edges: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    for shard in matching_shards:
        for cid in shard["cell_ids"]:
            cell = scheduled[cid]
            edge = {
                "cell_id": cid,
                "tranche_id": cell["tranche_id"],
                "source_dataset_id": cell["source_dataset_id"],
                "target_dataset_id": cell["target_dataset_id"],
                "tier": tier,
                "freeze_sha256": freeze_sha256,
                "metric": "contract_readiness_concordance",
                "direction": "unassessed_metadata_only",
            }
            receipt = lhg.metadata_receipt(edge, plan["graph_rev"])
            gold_edges.append({**edge, "evidence_sha256": receipt["evidence_sha256"]})
            receipts.append(receipt)

    result: dict[str, Any] = {
        "schema_version": 1,
        "tranche_id": tranche_id,
        "shard_index": shard_index,
        "attempt_id": attempt_id,
        "graph_rev": plan["graph_rev"],
        "execution_binding_sha256": _canonical_sha256(plan["execution_binding"]),
        "cell_ids": [cid for shard in matching_shards for cid in shard["cell_ids"]],
        "tier": tier,
        "executed_count": len(gold_edges),
        "status": "metadata_only" if gold_edges else "no_scheduled_cells",
        "scientific_admission": False,
        "plan_sha256": plan["plan_sha256"],
        "tranche_dispositions": {
            k: sum(c["status"] == k for c in selected) for k in plan["status_counts"]
        },
        "gold_edges": gold_edges,
        "receipts": receipts,
    }
    if include_snapshot:
        result["updated_snapshot"] = lhg.merge_gold_edges(snapshot, gold_edges, receipts=receipts)
    return result


SOURCE_PATHS = (
    "scripts/factorial_pipeline.py",
    "scripts/medallion_gold.py",
    "research/qualification/medallion-gold-2026-12-26/study-reports.json",
    "scripts/gold_result_index.py",
    *gold.SILVER_READER,
    "scripts/layered_hybrid_graphrag.py",
    "scripts/silver_feature_lake.py",
    "scripts/dataset_backup_inventory.py",
    "scripts/study_graph_sources.py",
    "scripts/experiment_pipeline.py",
    "scripts/model_eval.py",
    "scripts/named_artifact_receiving.py",
    "tools/hf-release/publisher.py",
    "scripts/venomics_requalification.py",
    "research/registries/analysis-tranches.json",
    "research/experiments/pipeline.json",
)
HISTORICAL_REVISIONS = {
    "first-results": "818bc2bee80a0619b8d4659830e5cdb9d0ea7e00",
    "vit": "0471b1d2822a939a3de088d9f62f6a77e24e07b5",
}
RESULT_RECEIVERS: dict[str, dict[str, str]] = {
    "first-results": {
        "release_id": "2026-12-11-venomics-first-results",
        "workflow": "venomics-first-results.yml",
        "decision": "accepted_for_bounded_aggregate_publication",
    },
    "vit": {
        "release_id": "2026-12-11-venomics-vit-results",
        "workflow": "venomics-vit-results.yml",
        "decision": "accepted_complete_descriptive_family_supporting_reproducibility_benchmark",
    },
}


def source_contract(root: Path) -> dict[str, Any]:
    """Bind executable code, declared methods/parameters and the actual runtime."""
    return {
        "code": {name: ep.digest(ep.regular(root, name).read_bytes()) for name in SOURCE_PATHS},
        "environment": ep.execution_environment(root),
        "scope": "metadata_only; scientific execution retains fixed consumer contracts",
    }


def matrix_for_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Schedule every whole cell exactly once; no feature-family partitioning."""
    body = {key: value for key, value in plan.items() if key != "plan_sha256"}
    ep.require(plan.get("plan_sha256") == _canonical_sha256(body), "changed matrix plan")
    shards = plan["shards"]
    ep.require(len(shards) <= 256, "matrix exceeds hosted job bound")
    return {
        "include": [
            {"tranche_id": row["tranche_id"], "shard_index": str(row["shard_index"])}
            for row in shards
        ]
    }


def reconcile_shards(
    snapshot: dict[str, Any],
    plan: dict[str, Any],
    reports: list[dict[str, Any]],
    *,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Account for every planned cell; missing or failed attempts never become passes."""
    cached = {row["cell_id"] for row in plan["cells"] if row["status"] == "skipped_cached"}
    expected_plan = plan_factorial_cells(
        snapshot,
        load_analysis_tranches(root),
        existing_cell_ids=cached,
        shard_size=plan["shard_size"],
        tier=plan["tier"],
        freeze_sha256=plan["freeze_sha256"],
        root=root,
    )
    ep.require(ep.canonical(plan) == ep.canonical(expected_plan), "changed reconciliation plan")
    ep.require(len(reports) <= 1024, "too many shard attempts")
    scheduled = {(row["tranche_id"], row["shard_index"]): row["cell_ids"] for row in plan["shards"]}
    seen: set[tuple[str, int, str]] = set()
    completed: dict[tuple[str, int], dict[str, Any]] = {}
    failures: set[tuple[str, int]] = set()
    attempts: list[dict[str, Any]] = []
    for report in reports:
        key = (ep.text(report.get("tranche_id")), cast(int, report.get("shard_index")))
        ep.require(type(key[1]) is int, "invalid shard index")
        ep.require(key in scheduled, "unexpected tranche shard")
        attempt = ep.identifier(report.get("attempt_id"))
        identity = (*key, attempt)
        ep.require(identity not in seen, "duplicate shard attempt")
        seen.add(identity)
        ep.require(
            report.get("plan_sha256") == plan["plan_sha256"]
            and report.get("graph_rev") == plan["graph_rev"],
            "stale shard attempt",
        )
        if report.get("status") == "failed":
            ep.require(
                set(report)
                == {
                    "schema_version",
                    "status",
                    "tranche_id",
                    "shard_index",
                    "attempt_id",
                    "plan_sha256",
                    "graph_rev",
                    "error_type",
                    "scientific_admission",
                }
                and type(report["schema_version"]) is int
                and report["schema_version"] == 1
                and report["scientific_admission"] is False
                and report["error_type"] in {"ValueError", "OSError", "RuntimeError"},
                "invalid failed shard receipt",
            )
            failures.add(key)
        else:
            expected = _shard_receipt(snapshot, plan, *key, attempt, "updated_snapshot" in report)
            ep.require(
                ep.canonical(report) == ep.canonical(expected),
                "shard result differs from its fixed metadata receiver",
            )
            completed[key] = report
        attempts.append(
            {
                "tranche_id": key[0],
                "shard_index": key[1],
                "attempt_id": attempt,
                "status": report["status"],
                "receipt_sha256": _canonical_sha256(report),
            }
        )
    states: dict[str, str] = {}
    edges: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    for key, ids in scheduled.items():
        status = (
            "metadata_completed"
            if key in completed
            else "failed"
            if key in failures
            else "not_executed"
        )
        states.update(dict.fromkeys(ids, status))
        if key in completed:
            edges.extend(completed[key]["gold_edges"])
            receipts.extend(completed[key]["receipts"])
    cells = [{**row, "outcome": states.get(row["cell_id"], row["status"])} for row in plan["cells"]]
    counts = {
        state: sum(row["outcome"] == state for row in cells)
        for state in (
            "metadata_completed",
            "skipped_cached",
            "held",
            "not_applicable",
            "failed",
            "not_executed",
        )
    }
    ep.require(sum(counts.values()) == plan["total_cells"], "incomplete cell accounting")
    return {
        "schema_version": 1,
        "record_type": "factorial_reconciliation",
        "plan_sha256": plan["plan_sha256"],
        "graph_rev": plan["graph_rev"],
        "status": "metadata_complete" if len(completed) == len(scheduled) else "incomplete",
        "all_shards_succeeded": len(completed) == len(scheduled),
        "scientific_admission": False,
        "fresh_numerical_execution": False,
        "whole_family_partitioning": "cells only; no statistical family is split",
        "counts": counts,
        "cells": cells,
        "attempts": sorted(
            attempts, key=lambda row: (row["tranche_id"], row["shard_index"], row["attempt_id"])
        ),
        "updated_snapshot": lhg.merge_gold_edges(snapshot, edges, receipts=receipts),
    }


def consumer_intents(root: Path = ROOT) -> dict[str, Any]:
    """Describe existing fixed manual workflows without dispatching or bypassing gates."""
    config = ep.read_config(root / "research/experiments/pipeline.json")
    return {
        "schema_version": 1,
        "automatic_dispatch": False,
        "fresh_numerical_execution": False,
        "consumers": [
            {
                "receiver": name,
                "workflow": entry["workflow"],
                "ref": "main",
                "event": "workflow_dispatch",
                "inputs": {},
                "release_id": entry["release_id"],
                "registered": entry["release_id"] in config.releases,
                "freeze_sha256": vreq.ORIGINAL_FREEZES[name],
                "required_gate": "existing exact-current-main Strict and frozen consumer preflight",
                "family": "complete original consumer family; never a feature subset",
            }
            for name, entry in RESULT_RECEIVERS.items()
        ],
    }


def historical_result_contract(receiver: str, root: Path = ROOT) -> dict[str, Any]:
    """Resolve only the two existing, independently accepted public result families."""
    ep.require(receiver in RESULT_RECEIVERS, "unregistered result receiver")
    entry = RESULT_RECEIVERS[receiver]
    config = ep.read_config(root / "research/experiments/pipeline.json")
    registration = cast(dict[str, Any], config.releases[entry["release_id"]])
    manifest_value, raw = ep.load(ep.regular(root, ep.text(registration["manifest"])))
    manifest = cast(dict[str, Any], manifest_value)
    ep.require(
        ep.digest(raw) == registration["manifest_sha256"]
        and manifest["release_id"] == entry["release_id"]
        and manifest["repo_id"] == ep.HUB_REPOSITORY,
        "registered result manifest changed",
    )
    release = str(vreq.LANES[receiver]["release"])
    objects = [cast(dict[str, Any], row) for row in ep.sequence(manifest["objects"])]
    by_source = {row["source_path"]: row for row in objects if "source_path" in row}
    ep.require(len(by_source) == len(objects), "duplicate or missing result source path")
    n2_object = by_source[release + "/N2.json"]
    n2_value, n2_raw = ep.load(ep.regular(root, release + "/N2.json"))
    n2 = cast(dict[str, Any], n2_value)
    ep.require(
        ep.digest(n2_raw) == n2_object["sha256"]
        and len(n2_raw) == n2_object["size_bytes"]
        and n2["decision"] == entry["decision"]
        and n2["freeze_sha256"] == vreq.ORIGINAL_FREEZES[receiver],
        "original N2 scope changed",
    )
    execution, execution_raw = ep.load(ep.regular(root, release + "/execution.json"))
    execution_object = by_source[release + "/execution.json"]
    freeze = ep.regular(root, str(vreq.LANES[receiver]["analysis"]) + "/freeze.json")
    ep.require(
        ep.digest(freeze.read_bytes()) == vreq.ORIGINAL_FREEZES[receiver]
        and ep.digest(execution_raw) == vreq.ORIGINAL_EXECUTIONS[receiver]
        and execution_object["sha256"] == ep.digest(execution_raw)
        and execution_object["size_bytes"] == len(execution_raw),
        "original executed result changed",
    )
    expected = vreq.historical_outputs(root, receiver)
    selected: dict[str, dict[str, Any]] = {}
    for name, pin in expected.items():
        candidates = [
            by_source[source]
            for source in (release + "/payloads/" + name, release + "/payloads/" + name + ".gz")
            if source in by_source
        ]
        ep.require(len(candidates) == 1, "missing or ambiguous complete result object")
        ep.require(
            type(pin["size_bytes"]) is int and 0 < pin["size_bytes"] <= 256 * 1024 * 1024,
            "result expansion exceeds reviewed bound",
        )
        selected[name] = candidates[0]
    inputs = execution.get("inputs")
    ep.require(
        isinstance(inputs, list) and bool(cast(list[Any], inputs)), "original input family missing"
    )
    return {
        "receiver": receiver,
        "release_id": entry["release_id"],
        "registration": dict(registration),
        "manifest_sha256": ep.digest(raw),
        "n2_object": n2_object,
        "execution_object": execution_object,
        "execution_sha256": ep.digest(execution_raw),
        "protocol_sha256": n2["freeze_sha256"],
        "n2_sha256": ep.digest(n2_raw),
        "input_objects_sha256": _canonical_sha256(inputs),
        "expected_outputs": expected,
        "selected_objects": selected,
    }


def _verify_result_object(path: Path, obj: dict[str, Any], expected: dict[str, Any]) -> None:
    """Verify compressed identity and complete uncompressed bytes without unbounded allocation."""
    ep.model_eval.verify_artifact(path, obj["size_bytes"], obj["sha256"])
    size, digest = 0, hashlib.sha256()
    with path.open("rb") as raw_stream:
        stream = (
            gzip.GzipFile(fileobj=raw_stream)
            if str(obj["source_path"]).endswith(".gz")
            else raw_stream
        )
        with stream:
            while chunk := stream.read(min(1024 * 1024, expected["size_bytes"] - size + 1)):
                size += len(chunk)
                ep.require(
                    size <= expected["size_bytes"], "result expansion exceeds original family"
                )
                digest.update(chunk)
    ep.require(
        size == expected["size_bytes"] and digest.hexdigest() == expected["sha256"],
        "result bytes differ from accepted complete family",
    )


def receive_historical_result(receiver: str, revision: str, *, root: Path = ROOT) -> dict[str, Any]:
    """Read immutable Hub outputs directly; retain original science without fitting anew."""
    ep.require(
        os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted",
        "result readback requires the hosted route",
    )
    ep.sha(revision, 40)
    contract = historical_result_contract(receiver, root)
    registration = contract["registration"]
    ep.require(
        revision == HISTORICAL_REVISIONS[receiver]
        and (registration["mode"] != "reuse" or registration["revision"] == revision),
        "result reuse revision changed",
    )
    publisher_path = str(root / "tools/hf-release")
    if publisher_path not in sys.path:
        sys.path.insert(0, publisher_path)
    import publisher

    def receive(obj: dict[str, Any]) -> Path:
        cached = publisher.public_download(ep.HUB_REPOSITORY, obj["path_in_repo"], revision)
        # The pinned Hub SDK returns snapshot links to content-addressed cache blobs.
        # Resolve that SDK-owned pointer; the generic verifier still rejects links.
        path = cached.resolve(strict=True)
        ep.model_eval.verify_artifact(path, obj["size_bytes"], obj["sha256"])
        return path

    # Control objects and every output are actually read back, never inferred from a URI.
    for obj in (contract["n2_object"], contract["execution_object"]):
        receive(obj)
    for name, expected in sorted(contract["expected_outputs"].items()):
        obj = contract["selected_objects"][name]
        _verify_result_object(receive(obj), obj, expected)
    ep.require(historical_result_contract(receiver, root) == contract, "receiving source changed")
    return expected_historical_receipt(receiver, contract)


def expected_historical_receipt(receiver: str, contract: dict[str, Any]) -> dict[str, Any]:
    """Reference fields only. A matching document alone is not proof of remote readback."""
    registration = contract["registration"]
    revision = HISTORICAL_REVISIONS[receiver]
    outputs = [
        {key: expected[key] for key in ("path", "size_bytes", "sha256")}
        for _, expected in sorted(contract["expected_outputs"].items())
    ]
    n2 = contract["n2_object"]
    result = {
        "schema_version": 1,
        "record_type": "verified_historical_result",
        "receiver": receiver,
        "release_id": contract["release_id"],
        "source": {
            "repo_id": ep.HUB_REPOSITORY,
            "revision": revision,
            "path": n2["path_in_repo"],
            "sha256": n2["sha256"],
            "size_bytes": n2["size_bytes"],
        },
        "registered_manifest": {
            "repository": ep.REPOSITORY,
            "path": registration["manifest"],
            "sha256": contract["manifest_sha256"],
        },
        "protocol_sha256": contract["protocol_sha256"],
        "execution_sha256": contract["execution_sha256"],
        "n2_sha256": contract["n2_sha256"],
        "input_objects_sha256": contract["input_objects_sha256"],
        "output_family_sha256": _canonical_sha256(outputs),
        "outputs": outputs,
        "family": {
            "unit": "registered_output_objects",
            "expected": len(outputs),
            "complete": len(outputs),
            "held": 0,
            "failed": 0,
            "null": 0,
        },
        "result_scope": "historical_N2_accepted_complete_family",
        "fresh_numerical_execution": False,
        "scientific_admission": False,
    }
    return {**result, "payload_sha256": _canonical_sha256(result)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=(
            "plan",
            "matrix",
            "run-shard",
            "merge-gold",
            "reconcile",
            "consumer-intents",
            "receive-result",
        ),
    )
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--existing-index", type=Path)
    parser.add_argument("--receipt", type=Path, action="append", default=[])
    parser.add_argument("--tranche-id", default="all")
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--tier", default="exploratory_atlas")
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--attempt-id", default="attempt-1")
    parser.add_argument("--compact", action="store_true")
    parser.add_argument("--receiver", choices=tuple(RESULT_RECEIVERS))
    parser.add_argument("--hub-revision")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    active_plan: dict[str, Any] | None = None
    result: Any
    status = 0
    try:
        if args.command == "consumer-intents":
            result = consumer_intents(args.root)
        elif args.command == "receive-result":
            if args.receiver is None or args.hub_revision is None:
                raise ValueError("receive-result requires receiver and immutable Hub revision")
            result = receive_historical_result(args.receiver, args.hub_revision, root=args.root)
        else:
            cfg = load_analysis_tranches(args.root)
            snap = (
                cast(dict[str, Any], ep.load(args.snapshot, max_bytes=32 * 1024 * 1024)[0])
                if args.snapshot is not None
                else lhg.build_layered_graphrag(args.root)
            )
            supplied = None if args.plan is None else ep.load(args.plan)[0]
            existing: set[str] = set()
            if args.existing_index is not None:
                idx_obj = json.loads(
                    args.existing_index.read_text(encoding="utf-8"),
                    object_pairs_hook=ep.unique,
                    parse_constant=ep.reject_constant,
                )
                if not isinstance(idx_obj, list) or not all(
                    isinstance(x, str) for x in cast(list[object], idx_obj)
                ):
                    raise ValueError("Expected a list of verified metadata cell IDs")
                existing = set(cast(list[str], idx_obj))
            if supplied is not None:
                prior_ids = {
                    row["cell_id"]
                    for row in cast(list[dict[str, Any]], supplied["cells"])
                    if row["status"] == "skipped_cached"
                }
                ep.require(not existing or existing == prior_ids, "cache differs from saved plan")
                existing = prior_ids
            plan = plan_factorial_cells(
                snap,
                cfg,
                existing_cell_ids=existing,
                tier=args.tier,
                freeze_sha256=args.freeze_sha256,
                root=args.root,
                shard_size=None if supplied is None else cast(int, supplied["shard_size"]),
            )
            ep.require(
                supplied is None or ep.canonical(supplied) == ep.canonical(plan),
                "saved factorial plan changed",
            )
            active_plan = plan
            if args.command == "plan":
                result = plan
            elif args.command == "matrix":
                result = matrix_for_plan(plan)
            elif args.command == "reconcile":
                reports = [
                    cast(dict[str, Any], ep.load(path, max_bytes=32 * 1024 * 1024)[0])
                    for path in args.receipt
                ]
                result = reconcile_shards(snap, plan, reports, root=args.root)
                status = 0 if result["all_shards_succeeded"] else 1
            else:
                execution = execute_shard(
                    snap,
                    plan,
                    tranche_id=args.tranche_id,
                    root=args.root,
                    shard_index=args.shard_index,
                    tier=args.tier,
                    freeze_sha256=args.freeze_sha256,
                    attempt_id=args.attempt_id,
                    include_snapshot=not args.compact or args.command == "merge-gold",
                )
                result = (
                    execution["updated_snapshot"] if args.command == "merge-gold" else execution
                )
    except (ValueError, json.JSONDecodeError, OSError, KeyError, TypeError) as exc:
        print(f"Factorial pipeline error: {type(exc).__name__}", file=sys.stderr)
        if (
            args.command != "run-shard"
            or active_plan is None
            or not any(
                row["tranche_id"] == args.tranche_id and row["shard_index"] == args.shard_index
                for row in active_plan["shards"]
            )
        ):
            return 1
        result = {
            "schema_version": 1,
            "status": "failed",
            "tranche_id": args.tranche_id,
            "shard_index": args.shard_index,
            "attempt_id": args.attempt_id,
            "plan_sha256": active_plan["plan_sha256"],
            "graph_rev": active_plan["graph_rev"],
            "error_type": "OSError" if isinstance(exc, OSError) else "ValueError",
            "scientific_admission": False,
        }
        status = 1

    payload = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    else:
        print(payload, end="")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
