#!/usr/bin/env python3
"""Project the reviewed methylation selection from received Bronze manifests."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = "research/registries/methylation-silver.json"
BRONZE = "research/qualification/methylation-silver-2026-12-26/bronze.json"
PIPELINE = "research/experiments/pipeline.json"
BRONZE_SHA256 = "3d6ca12bb2bc37c8572c3782cb3c561c24b302742550d6601538197c7de24e9e"
REGISTRY_SHA256 = "5c28436bcb10c9fca4e18dc28841290d832c790ea4c3ab89b020bb738b2bfa5e"
HUB = "edithatogo/rare-omics-atlas"
Row = dict[str, Any]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pinned(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if path.is_symlink() or digest(data) != expected:
        raise ValueError(f"Changed file identity: {path.name}")
    return data


def manifest(root: Path, releases: list[Row], release_id: str, expected: str) -> list[Row]:
    path = f"research/releases/{release_id}/manifest.json"
    match = [r for r in releases if r["id"] == release_id]
    if (
        len(match) != 1
        or match[0]["manifest"] != path
        or match[0]["manifest_sha256"] != expected
        or match[0]["mode"] != "publish"
    ):
        raise ValueError(f"Bronze registration mismatch: {release_id}")
    data = json.loads(pinned(root / path, expected))
    if data["repo_id"] != HUB or data["release_id"] != release_id:
        raise ValueError("Unexpected release identity")
    return data["objects"]


def check_members(objects: list[Row], selection: Row) -> None:
    """Match the canonical set observed in the three reconciled Actions receipts."""
    keys = sorted(
        (
            {
                "path_digest": digest(o["path_in_repo"].encode()),
                "release_digest": digest(o["release_id"].encode()),
                "sha256": o["sha256"],
                "size_bytes": o["size_bytes"],
            }
            for o in objects
        ),
        key=lambda row: row["path_digest"],
    )
    if (
        digest(json.dumps(keys, sort_keys=True, separators=(",", ":")).encode())
        != selection["member_set_sha256"]
    ):
        raise ValueError("Bronze membership changed")


def catalogue(root: Path, releases: list[Row], profiles: Row) -> dict[str, Row]:
    ((release_id, expected),) = profiles["catalogue"].items()
    items = manifest(root, releases, release_id, expected)

    def rows(name: str) -> list[Row]:
        entry = next(x for x in items if x["path_in_repo"].endswith("/" + name))
        return [
            json.loads(line)
            for line in pinned(root / entry["source_path"], entry["sha256"]).splitlines()
        ]

    counts = Counter(row["dataset_accession"] for row in rows("assays.jsonl"))
    return {
        s["accession"]: {
            "assay_memberships": counts[s["accession"]],
            "platforms": s.get("platform_accessions", []),
        }
        for s in rows("datasets.jsonl")
    }


def archive_index(root: Path) -> dict[str, Row]:
    """Use accession-independent compressed hashes. Counts never imply sample pairing."""
    indexed: dict[str, Row] = {}

    def read(name: str, sha: str, key: str) -> list[Row]:
        path = f"research/qualification/{name}.json"
        items: list[Row] = json.loads(pinned(root / path, sha))[key]
        return [dict(item, receipt=path, receipt_sha256=sha) for item in items]

    def add(item: Row, count: int, tier: str) -> None:
        indexed[item["sha256"]] = {
            "receipt": item["receipt"],
            "receipt_sha256": item["receipt_sha256"],
            "idat_members": count,
            "tier": tier,
        }

    for r in read(
        "initial-source-receipt",
        "15bc7c85b2bee788b880da7f432dcf481dfc069fd7e0b92867b16904bd158cc8",
        "archives",
    ):
        add(r, r["idat_members"], "idat_headers")
    for r in read(
        "bronze-methylation-receiving-2026-12-08",
        "a6d69aa2996285a3c932fccecd27737fed1b456b48b27ac6c6218ad63888063e",
        "files",
    ):
        if r["format"].get("idat"):
            add(r, r["format"]["idat"], "tar_headers")
    for r in read(
        "array-chromatin-source-qualification-2026-12-10",
        "1d9ae05a46bf1f8cb139454a258cf64cfcf049e7b5a477914db60ec019ec7271",
        "actual_results",
    ):
        if r["file"] == "GSE299394_RAW.tar":
            add(r, r["format_receipt"]["kind_counts"]["idat"], "member_crc")
    return indexed


def plan(root: Path = ROOT) -> Row:
    """No data fetch, publication authority, person linkage or graph activation."""
    receipt = json.loads(pinned(root / BRONZE, BRONZE_SHA256))
    profiles = json.loads(pinned(root / REGISTRY, REGISTRY_SHA256))
    releases = json.loads((root / PIPELINE).read_bytes())["input_releases"]
    known = catalogue(root, releases, profiles)
    archives = archive_index(root)
    series: dict[str, Row] = {}
    objects: list[Row] = []
    for release_id, expected in profiles["releases"].items():
        items = manifest(root, releases, release_id, expected)
        notice = next(x for x in items if x["path_in_repo"].endswith("/NOTICE.md"))
        pinned(root / notice["source_path"], notice["sha256"])
        for item in items:
            path = item["path_in_repo"]
            if not path.startswith("bronze/geo/"):
                continue
            _, _, accession, filename = path.split("/")
            if filename in profiles["excluded_other_modality"]:
                continue
            scope = next(
                (
                    key
                    for key in ("primary", "additional", "sequencing")
                    if accession in profiles[key]
                ),
                "core",
            )
            source_format = (
                "sequencing"
                if scope == "sequencing"
                else ("array_raw" if filename.endswith(".tar") else "array_matrix")
            )
            series[accession] = {
                "scope": scope,
                **known.get(accession, {"assay_memberships": None, "platforms": []}),
                "independent_participant_count": None,
            }
            objects.append(
                {
                    "accession": accession,
                    "scope": scope,
                    "format": source_format,
                    "filename": filename,
                    "release_id": release_id,
                    "manifest_sha256": expected,
                    "notice": notice["source_path"],
                    "notice_sha256": notice["sha256"],
                    **{
                        k: item[k]
                        for k in (
                            "source_url",
                            "path_in_repo",
                            "sha256",
                            "size_bytes",
                            "redistribution_basis",
                        )
                    },
                    "profile": profiles["tables"].get(filename),
                    "archive_evidence": archives[item["sha256"]]
                    if source_format == "array_raw"
                    else None,
                    "state": "pending" if source_format == "array_matrix" else "held",
                    "publication_verified": False,
                }
            )
    check_members(objects, receipt["source_selection"])
    if {o["filename"] for o in objects if o["format"] == "array_matrix"} != set(profiles["tables"]):
        raise ValueError("Incomplete matrix profile coverage")
    return {
        "schema_version": 1,
        "projection_profile": profiles["projection_profile"],
        "hub_repository": HUB,
        "hub_revision": receipt["inventory_revision"],
        "bronze_receipt_sha256": BRONZE_SHA256,
        "registry_sha256": REGISTRY_SHA256,
        "selection": receipt["source_selection"],
        "series": series,
        "objects": objects,
        "scientific_admission": False,
        "participant_publication": False,
    }


if __name__ == "__main__":
    print(json.dumps(plan(), sort_keys=True, indent=2))
