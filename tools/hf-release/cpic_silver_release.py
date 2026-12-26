#!/usr/bin/env python3
"""Receive the reviewed CC0-1.0 CPIC diplotype Silver family in the existing publisher."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pipeline
import publisher as pub
import silver_release as silver
from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[2]
QUALIFICATION = "research/qualification/silver-multimodality-2026-12-26"
PROFILE = ROOT / QUALIFICATION / "cpic-normalization.json"
NOTICE = ROOT / QUALIFICATION / "cpic-NOTICE.md"
PROFILE_SHA = "4230724892b80497c25e3a475dd725c1048c6121cb6882a8eaa65b414bef73f1"
SOURCE_SHA = "568c77c697108d8999033c941f7a995b1a2605d669e189e62912cb7df5e1d859"
HUB_REVISION = "e1ed5656abb5892102b2dc56f1bd9d7a497017cb"
TABLES = (
    "features.parquet",
    "sample_metadata.parquet",
    "feature_entity_map.parquet",
)
LIMIT = 64 * 1024**2
DERIVATION = (
    "scripts/cpic_silver.py",
    "research/registries/hgnc-gene-references.json",
    "research/releases/2026-12-08-cpic-diplotypes/manifest.json",
    "research/releases/2026-12-19-cpic-diplotypes/manifest.json",
    "research/releases/2026-12-25-cpic-storage/manifest.json",
)
REVIEWED = (
    *DERIVATION,
    ".github/workflows/publish-hf.yml",
    "tools/hf-release/cpic_silver_release.py",
    "tools/hf-release/pipeline.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/silver_release.py",
    "scripts/publisher_strict_gate.py",
    f"{QUALIFICATION}/cpic-normalization.json",
    f"{QUALIFICATION}/cpic-NOTICE.md",
)
gate = silver.gate
require = silver.require


def require_source(revision: str, upload: bool) -> None:
    silver.require_source(ROOT, revision, upload)
    require(
        os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.getenv("SILVER_TARGET") == "hosted-cpic-silver",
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


def projection() -> Any:
    scripts_dir = str(ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import cpic_silver

    mod_file = getattr(cpic_silver, "__file__", None)
    require(
        isinstance(mod_file, str)
        and Path(mod_file).resolve() == pub.local_path(ROOT, "scripts/cpic_silver.py"),
        "unexpected CPIC Silver module",
    )
    return cpic_silver


def generate(work: Path) -> dict[str, Any]:
    return cast(dict[str, Any], projection().generate(work, root=ROOT))


def receive_public(payloads: list[pub.Payload], revision: str, work: Path) -> dict[str, Any]:
    return cast(dict[str, Any], projection().receive_public(payloads, revision, work, root=ROOT))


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
    profile = cast(dict[str, Any], json.loads(raw))
    require(
        profile["schema_version"] == 1
        and profile["profile"] == "pgx_diplotype_reference_v1"
        and profile["dataset_id"] == "cpic_diplotypes"
        and profile["hub_repository"] == pub.HUB_REPOSITORY
        and profile["hub_revision"] == HUB_REVISION
        and profile["source_manifest_set_sha256"] == SOURCE_SHA
        and profile["gene_drug_pairs_status"] == "held_no_gene_drug_table"
        and profile["participant_measurements"] is False
        and profile["scientific_admission"] is False
        and profile["derivation_sha256"] == derivation()
        and set(profile["files"]) == set(TABLES) | {"NOTICE.md"},
        "unexpected release profile",
    )
    notice_raw = NOTICE.read_bytes()
    require(
        {
            "sha256": hashlib.sha256(notice_raw).hexdigest(),
            "size_bytes": len(notice_raw),
        }
        == profile["files"]["NOTICE.md"],
        "unexpected NOTICE.md",
    )
    result = generate(work)
    require(
        result["query"] == profile["query"]
        and result["stats"] == profile["output_counts"]
        and result["source_manifest_set_sha256"] == SOURCE_SHA
        and result["stats"]["rows"] == profile["rows"] == result["query"]["joined_rows"]
        and result["query"]["distinct_genes"] == 16
        and result["query"]["distinct_sources"] == 32
        and result["files"] == {k: profile["files"][k] for k in TABLES},
        "incomplete CPIC join or output mismatch",
    )
    with (work / "NOTICE.md").open("xb") as stream:
        stream.write(notice_raw)
    with (work / "normalization.json").open("xb") as stream:
        stream.write(raw)
    files: dict[str, dict[str, Any]] = {
        **cast(dict[str, dict[str, Any]], profile["files"]),
        "normalization.json": {"sha256": PROFILE_SHA, "size_bytes": len(raw)},
    }
    require({p.name for p in work.iterdir()} == set(files), "unexpected family members")
    objects: list[dict[str, Any]] = []
    for name in (*TABLES, "NOTICE.md", "normalization.json"):
        info = files[name]
        require(
            set(info) == {"sha256", "size_bytes"}
            and type(info["size_bytes"]) is int
            and 0 < info["size_bytes"] <= LIMIT,
            "unbounded output",
        )
        objects.append(
            {
                "kind": "retained_artifact",
                "source_path": name,
                **info,
                "path_in_repo": f"silver/pgx_reference/cpic_diplotypes/{PROFILE_SHA}/{name}",
                "redistribution_basis": (
                    "CC0-1.0 CPIC-curated diplotype-phenotype reference projection "
                    "across 32 pinned Bronze workbooks (editions 2026-10-26 and "
                    "2026-12-11, including MT-RNR1 record 1405723). See NOTICE.md "
                    "and upstream Bronze release notices."
                ),
            }
        )
    release_id = "silver-pgx-cpic-" + PROFILE_SHA[:32]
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
    return manifest, payloads, cast(dict[str, Any], result["query"])


def producer_hash(previous: str, revision: str) -> str:
    """Verify an earlier producer without importing or executing its checkout."""

    def git(*args: str) -> bytes:
        return subprocess.run(
            ["git", "-C", str(ROOT), *args], check=True, capture_output=True, timeout=30
        ).stdout

    git("merge-base", "--is-ancestor", previous, revision)
    git("diff", "--quiet", previous, revision, "--", f"{QUALIFICATION}/cpic-normalization.json")
    return hashlib.sha256(git("show", previous + ":tools/hf-release/publisher.py")).hexdigest()


def replay(reader: Any, hub_revision: str, files: list[pub.Payload], revision: str) -> str:
    """Bind the exact historical provenance separately from today's writer and gate."""
    expected = files[-1]
    raw = pipeline.remote_bytes(reader, hub_revision, expected.path_in_repo, 128 * 1024)
    previous = pipeline.hex_value(pipeline.load_json(raw).get("source_revision"), 40)
    original = expected.content
    require(isinstance(original, bytes), "expected provenance bytes")
    assert isinstance(original, bytes)
    if previous != revision:
        data = cast(dict[str, Any], json.loads(original))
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
    remote = cast(str, receipt.get("hub_commit") or receipt["hub_verified_revision"])
    require(bool(re.fullmatch(r"[0-9a-f]{40}", remote)), "invalid Hub commit")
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
        info.private is False and bool(re.fullmatch(r"[a-f0-9]{40}", info.sha or "")),
        "public immutable target required",
    )
    hub_sha = cast(str, info.sha)
    present = reader.get_paths_info(
        pub.HUB_REPOSITORY,
        [f.path_in_repo for f in files],
        repo_type="dataset",
        revision=hub_sha,
    )
    if present:
        require(len(present) == len(files), "partial occupied family")
    producer = replay(reader, hub_sha, files, revision) if present else revision
    receipt.update(
        source_revision=revision,
        producer_revision=producer,
        normalization_id=PROFILE_SHA,
        hub_parent_commit=hub_sha,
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
        receipt["remote_objects"] = pub.verify_remote(reader, pub.HUB_REPOSITORY, hub_sha, files)
        receipt.update(status="already_published_verified", hub_verified_revision=hub_sha)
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
    with target.open("xb") as stream:
        stream.write(receipt_bytes(receipt))
    return int(receipt["status"] == "failed")


if __name__ == "__main__":
    raise SystemExit(main())
