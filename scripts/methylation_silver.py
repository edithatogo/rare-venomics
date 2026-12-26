#!/usr/bin/env python3
"""Project the reviewed methylation selection from received Bronze manifests."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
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
PUBLIC_SOURCE = "f49d39854f7560a194aef5c1e46f28ef06f804b1e79e70a2694cb21f0e2d37db"
UNITS = {
    "beta_value": "fraction",
    "detection_p_value": "probability",
    "m_value": "source_M",
    "signal_a": "source_intensity",
    "signal_b": "source_intensity",
    "signal_methylated": "source_intensity",
    "signal_unmethylated": "source_intensity",
    "signal": "source_intensity",
    "beta_prime": "source_beta_prime",
    "reported_value": "source_unspecified",
}
NULLS = ["", "NA", "NaN", "NAN", "nan", "N/A", "NULL", "null", "#N/A", "."]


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


def channels_of(profile: Row) -> list[str]:
    return profile["channels"] + (["reported_value"] if "neutral_exception" in profile else [])


def numerical_scope(source_format: str, source_sha256: str) -> str:
    if source_format == "array_matrix":
        return "reviewed_cell_line" if source_sha256 == PUBLIC_SOURCE else "technical_receipt_only"
    return {"array_raw": "raw_method_held", "sequencing": "sequencing_method_held"}[source_format]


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
            profile = profiles["tables"].get(filename)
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
                    "profile": profile,
                    "numerical_scope": numerical_scope(source_format, item["sha256"]),
                    "channel_units": {c: UNITS[c] for c in channels_of(profile)}
                    if profile
                    else None,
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
        "source_null_markers": NULLS,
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


PARQUET_FILES = ("features.parquet", "sample_metadata.parquet", "feature_entity_map.parquet")


def is_count(value: object, least: int = 1) -> bool:
    return type(value) is int and value >= least


def is_digest(value: object) -> bool:
    return isinstance(value, str) and bool(re.fullmatch("[0-9a-f]{64}", value))


MAX_EXPANDED = 32 * 1024**3
MAX_JOIN_ROWS = 262144
RESERVE = 2 * 1024**3
CONVERSION_KEYS = frozenset(
    """
    status scientific_admission publication_verified filename source_sha256 source_bytes
    expanded_sha256 expanded_bytes measurement_columns measurement_cells features joined_rows
    samples probes unpaired_columns probe_classes nulls files elapsed_ms attempts
    free_bytes_before free_bytes_after join_batches largest_join
""".split()
)
SHARD_KEYS = frozenset(
    """
    schema_version projection_profile shard revision run_id attempt bronze_receipt_sha256
    registry_sha256 hub_revision tables runtime process_max_rss_kib scientific_admission
    participant_publication
""".split()
)


def unique(pairs: list[tuple[str, Any]]) -> Row:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Repeated JSON key")
    return result


def file_identity(info: Row) -> bool:
    return (
        type(info) is dict
        and set(info) == {"size_bytes", "sha256"}
        and is_count(info["size_bytes"])
        and is_digest(info["sha256"])
    )


def validate_preflight(report: Row, stats: Row, tables: Row) -> None:
    if report == {"status": "held"}:
        return
    if type(report) is not dict or set(report) != {"status", "query", "files"}:
        raise ValueError("Unexpected public preflight fields")
    files: Row = report["files"]
    q: Row = report["query"]
    if not (
        report["status"] == "verified"
        and type(files) is dict
        and set(files) == {*PARQUET_FILES, "source_index.parquet", "NOTICE.md"}
        and all(file_identity(f) for f in files.values())
        and sum(f["size_bytes"] for f in files.values()) <= 512 * 1024**2
        and all(files[k] == tables[k] for k in PARQUET_FILES)
        and stats["samples"] == 17
        and stats["unpaired_columns"] == 0
        and stats["probe_classes"]["other"] == 0
        and type(q) is dict
        and set(q) == {"row_limit", "technical_keys", "joined_rows", "result_sha256"}
        and is_digest(q["result_sha256"])
        and all(is_count(q[k]) for k in ("row_limit", "technical_keys", "joined_rows"))
        and q["technical_keys"] == 17
        and q["row_limit"] == 18
        and q["joined_rows"] == stats["features"]
    ):
        raise ValueError("Incomplete public preflight")


def validate_conversion(item: Row, record: Row) -> None:
    profile = item["profile"]
    public = item["sha256"] == PUBLIC_SOURCE
    keys = CONVERSION_KEYS | {"public_preflight"} if public else CONVERSION_KEYS
    if not (
        frozenset(record) == keys
        and is_count(record["elapsed_ms"], 0)
        and is_count(record["attempts"])
        and record["attempts"] <= 3
        and is_count(record["free_bytes_before"], RESERVE + 3 * item["size_bytes"])
        and is_count(record["free_bytes_after"], RESERVE)
        and is_count(record["source_bytes"])
        and record.get("status") == "verified"
        and record.get("scientific_admission") is False
        and record.get("publication_verified") is False
        and record.get("filename") == item["filename"]
        and record.get("source_sha256") == item["sha256"]
        and record.get("source_bytes") == item["size_bytes"]
        and is_digest(record.get("expanded_sha256"))
        and is_count(record.get("expanded_bytes"))
        and record["expanded_bytes"] <= MAX_EXPANDED
        and all(
            profile.get(k, record[k]) == record[k] for k in ("expanded_bytes", "expanded_sha256")
        )
    ):
        raise ValueError("Unverified or different measurement object")
    counts = (
        "measurement_columns",
        "measurement_cells",
        "features",
        "joined_rows",
        "join_batches",
        "largest_join",
        "samples",
        "probes",
    )
    if not all(is_count(record.get(k)) for k in counts):
        raise ValueError("Missing or invalid measurement counts")
    probes = record["probes"]
    width = profile["columns"] - int(profile["corner"]) - profile.get("auxiliary_columns", 0)
    roles = profile["channels"]
    groups = width // len(roles)
    unpaired = record.get("unpaired_columns")
    separate = unpaired == width and profile.get("allow_unpaired") is True
    samples = width if separate else groups
    if not (
        is_count(unpaired, 0)
        and (separate or (unpaired == 0 and "neutral_exception" not in profile))
        and width == record["measurement_columns"]
        and record["measurement_cells"] == width * probes
        and samples == record["samples"]
        and record["largest_join"] <= MAX_JOIN_ROWS
        and record["join_batches"] + record["largest_join"] - 1 <= record["joined_rows"]
        and record["joined_rows"] <= record["join_batches"] * record["largest_join"]
        and record["joined_rows"] == record["features"] == samples * probes
    ):
        raise ValueError("Incomplete row, source-column or join coverage")
    axes: Row = record["probe_classes"]
    if not (
        type(axes) is dict
        and set(axes) == {"cg", "ch", "rs", "other"}
        and all(is_count(v, 0) for v in axes.values())
        and sum(axes.values()) == probes
    ):
        raise ValueError("Probe axis coverage differs")
    max_counts = {r: groups * probes for r in roles}
    if exc := profile.get("neutral_exception"):
        max_counts["reported_value"] = exc["count"] * probes
        max_counts[roles[exc["channel"]]] -= max_counts["reported_value"]
    missing: Row = record["nulls"]
    if not (
        type(missing) is dict
        and set(missing) == set(max_counts)
        and all(is_count(v, 0) and v <= max_counts[k] for k, v in missing.items())
    ):
        raise ValueError("Null accounting differs")
    files: Row = record["files"]
    if (
        type(files) is not dict
        or set(files) != set(PARQUET_FILES)
        or not all(file_identity(f) for f in files.values())
    ):
        raise ValueError("Incomplete Parquet identity")
    if public:
        validate_preflight(record["public_preflight"], record, files)


def qualify_receipts(
    source_plan: Row, receipts: list[Row], revision: str, run_id: str, attempt: str
) -> Row:
    """Validate minimized technical receipts against their caller-supplied provider identity."""
    required: dict[str, Row] = {}
    for item in source_plan["objects"]:
        if item["format"] == "array_matrix":
            required[item["filename"]] = item
    expected_shards = {o["profile"]["shard"] for o in required.values()}
    seen: set[str] = set()
    outputs: list[Row] = []
    if not (
        re.fullmatch("[0-9a-f]{40}", revision)
        and re.fullmatch("[1-9][0-9]*", run_id)
        and re.fullmatch("[1-9][0-9]*", attempt)
    ):
        raise ValueError("Invalid workflow identity")
    for r in receipts:
        if (
            frozenset(r) != SHARD_KEYS
            or type(r.get("tables")) is not list
            or not is_count(r["process_max_rss_kib"])
        ):
            raise ValueError("Unexpected technical receipt fields")
        shard = r["shard"]
        if not (
            shard in expected_shards
            and r.get("revision") == revision
            and r.get("run_id") == run_id
            and r.get("attempt") == attempt
            and type(r.get("schema_version")) is int
            and r["schema_version"] == 1
            and r.get("projection_profile") == source_plan["projection_profile"]
            and r.get("registry_sha256") == REGISTRY_SHA256
            and r.get("bronze_receipt_sha256") == BRONZE_SHA256
            and r.get("hub_revision") == source_plan["hub_revision"]
            and r.get("runtime") == {"python": "3.15.2", "pyarrow": "26.0.1", "duckdb": "2.0.1"}
            and r.get("scientific_admission") is False
            and r.get("participant_publication") is False
        ):
            raise ValueError("Unverified or duplicate workflow shard")
        expected_shards.remove(shard)
        tables: list[Row] = r["tables"]
        for record in tables:
            name = record["filename"]
            if name in seen or name not in required or required[name]["profile"]["shard"] != shard:
                raise ValueError("Unexpected or repeated matrix")
            seen.add(name)
            validate_conversion(required[name], record)
            outputs.append(record)
    if expected_shards or seen != set(required):
        raise ValueError("Partial methylation qualification")
    return {
        "technical_receipt_verified": True,
        "public_preflight": next(
            t["public_preflight"] for t in outputs if t["source_sha256"] == PUBLIC_SOURCE
        ),
        "matrix_count": len(outputs),
        "join_batches": sum(row["join_batches"] for row in outputs),
        "largest_join": max(row["largest_join"] for row in outputs),
        "series_count": len({o["accession"] for o in required.values()}),
        "measurement_cells": sum(row["measurement_cells"] for row in outputs),
        "source_bytes": sum(row["source_bytes"] for row in outputs),
        "features": sum(row["features"] for row in outputs),
        "publication_verified": False,
        "scientific_admission": False,
        "missing_cells": sum(sum(row["nulls"].values()) for row in outputs),
    }


def handoff(source_plan: Row, encoded: str) -> dict[str, tuple[str, str]]:
    """Validate all same-run artifact identifiers before requesting any download."""
    shards = {
        r["profile"]["shard"] for r in source_plan["objects"] if r["format"] == "array_matrix"
    }
    refs: Row = json.loads(encoded, object_pairs_hook=unique)
    if type(refs) is not dict or set(refs) != {s.replace("-", "_") for s in shards}:
        raise ValueError("Incomplete shard outputs")
    result: dict[str, tuple[str, str]] = {}
    for shard in sorted(shards):
        token = refs[shard.replace("-", "_")]
        if not isinstance(token, str):
            raise ValueError("Invalid shard reference")
        match = re.fullmatch("([1-9][0-9]{0,19}):([0-9a-f]{64})", token)
        if match is None or any(i == match[1] for i, _ in result.values()):
            raise ValueError("Invalid or repeated artifact")
        result[shard] = (match[1], match[2])
    return result


def receive(
    source_plan: Row, encoded: str, folder: Path, revision: str, run_id: str, attempt: str
) -> Row:
    refs = handoff(source_plan, encoded)
    if {f.name for f in folder.iterdir()} != {f"methylation-{shard}.json" for shard in refs}:
        raise ValueError("Unexpected or missing shard file")
    docs: list[Row] = []
    for shard, (_, sha) in refs.items():
        path = folder / f"methylation-{shard}.json"
        if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 128 * 1024:
            raise ValueError("Expected a bounded receipt")
        data = json.loads(pinned(path, sha), object_pairs_hook=unique)
        if data["shard"] != shard:
            raise ValueError("Exchanged shard")
        docs.append(data)
    summary = qualify_receipts(source_plan, docs, revision, run_id, attempt)
    return {
        "schema_version": 1,
        "source_revision": revision,
        "run_id": run_id,
        "attempt": attempt,
        "hub_revision": source_plan["hub_revision"],
        "registry_sha256": REGISTRY_SHA256,
        "bronze_receipt_sha256": BRONZE_SHA256,
        **summary,
        "shards": {s: {"artifact_id": i, "receipt_sha256": h} for s, (i, h) in refs.items()},
    }


def main(args: list[str]) -> None:
    report = plan()
    if args == ["artifact-ids"]:
        refs = handoff(report, os.environ["METHYLATION_ARTIFACTS"])
        print(",".join(i for i, _ in refs.values()))
        return
    if len(args) == 2 and args[0] == "receive":
        report = receive(
            report,
            os.environ["METHYLATION_ARTIFACTS"],
            Path(args[1]),
            os.environ["GITHUB_SHA"],
            os.environ["GITHUB_RUN_ID"],
            os.environ["GITHUB_RUN_ATTEMPT"],
        )
    elif args:
        raise ValueError("Expected no arguments, artifact-ids, or receive and a receipt directory")
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
