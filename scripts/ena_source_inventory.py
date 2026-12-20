#!/usr/bin/env python3
"""Receive one fixed ENA project's public run/file metadata; never fetch raw files."""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

import acquisition_batch as acquisition

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = "research/qualification/bronze-backup-reconciliation-2026-12-19"
CONTRACT_PATH = DIRECTORY + "/ena-source-metadata-contract.json"
REVIEW_PATH = DIRECTORY + "/ena-source-implementation-review.json"
SOURCE_PATH = "scripts/ena_source_inventory.py"
INPUT_PATH = "research/releases/2026-12-18-envenomation-omics-intake/sources.json"
HISTORY_PATH = "research/qualification/envenomation-archive-2026-12-18/coverage-2026-12-19.json"
WORKFLOW_PATH = ".github/workflows/reusable-discovery-intake.yml"
REPOSITORY = "edithatogo/rare-venomics"
PROJECT = "PRJNA855360"
SECONDARY_PROJECT = "SRP384752"
INVENTORY_ID = "ena-fixed-project-read-run-metadata-2026-12-19"
ENDPOINT = "https://www.ebi.ac.uk/ena/portal/api/filereport"
FAMILIES = ("fastq", "submitted", "sra")
FIELDS = ("study_accession", "secondary_study_accession", "run_accession") + tuple(
    f"{family}_{suffix}" for family in FAMILIES for suffix in ("ftp", "md5", "bytes")
)
LIMITS = {
    "max_object_bytes": 4 * 1024 * 1024,
    "timeout_seconds": 60,
    "retries": 1,
    "max_runs": 4096,
    "max_unique_files": 16384,
    "max_files_per_run_family": 64,
    "max_cell_chars": 131072,
    "max_locator_chars": 2048,
    "max_receipt_bytes": 16 * 1024 * 1024,
}
SPEC = {
    "project": PROJECT,
    "secondary_project": SECONDARY_PROJECT,
    "endpoint": ENDPOINT,
    "result": "read_run",
    "format": "tsv",
    "limit": 0,
    "fields": list(FIELDS),
    "historical_observed_runs": 25,
    "limits": LIMITS,
}
CODE = (
    SOURCE_PATH,
    CONTRACT_PATH,
    REVIEW_PATH,
    "scripts/acquisition_batch.py",
    INPUT_PATH,
    HISTORY_PATH,
    WORKFLOW_PATH,
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
)
Record = dict[str, Any]
FAILURE_STAGES = frozenset(
    {
        "source_before",
        "source_identity",
        "work_directory",
        "metadata_download",
        "metadata_response",
        "metadata_parse",
        "source_after",
        "cleanup",
    },
)
VALIDATION_CODES = {
    "fixed ENA contract differs": "contract_mismatch",
    "source file differs": "source_file_mismatch",
    "ENA source revision differs": "source_revision_mismatch",
    "ENA receiver code is outside the checkout": "source_location_mismatch",
    "ENA metadata requires the fixed manual main hosted runtime": "hosted_context_mismatch",
    "run identity differs": "run_identity_mismatch",
    "current main differs": "current_main_mismatch",
    "provider locator is invalid": "file_locator_invalid",
    "provider file columns are not aligned": "file_columns_unaligned",
    "provider MD5 is invalid": "file_md5_invalid",
    "provider byte count is invalid": "file_byte_count_invalid",
    "metadata byte budget differs": "metadata_byte_budget",
    "metadata contains invalid controls": "metadata_controls_invalid",
    "ENA TSV header differs": "tsv_header_mismatch",
    "ENA TSV row differs": "tsv_row_shape_mismatch",
    "metadata run budget exceeded": "run_budget",
    "ENA study identity differs": "study_identity_mismatch",
    "ENA run identity is invalid or duplicated": "run_identity_invalid_or_duplicate",
    "file attributes have no provider locator": "file_locator_missing",
    "provider file list is duplicated or over budget": "file_list_duplicate_or_over_budget",
    "metadata file budget exceeded": "file_budget",
    "conflicting declarations for one provider file": "file_declarations_conflict",
    "ENA returned no technical runs": "technical_runs_missing",
    "a new external canonical path with an existing parent is required": "external_path_invalid",
    "ENA receipt exceeds byte budget": "receipt_byte_budget",
    "work and receipt must be separate external paths": "work_receipt_paths_overlap",
    "work directory identity differs": "work_directory_mismatch",
    "metadata file identity differs": "metadata_file_mismatch",
}


class InventoryValidationError(ValueError):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.error_code = VALIDATION_CODES.get(message, "unexpected_error")


def failure_fields(error: Exception, stage: str) -> Record:
    code = "unexpected_error"
    if (
        isinstance(error, InventoryValidationError)
        and error.error_code in VALIDATION_CODES.values()
    ):
        code = error.error_code
    elif isinstance(error, UnicodeDecodeError):
        code = "metadata_encoding_invalid"
    elif isinstance(error, csv.Error):
        code = "tsv_syntax_invalid"
    return {
        "failure_stage": stage if stage in FAILURE_STAGES else "unknown",
        "error_code": code,
    }


def require(condition: bool, message: str) -> None:
    if not condition:
        raise InventoryValidationError(message)


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def request_url() -> str:
    return (
        ENDPOINT
        + "?"
        + urlencode(
            {
                "accession": PROJECT,
                "result": "read_run",
                "fields": ",".join(FIELDS),
                "format": "tsv",
                "limit": 0,
            }
        )
    )


def source_identity(root: Path) -> Record:
    contract = acquisition.record(acquisition.local_path(root, CONTRACT_PATH))
    require(
        type(contract.get("schema_version")) is int
        and contract["schema_version"] == 1
        and contract.get("inventory_id") == INVENTORY_ID
        and canonical(contract.get("spec")) == canonical(SPEC),
        "fixed ENA contract differs",
    )
    bindings: list[Record] = []
    for name in CODE:
        path = acquisition.local_path(root, name)
        require(path.is_file() and path.stat().st_size <= 4 * 1024 * 1024, "source file differs")
        raw = path.read_bytes()
        bindings.append({"path": name, "sha256": acquisition.digest(raw), "size_bytes": len(raw)})
    return {
        "contract_sha256": acquisition.digest((root / CONTRACT_PATH).read_bytes()),
        "files": bindings,
    }


def require_source(root: Path, revision: str) -> None:
    require(
        re.fullmatch(r"[0-9a-f]{40}", revision) is not None and root.resolve() == ROOT.resolve(),
        "ENA source revision differs",
    )
    for module, name in (
        (sys.modules[__name__], SOURCE_PATH),
        (acquisition, "scripts/acquisition_batch.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == acquisition.local_path(root, name),
            "ENA receiver code is outside the checkout",
        )
    expected = {
        "GITHUB_ACTIONS": "true",
        "RUNNER_ENVIRONMENT": "github-hosted",
        "RUNNER_OS": "Linux",
        "GITHUB_REPOSITORY": REPOSITORY,
        "GITHUB_REPOSITORY_ID": "1467227964",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": revision,
        "GITHUB_WORKFLOW_REF": f"{REPOSITORY}/{WORKFLOW_PATH}@refs/heads/main",
    }
    require(
        all(os.environ.get(key) == value for key, value in expected.items())
        and platform.python_version() == "3.15.2",
        "ENA metadata requires the fixed manual main hosted runtime",
    )
    for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        require(
            re.fullmatch(r"[1-9][0-9]*", os.environ.get(key, "")) is not None,
            "run identity differs",
        )
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, stderr=subprocess.PIPE, timeout=30
    ).strip()
    remote = subprocess.check_output(
        ["git", "-C", str(root), "ls-remote", "--exit-code", "origin", "refs/heads/main"],
        text=True,
        stderr=subprocess.PIPE,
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


def file_identity(locator: str) -> str:
    require(
        0 < len(locator) <= LIMITS["max_locator_chars"]
        and all(ord(char) >= 33 and ord(char) != 127 for char in locator),
        "provider locator is invalid",
    )
    parsed = urlsplit(locator if "://" in locator else "ftp://" + locator)
    require(
        parsed.scheme in {"ftp", "http", "https"}
        and parsed.hostname is not None
        and parsed.username is None
        and parsed.password is None
        and not parsed.query
        and not parsed.fragment
        and parsed.path.startswith("/")
        and parsed.path != "/",
        "provider locator is invalid",
    )
    # This opaque identifier is never resolved or passed to a downloader.
    return acquisition.digest(("ena-provider-locator\0" + locator).encode())


def values(cell: str, count: int, *, checksum: bool) -> list[str | int | None]:
    if cell == "":
        return [None] * count
    parts = cell.split(";")
    require(len(parts) == count, "provider file columns are not aligned")
    result: list[str | int | None] = []
    for value in parts:
        if value == "":
            result.append(None)
        elif checksum:
            require(re.fullmatch(r"[0-9A-Fa-f]{32}", value) is not None, "provider MD5 is invalid")
            result.append(value.lower())
        else:
            require(
                re.fullmatch(r"(0|[1-9][0-9]{0,18})", value) is not None
                and int(value) <= 9223372036854775807,
                "provider byte count is invalid",
            )
            result.append(int(value))
    return result


def parse_report(raw: bytes, *, diagnostics: Record | None = None) -> Record:
    require(0 < len(raw) <= LIMITS["max_object_bytes"], "metadata byte budget differs")
    text = raw.decode("utf-8")
    require(
        "\x00" not in text and all(ord(char) >= 32 or char in "\t\r\n" for char in text),
        "metadata contains invalid controls",
    )
    reader = csv.reader(io.StringIO(text, newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)
    header: list[str] = next(reader, list[str]())
    if diagnostics is not None:
        diagnostics["header"] = {
            "field_count": len(header),
            "duplicate_field_present": len(header) != len(set(header)),
            "expected_field_membership": len(header) == len(FIELDS) and set(header) == set(FIELDS),
            "expected_field_order": header == list(FIELDS),
        }
    require(len(header) == len(FIELDS) and set(header) == set(FIELDS), "ENA TSV header differs")
    runs: dict[str, Record] = {}
    files: dict[str, Record] = {}
    for row in reader:
        require(
            len(row) == len(FIELDS) and all(len(cell) <= LIMITS["max_cell_chars"] for cell in row),
            "ENA TSV row differs",
        )
        require(len(runs) < LIMITS["max_runs"], "metadata run budget exceeded")
        cells = dict(zip(header, row, strict=True))
        require(
            cells["study_accession"] == PROJECT
            and cells["secondary_study_accession"] == SECONDARY_PROJECT,
            "ENA study identity differs",
        )
        run = cells["run_accession"]
        require(
            re.fullmatch(r"[SED]RR[0-9]{6,12}", run) is not None and run not in runs,
            "ENA run identity is invalid or duplicated",
        )
        run_files: set[str] = set()
        not_reported: list[str] = []
        for family in FAMILIES:
            locators = cells[f"{family}_ftp"]
            md5_cell, size_cell = cells[f"{family}_md5"], cells[f"{family}_bytes"]
            if not locators:
                require(not md5_cell and not size_cell, "file attributes have no provider locator")
                not_reported.append(family)
                continue
            names = locators.split(";")
            require(
                0 < len(names) <= LIMITS["max_files_per_run_family"]
                and len(set(names)) == len(names),
                "provider file list is duplicated or over budget",
            )
            md5s = values(md5_cell, len(names), checksum=True)
            sizes = values(size_cell, len(names), checksum=False)
            for locator, md5, size in zip(names, md5s, sizes, strict=True):
                identity = file_identity(locator)
                if identity not in files:
                    require(
                        len(files) < LIMITS["max_unique_files"], "metadata file budget exceeded"
                    )
                    files[identity] = {
                        "file_id": identity,
                        "checksum_algorithm": "MD5",
                        "provider_declared_md5": md5,
                        "provider_declared_bytes": size,
                        "categories": [],
                        "technical_run_accessions": [],
                    }
                item = files[identity]
                for key, declared in (
                    ("provider_declared_md5", md5),
                    ("provider_declared_bytes", size),
                ):
                    require(
                        declared is None or item[key] is None or item[key] == declared,
                        "conflicting declarations for one provider file",
                    )
                    if item[key] is None:
                        item[key] = declared
                if family not in item["categories"]:
                    item["categories"].append(family)
                if run not in item["technical_run_accessions"]:
                    item["technical_run_accessions"].append(run)
                run_files.add(identity)
        runs[run] = {
            "run_accession": run,
            "file_ids": sorted(run_files),
            "file_categories_not_reported": not_reported,
        }
    require(bool(runs), "ENA returned no technical runs")
    for item in files.values():
        item["categories"].sort()
        item["technical_run_accessions"].sort()
    count = len(runs)
    return {
        "technical_runs": [runs[key] for key in sorted(runs)],
        "files": [files[key] for key in sorted(files)],
        "technical_run_count": count,
        "unique_declared_file_count": len(files),
        "files_missing_md5": sum(item["provider_declared_md5"] is None for item in files.values()),
        "files_missing_size": sum(
            item["provider_declared_bytes"] is None for item in files.values()
        ),
        "known_declared_bytes": sum(
            item["provider_declared_bytes"] or 0 for item in files.values()
        ),
        "historical_observation": {
            "source_path": HISTORY_PATH,
            "observed_technical_runs": 25,
            "current_comparison": "matches" if count == 25 else "differs",
            "is_completeness_gate": False,
        },
    }


def new_external(path: Path) -> Path:
    path = path.absolute()
    require(
        path.resolve() == path
        and not path.exists()
        and not path.is_symlink()
        and path.parent.is_dir()
        and not path.is_relative_to(ROOT.resolve()),
        "a new external canonical path with an existing parent is required",
    )
    return path


def write_receipt(path: Path, receipt: Record) -> None:
    receipt["payload_sha256"] = acquisition.digest(canonical(receipt))
    data = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(data) <= LIMITS["max_receipt_bytes"], "ENA receipt exceeds byte budget")
    destination = new_external(path)
    with destination.open("xb") as stream:
        stream.write(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        work = new_external(args.work_dir)
        destination = new_external(args.receipt)
        require(
            work != destination
            and not destination.is_relative_to(work)
            and not work.is_relative_to(destination),
            "work and receipt must be separate external paths",
        )
    except (OSError, ValueError):
        return 1
    revision = args.source_revision
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    run_attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    receipt: Record = {
        "schema_version": 1,
        "inventory_id": INVENTORY_ID,
        "status": "failed",
        "source_revision": revision if re.fullmatch(r"[0-9a-f]{40}", revision) else None,
        "run_id": run_id if run_id.isdigit() else None,
        "run_attempt": run_attempt if run_attempt.isdigit() else None,
        "started_at_utc": datetime.now(UTC).isoformat(),
        "project": PROJECT,
        "secondary_project": SECONDARY_PROJECT,
        "source_inventory_complete": False,
        "publication": False,
        "raw_files_downloaded": 0,
        "raw_metadata_retained": False,
        "provider_file_paths_retained": False,
        "file_id_meaning": "SHA256_of_domain_separated_provider_locator_not_file_content",
        "file_identity_scope": "exact_locator_spelling_only_no_content_deduplication",
        "scientific_admission": False,
        "production_accepted": False,
        "raw_read_rights": "not_separately_assessed",
        "biological_independence": "unresolved_no_run_to_donor_inference",
        "analysis_record_inventory": "outside_this_read_run_scope",
        "empty_file_cells": "not_reported_not_proven_absence",
        "provider_checksums_verified_against_raw_bytes": False,
    }
    created = False
    stage = "source_before"
    try:
        require_source(ROOT, revision)
        stage = "source_identity"
        receipt["source_identity"] = source_identity(ROOT)
        stage = "work_directory"
        work = new_external(work)
        work.mkdir(mode=0o700)
        created = True
        require(work.resolve() == work and not work.is_symlink(), "work directory identity differs")
        stage = "metadata_download"
        target = work / "ena-file-report.tsv"
        source = acquisition.Source(PROJECT, target.name, request_url())
        batch = acquisition.Batch(
            INVENTORY_ID,
            "ena-file-report",
            CONTRACT_PATH,
            receipt["source_identity"]["contract_sha256"],
            "",
            (source,),
            LIMITS,
        )
        acquisition.download(source, target, batch)
        stage = "metadata_response"
        require(
            target.resolve() == target
            and target.is_file()
            and target.stat().st_size <= LIMITS["max_object_bytes"],
            "metadata file identity differs",
        )
        raw = target.read_bytes()
        receipt["metadata_response"] = {
            "request_url": source.url,
            "size_bytes": len(raw),
            "sha256": acquisition.digest(raw),
            "requested_limit": 0,
        }
        stage = "metadata_parse"
        diagnostics: Record = {}
        receipt["metadata_diagnostics"] = diagnostics
        receipt["observation"] = parse_report(raw, diagnostics=diagnostics)
        stage = "source_after"
        require_source(ROOT, revision)
        receipt["status"] = "metadata_received"
    except Exception as error:
        failure_type = (
            "ValueError" if isinstance(error, InventoryValidationError) else type(error).__name__
        )
        receipt.update(status="failed", failure_type=failure_type, **failure_fields(error, stage))
    finally:
        if created:
            try:
                shutil.rmtree(work)
            except OSError:
                receipt.update(status="failed", cleanup_failed=True)
                receipt.setdefault("failure_stage", "cleanup")
                receipt.setdefault("error_code", "cleanup_failed")
            receipt["raw_metadata_retained"] = work.exists() or work.is_symlink()
            if receipt["raw_metadata_retained"]:
                receipt.update(status="failed", cleanup_failed=True)
                receipt.setdefault("failure_stage", "cleanup")
                receipt.setdefault("error_code", "cleanup_incomplete")
        receipt["completed_at_utc"] = datetime.now(UTC).isoformat()
    try:
        write_receipt(destination, receipt)
    except (OSError, ValueError):
        return 1
    return 0 if receipt["status"] == "metadata_received" else 1


if __name__ == "__main__":
    raise SystemExit(main())
