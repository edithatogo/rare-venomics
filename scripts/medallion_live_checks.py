#!/usr/bin/env python3
"""Read-only Hugging Face range-read verification and discovery intake reporting."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dataset_backup_inventory as dbi  # noqa: E402
import layered_hybrid_graphrag as lhg  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
HF_BASE = "https://huggingface.co/datasets"


class _RangeResponse:
    """Minimal subset of http.client.HTTPResponse used for range checks."""

    def __init__(self, status: int, headers: dict[str, str], body: bytes) -> None:
        self.status = status
        self.headers = headers
        self._body = body

    def read(self, amt: int = -1) -> bytes:
        return self._body if amt < 0 else self._body[:amt]

    def __enter__(self) -> _RangeResponse:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None


Opener = Callable[[urllib.request.Request, float], Any]


def _default_opener(req: urllib.request.Request, timeout: float) -> Any:
    return urllib.request.urlopen(req, timeout=timeout)  # noqa: S310


def _hf_resolve_url(repo_id: str, revision: str, obj_path: str) -> str:
    clean_path = obj_path.lstrip("/")
    if not repo_id or not revision or not clean_path or ".." in clean_path.split("/"):
        raise ValueError(f"Invalid HF object reference: {repo_id}@{revision}:{obj_path}")
    return f"{HF_BASE}/{repo_id}/resolve/{revision}/{clean_path}"


def verify_hf_range_read(
    snapshot: dict[str, Any],
    *,
    max_objects: int = 2,
    byte_count: int = 64,
    timeout: float = 20.0,
    opener: Opener | None = None,
) -> dict[str, Any]:
    """Verify HTTP Range reads against public immutable HF objects in Layer 2."""
    ok, errs = lhg.verify_graph_gate(snapshot)
    if not ok:
        raise ValueError("Graph gate failed before HF range check: " + "; ".join(errs))
    if max_objects <= 0 or byte_count <= 0:
        raise ValueError("max_objects and byte_count must be positive")

    layers = cast(dict[str, Any], snapshot["layers"])
    l2 = cast(dict[str, Any], layers["layer_2_study_context"])
    nodes = cast(list[dict[str, Any]], l2["nodes"])
    public_files: list[dict[str, Any]] = []
    for node in nodes:
        if node.get("kind") != "file":
            continue
        attrs = cast(dict[str, Any], node.get("attrs", {}))
        if attrs.get("access") != "public":
            continue
        public_files.append(attrs)
    public_files.sort(key=lambda a: (int(a.get("size_bytes", 0)), str(a.get("path", ""))))
    selected = public_files[:max_objects]
    if not selected:
        raise ValueError("No public immutable HF file nodes found in layer_2_study_context")

    http_open = opener or _default_opener
    checks: list[dict[str, Any]] = []
    for attrs in selected:
        repo_id = str(attrs.get("repo_id", ""))
        revision = str(attrs.get("revision", ""))
        obj_path = str(attrs.get("path", ""))
        url = _hf_resolve_url(repo_id, revision, obj_path)
        req = urllib.request.Request(
            url,
            headers={
                "Range": f"bytes=0-{byte_count - 1}",
                "Accept-Encoding": "identity",
                "User-Agent": "rare-venomics-medallion-check/1.0",
            },
            method="GET",
        )
        try:
            with http_open(req, timeout) as resp:
                status = int(getattr(resp, "status", 0))
                headers = {
                    key.lower(): value
                    for key, value in dict(getattr(resp, "headers", {}) or {}).items()
                }
                # Read at most one extra byte so an oversized response cannot pass.
                data = bytes(resp.read(byte_count + 1))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ValueError(f"HF range read failed for {obj_path}: {exc}") from exc
        content_range = headers.get("content-range", "")
        match = re.fullmatch(r"bytes 0-([0-9]+)/([0-9]+)", content_range)
        if status != 206 or match is None:
            raise ValueError(
                f"Unexpected HF range response {status} ({len(data)} bytes) for {obj_path}"
            )
        end, total = map(int, match.groups())
        expected_bytes = min(byte_count, total)
        if (
            total <= 0
            or end != expected_bytes - 1
            or len(data) != expected_bytes
            or headers.get("content-encoding", "identity").lower() != "identity"
        ):
            raise ValueError(
                f"Unexpected HF range response {status} ({len(data)} bytes) for {obj_path}"
            )
        checks.append(
            {
                "repo_id": repo_id,
                "revision": revision,
                "path": obj_path,
                "url": url,
                "status": status,
                "bytes_read": len(data),
                "content_range": content_range,
                "prefix_sha256": hashlib.sha256(data).hexdigest(),
            }
        )

    return {
        "schema_version": 1,
        "snapshot_id": snapshot["snapshot_id"],
        "objects_checked": len(checks),
        "checks": checks,
        "zero_local_retention": True,
    }


def build_discovery_intake_report(root: Path = ROOT) -> dict[str, Any]:
    """Emit a deterministic discovery intake report without fabricating rights."""
    audit = dbi.audit_backup_inventory(root)
    plan = dbi.plan_backup_batch(root)
    cov_path = root / "research/qualification/envenomation-archive-2026-12-18/coverage.json"
    if cov_path.is_symlink() or not cov_path.is_file():
        raise ValueError("Missing envenomation archive coverage.json")
    cov = cast(dict[str, Any], json.loads(cov_path.read_text(encoding="utf-8")))
    return {
        "schema_version": 1,
        "hub_repository": audit["hub_repository"],
        "publish_release_count": len(cast(list[Any], plan["publish_releases"])),
        "reuse_release_count": len(cast(list[Any], plan["reuse_releases"])),
        "unpiped_release_count": audit["unpiped_release_count"],
        "pending_envenomation_sources": audit["pending_envenomation_sources"],
        "envenomation_catalogue_sha256": cov.get("catalogue_sha256", ""),
        "external_snapshots": audit["external_snapshots"],
        "pr_recommended": bool(audit["pending_envenomation_sources"] > 0),
        "zero_local_retention": True,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify-hf-range", "discovery-report"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--max-objects", type=int, default=2)
    parser.add_argument("--byte-count", type=int, default=64)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.command == "verify-hf-range":
            if args.snapshot is None or not args.snapshot.is_file():
                raise ValueError("--snapshot file is required for verify-hf-range")
            snap = cast(dict[str, Any], json.loads(args.snapshot.read_text(encoding="utf-8")))
            result: dict[str, Any] = verify_hf_range_read(
                snap,
                max_objects=args.max_objects,
                byte_count=args.byte_count,
            )
        else:
            result = build_discovery_intake_report(args.root)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"Medallion live check error: {exc}", file=sys.stderr)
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
