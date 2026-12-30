#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Review the fixed RareBurden WHO reference without reading any mortality table."""

from __future__ import annotations

import argparse
import json
import re
import signal
import sys
import time
import zipfile
import zlib
from http.client import HTTPException
from pathlib import Path
from typing import Any

import acquisition_batch as acquisition
import httpx2
import qisu_public_source as review
from huggingface_hub import HfApi
from huggingface_hub.errors import EntryNotFoundError, HfHubHTTPError
from huggingface_hub.hf_api import RepoFile

sys.path.insert(0, str(acquisition.ROOT / "tools/hf-release"))
import publisher  # noqa: E402

REPO = "edithatogo/rareburden-open-sources"
REVISION = "0dae8d3c4ac642cdee6b7ee34e46d9bd84919b66"
DIRECTORY = "data/who-mortality/2026-09-05"
MANIFEST = "05d122ec3226531a2c6fe9cdcb2a568d1754b9eabece4a2c93073a202db7c24c"
SUPPORT = (
    "mort_documentation71f9e29d-7e3f-41e6-aafc-c4c1775c7aa3.zip",
    "mort_availability.zip",
    "mort_country_codes.zip",
    "mort_notes.zip",
)
Record = dict[str, Any]


def check_census() -> None:
    data = acquisition.record(
        acquisition.ROOT / review.CENSUS, expected_digest=review.CENSUS_SHA256
    )
    (row,) = [r for r in data["records"] if r.get("id") == "WHO-MORTALITY"]
    if (
        row["provider"] != "WHO"
        or row["disposition"] != "catalogue_candidate"
        or row["mirror_authorised"] is not False
        or row["scientific_admission"] is not False
    ):
        raise ValueError("unexpected source census")


READ_SECONDS = 240


class ReadDeadline(BaseException):
    """Stop even an SDK retry that would intercept a network exception."""


def _expired(_signum: int, _frame: object) -> None:
    raise ReadDeadline


def relative_name(path: object) -> str:
    """Validate the provider value before treating it as a path."""
    if not isinstance(path, str) or not path.startswith(DIRECTORY + "/"):
        raise ValueError("unexpected directory")
    name = path.removeprefix(DIRECTORY + "/")
    if not re.fullmatch("[A-Za-z0-9_-][A-Za-z0-9_.-]*", name):
        raise ValueError("unexpected reference name")
    return name


def listing(api: HfApi) -> dict[str, RepoFile]:
    info = api.dataset_info(
        REPO,
        revision=REVISION,
        expand=["sha", "private", "gated", "disabled"],
        timeout=30,
        token=False,
    )
    if (
        info.id != REPO
        or info.sha != REVISION
        or info.private is not False
        or info.gated is not False
        or info.disabled is not False
    ):
        raise ValueError("public revision unavailable")
    files: dict[str, RepoFile] = {}
    for item in api.list_repo_tree(
        REPO, DIRECTORY, recursive=False, revision=REVISION, repo_type="dataset", token=False
    ):
        if not isinstance(item, RepoFile):
            raise ValueError("unexpected directory")
        name = relative_name(item.path)
        if name in files or len(files) >= 17 or type(item.size) is not int or item.size <= 0:
            raise ValueError("unexpected reference listing")
        files[name] = item
    if len(files) != 17 or files["manifest.json"].size != 5683 or files["README.md"].size > 65536:
        raise ValueError("unexpected reference metadata")
    return files


def fetch(item: RepoFile, expected: str | None) -> tuple[Path, str]:
    path = publisher.public_download(REPO, item.path, REVISION).resolve(strict=True)
    if path.stat().st_size != item.size:
        raise ValueError("unexpected file size")
    # The notice is identified by the immutable listing. Its hash is an observation.
    digest = expected if expected is not None else acquisition.digest(path.read_bytes())
    verified = publisher.verify_file(
        path,
        {
            "path_in_repo": item.path,
            "size_bytes": item.size,
            "sha256": digest,
            "redistribution_basis": "read-only source reference, no redistribution",
        },
    )
    if item.lfs is None:
        if not item.blob_id or item.blob_id != verified.git_blob_sha1:
            raise ValueError("unexpected blob identity")
    elif item.lfs.size != item.size or item.lfs.sha256 != digest:
        raise ValueError("unexpected storage identity")
    return path, verified.sha256


def match(files: dict[str, RepoFile], manifest: Path) -> dict[str, Record]:
    data = acquisition.record(manifest, expected_digest=MANIFEST)
    rows: dict[str, Record] = {row["file"]: row for row in data["artifacts"]}
    if (
        set(rows) != files.keys() - {"manifest.json", "README.md"}
        or len(rows) != len(data["artifacts"])
        or not set(SUPPORT) <= rows.keys()
        or sum(files[k].size for k in SUPPORT) != 1_083_315
    ):
        raise ValueError("unexpected file set")
    for name, row in rows.items():
        item = files[name]
        if item.size != row["bytes"] or (
            item.lfs is not None
            and (item.lfs.size != item.size or item.lfs.sha256 != row["sha256"])
        ):
            raise ValueError("different archive listing")
    return rows


def member_digest(path: Path, row: Record) -> str:
    with zipfile.ZipFile(path) as archive:
        (entry,) = archive.infolist()
        if (
            [entry.filename] != row["members"]
            or entry.is_dir()
            or not 0 < entry.file_size <= 16 * 1024 * 1024
            or entry.flag_bits & 1
        ):
            raise ValueError("unexpected documentation package")
        # Never extract, open in an office application or retain the member.
        return acquisition.digest(archive.read(entry))


def http_status(error: BaseException) -> int | None:
    """The public client can wrap a failed HEAD in a local-cache error."""
    for item in (error, error.__cause__):
        if isinstance(item, (HfHubHTTPError, httpx2.HTTPStatusError)):
            code = item.response.status_code
            if 400 <= code <= 599:
                return code
    return None


def observe(api: HfApi) -> Record:
    check_census()
    evidence: Record = {
        "schema_version": 1,
        "source": "WHO-MORTALITY",
        "census_sha256": review.CENSUS_SHA256,
        "repository": REPO,
        "revision": REVISION,
        "directory": DIRECTORY,
        "manifest_sha256": MANIFEST,
        "status": "held",
        "stage": "public_listing",
        "reason": None,
        "http_status": None,
        "matched_manifest_rows": 0,
        "files": [],
        "all_archives_downloaded": False,
        "raw_payload_retained": False,
        "rights_cleared_for_publication": False,
        "fixed_18_denominator_changed": False,
        "derived_use_approved": False,
        "scientific_admission": False,
        "publication": False,
    }
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        evidence["reason"] = "active_timer"
        return evidence
    previous = signal.signal(signal.SIGALRM, _expired)
    try:
        deadline = time.monotonic() + READ_SECONDS
        signal.setitimer(signal.ITIMER_REAL, READ_SECONDS)
        files = listing(api)
        evidence["stage"] = "manifest"
        path, _ = fetch(files["manifest.json"], MANIFEST)
        rows = match(files, path)
        evidence["matched_manifest_rows"] = len(rows)
        evidence["stage"] = "notice"
        _, evidence["notice_sha256"] = fetch(files["README.md"], None)
        for name, row in rows.items():
            item = files[name]
            entry: Record = {
                "file": name,
                "bytes": item.size,
                "declared_sha256": row["sha256"],
                "listed_lfs_sha256": item.lfs.sha256 if item.lfs else None,
            }
            if name in SUPPORT:
                evidence["stage"] = name
                path, entry["observed_sha256"] = fetch(item, row["sha256"])
                entry["member_sha256"] = member_digest(path, row)
            evidence["files"].append(entry)
        if time.monotonic() >= deadline:
            raise ReadDeadline
    except ReadDeadline:
        evidence["reason"] = "provider_timeout"
        return evidence
    except (OSError, HTTPException, httpx2.HTTPError, EntryNotFoundError) as error:
        evidence.update(reason="provider_or_file_error", http_status=http_status(error))
        return evidence
    except (
        ValueError,
        KeyError,
        TypeError,
        zipfile.BadZipFile,
        zlib.error,
        RuntimeError,
        EOFError,
    ):
        evidence["reason"] = "reference_validation_failed"
        return evidence
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
    evidence.update(status="reference_checked", stage="complete")
    return evidence


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    provider = review.identity()
    if args.output.resolve() != args.output.absolute() or args.output.exists():
        raise ValueError("fresh receipt path required")
    result = observe(HfApi(token=False))
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump({**provider, **result}, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(result["status"], result["stage"])
    return 0 if result["status"] == "reference_checked" else 1


if __name__ == "__main__":
    raise SystemExit(main())
