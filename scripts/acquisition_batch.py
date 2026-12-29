#!/usr/bin/env python3
"""Execute a reviewed public byte-check batch; never publish or admit scientific data."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPException, IncompleteRead
from pathlib import Path, PurePosixPath
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
Record = dict[str, Any]
CHUNK = 1024 * 1024
GEO_RECEIPT = "research/qualification/bronze-methylation-receiving-2026-12-08.json"
GEO_RECEIPT_SHA256 = "a6d69aa2996285a3c932fccecd27737fed1b456b48b27ac6c6218ad63888063e"
PMC_SUPPLEMENTS = {
    "PMC9610966": ("toxins-14-00657-s001.zip", 2_251_885),
    "PMC8473211": ("toxins-13-00654-s001.zip", 1_985_647),
    "PMC9503785": ("toxins-14-00613-s001.zip", 1_338_636),
}


EXACT_TRANSFER_CODES = frozenset(
    {"response_route", "response_status", "content_length_invalid", "byte_budget", "time_budget"}
)


class ExactTransferError(ValueError):
    """Expose a fixed transport category without provider strings."""

    def __init__(self, code: str) -> None:
        if code not in EXACT_TRANSFER_CODES:
            raise ValueError("invalid exact transfer category")
        super().__init__(code)
        self.error_code = code


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def record(path: Path, *, expected_digest: str | None = None) -> Record:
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

    raw = path.read_bytes()
    if expected_digest is not None and digest(raw) != expected_digest:
        raise ValueError("reviewed receipt changed")
    value: object = json.loads(raw, object_pairs_hook=unique)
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
            **({"receiving_sha256": GEO_RECEIPT_SHA256} if self.adapter == "geo-series" else {}),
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
        # Bind the reviewed listing to the independently retained byte observations.
        receipt = record(local_path(root, GEO_RECEIPT), expected_digest=GEO_RECEIPT_SHA256)
        pins = {(row["accession"], row["file"], row["source_url"]): row for row in receipt["files"]}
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
                url = f"https://ftp.ncbi.nlm.nih.gov/geo/series/{code[:-3]}nnn/{code}/suppl/{name}"
                pin = pins.pop((code, name, url), None)
                if pin is None:
                    raise ValueError("GEO source absent or repeated in reviewed listing")
                size = integer(pin["size_bytes"], limits["max_object_bytes"])
                sources.append(Source(code, name, url, size, sha256(pin["sha256"])))
        if pins:
            raise ValueError("GEO listing omits received files")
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
    elif adapter == "pmc-supplements":
        objects = ledger.get("objects")
        if not isinstance(objects, list):
            raise ValueError("supplement selection differs from reviewed scope")
        entries = cast(list[object], objects)
        if len(entries) != len(PMC_SUPPLEMENTS):
            raise ValueError("supplement selection differs from reviewed scope")
        seen: set[str] = set()
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError("invalid supplement record")
            obj = cast(Record, entry)
            code = obj.get("pmcid")
            if not isinstance(code, str) or code not in PMC_SUPPLEMENTS or code in seen:
                raise ValueError("unsupported or duplicate supplement")
            seen.add(code)
            name, listed_bytes = PMC_SUPPLEMENTS[code]
            url = f"https://www.ebi.ac.uk/biostudies/files/S-E{code}/{name}"
            if (
                obj.get("name") != name
                or obj.get("source_url") != url
                or integer(obj.get("size_bytes"), limits["max_object_bytes"]) != listed_bytes
                or "sha256" not in obj
                or obj["sha256"] is not None
                or obj.get("payload_received") is not False
            ):
                raise ValueError("initial supplement identity differs")
            sources.append(Source(code, name, url, listed_bytes))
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


class BioStudiesRedirect(urllib.request.HTTPRedirectHandler):
    """Permit one provider-supplied redirect to this study's exact attachment."""

    def __init__(self, source: Source):
        self.source = source

    def allows(self, url: str) -> bool:
        return (
            re.fullmatch(
                r"https://ftp\.ebi\.ac\.uk/pub/databases/biostudies/S-EPMC/[0-9]{3}/"
                + re.escape(f"S-E{self.source.accession}/Files/{self.source.name}"),
                url,
            )
            is not None
        )

    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> urllib.request.Request | None:
        if req.full_url == self.source.url and self.allows(newurl):
            return super().redirect_request(req, fp, code, msg, headers, newurl)
        return None


LISTED_PRIDE_RESTARTS: dict[str, tuple[str, str, int]] = {
    "pxd021561-object-recovery": (
        "PXD021561",
        "https://ftp.pride.ebi.ac.uk/pride/data/archive/2021/01/PXD021561/",
        530_636_432,
    ),
    "pxd056368-listed-object-qualification": (
        "PXD056368",
        "https://ftp.pride.ebi.ac.uk/pride/data/archive/2026/06/PXD056368/",
        654_167_191,
    ),
    "pxd066016-listed-object-qualification": (
        "PXD066016",
        "https://ftp.pride.ebi.ac.uk/pride/data/archive/2026/08/PXD066016/",
        1_288_292_561,
    ),
    "pxd073641-listed-object-qualification": (
        "PXD073641",
        "https://ftp.pride.ebi.ac.uk/pride/data/archive/2026/04/PXD073641/",
        1_298_700_042,
    ),
}


def download(
    source: Source,
    target: Path,
    batch: Batch,
    *,
    observations: list[Record] | None = None,
    exact_size_restart: bool = False,
    trace_transfer: bool = False,
) -> str:
    """Bound URL, bytes, elapsed time and retries; do not emit source contents."""
    fixed_subset = LISTED_PRIDE_RESTARTS.get(batch.batch_id)
    if type(exact_size_restart) is not bool or (
        exact_size_restart
        and (
            (
                batch.batch_id
                not in ("pxd016503-object-recovery", "pxd021060-object-qualification")
                and fixed_subset is None
            )
            or batch.adapter != "fixed-pride-object"
            or type(source.expected_bytes) is not int
            or source.expected_bytes <= 0
            or source.expected_bytes > batch.limits["max_object_bytes"]
            or batch.limits["retries"] != 1
            or (
                batch.batch_id == "pxd021060-object-qualification"
                and (
                    source.accession != "PXD021060"
                    or not source.url.startswith(
                        "https://ftp.pride.ebi.ac.uk/pride/data/archive/2021/02/PXD021060/"
                    )
                    or batch.limits["max_object_bytes"] != 1_529_183_264
                    or type(batch.limits["timeout_seconds"]) is not int
                    or not 0 < batch.limits["timeout_seconds"] <= 900
                )
            )
            or (
                fixed_subset is not None
                and (
                    source.accession != fixed_subset[0]
                    or not source.url.startswith(fixed_subset[1])
                    or batch.limits["max_object_bytes"] != fixed_subset[2]
                    or type(batch.limits["timeout_seconds"]) is not int
                    or not 0 < batch.limits["timeout_seconds"] <= 900
                    or (
                        batch.batch_id == "pxd021561-object-recovery"
                        and batch.limits["timeout_seconds"] > 420
                    )
                )
            )
        )
    ):
        raise ValueError("exact restart requires the fixed bounded object")
    maximum = source.expected_bytes or batch.limits["max_object_bytes"]
    deadline = time.monotonic() + batch.limits["timeout_seconds"]
    handler = BioStudiesRedirect(source) if batch.adapter == "pmc-supplements" else NoRedirect()
    opener = urllib.request.build_opener(handler)
    study = (
        batch.batch_id == "public-study-check"
        and batch.adapter == "fixed-version"
        and source.expected_bytes is not None
        and source.expected_sha256 is not None
    )
    resumable = study or (batch.adapter == "geo-series" and source.expected_sha256 is not None)
    offset = 0
    for attempt in range(batch.limits["retries"] + 1):
        if trace_transfer and time.monotonic() >= deadline:
            # A delayed backoff must not start or count a new request.
            raise ExactTransferError("time_budget")
        observation: Record = {"number": attempt + 1, "received_bytes": 0}
        if trace_transfer:
            observation.update(requested_offset=offset, write_offset=None)
        attempt_started = time.monotonic() if exact_size_restart else 0.0
        if exact_size_restart:
            observation.update(
                response_status=None,
                response_content_length=None,
                elapsed_milliseconds=0,
                outcome="started",
            )
        if observations is not None:
            observations.append(observation)
        request: str | urllib.request.Request = source.url
        if offset:
            request = urllib.request.Request(source.url, headers={"Range": f"bytes={offset}-"})
        else:
            target.unlink(missing_ok=True)
        try:
            with opener.open(
                request, timeout=min(120, batch.limits["timeout_seconds"])
            ) as response:
                effective_url = response.geturl()
                if exact_size_restart:
                    status = response.getcode()
                    if type(status) is not int or not 100 <= status <= 599:
                        raise ExactTransferError("response_status")
                    observation["response_status"] = status
                    length = response.getheader("Content-Length")
                    if length is not None:
                        length = length.strip()
                        if not length.isascii() or not length.isdecimal() or len(length) > 20:
                            raise ExactTransferError("content_length_invalid")
                        observation["response_content_length"] = int(length)
                if effective_url != source.url and not (
                    isinstance(handler, BioStudiesRedirect) and handler.allows(effective_url)
                ):
                    if exact_size_restart:
                        raise ExactTransferError("response_route")
                    raise ValueError("source response differs")
                if response.getcode() == 200:
                    # A server may ignore Range and send a complete replacement.
                    if offset:
                        target.unlink()
                    offset = 0
                elif (
                    not offset
                    or response.getcode() != 206
                    or response.getheader("Content-Range")
                    != f"bytes {offset}-{maximum - 1}/{maximum}"
                ):
                    if exact_size_restart:
                        raise ExactTransferError("response_status")
                    raise ValueError("source response differs")
                if exact_size_restart and observation["response_content_length"] not in (
                    None,
                    maximum,
                ):
                    observation["outcome"] = "declared_length_mismatch"
                    raise IncompleteRead(b"", maximum)
                size = offset
                if trace_transfer:
                    observation["write_offset"] = offset
                with target.open("ab" if offset else "xb") as output:
                    while chunk := response.read(
                        min(CHUNK, maximum - size + 1) if exact_size_restart else CHUNK
                    ):
                        observation["received_bytes"] += len(chunk)
                        size += len(chunk)
                        if size > maximum or time.monotonic() > deadline:
                            if exact_size_restart or trace_transfer:
                                raise ExactTransferError(
                                    "byte_budget" if size > maximum else "time_budget"
                                )
                            raise ValueError("transfer exceeds byte or time budget")
                        output.write(chunk)
                if exact_size_restart and size != maximum:
                    raise IncompleteRead(b"", maximum - size)
                if resumable and size < maximum and attempt < batch.limits["retries"]:
                    raise IncompleteRead(b"", maximum - size)
            if trace_transfer and time.monotonic() >= deadline:
                # EOF and response close can block after the last nonempty chunk.
                raise ExactTransferError("time_budget")
            if exact_size_restart:
                observation["outcome"] = "complete"
            return effective_url
        except ExactTransferError as exc:
            observation["outcome"] = exc.error_code
            raise
        except (OSError, IncompleteRead) as exc:
            if exact_size_restart:
                if observation["outcome"] == "started":
                    observation["outcome"] = (
                        "short_response"
                        if isinstance(exc, IncompleteRead)
                        else "socket_timeout"
                        if isinstance(exc, TimeoutError)
                        else "http_error"
                        if isinstance(exc, urllib.error.HTTPError)
                        else "transport_error"
                    )
                if isinstance(exc, urllib.error.HTTPError):
                    observation["response_status"] = exc.code
            if isinstance(exc, urllib.error.HTTPError):
                exc.close()
            if trace_transfer and time.monotonic() >= deadline:
                observation["outcome"] = "time_budget"
                raise ExactTransferError("time_budget") from None
            if (
                attempt == batch.limits["retries"]
                or (not trace_transfer and time.monotonic() >= deadline)
                or (isinstance(exc, IncompleteRead) and not (resumable or exact_size_restart))
            ):
                raise
            if (study or exact_size_restart) and isinstance(exc, urllib.error.HTTPError):
                if exc.code not in (408, 429, 500, 502, 503, 504):
                    raise
                # Leave explicit long or date-based provider holds to a later run.
                wait = exc.headers.get("Retry-After")
                if wait is not None and (
                    len(wait) > 5 or not wait.isascii() or not wait.isdecimal()
                ):
                    raise
                delay = max(min(2**attempt, 30), int(wait or 0))
                if time.monotonic() + delay >= deadline:
                    raise
                time.sleep(delay)
            if resumable and target.exists():
                # Only this invocation's prefix is eligible. inspect() rehashes the entire file.
                offset = target.stat().st_size
                if offset >= maximum:
                    raise
        finally:
            if exact_size_restart:
                observation["elapsed_milliseconds"] = max(
                    0, int((time.monotonic() - attempt_started) * 1000)
                )
                if observation["outcome"] == "started":
                    observation["outcome"] = "interrupted"
    raise ValueError("retry budget did not permit acquisition")


def inspect(source: Source, path: Path, batch: Batch, observation: Record | None = None) -> Record:
    size = path.stat().st_size
    with path.open("rb") as raw:
        observed = hashlib.file_digest(raw, "sha256").hexdigest()
    result: Record = {} if observation is None else observation
    result.update(observed_bytes=size, observed_sha256=observed)
    if not 0 < size <= batch.limits["max_object_bytes"]:
        raise ValueError("empty or oversized object")
    if (source.expected_bytes is not None and size != source.expected_bytes) or (
        source.expected_sha256 is not None and observed != source.expected_sha256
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
    elif path.suffix == ".zip":
        expanded = 0
        files = 0
        seen: set[str] = set()
        deadline = time.monotonic() + batch.limits["timeout_seconds"]
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            if not 0 < len(members) <= batch.limits["max_members"]:
                raise ValueError("empty ZIP or member budget exceeded")
            if sum(member.file_size for member in members) > batch.limits["max_uncompressed_bytes"]:
                raise ValueError("ZIP exceeds expanded byte budget")
            for member in members:
                raw_name = member.orig_filename
                name = PurePosixPath(raw_name)
                mode = stat.S_IFMT(member.external_attr >> 16)
                if (
                    not raw_name
                    or not name.parts
                    or any(ord(c) < 32 for c in raw_name)
                    or "\\" in raw_name
                    or ":" in raw_name
                    or name.is_absolute()
                    or ".." in name.parts
                    or str(name) != raw_name.rstrip("/")
                    or str(name) in seen
                    or member.flag_bits & 1
                    or mode not in (0, stat.S_IFDIR if member.is_dir() else stat.S_IFREG)
                    or member.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    or member.is_dir()
                    and member.file_size != 0
                ):
                    raise ValueError("unsafe, duplicate or unsupported ZIP member")
                seen.add(str(name))
                with archive.open(member) as stream:
                    while chunk := stream.read(CHUNK):
                        expanded += len(chunk)
                        if (
                            expanded > batch.limits["max_uncompressed_bytes"]
                            or time.monotonic() > deadline
                        ):
                            raise ValueError("ZIP exceeds expanded byte or time budget")
                files += int(not member.is_dir())
        if not files:
            raise ValueError("ZIP contains no files")
        result["format_check"] = {
            "kind": "complete_zip_crc",
            "files": files,
            "members": len(seen),
            "uncompressed_bytes": expanded,
            "rows_inspected": False,
            "member_names_retained": False,
            "member_notices_reviewed": False,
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
    fetch: Callable[[Source, Path, Batch], str | None] = download,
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
    if batch.adapter == "pmc-supplements":
        receipt["payload_hashes_predeclared"] = False
        receipt["source_specific_rights_and_notice_review"] = "separate_pending_review"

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
                    effective_url = fetch(source, target, batch)
                    if effective_url is not None:
                        item["effective_url"] = effective_url
                    inspect(source, target, batch, item)
                    item["status"] = "download_verified"
                except (
                    OSError,
                    ValueError,
                    EOFError,
                    HTTPException,
                    tarfile.TarError,
                    zipfile.BadZipFile,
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
