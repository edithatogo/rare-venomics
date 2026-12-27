#!/usr/bin/env python3
"""Receive fixed metadata and separately selected bounded original measurements."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from typing import Any, cast
from urllib.parse import quote, urlsplit

import acquisition_batch as acquisition
import bronze_study_check as study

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

MASSIVE_DIRECTORY = "research/qualification/massive-source-metadata-2026-12-27"
MASSIVE_CONTRACT_PATH = MASSIVE_DIRECTORY + "/contract.json"
MASSIVE_REVIEW_PATH = MASSIVE_DIRECTORY + "/source-review.json"
MASSIVE_TERMS_PATH = DIRECTORY + "/repository-terms-2026-12-26.json"
MASSIVE_INVENTORY_ID = "massive-fixed-file-metadata-2026-12-27"
MASSIVE_CONTRACT_SHA256 = "ee430f901560a0d0a7760f74ed04b8468c0950d007e775f7fd2ee50e6b0a7975"
MASSIVE_EXTRA_CODE = (MASSIVE_CONTRACT_PATH, MASSIVE_REVIEW_PATH, MASSIVE_TERMS_PATH)
MASSIVE_LIMITS = {
    "max_object_bytes": 2 * 1024 * 1024,
    "timeout_seconds": 60,
    "total_timeout_seconds": 150,
    "retries": 0,
    "max_html_tags": 8192,
    "max_inline_scripts": 64,
    "max_field_chars": 1024,
    "max_receipt_bytes": 1024 * 1024,
    "reserve_bytes": 2_000_000_000,
}
MASSIVE_FIXED_PAGES = (
    ("PXD057613", "MSV000096324", "784bb70064bc4bb4884f8a402f77df6f"),
    ("PMC9503785", "MSV000089455", "55fe141b463a49e6859c879dccf1f6f5"),
)
MASSIVE_ROW_KEYS = {
    "last_used_millis",
    "size_MB",
    "descendant_files",
    "size",
    "attachment",
    "file_descriptor",
    "last_used",
    "name",
    "collection",
    "relative_path",
    "type",
}


IPROX_PMC_DIRECTORY = "research/qualification/iprox-pmc13480627-metadata-2026-12-27"
IPROX_PMC_CONTRACT_PATH = IPROX_PMC_DIRECTORY + "/contract.json"
IPROX_PMC_REVIEW_PATH = IPROX_PMC_DIRECTORY + "/source-review.json"
IPROX_PMC_TEST_PATH = "scripts/tests/test_iprox_pmc13480627_metadata.py"
IPROX_PMC_OBSERVATION_PATH = DIRECTORY + "/iprox-pmc13480627-source-review-2026-12-27.json"
IPROX_PMC_TERMS_PATH = DIRECTORY + "/repository-terms-2026-12-26.json"
IPROX_PMC_CONTRACT_SHA256 = "afe58e4f5339f44124c218c6de13e97cd9cd6b7219ac725a3456c1d8763520f6"
IPROX_PMC_OBSERVATION_SHA256 = "35d1756c0f6e6299ef77709929d7eaa24e5231b2775f7d6b9b183768b17371df"
IPROX_PMC_INVENTORY_ID = "iprox-pmc13480627-fixed-project-metadata-2026-12-27"
IPROX_PMC_API_URL = "https://www.iprox.cn/proxi/datasets/PXD080530"
IPROX_PMC_PROJECT_SHA256 = "71b26d799202f1e662a0200cb9a2fa3d73411fd8c3b4b6803e416358b80943b5"
IPROX_PMC_DECLARATIONS_SHA256 = "02037e167751dd54423ddf6c2231a36a3df8b6c708f18a8fcf6f854788c5d3b4"
IPROX_PMC_LIMITS = {
    "max_object_bytes": 1024 * 1024,
    "timeout_seconds": 60,
    "total_timeout_seconds": 90,
    "retries": 0,
    "max_receipt_bytes": 1024 * 1024,
    "reserve_bytes": 2_000_000_000,
}
IPROX_PMC_EXTRA_CODE = (
    IPROX_PMC_CONTRACT_PATH,
    IPROX_PMC_REVIEW_PATH,
    IPROX_PMC_TEST_PATH,
    IPROX_PMC_OBSERVATION_PATH,
    IPROX_PMC_TERMS_PATH,
)
IPROX_PMC_PROJECT_FIELDS = (
    "accession",
    "title",
    "datasetLink",
    "species",
    "instruments",
    "publications",
)
IPROX_PMC_TOP_LEVEL_KEYS = {
    *IPROX_PMC_PROJECT_FIELDS,
    "contacts",
    "summary",
    "modifications",
    "keywords",
    "dataFiles",
}

MASSIVE_ORIGINAL_DIRECTORY = "research/qualification/massive-known-originals-2026-12-27"
MASSIVE_ORIGINAL_CONTRACT_PATH = MASSIVE_ORIGINAL_DIRECTORY + "/contract.json"
MASSIVE_ORIGINAL_REVIEW_PATH = MASSIVE_ORIGINAL_DIRECTORY + "/source-review.json"
MASSIVE_ORIGINAL_TEST_PATH = "scripts/tests/test_massive_known_originals.py"
MASSIVE_ORIGINAL_INVENTORY_ID = "massive-seven-known-originals-2026-12-27"
MASSIVE_ORIGINAL_CONTRACT_SHA256 = (
    "ced3016e68e04b377390396437e5aea874ab9ce66508cc7b1fab39fe0f94bd11"
)
MASSIVE_ORIGINAL_SELECTION_SHA256 = (
    "82e25141d2435f38dbfd53907f548b60e7f4fc8981fc6d9599f5967e681d6dff"
)
MASSIVE_ORIGINAL_EXTRA_CODE = (
    MASSIVE_ORIGINAL_CONTRACT_PATH,
    MASSIVE_ORIGINAL_REVIEW_PATH,
    MASSIVE_ORIGINAL_TEST_PATH,
    "scripts/bronze_study_check.py",
    "scripts/pmc_supplement_members.py",
)
MASSIVE_ORIGINAL_LIMITS = {
    "max_object_bytes": 14_561_994,
    "timeout_seconds": 60,
    "total_timeout_seconds": 450,
    "retries": 0,
    "max_xml_bytes": 1_048_576,
    "max_xml_elements": 4096,
    "max_xml_attributes": 16_384,
    "max_receipt_bytes": 1_048_576,
    "reserve_bytes": 2_000_000_000,
}

IPROX_PMC_RESULT_DIRECTORY = "research/qualification/iprox-pmc13480627-result-head-2026-12-27"
IPROX_PMC_RESULT_CONTRACT_PATH = IPROX_PMC_RESULT_DIRECTORY + "/contract.json"
IPROX_PMC_RESULT_REVIEW_PATH = IPROX_PMC_RESULT_DIRECTORY + "/source-review.json"
IPROX_PMC_RESULT_TEST_PATH = "scripts/tests/test_iprox_pmc13480627_result_head.py"
IPROX_PMC_RESULT_INVENTORY_ID = "iprox-pmc13480627-single-result-head-2026-12-27"
IPROX_PMC_RESULT_CONTRACT_SHA256 = (
    "de2088c740ee057af6fc2e3e31df63adbeb226356c3965fae4ef22f45592d095"
)
IPROX_PMC_RESULT_URI = "https://download.iprox.org/IPX0018067000/IPX0018067004/result.zip"
IPROX_PMC_RESULT_URI_SHA256 = "fbf89e0a526f3869b04dcf2da0d64c3b2758af9fddb88fde391e0dee472fc2f4"
IPROX_PMC_RESULT_FILE_ID = "c0a143defc08c6342034fe8b4cf80d6cea9759bb4e66b817209f1f93e641a4a9"
IPROX_PMC_RESULT_EXTRA_CODE = (
    IPROX_PMC_RESULT_CONTRACT_PATH,
    IPROX_PMC_RESULT_REVIEW_PATH,
    IPROX_PMC_RESULT_TEST_PATH,
)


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


def iprox_transport_diagnostic(error: OSError) -> Record:
    """Project typed transport causes without copying exception text."""
    reason: object = error.reason if isinstance(error, urllib.error.URLError) else error
    category = "unknown"
    namespace: str | None = None
    code: int | None = None
    if isinstance(reason, socket.gaierror):
        category, namespace = "dns", "gai_errno"
    elif isinstance(reason, TimeoutError):
        category, namespace = "timeout", "os_errno"
    elif isinstance(reason, ssl.SSLCertVerificationError):
        category, namespace = "tls_certificate", "ssl_errno"
    elif isinstance(reason, ssl.SSLError):
        category, namespace = "tls", "ssl_errno"
    elif isinstance(reason, OSError):
        category, namespace = "os_error", "os_errno"
    if isinstance(reason, OSError):
        number = reason.errno
        if type(number) is int and -(2**31) <= number <= 2**31 - 1:
            code = number
    return {
        "category": category,
        "code_namespace": namespace if code is not None else None,
        "code": code,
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
        if isinstance(error, OSError):
            observation["transport_failure"] = iprox_transport_diagnostic(error)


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


def load_massive_contract(root: Path) -> Record:
    contract = acquisition.record(
        acquisition.local_path(root, MASSIVE_CONTRACT_PATH),
        expected_digest=MASSIVE_CONTRACT_SHA256,
    )
    require(
        contract.get("schema_version") == 1
        and contract.get("inventory_id") == MASSIVE_INVENTORY_ID
        and contract["spec"]["limits"] == MASSIVE_LIMITS,
        "fixed MassIVE metadata contract differs",
    )
    sources = contract["spec"]["sources"]
    require(
        len(sources) == 2
        and tuple(
            (row["source_id"], row["provider_id"], row["provider_task"]) for row in sources
        )
        == MASSIVE_FIXED_PAGES,
        "fixed MassIVE page selection differs",
    )
    for row in sources:
        require(
            row["metadata_url"]
            == "https://massive.ucsd.edu/ProteoSAFe/dataset_files.jsp?task="
            + row["provider_task"],
            "fixed MassIVE metadata route differs",
        )
    return contract


def massive_source_identity(root: Path) -> Record:
    identity = source_identity(root)
    contract = load_massive_contract(root)
    expected = {row["path"]: row["sha256"] for row in contract["upstream_bindings"]}
    require(set(expected) == {MASSIVE_TERMS_PATH, INPUT_PATH}, "MassIVE bindings differ")
    terms = acquisition.record(
        acquisition.local_path(root, MASSIVE_TERMS_PATH),
        expected_digest=expected[MASSIVE_TERMS_PATH],
    )
    catalogue = acquisition.record(
        acquisition.local_path(root, INPUT_PATH), expected_digest=expected[INPUT_PATH]
    )
    for selected in contract["spec"]["sources"]:
        rights_rows = [
            row
            for row in terms["massive"]["records"]
            if row["source_id"] == selected["source_id"]
        ]
        catalogue_rows = [
            row for row in catalogue["records"] if row["source_id"] == selected["source_id"]
        ]
        require(len(rights_rows) == len(catalogue_rows) == 1, "MassIVE source membership differs")
        rights, source = rights_rows[0], catalogue_rows[0]
        require(
            rights["alias"] == selected["provider_id"]
            and rights["matched_public_record"] is True
            and rights["provider_label"] == selected["project_license"] == "CC0 1.0"
            and rights["provider_project_observation"]["response_hash"]
            == selected["prior_project_response_sha256"]
            and rights["listing"]["projection_sha256"]
            == selected["prior_listing_projection_sha256"]
            and selected["provider_id"] in source["accessions"]
            and source["human_clinical_source"] is selected["human_clinical_source"] is False
            and source["cohort_class"] == selected["cohort_class"],
            "MassIVE public nonhuman source review differs",
        )
        retained = [
            {key: row[key] for key in ("opaque_id", "collection_id", "declared_bytes")}
            for row in rights["listing"]["files"]
        ]
        frozen = [
            {key: row[key] for key in ("opaque_id", "collection_id", "declared_bytes")}
            for row in selected["files"]
        ]
        require(retained == frozen, "MassIVE retained opaque membership differs")
    for name in MASSIVE_EXTRA_CODE:
        path = acquisition.local_path(root, name)
        require(path.is_file() and path.stat().st_size <= 4 * 1024 * 1024, "source file differs")
        raw = path.read_bytes()
        identity["files"].append(
            {"path": name, "sha256": acquisition.digest(raw), "size_bytes": len(raw)}
        )
    identity["announcement_contract_sha256"] = identity["contract_sha256"]
    identity["contract_sha256"] = MASSIVE_CONTRACT_SHA256
    identity["retained_terms_sha256"] = expected[MASSIVE_TERMS_PATH]
    return identity


def require_massive_source(root: Path, revision: str) -> None:
    require_source(root, revision)
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *MASSIVE_EXTRA_CODE],
        check=True,
        capture_output=True,
        timeout=30,
    )


class MassiveMetadataHTML(HTMLParser):
    """Collect bounded public metadata text without evaluating embedded scripts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags = 0
        self.script_open = False
        self.capture_script = False
        self.script_parts: list[str] = []
        self.scripts: list[str] = []
        self.heading_open = False
        self.heading_parts: list[str] = []
        self.headings: list[str] = []
        self.ftp_values: list[str | None] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags += 1
        require(self.tags <= MASSIVE_LIMITS["max_html_tags"], "MassIVE HTML tag budget exceeded")
        attributes = dict(attrs)
        if tag == "script":
            require(not self.script_open, "nested MassIVE script element")
            self.script_open = True
            self.capture_script = "src" not in attributes
            self.script_parts = []
        elif tag == "h1":
            require(not self.heading_open, "nested MassIVE heading")
            self.heading_open = True
            self.heading_parts = []
        elif tag == "input" and attributes.get("id") == "ftpLink":
            require(len(attributes) == len(attrs), "duplicate MassIVE identity attributes")
            self.ftp_values.append(attributes.get("value"))

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self.script_open:
            if self.capture_script:
                self.scripts.append("".join(self.script_parts))
                require(
                    len(self.scripts) <= MASSIVE_LIMITS["max_inline_scripts"],
                    "MassIVE script budget exceeded",
                )
            self.script_open = False
            self.capture_script = False
            self.script_parts = []
        elif tag == "h1" and self.heading_open:
            self.headings.append(" ".join("".join(self.heading_parts).split()))
            self.heading_open = False
            self.heading_parts = []

    def handle_data(self, data: str) -> None:
        if self.script_open and self.capture_script:
            self.script_parts.append(data)
        elif self.heading_open:
            self.heading_parts.append(data)


def massive_json_pairs(pairs: list[tuple[str, Any]]) -> Record:
    result: Record = {}
    for key, value in pairs:
        require(key not in result, "duplicate MassIVE JSON field")
        result[key] = value
    return result


def massive_json_constant(_value: str) -> None:
    raise ValueError("nonfinite MassIVE JSON value")


def massive_opaque(domain: str, provider: str, label: str) -> str:
    return acquisition.digest((domain + "\0" + provider + "\0" + label).encode("utf-8"))


def parse_massive_report(raw: bytes, selected: Record, spec: Record) -> Record:
    require(
        0 < len(raw) <= MASSIVE_LIMITS["max_object_bytes"],
        "MassIVE metadata byte budget differs",
    )
    page = MassiveMetadataHTML()
    page.feed(raw.decode("utf-8"))
    page.close()
    require(
        not page.script_open
        and not page.heading_open
        and page.headings == [f"MassIVE {selected['provider_id']} Files"]
        and page.ftp_values == [selected["ftp_root"]],
        "MassIVE public page identity differs",
    )
    assignments: list[tuple[str, int]] = []
    renderers: list[str] = []
    for script in page.scripts:
        assignments.extend(
            (script, match.end())
            for match in re.finditer(r"(?m)^[ \t]*var dataset_files\s*=\s*", script)
        )
        renderers.extend(
            re.findall(
                r"var downloadColumnHandler\s*=\s*\{[\s\S]*?filter:\s*plainFilter\s*\};",
                script,
            )
        )
    require(len(assignments) == len(renderers) == 1, "MassIVE metadata literal is ambiguous")
    renderer = "\n".join(
        line.strip() for line in renderers[0].replace("\r\n", "\n").split("\n")
    ).strip()
    require(
        acquisition.digest(renderer.encode("utf-8")) == spec["renderer_sha256"],
        "MassIVE public route renderer differs",
    )
    script, offset = assignments[0]
    value: object
    value, end = json.JSONDecoder(
        object_pairs_hook=massive_json_pairs, parse_constant=massive_json_constant
    ).raw_decode(script, offset)
    require(script[end:].lstrip().startswith(";"), "MassIVE metadata literal is incomplete")
    require(isinstance(value, dict), "MassIVE metadata object differs")
    table = cast(Record, value)
    require(
        set(table)
        == {"compliance_threshold", "total_rows", "inactive_threshold", "source", "row_data"}
        and table["source"] == "ProteoSAFe"
        and type(table["total_rows"]) is int
        and table["total_rows"] == selected["expected_file_count"],
        "MassIVE metadata count or schema differs",
    )
    for key in ("compliance_threshold", "inactive_threshold"):
        require(
            isinstance(table[key], str)
            and len(table[key]) <= MASSIVE_LIMITS["max_field_chars"],
            "MassIVE metadata threshold differs",
        )
    raw_rows: object = table["row_data"]
    require(isinstance(raw_rows, list), "MassIVE metadata rows differ")
    rows = cast(list[object], raw_rows)
    require(len(rows) == table["total_rows"], "MassIVE metadata row count differs")
    projected: list[Record] = []
    seen: set[str] = set()
    categories: dict[str, int] = {}
    for value in rows:
        require(isinstance(value, dict), "MassIVE metadata row differs")
        row = cast(Record, value)
        require(set(row) == MASSIVE_ROW_KEYS, "MassIVE row schema differs")
        for key in ("file_descriptor", "name", "relative_path", "collection", "last_used"):
            require(
                isinstance(row[key], str)
                and 0 < len(row[key]) <= MASSIVE_LIMITS["max_field_chars"]
                and not any(ord(char) < 32 for char in row[key]),
                "MassIVE metadata text differs",
            )
        require(
            row["type"] == "File"
            and row["attachment"] == ""
            and type(row["descendant_files"]) is int
            and row["descendant_files"] == 0
            and type(row["size"]) is int
            and row["size"] > 0
            and type(row["last_used_millis"]) is int
            and row["last_used_millis"] >= 0
            and type(row["size_MB"]) in (int, float)
            and math.isfinite(row["size_MB"])
            and row["size_MB"] >= 0,
            "MassIVE file declaration differs",
        )
        name, relative, collection = row["name"], row["relative_path"], row["collection"]
        require(
            re.fullmatch(r"[A-Za-z0-9_.-]{1,256}", name) is not None
            and all(
                re.fullmatch(r"[A-Za-z0-9_.-]+", part) is not None and part not in (".", "..")
                for part in relative.split("/")
            )
            and relative.split("/")[0] == collection
            and name not in (".", "..")
            and row["file_descriptor"] == f"f.{selected['provider_id']}/{relative}/{name}",
            "MassIVE file namespace differs",
        )
        descriptor = row["file_descriptor"]
        opaque = massive_opaque("massive-listed-file", selected["provider_id"], descriptor)
        require(opaque not in seen, "duplicate MassIVE file identity")
        seen.add(opaque)
        categories[collection] = categories.get(collection, 0) + 1
        route = None
        if row["size"] <= spec["provider_web_download_limit_bytes"]:
            route = (
                "https://massive.ucsd.edu/ProteoSAFe/DownloadResultFile?file="
                + quote(descriptor, safe="~()*!.'-")
                + "&forceDownload=true"
            )
        projected.append(
            {
                "opaque_id": opaque,
                "collection_id": massive_opaque(
                    "massive-collection", selected["provider_id"], collection
                ),
                "collection": collection,
                "declared_bytes": row["size"],
                "filename_sha256": acquisition.digest(name.encode("utf-8")),
                "relative_path_sha256": acquisition.digest(relative.encode("utf-8")),
                "https_route_sha256": (
                    acquisition.digest(route.encode("utf-8")) if route is not None else None
                ),
            }
        )
    projected.sort(key=lambda item: item["opaque_id"])
    declared_bytes = sum(row["declared_bytes"] for row in projected)
    https_count = sum(row["https_route_sha256"] is not None for row in projected)
    require(
        projected == selected["files"]
        and categories == selected["category_counts"]
        and declared_bytes == selected["expected_declared_bytes"]
        and https_count == selected["expected_https_route_count"],
        "MassIVE complete opaque inventory differs",
    )
    files: list[Record] = []
    for row in projected:
        files.append(
            {
                **row,
                "provider_checksum": None,
                "provider_checksum_algorithm": None,
                "original_sha256": None,
                "transport_qualified": False,
                "contents_reviewed": False,
                "disclosure_approved": False,
                "publication": False,
                "https_route_status": (
                    "provider_renderer_route_metadata_only"
                    if row["https_route_sha256"] is not None
                    else "provider_renderer_has_no_https_route"
                ),
                "over_release_budget": row["declared_bytes"] > spec["maximum_release_bytes"],
            }
        )
    return {
        "declared_file_count": len(files),
        "declared_bytes": declared_bytes,
        "category_counts": categories,
        "opaque_inventory_sha256": acquisition.digest(canonical(projected)),
        "renderer_sha256": spec["renderer_sha256"],
        "https_route_count": https_count,
        "https_route_unresolved_count": len(files) - https_count,
        "over_release_budget_count": sum(row["over_release_budget"] for row in files),
        "files": files,
        "fixed_page_inventory_received": True,
        "provider_checksums_qualified": False,
        "raw_labels_retained": False,
        "full_source_backup_complete": False,
    }


def massive_timeout(_signum: int, _frame: object) -> None:
    raise TimeoutError("fixed MassIVE metadata time budget exceeded")


def receive_massive_metadata(
    work: Path,
    receipt: Record,
    contract: Record,
    *,
    original_routes: dict[str, tuple[str, str]] | None = None,
) -> None:
    require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), "existing timer is active")
    previous = signal.signal(signal.SIGALRM, massive_timeout)
    started = time.monotonic()
    deadline = started + MASSIVE_LIMITS["total_timeout_seconds"]
    observations: list[Record] = []
    receipt["records"] = observations
    try:
        for index, selected in enumerate(contract["spec"]["sources"]):
            item: Record = {
                "source_id": selected["source_id"],
                "provider_id": selected["provider_id"],
                "metadata_url": selected["metadata_url"],
                "status": "unattempted",
                "metadata_get_requests": 0,
                "head_requests": 0,
                "original_requests": 0,
                "metadata_transport": [],
                "metadata_response": None,
                "inventory": None,
                "raw_metadata_retained_after_page_cleanup": False,
                "project_licence_basis": "retained_individual_project_CC0_notice",
                "contents_reviewed": False,
                "disclosure_approved": False,
                "publication": False,
                "scientific_admission": False,
            }
            observations.append(item)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                item["failure_type"] = "TotalTimeBudget"
                continue
            target = work / f"massive-{index}.html"
            attempts: list[Record] = item["metadata_transport"]
            page_started = time.monotonic()
            signal.setitimer(signal.ITIMER_REAL, min(MASSIVE_LIMITS["timeout_seconds"], remaining))
            try:
                item["available_bytes_before_request"] = shutil.disk_usage(work).free
                require(
                    item["available_bytes_before_request"]
                    >= MASSIVE_LIMITS["reserve_bytes"] + MASSIVE_LIMITS["max_object_bytes"],
                    "MassIVE metadata disk budget differs",
                )
                source = acquisition.Source(
                    selected["provider_id"], target.name, selected["metadata_url"]
                )
                batch = acquisition.Batch(
                    MASSIVE_INVENTORY_ID,
                    "massive-fixed-metadata",
                    MASSIVE_CONTRACT_PATH,
                    receipt["source_identity"]["contract_sha256"],
                    "",
                    (source,),
                    MASSIVE_LIMITS,
                )
                item["status"] = "requested"
                acquisition.download(source, target, batch, observations=attempts)
                require(
                    target.resolve() == target
                    and not target.is_symlink()
                    and target.is_file()
                    and 0 < target.stat().st_size <= MASSIVE_LIMITS["max_object_bytes"],
                    "MassIVE metadata file identity differs",
                )
                raw = target.read_bytes()
                item["metadata_response"] = {
                    "status": 200,
                    "size_bytes": len(raw),
                    "sha256": acquisition.digest(raw),
                    "hash_meaning": "actual_received_HTTP_metadata_body_not_original_file_bytes",
                    "redirected": False,
                }
                item["inventory"] = parse_massive_report(raw, selected, contract["spec"])
                if original_routes is not None:
                    routes = massive_original_routes(raw, selected, contract["spec"])
                    require(not original_routes.keys() & routes.keys(), "duplicate original route")
                    original_routes.update(routes)
                item["status"] = "metadata_received"
            except Exception as error:
                item.update(status="held", failure_type=type(error).__name__)
                if isinstance(error, urllib.error.HTTPError):
                    item["http_status"] = error.code
                    error.close()
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
                item["elapsed_milliseconds"] = max(
                    0, int((time.monotonic() - page_started) * 1000)
                )
                item["metadata_get_requests"] = len(attempts)
                try:
                    target.unlink(missing_ok=True)
                except OSError:
                    item.update(status="held", cleanup_failed=True)
                item["raw_metadata_retained_after_page_cleanup"] = (
                    target.exists() or target.is_symlink()
                )
                if item["raw_metadata_retained_after_page_cleanup"]:
                    item.update(status="held", cleanup_failed=True)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        receipt["metadata_get_requests"] = sum(row["metadata_get_requests"] for row in observations)
        receipt["metadata_pages_received"] = sum(
            row["status"] == "metadata_received" for row in observations
        )
        receipt["unattempted_pages"] = 2 - sum(
            row["metadata_get_requests"] > 0 for row in observations
        )
        receipt["metadata_elapsed_seconds"] = round(time.monotonic() - started, 6)


def massive_main(args: argparse.Namespace) -> int:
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
        "inventory_id": MASSIVE_INVENTORY_ID,
        "status": "failed",
        "source_revision": (
            args.source_revision if re.fullmatch(r"[0-9a-f]{40}", args.source_revision) else None
        ),
        "run_id": run_id if run_id.isdigit() else None,
        "run_attempt": run_attempt if run_attempt.isdigit() else None,
        "started_at_utc": datetime.now(UTC).isoformat(),
        "denominator_scope": "two fixed MassIVE public file metadata pages",
        "expected_pages": 2,
        "expected_files": 27,
        "metadata_get_requests": 0,
        "metadata_pages_received": 0,
        "unattempted_pages": 2,
        "records": [],
        "head_requests": 0,
        "original_requests": 0,
        "original_payload_bytes_read": 0,
        "raw_metadata_retained": False,
        "provider_file_paths_retained": False,
        "provider_names_contacts_and_descriptions_retained": False,
        "provider_checksums_qualified": False,
        "route_metadata_is_transport_qualification": False,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "scientific_admission": False,
        "production_accepted": False,
        "complete_dataset_backup": False,
        "oversize_original_hold_preserved": True,
    }
    created = False
    try:
        require_massive_source(ROOT, args.source_revision)
        contract = load_massive_contract(ROOT)
        receipt["source_identity"] = massive_source_identity(ROOT)
        work = new_external(work)
        work.mkdir(mode=0o700)
        created = True
        require(work.resolve() == work and not work.is_symlink(), "work directory identity differs")
        receive_massive_metadata(work, receipt, contract)
        require_massive_source(ROOT, args.source_revision)
        receipt["status"] = (
            "metadata_inventory_received"
            if receipt["metadata_pages_received"] == 2
            else "metadata_inventory_partial"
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
    return 0 if receipt["status"] == "metadata_inventory_received" else 1


def load_iprox_pmc_contract(root: Path) -> Record:
    contract = acquisition.record(
        acquisition.local_path(root, IPROX_PMC_CONTRACT_PATH),
        expected_digest=IPROX_PMC_CONTRACT_SHA256,
    )
    spec = contract.get("spec")
    require(isinstance(spec, dict), "fixed iProX project contract differs")
    spec = cast(Record, spec)
    require(
        contract.get("schema_version") == 1
        and type(contract.get("schema_version")) is int
        and contract.get("inventory_id") == IPROX_PMC_INVENTORY_ID
        and spec.get("source_id") == "PMC13480627"
        and spec.get("project") == "PXD080530"
        and spec.get("provider_project") == "IPX0018067000"
        and spec.get("provider_subproject") == "IPX0018067004"
        and spec.get("metadata_url") == IPROX_PMC_API_URL
        and spec.get("metadata_method") == "GET"
        and spec.get("original_requests") is False
        and spec.get("original_headers") is False
        and spec.get("redirects") is False
        and spec.get("project_projection_fields") == list(IPROX_PMC_PROJECT_FIELDS)
        and spec.get("project_projection_sha256") == IPROX_PMC_PROJECT_SHA256
        and spec.get("declaration_projection_sha256") == IPROX_PMC_DECLARATIONS_SHA256
        and spec.get("declared_file_count") == 2
        and spec.get("declared_category_counts") == {"RAW": 1, "SEARCH": 1}
        and spec.get("displayed_ui_file_count") == 3
        and spec.get("unbound_ui_xml_count") == 1
        and spec.get("limits") == IPROX_PMC_LIMITS,
        "fixed iProX project contract differs",
    )
    return contract


def iprox_pmc_source_identity(root: Path) -> Record:
    identity = source_identity(root)
    contract = load_iprox_pmc_contract(root)
    expected = {row["path"]: row["sha256"] for row in contract["upstream_bindings"]}
    require(
        set(expected) == {INPUT_PATH, IPROX_PMC_OBSERVATION_PATH, IPROX_PMC_TERMS_PATH}
        and expected[IPROX_PMC_OBSERVATION_PATH] == IPROX_PMC_OBSERVATION_SHA256,
        "iProX project upstream bindings differ",
    )
    catalogue = acquisition.record(
        acquisition.local_path(root, INPUT_PATH), expected_digest=expected[INPUT_PATH]
    )
    observation = acquisition.record(
        acquisition.local_path(root, IPROX_PMC_OBSERVATION_PATH),
        expected_digest=expected[IPROX_PMC_OBSERVATION_PATH],
    )
    terms = acquisition.record(
        acquisition.local_path(root, IPROX_PMC_TERMS_PATH),
        expected_digest=expected[IPROX_PMC_TERMS_PATH],
    )
    selected = [row for row in catalogue["records"] if row["source_id"] == "PMC13480627"]
    prior = [row for row in terms["iprox"]["projects"] if row["source_id"] == "PMC13480627"]
    require(
        len(selected) == len(prior) == 1
        and selected[0]["accessions"] == ["IPX0018067000"]
        and selected[0]["human_clinical_source"] is False
        and selected[0]["cohort_class"] == "venom_only_with_animal_pathology"
        and prior[0]["alias"] == "IPX0018067000"
        and observation["source_id"] == "PMC13480627"
        and observation["reported_accession"] == "IPX0018067000"
        and observation["observed_proteomexchange_accession"] == "PXD080530"
        and observation["project"]["accession"] == "IPX0018067000"
        and observation["project"]["subproject"]["accession"] == "IPX0018067004"
        and observation["project"]["access"] == "Public"
        and observation["project"]["subproject"]["access"] == "Public"
        and observation["project"]["submission_display"][:10] == "2026-07-03"
        and observation["classification"]["human_clinical_source"] is False
        and observation["classification"]["instrument_discrepancy"] is True
        and observation["dataset_rights"]["applicable_policy"] == "CC0"
        and observation["dataset_rights"]["submission_cutoff"] == "2023-03-23"
        and observation["dataset_rights"]["original_file_release_approved"] is False
        and observation["displayed_inventory"]["displayed_count"] == 3
        and observation["displayed_inventory"]["source_inventory_complete"] is False,
        "iProX public project observation differs",
    )
    for name in IPROX_PMC_EXTRA_CODE:
        path = acquisition.local_path(root, name)
        require(path.is_file() and path.stat().st_size <= 4 * 1024 * 1024, "source file differs")
        raw = path.read_bytes()
        identity["files"].append(
            {"path": name, "sha256": acquisition.digest(raw), "size_bytes": len(raw)}
        )
    identity["announcement_contract_sha256"] = identity["contract_sha256"]
    identity["contract_sha256"] = IPROX_PMC_CONTRACT_SHA256
    identity["dated_source_observation_sha256"] = IPROX_PMC_OBSERVATION_SHA256
    return identity


def require_iprox_pmc_source(root: Path, revision: str) -> None:
    require_source(root, revision)
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *IPROX_PMC_EXTRA_CODE],
        check=True,
        capture_output=True,
        timeout=30,
    )


def parse_iprox_pmc_metadata(raw: bytes, contract: Record) -> Record:
    require(0 < len(raw) <= IPROX_PMC_LIMITS["max_object_bytes"], "iProX metadata budget differs")
    parsed: object = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=massive_json_pairs,
        parse_constant=massive_json_constant,
    )
    require(isinstance(parsed, dict), "iProX project metadata must be an object")
    value = cast(Record, parsed)
    require(set(value) == IPROX_PMC_TOP_LEVEL_KEYS, "iProX project metadata fields differ")
    projection: Record = {key: value[key] for key in IPROX_PMC_PROJECT_FIELDS}
    require(
        canonical(projection) == canonical(contract["spec"]["project_projection"])
        and acquisition.digest(canonical(projection)) == IPROX_PMC_PROJECT_SHA256,
        "iProX fixed nonhuman project identity differs",
    )
    raw_files: object = value["dataFiles"]
    require(isinstance(raw_files, list), "iProX file declarations must be a list")
    files = cast(list[object], raw_files)
    require(len(files) == 2, "iProX declaration count differs")
    validated: list[Record] = []
    for raw_row in files:
        require(isinstance(raw_row, dict), "iProX file declaration differs")
        row = cast(Record, raw_row)
        require(
            set(row) == {"accession", "name", "value"}
            and all(isinstance(row[key], str) for key in ("accession", "name", "value"))
            and row["accession"] in CATEGORIES
            and row["name"] == CATEGORIES[row["accession"]][0],
            "iProX file declaration differs",
        )
        validated.append(row)
    ordered = sorted(validated, key=lambda row: cast(str, row["value"]))
    require(
        len({row["value"] for row in ordered}) == 2
        and canonical(ordered) == canonical(contract["spec"]["declarations"])
        and acquisition.digest(canonical(ordered)) == IPROX_PMC_DECLARATIONS_SHA256,
        "iProX exact public declarations differ",
    )
    observations: list[Record] = []
    for row in ordered:
        category = CATEGORIES[row["accession"]][1]
        observations.append(
            {
                "file_id": massive_opaque(
                    "iprox-pmc13480627-declared-file-v1", "PXD080530", row["value"]
                ),
                "category": category,
                "provider_declared_size_bytes": None,
                "provider_checksum": None,
                "provider_checksum_algorithm": None,
                "observed_original_sha256": None,
                "original_requests": 0,
                "head_requests": 0,
                "original_bytes_verified": False,
                "disposition": (
                    "held_displayed_over_release_bound"
                    if category == "RAW"
                    else "exact_original_bytes_and_integrity_unknown"
                ),
            }
        )
    return {
        "project": "PXD080530",
        "provider_project": "IPX0018067000",
        "provider_subproject": "IPX0018067004",
        "project_projection_sha256": IPROX_PMC_PROJECT_SHA256,
        "declaration_projection_sha256": IPROX_PMC_DECLARATIONS_SHA256,
        "declaration_count": 2,
        "category_counts": {"RAW": 1, "SEARCH": 1},
        "files": observations,
        "displayed_ui_file_count": 3,
        "unbound_ui_xml_count": 1,
        "ui_xml_original_locator": None,
        "exact_declared_original_bytes": None,
        "provider_original_checksums_received": False,
        "metadata_response_provides_original_sizes": False,
        "current_repository_inventory_complete": False,
        "instrument_discrepancy_preserved": True,
        "article_supplements_selected": 0,
        "contents_reviewed": False,
        "publication": False,
        "scientific_admission": False,
    }


def receive_iprox_pmc_metadata(work: Path, receipt: Record, contract: Record) -> None:
    require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), "existing timer is active")
    previous = signal.signal(signal.SIGALRM, iprox_timeout)
    started = time.monotonic()
    deadline = started + IPROX_PMC_LIMITS["total_timeout_seconds"]
    target = work / "iprox-project-metadata.json"
    item: Record = {
        "status": "unattempted",
        "metadata_url": IPROX_PMC_API_URL,
        "metadata_transport": [],
        "metadata_response": None,
        "project_metadata": None,
        "raw_metadata_retained_after_page_cleanup": False,
    }
    receipt["metadata"] = item
    try:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("iProX metadata time budget exhausted")
        signal.setitimer(signal.ITIMER_REAL, min(IPROX_PMC_LIMITS["timeout_seconds"], remaining))
        item["available_bytes_before_request"] = shutil.disk_usage(work).free
        require(
            item["available_bytes_before_request"]
            >= IPROX_PMC_LIMITS["reserve_bytes"] + IPROX_PMC_LIMITS["max_object_bytes"],
            "iProX metadata disk budget differs",
        )
        source = acquisition.Source("PXD080530", target.name, IPROX_PMC_API_URL)
        batch = acquisition.Batch(
            IPROX_PMC_INVENTORY_ID,
            "iprox-pmc13480627-fixed-metadata",
            IPROX_PMC_CONTRACT_PATH,
            receipt["source_identity"]["contract_sha256"],
            "",
            (source,),
            IPROX_PMC_LIMITS,
        )
        item["status"] = "requested"
        acquisition.download(source, target, batch, observations=item["metadata_transport"])
        require(
            target.resolve() == target
            and not target.is_symlink()
            and target.is_file()
            and 0 < target.stat().st_size <= IPROX_PMC_LIMITS["max_object_bytes"],
            "iProX metadata file identity differs",
        )
        raw = target.read_bytes()
        item["metadata_response"] = {
            "status": 200,
            "size_bytes": len(raw),
            "sha256": acquisition.digest(raw),
            "hash_meaning": "actual_HTTP_metadata_body_not_original_file_content",
            "redirected": False,
        }
        item["project_metadata"] = parse_iprox_pmc_metadata(raw, contract)
        item["status"] = "metadata_received"
    except Exception as error:
        item.update(status="held", failure_type=type(error).__name__)
        if isinstance(error, urllib.error.HTTPError):
            item["http_status"] = error.code
            error.close()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        item["elapsed_milliseconds"] = max(0, int((time.monotonic() - started) * 1000))
        receipt["metadata_get_requests"] = len(item["metadata_transport"])
        try:
            target.unlink(missing_ok=True)
        except OSError:
            item.update(status="held", cleanup_failed=True)
        item["raw_metadata_retained_after_page_cleanup"] = target.exists() or target.is_symlink()
        if item["raw_metadata_retained_after_page_cleanup"]:
            item.update(status="held", cleanup_failed=True)


def iprox_pmc_main(args: argparse.Namespace) -> int:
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
        "inventory_id": IPROX_PMC_INVENTORY_ID,
        "status": "failed",
        "source_id": "PMC13480627",
        "source_revision": (
            args.source_revision if re.fullmatch(r"[0-9a-f]{40}", args.source_revision) else None
        ),
        "run_id": run_id if run_id.isdigit() else None,
        "run_attempt": run_attempt if run_attempt.isdigit() else None,
        "started_at_utc": datetime.now(UTC).isoformat(),
        "project": "PXD080530",
        "provider_project": "IPX0018067000",
        "provider_subproject": "IPX0018067004",
        "denominator_scope": "two fixed PROXI ZIP declarations; separate three-row UI observation",
        "expected_metadata_declarations": 2,
        "displayed_ui_file_count": 3,
        "current_repository_inventory_complete": False,
        "source_before_validated": False,
        "source_after_validated": False,
        "metadata": None,
        "metadata_get_requests": 0,
        "head_requests": 0,
        "original_requests": 0,
        "original_payload_bytes_read": 0,
        "raw_metadata_retained": False,
        "provider_file_paths_retained": False,
        "provider_names_contacts_and_descriptions_retained": False,
        "file_id_meaning": "domain_separated_declared_locator_identity_not_file_content",
        "reviewed_dataset_licence_basis": "CC0",
        "dataset_licence_basis": "dated_project_submission_and_policy_review",
        "dated_source_observation_sha256": IPROX_PMC_OBSERVATION_SHA256,
        "provider_licence_field_received": False,
        "exact_declared_original_bytes": None,
        "provider_checksums_qualified": False,
        "instrument_discrepancy_preserved": True,
        "raw_original_oversize_hold_preserved": True,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "scientific_admission": False,
        "production_accepted": False,
        "complete_dataset_backup": False,
    }
    created = False
    try:
        require_iprox_pmc_source(ROOT, args.source_revision)
        receipt["source_before_validated"] = True
        contract = load_iprox_pmc_contract(ROOT)
        receipt["source_identity"] = iprox_pmc_source_identity(ROOT)
        work = new_external(work)
        work.mkdir(mode=0o700)
        created = True
        require(work.resolve() == work and not work.is_symlink(), "work directory identity differs")
        receive_iprox_pmc_metadata(work, receipt, contract)
        require_iprox_pmc_source(ROOT, args.source_revision)
        receipt["source_after_validated"] = True
        receipt["status"] = (
            "project_metadata_received"
            if receipt["metadata"]["status"] == "metadata_received"
            else "project_metadata_held"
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
    return 0 if receipt["status"] == "project_metadata_received" else 1


def load_massive_original_contract(root: Path) -> Record:
    contract = acquisition.record(
        acquisition.local_path(root, MASSIVE_ORIGINAL_CONTRACT_PATH),
        expected_digest=MASSIVE_ORIGINAL_CONTRACT_SHA256,
    )
    value = contract.get("spec")
    require(isinstance(value, dict), "fixed MassIVE original contract differs")
    spec = cast(Record, value)
    metadata = load_massive_contract(root)
    selected: list[Record] = []
    for source in metadata["spec"]["sources"]:
        for row in source["files"]:
            if row["https_route_sha256"] is not None:
                selected.append(
                    {
                        "source_id": source["source_id"],
                        "provider_id": source["provider_id"],
                        "opaque_id": row["opaque_id"],
                        "collection_id": row["collection_id"],
                        "collection": row["collection"],
                        "expected_bytes": row["declared_bytes"],
                        "https_route_sha256": row["https_route_sha256"],
                        "filename_sha256": row["filename_sha256"],
                        "relative_path_sha256": row["relative_path_sha256"],
                    }
                )
    require(
        type(contract.get("schema_version")) is int
        and contract["schema_version"] == 1
        and contract.get("inventory_id") == MASSIVE_ORIGINAL_INVENTORY_ID
        and spec.get("source_ids") == ["PXD057613", "PMC9503785"]
        and spec.get("provider_ids") == ["MSV000096324", "MSV000089455"]
        and spec.get("metadata_contract_path") == MASSIVE_CONTRACT_PATH
        and spec.get("metadata_contract_sha256") == MASSIVE_CONTRACT_SHA256
        and spec.get("complete_metadata_file_count") == 27
        and spec.get("metadata_request_count") == 2
        and spec.get("selection") == selected
        and len(selected) == spec.get("expected_original_count") == 7
        and sum(row["expected_bytes"] for row in selected)
        == spec.get("expected_original_bytes")
        == 20_062_108
        and acquisition.digest(canonical(selected))
        == spec.get("selection_sha256")
        == MASSIVE_ORIGINAL_SELECTION_SHA256
        and spec.get("limits") == MASSIVE_ORIGINAL_LIMITS
        and spec.get("redirects") is False
        and spec.get("range_requests") is False
        and spec.get("ftp_to_https_conversion") is False
        and spec.get("provider_native_checksums") is None
        and spec.get("provider_native_checksum_algorithm") is None
        and spec.get("publication") is False
        and spec.get("scientific_admission") is False
        and spec.get("disclosure_approved") is False,
        "fixed MassIVE original selection differs",
    )
    return contract


def massive_original_source_identity(root: Path) -> Record:
    identity = massive_source_identity(root)
    contract = load_massive_original_contract(root)
    expected = {row["path"]: row["sha256"] for row in contract["upstream_bindings"]}
    require(
        set(expected)
        == {MASSIVE_CONTRACT_PATH, MASSIVE_REVIEW_PATH, MASSIVE_TERMS_PATH, INPUT_PATH}
        and expected[MASSIVE_CONTRACT_PATH] == MASSIVE_CONTRACT_SHA256,
        "MassIVE original upstream bindings differ",
    )
    for name, digest in expected.items():
        acquisition.record(acquisition.local_path(root, name), expected_digest=digest)
    for name in MASSIVE_ORIGINAL_EXTRA_CODE:
        path = acquisition.local_path(root, name)
        require(path.is_file() and path.stat().st_size <= 4 * 1024 * 1024, "source file differs")
        raw = path.read_bytes()
        identity["files"].append(
            {"path": name, "sha256": acquisition.digest(raw), "size_bytes": len(raw)}
        )
    identity["originals_contract_sha256"] = MASSIVE_ORIGINAL_CONTRACT_SHA256
    identity["original_selection_sha256"] = MASSIVE_ORIGINAL_SELECTION_SHA256
    return identity


def require_massive_original_source(root: Path, revision: str) -> None:
    require_massive_source(root, revision)
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "ls-files",
            "--error-unmatch",
            "--",
            *MASSIVE_ORIGINAL_EXTRA_CODE,
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )


def massive_original_routes(
    raw: bytes, selected: Record, spec: Record
) -> dict[str, tuple[str, str]]:
    """Recover only pinned renderer routes after the complete public listing matches."""
    parse_massive_report(raw, selected, spec)
    page = MassiveMetadataHTML()
    page.feed(raw.decode("utf-8"))
    page.close()
    assignments = [
        (script, match.end())
        for script in page.scripts
        for match in re.finditer(r"(?m)^[ \t]*var dataset_files\s*=\s*", script)
    ]
    require(len(assignments) == 1, "MassIVE metadata literal is ambiguous")
    script, offset = assignments[0]
    value: object
    value, _ = json.JSONDecoder(
        object_pairs_hook=massive_json_pairs, parse_constant=massive_json_constant
    ).raw_decode(script, offset)
    require(isinstance(value, dict), "MassIVE metadata object differs")
    table = cast(Record, value)
    expected = {
        row["opaque_id"]: row
        for row in selected["files"]
        if row["https_route_sha256"] is not None
    }
    routes: dict[str, tuple[str, str]] = {}
    for row in table["row_data"]:
        opaque = massive_opaque(
            "massive-listed-file", selected["provider_id"], row["file_descriptor"]
        )
        if opaque not in expected:
            continue
        route = (
            "https://massive.ucsd.edu/ProteoSAFe/DownloadResultFile?file="
            + quote(row["file_descriptor"], safe="~()*!.'-")
            + "&forceDownload=true"
        )
        require(
            acquisition.digest(route.encode("utf-8")) == expected[opaque]["https_route_sha256"],
            "MassIVE original route differs",
        )
        routes[opaque] = (route, Path(row["name"]).suffix.lower())
    require(set(routes) == set(expected), "MassIVE original route membership differs")
    return routes


def inspect_massive_original(path: Path, kind: str) -> Record:
    """Keep bounded existing document indicators; never infer release clearance."""
    size = path.stat().st_size
    require(0 < size <= MASSIVE_ORIGINAL_LIMITS["max_object_bytes"], "original byte bound differs")
    result: Record = {
        "container": "opaque",
        "descriptor_format_supported": False,
        "contents_reviewed": False,
        "full_scientific_format_validated": False,
        "disclosure_approved": False,
        "publication": False,
    }
    if kind in {".xlsx", ".docx"}:
        result.update(
            container=kind,
            descriptor_format_supported=True,
            indicators=study.inspect_document(path, kind),
            additional_indicators=study.document_review(path, kind),
        )
    elif kind in {".csv", ".tsv", ".txt"}:
        result.update(
            container="text",
            descriptor_format_supported=True,
            indicators=study.markers(path.read_bytes()),
            additional_indicators=study.document_review(path, kind),
        )
    elif kind == ".zip":
        result.update(
            container="zip_directory",
            descriptor_format_supported=True,
            indicators=study.document_review(path, kind),
        )
    elif kind == ".xml":
        result.update(
            container="xml",
            descriptor_format_supported=True,
            xml_structure_parsed=False,
            xml_structure_valid=None,
        )
        if size > MASSIVE_ORIGINAL_LIMITS["max_xml_bytes"]:
            result["unparsed_reason"] = "xml_byte_bound"
            return result
        raw = path.read_bytes()
        result["indicators"] = study.markers(raw)
        if re.search(rb"(?i)<!\s*(?:DOCTYPE|ENTITY)\b", raw):
            result["unparsed_reason"] = "xml_declaration_not_supported"
            return result
        try:
            root = ET.fromstring(raw)
            elements = attributes = 0
            for element in root.iter():
                elements += 1
                attributes += len(element.attrib)
                if (
                    elements > MASSIVE_ORIGINAL_LIMITS["max_xml_elements"]
                    or attributes > MASSIVE_ORIGINAL_LIMITS["max_xml_attributes"]
                ):
                    result["unparsed_reason"] = "xml_structure_bound"
                    return result
            result.update(
                xml_structure_parsed=True,
                xml_structure_valid=True,
                xml_elements=elements,
                xml_attributes=attributes,
            )
        except (ET.ParseError, UnicodeError):
            result.update(xml_structure_valid=False, unparsed_reason="xml_parse_failed")
    return result


def receive_massive_originals(
    work: Path,
    receipt: Record,
    contract: Record,
    routes: dict[str, tuple[str, str]],
) -> None:
    selected: list[Record] = contract["spec"]["selection"]
    require(
        set(routes) == {row["opaque_id"] for row in selected}
        and all(
            acquisition.digest(routes[row["opaque_id"]][0].encode("utf-8"))
            == row["https_route_sha256"]
            for row in selected
        ),
        "MassIVE original routes are not the complete fixed selection",
    )
    require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), "existing timer is active")
    previous = signal.signal(signal.SIGALRM, massive_timeout)
    started = time.monotonic()
    deadline = started + MASSIVE_ORIGINAL_LIMITS["total_timeout_seconds"]
    rows: list[Record] = receipt["files"]
    try:
        for index, (pin, item) in enumerate(zip(selected, rows, strict=True)):
            target = work / f"massive-original-{index}.bin"
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                item["failure_type"] = "TotalTimeBudget"
                continue
            item_started = time.monotonic()
            signal.setitimer(
                signal.ITIMER_REAL, min(MASSIVE_ORIGINAL_LIMITS["timeout_seconds"], remaining)
            )
            try:
                available = shutil.disk_usage(work).free
                item["available_bytes_before_request"] = available
                require(
                    available >= MASSIVE_ORIGINAL_LIMITS["reserve_bytes"] + pin["expected_bytes"],
                    "MassIVE original disk budget differs",
                )
                route, kind = routes[pin["opaque_id"]]
                source = acquisition.Source(
                    pin["provider_id"], target.name, route, expected_bytes=pin["expected_bytes"]
                )
                batch = acquisition.Batch(
                    MASSIVE_ORIGINAL_INVENTORY_ID,
                    "fixed-massive-known-original",
                    MASSIVE_ORIGINAL_CONTRACT_PATH,
                    receipt["source_identity"]["originals_contract_sha256"],
                    "",
                    (source,),
                    MASSIVE_ORIGINAL_LIMITS,
                )
                item["status"] = "requested"
                acquisition.download(source, target, batch, observations=item["transport"])
                require(
                    target.resolve() == target and not target.is_symlink() and target.is_file(),
                    "MassIVE original file identity differs",
                )
                item["response_status"] = 200
                item["observed_bytes"] = target.stat().st_size
                with target.open("rb") as stream:
                    item["observed_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
                require(
                    item["observed_bytes"] == pin["expected_bytes"]
                    and 0 < item["observed_bytes"] <= MASSIVE_ORIGINAL_LIMITS["max_object_bytes"],
                    "MassIVE original length differs",
                )
                item["exact_declared_size_matched"] = True
                item["document_indicators"] = inspect_massive_original(target, kind)
                item["status"] = "byte_qualified"
            except Exception as error:
                item.update(status="held", failure_type=type(error).__name__)
                if isinstance(error, urllib.error.HTTPError):
                    item["response_status"] = error.code
                    error.close()
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
                item["elapsed_milliseconds"] = max(0, int((time.monotonic() - item_started) * 1000))
                try:
                    target.unlink(missing_ok=True)
                except OSError:
                    item.update(status="held", cleanup_failed=True)
                item["original_retained_after_object_cleanup"] = (
                    target.exists() or target.is_symlink()
                )
                if item["original_retained_after_object_cleanup"]:
                    item.update(status="held", cleanup_failed=True)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        receipt["original_requests"] = sum(len(row["transport"]) for row in rows)
        receipt["unattempted_originals"] = sum(not row["transport"] for row in rows)
        receipt["byte_qualified_count"] = sum(row["status"] == "byte_qualified" for row in rows)
        receipt["byte_qualified_bytes"] = sum(
            row["observed_bytes"] for row in rows if row["status"] == "byte_qualified"
        )
        receipt["original_payload_bytes_read"] = sum(
            attempt["received_bytes"] for row in rows for attempt in row["transport"]
        )
        receipt["original_elapsed_seconds"] = round(time.monotonic() - started, 6)


def massive_original_main(args: argparse.Namespace) -> int:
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
        "inventory_id": MASSIVE_ORIGINAL_INVENTORY_ID,
        "status": "failed",
        "source_revision": (
            args.source_revision if re.fullmatch(r"[0-9a-f]{40}", args.source_revision) else None
        ),
        "run_id": run_id if run_id.isdigit() else None,
        "run_attempt": run_attempt if run_attempt.isdigit() else None,
        "started_at_utc": datetime.now(UTC).isoformat(),
        "denominator_scope": (
            "seven fixed HTTPS-linked originals within two complete metadata pages"
        ),
        "expected_metadata_pages": 2,
        "expected_metadata_files": 27,
        "expected_originals": 7,
        "expected_original_bytes": 20_062_108,
        "metadata_get_requests": 0,
        "metadata_pages_received": 0,
        "unattempted_pages": 2,
        "records": [],
        "files": [],
        "head_requests": 0,
        "original_requests": 0,
        "unattempted_originals": 7,
        "original_payload_bytes_read": 0,
        "byte_qualified_count": 0,
        "byte_qualified_bytes": 0,
        "raw_metadata_retained": False,
        "raw_originals_retained": False,
        "provider_file_paths_retained": False,
        "provider_names_contacts_and_descriptions_retained": False,
        "provider_checksums_qualified": False,
        "provider_checksum_algorithm": None,
        "source_before_validated": False,
        "source_after_validated": False,
        "project_licence_basis": "retained_individual_project_CC0_notice",
        "oversize_and_unlinked_original_holds_preserved": True,
        "file_specific_disclosure_review_required": True,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "scientific_admission": False,
        "production_accepted": False,
        "complete_dataset_backup": False,
    }
    created = False
    try:
        require_massive_original_source(ROOT, args.source_revision)
        receipt["source_before_validated"] = True
        contract = load_massive_original_contract(ROOT)
        metadata = load_massive_contract(ROOT)
        receipt["source_identity"] = massive_original_source_identity(ROOT)
        receipt["files"] = [
            {
                "source_id": row["source_id"],
                "provider_id": row["provider_id"],
                "opaque_id": row["opaque_id"],
                "collection_id": row["collection_id"],
                "collection": row["collection"],
                "declared_bytes": row["expected_bytes"],
                "https_route_sha256": row["https_route_sha256"],
                "status": "unattempted",
                "transport": [],
                "response_status": None,
                "observed_bytes": None,
                "observed_sha256": None,
                "exact_declared_size_matched": False,
                "provider_checksum": None,
                "provider_checksum_algorithm": None,
                "provider_integrity_verified": False,
                "document_indicators": None,
                "original_retained_after_object_cleanup": False,
                "contents_reviewed": False,
                "disclosure_approved": False,
                "publication": False,
                "scientific_admission": False,
            }
            for row in contract["spec"]["selection"]
        ]
        work = new_external(work)
        work.mkdir(mode=0o700)
        created = True
        require(work.resolve() == work and not work.is_symlink(), "work directory identity differs")
        routes: dict[str, tuple[str, str]] = {}
        receive_massive_metadata(work, receipt, metadata, original_routes=routes)
        if receipt["metadata_pages_received"] == 2:
            receive_massive_originals(work, receipt, contract, routes)
        else:
            for item in receipt["files"]:
                item["failure_type"] = "MetadataNotReceived"
        require_massive_original_source(ROOT, args.source_revision)
        receipt["source_after_validated"] = True
        receipt["status"] = (
            "known_original_bytes_received"
            if receipt["metadata_pages_received"] == 2 and receipt["byte_qualified_count"] == 7
            else "known_original_bytes_partial"
        )
    except Exception as error:
        receipt.update(status="failed", failure_type=type(error).__name__)
    finally:
        if created:
            try:
                shutil.rmtree(work)
            except OSError:
                receipt.update(status="failed", cleanup_failed=True)
            retained = work.exists() or work.is_symlink()
            receipt["raw_metadata_retained"] = retained
            receipt["raw_originals_retained"] = retained
            if retained:
                receipt.update(status="failed", cleanup_failed=True)
        receipt["completed_at_utc"] = datetime.now(UTC).isoformat()
    try:
        write_receipt(destination, receipt)
    except (OSError, ValueError):
        return 1
    return 0 if receipt["status"] == "known_original_bytes_received" else 1


def load_iprox_pmc_result_contract(root: Path) -> Record:
    contract = acquisition.record(
        acquisition.local_path(root, IPROX_PMC_RESULT_CONTRACT_PATH),
        expected_digest=IPROX_PMC_RESULT_CONTRACT_SHA256,
    )
    metadata = load_iprox_pmc_contract(root)
    value = contract.get("spec")
    require(isinstance(value, dict), "fixed iProX result HEAD contract differs")
    spec = cast(Record, value)
    selected = [
        row for row in metadata["spec"]["declarations"] if row["accession"] == "MS:1002849"
    ]
    require(
        type(contract.get("schema_version")) is int
        and contract["schema_version"] == 1
        and contract.get("inventory_id") == IPROX_PMC_RESULT_INVENTORY_ID
        and spec.get("source_id") == "PMC13480627"
        and spec.get("project") == "PXD080530"
        and spec.get("provider_project") == "IPX0018067000"
        and spec.get("provider_subproject") == "IPX0018067004"
        and spec.get("metadata_url") == IPROX_PMC_API_URL
        and spec.get("metadata_contract_path") == IPROX_PMC_CONTRACT_PATH
        and spec.get("metadata_contract_sha256") == IPROX_PMC_CONTRACT_SHA256
        and spec.get("metadata_project_projection_sha256") == IPROX_PMC_PROJECT_SHA256
        and spec.get("metadata_declaration_projection_sha256") == IPROX_PMC_DECLARATIONS_SHA256
        and spec.get("metadata_declared_file_count") == 2
        and len(selected) == 1
        and spec.get("selected_declaration") == selected[0]
        and selected[0]["value"] == IPROX_PMC_RESULT_URI
        and acquisition.digest(IPROX_PMC_RESULT_URI.encode())
        == spec.get("selected_locator_sha256")
        == IPROX_PMC_RESULT_URI_SHA256
        and massive_opaque("iprox-pmc13480627-declared-file-v1", "PXD080530", IPROX_PMC_RESULT_URI)
        == spec.get("selected_file_id")
        == IPROX_PMC_RESULT_FILE_ID
        and spec.get("selected_head_count") == 1
        and spec.get("head_method") == "HEAD"
        and spec.get("accept_encoding") == "identity"
        and spec.get("head_timeout_seconds")
        == spec.get("head_real_alarm_seconds")
        == IPROX_LIMITS["head_timeout_seconds"]
        == 10
        and spec.get("head_retries") == 0
        and spec.get("maximum_release_bytes") == IPROX_SPEC["maximum_release_bytes"]
        and spec.get("original_body_requests") is False
        and spec.get("original_head_body_reads") is False
        and spec.get("get_fallback") is False
        and spec.get("redirects") is False
        and spec.get("prior_result_display_oversize_hold") is False
        and spec.get("raw_original_display_oversize_hold") is True
        and spec.get("raw_original_head_requests") == 0
        and spec.get("ui_xml_original_locator") is None,
        "fixed iProX result HEAD selection differs",
    )
    return contract


def iprox_pmc_result_source_identity(root: Path) -> Record:
    identity = iprox_pmc_source_identity(root)
    contract = load_iprox_pmc_result_contract(root)
    expected = {row["path"]: row["sha256"] for row in contract["upstream_bindings"]}
    require(
        set(expected)
        == {IPROX_PMC_CONTRACT_PATH, IPROX_PMC_REVIEW_PATH, IPROX_PMC_OBSERVATION_PATH}
        and expected[IPROX_PMC_CONTRACT_PATH] == IPROX_PMC_CONTRACT_SHA256
        and expected[IPROX_PMC_OBSERVATION_PATH] == IPROX_PMC_OBSERVATION_SHA256,
        "iProX result HEAD upstream bindings differ",
    )
    for name, digest in expected.items():
        acquisition.record(acquisition.local_path(root, name), expected_digest=digest)
    for name in IPROX_PMC_RESULT_EXTRA_CODE:
        path = acquisition.local_path(root, name)
        require(path.is_file() and path.stat().st_size <= 4 * 1024 * 1024, "source file differs")
        raw = path.read_bytes()
        identity["files"].append(
            {"path": name, "sha256": acquisition.digest(raw), "size_bytes": len(raw)}
        )
    identity["result_head_contract_sha256"] = IPROX_PMC_RESULT_CONTRACT_SHA256
    identity["selected_result_file_id"] = IPROX_PMC_RESULT_FILE_ID
    return identity


def require_iprox_pmc_result_source(root: Path, revision: str) -> None:
    require_iprox_pmc_source(root, revision)
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "ls-files",
            "--error-unmatch",
            "--",
            *IPROX_PMC_RESULT_EXTRA_CODE,
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )


def receive_iprox_pmc_result_head(receipt: Record, contract: Record) -> None:
    require(
        receipt["metadata"]["status"] == "metadata_received",
        "iProX result HEAD requires received metadata",
    )
    matches = [
        row
        for row in receipt["metadata"]["project_metadata"]["files"]
        if row["file_id"] == IPROX_PMC_RESULT_FILE_ID and row["category"] == "SEARCH"
    ]
    require(len(matches) == 1, "iProX result HEAD metadata identity differs")
    require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), "existing timer is active")
    previous = signal.signal(signal.SIGALRM, iprox_timeout)
    started = time.monotonic()
    observation: Record = receipt["result_head"]
    try:
        signal.setitimer(signal.ITIMER_REAL, contract["spec"]["head_real_alarm_seconds"])
        observation["status"] = "held"
        head_iprox_object(contract["spec"]["selected_declaration"], observation)
    except Exception as error:
        observation.update(status="held", failure_type=type(error).__name__)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        observation["elapsed_milliseconds"] = max(0, int((time.monotonic() - started) * 1000))
        receipt["head_requests"] = observation["head_requests"]
        receipt["result_head_size_received"] = observation["status"] == "head_size_received"


def iprox_pmc_result_main(args: argparse.Namespace) -> int:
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
        "inventory_id": IPROX_PMC_RESULT_INVENTORY_ID,
        "status": "failed",
        "source_id": "PMC13480627",
        "project": "PXD080530",
        "provider_project": "IPX0018067000",
        "provider_subproject": "IPX0018067004",
        "source_revision": (
            args.source_revision if re.fullmatch(r"[0-9a-f]{40}", args.source_revision) else None
        ),
        "run_id": run_id if run_id.isdigit() else None,
        "run_attempt": run_attempt if run_attempt.isdigit() else None,
        "started_at_utc": datetime.now(UTC).isoformat(),
        "denominator_scope": "one fixed SEARCH result HEAD after two received PROXI declarations",
        "expected_metadata_declarations": 2,
        "displayed_ui_file_count": 3,
        "selected_head_count": 1,
        "selected_result_file_id": IPROX_PMC_RESULT_FILE_ID,
        "source_before_validated": False,
        "source_after_validated": False,
        "metadata": None,
        "result_head": None,
        "metadata_get_requests": 0,
        "head_requests": 0,
        "result_head_size_received": False,
        "original_requests": 0,
        "original_payload_bytes_read": 0,
        "raw_original_head_requests": 0,
        "raw_metadata_retained": False,
        "provider_file_paths_retained": False,
        "provider_names_contacts_and_descriptions_retained": False,
        "provider_checksums_qualified": False,
        "reviewed_dataset_licence_basis": "CC0",
        "dataset_licence_basis": "dated_project_submission_and_policy_review",
        "provider_licence_field_received": False,
        "displayed_result_size_is_exact_bytes": False,
        "result_original_byte_qualification_pending": True,
        "raw_original_oversize_hold_preserved": True,
        "unlocated_subproject_xml_hold_preserved": True,
        "ui_xml_original_locator": None,
        "instrument_discrepancy_preserved": True,
        "article_supplements_selected": 0,
        "source_inventory_complete": False,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "scientific_admission": False,
        "production_accepted": False,
        "complete_dataset_backup": False,
    }
    created = False
    try:
        require_iprox_pmc_result_source(ROOT, args.source_revision)
        receipt["source_before_validated"] = True
        contract = load_iprox_pmc_result_contract(ROOT)
        metadata = load_iprox_pmc_contract(ROOT)
        receipt["source_identity"] = iprox_pmc_result_source_identity(ROOT)
        observation = iprox_header_observation(contract["spec"]["selected_declaration"])
        observation.update(
            file_id=IPROX_PMC_RESULT_FILE_ID,
            status="unattempted",
            prior_display_oversize_hold=False,
            disclosure_approved=False,
            publication=False,
            scientific_admission=False,
        )
        receipt["result_head"] = observation
        work = new_external(work)
        work.mkdir(mode=0o700)
        created = True
        require(work.resolve() == work and not work.is_symlink(), "work directory identity differs")
        receive_iprox_pmc_metadata(work, receipt, metadata)
        if receipt["metadata"]["status"] == "metadata_received":
            receive_iprox_pmc_result_head(receipt, contract)
        else:
            observation["failure_type"] = "MetadataNotReceived"
        require_iprox_pmc_result_source(ROOT, args.source_revision)
        receipt["source_after_validated"] = True
        receipt["status"] = (
            "result_head_metadata_received"
            if receipt["result_head_size_received"]
            else "result_head_held"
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
    return 0 if receipt["status"] == "result_head_metadata_received" else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--inspect-iprox-file-headers", action="store_true")
    parser.add_argument("--inspect-massive-file-metadata", action="store_true")
    parser.add_argument("--inspect-iprox-pmc13480627-metadata", action="store_true")
    parser.add_argument("--qualify-massive-known-originals", action="store_true")
    parser.add_argument("--inspect-iprox-pmc13480627-result-head", action="store_true")
    args = parser.parse_args(argv)
    selected_metadata_modes = (
        args.inspect_iprox_file_headers,
        args.inspect_massive_file_metadata,
        args.inspect_iprox_pmc13480627_metadata,
        args.qualify_massive_known_originals,
        args.inspect_iprox_pmc13480627_result_head,
    )
    if sum(selected_metadata_modes) > 1:
        parser.error("select one fixed source mode")
    if args.inspect_iprox_pmc13480627_result_head:
        return iprox_pmc_result_main(args)
    if args.qualify_massive_known_originals:
        return massive_original_main(args)
    if args.inspect_iprox_pmc13480627_metadata:
        return iprox_pmc_main(args)
    if args.inspect_massive_file_metadata:
        return massive_main(args)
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
