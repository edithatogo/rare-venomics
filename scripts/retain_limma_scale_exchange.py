#!/usr/bin/env python3
"""Retain the six full synthetic scale files; do not adjudicate numerical parity."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath

MEMBERS = (
    "fixture/input_log2.csv",
    "fixture/design.csv",
    "fixture/contrasts.csv",
    "fixture/oracle.csv",
    "received/estimates.csv",
    "received/metadata.json",
)
MAX_FILE_BYTES = 512 * 1024 * 1024
MAX_TOTAL_BYTES = 1024 * 1024 * 1024
CHUNK_BYTES = 1024 * 1024
ARCHIVE = "full-exchange.zip"
MANIFEST = "full-exchange-retention.json"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def directory(path: Path) -> Path:
    """Use literal directory trees, including for the artifact destination."""
    absolute = path.absolute()
    if any(part.is_symlink() for part in (absolute, *absolute.parents)):
        raise ValueError("directory contains a symlink")
    if not absolute.is_dir():
        raise ValueError("directory is absent or not regular")
    return absolute


def identity(value: os.stat_result) -> tuple[int, int, int, int]:
    return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns


def copy_member(
    archive: zipfile.ZipFile, work: Path, member: str, remaining: int
) -> dict[str, int | str | bool]:
    source = work
    for part in PurePosixPath(member).parts:
        source /= part
        if source.is_symlink():
            raise ValueError("source contains a symlink")
    initial = source.stat()
    if not source.is_file():
        raise ValueError("source is not a regular file")
    if not 0 < initial.st_size <= MAX_FILE_BYTES:
        raise ValueError("source is empty or exceeds the per-file byte bound")
    if initial.st_size > remaining:
        raise ValueError("source exceeds the remaining total byte bound")
    value = hashlib.sha256()
    copied = 0
    with source.open("rb") as stream:
        if identity(os.fstat(stream.fileno())) != identity(initial):
            raise ValueError("source changed before capture")
        with archive.open(member, "w", force_zip64=True) as destination:
            while block := stream.read(CHUNK_BYTES):
                copied += len(block)
                if copied > min(MAX_FILE_BYTES, remaining):
                    raise ValueError("source grew beyond the byte bound during capture")
                destination.write(block)
                value.update(block)
        unchanged = identity(os.fstat(stream.fileno())) == identity(initial)
    return {"bytes": copied, "sha256": value.hexdigest(), "source_unchanged": unchanged}


def retain_exchange(work: Path, output: Path, samples: int, revision: str) -> dict[str, object]:
    if type(samples) is not int or samples not in (18, 22):
        raise ValueError("samples must be the existing n18 or n22 family")
    if re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("source revision must be a complete immutable commit")
    work, output = directory(work), directory(output)
    archive_path, manifest_path = output / ARCHIVE, output / MANIFEST
    if any(path.exists() or path.is_symlink() for path in (archive_path, manifest_path)):
        raise ValueError("retention outputs already exist; preserve the earlier attempt")
    retained: dict[str, dict[str, int | str | bool]] = {}
    missing: list[str] = []
    invalid: dict[str, str] = {}
    total = 0
    with archive_path.open("xb") as stream:
        with zipfile.ZipFile(
            stream, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
        ) as archive:
            for member in MEMBERS:
                try:
                    record = copy_member(archive, work, member, MAX_TOTAL_BYTES - total)
                    retained[member] = record
                    if record["source_unchanged"] is not True:
                        invalid[member] = "source changed during capture"
                except FileNotFoundError:
                    missing.append(member)
                except (OSError, ValueError) as error:
                    invalid[member] = (
                        str(error) if isinstance(error, ValueError) else type(error).__name__
                    )
                finally:
                    # A failed stream can leave a partial ZIP entry. It still
                    # consumes the byte budget for every subsequent member.
                    total = sum(entry.file_size for entry in archive.infolist())
            archived_members = archive.namelist()
    # Hash actual decompressed archive bytes, including interrupted entries.
    # Reading each member to EOF also verifies its CRC without loading a matrix.
    with zipfile.ZipFile(archive_path) as archive:
        for entry in archive.infolist():
            archived_digest = hashlib.sha256()
            with archive.open(entry) as stream:
                while block := stream.read(CHUNK_BYTES):
                    archived_digest.update(block)
            actual_hash = archived_digest.hexdigest()
            previous = retained.get(entry.filename)
            if previous is None:
                invalid[entry.filename] = (
                    invalid.get(entry.filename, "interrupted capture") + "; partial member retained"
                )
            elif previous["bytes"] != entry.file_size or previous["sha256"] != actual_hash:
                raise ValueError("archive bytes differ from captured source bytes")
            retained[entry.filename] = {
                "bytes": entry.file_size,
                "sha256": actual_hash,
                "source_unchanged": previous is not None and previous["source_unchanged"] is True,
            }
    complete = len(retained) == len(MEMBERS) and not missing and not invalid
    receipt: dict[str, object] = {
        "schema_version": 1,
        "scope": "Full invented scale exchange byte retention, not numerical acceptance",
        "source_revision": revision,
        "samples": samples,
        "status": "complete" if complete else "incomplete",
        "complete": complete,
        "expected_members": list(MEMBERS),
        "archived_members": archived_members,
        "files": retained,
        "missing_files": missing,
        "invalid_files": invalid,
        "uncompressed_bytes": total,
        "max_file_bytes": MAX_FILE_BYTES,
        "max_total_bytes": MAX_TOTAL_BYTES,
        "archive": {
            "path": ARCHIVE,
            "bytes": archive_path.stat().st_size,
            "sha256": digest(archive_path),
        },
        "compression": "ZIP DEFLATE level 6; streamed with 1 MiB buffers",
        "numerical_acceptance_inferred": False,
        "scientific_admission": False,
        "production_accepted": False,
        "comparison_receipt": "receipt.json is preserved separately and is not rewritten",
    }
    with manifest_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--samples", type=int, choices=(18, 22), required=True)
    parser.add_argument("--source-revision", required=True)
    args = parser.parse_args(argv)
    try:
        receipt = retain_exchange(args.work, args.output, args.samples, args.source_revision)
    except (OSError, ValueError) as error:
        print(f"Synthetic scale retention failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps({key: receipt[key] for key in ("status", "samples", "complete")}))
    return 0 if receipt["complete"] is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
