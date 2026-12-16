#!/usr/bin/env python3
"""Check a curated source tree or GitHub ZIP against its reviewed file manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, cast

MANIFEST = "software-release-manifest.json"
MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
Entry = dict[str, Any]


def safe_name(value: str) -> str:
    """Require a portable, relative, already-normalized POSIX file name."""
    parts = value.split("/")
    if (
        not value
        or any(part in {"", ".", ".."} for part in parts)
        or any(character in value for character in "\\:\x00")
        or any(ord(character) < 32 for character in value)
    ):
        raise ValueError("unsafe archive or manifest path")
    return value


def unique_object(pairs: list[tuple[str, Any]]) -> Entry:
    result: Entry = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def load_manifest(path: Path) -> tuple[Entry, bytes]:
    metadata = path.stat()
    if path.is_symlink() or not stat.S_ISREG(metadata.st_mode) or metadata.st_size > MAX_FILE_BYTES:
        raise ValueError("manifest must be a bounded regular file")
    raw = path.read_bytes()
    parsed: object = json.loads(raw, object_pairs_hook=unique_object)
    if not isinstance(parsed, dict):
        raise ValueError("unexpected manifest schema")
    data = cast(Entry, parsed)
    if set(data) != {"schema_version", "version", "scope", "files"}:
        raise ValueError("unexpected manifest schema")
    if (
        type(data["schema_version"]) is not int
        or data["schema_version"] != 1
        or not re.fullmatch(r"0\.1\.0-alpha\.1", str(data["version"]))
    ):
        raise ValueError("unsupported manifest or release version")
    if not isinstance(data["scope"], str) or not data["scope"]:
        raise ValueError("manifest scope is required")
    raw_files: object = data["files"]
    if not isinstance(raw_files, list) or not 1 <= len(cast(list[object], raw_files)) <= 100:
        raise ValueError("invalid manifest file count")
    names: list[str] = []
    for candidate in cast(list[object], raw_files):
        if not isinstance(candidate, dict):
            raise ValueError("unexpected manifest entry")
        entry = cast(Entry, candidate)
        if set(entry) != {
            "path",
            "mode",
            "bytes",
            "sha256",
            "rights",
        }:
            raise ValueError("unexpected manifest entry")
        if not isinstance(entry["path"], str):
            raise ValueError("manifest path must be a string")
        name = safe_name(entry["path"])
        if (
            not isinstance(entry["mode"], str)
            or entry["mode"] not in {"100644", "100755"}
            or not isinstance(entry["rights"], str)
        ):
            raise ValueError("invalid manifest mode or rights description")
        if not entry["rights"].strip():
            raise ValueError("missing per-file rights description")
        if name == MANIFEST:
            if entry["bytes"] is not None or entry["sha256"] is not None:
                raise ValueError("manifest self-entry must use null byte count and digest")
        elif (
            type(entry["bytes"]) is not int
            or not 0 <= entry["bytes"] <= MAX_FILE_BYTES
            or not isinstance(entry["sha256"], str)
            or re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]) is None
        ):
            raise ValueError("invalid manifest content identity")
        names.append(name)
    if names != sorted(set(names)) or names.count(MANIFEST) != 1:
        raise ValueError("manifest paths must be sorted, unique and include the manifest")
    return data, raw


def read_regular(root: Path, name: str) -> tuple[bytes, str]:
    path = root
    for part in PurePosixPath(safe_name(name)).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"symlink in source path: {name}")
    metadata = path.stat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > MAX_FILE_BYTES:
        raise ValueError(f"source is not a bounded regular file: {name}")
    return path.read_bytes(), "100755" if metadata.st_mode & 0o111 else "100644"


def expected_identity(entry: Entry, manifest_bytes: bytes) -> tuple[int, str]:
    if entry["path"] == MANIFEST:
        return len(manifest_bytes), hashlib.sha256(manifest_bytes).hexdigest()
    return cast(int, entry["bytes"]), cast(str, entry["sha256"])


def check_content(entry: Entry, content: bytes, manifest_bytes: bytes, mode: str) -> None:
    actual = len(content), hashlib.sha256(content).hexdigest()
    if actual != expected_identity(entry, manifest_bytes) or mode != entry["mode"]:
        raise ValueError(f"content or mode mismatch: {entry['path']}")


def check_tree(root: Path, manifest: Entry, manifest_bytes: bytes) -> None:
    for entry in cast(list[Entry], manifest["files"]):
        content, mode = read_regular(root, entry["path"])
        check_content(entry, content, manifest_bytes, mode)


def refresh(root: Path, manifest_path: Path, manifest: Entry) -> None:
    """Refresh only the reviewed list; adding a path requires an explicit edit."""
    for entry in cast(list[Entry], manifest["files"]):
        content, mode = read_regular(root, entry["path"])
        if entry["path"] != MANIFEST:
            entry.update(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
        entry["mode"] = mode
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def check_zip(archive: Path, manifest: Entry, manifest_bytes: bytes) -> dict[str, Any]:
    metadata = archive.stat()
    if (
        archive.is_symlink()
        or not stat.S_ISREG(metadata.st_mode)
        or metadata.st_size > MAX_ARCHIVE_BYTES
    ):
        raise ValueError("archive must be a bounded regular file")
    expected = {entry["path"]: entry for entry in cast(list[Entry], manifest["files"])}
    parents = {str(parent) for name in expected for parent in PurePosixPath(name).parents}
    parents.discard(".")
    seen: set[str] = set()
    seen_files: set[str] = set()
    prefix: str | None = None
    with zipfile.ZipFile(archive) as source:
        if len(source.infolist()) > len(expected) + len(parents) + 1:
            raise ValueError("archive has unexpected or duplicate members")
        for member in source.infolist():
            name = safe_name(member.orig_filename.removesuffix("/"))
            if member.filename != member.orig_filename or name in seen:
                raise ValueError("duplicate or rewritten archive member")
            seen.add(name)
            parts = name.split("/", 1)
            if prefix is None:
                prefix = parts[0]
            if parts[0] != prefix or (len(parts) == 1 and not member.is_dir()):
                raise ValueError("archive must have one enclosing directory")
            relative = parts[1] if len(parts) == 2 else ""
            unix_mode = member.external_attr >> 16
            if member.flag_bits & 1:
                raise ValueError("encrypted archive member")
            expected_type = stat.S_IFDIR if member.is_dir() else stat.S_IFREG
            # Git emits DOS metadata for ordinary files/directories, and Unix
            # metadata when needed (for example an executable or a symlink).
            if unix_mode:
                if stat.S_IFMT(unix_mode) != expected_type:
                    raise ValueError("archive member has a nonregular file type")
            elif member.create_system != 0 or member.external_attr & ~0x20 != (
                0x10 if member.is_dir() else 0
            ):
                raise ValueError("archive member has invalid DOS metadata")
            if member.is_dir():
                if relative not in {"", *parents}:
                    raise ValueError("unexpected archive directory")
                continue
            if relative not in expected:
                raise ValueError(f"unexpected archive file: {relative}")
            entry = expected[relative]
            if member.file_size != expected_identity(entry, manifest_bytes)[0]:
                raise ValueError(f"archive member size mismatch: {relative}")
            content = source.read(member)
            mode = "100755" if unix_mode & 0o111 else "100644"
            check_content(entry, content, manifest_bytes, mode)
            seen_files.add(relative)
    if seen_files != set(expected):
        raise ValueError("archive is missing manifest files")
    return {
        "schema_version": 1,
        "status": "verified",
        "version": manifest["version"],
        "scope": manifest["scope"],
        "file_count": len(seen_files),
        "manifest_bytes": len(manifest_bytes),
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "archive_bytes": archive.stat().st_size,
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "source_commit_verified": False,
        "rights_or_scientific_admission_verified": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check-tree", "refresh", "check-zip"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--manifest", type=Path, default=Path(MANIFEST))
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args(argv)
    manifest_path = args.manifest if args.manifest.is_absolute() else args.root / args.manifest
    try:
        manifest, raw = load_manifest(manifest_path)
        if args.command == "check-zip":
            if args.archive is None:
                raise ValueError("check-zip requires --archive")
            print(json.dumps(check_zip(args.archive, manifest, raw), indent=2))
        elif args.command == "refresh":
            refresh(args.root, manifest_path, manifest)
        else:
            check_tree(args.root, manifest, raw)
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        print(f"software release check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
