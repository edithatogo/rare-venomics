#!/usr/bin/env python3
"""Receive one revisioned ProteomeXchange announcement; never fetch its data files."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import acquisition_batch as acquisition

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = "research/qualification/bronze-backup-reconciliation-2026-12-19"
CONTRACT_PATH = DIRECTORY + "/proteomexchange-source-metadata-contract.json"
REVIEW_PATH = DIRECTORY + "/proteomexchange-source-implementation-review.json"
SOURCE_PATH = "scripts/proteomexchange_source_inventory.py"
TEST_PATH = "scripts/tests/test_proteomexchange_source_inventory.py"
INPUT_PATH = "research/releases/2026-12-18-envenomation-omics-intake/sources.json"
HISTORY_PATH = "research/qualification/envenomation-archive-2026-12-18/coverage-2026-12-19.json"
WORKFLOW_PATH = ".github/workflows/reusable-discovery-intake.yml"
REPOSITORY = "edithatogo/rare-venomics"
PROJECT = "PXD040300"
PROVIDER_PROJECT = "IPX0005955000"
ANNOUNCEMENT = "PXD040300.0-1"
INVENTORY_ID = "proteomexchange-fixed-announcement-metadata-2026-12-19"
REQUEST_URL = (
    "https://proteomecentral.proteomexchange.org/cgi/GetDataset"
    "?ID=PXD040300.0-1&outputMode=XML&test=no"
)
LOCATOR_PREFIX = "http://download.iprox.org/IPX0005955000/IPX0005955001/"
XML_FORMAT = "1.4.0"
XML_SCHEMA_ATTRIBUTE = "{http://www.w3.org/2001/XMLSchema-instance}noNamespaceSchemaLocation"
OBSERVED_DECLARATIONS_SHA256 = "790b23bb4092a01b540f435a373026d68f29444358714afa9277f80e5bec7093"
CATEGORIES = {
    "MS:1002846": ("Associated raw file URI", "RAW"),
    "MS:1002849": ("Search engine output file URI", "SEARCH"),
}
EXPECTED_CATEGORIES = {"RAW": 32, "SEARCH": 1}
LIMITS = {
    "max_object_bytes": 4 * 1024 * 1024,
    "timeout_seconds": 60,
    "retries": 1,
    "max_xml_elements": 4096,
    "max_xml_depth": 32,
    "max_locator_chars": 2048,
    "max_filename_chars": 256,
    "max_receipt_bytes": 1024 * 1024,
}
SPEC = {
    "project": PROJECT,
    "provider_project": PROVIDER_PROJECT,
    "announcement_request_identity": ANNOUNCEMENT,
    "request_url": REQUEST_URL,
    "xml_format_version": XML_FORMAT,
    "hosting_repository": "iProX",
    "announce_date": "2023-02-21",
    "observed_declared_file_count": 33,
    "observed_declared_category_counts": EXPECTED_CATEGORIES,
    "rendered_declaration_projection_sha256": OBSERVED_DECLARATIONS_SHA256,
    "declaration_projection_convention": (
        "UTF-8 JSON array sorted lexicographically by exact DatasetFile id; "
        "objects have exact id,name,cv_accession,cv_name,uri strings; "
        "sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False; "
        "no URI rewriting, whitespace stripping or other normalization"
    ),
    "file_locator_namespace": LOCATOR_PREFIX,
    "file_locators_are_never_requested": True,
    "original_response_sha256": None,
    "original_response_size_bytes": None,
    "limits": LIMITS,
}
CODE = (
    SOURCE_PATH,
    TEST_PATH,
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


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")


def source_identity(root: Path) -> Record:
    contract = acquisition.record(acquisition.local_path(root, CONTRACT_PATH))
    require(
        type(contract.get("schema_version")) is int
        and contract["schema_version"] == 1
        and contract.get("inventory_id") == INVENTORY_ID
        and canonical(contract.get("spec")) == canonical(SPEC),
        "fixed announcement contract differs",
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
        "announcement source revision differs",
    )
    for module, name in (
        (sys.modules[__name__], SOURCE_PATH),
        (acquisition, "scripts/acquisition_batch.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == acquisition.local_path(root, name),
            "announcement receiver code is outside the checkout",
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
        "announcement metadata requires the fixed manual main hosted runtime",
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


def one(parent: ET.Element, path: str) -> ET.Element:
    matches = parent.findall(path)
    require(len(matches) == 1, "missing or ambiguous announcement field")
    return matches[0]


def attribute(element: ET.Element, name: str) -> str:
    value = element.get(name)
    if value is None or not value:
        raise ValueError("missing announcement attribute")
    return value


def file_identity(locator: str, filename: str) -> str:
    require(
        0 < len(filename) <= LIMITS["max_filename_chars"]
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", filename) is not None
        and 0 < len(locator) <= LIMITS["max_locator_chars"],
        "provider file declaration is invalid",
    )
    parsed = urlsplit(locator)
    require(
        parsed.scheme == "http"
        and parsed.netloc == "download.iprox.org"
        and parsed.username is None
        and parsed.password is None
        and not parsed.query
        and not parsed.fragment
        and locator == LOCATOR_PREFIX + filename
        and parsed.path == "/IPX0005955000/IPX0005955001/" + filename,
        "provider file namespace differs",
    )
    # This hash identifies a literal declared locator, not file content.
    # The locator is never passed to a transport function or rewritten to HTTPS.
    return acquisition.digest(("proteomexchange-provider-locator\0" + locator).encode("utf-8"))


def parse_report(raw: bytes) -> Record:
    require(0 < len(raw) <= LIMITS["max_object_bytes"], "metadata byte budget differs")
    xml = raw.decode("utf-8")
    require(
        all(ord(char) >= 32 or char in "\t\r\n" for char in xml)
        and re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", xml, re.IGNORECASE) is None,
        "XML controls, DTD or entity declarations are not accepted",
    )
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        raise ValueError("malformed announcement XML") from None
    pending = [(root, 1)]
    count = 0
    while pending:
        element, depth = pending.pop()
        count += 1
        require(
            count <= LIMITS["max_xml_elements"] and depth <= LIMITS["max_xml_depth"],
            "XML structure budget exceeded",
        )
        pending.extend((child, depth + 1) for child in element)
    require(
        root.tag == "ProteomeXchangeDataset"
        and root.attrib
        == {
            "id": PROJECT,
            "formatVersion": XML_FORMAT,
            XML_SCHEMA_ATTRIBUTE: "proteomeXchange-1.4.0.xsd",
        },
        "announcement identity or XML format differs",
    )
    summary = one(root, "./DatasetSummary")
    require(
        summary.get("hostingRepository") == "iProX"
        and summary.get("announceDate") == "2023-02-21",
        "announcement repository or date differs",
    )
    identifiers = one(root, "./DatasetIdentifierList")
    expected_identifiers = {
        "MS:1001919": ("ProteomeXchange accession number", PROJECT),
        "MS:1002836": ("iProX dataset identifier", PROVIDER_PROJECT),
    }
    seen_identifiers: set[str] = set()
    for identifier in identifiers:
        require(
            identifier.tag == "DatasetIdentifier" and len(identifier) == 1,
            "announcement identifier structure differs",
        )
        cv = one(identifier, "./cvParam")
        term = attribute(cv, "accession")
        require(
            cv.get("cvRef") == "MS"
            and term in expected_identifiers
            and term not in seen_identifiers
            and (cv.get("name"), cv.get("value")) == expected_identifiers[term],
            "announcement accession binding differs",
        )
        seen_identifiers.add(term)
    require(
        seen_identifiers == set(expected_identifiers), "announcement identifiers are incomplete"
    )
    lists = root.findall("./DatasetFileList")
    require(len(lists) <= 1, "announcement file list is ambiguous")
    if not lists:
        return {
            "announcement_file_list_status": "undeclared",
            "declared_file_count": None,
            "declared_category_counts": None,
            "declaration_projection_sha256": None,
            "matches_observed_declarations": False,
            "files": None,
        }
    source_files = lists[0]
    require(len(source_files) > 0, "present announcement file list is empty")
    require(len(source_files) == 33, "announcement declaration count differs")
    ids: set[str] = set()
    names: set[str] = set()
    locators: set[str] = set()
    records: list[Record] = []
    projected: list[Record] = []
    categories = dict.fromkeys(EXPECTED_CATEGORIES, 0)
    for source_file in source_files:
        require(
            source_file.tag == "DatasetFile"
            and set(source_file.attrib) == {"id", "name"}
            and len(source_file) == 1,
            "announcement file structure differs",
        )
        entry_id = attribute(source_file, "id")
        filename = attribute(source_file, "name")
        cv = one(source_file, "./cvParam")
        term = attribute(cv, "accession")
        require(
            cv.get("cvRef") == "MS"
            and set(cv.attrib) == {"cvRef", "accession", "name", "value"}
            and len(cv) == 0
            and term in CATEGORIES
            and cv.get("name") == CATEGORIES[term][0],
            "announcement file category differs",
        )
        locator = attribute(cv, "value")
        opaque = file_identity(locator, filename)
        require(
            entry_id not in ids and filename not in names and locator not in locators,
            "announcement file identity is duplicated",
        )
        ids.add(entry_id)
        names.add(filename)
        locators.add(locator)
        category = CATEGORIES[term][1]
        categories[category] += 1
        records.append(
            {
                "id": entry_id,
                "name": filename,
                "cv_accession": term,
                "cv_name": CATEGORIES[term][0],
                "uri": locator,
            }
        )
        projected.append(
            {
                "file_id": opaque,
                "category": category,
                "provider_declared_size_bytes": None,
                "provider_declared_checksum": None,
                "provider_declared_checksum_algorithm": None,
                "provider_file_version": None,
                "raw_bytes_verified": False,
            }
        )
    require(
        ids == {f"FILE_{index}" for index in range(1, 34)}
        and categories == EXPECTED_CATEGORIES,
        "announcement entry IDs or category counts differ",
    )
    records.sort(key=lambda item: item["id"])
    declared_digest = acquisition.digest(canonical(records))
    require(
        declared_digest == OBSERVED_DECLARATIONS_SHA256,
        "announcement declaration membership differs",
    )
    return {
        "announcement_file_list_status": "present",
        "declared_file_count": len(projected),
        "declared_category_counts": categories,
        "declaration_projection_sha256": declared_digest,
        "matches_observed_declarations": True,
        "files": sorted(projected, key=lambda item: item["file_id"]),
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
    require(len(data) <= LIMITS["max_receipt_bytes"], "announcement receipt exceeds byte budget")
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
        "provider_project": PROVIDER_PROJECT,
        "announcement_request_identity": ANNOUNCEMENT,
        "xml_format_version": XML_FORMAT,
        "denominator_scope": "file declarations in the exact revisioned announcement only",
        "current_source_file_denominator": None,
        "current_repository_inventory_complete": False,
        "announcement_declarations": None,
        "publication": False,
        "raw_files_downloaded": 0,
        "raw_metadata_retained": False,
        "provider_file_paths_retained": False,
        "provider_names_contacts_and_descriptions_retained": False,
        "file_id_meaning": "SHA256_of_domain_separated_declared_locator_not_file_content",
        "file_identity_scope": "exact_locator_spelling_only_no_content_deduplication",
        "scientific_admission": False,
        "production_accepted": False,
        "redistribution_rights": "not_established_by_announcement",
        "licence": None,
        "provider_checksums_verified_against_raw_bytes": False,
    }
    created = False
    try:
        require_source(ROOT, revision)
        receipt["source_identity"] = source_identity(ROOT)
        work = new_external(work)
        work.mkdir(mode=0o700)
        created = True
        require(work.resolve() == work and not work.is_symlink(), "work directory identity differs")
        target = work / "announcement.xml"
        source = acquisition.Source(PROJECT, target.name, REQUEST_URL)
        batch = acquisition.Batch(
            INVENTORY_ID,
            "proteomexchange-announcement",
            CONTRACT_PATH,
            receipt["source_identity"]["contract_sha256"],
            "",
            (source,),
            LIMITS,
        )
        acquisition.download(source, target, batch)
        require(
            target.resolve() == target
            and target.is_file()
            and target.stat().st_size <= LIMITS["max_object_bytes"],
            "metadata file identity differs",
        )
        raw = target.read_bytes()
        receipt["metadata_response"] = {
            "request_url": REQUEST_URL,
            "size_bytes": len(raw),
            "sha256": acquisition.digest(raw),
            "hash_meaning": "actual_original_metadata_response_bytes_received_by_this_run",
        }
        observation = parse_report(raw)
        receipt["announcement_declarations"] = observation
        require(
            observation["matches_observed_declarations"],
            "announcement file declarations are not supplied",
        )
        require_source(ROOT, revision)
        receipt["status"] = "announcement_metadata_received"
    except Exception as error:
        receipt.update(status="failed", failure_type=type(error).__name__)
    finally:
        if created:
            try:
                shutil.rmtree(work)
            except OSError:
                receipt.update(status="failed", cleanup_failed=True)
            receipt["raw_metadata_retained"] = work.exists() or work.is_symlink()
            if receipt["raw_metadata_retained"]:
                receipt.update(status="failed", cleanup_failed=True)
        receipt["completed_at_utc"] = datetime.now(UTC).isoformat()
    try:
        write_receipt(destination, receipt)
    except (OSError, ValueError):
        return 1
    return 0 if receipt["status"] == "announcement_metadata_received" else 1


if __name__ == "__main__":
    raise SystemExit(main())
