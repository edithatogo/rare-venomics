#!/usr/bin/env python3
"""Audit and plan complete Hugging Face dataset backups across all streams."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
INVENTORY_PATH = "research/registries/dataset-backup-inventory.json"


def _load_json_object(root: Path, rel_path: str) -> dict[str, Any]:
    path = root / rel_path
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or invalid JSON file: {rel_path}")
    data: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"JSON root must be an object: {rel_path}")
    return cast(dict[str, Any], data)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit_backup_inventory(root: Path = ROOT) -> dict[str, Any]:
    """Cross-check registered releases, source dispositions, coverage, and WPs."""
    inv = _load_json_object(root, INVENTORY_PATH)
    if inv.get("schema_version") != 1 or not isinstance(inv.get("hub_repository"), str):
        raise ValueError("Invalid dataset-backup-inventory schema")
    pipeline_path = inv.get("pipeline_manifest")
    dispositions_path = inv.get("source_dispositions")
    coverage_path = inv.get("envenomation_coverage")
    if (
        not isinstance(pipeline_path, str)
        or not isinstance(dispositions_path, str)
        or not isinstance(coverage_path, str)
    ):
        raise ValueError("Inventory manifest paths must be strings")

    pipeline = _load_json_object(root, pipeline_path)
    if pipeline.get("dataset_repo_id") != inv["hub_repository"]:
        raise ValueError("hub_repository does not match pipeline.json dataset_repo_id")
    dispositions = _load_json_object(root, dispositions_path)
    coverage = _load_json_object(root, coverage_path)

    releases_raw = pipeline.get("input_releases")
    if not isinstance(releases_raw, list) or not releases_raw:
        raise ValueError("pipeline.json input_releases must be a non-empty list")
    releases = cast(list[dict[str, Any]], releases_raw)
    seen_release_ids: set[str] = set()
    publish_ids: list[str] = []
    reuse_ids: list[str] = []
    unpiped_ids: list[str] = []
    for rel in releases:
        rel_id = rel.get("id")
        mode = rel.get("mode")
        if not isinstance(rel_id, str) or not rel_id or rel_id in seen_release_ids:
            raise ValueError(f"Invalid or duplicate release id: {rel_id!r}")
        seen_release_ids.add(rel_id)
        if mode == "publish":
            publish_ids.append(rel_id)
        elif mode == "reuse":
            reuse_ids.append(rel_id)
        else:
            raise ValueError(f"Unsupported release mode {mode!r} for {rel_id}")
        stages = rel.get("consumer_stages")
        if not isinstance(stages, list) or not stages:
            unpiped_ids.append(rel_id)

    datasets_raw = dispositions.get("datasets")
    additional_raw = dispositions.get("additional_sources")
    if not isinstance(datasets_raw, list) or not isinstance(additional_raw, list):
        raise ValueError("source-dispositions.json missing datasets or additional_sources")
    datasets = cast(list[Any], datasets_raw)
    additional = cast(list[Any], additional_raw)

    cov_records = coverage.get("records")
    if not isinstance(cov_records, list):
        raise ValueError("coverage.json records must be a list")
    non_pending = sum(
        1
        for rec in cast(list[dict[str, Any]], cov_records)
        if rec.get("state") not in (None, "pending")
    )
    # Unlisted sources in the 18-source envenomation archive default to pending.
    pending_envenomation = max(0, 18 - non_pending)

    snapshots_raw = inv.get("external_snapshots")
    if not isinstance(snapshots_raw, dict) or not snapshots_raw:
        raise ValueError("external_snapshots must be a non-empty mapping")
    snapshot_status: dict[str, dict[str, str]] = {}
    for name, spec_raw in cast(dict[str, Any], snapshots_raw).items():
        if not isinstance(spec_raw, dict):
            raise ValueError(f"Invalid external snapshot entry: {name}")
        spec = cast(dict[str, Any], spec_raw)
        pin_rel = spec.get("current_pin")
        if not isinstance(pin_rel, str):
            raise ValueError(f"Invalid external snapshot entry: {name}")
        pin_file = root / pin_rel
        if pin_file.is_symlink() or not pin_file.is_file():
            raise ValueError(f"Missing external snapshot pin: {pin_rel}")
        snapshot_status[name] = {
            "current_pin": pin_rel,
            "sha256": _sha256_file(pin_file),
            "edition": str(spec.get("edition", "")),
            "refresh_policy": str(spec.get("refresh_policy", "")),
        }

    wp_dir = root / "conductor/work-packages"
    if not wp_dir.is_dir():
        raise ValueError("conductor/work-packages directory missing")
    wp_files = sorted(p for p in wp_dir.iterdir() if p.is_file() and p.suffix == ".json")
    received_wps: list[str] = []
    for wp_file in wp_files:
        wp_raw: object = json.loads(wp_file.read_text(encoding="utf-8"))
        if isinstance(wp_raw, dict):
            wp_data = cast(dict[str, Any], wp_raw)
            if wp_data.get("status") == "received":
                received_wps.append(wp_file.name)

    return {
        "schema_version": 1,
        "hub_repository": inv["hub_repository"],
        "total_registered_releases": len(releases),
        "publish_release_count": len(publish_ids),
        "reuse_release_count": len(reuse_ids),
        "unpiped_release_count": len(unpiped_ids),
        "core_dataset_count": len(datasets),
        "additional_source_count": len(additional),
        "pending_envenomation_sources": pending_envenomation,
        "external_snapshots": snapshot_status,
        # Capacity enforcement belongs to the pinned central context engine.
        "work_packages_total": len(wp_files),
        "work_packages_received": len(received_wps),
        "work_packages_unfinished": len(wp_files) - len(received_wps),
        "work_packages_registry_bytes": sum(path.stat().st_size for path in wp_files),
        "received_work_packages_archivable": len(received_wps),
        "stream_modalities": inv.get("stream_modalities", {}),
        "zero_local_retention": True,
    }


def plan_backup_batch(root: Path = ROOT) -> dict[str, Any]:
    """Emit a deterministic HF backup batch plan without fabricating rights."""
    summary = audit_backup_inventory(root)
    inv = _load_json_object(root, INVENTORY_PATH)
    pipeline = _load_json_object(root, cast(str, inv["pipeline_manifest"]))
    releases = cast(list[dict[str, Any]], pipeline["input_releases"])
    publish_releases = sorted(r["id"] for r in releases if r["mode"] == "publish")
    reuse_releases = sorted(r["id"] for r in releases if r["mode"] == "reuse")
    return {
        "schema_version": 1,
        "hub_repository": summary["hub_repository"],
        "target_workflow": ".github/workflows/publish-hf.yml",
        "target_mode": "hosted-pipeline",
        "publish_releases": publish_releases,
        "reuse_releases": reuse_releases,
        "pending_envenomation_sources": summary["pending_envenomation_sources"],
        "external_snapshots": summary["external_snapshots"],
        "zero_local_retention": True,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("audit", "plan-backup"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        result = (
            audit_backup_inventory(args.root)
            if args.command == "audit"
            else plan_backup_batch(args.root)
        )
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"Dataset backup inventory error: {exc}", file=sys.stderr)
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
