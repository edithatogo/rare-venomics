#!/usr/bin/env python3
"""Content-addressed incremental factorial planner and gated tranche runner."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path
from typing import Any, cast

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import layered_hybrid_graphrag as lhg  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TRANCHES_PATH = "research/registries/analysis-tranches.json"
_HEX_64_RE = re.compile(r"^[0-9a-f]{64}$")


def _canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def load_analysis_tranches(root: Path = ROOT) -> dict[str, Any]:
    """Load and validate research/registries/analysis-tranches.json."""
    path = root / TRANCHES_PATH
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or invalid JSON file: {TRANCHES_PATH}")
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("analysis-tranches.json root must be an object")
    cfg = cast(dict[str, Any], raw)
    if cfg.get("schema_version") != 1:
        raise ValueError("Unsupported analysis-tranches schema_version")
    tranches_raw = cfg.get("tranches")
    if not isinstance(tranches_raw, list) or not tranches_raw:
        raise ValueError("analysis-tranches.json tranches must be a non-empty list")
    max_jobs = cfg.get("max_matrix_jobs")
    shard_size = cfg.get("default_shard_size")
    if (
        not isinstance(max_jobs, int)
        or max_jobs <= 0
        or not isinstance(shard_size, int)
        or shard_size <= 0
    ):
        raise ValueError("max_matrix_jobs and default_shard_size must be positive integers")
    seen: set[str] = set()
    for t_raw in cast(list[Any], tranches_raw):
        if not isinstance(t_raw, dict):
            raise ValueError("Tranche entry must be an object")
        t = cast(dict[str, Any], t_raw)
        tid = t.get("id")
        mode = t.get("mode")
        mods = t.get("required_modalities")
        if (
            not isinstance(tid, str)
            or not tid
            or tid in seen
            or mode not in ("single_dataset", "pairwise")
            or not isinstance(mods, list)
            or not mods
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
) -> str:
    """Compute content-addressed cell identifier for incremental execution."""
    return _canonical_sha256(
        {
            "tranche_id": tranche_id,
            "tranche_version": tranche_version,
            "params": params,
            "input_sha256s": sorted(input_sha256s),
            "graph_rev": graph_rev,
        }
    )


def _extract_datasets(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    l0 = snapshot["layers"]["layer_0_provenance"]
    datasets: list[dict[str, Any]] = []
    for node in cast(list[dict[str, Any]], l0["nodes"]):
        if node.get("kind") == "silver_dataset":
            datasets.append(
                {
                    "node_id": cast(str, node["id"]),
                    "dataset_id": cast(str, node["label"]),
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
    if eff_shard_size <= 0:
        raise ValueError("shard_size must be positive")
    max_matrix_jobs = int(tranches_cfg["max_matrix_jobs"])

    graph_rev = lhg.input_graph_rev(snapshot)
    datasets = _extract_datasets(snapshot)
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
                cid = compute_cell_id(tid, tver, params, [ds["input_sha256"]], graph_rev)
                if ds["modality"] not in req_mods:
                    status = "not_applicable"
                    reason = f"modality {ds['modality']!r} not in {sorted(req_mods)}"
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
                    tid, tver, params, [left["input_sha256"], right["input_sha256"]], graph_rev
                )
                if left["modality"] not in req_mods or right["modality"] not in req_mods:
                    status = "not_applicable"
                    reason = "incompatible dataset modality for pairwise tranche"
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
) -> dict[str, Any]:
    """Execute one scheduled shard (or all) and merge Layer 3 Gold edges."""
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
    )
    if plan != expected:
        raise ValueError("Changed factorial plan")
    selected = [c for c in cells if tranche_id == "all" or c["tranche_id"] == tranche_id]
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

    updated = lhg.merge_gold_edges(snapshot, gold_edges, receipts=receipts)
    return {
        "schema_version": 1,
        "tranche_id": tranche_id,
        "shard_index": shard_index,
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
        "updated_snapshot": updated,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "run-shard", "merge-gold"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--existing-index", type=Path)
    parser.add_argument("--tranche-id", default="all")
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--tier", default="exploratory_atlas")
    parser.add_argument("--freeze-sha256")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    try:
        cfg = load_analysis_tranches(args.root)
        snap = (
            cast(dict[str, Any], json.loads(args.snapshot.read_text(encoding="utf-8")))
            if args.snapshot is not None
            else lhg.build_layered_graphrag(args.root)
        )
        existing: set[str] = set()
        if args.existing_index is not None:
            idx_obj = json.loads(args.existing_index.read_text(encoding="utf-8"))
            if not isinstance(idx_obj, list) or not all(
                isinstance(x, str) for x in cast(list[object], idx_obj)
            ):
                raise ValueError("Expected a list of verified metadata cell IDs")
            existing = set(cast(list[str], idx_obj))
        plan = plan_factorial_cells(
            snap, cfg, existing_cell_ids=existing, tier=args.tier, freeze_sha256=args.freeze_sha256
        )
        if args.command == "plan":
            result: Any = plan
        else:
            exec_res = execute_shard(
                snap,
                plan,
                tranche_id=args.tranche_id,
                root=args.root,
                shard_index=args.shard_index,
                tier=args.tier,
                freeze_sha256=args.freeze_sha256,
            )
            result = exec_res["updated_snapshot"] if args.command == "merge-gold" else exec_res
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"Factorial pipeline error: {exc}", file=sys.stderr)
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
