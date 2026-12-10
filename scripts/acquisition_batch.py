#!/usr/bin/env python3
"""Execute a reviewed GEO byte-check batch; never publish or admit scientific data."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import tarfile
import tempfile
import time
import urllib.request
import zlib
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path, PurePosixPath
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
Record = dict[str, Any]
CHUNK = 1024 * 1024


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def record(path: Path) -> Record:
    """Read bounded, ordinary JSON without silently accepting duplicate keys."""
    if path.resolve() != path.absolute() or not path.is_file() or path.stat().st_size > 2 * CHUNK:
        raise ValueError("record must be a bounded regular file")

    def unique(pairs: list[tuple[str, Any]]) -> Record:
        value: Record = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("duplicate record key")
            value[key] = item
        return value

    value: object = json.loads(path.read_bytes(), object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise ValueError("record must be an object")
    return cast(Record, value)


def local_path(root: Path, value: object) -> Path:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_./-]+", value):
        raise ValueError("invalid repository path")
    relative = PurePosixPath(value)
    path = root / value
    if relative.is_absolute() or ".." in relative.parts or path.resolve() != path.absolute():
        raise ValueError("repository path escapes or traverses a symlink")
    return path


def integer(value: object, maximum: int) -> int:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError("invalid bounded integer")
    return value


def sha256(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("invalid SHA-256")
    return value


@dataclass(frozen=True)
class Source:
    accession: str
    name: str
    url: str
    expected_bytes: int | None = None
    expected_sha256: str | None = None
    occurrences: tuple[str, ...] = ()


@dataclass(frozen=True)
class Batch:
    batch_id: str
    adapter: str
    ledger: str
    batch_sha256: str
    ledger_sha256: str
    sources: tuple[Source, ...]
    limits: dict[str, int]

    def identity(self, source_revision: str) -> Record:
        if not re.fullmatch(r"[0-9a-f]{40}", source_revision):
            raise ValueError("an exact source revision is required")
        return {
            "batch_id": self.batch_id,
            "batch_sha256": self.batch_sha256,
            "ledger": self.ledger,
            "ledger_sha256": self.ledger_sha256,
            "code_sha256": digest(Path(__file__).read_bytes()),
            "source_revision": source_revision,
            "selection": [s.name for s in self.sources],
        }


def load_batch(
    root: Path, filename: str, accession: str = "", selected: tuple[str, ...] = ()
) -> Batch:
    """Resolve sources from the existing pinned ledger, not a second source registry."""
    path = local_path(root, filename)
    value = record(path)
    if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
        raise ValueError("unsupported batch schema")
    if value.get("publication") is not False or value.get("scientific_admission") is not False:
        raise ValueError("byte qualification cannot authorise publication or analysis")
    batch_id = value.get("batch_id")
    if not isinstance(batch_id, str) or not re.fullmatch(r"[a-z0-9-]{1,80}", batch_id):
        raise ValueError("invalid batch identity")
    ledger_path = local_path(root, value.get("ledger"))
    ledger_hash = sha256(value.get("ledger_sha256"))
    ledger = record(ledger_path)
    if digest(ledger_path.read_bytes()) != ledger_hash:
        raise ValueError("reviewed source ledger changed")
    bounds = {
        "max_object_bytes": 6_500_000_000,
        "min_free_bytes": 7_000_000_000,
        "max_uncompressed_bytes": 65_000_000_000,
        "max_members": 1_000_000,
        "timeout_seconds": 1200,
        "retries": 1,
    }
    raw_limits = value.get("limits")
    if not isinstance(raw_limits, dict) or raw_limits.keys() != bounds.keys():
        raise ValueError("incomplete or unexpected resource limits")
    limits = {k: integer(cast(Record, raw_limits)[k], v) for k, v in bounds.items()}
    if any(limits[k] == 0 for k in bounds if k != "retries") or (
        limits["min_free_bytes"] < limits["max_object_bytes"] + 500_000_000
    ):
        raise ValueError("invalid execution budget")
    adapter = value.get("adapter")
    sources: list[Source] = []
    if adapter == "geo-series":
        candidates = cast(list[Record], ledger["source_candidates"])
        if len(candidates) != 20 or len({c["accession"] for c in candidates}) != 20:
            raise ValueError("series inventory differs from reviewed scope")
        for candidate in candidates:
            code = candidate["accession"]
            names = candidate["objects"]
            if (
                not isinstance(code, str)
                or not re.fullmatch(r"GSE\d{4,}", code)
                or not isinstance(names, list)
                or not 1 <= len(cast(list[object], names)) <= 5
                or candidate.get("publication") is not False
                or candidate.get("scientific_admission") is not False
            ):
                raise ValueError("invalid series scope")
            for name in cast(list[object], names):
                if not isinstance(name, str) or not re.fullmatch(
                    rf"{code}_[A-Za-z0-9._+-]+\.(tar|gz)", name
                ):
                    raise ValueError("invalid listed source filename")
                sources.append(
                    Source(
                        code,
                        name,
                        f"https://ftp.ncbi.nlm.nih.gov/geo/series/{code[:-3]}nnn/{code}/suppl/{name}",
                    )
                )
    elif adapter == "geo-platform":
        objects = cast(list[Record], ledger["objects"])
        if len(objects) != 6 or sum(len(o["occurrences"]) for o in objects) != 45:
            raise ValueError("platform inventory differs from received ledger")
        for obj in objects:
            code, name = obj["platform"], obj["name"]
            if (
                code not in ("GPL13534", "GPL21145", "GPL8490")
                or not isinstance(name, str)
                or not re.fullmatch(rf"{code}_[A-Za-z0-9._-]+\.gz", name)
                or digest(name.encode()) != sha256(obj["name_sha256"])
            ):
                raise ValueError("unsupported platform reference")
            url = f"https://ftp.ncbi.nlm.nih.gov/geo/platforms/{code[:-3]}nnn/{code}/suppl/{name}"
            if obj["download_url"] != url:
                raise ValueError("unexpected source locator")
            size = integer(obj["bytes"], limits["max_object_bytes"])
            if size == 0:
                raise ValueError("empty reference")
            sources.append(
                Source(code, name, url, size, sha256(obj["sha256"]), tuple(obj["occurrences"]))
            )
    else:
        raise ValueError("unsupported source adapter")
    if len({s.name for s in sources}) != len(sources):
        raise ValueError("duplicate source")
    sources = [
        s
        for s in sources
        if (not accession or s.accession == accession) and (not selected or s.name in selected)
    ]
    if not sources or (
        selected
        and (len(set(selected)) != len(selected) or set(selected) != {s.name for s in sources})
    ):
        raise ValueError("selection is outside the reviewed batch")
    return Batch(
        batch_id,
        adapter,
        value["ledger"],
        digest(path.read_bytes()),
        ledger_hash,
        tuple(sorted(sources, key=lambda s: s.name)),
        limits,
    )


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        """Reject before any request to a redirect destination is made."""
        return None


def download(source: Source, target: Path, batch: Batch) -> None:
    """Bound URL, bytes, elapsed time and retries; do not emit source contents."""
    maximum = source.expected_bytes or batch.limits["max_object_bytes"]
    deadline = time.monotonic() + batch.limits["timeout_seconds"]
    opener = urllib.request.build_opener(NoRedirect())
    for attempt in range(batch.limits["retries"] + 1):
        target.unlink(missing_ok=True)
        try:
            with (
                opener.open(
                    source.url, timeout=min(120, batch.limits["timeout_seconds"])
                ) as response,
                target.open("xb") as output,
            ):
                if response.geturl() != source.url or response.getcode() != 200:
                    raise ValueError("source response differs")
                size = 0
                while chunk := response.read(CHUNK):
                    size += len(chunk)
                    if size > maximum or time.monotonic() > deadline:
                        raise ValueError("transfer exceeds byte or time budget")
                    output.write(chunk)
            return
        except OSError:
            if attempt == batch.limits["retries"] or time.monotonic() >= deadline:
                raise


def inspect(source: Source, path: Path, batch: Batch, observation: Record | None = None) -> Record:
    size = path.stat().st_size
    with path.open("rb") as raw:
        observed = hashlib.file_digest(raw, "sha256").hexdigest()
    result: Record = {} if observation is None else observation
    result.update(observed_bytes=size, observed_sha256=observed)
    if not 0 < size <= batch.limits["max_object_bytes"]:
        raise ValueError("empty or oversized object")
    if source.expected_bytes is not None and (
        size != source.expected_bytes or observed != source.expected_sha256
    ):
        raise ValueError("pinned byte identity differs")
    if path.suffix == ".tar":
        counts: Counter[str] = Counter()
        seen: set[str] = set()
        with tarfile.open(path, "r:") as archive:
            for member in archive:
                name = PurePosixPath(member.name)
                if (
                    name.is_absolute()
                    or ".." in name.parts
                    or str(name) in seen
                    or not (member.isdir() or member.isfile())
                ):
                    raise ValueError("unsafe or duplicate TAR member")
                seen.add(str(name))
                if len(seen) > batch.limits["max_members"]:
                    raise ValueError("archive exceeds member budget")
                if member.isfile():
                    if member.offset_data + member.size > size:
                        raise ValueError("truncated TAR member")
                    counts["files"] += 1
                    counts["idat"] += int(name.name.lower().endswith((".idat", ".idat.gz")))
                    counts["coverage"] += int(name.name.lower().endswith((".cov", ".cov.gz")))
        if not counts["files"]:
            raise ValueError("empty TAR")
        result["format_check"] = {
            "kind": "tar_headers_and_member_bounds_only",
            "counts": dict(counts),
            "nested_gzip_crc_checked": False,
        }
    else:
        expanded = 0
        with gzip.open(path, "rb") as stream:
            while chunk := stream.read(CHUNK):
                expanded += len(chunk)
                if expanded > batch.limits["max_uncompressed_bytes"]:
                    raise ValueError("gzip exceeds expanded byte budget")
        result["format_check"] = {"kind": "complete_gzip_crc", "rows_inspected": False}
    return result


def output_directory(root: Path, output: Path) -> Path:
    output = output.absolute()
    if output.resolve() != output or (
        output.is_relative_to(root) and not output.is_relative_to(root / "artifacts")
    ):
        raise ValueError("receipts must be outside source files and symlinks")
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    return output


def run_batch(
    batch: Batch,
    output: Path,
    source_revision: str,
    run_id: str,
    *,
    root: Path = ROOT,
    work_dir: Path | None = None,
    resume: Path | None = None,
    fetch: Callable[[Source, Path, Batch], None] = download,
    available_bytes: Callable[[Path], int] = lambda path: shutil.disk_usage(path).free,
) -> Path:
    """Keep attempt history; resumption rechecks bytes rather than trusting past status."""
    identity = batch.identity(source_revision)
    prior: str | None = None
    if resume is not None:
        previous = record(resume)
        if previous.get("identity") != identity:
            raise ValueError("resume identity differs from exact selected candidate")
        prior = digest(resume.read_bytes())
    output = output_directory(root.resolve(), output)
    number = 1 + max(
        (
            int(p.stem.split("-")[1])
            for p in output.glob("attempt-*.json")
            if re.fullmatch(r"attempt-\d+", p.stem)
        ),
        default=0,
    )
    path = output / f"attempt-{number:04d}.json"
    path.touch(mode=0o600, exist_ok=False)
    receipt: Record = {
        "schema_version": 1,
        "scope": "public_source_byte_qualification_only",
        "identity": identity,
        "run_id": run_id,
        "python": platform.python_version(),
        "started_at_utc": datetime.now(UTC).isoformat(),
        "status": "not_completed",
        "resumed_from_sha256": prior,
        "previous_success_reused_without_bytes": False,
        "raw_retained": False,
        "publication": False,
        "scientific_admission": False,
        "objects": [],
    }

    def save() -> None:
        path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")

    save()
    temporary_path: Path | None = None
    try:
        with tempfile.TemporaryDirectory(prefix="acquisition-", dir=work_dir) as temporary:
            work = Path(temporary)
            temporary_path = work
            for source in batch.sources:
                item: Record = {
                    "name": source.name,
                    "accession": source.accession,
                    "source_url": source.url,
                    "expected_bytes": source.expected_bytes,
                    "expected_sha256": source.expected_sha256,
                    "occurrences": list(source.occurrences),
                    "status": "not_completed",
                }
                receipt["objects"].append(item)
                target = work / source.name
                try:
                    if available_bytes(work) < batch.limits["min_free_bytes"]:
                        item["status"] = "held_disk_budget"
                        continue
                    fetch(source, target, batch)
                    inspect(source, target, batch, item)
                    item["status"] = "download_verified"
                except (
                    OSError,
                    ValueError,
                    EOFError,
                    HTTPException,
                    tarfile.TarError,
                    zlib.error,
                ) as exc:
                    item["status"] = "verification_failed"
                    item["failure_type"] = type(exc).__name__
                finally:
                    target.unlink(missing_ok=True)
                    save()
        receipt["verified_objects"] = sum(
            item["status"] == "download_verified" for item in receipt["objects"]
        )
        receipt["status"] = (
            "all_verified" if receipt["verified_objects"] == len(batch.sources) else "incomplete"
        )
    finally:
        receipt["raw_retained"] = temporary_path is not None and temporary_path.exists()
        receipt["completed_at_utc"] = datetime.now(UTC).isoformat()
        save()
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "run"))
    parser.add_argument("--batch", required=True)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--accession", default="")
    parser.add_argument("--object", action="append", default=[], dest="selected")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--work-dir", type=Path)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--source-revision", default=os.environ.get("GITHUB_SHA", ""))
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", "local"))
    args = parser.parse_args(argv)
    batch = load_batch(args.root.resolve(), args.batch, args.accession, tuple(args.selected))
    if args.command == "plan":
        print(
            json.dumps(
                {
                    "batch_id": batch.batch_id,
                    "batch_sha256": batch.batch_sha256,
                    "ledger_sha256": batch.ledger_sha256,
                    "objects": [s.name for s in batch.sources],
                    "limits": batch.limits,
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if args.output is None:
        parser.error("run requires --output")
    receipt = run_batch(
        batch,
        args.output,
        args.source_revision,
        args.run_id,
        root=args.root,
        work_dir=args.work_dir,
        resume=args.resume,
    )
    print(receipt)
    return 0 if record(receipt)["status"] == "all_verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
