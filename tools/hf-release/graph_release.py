#!/usr/bin/env python3
"""Publish a fixed reviewed biomedical GraphRAG snapshot through the existing Hub client."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import graphrag_snapshot as graph  # noqa: E402
import publisher as pub  # noqa: E402
import publisher_strict_gate as gate  # noqa: E402

FILES = {
    "graph.json",
    "nodes.parquet",
    "edges.parquet",
    "lexical-index.parquet",
    "dense-index.parquet",
    "embedding.json",
    "NOTICE.md",
}
MAX_OBJECT_BYTES = 16 * 1024 * 1024
MAX_RELEASE_BYTES = 48 * 1024 * 1024
MAX_ENCODER_RECEIPT_BYTES = 64 * 1024 * 1024
MAX_NODES = 2048
CODE = (
    "tools/hf-release/graph_release.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    ".github/actions/publisher-runtime-sbom/action.yml",
    ".github/actions/publisher-runtime-sbom/inventory.py",
    "scripts/publisher_strict_gate.py",
    "scripts/graphrag_snapshot.py",
    "scripts/layered_hybrid_graphrag.py",
    "scripts/dense_encoder.py",
    "tools/dense-retrieval/model-lock.json",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise pub.ReleaseError(message)


def require_source(root: Path, revision: str, upload: bool) -> None:
    require(bool(re.fullmatch(r"[0-9a-f]{40}", revision)), "invalid graph source revision")
    require(root.resolve() == ROOT.resolve(), "graph source root differs")
    for module, name in (
        (pub, "tools/hf-release/publisher.py"),
        (gate, "scripts/publisher_strict_gate.py"),
        (graph, "scripts/graphrag_snapshot.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == pub.local_path(root, name),
            "graph publication code is outside the reviewed checkout",
        )
    current = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    ).stdout.strip()
    require(current == revision, "graph source revision differs from checkout")
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *CODE, *graph.CODE],
        check=True,
        capture_output=True,
        timeout=30,
    )
    subprocess.run(
        ["git", "-C", str(root), "diff", "--quiet", "HEAD", "--"],
        check=True,
        capture_output=True,
        timeout=30,
    )
    if upload:
        gate.require_context(revision)
        gate.require_current_source(revision, time.monotonic() + 30)


def require_tracked_sources(root: Path, candidate: dict[str, Any]) -> None:
    paths = candidate.get("source_paths")
    require(
        isinstance(paths, list)
        and 0 < len(paths) <= 1024
        and all(isinstance(path, str) for path in paths),
        "graph source inventory differs",
    )
    paths = cast(list[str], paths)
    require(paths == sorted(set(paths)), "graph source inventory is not canonical")
    for path in paths:
        pub.relative_path(path)
        pub.local_path(root, path)
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *paths],
        check=True,
        capture_output=True,
        timeout=30,
    )


def qualification_observations(candidate: dict[str, Any]) -> dict[str, Any]:
    result = candidate.get("qualification")
    expected = {
        "vectors",
        "maximum_absolute_replay_difference",
        "query_index_parity",
        "query_index_parity_scope",
        "cold_receipt_sha256",
        "warm_receipt_sha256",
        "cold_observations",
        "warm_observations",
        "quality_qualified",
        "scientific_admission",
    }
    require(
        isinstance(result, dict)
        and set(result) == expected
        and result["quality_qualified"] is False
        and result["scientific_admission"] is False
        and result["query_index_parity_scope"]
        == "same_model_cold_offline_replay_not_relevance_quality",
        "graph encoder qualification scope differs",
    )
    result = cast(dict[str, Any], result)
    observed = {key: value for key, value in result.items() if key != "vectors"}
    raw = json.dumps(observed, sort_keys=True, allow_nan=False)
    require(len(raw.encode()) <= 1024 * 1024, "graph encoder observations exceed bound")
    return cast(dict[str, Any], json.loads(raw))


def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        require(key not in result, "duplicate encoder receipt key")
        result[key] = value
    return result


def reject_constant(value: str) -> None:
    raise pub.ReleaseError("non-finite encoder receipt value")


def read_encoder_receipt(path: Path, work: Path) -> dict[str, Any]:
    safe = pub.local_path(path.absolute().parent, path.name)
    require(
        not safe.resolve().is_relative_to(ROOT.resolve())
        and not safe.resolve().is_relative_to(work.resolve()),
        "encoder receipt overlaps source or generated output",
    )
    require(safe.is_file(), "encoder receipt is not a regular file")
    require(0 < safe.stat().st_size <= MAX_ENCODER_RECEIPT_BYTES, "encoder receipt exceeds bound")
    size = safe.stat().st_size
    with safe.open("rb") as stream:
        raw = stream.read(MAX_ENCODER_RECEIPT_BYTES + 1)
    require(
        len(raw) == size and size == safe.stat().st_size,
        "encoder receipt changed during bounded read",
    )
    value = json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)
    require(isinstance(value, dict), "encoder receipt is not an object")
    return cast(dict[str, Any], value)


def prepare_bundle(
    root: Path,
    work: Path,
    revision: str,
    cold_path: Path,
    warm_path: Path,
) -> tuple[pub.Manifest, list[pub.Payload], dict[str, Any]]:
    require(not work.exists() and not work.is_symlink(), "graph work directory already exists")
    require(not work.resolve().is_relative_to(root.resolve()), "graph work overlaps source")
    pub.local_path(work.absolute().parent, work.name)
    require(cold_path.resolve() != warm_path.resolve(), "cold and warm receipts are the same file")
    cold = read_encoder_receipt(cold_path, work)
    warm = read_encoder_receipt(warm_path, work)
    candidate = graph.generate(root, work, revision, cold, warm)
    require(isinstance(candidate, dict), "graph generator result differs")
    identity = candidate.get("snapshot_id")
    require(
        isinstance(identity, str) and bool(re.fullmatch(r"[0-9a-f]{64}", identity)),
        "graph snapshot identity differs",
    )
    require(
        candidate.get("source_revision") == revision
        and candidate.get("scientific_admission") is False,
        "graph generation has incorrect source or admission scope",
    )
    require_tracked_sources(root, candidate)
    qualification_observations(candidate)
    rows = candidate.get("node_vector_rows")
    require(type(rows) is int and 0 < rows <= MAX_NODES, "graph vector row count differs")
    actual = {path.name for path in work.iterdir()}
    require(actual == FILES | {"manifest.json"}, "graph inventory has missing or extra files")
    for name in actual:
        path = pub.local_path(work, name)
        require(path.is_file() and not path.is_symlink(), "graph payload is not a regular file")
        require(path.stat().st_size <= MAX_OBJECT_BYTES, "graph payload exceeds bound")
    raw = pub.local_path(work, "manifest.json").read_bytes()
    manifest = pub.read_manifest(raw)
    require(
        set(manifest) == {"schema_version", "repo_id", "source_repository", "release_id", "objects"}
        and manifest["release_id"] == "graphrag-" + identity[:32],
        "graph manifest identity differs",
    )
    prefix = "graphrag/" + identity + "/"
    require(len(manifest["objects"]) == len(FILES), "graph manifest object count differs")
    names: set[str] = set()
    total = 0
    for obj in manifest["objects"]:
        require(
            set(obj)
            == {
                "kind",
                "source_path",
                "path_in_repo",
                "size_bytes",
                "sha256",
                "redistribution_basis",
            }
            and obj["kind"] == "retained_artifact",
            "graph object contract differs",
        )
        if obj["kind"] != "retained_artifact":
            raise pub.ReleaseError("graph object kind differs")
        name = obj["source_path"]
        require(name in FILES and name not in names, "graph object selection differs")
        require(obj["path_in_repo"] == prefix + name, "graph destination differs")
        require(0 < obj["size_bytes"] <= MAX_OBJECT_BYTES, "graph object size exceeds bound")
        names.add(name)
        total += obj["size_bytes"]
    require(names == FILES and total <= MAX_RELEASE_BYTES, "graph release exceeds bound")
    payloads = pub.prepare(manifest, raw, work, work, False, revision)
    require(
        len(payloads) == 9 and sum(item.size_bytes for item in payloads) <= MAX_RELEASE_BYTES,
        "graph release including provenance exceeds bound",
    )
    candidate["publication_objects"] = [
        {
            "path_in_repo": item.path_in_repo,
            "size_bytes": item.size_bytes,
            "sha256": item.sha256,
        }
        for item in payloads
    ]
    return manifest, payloads, candidate


def remote_receipt(root: Path, candidate: dict[str, Any], receipt: dict[str, Any]) -> None:
    revision = receipt.get("hub_commit") or receipt.get("hub_verified_revision")
    require(
        isinstance(revision, str) and bool(re.fullmatch(r"[0-9a-f]{40}", revision)),
        "graph publication lacks an immutable readback revision",
    )
    result = graph.qualify_remote(candidate, revision, root)
    require(
        isinstance(result, dict)
        and type(result.get("schema_version")) is int
        and result.get("schema_version") == 1
        and result.get("hub_revision") == revision
        and result.get("snapshot_id") == candidate["snapshot_id"]
        and result.get("publication_verified") is True
        and result.get("remote_read_verified") is True
        and type(result.get("actual_object_bytes_verified")) is int
        and result.get("actual_object_bytes_verified") == 9
        and type(result.get("joined_rows")) is int
        and result.get("joined_rows") == candidate["node_vector_rows"]
        and type(result.get("row_limit")) is int
        and result.get("row_limit") == MAX_NODES + 1
        and result.get("scientific_admission") is False,
        "graph remote qualification is incomplete",
    )
    receipt["remote_qualification"] = result


def preserve(
    root: Path,
    work: Path,
    revision: str,
    cold_path: Path,
    warm_path: Path,
    upload: bool,
    receipt: dict[str, Any],
    *,
    read_api: HfApi | None = None,
    write_api: HfApi | None = None,
) -> None:
    from huggingface_hub import HfApi

    require_source(root, revision, upload)
    manifest, payloads, candidate = prepare_bundle(root, work, revision, cold_path, warm_path)
    reader = read_api if read_api is not None else HfApi(token=False)
    info = reader.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(info.private is False, "graph destination must remain the existing public dataset")
    require(
        isinstance(info.sha, str) and bool(re.fullmatch(r"[0-9a-f]{40}", info.sha)),
        "graph Hub revision is not immutable",
    )
    receipt.update(
        schema_version=1,
        status="dry_run_verified",
        source_revision=revision,
        release_id=manifest["release_id"],
        snapshot_id=candidate["snapshot_id"],
        hub_parent_commit=info.sha,
        scientific_admission=False,
        objects=candidate["publication_objects"],
        encoder_qualification=qualification_observations(candidate),
    )
    present = reader.get_paths_info(
        pub.HUB_REPOSITORY,
        [item.path_in_repo for item in payloads],
        repo_type="dataset",
        revision=info.sha,
    )
    if present:
        receipt["remote_objects"] = pub.verify_remote(
            reader, pub.HUB_REPOSITORY, info.sha, payloads
        )
        receipt.update(status="already_published_verified", hub_verified_revision=info.sha)
        remote_receipt(root, candidate, receipt)
        return
    if not upload:
        return
    strict = gate.wait_for_strict(revision)
    require_source(root, revision, True)
    receipt["strict_gate"] = strict
    writer = write_api if write_api is not None else HfApi()
    pub.publish(writer, manifest, payloads, receipt, no_overwrite=True)
    remote_receipt(root, candidate, receipt)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--cold-receipt", required=True, type=Path)
    parser.add_argument("--warm-receipt", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args(argv)
    receipt: dict[str, Any] = {
        "schema_version": 1,
        "status": "failed",
        "scientific_admission": False,
    }
    safe = False
    try:
        destination = pub.local_path(args.receipt.absolute().parent, args.receipt.name)
        protected = {args.cold_receipt.resolve(), args.warm_receipt.resolve()}
        require(
            not destination.resolve().is_relative_to(ROOT.resolve())
            and not destination.resolve().is_relative_to(args.work.resolve())
            and destination.resolve() not in protected,
            "graph receipt overlaps source, encoder inputs or generated output",
        )
        require(not destination.exists(), "graph receipt already exists")
        safe = True
        preserve(
            ROOT,
            args.work,
            args.source_revision,
            args.cold_receipt,
            args.warm_receipt,
            args.upload,
            receipt,
        )
    except Exception as exc:
        receipt.update(status="failed", failure_type=type(exc).__name__)
        if isinstance(exc, (pub.ReleaseError, gate.GateError)):
            receipt["reason"] = str(exc)
    if safe:
        try:
            data = json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n"
            destination = pub.local_path(args.receipt.absolute().parent, args.receipt.name)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination = pub.local_path(args.receipt.absolute().parent, args.receipt.name)
            with destination.open("x", encoding="utf-8") as stream:
                stream.write(data)
        except (OSError, TypeError, ValueError):
            return 1
    return 1 if receipt["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
