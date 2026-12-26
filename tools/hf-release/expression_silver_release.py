#!/usr/bin/env python3
"""Receive a single reviewed, non-participant VenomSeq expression Silver family."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pipeline
import publisher as pub
import silver_release as silver
from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[2]
QUALIFICATION = "research/qualification/silver-multimodality-2026-12-26"
PROFILE = ROOT / QUALIFICATION / "expression-normalization.json"
NOTICE = ROOT / QUALIFICATION / "expression-NOTICE.md"
PROFILE_SHA = "99d7acc76da075cb4dc96d6d97ded39b095a0c9ddf4cebc19a8bf71336548b13"
SOURCE_SHA = "1877765d38ca56f6e1fc1c18965647222f6e026eb6821ec7b9a3dcaaceb003d4"
GSM_SHA = "5d7c6c616b85e765c545affeca1a2cf0dbd5ade5fb20c945e94843d4cf741bd2"
TABLES = (
    "features.parquet",
    "sample_metadata.parquet",
    "feature_entity_map.parquet",
)
LIMIT = 256 * 1024**2
DERIVATION = (
    "scripts/expression_silver.py",
    "research/registries/hgnc-gene-references.json",
    "research/releases/2026-12-08-venomseq-originals/manifest.json",
)
REVIEWED = (
    *DERIVATION,
    ".github/workflows/publish-hf.yml",
    "tools/hf-release/expression_silver_release.py",
    "tools/hf-release/pipeline.py",
    f"{QUALIFICATION}/expression-normalization.json",
    f"{QUALIFICATION}/expression-NOTICE.md",
)
gate = silver.gate
require = silver.require


def require_source(revision: str, upload: bool) -> None:
    silver.require_source(ROOT, revision, upload)
    require(
        os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.getenv("SILVER_TARGET") == "hosted-expression-silver",
        "unexpected publication target",
    )
    gate.require_context(revision)
    subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", "--", *REVIEWED],
        check=True,
        capture_output=True,
        timeout=30,
    )
    for relative in REVIEWED:
        require(pub.local_path(ROOT, relative).is_file(), "reviewed input unavailable")


def producer() -> Any:
    scripts_dir = str(ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import expression_silver

    require(
        Path(expression_silver.__file__).resolve()
        == pub.local_path(ROOT, "scripts/expression_silver.py"),
        "unexpected expression producer",
    )
    return expression_silver


def generate(work: Path) -> dict[str, Any]:
    return producer().generate(work, root=ROOT)


def receive_public(payloads: list[pub.Payload], revision: str, work: Path) -> dict[str, Any]:
    return producer().receive_public(payloads, revision, work, root=ROOT)


def derivation() -> dict[str, str]:
    return {p: hashlib.sha256(pub.local_path(ROOT, p).read_bytes()).hexdigest() for p in DERIVATION}


def bundle(work: Path, revision: str) -> tuple[pub.Manifest, list[pub.Payload], dict[str, Any]]:
    require(
        not work.exists()
        and not work.is_symlink()
        and not work.resolve().is_relative_to(ROOT.resolve()),
        "unsafe or occupied output",
    )
    pub.local_path(work.absolute().parent, work.name)
    raw = PROFILE.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PROFILE_SHA, "unreviewed profile")
    profile = json.loads(raw)
    require(
        type(profile.get("schema_version")) is int
        and profile["schema_version"] == 1
        and isinstance(profile.get("source"), dict)
        and profile["source"].get("hub_repository") == pub.HUB_REPOSITORY
        and profile["source_sha256"] == SOURCE_SHA
        and profile["gsm_sha256"] == GSM_SHA
        and profile["scope"] == "GSE126575"
        and profile["dataset_id"] == "gse126575_venomseq"
        and profile["profile"] == "expression_source_counts_v1"
        and profile["count_unit"] == "raw_read_counts"
        and profile["participant_measurements"] is False
        and profile["scientific_admission"] is False
        and profile["derivation_sha256"] == derivation()
        and set(profile["files"]) == set(TABLES) | {"NOTICE.md"},
        "unexpected release profile",
    )
    result = generate(work)
    require(
        result["query"] == profile["query"]
        and result["stats"] == profile["output_counts"]
        and result["files"] == {t: profile["files"][t] for t in TABLES}
        and result["query"]["joined_rows"] == result["stats"]["rows"],
        "incomplete technical join",
    )
    notice_raw = NOTICE.read_bytes()
    notice_info = profile["files"]["NOTICE.md"]
    require(
        len(notice_raw) == notice_info["size_bytes"]
        and hashlib.sha256(notice_raw).hexdigest() == notice_info["sha256"],
        "unreviewed notice",
    )
    with (work / "NOTICE.md").open("xb") as stream:
        stream.write(notice_raw)
    with (work / "normalization.json").open("xb") as stream:
        stream.write(raw)
    files = {
        **profile["files"],
        "normalization.json": {"sha256": PROFILE_SHA, "size_bytes": len(raw)},
    }
    require({p.name for p in work.iterdir()} == set(files), "unexpected family members")
    objects: list[dict[str, Any]] = []
    for name in (*TABLES, "NOTICE.md", "normalization.json"):
        info = files[name]
        size_bytes = info["size_bytes"]
        require(
            set(info) == {"sha256", "size_bytes"}
            and type(size_bytes) is int
            and 0 < size_bytes <= LIMIT,
            "unbounded output",
        )
        objects.append(
            {
                "kind": "retained_artifact",
                "source_path": name,
                **info,
                "path_in_repo": f"silver/expression/gse126575_venomseq/{PROFILE_SHA}/{name}",
                "redistribution_basis": (
                    "Reviewed GSE126575 IMR-32 raw read-count projection under public "
                    "GEO/NCBI policy; contributor rights and Romano et al. attribution "
                    "retained. See release NOTICE.md."
                ),
            }
        )
    release_id = "silver-expr-gse126575-" + PROFILE_SHA[:26]
    manifest_raw = (
        json.dumps(
            {
                "schema_version": 1,
                "repo_id": pub.HUB_REPOSITORY,
                "source_repository": pub.REPOSITORY,
                "release_id": release_id,
                "objects": objects,
            },
            indent=2,
            sort_keys=True,
        ).encode()
        + b"\n"
    )
    manifest = pub.read_manifest(manifest_raw)
    payloads = pub.prepare(manifest, manifest_raw, work, work, False, revision)
    require(
        len(payloads) == 7 and sum(p.size_bytes for p in payloads) <= LIMIT,
        "family size bound",
    )
    return manifest, payloads, result["query"]


def producer_hash(previous: str, revision: str) -> str:
    """Verify an earlier producer without importing or executing its checkout."""

    def git(*args: str) -> bytes:
        return subprocess.run(
            ["git", "-C", str(ROOT), *args], check=True, capture_output=True, timeout=30
        ).stdout

    git("merge-base", "--is-ancestor", previous, revision)
    git(
        "diff",
        "--quiet",
        previous,
        revision,
        "--",
        f"{QUALIFICATION}/expression-normalization.json",
    )
    return hashlib.sha256(git("show", previous + ":tools/hf-release/publisher.py")).hexdigest()


def replay(reader: HfApi, hub_revision: str, files: list[pub.Payload], revision: str) -> str:
    """Bind the exact historical provenance separately from today's writer and gate."""
    expected = files[-1]
    raw = pipeline.remote_bytes(reader, hub_revision, expected.path_in_repo, 128 * 1024)
    previous = pipeline.hex_value(pipeline.load_json(raw).get("source_revision"), 40)
    require(isinstance(expected.content, bytes), "expected byte provenance payload")
    assert isinstance(expected.content, bytes)
    original: bytes = expected.content
    if previous != revision:
        data = json.loads(original)
        data.update(
            source_revision=previous,
            source_commit_url=f"{pub.REPOSITORY}/commit/{previous}",
            publisher_sha256=producer_hash(previous, revision),
        )
        original = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
    require(original == raw, "occupied provenance differs")
    files[-1] = pub.bytes_payload(expected.path_in_repo, raw)
    return previous


def receipt_bytes(receipt: dict[str, Any]) -> bytes:
    return (json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def qualify_remote(
    files: list[pub.Payload], query: dict[str, Any], work: Path, receipt: dict[str, Any]
) -> None:
    remote = receipt.get("hub_commit") or receipt["hub_verified_revision"]
    require(
        isinstance(remote, str) and bool(re.fullmatch("[0-9a-f]{40}", remote)), "invalid commit"
    )
    actual = receive_public(files, remote, work)
    require(actual == query, "immutable query mismatch")
    receipt["remote_qualification"] = {
        "hub_revision": remote,
        "actual_object_bytes_verified": len(files),
        "query": actual,
        "remote_read_verified": True,
        "publication_verified": True,
        "scientific_admission": False,
    }


def preserve(work: Path, revision: str, dry: Path | None, receipt: dict[str, Any]) -> None:
    upload = dry is not None
    require_source(revision, upload)
    manifest, files, query = bundle(work, revision)
    reader = HfApi(token=False)
    info = reader.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(
        info.private is False and bool(re.fullmatch("[a-f0-9]{40}", info.sha or "")),
        "public immutable target required",
    )
    assert info.sha is not None
    present = reader.get_paths_info(
        pub.HUB_REPOSITORY,
        [f.path_in_repo for f in files],
        repo_type="dataset",
        revision=info.sha,
    )
    if present:
        require(len(present) == len(files), "partial occupied family")
    producer_rev = replay(reader, info.sha, files, revision) if present else revision
    receipt.update(
        source_revision=revision,
        producer_revision=producer_rev,
        normalization_id=PROFILE_SHA,
        hub_parent_commit=info.sha,
        release_id=manifest["release_id"],
        local_query=query,
        objects=[
            {
                "path_in_repo": f.path_in_repo,
                "sha256": f.sha256,
                "size_bytes": f.size_bytes,
            }
            for f in files
        ],
    )
    if present:
        receipt["remote_objects"] = pub.verify_remote(reader, pub.HUB_REPOSITORY, info.sha, files)
        receipt.update(status="already_published_verified", hub_verified_revision=info.sha)
        qualify_remote(files, query, work, receipt)
    else:
        receipt["status"] = "dry_run_verified"
    if not upload:
        return
    assert dry is not None
    path = pub.local_path(dry.absolute().parent, dry.name)
    require(path.is_file() and path.stat().st_size <= 128 * 1024, "invalid dry receipt")
    data = path.read_bytes()
    require(data == receipt_bytes(receipt), "dry receipt differs")
    receipt["dry_receipt_sha256"] = hashlib.sha256(data).hexdigest()
    receipt["strict_gate"] = gate.wait_for_strict(revision)
    require_source(revision, True)
    if not present:
        pub.publish(HfApi(), manifest, files, receipt, no_overwrite=True)
        qualify_remote(files, query, work, receipt)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source-revision", required=True)
    cli.add_argument("--work", type=Path, required=True)
    cli.add_argument("--receipt", type=Path, required=True)
    cli.add_argument("--dry-receipt", type=Path)
    cli.add_argument("--upload", action="store_true")
    args = cli.parse_args(argv)
    receipt: dict[str, Any] = {
        "status": "failed",
        "schema_version": 1,
        "scientific_admission": False,
        "participant_measurements": False,
    }
    try:
        target = pub.local_path(args.receipt.absolute().parent, args.receipt.name)
        require(
            not target.exists()
            and not target.resolve().is_relative_to(ROOT.resolve())
            and not target.resolve().is_relative_to(args.work.resolve()),
            "invalid receipt path",
        )
    except (pub.ReleaseError, OSError):
        return 1
    try:
        require(
            args.upload == (args.dry_receipt is not None),
            "explicit upload and dry receipt required",
        )
        preserve(args.work, args.source_revision, args.dry_receipt, receipt)
    except Exception as exc:
        receipt.update(status="failed", failure_type=type(exc).__name__)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as f:
        f.write(receipt_bytes(receipt))
    return int(receipt["status"] == "failed")


if __name__ == "__main__":
    raise SystemExit(main())
