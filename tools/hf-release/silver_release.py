#!/usr/bin/env python3
"""Publish the fixed reviewed AIHW Silver projection through the existing Hub client."""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import publisher as pub  # noqa: E402
import publisher_strict_gate as gate  # noqa: E402

GENERATOR = "research/qualification/silver-contracts-2026-12-19/qualify.py"
FILES = {
    "features.parquet",
    "sample_metadata.parquet",
    "feature_entity_map.parquet",
    "source-cells.csv",
    "NOTICE.md",
    "normalization.json",
}
MAX_OBJECT_BYTES = 128 * 1024
MAX_RELEASE_BYTES = 256 * 1024
CODE = [
    "tools/hf-release/silver_release.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    ".github/actions/publisher-runtime-sbom/action.yml",
    ".github/actions/publisher-runtime-sbom/inventory.py",
    "scripts/publisher_strict_gate.py",
    "scripts/silver_feature_lake.py",
    "scripts/dataset_backup_inventory.py",
    "scripts/venomics_v01_results.py",
    "research/registries/silver-layer-schemas.json",
    "research/releases/2026-12-10-v01-aihw-animals/manifest.json",
    "research/releases/2026-12-10-v01-aihw-animals/NOTICE.md",
    "research/releases/2026-12-10-v01-aihw-animals/aihw-animals-2021-22-aggregate-cells.csv",
    GENERATOR,
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise pub.ReleaseError(message)


def require_source(root: Path, revision: str, upload: bool) -> None:
    require(bool(re.fullmatch(r"[0-9a-f]{40}", revision)), "invalid Silver source revision")
    require(root.resolve() == ROOT.resolve(), "Silver source root differs")
    for module, name in (
        (pub, "tools/hf-release/publisher.py"),
        (gate, "scripts/publisher_strict_gate.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == pub.local_path(root, name),
            "Silver publication code is outside the reviewed checkout",
        )
    current = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    ).stdout.strip()
    require(current == revision, "Silver source revision differs from checkout")
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *CODE],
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


def qualifier(root: Path) -> ModuleType:
    """Load only the fixed qualification module from the reviewed checkout."""
    path = pub.local_path(root, GENERATOR)
    spec = importlib.util.spec_from_file_location("reviewed_silver_qualifier", path)
    require(spec is not None and spec.loader is not None, "Silver generator is unavailable")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def generate(root: Path, work: Path, revision: str) -> dict[str, Any]:
    """Only reviewed checkout code may generate publication payloads."""
    result = qualifier(root).generate(root, work, revision)
    require(isinstance(result, dict), "Silver generator result differs")
    return result


def qualify_remote(root: Path, candidate: dict[str, Any], revision: str) -> dict[str, Any]:
    result = qualifier(root).qualify_remote(candidate, revision, root)
    require(
        isinstance(result, dict)
        and type(result.get("schema_version")) is int
        and result.get("schema_version") == 1
        and result.get("hub_revision") == revision
        and result.get("normalization_id") == candidate["normalization_id"]
        and result.get("publication_verified") is True
        and result.get("remote_read_verified") is True
        and type(result.get("actual_object_bytes_verified")) is int
        and result.get("actual_object_bytes_verified") == len(FILES)
        and type(result.get("joined_rows")) is int
        and result.get("joined_rows") == 12
        and type(result.get("row_limit")) is int
        and result.get("row_limit") == 13
        and result.get("scientific_admission") is False,
        "Silver remote qualification is incomplete",
    )
    return result


def remote_receipt(root: Path, candidate: dict[str, Any], receipt: dict[str, Any]) -> None:
    revision = receipt.get("hub_commit") or receipt.get("hub_verified_revision")
    require(
        isinstance(revision, str) and bool(re.fullmatch(r"[0-9a-f]{40}", revision)),
        "Silver publication lacks an immutable readback revision",
    )
    receipt["remote_qualification"] = qualify_remote(root, candidate, revision)


def prepare_bundle(
    root: Path, work: Path, revision: str
) -> tuple[pub.Manifest, list[pub.Payload], dict[str, Any]]:
    require(not work.exists() and not work.is_symlink(), "Silver work directory already exists")
    require(not work.resolve().is_relative_to(root.resolve()), "Silver work overlaps source")
    pub.local_path(work.absolute().parent, work.name)
    generated = generate(root, work, revision)
    identity = generated.get("normalization_id")
    require(
        isinstance(identity, str) and bool(re.fullmatch(r"[0-9a-f]{64}", identity)),
        "Silver normalization identity differs",
    )
    require(
        generated.get("scientific_admission") is False,
        "Silver projection cannot grant scientific admission",
    )
    actual = {path.name for path in work.iterdir()}
    require(actual == FILES | {"manifest.json"}, "Silver inventory has missing or extra files")
    for name in actual:
        path = pub.local_path(work, name)
        require(path.is_file() and not path.is_symlink(), "Silver payload is not a regular file")
        require(path.stat().st_size <= MAX_OBJECT_BYTES, "Silver payload exceeds bound")
    raw = pub.local_path(work, "manifest.json").read_bytes()
    manifest = pub.read_manifest(raw)
    require(
        set(manifest) == {"schema_version", "repo_id", "source_repository", "release_id", "objects"}
        and manifest["release_id"] == "silver-aihw-" + identity[:32],
        "Silver manifest identity differs",
    )
    prefix = "silver/clinical_aggregate/aihw_animals_2021_22/" + identity + "/"
    require(len(manifest["objects"]) == len(FILES), "Silver manifest object count differs")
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
            "Silver object contract differs",
        )
        if obj["kind"] != "retained_artifact":
            raise pub.ReleaseError("Silver object kind differs")
        name = obj["source_path"]
        require(name in FILES and name not in names, "Silver object selection differs")
        require(obj["path_in_repo"] == prefix + name, "Silver destination differs")
        require(0 < obj["size_bytes"] <= MAX_OBJECT_BYTES, "Silver object size exceeds bound")
        names.add(name)
        total += obj["size_bytes"]
    require(names == FILES and total <= MAX_RELEASE_BYTES, "Silver release exceeds bound")
    payloads = pub.prepare(manifest, raw, work, work, False, revision)
    require(
        sum(item.size_bytes for item in payloads) <= MAX_RELEASE_BYTES,
        "Silver release including provenance exceeds bound",
    )
    return manifest, payloads, generated


def preserve(
    root: Path,
    work: Path,
    revision: str,
    upload: bool,
    receipt: dict[str, Any],
    *,
    read_api: HfApi | None = None,
    write_api: HfApi | None = None,
) -> None:
    from huggingface_hub import HfApi

    require_source(root, revision, upload)
    manifest, payloads, generated = prepare_bundle(root, work, revision)
    reader = read_api if read_api is not None else HfApi(token=False)
    info = reader.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(info.private is False, "Silver destination must remain the existing public dataset")
    require(
        isinstance(info.sha, str) and bool(re.fullmatch(r"[0-9a-f]{40}", info.sha)),
        "Silver Hub revision is not immutable",
    )
    receipt.update(
        schema_version=1,
        status="dry_run_verified",
        source_revision=revision,
        release_id=manifest["release_id"],
        normalization_id=generated["normalization_id"],
        hub_parent_commit=info.sha,
        scientific_admission=False,
        objects=[
            {
                "path_in_repo": item.path_in_repo,
                "size_bytes": item.size_bytes,
                "sha256": item.sha256,
            }
            for item in payloads
        ],
    )
    present = reader.get_paths_info(
        pub.HUB_REPOSITORY,
        [item.path_in_repo for item in payloads],
        repo_type="dataset",
        revision=info.sha,
    )
    if present:
        # A partial or different occupied release fails closed. It is never replaced.
        receipt["remote_objects"] = pub.verify_remote(
            reader, pub.HUB_REPOSITORY, info.sha, payloads
        )
        receipt.update(status="already_published_verified", hub_verified_revision=info.sha)
        remote_receipt(root, generated, receipt)
        return
    if not upload:
        return
    strict = gate.wait_for_strict(revision)
    require_source(root, revision, True)
    receipt["strict_gate"] = strict
    writer = write_api if write_api is not None else HfApi()
    pub.publish(writer, manifest, payloads, receipt, no_overwrite=True)
    remote_receipt(root, generated, receipt)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work", required=True, type=Path)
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
        require(
            not destination.resolve().is_relative_to(ROOT.resolve())
            and not destination.resolve().is_relative_to(args.work.resolve()),
            "Silver receipt overlaps source or generated output",
        )
        require(not destination.exists(), "Silver receipt already exists")
        safe = True
        preserve(ROOT, args.work, args.source_revision, args.upload, receipt)
    except Exception as exc:
        receipt.update(status="failed", failure_type=type(exc).__name__)
        if isinstance(exc, (pub.ReleaseError, gate.GateError)):
            receipt["reason"] = str(exc)
    if safe:
        try:
            data = json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n"
            destination = pub.local_path(args.receipt.absolute().parent, args.receipt.name)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("x", encoding="utf-8") as stream:
                stream.write(data)
        except (OSError, TypeError, ValueError):
            return 1
    return 1 if receipt["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
