#!/usr/bin/env python3
"""Private HM450 exact-byte and IDAT integrity review; never admit a cohort."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import platform
import re
import struct
import tarfile
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any, cast
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SERIES = ("GSE97362", "GSE116300")
MAX_IDAT = 64 * 1024 * 1024
Record = dict[str, Any]


def inspect_archive(path: Path, pin: Record, expected: set[str]) -> dict[str, str]:
    """Verify pinned TAR and read selected gzip streams to EOF, without extraction."""
    found: dict[str, str] = {}
    if path.resolve() != path.absolute() or not path.is_file():
        raise ValueError("archive must be a regular non-symlink file")
    with path.open("rb") as raw:
        if (
            path.stat().st_size != pin["bytes"]
            or hashlib.file_digest(raw, "sha256").hexdigest() != pin["sha256"]
        ):
            raise ValueError("archive pin differs")
        raw.seek(0)
        with tarfile.open(fileobj=raw, mode="r:") as tar:
            for member in tar:
                name = PurePosixPath(member.name)
                if (
                    name.is_absolute()
                    or ".." in name.parts
                    or not (member.isfile() or member.isdir())
                ):
                    raise ValueError("unsafe archive member")
                if name.name not in expected:
                    continue
                if not member.isfile() or name.name in found:
                    raise ValueError("selected archive member is duplicate or nonregular")
                stream = tar.extractfile(member)
                if stream is None:
                    raise ValueError("selected archive member is unreadable")
                with stream, gzip.GzipFile(fileobj=stream) as data:
                    header = data.read(16)
                    if (
                        len(header) != 16
                        or header[:4] != b"IDAT"
                        or struct.unpack("<qI", header[4:])[0] != 3
                    ):
                        raise ValueError("invalid IDAT header")
                    digest = hashlib.sha256(header)
                    size = len(header)
                    while chunk := data.read(1024 * 1024):
                        size += len(chunk)
                        if size > MAX_IDAT:
                            raise ValueError("IDAT exceeds bounded size")
                        digest.update(chunk)
                    found[name.name] = digest.hexdigest()
        raw.seek(0)
        if hashlib.file_digest(raw, "sha256").hexdigest() != pin["sha256"]:
            raise ValueError("archive changed during review")
    if found.keys() != expected:
        raise ValueError("selected channel inventory is incomplete")
    return found


def duplicate_counts(pairs: list[tuple[str, str]]) -> dict[str, int]:
    return {
        "duplicate_channel_groups": sum(
            n > 1 for n in Counter(h for pair in pairs for h in pair).values()
        ),
        "duplicate_pair_groups": sum(n > 1 for n in Counter(pairs).values()),
    }


def run(root: Path, manifest_path: Path, archive_dir: Path, out: Path) -> None:
    """Use the received source ledger, retain per-assay channel hashes privately."""
    out = out.absolute()
    if out.resolve() != out or not out.is_relative_to(root / "data" / "silver"):
        raise ValueError("private output must be under ignored data/silver")
    if out.exists():
        raise ValueError("private output already exists")
    source = (root / "research/qualification/t01-cohort-resolution-2026-12-08.json").read_bytes()
    raw = manifest_path.read_bytes()
    manifest_sha = hashlib.sha256(raw).hexdigest()
    if manifest_sha != json.loads(source)["candidate-cohort.local.json_sha256"]:
        raise ValueError("candidate manifest differs from received source evidence")
    manifest = json.loads(raw)
    rows = [r for r in manifest["samples"] if r["status"] == "held_candidate"]
    if len(rows) != 40 or manifest["analysis_admitted"] is not False:
        raise ValueError("unexpected selected scope")
    original = (root / "research/qualification/initial-source-receipt.json").read_bytes()
    pins = json.loads(original)
    entries: list[Record] = []
    archive_pins: dict[str, Record] = {}
    for series in SERIES:
        selected = [r for r in rows if r["dataset_accession"] == series]
        names: dict[str, tuple[str, str]] = {}
        for row in selected:
            assay = row["assay_accession"]
            urls = cast(list[str], row["idat_urls"])
            channels = sorted(PurePosixPath(urlsplit(u).path).name for u in urls)
            if (
                assay in names
                or len(channels) != 2
                or not all(
                    re.fullmatch(r"GSM\d+_\d+_R\d+C\d+_(Grn|Red)\.idat\.gz", n)
                    and n.startswith(assay + "_")
                    for n in channels
                )
                or not channels[0].endswith("_Grn.idat.gz")
                or not channels[1].endswith("_Red.idat.gz")
            ):
                raise ValueError("selected channel declaration differs")
            names[assay] = (channels[0], channels[1])
        expected = {n for pair in names.values() for n in pair}
        count = 22 if series == SERIES[0] else 18
        if len(names) != count or len(expected) != 2 * count:
            raise ValueError("selected assay count differs")
        pin = next(p for p in pins["archives"] if p["accession"] == series)
        archive_pins[series] = {"bytes": pin["downloaded_bytes"], "sha256": pin["sha256"]}
        hashes = inspect_archive(archive_dir / f"{series}_RAW.tar", archive_pins[series], expected)
        entries.extend(
            {"series": series, "assay": assay, "green_sha256": hashes[g], "red_sha256": hashes[r]}
            for assay, (g, r) in sorted(names.items())
        )
    duplicates = duplicate_counts([(e["green_sha256"], e["red_sha256"]) for e in entries])
    receipt = {
        "schema_version": 1,
        "scope": "private_raw_integrity_only",
        "manifest_sha256": manifest_sha,
        "source_receipt_sha256": hashlib.sha256(source).hexdigest(),
        "original_receipt_sha256": hashlib.sha256(original).hexdigest(),
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "runtime": {
            "python": platform.python_version(),
            "system": platform.system(),
            "machine": platform.machine(),
        },
        "archives": archive_pins,
        "selected_assays": len(entries),
        "selected_channels_crc_checked": 2 * len(entries),
        **duplicates,
        "status": (
            "duplicate_review_required" if any(duplicates.values()) else "raw_integrity_passed"
        ),
        "scientific_admission": False,
        "person_identity_inferred": False,
        "assays": entries,
    }
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    path = out / "receipt.local.json"
    path.touch(mode=0o600, exist_ok=False)
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--archive-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(ROOT, args.manifest, args.archive_dir, args.out)


if __name__ == "__main__":
    main()
