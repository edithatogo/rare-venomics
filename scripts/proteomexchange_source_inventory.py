#!/usr/bin/env python3
"""Receive fixed announcement or iProX HEAD metadata without original payload bodies."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path
from typing import Any, cast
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

IPROX_DIRECTORY = "research/qualification/pxd040300-source-review-2026-12-27"
IPROX_REVIEW_PATH = IPROX_DIRECTORY + "/review.json"
IPROX_CONTRACT_PATH = IPROX_DIRECTORY + "/header-contract.json"
IPROX_IMPLEMENTATION_PATH = IPROX_DIRECTORY + "/header-implementation-review.json"
IPROX_REVIEW_SHA256 = "4b4ec7e15db5bdb4d2578826afa93798055165528f432f516bb0c8abc9b9626c"
IPROX_DECLARATIONS_SHA256 = "a9b998feb3fc8525532079fd096b9369a39a9e05f889804d27f0b2880be3931b"
IPROX_INVENTORY_ID = "iprox-fixed-original-headers-2026-12-27"
IPROX_API_URL = "https://www.iprox.cn/proxi/datasets/PXD040300"
IPROX_LOCATOR_PREFIX = "https://download.iprox.org/IPX0005955000/IPX0005955001/"
IPROX_LIMITS = {
    "max_object_bytes": 1024 * 1024,
    "timeout_seconds": 60,
    "retries": 0,
    "head_timeout_seconds": 10,
    "total_timeout_seconds": 420,
}
IPROX_SPEC: Record = {
    "project": PROJECT,
    "provider_project": PROVIDER_PROJECT,
    "provider_subproject": "IPX0005955001",
    "request_url": IPROX_API_URL,
    "file_locator_namespace": IPROX_LOCATOR_PREFIX,
    "declared_original_file_count": 33,
    "declared_category_counts": EXPECTED_CATEGORIES,
    "declaration_projection_sha256": IPROX_DECLARATIONS_SHA256,
    "declaration_projection_convention": (
        "Sort exact accession/name/value dictionaries by value; UTF-8 JSON with "
        "sorted keys, compact separators, ASCII escapes and no trailing newline."
    ),
    "source_review_sha256": IPROX_REVIEW_SHA256,
    "maximum_release_bytes": 4_000_000_000,
    "limits": IPROX_LIMITS,
    "metadata_method": "GET",
    "original_method": "HEAD",
    "original_body_reads": False,
    "original_get_fallback": False,
    "redirects": False,
    "provider_checksums_qualified": False,
    "publication": False,
    "scientific_admission": False,
}
IPROX_EXTRA_CODE = (IPROX_REVIEW_PATH, IPROX_CONTRACT_PATH, IPROX_IMPLEMENTATION_PATH)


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
        summary.get("hostingRepository") == "iProX" and summary.get("announceDate") == "2023-02-21",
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
        ids == {f"FILE_{index}" for index in range(1, 34)} and categories == EXPECTED_CATEGORIES,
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


def iprox_source_identity(root: Path) -> Record:
    identity = source_identity(root)
    review = acquisition.record(
        acquisition.local_path(root, IPROX_REVIEW_PATH),
        expected_digest=IPROX_REVIEW_SHA256,
    )
    require(
        review["source"]["source_id"] == PROJECT
        and review["source"]["cohort_class"] == "nonhuman_host_response"
        and review["source"]["human_clinical_source"] is False
        and review["rights"]["dataset_license"] == "CC-BY-4.0"
        and review["rights"]["source_use_supported"] is True,
        "fixed iProX source review differs",
    )
    contract = acquisition.record(acquisition.local_path(root, IPROX_CONTRACT_PATH))
    require(
        type(contract.get("schema_version")) is int
        and contract["schema_version"] == 1
        and contract.get("inventory_id") == IPROX_INVENTORY_ID
        and canonical(contract.get("spec")) == canonical(IPROX_SPEC),
        "fixed iProX header contract differs",
    )
    for name in IPROX_EXTRA_CODE:
        path = acquisition.local_path(root, name)
        require(path.is_file() and path.stat().st_size <= 4 * 1024 * 1024, "source file differs")
        raw = path.read_bytes()
        identity["files"].append(
            {"path": name, "sha256": acquisition.digest(raw), "size_bytes": len(raw)}
        )
    identity["announcement_contract_sha256"] = identity["contract_sha256"]
    identity["contract_sha256"] = acquisition.digest((root / IPROX_CONTRACT_PATH).read_bytes())
    identity["source_review_sha256"] = IPROX_REVIEW_SHA256
    return identity


def require_iprox_source(root: Path, revision: str) -> None:
    require_source(root, revision)
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *IPROX_EXTRA_CODE],
        check=True,
        capture_output=True,
        timeout=30,
    )


def parse_iprox_report(raw: bytes) -> list[Record]:
    require(0 < len(raw) <= IPROX_LIMITS["max_object_bytes"], "iProX metadata budget differs")
    parsed: object = json.loads(raw.decode("utf-8"))
    require(isinstance(parsed, dict), "iProX public nonhuman project binding differs")
    value = cast(Record, parsed)
    require(
        value.get("accession")
        == {
            "accession": "MS:1001919",
            "name": "ProteomeXchange accession number",
            "value": PROJECT,
        }
        and value.get("datasetLink")
        == {
            "accession": "MS:1002837",
            "name": "iProX dataset URI",
            "value": "https://www.iprox.org/page/project.html?id=IPX0005955000",
        }
        and value.get("species")
        == [
            {"accession": "MS:1001469", "name": "Mus <genus>"},
            {"accession": "MS:1001467", "name": "10088"},
        ],
        "iProX public nonhuman project binding differs",
    )
    raw_files: object = value.get("dataFiles")
    require(isinstance(raw_files, list), "iProX file count differs")
    files = cast(list[object], raw_files)
    require(len(files) == 33, "iProX file count differs")
    validated: list[Record] = []
    for raw_row in files:
        require(isinstance(raw_row, dict), "iProX file fields differ")
        row = cast(Record, raw_row)
        require(set(row) == {"accession", "name", "value"}, "iProX file fields differ")
        term, locator = row["accession"], row["value"]
        require(
            isinstance(term, str)
            and term in CATEGORIES
            and row["name"] == CATEGORIES[term][0]
            and isinstance(locator, str)
            and len(locator) <= LIMITS["max_locator_chars"]
            and locator.startswith(IPROX_LOCATOR_PREFIX)
            and re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_.-]{0,255}",
                locator.removeprefix(IPROX_LOCATOR_PREFIX),
            )
            is not None,
            "iProX HTTPS file declaration differs",
        )
        validated.append(row)
    ordered = sorted(validated, key=lambda row: row["value"])
    require(
        len({row["value"] for row in ordered}) == 33
        and {
            category: sum(CATEGORIES[row["accession"]][1] == category for row in ordered)
            for category in EXPECTED_CATEGORIES
        }
        == EXPECTED_CATEGORIES
        and acquisition.digest(canonical(ordered)) == IPROX_DECLARATIONS_SHA256,
        "iProX reviewed file membership differs",
    )
    return ordered


def iprox_header_observation(row: Record) -> Record:
    return {
        "file_id": acquisition.digest(("iprox-public-https-uri\0" + row["value"]).encode()),
        "category": CATEGORIES[row["accession"]][1],
        "status": "held",
        "head_requests": 0,
        "head_http_status": None,
        "provider_declared_size_bytes": None,
        "provider_declared_checksum": None,
        "provider_declared_checksum_algorithm": None,
        "head_checksum_header_present": None,
        "etag_present": None,
        "raw_bytes_verified": False,
        "original_body_read": False,
        "within_release_size_limit": None,
        "prior_display_oversize_hold": row["accession"] == "MS:1002849",
    }


def head_iprox_object(row: Record, observation: Record) -> None:
    request = urllib.request.Request(
        row["value"], method="HEAD", headers={"Accept-Encoding": "identity"}
    )
    opener = urllib.request.build_opener(acquisition.NoRedirect())
    observation["head_requests"] = 1
    try:
        with opener.open(request, timeout=IPROX_LIMITS["head_timeout_seconds"]) as response:
            observation["head_http_status"] = response.getcode()
            require(
                response.geturl() == row["value"] and response.getcode() == 200,
                "iProX HEAD response differs",
            )
            lengths = response.headers.get_all("Content-Length", [])
            require(
                len(lengths) == 1
                and re.fullmatch(r"[0-9]{1,19}", lengths[0]) is not None
                and 0 < int(lengths[0]) <= 2**63 - 1
                and response.getheader("Transfer-Encoding") is None
                and response.getheader("Content-Encoding", "identity").lower() == "identity",
                "iProX HEAD size semantics differ",
            )
            content_type = response.getheader("Content-Type", "")
            require(
                len(content_type) <= 256
                and content_type.split(";", 1)[0].strip().lower()
                not in {"text/html", "application/xhtml+xml"},
                "iProX HEAD returned an HTML representation",
            )
            size = int(lengths[0])
            observation.update(
                status="head_size_received",
                provider_declared_size_bytes=size,
                size_source="HEAD_Content-Length",
                within_release_size_limit=size <= IPROX_SPEC["maximum_release_bytes"],
                head_checksum_header_present=any(
                    response.getheader(name) is not None
                    for name in ("Content-MD5", "Digest", "Content-Digest", "Repr-Digest")
                ),
                etag_present=response.getheader("ETag") is not None,
            )
            # Header declarations do not verify payload content or lift the SEARCH hold.
            if observation["prior_display_oversize_hold"] and size <= 4_000_000_000:
                observation["prior_display_size_conflict"] = True
    except urllib.error.HTTPError as error:
        observation.update(head_http_status=error.code, failure_type=type(error).__name__)
        error.close()
    except (OSError, ValueError, HTTPException) as error:
        observation["failure_type"] = type(error).__name__


def iprox_timeout(_signum: int, _frame: Any) -> None:
    raise TimeoutError("iProX metadata phase exceeded its fixed wall-clock budget")


def receive_iprox_headers(work: Path, receipt: Record) -> None:
    require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), "existing timer is active")
    previous = signal.signal(signal.SIGALRM, iprox_timeout)
    deadline = time.monotonic() + IPROX_LIMITS["total_timeout_seconds"]
    started = time.monotonic()
    try:
        target = work / "iprox-metadata.json"
        source = acquisition.Source(PROJECT, target.name, IPROX_API_URL)
        batch = acquisition.Batch(
            IPROX_INVENTORY_ID,
            "iprox-headers-metadata",
            IPROX_CONTRACT_PATH,
            receipt["source_identity"]["contract_sha256"],
            "",
            (source,),
            IPROX_LIMITS,
        )
        metadata_transport: list[Record] = []
        receipt["metadata_transport"] = metadata_transport
        signal.setitimer(signal.ITIMER_REAL, IPROX_LIMITS["timeout_seconds"])
        try:
            acquisition.download(source, target, batch, observations=metadata_transport)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        require(
            target.resolve() == target
            and target.is_file()
            and target.stat().st_size <= IPROX_LIMITS["max_object_bytes"],
            "iProX metadata file identity differs",
        )
        raw = target.read_bytes()
        receipt["metadata_response"] = {
            "request_url": IPROX_API_URL,
            "size_bytes": len(raw),
            "sha256": acquisition.digest(raw),
            "hash_meaning": "actual_metadata_response_bytes_not_original_file_content",
        }
        rows = parse_iprox_report(raw)
        receipt["declaration_projection_sha256"] = IPROX_DECLARATIONS_SHA256
        file_observations: list[Record] = []
        receipt["files"] = file_observations
        for row in rows:
            observation = iprox_header_observation(row)
            file_observations.append(observation)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                observation["failure_type"] = "TotalTimeBudget"
                continue
            signal.setitimer(
                signal.ITIMER_REAL, min(IPROX_LIMITS["head_timeout_seconds"], remaining)
            )
            try:
                head_iprox_object(row, observation)
            except TimeoutError:
                observation.update(status="held", failure_type="TimeoutError")
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        observations = cast(list[Record], receipt.get("files") or [])
        known: list[int] = [
            row["provider_declared_size_bytes"]
            for row in observations
            if row["status"] == "head_size_received"
        ]
        receipt["received_size_count"] = len(known)
        receipt["held_size_count"] = 33 - len(known)
        receipt["unattempted_file_count"] = 33 - sum(
            row["head_requests"] > 0 for row in observations
        )
        receipt["known_declared_bytes_sum"] = sum(known)
        receipt["exact_declared_original_bytes"] = sum(known) if len(known) == 33 else None
        receipt["head_requests"] = sum(row["head_requests"] for row in observations)
        receipt["metadata_and_head_elapsed_seconds"] = round(time.monotonic() - started, 6)
        receipt["metadata_get_requests"] = len(receipt.get("metadata_transport", []))


def iprox_main(args: argparse.Namespace) -> int:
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
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    run_attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    receipt: Record = {
        "schema_version": 1,
        "inventory_id": IPROX_INVENTORY_ID,
        "status": "failed",
        "source_revision": (
            args.source_revision if re.fullmatch(r"[0-9a-f]{40}", args.source_revision) else None
        ),
        "run_id": run_id if run_id.isdigit() else None,
        "run_attempt": run_attempt if run_attempt.isdigit() else None,
        "started_at_utc": datetime.now(UTC).isoformat(),
        "project": PROJECT,
        "provider_project": PROVIDER_PROJECT,
        "denominator_scope": "33 reviewed original HTTPS routes; separate XML unresolved",
        "expected_original_file_count": 33,
        "visible_ui_file_count": 34,
        "metadata_companion_count": 1,
        "metadata_companion_route": None,
        "current_repository_inventory_complete": False,
        "files": None,
        "received_size_count": 0,
        "held_size_count": 33,
        "exact_declared_original_bytes": None,
        "metadata_get_requests": 0,
        "head_requests": 0,
        "raw_files_downloaded": 0,
        "original_payload_bytes_read": 0,
        "raw_metadata_retained": False,
        "provider_file_paths_retained": False,
        "provider_names_contacts_and_descriptions_retained": False,
        "file_id_meaning": "SHA256_of_domain_separated_HTTPS_URI_not_file_content",
        "provider_checksums_verified_against_raw_bytes": False,
        "head_checksum_headers_qualified": False,
        "licence": "CC-BY-4.0",
        "source_rights_basis": IPROX_REVIEW_SHA256,
        "maximum_release_bytes": 4_000_000_000,
        "search_display_oversize_hold": True,
        "publication": False,
        "scientific_admission": False,
        "production_accepted": False,
        "complete_dataset_backup": False,
    }
    created = False
    try:
        require_iprox_source(ROOT, args.source_revision)
        receipt["source_identity"] = iprox_source_identity(ROOT)
        work = new_external(work)
        work.mkdir(mode=0o700)
        created = True
        require(work.resolve() == work and not work.is_symlink(), "work directory identity differs")
        receive_iprox_headers(work, receipt)
        require_iprox_source(ROOT, args.source_revision)
        receipt["status"] = (
            "metadata_headers_received"
            if receipt["received_size_count"] == 33
            else "metadata_headers_partial"
        )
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
    return 0 if receipt["status"] == "metadata_headers_received" else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--inspect-iprox-file-headers", action="store_true")
    args = parser.parse_args(argv)
    if args.inspect_iprox_file_headers:
        return iprox_main(args)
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
