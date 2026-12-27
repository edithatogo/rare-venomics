#!/usr/bin/env python3
"""Inspect the three pinned public supplement ZIPs; retain metadata and notice excerpts only."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import zipfile
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, cast

import acquisition_batch as acquisition

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = "research/qualification/bronze-backup-reconciliation-2026-12-19"
LEDGER_PATH = DIRECTORY + "/pmc-supplement-member-ledger.json"
RECEIVING_PATH = DIRECTORY + "/pmc-supplement-byte-receiving.json"
BATCH_PATH = "research/acquisition-batches/pmc-supplements.json"
INITIAL_LEDGER_PATH = "research/qualification/pmc-supplement-intake-2026-12-19/source-review.json"
WORKFLOW_PATH = ".github/workflows/reusable-discovery-intake.yml"
REPOSITORY = "edithatogo/rare-venomics"
REPOSITORY_ID = "1467227964"
INSPECTION_ID = "pmc-supplement-exact-member-inspection-2026-12-19"
# The acquisition receipt retains its original helper digest. The current runtime
# adds pinned-study resume and optional numeric transfer observations. Keep them separate.
CURRENT_ACQUISITION_SHA256 = "b8aefe89b6e818ef35f3740504b67c9fa5ad30bf2e5d30eebf0b0ef4747f2624"
BINDINGS = {
    "byte_receiving": (
        RECEIVING_PATH,
        "7a43c0629aa55b63dd5a39e956d288e897d75ef92b3efbb5ac27250f8f5e2d7e",
    ),
    "initial_batch": (
        BATCH_PATH,
        "87165506bac8ac80b92e45ac11011725b03ef9e8af0c6e82c757a3577de791bb",
    ),
    "initial_ledger": (
        INITIAL_LEDGER_PATH,
        "a7d7da5074093aac084296fdd105696944107ee3153ac4989e4561886785eb5b",
    ),
    "acquisition_helper": (
        "scripts/acquisition_batch.py",
        "1d14841db968aedf71e8cd0b86d3f293446ccd2521717895a43c721c3444958b",
    ),
}
PINS = {
    "PMC8473211": (
        "toxins-13-00654-s001.zip",
        1985647,
        "488d46fa3559ff650d0f2347df4738e0aca8f43be578b7692da760638b477bae",
        10,
        10,
        2021318,
    ),
    "PMC9503785": (
        "toxins-14-00613-s001.zip",
        1338636,
        "bb5aad8b80091cbe430483c84bc38ddf62440ba5a29ab84d25cf75dc6b5384e6",
        5,
        5,
        1388890,
    ),
    "PMC9610966": (
        "toxins-14-00657-s001.zip",
        2251885,
        "1fec220f29f9ff0d0031f51a2fd81640a47515a06a8a544347099f92855faa04",
        4,
        4,
        2298541,
    ),
}
LIMITS = {
    "max_member_bytes": 16777216,
    "max_member_name_bytes": 512,
    "max_notice_bytes": 16384,
    "max_notice_candidates": 16,
    "max_total_notice_bytes": 65536,
    "max_notice_excerpts": 16,
    "max_notice_line_chars": 512,
    "max_report_bytes": 524288,
}
NOTICE_TOKENS = {
    "readme",
    "license",
    "licence",
    "copying",
    "copyright",
    "notice",
    "attribution",
    "terms",
}
NOTICE_WORDS = re.compile(
    r"copyright|\u00a9|licen[cs]e|creative commons|cc.by|attribution|rights reserved"
    r"|redistribut|permission|re.use|^\s*(?:authors?|contributors?|source)\s*:",
    re.IGNORECASE,
)
CODE = [
    LEDGER_PATH,
    RECEIVING_PATH,
    BATCH_PATH,
    INITIAL_LEDGER_PATH,
    WORKFLOW_PATH,
    "scripts/pmc_supplement_members.py",
    "scripts/acquisition_batch.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
]
Record = dict[str, Any]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def load_ledger(root: Path) -> tuple[acquisition.Batch, Record]:
    ledger = acquisition.record(acquisition.local_path(root, LEDGER_PATH))
    require(
        type(ledger.get("schema_version")) is int
        and ledger["schema_version"] == 1
        and ledger.get("inspection_id") == INSPECTION_ID
        and ledger.get("member_limits") == LIMITS
        and all(type(value) is int for value in ledger["member_limits"].values())
        and all(
            ledger.get(key) is False
            for key in (
                "publication",
                "raw_retention",
                "scientific_admission",
                "production_accepted",
            )
        )
        and ledger.get("consumer_stages") == [],
        "member ledger scope or limits differ",
    )
    for key, (path, expected) in BINDINGS.items():
        binding = ledger.get(key, {})
        require(isinstance(binding, dict), "member ledger evidence binding differs")
        binding = cast(Record, binding)
        require(
            binding.get("path") == path and binding.get("sha256") == expected,
            "member ledger evidence binding differs",
        )
        current = CURRENT_ACQUISITION_SHA256 if key == "acquisition_helper" else expected
        require(
            acquisition.digest(acquisition.local_path(root, path).read_bytes()) == current,
            "member ledger evidence bytes differ",
        )
    batch = acquisition.load_batch(root, BATCH_PATH)
    require(
        batch.adapter == "pmc-supplements"
        and len(batch.sources) == len(PINS)
        and batch.limits == ledger.get("original_limits"),
        "original acquisition boundary differs",
    )
    objects = ledger.get("objects")
    require(
        isinstance(objects, list) and len(cast(list[object], objects)) == len(PINS),
        "member selection differs",
    )
    receiving = acquisition.record(acquisition.local_path(root, RECEIVING_PATH))
    require(
        receiving.get("observed_receipt_summary", {}).get("status") == "all_verified"
        and receiving["observed_receipt_summary"].get("verified_objects") == len(PINS),
        "initial byte receiving is incomplete",
    )
    sources: list[acquisition.Source] = []
    entries = cast(list[object], objects)
    for source, entry, received in zip(batch.sources, entries, receiving["objects"], strict=True):
        require(isinstance(entry, dict), "invalid member source record")
        row = cast(Record, entry)
        pinned = PINS.get(source.accession)
        if pinned is None:
            raise ValueError("missing supplement pin")
        name, size, digest, files, members, expanded = pinned
        require(
            row.get("pmcid") == source.accession
            and row.get("name") == source.name == name
            and row.get("source_url") == source.url
            and type(row.get("size_bytes")) is int
            and row["size_bytes"] == source.expected_bytes == size
            and row.get("sha256") == digest
            and row.get("publication") is False
            and row.get("member_redistribution_review") == "pending"
            and (
                row.get("expected_files"),
                row.get("expected_members"),
                row.get("expected_uncompressed_bytes"),
            )
            == (files, members, expanded)
            and all(
                type(row[key]) is int
                for key in ("expected_files", "expected_members", "expected_uncompressed_bytes")
            )
            and received.get("pmcid") == source.accession
            and received.get("name") == name
            and received.get("observed_bytes") == size
            and received.get("observed_sha256") == digest
            and received.get("status") == "download_verified",
            "supplement byte or member identity differs",
        )
        sources.append(replace(source, expected_sha256=digest))
    return replace(batch, sources=tuple(sources)), ledger


def require_source(root: Path, revision: str) -> None:
    require(
        re.fullmatch(r"[0-9a-f]{40}", revision) is not None and root.resolve() == ROOT.resolve(),
        "member inspection source differs",
    )
    for module, path in (
        (sys.modules[__name__], "scripts/pmc_supplement_members.py"),
        (acquisition, "scripts/acquisition_batch.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == acquisition.local_path(root, path),
            "member inspection code is outside the checkout",
        )
    expected = {
        "GITHUB_ACTIONS": "true",
        "RUNNER_ENVIRONMENT": "github-hosted",
        "RUNNER_OS": "Linux",
        "GITHUB_REPOSITORY": REPOSITORY,
        "GITHUB_REPOSITORY_ID": REPOSITORY_ID,
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": revision,
        "GITHUB_WORKFLOW_REF": f"{REPOSITORY}/{WORKFLOW_PATH}@refs/heads/main",
    }
    require(
        all(os.environ.get(key) == value for key, value in expected.items()),
        "member inspection requires the fixed manual main hosted context",
    )
    for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        require(
            re.fullmatch(r"[1-9][0-9]*", os.environ.get(key, "")) is not None,
            "invalid run identity",
        )
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=30
    ).strip()
    remote = subprocess.check_output(
        ["git", "-C", str(root), "ls-remote", "--exit-code", "origin", "refs/heads/main"],
        text=True,
        timeout=30,
    ).strip()
    require(head == revision and remote == f"{revision}\trefs/heads/main", "current main differs")
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *CODE],
        check=True,
        capture_output=True,
        timeout=30,
    )
    subprocess.run(
        ["git", "-C", str(root), "diff", "--quiet", "HEAD", "--"],
        check=True,
        capture_output=True,
        timeout=30,
    )


def notice_candidate(name: str) -> bool:
    return re.split(r"[._ -]", PurePosixPath(name).name.casefold())[0] in NOTICE_TOKENS


def notice_text(data: bytes) -> Record:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError:
        return {"status": "unsupported_text_encoding", "excerpts": []}
    if any(not char.isprintable() and char not in "\n\r\t" for char in text):
        return {"status": "nontext_control_characters", "excerpts": []}
    excerpts: list[Record] = []
    omitted = 0
    for number, line in enumerate(text.splitlines(), 1):
        if not NOTICE_WORDS.search(line):
            continue
        if (
            any(separator in line for separator in "\t,|;")
            or len(line) > LIMITS["max_notice_line_chars"]
        ):
            omitted += 1
        elif len(excerpts) >= LIMITS["max_notice_excerpts"]:
            omitted += 1
        else:
            excerpts.append({"line": number, "text": line.strip()})
    return {
        "status": "bounded_notice_excerpts" if excerpts else "no_supported_notice_lines",
        "excerpts": excerpts,
        "matching_lines_omitted": omitted,
        "complete_notice_text_retained": False,
    }


def inspect_members(source: acquisition.Source, path: Path, batch: acquisition.Batch) -> Record:
    observed = acquisition.inspect(source, path, batch)
    pinned = PINS[source.accession]
    counts = observed["format_check"]
    require(
        (counts["files"], counts["members"], counts["uncompressed_bytes"]) == pinned[3:],
        "exact observed archive structure differs",
    )
    inventory: list[Record] = []
    notices: list[Record] = []
    seen: set[str] = set()
    budget = LIMITS["max_total_notice_bytes"]
    deadline = time.monotonic() + batch.limits["timeout_seconds"]

    def add_notice(location: str, name: str, data: bytes | None, size: int) -> None:
        nonlocal budget
        entry: Record = {"location": location, "name": name, "size_bytes": size, "excerpts": []}
        if len(notices) >= LIMITS["max_notice_candidates"]:
            entry["status"] = "notice_candidate_budget_exceeded"
        elif size > LIMITS["max_notice_bytes"] or size > budget:
            entry["status"] = "notice_byte_budget_exceeded"
        elif data is None:
            entry["status"] = "unsupported_notice_file_format"
        else:
            budget -= len(data)
            entry.update(raw_sha256=acquisition.digest(data), **notice_text(data))
        notices.append(entry)

    with zipfile.ZipFile(path) as archive:
        if archive.comment:
            add_notice("archive_comment", "", archive.comment, len(archive.comment))
        for member in sorted(archive.infolist(), key=lambda item: item.orig_filename):
            name = member.orig_filename
            require(
                len(name.encode("utf-8")) <= LIMITS["max_member_name_bytes"]
                and unicodedata.normalize("NFC", name) == name
                and all(ord(char) >= 32 and ord(char) != 127 for char in name)
                and name.rstrip("/").casefold() not in seen
                and member.file_size <= LIMITS["max_member_bytes"],
                "ambiguous member identity or member bound differs",
            )
            seen.add(name.rstrip("/").casefold())
            checksum = hashlib.sha256()
            count = 0
            with archive.open(member) as stream:
                while chunk := stream.read(acquisition.CHUNK):
                    count += len(chunk)
                    require(
                        count <= LIMITS["max_member_bytes"] and time.monotonic() <= deadline,
                        "member byte or time budget exceeded",
                    )
                    checksum.update(chunk)
            require(count == member.file_size, "member size differs")
            inventory.append(
                {
                    "name": name,
                    "type": "directory" if member.is_dir() else "file",
                    "size_bytes": count,
                    "sha256": checksum.hexdigest(),
                }
            )
            if member.comment:
                add_notice("member_comment", name, member.comment, len(member.comment))
            if not member.is_dir() and notice_candidate(name):
                supported = PurePosixPath(name).suffix.casefold() in {"", ".txt", ".md", ".rst"}
                within_budget = (
                    member.file_size <= LIMITS["max_notice_bytes"]
                    and member.file_size <= budget
                    and len(notices) < LIMITS["max_notice_candidates"]
                )
                data = archive.read(member) if supported and within_budget else None
                add_notice("member", name, data, member.file_size)
    counts["member_names_retained"] = True
    observed.update(
        members=inventory,
        notice_candidates=notices,
        member_inventory_complete=True,
        notice_evidence_scope="bounded literal excerpts only; independent review remains pending",
        member_notices_reviewed=False,
        rights_status="pending_source_specific_review",
        article_to_member_licence_inference=False,
        public_redistribution_approved=False,
        scientific_admission=False,
    )
    return observed


def inspect_batch(batch: acquisition.Batch, work_dir: Path, receipt: Record) -> None:
    require(
        work_dir.resolve() == work_dir.absolute()
        and work_dir.is_dir()
        and not work_dir.resolve().is_relative_to(ROOT.resolve()),
        "member inspection requires an external ordinary work directory",
    )
    objects: list[Record] = []
    receipt["objects"] = objects
    temporary: Path | None = None
    try:
        with tempfile.TemporaryDirectory(prefix="pmc-members-", dir=work_dir) as directory:
            temporary = Path(directory)
            for source in batch.sources:
                target = temporary / source.name
                row: Record = {
                    "pmcid": source.accession,
                    "name": source.name,
                    "source_url": source.url,
                    "expected_bytes": source.expected_bytes,
                    "expected_sha256": source.expected_sha256,
                    "status": "not_completed",
                }
                objects.append(row)
                try:
                    require(
                        shutil.disk_usage(temporary).free >= batch.limits["min_free_bytes"],
                        "member inspection disk budget unavailable",
                    )
                    row["effective_url"] = acquisition.download(source, target, batch)
                    row.update(inspect_members(source, target, batch), status="members_verified")
                except Exception as error:
                    row.update(status="verification_failed", failure_type=type(error).__name__)
                finally:
                    target.unlink(missing_ok=True)
    finally:
        receipt["raw_retained"] = temporary is not None and temporary.exists()
    receipt["verified_objects"] = sum(row["status"] == "members_verified" for row in objects)
    receipt["status"] = (
        "all_members_verified" if receipt["verified_objects"] == len(PINS) else "incomplete"
    )


def receipt_path(path: Path) -> Path:
    destination = acquisition.local_path(path.absolute().parent, path.name)
    require(
        destination.resolve() == destination
        and not destination.exists()
        and not destination.is_relative_to(ROOT.resolve()),
        "member receipt requires a new external canonical path",
    )
    return destination


def write_receipt(path: Path, value: Record) -> None:
    data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(data) <= LIMITS["max_report_bytes"], "member report exceeds byte budget")
    destination = receipt_path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination = receipt_path(destination)
    with destination.open("xb") as stream:
        stream.write(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args(argv)
    destination = receipt_path(args.receipt)
    receipt: Record = {
        "schema_version": 1,
        "inspection_id": INSPECTION_ID,
        "status": "failed",
        "source_revision": args.source_revision,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "started_at_utc": datetime.now(UTC).isoformat(),
        "publication": False,
        "scientific_admission": False,
        "production_accepted": False,
        "consumer_stages": [],
        "raw_retained": False,
        "rows_inspected": False,
        "rights_status": "pending_source_specific_review",
    }
    try:
        require_source(ROOT, args.source_revision)
        batch, ledger = load_ledger(ROOT)
        receipt["identity"] = {
            **batch.identity(args.source_revision),
            "member_ledger_sha256": acquisition.digest((ROOT / LEDGER_PATH).read_bytes()),
            "member_inspector_sha256": acquisition.digest(Path(__file__).read_bytes()),
            "byte_receiving_sha256": ledger["byte_receiving"]["sha256"],
        }
        inspect_batch(batch, args.work_dir, receipt)
        require_source(ROOT, args.source_revision)
        code = 0 if receipt["status"] == "all_members_verified" else 1
    except Exception as error:
        receipt.update(status="failed", failure_type=type(error).__name__)
        code = 1
    receipt["completed_at_utc"] = datetime.now(UTC).isoformat()
    try:
        write_receipt(destination, receipt)
    except (OSError, ValueError):
        return 1
    return code


if __name__ == "__main__":
    raise SystemExit(main())
