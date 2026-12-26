#!/usr/bin/env python3
"""Receive a single reviewed, non-participant methylation family in the existing publisher."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pipeline
import publisher as pub
import silver_release as silver
from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[2]
QUALIFICATION = "research/qualification/methylation-silver-2026-12-26"
PROFILE = ROOT / QUALIFICATION / "normalization.json"
PROFILE_SHA = "e3dc8fe686638211a99181445e7846890d65905f782a8aee62bbf1d3b7231db2"
SOURCE_SHA = "f49d39854f7560a194aef5c1e46f28ef06f804b1e79e70a2694cb21f0e2d37db"
TABLES = (
    "features.parquet",
    "sample_metadata.parquet",
    "feature_entity_map.parquet",
    "source_index.parquet",
)
LIMIT = 512 * 1024**2
DERIVATION = (
    "scripts/methylation_silver.py",
    "research/registries/methylation-silver.json",
    *(
        f"{QUALIFICATION}/{name}"
        for name in ("inspect_tables.py", "matrix.py", "public_projection.py", "bronze.json")
    ),
)
REVIEWED = (
    *DERIVATION,
    ".github/workflows/publish-hf.yml",
    "tools/hf-release/methylation_release.py",
    "tools/hf-release/pipeline.py",
    "scripts/historical_release_source.py",
    f"{QUALIFICATION}/qualify.py",
    f"{QUALIFICATION}/normalization.json",
    f"{QUALIFICATION}/NOTICE.md",
)
gate = silver.gate
require = silver.require


def require_source(revision, upload):
    silver.require_source(ROOT, revision, upload)
    require(
        os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.getenv("METHYLATION_TARGET") == "hosted-methylation",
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


def projection():
    sys.path.insert(0, str(ROOT / QUALIFICATION))
    import public_projection

    for name in ("public_projection", "inspect_tables", "matrix"):
        require(
            Path(sys.modules[name].__file__).resolve()
            == pub.local_path(ROOT, f"{QUALIFICATION}/{name}.py"),
            "unexpected projection code",
        )
    require(
        Path(public_projection.ms.__file__).resolve()
        == pub.local_path(ROOT, "scripts/methylation_silver.py"),
        "unexpected methylation planner",
    )
    return public_projection


def generate(work):
    return projection().generate(work)


def receive_public(payloads, revision, work):
    return projection().receive_public(payloads, revision, work)


def derivation():
    return {p: hashlib.sha256(pub.local_path(ROOT, p).read_bytes()).hexdigest() for p in DERIVATION}


def bundle(work, revision):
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
        profile["source_sha256"] == SOURCE_SHA
        and profile["scope"] == "GSE299394"
        and profile["profile"] == "methylation_source_observations_v1"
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
        and result["stats"]["features"] == profile["features"] == result["query"]["joined_rows"]
        and result["query"]["row_limit"] == 18
        and result["query"]["technical_keys"] == 17,
        "incomplete technical join",
    )
    with (work / "NOTICE.md").open("xb") as stream:
        stream.write(PROFILE.with_name("NOTICE.md").read_bytes())
    with (work / "normalization.json").open("xb") as stream:
        stream.write(raw)
    files = {
        **profile["files"],
        "normalization.json": {"sha256": PROFILE_SHA, "size_bytes": len(raw)},
    }
    require({p.name for p in work.iterdir()} == set(files), "unexpected family members")
    objects = []
    for name in (*TABLES, "NOTICE.md", "normalization.json"):
        info = files[name]
        require(
            set(info) == {"sha256", "size_bytes"} and 0 < info["size_bytes"] <= LIMIT,
            "unbounded output",
        )
        slug = "source_index" if name == "source_index.parquet" else "gse299394"
        objects.append(
            {
                "kind": "retained_artifact",
                "source_path": name,
                **info,
                "path_in_repo": f"silver/methylation/{slug}/{PROFILE_SHA}/{name}",
                "redistribution_basis": "Reviewed GSE299394 engineered-cell technical projection and factual file inventory only. See the release NOTICE.md and the original GEO notices.",
            }
        )
    release_id = "silver-methylation-" + PROFILE_SHA[:32]
    raw = (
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
    manifest = pub.read_manifest(raw)
    payloads = pub.prepare(manifest, raw, work, work, False, revision)
    require(
        len(payloads) == 8 and sum(p.size_bytes for p in payloads) <= LIMIT,
        "family size bound",
    )
    return manifest, payloads, result["query"]


def producer_hash(previous, revision):
    """Verify an earlier producer without importing or executing its checkout."""

    def git(*args):
        return subprocess.run(
            ["git", "-C", str(ROOT), *args], check=True, capture_output=True, timeout=30
        ).stdout

    git("merge-base", "--is-ancestor", previous, revision)
    git("diff", "--quiet", previous, revision, "--", f"{QUALIFICATION}/normalization.json")
    return hashlib.sha256(git("show", previous + ":tools/hf-release/publisher.py")).hexdigest()


def replay(reader, hub_revision, files, revision):
    """Bind the exact historical provenance separately from today's writer and gate."""
    expected = files[-1]
    raw = pipeline.remote_bytes(reader, hub_revision, expected.path_in_repo, 128 * 1024)
    previous = pipeline.hex_value(pipeline.load_json(raw).get("source_revision"), 40)
    original = expected.content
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


def receipt_bytes(receipt):
    return (json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def qualify_remote(files, query, work, receipt):
    remote = receipt.get("hub_commit") or receipt["hub_verified_revision"]
    require(bool(re.fullmatch("[0-9a-f]{40}", remote)), "invalid Hub commit")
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


def preserve(work, revision, dry, receipt):
    upload = dry is not None
    require_source(revision, upload)
    manifest, files, query = bundle(work, revision)
    reader = HfApi(token=False)
    info = reader.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(
        info.private is False and bool(re.fullmatch("[a-f0-9]{40}", info.sha or "")),
        "public immutable target required",
    )
    present = reader.get_paths_info(
        pub.HUB_REPOSITORY,
        [f.path_in_repo for f in files],
        repo_type="dataset",
        revision=info.sha,
    )
    if present:
        require(len(present) == len(files), "partial occupied family")
    producer = replay(reader, info.sha, files, revision) if present else revision
    receipt.update(
        source_revision=revision,
        producer_revision=producer,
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
    path = pub.local_path(dry.absolute().parent, dry.name)
    require(path.is_file() and path.stat().st_size <= 128 * 1024, "invalid dry receipt")
    data = path.read_bytes()
    # Both invocations use the same writer. Exact bytes also distinguish duplicate
    # keys, booleans and numeric types, and bind any occupied-family readback.
    require(data == receipt_bytes(receipt), "dry receipt differs")
    receipt["dry_receipt_sha256"] = hashlib.sha256(data).hexdigest()
    receipt["strict_gate"] = gate.wait_for_strict(revision)
    require_source(revision, True)
    if not present:
        pub.publish(HfApi(), manifest, files, receipt, no_overwrite=True)
        qualify_remote(files, query, work, receipt)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source-revision", required=True)
    cli.add_argument("--work", type=Path, required=True)
    cli.add_argument("--receipt", type=Path, required=True)
    cli.add_argument("--dry-receipt", type=Path)
    cli.add_argument("--upload", action="store_true")
    args = cli.parse_args(argv)
    receipt = {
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
