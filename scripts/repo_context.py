#!/usr/bin/env python3
"""Use the immutable central work-package engine; never change readiness or PRs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import textwrap
import time
from pathlib import Path
from typing import Any, TypedDict, cast
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
MAX_ENGINE_BYTES = 1024 * 1024
# One fast retry, then give a saturated provider time to recover.
ENGINE_BACKOFF_SECONDS = (1, 120)
LOCK_PATH = "conductor/context-engine.json"
MANIFEST_PATH = "conductor/work-packages.json"
DAG_PATH = "conductor/dependencies.json"


class EngineLock(TypedDict):
    schema_version: int
    repository: str
    revision: str
    path: str
    sha256: str
    size_bytes: int


def read_lock(root: Path) -> EngineLock:
    path = root / LOCK_PATH
    if path.resolve() != path.absolute():
        raise ValueError("Context engine lock must be a repository file")
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Invalid immutable context engine lock")
    lock = cast(dict[str, Any], raw)
    if (
        set(lock) != set(EngineLock.__annotations__)
        or type(lock["schema_version"]) is not int
        or lock["schema_version"] != 1
        or lock["repository"] != "edithatogo/repository-standards"
        or lock["path"] != "scripts/work_packages.py"
        or not isinstance(lock["revision"], str)
        or not re.fullmatch(r"[0-9a-f]{40}", lock["revision"])
        or not isinstance(lock["sha256"], str)
        or not re.fullmatch(r"[0-9a-f]{64}", lock["sha256"])
        or type(lock["size_bytes"]) is not int
        or not 0 < lock["size_bytes"] <= MAX_ENGINE_BYTES
    ):
        raise ValueError("Invalid immutable context engine lock")
    return cast(EngineLock, lock)


def verified_bytes(raw: bytes, lock: EngineLock) -> bytes:
    if len(raw) != lock["size_bytes"] or hashlib.sha256(raw).hexdigest() != lock["sha256"]:
        raise ValueError("Context engine bytes differ from the reviewed pin")
    return raw


def cache_path(root: Path, lock: EngineLock) -> Path:
    destination = root / ".tools" / "work-package-engine" / lock["sha256"] / "work_packages.py"
    if destination.resolve() != destination.absolute():
        raise ValueError("Context engine cache must not traverse symbolic links")
    return destination


def install_engine(root: Path) -> Path:
    """Download one reviewed source file, checking its size and digest before use."""
    lock = read_lock(root)
    target = cache_path(root, lock)
    if target.exists():
        with target.open("rb") as stream:
            verified_bytes(stream.read(MAX_ENGINE_BYTES + 1), lock)
        return target
    url = (
        f"https://raw.githubusercontent.com/{lock['repository']}/{lock['revision']}/{lock['path']}"
    )
    retries = 0
    while True:
        try:
            with urlopen(url, timeout=30) as response:
                payload = verified_bytes(response.read(MAX_ENGINE_BYTES + 1), lock)
            break
        except HTTPError as error:
            error.close()
            if error.code != 503 or retries == len(ENGINE_BACKOFF_SECONDS):
                raise
            # Do not retry early on a long or unrecognised provider wait.
            waits = error.headers.get_all("Retry-After", ["0"])
            if len(waits) != 1 or not re.fullmatch(r"[0-5]", waits[0]):
                raise
            delay = max(ENGINE_BACKOFF_SECONDS[retries], int(waits[0]))
            retries += 1
            print(f"Context engine HTTP 503. Retrying in {delay}s.", file=sys.stderr)
            time.sleep(delay)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        temporary = Path(directory) / "work_packages.py"
        temporary.write_bytes(payload)
        temporary.replace(target)
    return target


def engine_path(root: Path, explicit: Path | None = None) -> Path:
    lock = read_lock(root)
    target = explicit if explicit is not None else cache_path(root, lock)
    if target.is_symlink() or not target.is_file():
        raise ValueError("Pinned context engine missing; run scripts/repo_context.py bootstrap")
    with target.open("rb") as stream:
        verified_bytes(stream.read(MAX_ENGINE_BYTES + 1), lock)
    return target.resolve()


def run_engine(
    root: Path,
    command: str,
    package_id: str | None = None,
    *,
    engine: Path | None = None,
    snapshot: Path | None = None,
    changed: list[str] | None = None,
) -> Any:
    path = engine_path(root, engine)
    args = [
        sys.executable,
        "-I",
        "-S",
        str(path),
        "--manifest",
        MANIFEST_PATH,
        "--dag",
        DAG_PATH,
        "--root",
        str(root),
    ]
    if snapshot is not None:
        args.extend(["--snapshot", snapshot.resolve().relative_to(root.resolve()).as_posix()])
    for name in changed or []:
        args.extend(["--changed-path", name])
    args.append(command)
    if package_id is not None:
        args.append(package_id)
    result = subprocess.run(args, capture_output=True, text=True, timeout=30, check=False)
    if result.returncode:
        raise ValueError(f"Work-package {command} failed: {result.stdout.strip()}")
    return json.loads(result.stdout)


def changed_paths(root: Path, base: str) -> list[str]:
    """Observe the candidate without changing Git or remote state."""
    if not re.fullmatch(r"[A-Za-z0-9_./-]{1,200}", base) or base.startswith("-"):
        raise ValueError("Invalid comparison base")
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}"],
        cwd=root,
        text=True,
        stderr=subprocess.PIPE,
        timeout=30,
    ).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Comparison base must resolve to an exact commit")
    names: set[str] = set()
    for command in (
        ["git", "diff", "--no-renames", "--name-only", "-z", revision, "--"],
        ["git", "ls-files", "--others", "--exclude-standard", "-z"],
    ):
        names.update(subprocess.check_output(command, cwd=root, text=True, timeout=30).split("\0"))
    return sorted(names - {""})


def render_tracks(root: Path) -> str:
    with (root / DAG_PATH).open("rb") as stream:
        raw = stream.read(MAX_ENGINE_BYTES + 1)
    if len(raw) > MAX_ENGINE_BYTES:
        raise ValueError("Dependency graph exceeds the context byte limit")
    value: object = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Dependency graph must contain milestones")
    dependencies = cast(dict[str, Any], value)
    milestones: Any = dependencies.get("milestones")
    if not isinstance(milestones, list):
        raise ValueError("Dependency graph must contain milestones")
    rows = cast(list[Any], milestones)
    if len(rows) > 10000:
        raise ValueError("Too many milestones")
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid milestone")
        item = cast(dict[str, Any], row)
        for key in ("id", "status"):
            if not isinstance(item.get(key), str) or not re.fullmatch(
                r"[A-Za-z0-9_.-]+", item[key]
            ):
                raise ValueError("Invalid milestone identifier or status")
        if item["id"] in seen:
            raise ValueError("Duplicate milestone identifier")
        seen.add(item["id"])
        requires: Any = item.get("requires")
        if not isinstance(requires, list) or not all(
            isinstance(dependency, str) and re.fullmatch(r"[A-Za-z0-9_.-]+", dependency)
            for dependency in cast(list[Any], requires)
        ):
            raise ValueError("Invalid milestone prerequisites")
    lines = [
        "# Current Conductor milestones",
        "",
        "Generated from [dependencies.json](dependencies.json). That file remains the sole",
        "mutable readiness record. Package delivery does not change scientific acceptance.",
        "Regenerate with:",
        "",
        "```sh",
        "python scripts/repo_context.py render-tracks > conductor/tracks.md",
        "```",
        "",
        "Read [the active work packages](work-packages.json), [delivery rules](workflow.md)",
        "and [the context index](index.md) for ownership and relevant source evidence.",
        "Earlier narrative and dated receipts remain in the",
        "[historical track snapshot](policy/history/tracks-before-work-packages-20261210.txt).",
    ]
    for item in sorted(rows, key=lambda row: row["id"]):
        lines.extend(["", f"## `{item['id']}`", "", f"Recorded status: {item['status']}.", ""])
        prerequisites = ", ".join(f"`{dependency}`" for dependency in sorted(item["requires"]))
        lines.extend(
            textwrap.wrap(
                f"Prerequisites: {prerequisites or 'none'}.",
                width=80,
                break_long_words=False,
                break_on_hyphens=False,
            )
        )
    return "\n".join(lines) + "\n"


def validate_repository(root: Path, *, engine: Path | None = None) -> None:
    run_engine(root, "validate", engine=engine)
    validate_tracks(root)


def validate_tracks(root: Path) -> None:
    if (root / "conductor/tracks.md").read_text(encoding="utf-8") != render_tracks(root):
        raise ValueError("Generated Conductor tracks are stale; regenerate from dependencies.json")


def load_manifest(root: Path) -> dict[str, Any]:
    """Load monolithic work-packages.json or assemble from its packages_dir."""
    raw = cast(dict[str, Any], json.loads((root / MANIFEST_PATH).read_text(encoding="utf-8")))
    packages_dir = raw.get("packages_dir")
    if not isinstance(packages_dir, str):
        return raw
    base = root.resolve(strict=True)
    directory = root / packages_dir
    if (
        directory.is_symlink()
        or not directory.is_dir()
        or not directory.resolve().is_relative_to(base)
    ):
        raise ValueError("Invalid work-package directory")
    packages: list[Any] = []
    for entry in sorted(directory.iterdir(), key=lambda p: p.name):
        if entry.is_symlink() or not entry.is_file() or entry.suffix != ".json":
            raise ValueError(f"Invalid work-package file: {entry.name}")
        pkg = cast(dict[str, Any], json.loads(entry.read_text(encoding="utf-8")))
        if pkg.get("id") != entry.stem:
            raise ValueError(f"Package filename mismatch: {entry.name}")
        packages.append(pkg)
    return {
        "schema_version": raw["schema_version"],
        "repository": raw["repository"],
        "packages": packages,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--engine", type=Path, help="explicit offline file matching the same pin")
    parser.add_argument(
        "--snapshot", type=Path, help="supplied observations; freshness stays unknown"
    )
    parser.add_argument(
        "command",
        choices=[
            "bootstrap",
            "status",
            "ready",
            "package",
            "validate",
            "conflicts",
            "reconcile",
            "render-tracks",
        ],
    )
    parser.add_argument("package_id", nargs="?")
    parser.add_argument("--changed-from", help="compare candidate paths with this local Git base")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.command == "package" and args.package_id is None:
        parser.error("package requires a package identifier")
    if args.package_id is not None and args.command not in {"package", "conflicts", "reconcile"}:
        parser.error("package identifiers apply to package, conflicts or reconcile")
    if args.changed_from and (args.command != "conflicts" or args.package_id is None):
        parser.error("changed-from requires conflicts and a package identifier")
    try:
        if args.command == "bootstrap":
            print(json.dumps({"engine": str(install_engine(root)), "status": "bytes_verified"}))
        elif args.command == "render-tracks":
            print(render_tracks(root), end="")
        else:
            command = (
                "context"
                if args.command == "package"
                else "validate"
                if args.command == "status"
                else str(args.command)
            )
            result = run_engine(
                root,
                command,
                args.package_id,
                engine=args.engine,
                snapshot=args.snapshot,
                changed=changed_paths(root, args.changed_from) if args.changed_from else None,
            )
            if args.command in {"validate", "status"}:
                validate_tracks(root)
            if args.command == "status":
                result = {
                    "validation": result,
                    "manifest": load_manifest(root),
                    "remote_freshness": "unknown; refresh provider observations before integration",
                    "readiness_authority": DAG_PATH,
                    "writes_performed": False,
                }
            print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Context resolution failed: {error}\n")


if __name__ == "__main__":
    main()
