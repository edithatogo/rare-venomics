"""Receive fixed PRIDE metadata checkpoints into an eighteen-source Bronze inventory."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from http.client import IncompleteRead
from pathlib import Path
from typing import Any, cast

import acquisition_batch as acquisition

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = "research/qualification/bronze-backup-reconciliation-2026-12-19"
INPUT_PATH = DIRECTORY + "/source-metadata-input.json"
CATALOGUE_PATH = "research/releases/2026-12-18-envenomation-omics-intake/sources.json"
CATALOGUE_SHA256 = "47cd33b39d48b46286a43e4b81e60943ec5d8e541a1e4a6cb8c8bdd6c825772a"
BASELINE_PATH = "research/qualification/envenomation-archive-2026-12-18/coverage-2026-12-19.json"
SOURCE_IDS = (
    "PMC6563188",
    "PMC8618272",
    "PXD041548",
    "PRJNA855360",
    "MTBLS9306",
    "MTBLS5430",
    "PMC8473211",
    "PMC9503785",
    "10.1021/pr101208f",
    "PXD016503",
    "PXD021561",
    "PXD021060",
    "PXD056368",
    "PXD040300",
    "PXD066016",
    "PXD057613",
    "PXD073641",
    "PMC13480627",
)
PRIDE_IDS = (
    "PXD016503",
    "PXD021060",
    "PXD021561",
    "PXD041548",
    "PXD056368",
    "PXD066016",
    "PXD073641",
)
LIMITS = {
    "native_timeout_seconds": 1800,
    "max_response_bytes": 32 * 1024 * 1024,
    "max_checkpoint_bytes": 128 * 1024 * 1024,
    "max_line_bytes": 128 * 1024,
    "max_rows": 100000,
    "max_receipt_bytes": 32 * 1024 * 1024,
}
Record = dict[str, Any]
INPUT: Record = {
    "schema_version": 1,
    "inventory_id": "envenomation-fixed-source-metadata-2026-12-19",
    "catalogue_path": CATALOGUE_PATH,
    "catalogue_sha256": CATALOGUE_SHA256,
    "source_ids": list(SOURCE_IDS),
    "native_pride_ids": list(PRIDE_IDS),
    "opaque_file_identity_sources": list(PRIDE_IDS),
    "native_runtime": "rustc 1.95.0",
    "limits": LIMITS,
    "publication": False,
    "scientific_admission": False,
}
PXD016503_CONTRACT = "research/qualification/pxd016503-byte-qualification-2026-12-27/contract.json"
PXD016503_CONTRACT_SHA256 = "c3e9ef4fb7610d8ad8b8aa011cdf501780379a729dc58bdffe39a0009141861f"
PXD016503_COMPANION_CONTRACT = (
    "research/qualification/pxd016503-byte-qualification-2026-12-27/companion-contract.json"
)
PXD016503_COMPANION_SHA256 = "4562fc6a0c62cadea8d2f9a73d288133963b9c54d6e744e46c5bb10afa33ebf0"
PXD016503_COMPANION_URL = (
    "https://ftp.pride.ebi.ac.uk/pride/data/archive/2020/02/PXD016503/README.txt"
)
PXD021561_CONTRACT = "research/qualification/pxd021561-byte-qualification-2026-12-27/contract.json"
PXD021561_CONTRACT_SHA256 = "8fa7f2cc12b88f697ac38925771c8507eb9b73007d93eaafe0e8c7e196356258"
PXD021561_RECOVERY_CONTRACT = (
    "research/qualification/pxd021561-byte-qualification-2026-12-27/object-recovery-contract.json"
)
PXD021561_RECOVERY_SHA256 = "95c1a22e31c7817ec2b55dbd2fdd8c7caf56a2056a77ebb696cc88e970f582ea"
PXD021561_BASE = "https://ftp.pride.ebi.ac.uk/pride/data/archive/2021/01/PXD021561/"
PXD021561_CHECKSUM_URL = "https://www.ebi.ac.uk/pride/ws/archive/v3/files/checksum/PXD021561"
PXD021561_LIMITS = {
    "max_group_bytes": 4_000_000_000,
    "max_object_bytes": 530_636_432,
    "max_metadata_bytes": 16_384,
    "reserve_bytes": 2_000_000_000,
    "qualification_timeout_seconds": 900,
    "group_timeout_seconds": 420,
    "object_timeout_seconds": 420,
    "metadata_timeout_seconds": 60,
    "retries": 1,
}
PXD016503_RECOVERY_CONTRACT = (
    "research/qualification/pxd016503-byte-qualification-2026-12-27/recovery-contract.json"
)
PXD016503_RECOVERY_SHA256 = "1904bb7803a47d316477543d7f463c9c64dfcf5b23eee3c08b7a8e97da9656bf"
PXD021060_CONTRACT = "research/qualification/pxd021060-byte-qualification-2026-12-27/contract.json"
PXD021060_CONTRACT_SHA256 = "67c3180e8cfb14abe58102dc75caf0d9d8d33bf312dc57c0f1e43739c26e0fdf"
PXD021060_BASE = "https://ftp.pride.ebi.ac.uk/pride/data/archive/2021/02/PXD021060/"
PXD021060_CHECKSUM_URL = "https://www.ebi.ac.uk/pride/ws/archive/v3/files/checksum/PXD021060"
PXD021060_LIMITS = {
    "max_group_bytes": 4_000_000_000,
    "max_object_bytes": 1_529_183_264,
    "max_metadata_bytes": 16_384,
    "reserve_bytes": 2_000_000_000,
    "qualification_timeout_seconds": 960,
    "object_timeout_seconds": 900,
    "metadata_timeout_seconds": 60,
    "retries": 1,
    "max_parallel": 2,
}
PRIDE_LISTED_SUBSETS: dict[str, Record] = {
    "PXD056368": {
        "contract": (
            "research/qualification/"
            "pxd056368-listed-byte-qualification-2026-12-27/contract.json"
        ),
        "sha256": "bb4bc8a7fe812726b0146bb19b5a317e9fc55fc18bd082a09cd082e06746cdbe",
        "base_url": "https://ftp.pride.ebi.ac.uk/pride/data/archive/2026/06/PXD056368/",
        "checksum_url": "https://www.ebi.ac.uk/pride/ws/archive/v3/files/checksum/PXD056368",
        "indexed_count": 35,
        "selected_count": 35,
        "selected_bytes": 5_704_471_862,
        "checksum_declared_count": 36,
        "checksum_declared_bytes": 5_704_475_838,
        "group_count": 2,
        "max_object_bytes": 654_167_191,
    },
    "PXD066016": {
        "contract": (
            "research/qualification/"
            "pxd066016-listed-byte-qualification-2026-12-27/contract.json"
        ),
        "sha256": "6425452d16f173162c198b916871b7b34d9a531ee2d6b83deb8950772fb65827",
        "base_url": "https://ftp.pride.ebi.ac.uk/pride/data/archive/2026/08/PXD066016/",
        "checksum_url": "https://www.ebi.ac.uk/pride/ws/archive/v3/files/checksum/PXD066016",
        "indexed_count": 27,
        "selected_count": 27,
        "selected_bytes": 28_222_763_663,
        "checksum_declared_count": 28,
        "checksum_declared_bytes": 28_222_768_838,
        "group_count": 9,
        "max_object_bytes": 1_288_292_561,
    },
    "PXD073641": {
        "contract": (
            "research/qualification/"
            "pxd073641-listed-byte-qualification-2026-12-27/contract.json"
        ),
        "sha256": "abb23698a32d2a1ff6e2ba4c53755b4d446c47591b63bf3005c74401861c1fcc",
        "base_url": "https://ftp.pride.ebi.ac.uk/pride/data/archive/2026/04/PXD073641/",
        "checksum_url": "https://www.ebi.ac.uk/pride/ws/archive/v3/files/checksum/PXD073641",
        "indexed_count": 41,
        "selected_count": 42,
        "selected_bytes": 11_323_829_425,
        "checksum_declared_count": 43,
        "checksum_declared_bytes": 11_323_839_794,
        "group_count": 4,
        "max_object_bytes": 1_298_700_042,
    },
}
CODE = [
    PXD021561_CONTRACT,
    PXD016503_CONTRACT,
    PXD016503_COMPANION_CONTRACT,
    "scripts/bronze_source_inventory.py",
    "scripts/acquisition_batch.py",
    INPUT_PATH,
    CATALOGUE_PATH,
    BASELINE_PATH,
    "tools/catalogue/src/main.rs",
    "tools/catalogue/src/lib.rs",
    "tools/catalogue/Cargo.toml",
    "tools/catalogue/Cargo.lock",
    ".github/workflows/reusable-discovery-intake.yml",
]
WORKFLOW = ".github/workflows/reusable-discovery-intake.yml"
REPOSITORY = "edithatogo/rare-venomics"
FAILURE_STAGES = frozenset(
    {
        "paths",
        "source_before",
        "input_contract",
        "source_bindings",
        "native_inventory",
        "source_after",
        "source_checkpoint",
        "provider_attempt",
        "project_response",
        "file_response",
        "source_structure",
        "native_projection",
        "file_projection",
        "source_metadata",
        "payload_contract",
        "payload_selection",
        "payload_measurement",
        "payload_cleanup",
        "companion_contract",
        "companion_measurement",
        "companion_cleanup",
        "deposit_contract",
        "deposit_selection",
        "deposit_measurement",
        "deposit_cleanup",
    },
)
VALIDATION_CODES = {
    "fixed listed subset source differs": "listed_subset_source_mismatch",
    "fixed recovery contract differs": "recovery_contract_mismatch",
    "fixed recovery index differs": "recovery_index_mismatch",
    "fixed recovery temporary path occupied": "recovery_temporary_path_occupied",
    "fixed deposit object index differs": "deposit_object_index_mismatch",
    "fixed deposit contract differs": "deposit_contract_mismatch",
    "fixed deposit selection differs": "deposit_selection_mismatch",
    "fixed deposit checksum inventory differs": "deposit_inventory_mismatch",
    "fixed deposit checksum differs": "deposit_checksum_mismatch",
    "fixed deposit temporary path occupied": "deposit_temporary_path_occupied",
    "fixed deposit metadata bound": "deposit_metadata_bound",
    "fixed payload selectors conflict": "payload_selectors_conflict",
    "fixed companion declaration differs": "companion_contract_mismatch",
    "fixed companion temporary path occupied": "companion_temporary_path_occupied",
    "fixed companion size differs": "companion_size_mismatch",
    "fixed companion checksum differs": "companion_checksum_mismatch",
    "fixed payload contract differs": "payload_contract_mismatch",
    "fixed payload rights binding differs": "payload_rights_binding_mismatch",
    "fixed payload source classification differs": "payload_source_classification_mismatch",
    "fixed payload route differs": "payload_route_mismatch",
    "fixed payload selection differs": "payload_selection_mismatch",
    "fixed payload request checkpoint incomplete": "payload_checkpoint_incomplete",
    "fixed payload current declaration differs": "payload_current_declaration_mismatch",
    "fixed payload time budget exhausted": "payload_time_budget",
    "fixed payload timer unavailable": "payload_timer_unavailable",
    "fixed payload disk reserve unavailable": "payload_disk_reserve",
    "fixed payload size differs": "payload_size_mismatch",
    "fixed payload checksum comparison differs": "payload_checksum_comparison_mismatch",
    "duplicate metadata key": "metadata_duplicate_key",
    "nonfinite metadata value": "metadata_nonfinite_value",
    "fixed metadata input differs": "input_contract_mismatch",
    "catalogue records missing": "catalogue_records_missing",
    "eighteen-source catalogue differs": "catalogue_scope_mismatch",
    "metadata source differs": "source_revision_mismatch",
    "metadata code is outside the checkout": "source_location_mismatch",
    "metadata enumeration requires the fixed manual main hosted context": "hosted_context_mismatch",
    "metadata run identity differs": "run_identity_mismatch",
    "current main differs": "current_main_mismatch",
    "checkpoint is not a bounded regular file": "checkpoint_file_invalid",
    "checkpoint row is not an object": "checkpoint_row_invalid",
    "checkpoint row bound exceeded": "checkpoint_row_budget",
    "source is outside the fixed native subset": "source_outside_fixed_subset",
    "missing or duplicate successful response": "response_missing_or_duplicate",
    "fresh response identity or route differs": "response_identity_mismatch",
    "response size differs": "response_size_mismatch",
    "response hash differs": "response_hash_mismatch",
    "file memberships are not an array": "file_memberships_not_array",
    "file membership shape differs": "file_membership_shape_mismatch",
    "file project membership differs": "file_project_membership_mismatch",
    "file metadata shape differs": "file_metadata_shape_mismatch",
    "file location count differs": "file_location_count_mismatch",
    "file location is not an object": "file_location_not_object",
    "file locations differ": "file_location_shape_mismatch",
    "file category differs": "file_category_mismatch",
    "declared file size differs": "file_size_invalid",
    "declared checksum shape differs": "file_checksum_invalid",
    "native file projection differs from the complete response": "native_file_projection_mismatch",
    "project or complete file array differs": "source_response_shape_mismatch",
    "project accession differs": "project_accession_mismatch",
    "source file array shape differs": "source_file_array_mismatch",
    "native denominator or request identity differs": "native_denominator_or_request_mismatch",
    "duplicate source object": "source_object_duplicate",
    "native checkpoint contains a foreign source": "checkpoint_foreign_source",
    "duplicate source checkpoint": "source_checkpoint_duplicate",
    "a new canonical external path is required": "external_path_invalid",
    "native runtime differs": "native_runtime_mismatch",
    "metadata work cleanup is incomplete": "cleanup_incomplete",
    "metadata receipt exceeds bound": "receipt_byte_budget",
    "receipt is inside ephemeral work": "work_receipt_paths_overlap",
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
    elif (
        isinstance(error, acquisition.ExactTransferError)
        and error.error_code in acquisition.EXACT_TRANSFER_CODES
    ):
        code = "payload_transfer_" + error.error_code
    elif isinstance(error, json.JSONDecodeError):
        code = "metadata_json_invalid"
    elif isinstance(error, UnicodeDecodeError):
        code = "metadata_encoding_invalid"
    return {
        "failure_stage": stage if stage in FAILURE_STAGES else "unknown",
        "error_code": code,
    }


def require(condition: bool, message: str) -> None:
    if not condition:
        raise InventoryValidationError(message)


def encoded(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def decode(raw: bytes) -> Any:
    def unique(pairs: list[tuple[str, Any]]) -> Record:
        result: Record = {}
        for key, value in pairs:
            require(key not in result, "duplicate metadata key")
            result[key] = value
        return result

    def constant(_value: str) -> None:
        raise InventoryValidationError("nonfinite metadata value")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=constant)


def load_input(root: Path) -> list[Record]:
    value = acquisition.record(acquisition.local_path(root, INPUT_PATH))
    require(encoded(value) == encoded(INPUT), "fixed metadata input differs")
    catalogue = acquisition.record(
        acquisition.local_path(root, CATALOGUE_PATH), expected_digest=CATALOGUE_SHA256
    )
    records = catalogue.get("records")
    require(isinstance(records, list), "catalogue records missing")
    rows = cast(list[Any], records)
    require(
        all(isinstance(row, dict) for row in rows)
        and [row.get("source_id") for row in rows] == list(SOURCE_IDS),
        "eighteen-source catalogue differs",
    )
    return cast(list[Record], rows)


def require_source(root: Path, revision: str) -> None:
    require(
        re.fullmatch(r"[0-9a-f]{40}", revision) is not None and root.resolve() == ROOT.resolve(),
        "metadata source differs",
    )
    for module, path in (
        (sys.modules[__name__], "scripts/bronze_source_inventory.py"),
        (acquisition, "scripts/acquisition_batch.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == acquisition.local_path(root, path),
            "metadata code is outside the checkout",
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
        "GITHUB_WORKFLOW_REF": f"{REPOSITORY}/{WORKFLOW}@refs/heads/main",
    }
    require(
        all(os.environ.get(key) == value for key, value in expected.items()),
        "metadata enumeration requires the fixed manual main hosted context",
    )
    for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        require(
            re.fullmatch(r"[1-9][0-9]*", os.environ.get(key, "")) is not None,
            "metadata run identity differs",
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


def read_rows(path: Path) -> tuple[list[Record], bool]:
    """Keep complete preceding rows when a checkpoint ends mid-write."""
    if not path.exists():
        return [], False
    require(
        path.resolve() == path.absolute()
        and path.is_file()
        and path.stat().st_size <= LIMITS["max_checkpoint_bytes"],
        "checkpoint is not a bounded regular file",
    )
    rows: list[Record] = []
    with path.open("rb") as stream:
        while raw := stream.readline(LIMITS["max_line_bytes"] + 1):
            if len(raw) > LIMITS["max_line_bytes"] or not raw.endswith(b"\n"):
                return rows, False
            try:
                value = decode(raw)
                require(isinstance(value, dict), "checkpoint row is not an object")
            except (ValueError, UnicodeError):
                return rows, False
            rows.append(cast(Record, value))
            require(len(rows) <= LIMITS["max_rows"], "checkpoint row bound exceeded")
    return rows, True


def endpoint(accession: str, files: bool = False) -> str:
    require(accession in PRIDE_IDS, "source is outside the fixed native subset")
    base = f"https://www.ebi.ac.uk/pride/ws/archive/v3/projects/{accession}"
    return base + "/files/all" if files else base


def receive_response(
    cache: Path, url: str, requests: list[Record], *, observations: list[Record] | None = None
) -> tuple[Any, Record]:
    key = acquisition.digest(url.encode())
    successful = [
        row
        for row in requests
        if row.get("url") == url and row.get("http_status") == 200 and row.get("error") is None
    ]
    require(len(successful) == 1, "missing or duplicate successful response")
    row = successful[0]
    require(
        row.get("request_id") == key
        and row.get("final_url") == url
        and row.get("cache_reused") is False
        and row.get("cache_object") == f"{key}.body"
        and type(row.get("bytes")) is int
        and 0 < row["bytes"] <= LIMITS["max_response_bytes"]
        and isinstance(row.get("sha256"), str)
        and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None,
        "fresh response identity or route differs",
    )
    path = acquisition.local_path(cache, f"{key}.body")
    require(path.is_file() and path.stat().st_size == row["bytes"], "response size differs")
    raw = path.read_bytes()
    require(acquisition.digest(raw) == row["sha256"], "response hash differs")
    observation: Record = {
        "source_url": url,
        "size_bytes": len(raw),
        "sha256": row["sha256"],
        "redirect_observed": False,
        "cache_reused": False,
    }
    if observations is not None:
        observations.append(observation)
    return decode(raw), observation


def file_projection(accession: str, source: Record, native: Record) -> Record:
    raw_memberships = source.get("projectAccessions")
    require(isinstance(raw_memberships, list), "file memberships are not an array")
    members = cast(list[Any], raw_memberships)
    require(
        1 <= len(members) <= 64
        and all(
            isinstance(item, str) and 0 < len(item) <= 64 and item.isprintable() for item in members
        ),
        "file membership shape differs",
    )
    memberships = cast(list[str], members)
    require(
        accession in memberships and len(set(memberships)) == len(memberships),
        "file project membership differs",
    )
    name = source.get("fileName")
    locations = source.get("publicFileLocations")
    category = source.get("fileCategory")
    require(
        isinstance(name, str)
        and 0 < len(name) <= 4096
        and name.isprintable()
        and isinstance(locations, list)
        and isinstance(category, dict),
        "file metadata shape differs",
    )
    location_rows = cast(list[Any], locations)
    require(len(location_rows) <= 8, "file location count differs")
    urls: list[str] = []
    for item in location_rows:
        require(isinstance(item, dict), "file location is not an object")
        location = cast(Record, item)
        value = location.get("value")
        require(
            isinstance(value, str) and len(value) <= 8192 and value.isprintable(),
            "file locations differ",
        )
        urls.append(cast(str, value))
    category_value = cast(Record, category).get("value")
    require(
        isinstance(category_value, str)
        and re.fullmatch(r"[A-Z][A-Z0-9_ -]{0,63}", category_value) is not None,
        "file category differs",
    )
    size = source.get("fileSizeBytes")
    require(
        size is None or (type(size) is int and 0 <= size <= 2**63 - 1),
        "declared file size differs",
    )
    checksum = source.get("checksum")
    require(
        checksum is None
        or (
            isinstance(checksum, str)
            and (checksum == "" or re.fullmatch(r"[0-9A-Fa-f]{1,128}", checksum) is not None)
        ),
        "declared checksum shape differs",
    )
    require(
        native.get("dataset_accession") == accession
        and native.get("file_name") == name
        and native.get("source_urls") == urls
        and native.get("source_size_bytes") == size
        and native.get("source_checksum") == checksum
        and native.get("source_checksum_algorithm") is None
        and native.get("source_file_category") == category_value
        and native.get("download_verified") is False,
        "native file projection differs from the complete response",
    )
    return {
        "opaque_object_id": acquisition.digest(encoded([accession, name, urls])),
        "source_record_sha256": acquisition.digest(encoded(source)),
        "source_size_bytes": size,
        "source_checksum": checksum,
        "source_checksum_declared": checksum not in (None, ""),
        "source_checksum_algorithm": None,
        "source_file_category": category_value,
        "filename_and_locations_disclosed": False,
        "download_verified": False,
    }


def receive_source(
    accession: str,
    dataset: Record,
    files: list[Record],
    requests: list[Record],
    cache: Path,
    *,
    diagnostics: Record | None = None,
) -> Record:
    if diagnostics is None:
        diagnostics = {}
    observations: list[Record] = []
    diagnostics["metadata_responses"] = observations
    diagnostics["stage"] = "project_response"
    project, project_receipt = receive_response(
        cache, endpoint(accession), requests, observations=observations
    )
    diagnostics["stage"] = "file_response"
    source_files, file_receipt = receive_response(
        cache, endpoint(accession, True), requests, observations=observations
    )
    diagnostics["stage"] = "source_structure"
    require(
        isinstance(project, dict) and isinstance(source_files, list),
        "project or complete file array differs",
    )
    project_row = cast(Record, project)
    require(project_row.get("accession") == accession, "project accession differs")
    source_rows = cast(list[Any], source_files)
    require(
        len(source_rows) <= LIMITS["max_rows"]
        and all(isinstance(row, dict) for row in source_rows),
        "source file array shape differs",
    )
    diagnostics["stage"] = "native_projection"
    native_rows = [row for row in files if row.get("dataset_accession") == accession]
    require(
        dataset.get("status") == "catalogued"
        and dataset.get("repository") == "PRIDE"
        and dataset.get("analysis_admitted") is False
        and type(dataset.get("source_file_count")) is int
        and dataset["source_file_count"] == len(source_rows) == len(native_rows)
        and dataset.get("source_request_ids")
        == sorted(
            [
                acquisition.digest(endpoint(accession).encode()),
                acquisition.digest(endpoint(accession, True).encode()),
            ]
        ),
        "native denominator or request identity differs",
    )
    diagnostics["stage"] = "file_projection"
    names: set[str] = set()
    projected: list[Record] = []
    for source, native in zip(source_rows, native_rows, strict=True):
        projection = file_projection(accession, cast(Record, source), native)
        name = cast(str, source["fileName"])
        require(name not in names, "duplicate source object")
        names.add(name)
        projected.append(projection)
    diagnostics["stage"] = "source_metadata"
    license_value = project_row.get("license")
    license_label = license_value if license_value in ("CC0", "CC-BY", "CC-BY-4.0") else None
    dates: Record = {}
    for key in ("publicationDate", "submissionDate"):
        value = project_row.get(key)
        dates[key] = (
            value
            if isinstance(value, str)
            and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9:.+-]+Z?)?", value)
            else None
        )
    return {
        "status": "complete_primary_response_enumerated",
        "provider": "PRIDE",
        "metadata_responses": [project_receipt, file_receipt],
        "source_file_count": len(projected),
        "count_scope": "complete_returned_files_all_array_not_independent_repository_total",
        "files": projected,
        "source_license_label": license_label,
        "source_license_value_sha256": acquisition.digest(encoded(license_value)),
        "source_dates": dates,
        "full_source_backup_complete": False,
        "rights_review_complete": False,
        "source_path_disclosure_review_complete": False,
    }


def receive_checkpoints(work: Path, sources: list[Record]) -> list[Record]:
    out = work / "native-output"
    datasets, dataset_complete = read_rows(out / "datasets.jsonl")
    files, file_complete = read_rows(out / "files.jsonl")
    requests, request_complete = read_rows(out / "requests.jsonl")
    allowed_urls = {endpoint(a, f) for a in PRIDE_IDS for f in (False, True)}
    require(
        all(row.get("accession") in PRIDE_IDS for row in datasets)
        and all(row.get("dataset_accession") in PRIDE_IDS for row in files)
        and all(row.get("url") in allowed_urls for row in requests),
        "native checkpoint contains a foreign source",
    )
    result: list[Record] = []
    for source in sources:
        accession = source["source_id"]
        row: Record = {
            "source_id": accession,
            "accessions": source["accessions"],
            "catalogue_sha256": CATALOGUE_SHA256,
            "status": "not_enumerated_by_this_adapter",
            "source_file_count": None,
            "files": [],
            "full_source_backup_complete": False,
            "payloads_downloaded": False,
            "rights_review_complete": False,
            "scientific_admission": False,
        }
        if accession in PRIDE_IDS:
            matches = [item for item in datasets if item.get("accession") == accession]
            row["status"] = "not_observed_in_checkpoint"
            if len(matches) != 0:
                row["status"] = "metadata_qualification_failed"
                diagnostics: Record = {"stage": "source_checkpoint"}
                try:
                    require(len(matches) == 1, "duplicate source checkpoint")
                    if matches[0].get("status") == "failed":
                        row.update(
                            status="provider_attempt_failed",
                            failure_stage="provider_attempt",
                            error_code="native_provider_attempt_failed",
                        )
                    else:
                        row.update(
                            receive_source(
                                accession,
                                matches[0],
                                files,
                                requests,
                                work / "cache",
                                diagnostics=diagnostics,
                            )
                        )
                except (OSError, ValueError, TypeError, KeyError) as error:
                    # Only closed codes and verified response identities leave private work.
                    row.update(
                        status="metadata_qualification_failed",
                        **failure_fields(error, diagnostics["stage"]),
                    )
                    if "metadata_responses" in diagnostics:
                        row["metadata_responses"] = diagnostics["metadata_responses"]
            row["checkpoint_files_complete"] = {
                "datasets": dataset_complete,
                "files": file_complete,
                "requests": request_complete,
            }
        result.append(row)
    return result


def load_pxd016503_contract(root: Path) -> Record:
    """Read the exact reviewed declaration; no caller-supplied source selection."""
    contract = acquisition.record(
        acquisition.local_path(root, PXD016503_CONTRACT),
        expected_digest=PXD016503_CONTRACT_SHA256,
    )
    selection = contract["selection"]
    require(
        contract["source_id"] == "PXD016503"
        and contract["selected_count"] == len(selection) == 12
        and len({item["opaque_object_id"] for item in selection}) == 12
        and contract["selected_bytes"]
        == sum(item["source_size_bytes"] for item in selection)
        == 1_900_055_265,
        "fixed payload contract differs",
    )
    rights = acquisition.record(
        acquisition.local_path(root, contract["rights"]["path"]),
        expected_digest=contract["rights"]["sha256"],
    )
    (review,) = [row for row in rights["records"] if row["source_id"] == "PXD016503"]
    terms = review["project_terms"]
    require(
        terms["matched_accession"] == "PXD016503"
        and terms["label"] == contract["rights"]["label"]
        and terms["sha256"] == contract["project_response"]["sha256"]
        and terms["url"] == endpoint("PXD016503")
        and terms["status"] == 200,
        "fixed payload rights binding differs",
    )
    (source,) = [row for row in load_input(root) if row["source_id"] == "PXD016503"]
    require(
        source["human_clinical_source"] is False and source["cohort_class"] == "venom_only",
        "fixed payload source classification differs",
    )
    return contract


def pxd016503_url(row: Record) -> str:
    """Use only a pinned provider path, with the established HTTPS transport."""
    name = row["fileName"]
    require(
        isinstance(name, str)
        and name not in ("", ".", "..")
        and "/" not in name
        and "\\" not in name,
        "fixed payload route differs",
    )
    urls: set[str] = set()
    for location in row["publicFileLocations"]:
        parsed = urllib.parse.urlsplit(cast(str, location["value"]))
        if parsed.scheme not in ("ftp", "https") or parsed.hostname != "ftp.pride.ebi.ac.uk":
            continue
        decoded = urllib.parse.unquote(parsed.path, errors="strict")
        require(
            parsed.netloc == "ftp.pride.ebi.ac.uk"
            and not parsed.query
            and not parsed.fragment
            and decoded.startswith("/pride/data/archive/")
            and "/PXD016503/" in decoded
            and decoded.rsplit("/", 1)[1] == name
            and not any(part in ("", ".", "..") for part in decoded.split("/")[1:]),
            "fixed payload route differs",
        )
        urls.add(urllib.parse.urlunsplit(("https", parsed.netloc, parsed.path, "", "")))
    require(len(urls) == 1, "fixed payload route differs")
    return urls.pop()


def select_pxd016503(
    work: Path, metadata: Record, contract: Record
) -> list[tuple[acquisition.Source, Record]]:
    """Resolve originals only after the native checkpoint and fixed pins match."""
    require(
        metadata["status"] == "complete_primary_response_enumerated"
        and metadata["source_id"] == "PXD016503"
        and metadata["files"] == contract["selection"],
        "fixed payload selection differs",
    )
    requests, complete = read_rows(work / "native-output" / "requests.jsonl")
    require(complete, "fixed payload request checkpoint incomplete")
    project, project_identity = receive_response(work / "cache", endpoint("PXD016503"), requests)
    source_files, _ = receive_response(work / "cache", endpoint("PXD016503", True), requests)
    require(
        isinstance(project, dict)
        and cast(Record, project).get("accession") == "PXD016503"
        and project_identity["size_bytes"] == contract["project_response"]["size_bytes"]
        and project_identity["sha256"] == contract["project_response"]["sha256"]
        and acquisition.digest(encoded(cast(Record, project).get("license")))
        == contract["rights"]["source_license_value_sha256"],
        "fixed payload current declaration differs",
    )
    require(
        isinstance(source_files, list)
        and len(cast(list[Any], source_files)) == contract["selected_count"],
        "fixed payload selection differs",
    )
    selected: list[tuple[acquisition.Source, Record]] = []
    for raw, pin in zip(cast(list[Any], source_files), contract["selection"], strict=True):
        require(
            isinstance(raw, dict)
            and acquisition.digest(encoded(cast(Record, raw))) == pin["source_record_sha256"],
            "fixed payload selection differs",
        )
        size = acquisition.integer(pin["source_size_bytes"], contract["limits"]["max_object_bytes"])
        require(size > 0, "fixed payload selection differs")
        selected.append(
            (
                acquisition.Source(
                    "PXD016503", pin["opaque_object_id"], pxd016503_url(cast(Record, raw)), size
                ),
                pin,
            )
        )
    require(
        sum(source.expected_bytes or 0 for source, _ in selected)
        == contract["selected_bytes"]
        <= contract["limits"]["max_selected_bytes"],
        "fixed payload selection differs",
    )
    return selected


def payload_timeout(_number: int, _frame: Any) -> None:
    raise InventoryValidationError("fixed payload time budget exhausted")


@contextmanager
def payload_deadline(seconds: float) -> Generator[None, None, None]:
    """Interrupt blocking I/O on the required hosted Linux runtime."""
    require(seconds > 0, "fixed payload time budget exhausted")
    require(
        signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0),
        "fixed payload timer unavailable",
    )
    previous = signal.getsignal(signal.SIGALRM)
    if previous is None:
        raise InventoryValidationError("fixed payload timer unavailable")
    signal.signal(signal.SIGALRM, payload_timeout)
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def load_pxd016503_companion_contract(root: Path) -> Record:
    """Keep the explicit provider MD5 separate from the twelve data-file pins."""
    contract = acquisition.record(
        acquisition.local_path(root, PXD016503_COMPANION_CONTRACT),
        expected_digest=PXD016503_COMPANION_SHA256,
    )
    require(
        type(contract["schema_version"]) is int
        and contract["schema_version"] == 1
        and contract["source_id"] == "PXD016503"
        and contract["data_contract_sha256"] == PXD016503_CONTRACT_SHA256
        and contract["source_url"] == PXD016503_COMPANION_URL
        and type(contract["declared_bytes"]) is int
        and contract["declared_bytes"] == 1330
        and contract["declared_checksum_algorithm"] == "MD5"
        and contract["declared_checksum"] == "d33a73f7ca8250b3c79be407f4da89e8"
        and contract["limits"]
        == {
            "timeout_seconds": 60,
            "retries": 1,
            "reserve_bytes": 2_000_000_000,
        }
        and all(type(value) is int for value in contract["limits"].values())
        and type(contract["source_file_credit"]) is int
        and contract["source_file_credit"] == 0
        and all(
            contract[key] is False
            for key in (
                "contents_reviewed",
                "disclosure_approved",
                "publication",
                "full_source_backup_complete",
                "scientific_admission",
            )
        ),
        "fixed companion declaration differs",
    )
    acquisition.sha256(contract["opaque_object_id"])
    return contract


def qualify_pxd016503_companion(work: Path, report: Record, *, selection_verified: bool) -> None:
    """Measure the separately pinned companion without crediting a data original."""
    transfers: list[Record] = []
    companion: Record = {
        "source_id": "PXD016503",
        "contract_sha256": PXD016503_COMPANION_SHA256,
        "status": "held",
        "source_selection_verified": selection_verified,
        "download_attempted": False,
        "transfer_attempts": transfers,
        "transferred_bytes": 0,
        "source_file_credit": 0,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "full_source_backup_complete": False,
        "scientific_admission": False,
    }
    report["companion_qualification"] = companion
    if not selection_verified:
        companion["reason"] = "source_selection_not_validated"
        return
    companion["status"] = "failed"
    path = work / "temporary-object"
    stage = "companion_contract"
    try:
        contract = load_pxd016503_companion_contract(ROOT)
        limits = cast(dict[str, int], contract["limits"])
        size: int = contract["declared_bytes"]
        source = acquisition.Source(
            "PXD016503", contract["opaque_object_id"], contract["source_url"], size
        )
        companion.update(
            opaque_object_id=source.name,
            declared_bytes=size,
            source_checksum_algorithm="MD5",
            source_checksum=contract["declared_checksum"],
        )
        require(not path.exists(), "fixed companion temporary path occupied")
        stage = "companion_measurement"
        with payload_deadline(limits["timeout_seconds"]):
            require(
                shutil.disk_usage(work).free >= size + limits["reserve_bytes"],
                "fixed payload disk reserve unavailable",
            )
            batch = acquisition.Batch(
                "pxd016503-companion-byte-qualification",
                "fixed-pride-object",
                PXD016503_COMPANION_CONTRACT,
                PXD016503_COMPANION_SHA256,
                PXD016503_CONTRACT_SHA256,
                (source,),
                {
                    "max_object_bytes": size,
                    "timeout_seconds": limits["timeout_seconds"],
                    "retries": limits["retries"],
                },
            )
            companion["download_attempted"] = True
            acquisition.download(source, path, batch, observations=transfers)
            companion["observed_bytes"] = path.stat().st_size
            require(companion["observed_bytes"] == size, "fixed companion size differs")
            with path.open("rb") as stream:
                raw = stream.read(size + 1)
            require(len(raw) == size, "fixed companion size differs")
            companion.update(
                observed_sha256=hashlib.sha256(raw).hexdigest(),
                computed_md5=hashlib.md5(raw, usedforsecurity=False).hexdigest(),
            )
            companion["declared_md5_matches"] = (
                companion["computed_md5"] == contract["declared_checksum"]
            )
            require(companion["declared_md5_matches"], "fixed companion checksum differs")
            companion["status"] = "qualified"
    except Exception as error:
        companion.update(status="failed", **failure_fields(error, stage))
    finally:
        try:
            if companion["download_attempted"] and path.exists():
                companion["file_bytes_at_cleanup"] = path.stat().st_size
                path.unlink()
        except Exception as error:
            companion.update(status="failed", **failure_fields(error, "companion_cleanup"))
        companion["transferred_bytes"] = sum(item["received_bytes"] for item in transfers)
        companion["temporary_object_removed"] = not path.exists()


def qualify_pxd016503(work: Path, metadata: Record, report: Record) -> None:
    """Observe fixed original bytes; retain no payload, location or content."""
    qualification: Record = {
        "source_id": "PXD016503",
        "contract_sha256": PXD016503_CONTRACT_SHA256,
        "status": "failed",
        "attempts": [],
        "qualified_count": 0,
        "qualified_bytes": 0,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "full_source_backup_complete": False,
        "scientific_admission": False,
        "provider_checksum_algorithm_explicit": False,
    }
    report["payload_qualification"] = qualification
    selection_verified = False
    stage = "payload_contract"
    try:
        contract = load_pxd016503_contract(ROOT)
        stage = "payload_selection"
        selected = select_pxd016503(work, metadata, contract)
        selection_verified = True
        limits = contract["limits"]
        deadline = time.monotonic() + limits["qualification_timeout_seconds"]
        attempts: list[Record] = qualification["attempts"]
        with payload_deadline(limits["qualification_timeout_seconds"]):
            for source, pin in selected:
                attempt: Record = {
                    "opaque_object_id": pin["opaque_object_id"],
                    "source_record_sha256": pin["source_record_sha256"],
                    "source_file_category": pin["source_file_category"],
                    "declared_bytes": pin["source_size_bytes"],
                    "source_checksum": pin["source_checksum"],
                    "source_checksum_algorithm": None,
                    "download_attempted": False,
                    "status": "failed",
                }
                transfers: list[Record] = []
                attempt["transfer_attempts"] = transfers
                attempts.append(attempt)
                path = work / "temporary-object"
                try:
                    remaining = int(deadline - time.monotonic())
                    require(remaining > 0, "fixed payload time budget exhausted")
                    require(
                        shutil.disk_usage(work).free
                        >= (source.expected_bytes or 0) + limits["reserve_bytes"],
                        "fixed payload disk reserve unavailable",
                    )
                    batch = acquisition.Batch(
                        "pxd016503-byte-qualification",
                        "fixed-pride-object",
                        PXD016503_CONTRACT,
                        PXD016503_CONTRACT_SHA256,
                        contract["prior_evidence"]["projection_sha256"],
                        (source,),
                        {
                            "max_object_bytes": limits["max_object_bytes"],
                            "timeout_seconds": min(remaining, limits["object_timeout_seconds"]),
                            "retries": limits["retries"],
                        },
                    )
                    attempt["download_attempted"] = True
                    acquisition.download(source, path, batch, observations=transfers)
                    require(
                        path.stat().st_size == source.expected_bytes, "fixed payload size differs"
                    )
                    sha256 = hashlib.sha256()
                    sha1 = hashlib.sha1(usedforsecurity=False)
                    with path.open("rb") as stream:
                        while block := stream.read(acquisition.CHUNK):
                            require(
                                time.monotonic() < deadline, "fixed payload time budget exhausted"
                            )
                            sha256.update(block)
                            sha1.update(block)
                    attempt.update(
                        observed_sha256=sha256.hexdigest(),
                        computed_sha1=sha1.hexdigest(),
                        provider_literal_matches_computed_sha1=(
                            sha1.hexdigest() == pin["source_checksum"].lower()
                        ),
                    )
                    require(
                        attempt["provider_literal_matches_computed_sha1"],
                        "fixed payload checksum comparison differs",
                    )
                    attempt["status"] = "qualified"
                except Exception as error:
                    # Preserve other objects, without disclosing provider error strings.
                    attempt.update(failure_fields(error, "payload_measurement"))
                finally:
                    if path.exists():
                        attempt["file_bytes_at_cleanup"] = path.stat().st_size
                        path.unlink()
                    attempt["transferred_bytes"] = sum(item["received_bytes"] for item in transfers)
                    attempt["temporary_object_removed"] = not path.exists()
        qualification["qualified_count"] = sum(row["status"] == "qualified" for row in attempts)
        qualification["qualified_bytes"] = sum(
            row["file_bytes_at_cleanup"] for row in attempts if row["status"] == "qualified"
        )
        qualification["status"] = (
            "qualified"
            if qualification["qualified_count"] == contract["selected_count"]
            else "incomplete"
        )
    except Exception as error:
        qualification.update(failure_fields(error, stage))
    finally:
        qualify_pxd016503_companion(work, report, selection_verified=selection_verified)
        metadata["payloads_downloaded"] = any(
            any(item["received_bytes"] > 0 for item in row.get("transfer_attempts", []))
            for row in qualification["attempts"]
        ) or any(
            item["received_bytes"] > 0
            for item in report.get("companion_qualification", {}).get("transfer_attempts", [])
        )


def load_pxd016503_recovery_contract(root: Path) -> Record:
    """Select only the fixed original slots; retain the failed whole-deposit observation."""
    contract = acquisition.record(
        acquisition.local_path(root, PXD016503_RECOVERY_CONTRACT),
        expected_digest=PXD016503_RECOVERY_SHA256,
    )
    require(
        type(contract["schema_version"]) is int
        and contract["schema_version"] == 1
        and contract["record_type"] == "fixed_pxd016503_object_recovery"
        and contract["source_id"] == "PXD016503"
        and contract["data_contract"]
        == {"path": PXD016503_CONTRACT, "sha256": PXD016503_CONTRACT_SHA256}
        and contract["companion_contract"]
        == {"path": PXD016503_COMPANION_CONTRACT, "sha256": PXD016503_COMPANION_SHA256}
        and contract["selection"]
        == {
            "indexed_objects": 12,
            "indices": list(range(12)),
            "diagnostic_index": 3,
            "selected_data_bytes": 1_900_055_265,
            "companion_bytes": 1330,
            "one_data_object_per_job": True,
            "all_twelve_native_rows_verified_before_selection": True,
        }
        and contract["limits"]
        == {
            "max_object_bytes": 279_922_303,
            "max_selected_bytes": 4_000_000_000,
            "reserve_bytes": 2_000_000_000,
            "object_timeout_seconds": 480,
            "companion_timeout_seconds": 60,
            "retries": 1,
            "max_parallel": 2,
        }
        and all(type(value) is int for value in contract["limits"].values())
        and contract["initial_failed_observation"]["accepted_recovery_objects"] == 0
        and all(
            contract[key] is False
            for key in (
                "contents_reviewed",
                "disclosure_approved",
                "publication",
                "scientific_admission",
                "full_source_backup_complete",
            )
        ),
        "fixed recovery contract differs",
    )
    return contract


def qualify_pxd016503_recovery(work: Path, metadata: Record, report: Record, index: int) -> None:
    """Receive one fixed object with its own deadline; never credit the other eleven."""
    recovery: Record = {
        "source_id": "PXD016503",
        "record_type": "fixed_pxd016503_object_recovery",
        "contract_sha256": PXD016503_RECOVERY_SHA256,
        "data_contract_sha256": PXD016503_CONTRACT_SHA256,
        "object_index": index,
        "indexed_objects": 12,
        "selected_count": 1,
        "status": "failed",
        "attempts": [],
        "qualified_count": 0,
        "qualified_bytes": 0,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "full_source_backup_complete": False,
        "scientific_admission": False,
        "provider_checksum_algorithm_explicit": False,
    }
    report["pxd016503_recovery"] = recovery
    selection_verified = False
    stage = "payload_contract"
    try:
        require(type(index) is int and 0 <= index < 12, "fixed recovery index differs")
        contract = load_pxd016503_recovery_contract(ROOT)
        data_contract = load_pxd016503_contract(ROOT)
        stage = "payload_selection"
        selected = select_pxd016503(work, metadata, data_contract)
        source, pin = selected[index]
        selection_verified = True
        limits = cast(dict[str, int], contract["limits"])
        transfers: list[Record] = []
        attempt: Record = {
            "opaque_object_id": pin["opaque_object_id"],
            "source_record_sha256": pin["source_record_sha256"],
            "source_file_category": pin["source_file_category"],
            "declared_bytes": pin["source_size_bytes"],
            "source_checksum": pin["source_checksum"],
            "source_checksum_algorithm": None,
            "download_attempted": False,
            "status": "failed",
            "transfer_attempts": transfers,
        }
        recovery["attempts"].append(attempt)
        path = work / "temporary-object"
        stage = "payload_measurement"
        try:
            require(not path.exists(), "fixed recovery temporary path occupied")
            with payload_deadline(limits["object_timeout_seconds"]):
                require(
                    shutil.disk_usage(work).free
                    >= (source.expected_bytes or 0) + limits["reserve_bytes"],
                    "fixed payload disk reserve unavailable",
                )
                batch = acquisition.Batch(
                    "pxd016503-object-recovery",
                    "fixed-pride-object",
                    PXD016503_RECOVERY_CONTRACT,
                    PXD016503_RECOVERY_SHA256,
                    PXD016503_CONTRACT_SHA256,
                    (source,),
                    {
                        "max_object_bytes": limits["max_object_bytes"],
                        "timeout_seconds": limits["object_timeout_seconds"],
                        "retries": limits["retries"],
                    },
                )
                attempt["download_attempted"] = True
                acquisition.download(
                    source, path, batch, observations=transfers, exact_size_restart=True
                )
                require(path.stat().st_size == source.expected_bytes, "fixed payload size differs")
                sha256 = hashlib.sha256()
                sha1 = hashlib.sha1(usedforsecurity=False)
                with path.open("rb") as stream:
                    while block := stream.read(acquisition.CHUNK):
                        sha256.update(block)
                        sha1.update(block)
                attempt.update(
                    observed_sha256=sha256.hexdigest(),
                    computed_sha1=sha1.hexdigest(),
                    provider_literal_matches_computed_sha1=(
                        sha1.hexdigest() == pin["source_checksum"].lower()
                    ),
                )
                require(
                    attempt["provider_literal_matches_computed_sha1"],
                    "fixed payload checksum comparison differs",
                )
                attempt["status"] = "qualified"
        except Exception as error:
            attempt.update(failure_fields(error, stage))
            if isinstance(error, IncompleteRead):
                attempt["error_code"] = "payload_short_response"
            elif isinstance(error, TimeoutError):
                attempt["error_code"] = "payload_socket_timeout"
            elif isinstance(error, urllib.error.HTTPError):
                attempt["error_code"] = "payload_http_error"
            elif isinstance(error, OSError):
                attempt["error_code"] = "payload_transport_error"
        finally:
            try:
                if attempt["download_attempted"] and path.exists():
                    attempt["file_bytes_at_cleanup"] = path.stat().st_size
                    path.unlink()
            except OSError:
                attempt.update(
                    status="failed",
                    failure_stage="payload_cleanup",
                    error_code="payload_cleanup_failed",
                )
            attempt["transferred_bytes"] = sum(item["received_bytes"] for item in transfers)
            attempt["temporary_object_removed"] = not path.exists()
            if not attempt["temporary_object_removed"]:
                attempt["status"] = "failed"
        if attempt["status"] == "qualified":
            recovery.update(
                status="qualified",
                qualified_count=1,
                qualified_bytes=attempt["file_bytes_at_cleanup"],
            )
    except Exception as error:
        recovery.update(failure_fields(error, stage))
    finally:
        qualify_pxd016503_companion(work, report, selection_verified=selection_verified)
        metadata["payloads_downloaded"] = any(
            any(item["received_bytes"] > 0 for item in row.get("transfer_attempts", []))
            for row in recovery["attempts"]
        ) or any(
            item["received_bytes"] > 0
            for item in report.get("companion_qualification", {}).get("transfer_attempts", [])
        )


def pxd021561_identity(row: Record) -> Record:
    """Bind source identity without freezing the provider's download counters."""
    locations = cast(list[Record], row["publicFileLocations"])
    return {
        "projectAccessions": row["projectAccessions"],
        "fileName": row["fileName"],
        "fileSizeBytes": row["fileSizeBytes"],
        "category": row["fileCategory"]["value"],
        "checksum": row["checksum"],
        "locations": sorted(cast(str, item["value"]) for item in locations),
    }


def load_pxd021561_contract(root: Path) -> Record:
    """Keep this deposit's reviewed selection separate from PXD016503."""
    contract = acquisition.record(
        acquisition.local_path(root, PXD021561_CONTRACT),
        expected_digest=PXD021561_CONTRACT_SHA256,
    )
    objects = cast(list[Record], contract["objects"])
    groups = cast(list[Record], contract["groups"])
    by_id = {item["opaque_object_id"]: item for item in objects}
    grouped = [key for group in groups for key in group["opaque_object_ids"]]
    require(
        contract["source_id"] == "PXD021561"
        and contract["indexed_count"] == 32
        and contract["selected_count"] == len(objects) == len(by_id) == 34
        and contract["selected_bytes"]
        == sum(item["source_size_bytes"] for item in objects)
        == 5_325_693_582
        and len({item["name_sha256"] for item in objects}) == 34
        and all(
            type(item["source_size_bytes"]) is int
            and 0 < item["source_size_bytes"] <= PXD021561_LIMITS["max_object_bytes"]
            and re.fullmatch(r"[0-9a-f]{64}", item["opaque_object_id"]) is not None
            and re.fullmatch(r"[0-9a-f]{64}", item["name_sha256"]) is not None
            and re.fullmatch(r"[0-9a-f]{32}", item["declared_md5"]) is not None
            for item in objects
        )
        and contract["provider_base_url"] == PXD021561_BASE
        and contract["checksum_inventory_url"] == PXD021561_CHECKSUM_URL
        and contract["declared_checksum_algorithm"] == "MD5"
        and [group["group_id"] for group in groups] == ["group-01", "group-02"]
        and len(grouped) == len(set(grouped)) == 34
        and set(grouped) == by_id.keys()
        and all(
            group["selected_count"] == len(group["opaque_object_ids"])
            and group["selected_bytes"]
            == sum(by_id[key]["source_size_bytes"] for key in group["opaque_object_ids"])
            <= 4_000_000_000
            for group in groups
        )
        and contract["limits"] == PXD021561_LIMITS
        and all(type(value) is int for value in contract["limits"].values())
        and all(
            contract[key] is False
            for key in (
                "contents_reviewed",
                "disclosure_approved",
                "publication",
                "full_source_backup_complete",
                "scientific_admission",
            )
        ),
        "fixed deposit contract differs",
    )
    rights = acquisition.record(
        acquisition.local_path(root, contract["rights"]["path"]),
        expected_digest=contract["rights"]["sha256"],
    )
    (review,) = [row for row in rights["records"] if row["source_id"] == "PXD021561"]
    terms = review["project_terms"]
    require(
        terms["matched_accession"] == "PXD021561"
        and terms["label"]
        == contract["project_selection"]["license"]
        == "Creative Commons Public Domain (CC0)"
        and terms["sha256"] == contract["metadata_reference"]["project"]["sha256"]
        and terms["url"] == endpoint("PXD021561")
        and terms["status"] == 200,
        "fixed payload rights binding differs",
    )
    (source,) = [row for row in load_input(root) if row["source_id"] == "PXD021561"]
    require(
        source["human_clinical_source"] is False and source["cohort_class"] == "venom_only",
        "fixed payload source classification differs",
    )
    return contract


def pxd021561_checksum_names(raw: bytes, contract: Record) -> dict[str, str]:
    """Read only the explicit provider MD5 table, with exact complete membership."""
    tokens = raw.decode("utf-8").split()
    objects = cast(list[Record], contract["objects"])
    expected = {item["name_sha256"]: item for item in objects}
    require(
        tokens[:3] == ["File-Name", "File-MD5Checksum", "File-Size"]
        and len(tokens) == 3 + 3 * len(objects),
        "fixed deposit checksum inventory differs",
    )
    names: dict[str, str] = {}
    for offset in range(3, len(tokens), 3):
        name, checksum, size = tokens[offset : offset + 3]
        require(
            re.fullmatch(r"[A-Za-z0-9_.-]{1,255}", name) is not None
            and name not in (".", "..")
            and re.fullmatch(r"[0-9a-f]{32}", checksum) is not None
            and re.fullmatch(r"[1-9][0-9]{0,12}", size) is not None,
            "fixed deposit checksum inventory differs",
        )
        pin = expected.get(acquisition.digest(name.encode()))
        require(
            pin is not None
            and pin["declared_md5"] == checksum
            and pin["source_size_bytes"] == int(size)
            and pin["opaque_object_id"] not in names,
            "fixed deposit checksum inventory differs",
        )
        assert pin is not None
        names[pin["opaque_object_id"]] = name
    require(len(names) == len(objects), "fixed deposit checksum inventory differs")
    return names


def select_pxd021561(
    work: Path, metadata: Record, contract: Record, qualification: Record
) -> dict[str, acquisition.Source]:
    """Validate the native source, current terms and complete MD5 closure first."""
    require(
        metadata["source_id"] == "PXD021561"
        and metadata["status"] == "complete_primary_response_enumerated"
        and metadata["source_file_count"] == contract["indexed_count"]
        and len(metadata["files"]) == contract["indexed_count"],
        "fixed deposit selection differs",
    )
    requests, complete = read_rows(work / "native-output" / "requests.jsonl")
    require(complete, "fixed payload request checkpoint incomplete")
    project, project_receipt = receive_response(work / "cache", endpoint("PXD021561"), requests)
    rows, file_receipt = receive_response(work / "cache", endpoint("PXD021561", True), requests)
    require(
        isinstance(project, dict)
        and {key: cast(Record, project).get(key) for key in contract["project_selection"]}
        == contract["project_selection"]
        and isinstance(rows, list)
        and len(cast(list[Any], rows)) == contract["indexed_count"],
        "fixed payload current declaration differs",
    )
    qualification["metadata_responses"] = [project_receipt, file_receipt]
    objects = cast(list[Record], contract["objects"])
    indexed = {item["name_sha256"]: item for item in objects if item["role"] != "provider_manifest"}
    current: set[str] = set()
    for raw_row, native in zip(cast(list[Record], rows), metadata["files"], strict=True):
        name = raw_row["fileName"]
        require(
            isinstance(name, str)
            and re.fullmatch(r"[A-Za-z0-9_.-]{1,255}", name) is not None
            and name not in (".", ".."),
            "fixed deposit selection differs",
        )
        pin = indexed.get(acquisition.digest(name.encode()))
        require(
            pin is not None
            and acquisition.digest(encoded(pxd021561_identity(raw_row)))
            == pin["source_identity_sha256"]
            and acquisition.digest(encoded(raw_row)) == native["source_record_sha256"]
            and pin["opaque_object_id"] not in current,
            "fixed deposit selection differs",
        )
        assert pin is not None
        current.add(pin["opaque_object_id"])
    require(len(current) == len(indexed), "fixed deposit selection differs")
    qualification["native_selection_sha256"] = acquisition.digest(encoded(metadata["files"]))
    limits = contract["limits"]
    path = work / "checksum-metadata"
    require(not path.exists() and not path.is_symlink(), "fixed deposit temporary path occupied")
    transfers: list[Record] = []
    qualification["metadata_transfer_attempts"] = transfers
    qualification["metadata_cleanup_complete"] = False
    owned = False
    names: dict[str, str] = {}
    try:
        with payload_deadline(limits["metadata_timeout_seconds"]):
            require(
                shutil.disk_usage(work).free
                >= limits["max_metadata_bytes"] + limits["reserve_bytes"],
                "fixed payload disk reserve unavailable",
            )
            source = acquisition.Source("PXD021561", "checksum-metadata", PXD021561_CHECKSUM_URL)
            batch = acquisition.Batch(
                "pxd021561-checksum-metadata",
                "fixed-pride-object",
                PXD021561_CONTRACT,
                PXD021561_CONTRACT_SHA256,
                PXD021561_CONTRACT_SHA256,
                (source,),
                {
                    "max_object_bytes": limits["max_metadata_bytes"],
                    "timeout_seconds": limits["metadata_timeout_seconds"],
                    "retries": limits["retries"],
                },
            )
            owned = True
            acquisition.download(source, path, batch, observations=transfers)
            require(
                path.stat().st_size <= limits["max_metadata_bytes"],
                "fixed deposit metadata bound",
            )
            raw = path.read_bytes()
            qualification["checksum_inventory_response"] = {
                "source_url": PXD021561_CHECKSUM_URL,
                "size_bytes": len(raw),
                "sha256": acquisition.digest(raw),
                "wire_bytes_verified": True,
                "redirect_observed": False,
                "cache_reused": False,
            }
            names = pxd021561_checksum_names(raw, contract)
    finally:
        qualification["metadata_transferred_bytes"] = sum(
            item["received_bytes"] for item in transfers
        )
        if owned and path.exists():
            path.unlink()
        qualification["metadata_cleanup_complete"] = not path.exists() and not path.is_symlink()
    return {
        item["opaque_object_id"]: acquisition.Source(
            "PXD021561",
            item["opaque_object_id"],
            PXD021561_BASE + names[item["opaque_object_id"]],
            item["source_size_bytes"],
        )
        for item in objects
    }


def qualify_pxd021561(work: Path, metadata: Record, report: Record) -> None:
    """Receive two independent whole-file groups; retain only bounded identities."""
    outcomes: list[Record] = []
    qualification: Record = {
        "source_id": "PXD021561",
        "contract_sha256": PXD021561_CONTRACT_SHA256,
        "status": "failed",
        "source_selection_verified": False,
        "source_checksum_algorithm": "MD5",
        "qualified_count": 0,
        "qualified_bytes": 0,
        "groups": outcomes,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "full_source_backup_complete": False,
        "scientific_admission": False,
    }
    report["pxd021561_qualification"] = qualification
    stage = "deposit_contract"
    try:
        contract = load_pxd021561_contract(ROOT)
        limits = contract["limits"]
        deadline = time.monotonic() + limits["qualification_timeout_seconds"]
        qualification["selected_count"] = contract["selected_count"]
        qualification["selected_bytes"] = contract["selected_bytes"]
        qualification["role_counts"] = contract["role_counts"]
        outcomes.extend(
            {
                "group_id": group["group_id"],
                "selected_count": group["selected_count"],
                "selected_bytes": group["selected_bytes"],
                "status": "held",
                "attempts": [],
                "qualified_count": 0,
                "qualified_bytes": 0,
            }
            for group in contract["groups"]
        )
        stage = "deposit_selection"
        selected = select_pxd021561(work, metadata, contract, qualification)
        qualification["source_selection_verified"] = True
        objects = {item["opaque_object_id"]: item for item in contract["objects"]}
        for group, outcome in zip(contract["groups"], outcomes, strict=True):
            group_deadline = min(deadline, time.monotonic() + limits["group_timeout_seconds"])
            for key in group["opaque_object_ids"]:
                source, pin = selected[key], objects[key]
                transfers: list[Record] = []
                attempt: Record = {
                    "opaque_object_id": key,
                    "role": pin["role"],
                    "source_file_category": pin["source_file_category"],
                    "declared_bytes": source.expected_bytes,
                    "source_checksum_algorithm": "MD5",
                    "source_checksum": pin["declared_md5"],
                    "status": "failed",
                    "download_attempted": False,
                    "transfer_attempts": transfers,
                }
                outcome["attempts"].append(attempt)
                path = work / "temporary-object"
                try:
                    require(
                        not path.exists() and not path.is_symlink(),
                        "fixed deposit temporary path occupied",
                    )
                    remaining = min(
                        limits["object_timeout_seconds"], int(group_deadline - time.monotonic())
                    )
                    with payload_deadline(remaining):
                        require(
                            shutil.disk_usage(work).free
                            >= pin["source_size_bytes"] + limits["reserve_bytes"],
                            "fixed payload disk reserve unavailable",
                        )
                        batch = acquisition.Batch(
                            "pxd021561-byte-qualification",
                            "fixed-pride-object",
                            PXD021561_CONTRACT,
                            PXD021561_CONTRACT_SHA256,
                            PXD021561_CONTRACT_SHA256,
                            (source,),
                            {
                                "max_object_bytes": limits["max_object_bytes"],
                                "timeout_seconds": remaining,
                                "retries": limits["retries"],
                            },
                        )
                        attempt["download_attempted"] = True
                        acquisition.download(source, path, batch, observations=transfers)
                        attempt["observed_bytes"] = path.stat().st_size
                        require(
                            attempt["observed_bytes"] == pin["source_size_bytes"],
                            "fixed payload size differs",
                        )
                        sha256 = hashlib.sha256()
                        md5 = hashlib.md5(usedforsecurity=False)
                        with path.open("rb") as stream:
                            while block := stream.read(acquisition.CHUNK):
                                sha256.update(block)
                                md5.update(block)
                        attempt.update(
                            observed_sha256=sha256.hexdigest(),
                            computed_md5=md5.hexdigest(),
                            declared_md5_matches=md5.hexdigest() == pin["declared_md5"],
                        )
                        require(attempt["declared_md5_matches"], "fixed deposit checksum differs")
                        attempt["status"] = "qualified"
                except Exception as error:
                    attempt.update(**failure_fields(error, "deposit_measurement"))
                finally:
                    try:
                        if attempt["download_attempted"] and path.exists():
                            attempt["file_bytes_at_cleanup"] = path.stat().st_size
                            path.unlink()
                    except Exception as error:
                        attempt.update(status="failed", **failure_fields(error, "deposit_cleanup"))
                    attempt["transferred_bytes"] = sum(item["received_bytes"] for item in transfers)
                    attempt["temporary_object_removed"] = (
                        not path.exists() and not path.is_symlink()
                    )
            attempts: list[Record] = outcome["attempts"]
            outcome["qualified_count"] = sum(row["status"] == "qualified" for row in attempts)
            outcome["qualified_bytes"] = sum(
                row["observed_bytes"] for row in attempts if row["status"] == "qualified"
            )
            outcome["qualified_role_counts"] = {
                role: sum(row["status"] == "qualified" and row["role"] == role for row in attempts)
                for role in contract["role_counts"]
            }
            outcome["status"] = (
                "qualified"
                if outcome["qualified_count"] == group["selected_count"]
                else "incomplete"
            )
        qualification["qualified_count"] = sum(group["qualified_count"] for group in outcomes)
        qualification["qualified_bytes"] = sum(group["qualified_bytes"] for group in outcomes)
        qualification["status"] = (
            "qualified"
            if all(group["status"] == "qualified" for group in outcomes)
            else "incomplete"
        )
    except Exception as error:
        qualification.update(**failure_fields(error, stage))
    finally:
        metadata["payloads_downloaded"] = any(
            item["received_bytes"] > 0
            for group in outcomes
            for row in group["attempts"]
            for item in row["transfer_attempts"]
        )


def load_pxd021060_contract(root: Path) -> Record:
    """Keep the complete census and its eight groups fixed for individual observations."""
    contract = acquisition.record(
        acquisition.local_path(root, PXD021060_CONTRACT),
        expected_digest=PXD021060_CONTRACT_SHA256,
    )
    objects = cast(list[Record], contract["objects"])
    groups = cast(list[Record], contract["groups"])
    by_id = {item["opaque_object_id"]: item for item in objects}
    grouped = [key for group in groups for key in group["opaque_object_ids"]]
    roles = {
        "raw_original": 29,
        "search_original": 3,
        "experimental_design": 1,
        "provider_notice": 1,
    }
    require(
        type(contract["schema_version"]) is int
        and contract["schema_version"] == 1
        and contract["record_type"] == "fixed_pxd021060_object_qualification"
        and contract["source_id"] == "PXD021060"
        and contract["indexed_count"] == 33
        and contract["selected_count"] == len(objects) == len(by_id) == 34
        and [item["object_index"] for item in objects] == list(range(34))
        and all(type(item["object_index"]) is int for item in objects)
        and contract["selected_bytes"]
        == sum(item["source_size_bytes"] for item in objects)
        == 25_685_635_044
        and len({item["name_sha256"] for item in objects}) == 34
        and contract["role_counts"] == roles
        and all(
            sum(item["role"] == role for item in objects) == count
            for role, count in roles.items()
        )
        and all(
            type(item["source_size_bytes"]) is int
            and 0 < item["source_size_bytes"] <= PXD021060_LIMITS["max_object_bytes"]
            and re.fullmatch(r"[0-9a-f]{64}", item["opaque_object_id"]) is not None
            and re.fullmatch(r"[0-9a-f]{64}", item["name_sha256"]) is not None
            and re.fullmatch(r"[0-9a-f]{32}", item["declared_md5"]) is not None
            for item in objects
        )
        and [item["role"] == "provider_notice" for item in objects] == [False] * 33 + [True]
        and objects[-1]["source_size_bytes"] == 3476
        and objects[-1]["source_identity_sha256"] is None
        and objects[-1]["source_file_category"] is None
        and contract["provider_base_url"] == PXD021060_BASE
        and contract["checksum_inventory_url"] == PXD021060_CHECKSUM_URL
        and contract["declared_checksum_algorithm"] == "MD5"
        and [group["group_id"] for group in groups]
        == [f"group-{index:02d}" for index in range(1, 9)]
        and grouped == [item["opaque_object_id"] for item in objects]
        and [index for group in groups for index in group["object_indices"]] == list(range(34))
        and all(
            group["selected_count"] == len(group["opaque_object_ids"])
            and group["selected_bytes"]
            == sum(by_id[key]["source_size_bytes"] for key in group["opaque_object_ids"])
            <= PXD021060_LIMITS["max_group_bytes"]
            and group["object_indices"]
            == [by_id[key]["object_index"] for key in group["opaque_object_ids"]]
            for group in groups
        )
        and contract["limits"] == PXD021060_LIMITS
        and all(type(value) is int for value in contract["limits"].values())
        and all(
            contract[key] is False
            for key in (
                "contents_reviewed",
                "disclosure_approved",
                "publication",
                "full_source_backup_complete",
                "scientific_admission",
            )
        ),
        "fixed deposit contract differs",
    )
    census = acquisition.record(
        acquisition.local_path(root, contract["census"]["path"]),
        expected_digest=contract["census"]["sha256"],
    )
    (census_source,) = [row for row in census["records"] if row["source_id"] == "PXD021060"]
    listed = cast(list[Record], census_source["publicly_listed_subset"]["objects"])
    require(
        len(listed) == 34
        and all(
            row["order"] == pin["object_index"] + 1
            and acquisition.digest(row["filename"].encode()) == pin["name_sha256"]
            and row["declared_bytes"] == pin["source_size_bytes"]
            and row["explicit_md5"] == pin["declared_md5"]
            for row, pin in zip(listed, objects, strict=True)
        )
        and [(group["selected_count"], group["selected_bytes"]) for group in groups]
        == [
            (group["object_count"], group["declared_original_bytes"])
            for group in census_source["original_order_groups"]
        ],
        "fixed deposit contract differs",
    )
    rights = acquisition.record(
        acquisition.local_path(root, contract["rights"]["path"]),
        expected_digest=contract["rights"]["sha256"],
    )
    (review,) = [row for row in rights["records"] if row["source_id"] == "PXD021060"]
    terms = review["project_terms"]
    require(
        terms["matched_accession"] == "PXD021060"
        and terms["label"]
        == contract["project_selection"]["license"]
        == "Creative Commons Public Domain (CC0)"
        and terms["sha256"] == contract["metadata_reference"]["project"]["sha256"]
        and terms["url"] == endpoint("PXD021060")
        and terms["status"] == 200,
        "fixed payload rights binding differs",
    )
    (source,) = [row for row in load_input(root) if row["source_id"] == "PXD021060"]
    require(
        source["human_clinical_source"] is False
        and source["cohort_class"] == "venom_only"
        and source["venom_taxa"] == ["Daboia russelii"],
        "fixed payload source classification differs",
    )
    return contract


def select_pxd021060(
    work: Path, metadata: Record, contract: Record, qualification: Record
) -> dict[str, acquisition.Source]:
    """Validate the native source, current terms and complete MD5 closure first."""
    require(
        metadata["source_id"] == "PXD021060"
        and metadata["status"] == "complete_primary_response_enumerated"
        and metadata["source_file_count"] == contract["indexed_count"]
        and len(metadata["files"]) == contract["indexed_count"],
        "fixed deposit selection differs",
    )
    requests, complete = read_rows(work / "native-output" / "requests.jsonl")
    require(complete, "fixed payload request checkpoint incomplete")
    project, project_receipt = receive_response(work / "cache", endpoint("PXD021060"), requests)
    rows, file_receipt = receive_response(work / "cache", endpoint("PXD021060", True), requests)
    require(
        isinstance(project, dict)
        and {key: cast(Record, project).get(key) for key in contract["project_selection"]}
        == contract["project_selection"]
        and isinstance(rows, list)
        and len(cast(list[Any], rows)) == contract["indexed_count"],
        "fixed payload current declaration differs",
    )
    qualification["metadata_responses"] = [project_receipt, file_receipt]
    objects = cast(list[Record], contract["objects"])
    indexed = {item["name_sha256"]: item for item in objects if item["role"] != "provider_notice"}
    current: set[str] = set()
    for raw_row, native in zip(cast(list[Record], rows), metadata["files"], strict=True):
        name = raw_row["fileName"]
        require(
            isinstance(name, str)
            and re.fullmatch(r"[A-Za-z0-9_.-]{1,255}", name) is not None
            and name not in (".", ".."),
            "fixed deposit selection differs",
        )
        pin = indexed.get(acquisition.digest(name.encode()))
        require(
            pin is not None
            and acquisition.digest(encoded(pxd021561_identity(raw_row)))
            == pin["source_identity_sha256"]
            and acquisition.digest(encoded(raw_row)) == native["source_record_sha256"]
            and pin["opaque_object_id"] == native["opaque_object_id"]
            and pin["opaque_object_id"] not in current,
            "fixed deposit selection differs",
        )
        assert pin is not None
        current.add(pin["opaque_object_id"])
    require(len(current) == len(indexed), "fixed deposit selection differs")
    qualification["native_selection_sha256"] = acquisition.digest(encoded(metadata["files"]))
    limits = contract["limits"]
    path = work / "checksum-metadata"
    require(not path.exists() and not path.is_symlink(), "fixed deposit temporary path occupied")
    transfers: list[Record] = []
    qualification["metadata_transfer_attempts"] = transfers
    qualification["metadata_cleanup_complete"] = False
    owned = False
    names: dict[str, str] = {}
    try:
        with payload_deadline(limits["metadata_timeout_seconds"]):
            require(
                shutil.disk_usage(work).free
                >= limits["max_metadata_bytes"] + limits["reserve_bytes"],
                "fixed payload disk reserve unavailable",
            )
            source = acquisition.Source("PXD021060", "checksum-metadata", PXD021060_CHECKSUM_URL)
            batch = acquisition.Batch(
                "pxd021060-checksum-metadata",
                "fixed-pride-object",
                PXD021060_CONTRACT,
                PXD021060_CONTRACT_SHA256,
                PXD021060_CONTRACT_SHA256,
                (source,),
                {
                    "max_object_bytes": limits["max_metadata_bytes"],
                    "timeout_seconds": limits["metadata_timeout_seconds"],
                    "retries": limits["retries"],
                },
            )
            owned = True
            acquisition.download(source, path, batch, observations=transfers)
            require(
                path.stat().st_size <= limits["max_metadata_bytes"],
                "fixed deposit metadata bound",
            )
            raw = path.read_bytes()
            qualification["checksum_inventory_response"] = {
                "metadata_kind": "explicit_md5_inventory",
                "size_bytes": len(raw),
                "sha256": acquisition.digest(raw),
                "wire_bytes_verified": True,
                "redirect_observed": False,
                "cache_reused": False,
            }
            names = pxd021561_checksum_names(raw, contract)
    finally:
        qualification["metadata_transferred_bytes"] = sum(
            item["received_bytes"] for item in transfers
        )
        if owned and path.exists():
            path.unlink()
        qualification["metadata_cleanup_complete"] = not path.exists() and not path.is_symlink()
    return {
        item["opaque_object_id"]: acquisition.Source(
            "PXD021060",
            item["opaque_object_id"],
            PXD021060_BASE + names[item["opaque_object_id"]],
            item["source_size_bytes"],
        )
        for item in objects
    }


def load_pxd021561_recovery_contract(root: Path) -> Record:
    contract = acquisition.record(
        acquisition.local_path(root, PXD021561_RECOVERY_CONTRACT),
        expected_digest=PXD021561_RECOVERY_SHA256,
    )
    require(
        contract["source_id"] == "PXD021561"
        and contract["dialect"] == "one_object_per_job_pxd021561_recovery"
        and contract["object_indices"] == list(range(34))
        and contract["qualification_contract"]["sha256"] == PXD021561_CONTRACT_SHA256
        and contract["source_binding_paths"] == CODE + [PXD021561_RECOVERY_CONTRACT]
        and contract["limits"] == PXD021561_LIMITS,
        "fixed recovery contract differs",
    )
    return load_pxd021561_contract(root)


def qualify_complete_pride_object(
    work: Path, metadata: Record, report: Record, index: int, *, pxd021561: bool = False
) -> None:
    """Share one bounded transfer for the two fixed complete-deposit contracts."""
    accession = "PXD021561" if pxd021561 else "PXD021060"
    contract_path = PXD021561_CONTRACT if pxd021561 else PXD021060_CONTRACT
    contract_sha = PXD021561_CONTRACT_SHA256 if pxd021561 else PXD021060_CONTRACT_SHA256
    qualification: Record = {
        "source_id": accession,
        "record_type": f"fixed_{accession.lower()}_object_qualification",
        "contract_sha256": contract_sha,
        "object_index": index,
        "indexed_objects": 32 if pxd021561 else 33,
        "deposit_objects": 34,
        "selected_count": 1,
        "source_selection_verified": False,
        "status": "failed",
        "attempts": [],
        "qualified_count": 0,
        "qualified_bytes": 0,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "full_source_backup_complete": False,
        "scientific_admission": False,
        "provider_checksum_algorithm_explicit": True,
        "source_checksum_algorithm": "MD5",
        "group_qualified": False,
    }
    report["pxd021561_recovery" if pxd021561 else "pxd021060_qualification"] = qualification
    started = time.monotonic()
    stage = "deposit_contract"
    try:
        require(type(index) is int and 0 <= index < 34, "fixed deposit object index differs")
        contract = (
            load_pxd021561_recovery_contract(ROOT)
            if pxd021561
            else load_pxd021060_contract(ROOT)
        )
        limits = cast(dict[str, int], contract["limits"])
        stage = "deposit_selection"
        selector = select_pxd021561 if pxd021561 else select_pxd021060
        sources = selector(work, metadata, contract, qualification)
        pin = cast(list[Record], contract["objects"])[index]
        source = sources[pin["opaque_object_id"]]
        (group,) = [
            group
            for group in contract["groups"]
            if pin["opaque_object_id"] in group["opaque_object_ids"]
        ]
        qualification.update(
            source_selection_verified=True,
            qualified_role_counts={role: 0 for role in contract["role_counts"]},
            group_id=group["group_id"],
            group_selected_count=group["selected_count"],
            group_selected_bytes=group["selected_bytes"],
        )
        transfers: list[Record] = []
        attempt: Record = {
            "opaque_object_id": pin["opaque_object_id"],
            "source_identity_sha256": pin["source_identity_sha256"],
            "source_file_category": pin["source_file_category"],
            "role": pin["role"],
            "declared_bytes": pin["source_size_bytes"],
            "declared_md5": pin["declared_md5"],
            "source_checksum_algorithm": "MD5",
            "download_attempted": False,
            "status": "failed",
            "transfer_attempts": transfers,
        }
        qualification["attempts"].append(attempt)
        path = work / "temporary-object"
        stage = "deposit_measurement"
        try:
            require(
                not path.exists() and not path.is_symlink(),
                "fixed deposit temporary path occupied",
            )
            remaining = min(
                limits["object_timeout_seconds"],
                int(limits["qualification_timeout_seconds"] - (time.monotonic() - started)),
            )
            with payload_deadline(remaining):
                require(
                    shutil.disk_usage(work).free
                    >= pin["source_size_bytes"] + limits["reserve_bytes"],
                    "fixed payload disk reserve unavailable",
                )
                batch = acquisition.Batch(
                    "pxd021561-object-recovery" if pxd021561 else "pxd021060-object-qualification",
                    "fixed-pride-object",
                    contract_path,
                    contract_sha,
                    contract_sha,
                    (source,),
                    {
                        "max_object_bytes": limits["max_object_bytes"],
                        "timeout_seconds": remaining,
                        "retries": limits["retries"],
                    },
                )
                attempt["download_attempted"] = True
                acquisition.download(
                    source, path, batch, observations=transfers, exact_size_restart=True
                )
                attempt["observed_bytes"] = path.stat().st_size
                require(
                    attempt["observed_bytes"] == pin["source_size_bytes"],
                    "fixed payload size differs",
                )
                sha256 = hashlib.sha256()
                md5 = hashlib.md5(usedforsecurity=False)
                with path.open("rb") as stream:
                    while block := stream.read(acquisition.CHUNK):
                        sha256.update(block)
                        md5.update(block)
                attempt.update(
                    observed_sha256=sha256.hexdigest(),
                    computed_md5=md5.hexdigest(),
                    declared_md5_matches=md5.hexdigest() == pin["declared_md5"],
                )
                require(attempt["declared_md5_matches"], "fixed deposit checksum differs")
                attempt["status"] = "qualified"
        except Exception as error:
            attempt.update(failure_fields(error, stage))
            if isinstance(error, IncompleteRead):
                attempt["error_code"] = "payload_short_response"
            elif isinstance(error, TimeoutError):
                attempt["error_code"] = "payload_socket_timeout"
            elif isinstance(error, urllib.error.HTTPError):
                attempt["error_code"] = "payload_http_error"
            elif isinstance(error, OSError):
                attempt["error_code"] = "payload_transport_error"
        finally:
            try:
                if attempt["download_attempted"] and path.exists():
                    attempt["file_bytes_at_cleanup"] = path.stat().st_size
                    path.unlink()
            except OSError:
                attempt.update(
                    status="failed",
                    failure_stage="deposit_cleanup",
                    error_code="payload_cleanup_failed",
                )
            attempt["transferred_bytes"] = sum(item["received_bytes"] for item in transfers)
            attempt["temporary_object_removed"] = not path.exists() and not path.is_symlink()
            if not attempt["temporary_object_removed"]:
                attempt["status"] = "failed"
        if attempt["status"] == "qualified":
            qualification.update(
                status="qualified",
                qualified_count=1,
                qualified_bytes=attempt["observed_bytes"],
                qualified_role_counts={
                    role: int(role == pin["role"]) for role in contract["role_counts"]
                },
            )
    except Exception as error:
        qualification.update(failure_fields(error, stage))
    finally:
        metadata["payloads_downloaded"] = any(
            item["received_bytes"] > 0
            for attempt in qualification["attempts"]
            for item in attempt["transfer_attempts"]
        )


def qualify_pxd021060_object(work: Path, metadata: Record, report: Record, index: int) -> None:
    """Preserve the existing PXD021060 per-object entry point."""
    qualify_complete_pride_object(work, metadata, report, index)


def qualify_pxd021561_object(work: Path, metadata: Record, report: Record, index: int) -> None:
    """Recover one fixed PXD021561 original without claiming its full group."""
    qualify_complete_pride_object(work, metadata, report, index, pxd021561=True)


def external_path(path: Path, *, absent: bool = True) -> Path:
    result = acquisition.local_path(path.absolute().parent, path.name)
    require(
        result.resolve() == result.absolute()
        and not result.is_relative_to(ROOT.resolve())
        and (not absent or not result.exists()),
        "a new canonical external path is required",
    )
    return result


def load_pride_listed_contract(root: Path, accession: str) -> Record:
    """Bind only the three reviewed listed subsets and retain their unlocated declarations."""
    require(accession in PRIDE_LISTED_SUBSETS, "fixed listed subset source differs")
    spec = PRIDE_LISTED_SUBSETS[accession]
    contract = acquisition.record(
        acquisition.local_path(root, spec["contract"]), expected_digest=spec["sha256"]
    )
    objects = cast(list[Record], contract["objects"])
    held = cast(list[Record], contract["held_checksum_declarations"])
    groups = cast(list[Record], contract["groups"])
    declarations = [*objects, *held]
    by_id = {item["opaque_object_id"]: item for item in objects}
    limits = {**PXD021060_LIMITS, "max_object_bytes": spec["max_object_bytes"]}
    require(
        type(contract["schema_version"]) is int
        and contract["schema_version"] == 1
        and contract["record_type"] == "fixed_pride_listed_subset_object_qualification"
        and contract["source_id"] == accession
        and all(
            contract[key] == spec[key]
            for key in (
                "indexed_count",
                "selected_count",
                "selected_bytes",
                "checksum_declared_count",
                "checksum_declared_bytes",
            )
        )
        and len(objects) == len(by_id) == spec["selected_count"]
        and len(held) == 1
        and len(declarations) == spec["checksum_declared_count"]
        and len({item["opaque_object_id"] for item in declarations}) == len(declarations)
        and len({item["name_sha256"] for item in declarations}) == len(declarations)
        and [item["object_index"] for item in objects] == list(range(spec["selected_count"]))
        and all(type(item["object_index"]) is int for item in objects)
        and sum(item["source_size_bytes"] for item in objects) == spec["selected_bytes"]
        and sum(item["source_size_bytes"] for item in declarations)
        == spec["checksum_declared_bytes"]
        and all(
            type(item["source_size_bytes"]) is int
            and 0 < item["source_size_bytes"] <= spec["max_object_bytes"]
            and re.fullmatch(r"[0-9a-f]{64}", item["opaque_object_id"]) is not None
            and re.fullmatch(r"[0-9a-f]{64}", item["name_sha256"]) is not None
            and re.fullmatch(r"[0-9a-f]{32}", item["declared_md5"]) is not None
            for item in declarations
        )
        and [item["source_file_category"] is None for item in objects]
        == [False] * spec["indexed_count"]
        + [True] * (spec["selected_count"] - spec["indexed_count"])
        and all(
            item["source_identity_sha256"] is None
            and item["historical_source_record_sha256"] is None
            and item["role"] == "provider_checksum_inventory"
            for item in objects
            if item["source_file_category"] is None
        )
        and all(
            item["role"] == "unlocated_checksum_declaration"
            and item["confirmed_public_locator"] is None
            and item["selected_for_bytes"] is False
            and item["original_bytes_verified"] is False
            and item["status"] == "held_public_route_unresolved"
            for item in held
        )
        and sum(contract["role_counts"].values()) == spec["selected_count"]
        and all(
            sum(item["role"] == role for item in objects) == count
            for role, count in contract["role_counts"].items()
        )
        and contract["provider_base_url"] == spec["base_url"]
        and contract["checksum_inventory_url"] == spec["checksum_url"]
        and contract["declared_checksum_algorithm"] == "MD5"
        and len(groups) == spec["group_count"]
        and [group["group_id"] for group in groups]
        == [f"group-{index:02d}" for index in range(1, spec["group_count"] + 1)]
        and [index for group in groups for index in group["object_indices"]]
        == list(range(spec["selected_count"]))
        and [key for group in groups for key in group["opaque_object_ids"]]
        == [item["opaque_object_id"] for item in objects]
        and all(
            group["selected_count"] == len(group["opaque_object_ids"])
            and group["selected_bytes"]
            == sum(by_id[key]["source_size_bytes"] for key in group["opaque_object_ids"])
            <= limits["max_group_bytes"]
            and group["object_indices"]
            == [by_id[key]["object_index"] for key in group["opaque_object_ids"]]
            for group in groups
        )
        and contract["limits"] == limits
        and all(type(value) is int for value in contract["limits"].values())
        and all(
            contract[key] is False
            for key in (
                "contents_reviewed",
                "disclosure_approved",
                "publication",
                "full_source_backup_complete",
                "scientific_admission",
            )
        ),
        "fixed deposit contract differs",
    )
    census = acquisition.record(
        acquisition.local_path(root, contract["census"]["path"]),
        expected_digest=contract["census"]["sha256"],
    )
    (census_source,) = [row for row in census["records"] if row["source_id"] == accession]
    listed = cast(list[Record], census_source["publicly_listed_subset"]["objects"])
    unlocated = cast(list[Record], census_source["held_checksum_companions"])
    roles = {
        "RAW": "raw_original",
        "PEAK": "peak_original",
        "SEARCH": "search_original",
        "OTHER": "other_deposit_object",
        "FASTA": "sequence_reference",
        "EXPERIMENTAL DESIGN": "experimental_design",
        "provider_companion": "provider_checksum_inventory",
    }
    require(
        len(listed) == len(objects)
        and len(unlocated) == len(held)
        and all(
            row["order"] == pin["object_index"] + 1
            and acquisition.digest(row["filename"].encode()) == pin["name_sha256"]
            and row["declared_bytes"] == pin["source_size_bytes"]
            and row["explicit_md5"] == pin["declared_md5"]
            and roles[row["category"]] == pin["role"]
            and row["https_request_locator"] == spec["base_url"] + row["filename"]
            and (
                row["native_opaque_object_id"]
                or acquisition.digest(encoded([accession, pin["role"], row["filename"]]))
            )
            == pin["opaque_object_id"]
            for row, pin in zip(listed, objects, strict=True)
        )
        and all(
            acquisition.digest(row["filename"].encode()) == pin["name_sha256"]
            and row["declared_bytes"] == pin["source_size_bytes"]
            and row["provider_declared_checksum"] == pin["declared_md5"]
            and row["provider_declared_algorithm"] == "MD5"
            and row["checksum_inventory_position"] == pin["checksum_inventory_position"]
            and row["confirmed_public_locator"] is None
            and acquisition.digest(
                encoded([accession, "unlocated_checksum_declaration", row["filename"]])
            )
            == pin["opaque_object_id"]
            for row, pin in zip(unlocated, held, strict=True)
        )
        and [(group["selected_count"], group["selected_bytes"]) for group in groups]
        == [
            (group["object_count"], group["declared_original_bytes"])
            for group in census_source["original_order_groups"]
        ]
        and contract["source_category_counts"]
        == census_source["publicly_listed_subset"]["source_category_counts"]
        and contract["retained_holds"]
        == {
            "linked_modality": census_source["linked_modality_hold"],
            "taxonomy": census_source["taxonomy_hold"],
        },
        "fixed deposit contract differs",
    )
    rights = acquisition.record(
        acquisition.local_path(root, contract["rights"]["path"]),
        expected_digest=contract["rights"]["sha256"],
    )
    (review,) = [row for row in rights["records"] if row["source_id"] == accession]
    terms = review["project_terms"]
    require(
        terms["matched_accession"] == accession
        and terms["label"]
        == contract["project_selection"]["license"]
        == "Creative Commons Public Domain (CC0)"
        and terms["sha256"] == contract["metadata_reference"]["project"]["sha256"]
        and terms["url"] == endpoint(accession)
        and terms["status"] == 200,
        "fixed payload rights binding differs",
    )
    (source,) = [row for row in load_input(root) if row["source_id"] == accession]
    require(
        source["human_clinical_source"] is False
        and source["cohort_class"]
        == contract["rights"]["cohort_class"]
        == census_source["source_catalogue"]["cohort_class"]
        and source["venom_taxa"]
        == contract["rights"]["catalogue_taxa"]
        == census_source["source_catalogue"]["venom_taxa"],
        "fixed payload source classification differs",
    )
    return contract


def select_pride_listed_source(
    work: Path, metadata: Record, contract: Record, qualification: Record
) -> dict[str, acquisition.Source]:
    """Validate the full declarations; construct routes only for the fixed listed subset."""
    accession = cast(str, contract["source_id"])
    require(accession in PRIDE_LISTED_SUBSETS, "fixed listed subset source differs")
    spec = PRIDE_LISTED_SUBSETS[accession]
    require(
        metadata["source_id"] == accession
        and metadata["status"] == "complete_primary_response_enumerated"
        and metadata["source_file_count"] == contract["indexed_count"]
        and len(metadata["files"]) == contract["indexed_count"],
        "fixed deposit selection differs",
    )
    requests, complete = read_rows(work / "native-output" / "requests.jsonl")
    require(complete, "fixed payload request checkpoint incomplete")
    project, project_receipt = receive_response(work / "cache", endpoint(accession), requests)
    rows, file_receipt = receive_response(work / "cache", endpoint(accession, True), requests)
    require(
        isinstance(project, dict)
        and {key: cast(Record, project).get(key) for key in contract["project_selection"]}
        == contract["project_selection"]
        and isinstance(rows, list)
        and len(cast(list[Any], rows)) == contract["indexed_count"],
        "fixed payload current declaration differs",
    )
    qualification["metadata_responses"] = [project_receipt, file_receipt]
    objects = cast(list[Record], contract["objects"])
    indexed = {
        item["name_sha256"]: item
        for item in objects
        if item["source_file_category"] is not None
    }
    current: set[str] = set()
    for raw_row, native in zip(cast(list[Record], rows), metadata["files"], strict=True):
        name = raw_row["fileName"]
        require(
            isinstance(name, str)
            and re.fullmatch(r"[A-Za-z0-9_.-]{1,255}", name) is not None
            and name not in (".", ".."),
            "fixed deposit selection differs",
        )
        pin = indexed.get(acquisition.digest(name.encode()))
        require(
            pin is not None
            and acquisition.digest(encoded(pxd021561_identity(raw_row)))
            == pin["source_identity_sha256"]
            and acquisition.digest(encoded(raw_row)) == native["source_record_sha256"]
            and pin["opaque_object_id"] == native["opaque_object_id"]
            and pin["opaque_object_id"] not in current,
            "fixed deposit selection differs",
        )
        assert pin is not None
        current.add(pin["opaque_object_id"])
    require(len(current) == len(indexed), "fixed deposit selection differs")
    qualification["native_selection_sha256"] = acquisition.digest(encoded(metadata["files"]))
    limits = contract["limits"]
    path = work / "checksum-metadata"
    require(not path.exists() and not path.is_symlink(), "fixed deposit temporary path occupied")
    transfers: list[Record] = []
    qualification["metadata_transfer_attempts"] = transfers
    qualification["metadata_cleanup_complete"] = False
    owned = False
    names: dict[str, str] = {}
    try:
        with payload_deadline(limits["metadata_timeout_seconds"]):
            require(
                shutil.disk_usage(work).free
                >= limits["max_metadata_bytes"] + limits["reserve_bytes"],
                "fixed payload disk reserve unavailable",
            )
            source = acquisition.Source(accession, "checksum-metadata", spec["checksum_url"])
            batch = acquisition.Batch(
                f"{accession.lower()}-checksum-metadata",
                "fixed-pride-object",
                spec["contract"],
                spec["sha256"],
                spec["sha256"],
                (source,),
                {
                    "max_object_bytes": limits["max_metadata_bytes"],
                    "timeout_seconds": limits["metadata_timeout_seconds"],
                    "retries": limits["retries"],
                },
            )
            owned = True
            acquisition.download(source, path, batch, observations=transfers)
            require(
                path.stat().st_size <= limits["max_metadata_bytes"],
                "fixed deposit metadata bound",
            )
            raw = path.read_bytes()
            qualification["checksum_inventory_response"] = {
                "metadata_kind": "explicit_md5_inventory",
                "size_bytes": len(raw),
                "sha256": acquisition.digest(raw),
                "wire_bytes_verified": True,
                "redirect_observed": False,
                "cache_reused": False,
            }
            checksum_contract = {
                **contract,
                "objects": [*objects, *contract["held_checksum_declarations"]],
            }
            names = pxd021561_checksum_names(raw, checksum_contract)
            qualification["checksum_declarations_verified"] = len(names)
            qualification["unlocated_declarations_verified"] = len(
                contract["held_checksum_declarations"]
            )
    finally:
        qualification["metadata_transferred_bytes"] = sum(
            item["received_bytes"] for item in transfers
        )
        if owned and path.exists():
            path.unlink()
        qualification["metadata_cleanup_complete"] = not path.exists() and not path.is_symlink()
    return {
        item["opaque_object_id"]: acquisition.Source(
            accession,
            item["opaque_object_id"],
            spec["base_url"] + names[item["opaque_object_id"]],
            item["source_size_bytes"],
        )
        for item in objects
    }

def qualify_pride_listed_object(
    work: Path, metadata: Record, report: Record, accession: str, index: int
) -> None:
    """Observe one listed object while retaining all unlocated and scientific holds."""
    require(accession in PRIDE_LISTED_SUBSETS, "fixed listed subset source differs")
    spec = PRIDE_LISTED_SUBSETS[accession]
    qualification: Record = {
        "source_id": accession,
        "record_type": "fixed_pride_listed_subset_object_qualification",
        "contract_sha256": spec["sha256"],
        "object_index": index,
        "indexed_objects": spec["indexed_count"],
        "listed_objects": spec["selected_count"],
        "checksum_declared_objects": spec["checksum_declared_count"],
        "unlocated_declaration_count": spec["checksum_declared_count"] - spec["selected_count"],
        "unlocated_qualified_count": 0,
        "selected_count": 1,
        "source_selection_verified": False,
        "status": "failed",
        "attempts": [],
        "qualified_count": 0,
        "qualified_bytes": 0,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "full_source_backup_complete": False,
        "scientific_admission": False,
        "provider_checksum_algorithm_explicit": True,
        "source_checksum_algorithm": "MD5",
        "group_qualified": False,
    }
    report["listed_subset_qualification"] = qualification
    started = time.monotonic()
    stage = "deposit_contract"
    try:
        require(
            type(index) is int and 0 <= index < spec["selected_count"],
            "fixed deposit object index differs",
        )
        contract = load_pride_listed_contract(ROOT, accession)
        limits = cast(dict[str, int], contract["limits"])
        stage = "deposit_selection"
        sources = select_pride_listed_source(work, metadata, contract, qualification)
        pin = cast(list[Record], contract["objects"])[index]
        source = sources[pin["opaque_object_id"]]
        (group,) = [group for group in contract["groups"] if index in group["object_indices"]]
        qualification.update(
            source_selection_verified=True,
            unlocated_declared_bytes=sum(
                item["source_size_bytes"] for item in contract["held_checksum_declarations"]
            ),
            taxonomy_discrepancy_retained=contract["retained_holds"]["taxonomy"] is not None,
            linked_modality_unresolved=contract["retained_holds"]["linked_modality"] is not None,
            qualified_role_counts={role: 0 for role in contract["role_counts"]},
            group_id=group["group_id"],
            group_selected_count=group["selected_count"],
            group_selected_bytes=group["selected_bytes"],
        )
        transfers: list[Record] = []
        attempt: Record = {
            "opaque_object_id": pin["opaque_object_id"],
            "source_identity_sha256": pin["source_identity_sha256"],
            "source_file_category": pin["source_file_category"],
            "role": pin["role"],
            "declared_bytes": pin["source_size_bytes"],
            "declared_md5": pin["declared_md5"],
            "source_checksum_algorithm": "MD5",
            "download_attempted": False,
            "status": "failed",
            "transfer_attempts": transfers,
        }
        qualification["attempts"].append(attempt)
        path = work / "temporary-object"
        stage = "deposit_measurement"
        try:
            require(
                not path.exists() and not path.is_symlink(),
                "fixed deposit temporary path occupied",
            )
            remaining = min(
                limits["object_timeout_seconds"],
                int(limits["qualification_timeout_seconds"] - (time.monotonic() - started)),
            )
            with payload_deadline(remaining):
                require(
                    shutil.disk_usage(work).free
                    >= pin["source_size_bytes"] + limits["reserve_bytes"],
                    "fixed payload disk reserve unavailable",
                )
                batch = acquisition.Batch(
                    f"{accession.lower()}-listed-object-qualification",
                    "fixed-pride-object",
                    spec["contract"],
                    spec["sha256"],
                    spec["sha256"],
                    (source,),
                    {
                        "max_object_bytes": limits["max_object_bytes"],
                        "timeout_seconds": remaining,
                        "retries": limits["retries"],
                    },
                )
                attempt["download_attempted"] = True
                acquisition.download(
                    source, path, batch, observations=transfers, exact_size_restart=True
                )
                attempt["observed_bytes"] = path.stat().st_size
                require(
                    attempt["observed_bytes"] == pin["source_size_bytes"],
                    "fixed payload size differs",
                )
                sha256 = hashlib.sha256()
                md5 = hashlib.md5(usedforsecurity=False)
                with path.open("rb") as stream:
                    while block := stream.read(acquisition.CHUNK):
                        sha256.update(block)
                        md5.update(block)
                attempt.update(
                    observed_sha256=sha256.hexdigest(),
                    computed_md5=md5.hexdigest(),
                    declared_md5_matches=md5.hexdigest() == pin["declared_md5"],
                )
                require(attempt["declared_md5_matches"], "fixed deposit checksum differs")
                attempt["status"] = "qualified"
        except Exception as error:
            attempt.update(failure_fields(error, stage))
            if isinstance(error, IncompleteRead):
                attempt["error_code"] = "payload_short_response"
            elif isinstance(error, TimeoutError):
                attempt["error_code"] = "payload_socket_timeout"
            elif isinstance(error, urllib.error.HTTPError):
                attempt["error_code"] = "payload_http_error"
            elif isinstance(error, OSError):
                attempt["error_code"] = "payload_transport_error"
        finally:
            try:
                if attempt["download_attempted"] and path.exists():
                    attempt["file_bytes_at_cleanup"] = path.stat().st_size
                    path.unlink()
            except OSError:
                attempt.update(
                    status="failed",
                    failure_stage="deposit_cleanup",
                    error_code="payload_cleanup_failed",
                )
            attempt["transferred_bytes"] = sum(item["received_bytes"] for item in transfers)
            attempt["temporary_object_removed"] = not path.exists() and not path.is_symlink()
            if not attempt["temporary_object_removed"]:
                attempt["status"] = "failed"
        if attempt["status"] == "qualified":
            qualification.update(
                status="qualified",
                qualified_count=1,
                qualified_bytes=attempt["observed_bytes"],
                qualified_role_counts={
                    role: int(role == pin["role"]) for role in contract["role_counts"]
                },
            )
    except Exception as error:
        qualification.update(failure_fields(error, stage))
    finally:
        metadata["payloads_downloaded"] = any(
            item["received_bytes"] > 0
            for attempt in qualification["attempts"]
            for item in attempt["transfer_attempts"]
        )

def enumerate_sources(
    root: Path,
    work: Path,
    sources: list[Record],
    receipt: Record,
    *,
    qualify_payloads: bool = False,
    qualify_pxd021561_bytes: bool = False,
    pxd016503_recovery_index: int | None = None,
    pxd021060_object_index: int | None = None,
    pxd021561_recovery_index: int | None = None,
    listed_subset_selection: tuple[str, int] | None = None,
) -> None:
    require(
        sum(
            (
                qualify_payloads,
                qualify_pxd021561_bytes,
                pxd016503_recovery_index is not None,
                pxd021060_object_index is not None,
                pxd021561_recovery_index is not None,
                listed_subset_selection is not None,
            )
        ) <= 1,
        "fixed payload selectors conflict",
    )
    if listed_subset_selection is not None:
        accession, index = listed_subset_selection
        require(accession in PRIDE_LISTED_SUBSETS, "fixed listed subset source differs")
        require(
            type(index) is int and 0 <= index < PRIDE_LISTED_SUBSETS[accession]["selected_count"],
            "fixed deposit object index differs",
        )
    work = external_path(work)
    work.mkdir(mode=0o700)
    receipt["raw_metadata_cleanup_complete"] = False
    try:
        registry = {"datasets": [{"accession": accession} for accession in PRIDE_IDS]}
        (work / "registry.json").write_bytes(encoded(registry))
        receipt["native_registry_sha256"] = acquisition.digest(encoded(registry))
        runtime = subprocess.check_output(
            ["rustc", "+1.95.0", "--version"], text=True, timeout=30, stderr=subprocess.PIPE
        ).strip()
        require(
            re.fullmatch(r"rustc 1\.95\.0 \([0-9a-f]{7,40} [0-9]{4}-[0-9]{2}-[0-9]{2}\)", runtime)
            is not None,
            "native runtime differs",
        )
        receipt["native_runtime"] = runtime
        command = [
            "cargo",
            "+1.95.0",
            "run",
            "--locked",
            "--release",
            "--manifest-path",
            str(root / "tools/catalogue/Cargo.toml"),
            "--",
            "--registry",
            str(work / "registry.json"),
            "--out",
            str(work / "native-output"),
            "--cache",
            str(work / "cache"),
            "--refresh",
        ]
        env = {**os.environ, "CARGO_TARGET_DIR": str(work / "native-target")}
        with (work / "native.stdout").open("xb") as out, (work / "native.stderr").open("xb") as err:
            with subprocess.Popen(
                command,
                cwd=root,
                env=env,
                stdout=out,
                stderr=err,
                start_new_session=True,
            ) as process:
                try:
                    receipt["native_exit_code"] = process.wait(
                        timeout=LIMITS["native_timeout_seconds"]
                    )
                    receipt["native_timed_out"] = False
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=30)
                    receipt["native_exit_code"] = None
                    receipt["native_timed_out"] = True
        rows = receive_checkpoints(work, sources)
        complete = sum(row["status"] == "complete_primary_response_enumerated" for row in rows)
        receipt.update(
            records=rows,
            complete_primary_response_count=complete,
            not_enumerated_source_count=len(SOURCE_IDS) - len(PRIDE_IDS),
            status=(
                "fixed_native_subset_enumerated"
                if complete == len(PRIDE_IDS)
                and receipt.get("native_exit_code") == 0
                and not receipt.get("native_timed_out")
                else "partial_metadata_inventory"
            ),
        )
        if qualify_payloads:
            (selected,) = [row for row in rows if row["source_id"] == "PXD016503"]
            qualify_pxd016503(work, selected, receipt)
        if pxd016503_recovery_index is not None:
            (selected,) = [row for row in rows if row["source_id"] == "PXD016503"]
            qualify_pxd016503_recovery(work, selected, receipt, pxd016503_recovery_index)
        if qualify_pxd021561_bytes:
            (selected,) = [row for row in rows if row["source_id"] == "PXD021561"]
            qualify_pxd021561(work, selected, receipt)
        if pxd021561_recovery_index is not None:
            (selected,) = [row for row in rows if row["source_id"] == "PXD021561"]
            qualify_pxd021561_object(work, selected, receipt, pxd021561_recovery_index)
        if pxd021060_object_index is not None:
            (selected,) = [row for row in rows if row["source_id"] == "PXD021060"]
            qualify_pxd021060_object(work, selected, receipt, pxd021060_object_index)
        if listed_subset_selection is not None:
            accession, index = listed_subset_selection
            (selected,) = [row for row in rows if row["source_id"] == accession]
            qualify_pride_listed_object(work, selected, receipt, accession, index)
    finally:
        try:
            shutil.rmtree(work)
        finally:
            complete = not work.exists() and not work.is_symlink()
            receipt["raw_metadata_cleanup_complete"] = complete
        if any(
            (
                qualify_payloads,
                qualify_pxd021561_bytes,
                pxd016503_recovery_index is not None,
                pxd021060_object_index is not None,
                pxd021561_recovery_index is not None,
                listed_subset_selection is not None,
            )
        ):
            receipt["temporary_originals_cleanup_complete"] = complete
        require(complete, "metadata work cleanup is incomplete")


def write_receipt(path: Path, work: Path, receipt: Record) -> None:
    raw = encoded(receipt)
    require(len(raw) <= LIMITS["max_receipt_bytes"], "metadata receipt exceeds bound")
    path = external_path(path)
    require(not path.is_relative_to(work.absolute()), "receipt is inside ephemeral work")
    path.parent.mkdir(parents=True, exist_ok=True)
    path = external_path(path)
    with path.open("xb") as stream:
        stream.write(raw)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--qualify-pxd016503", action="store_true")
    parser.add_argument("--qualify-pxd021561", action="store_true")
    parser.add_argument("--recover-pxd016503-object", type=int, choices=range(12))
    parser.add_argument("--recover-pxd021561-object", type=int, choices=range(34))
    parser.add_argument("--qualify-pxd021060-object", type=int, choices=range(34))
    parser.add_argument("--qualify-pxd056368-object", type=int, choices=range(35))
    parser.add_argument("--qualify-pxd066016-object", type=int, choices=range(27))
    parser.add_argument("--qualify-pxd073641-object", type=int, choices=range(42))
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args(argv)
    receipt: Record = {
        "schema_version": 1,
        "inventory_id": INPUT["inventory_id"],
        "source_revision": args.source_revision,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "status": "failed",
        "started_at_utc": datetime.now(UTC).isoformat(),
        "records": [],
        "publication": False,
        "scientific_admission": False,
        "full_source_backup_complete": False,
        "raw_metadata_cleanup_complete": None,
        "provider_errors_disclosed": False,
        "filename_and_locations_disclosed": False,
    }
    recovery_index = args.recover_pxd016503_object
    pxd021060_index = args.qualify_pxd021060_object
    pxd021561_index = args.recover_pxd021561_object
    listed_choices = (
        ("PXD056368", args.qualify_pxd056368_object),
        ("PXD066016", args.qualify_pxd066016_object),
        ("PXD073641", args.qualify_pxd073641_object),
    )
    selected_listed = [
        (accession, index) for accession, index in listed_choices if index is not None
    ]
    listed_selection = selected_listed[0] if len(selected_listed) == 1 else None
    if recovery_index is not None:
        receipt.update(
            source_before_validated=False,
            source_after_validated=False,
            recovery_contract_sha256=PXD016503_RECOVERY_SHA256,
        )
    if pxd021561_index is not None:
        receipt.update(
            source_before_validated=False,
            source_after_validated=False,
            pxd021561_recovery_contract_sha256=PXD021561_RECOVERY_SHA256,
        )
    if pxd021060_index is not None:
        receipt.update(
            source_before_validated=False,
            source_after_validated=False,
            pxd021060_contract_sha256=PXD021060_CONTRACT_SHA256,
        )
    if listed_selection is not None:
        receipt.update(
            source_before_validated=False,
            source_after_validated=False,
            listed_subset_source_id=listed_selection[0],
            listed_subset_contract_sha256=PRIDE_LISTED_SUBSETS[listed_selection[0]]["sha256"],
        )
    stage = "paths"
    try:
        destination = external_path(args.receipt)
        work = external_path(args.work_dir)
        require(not destination.is_relative_to(work), "receipt is inside ephemeral work")
        selected_modes = (
            args.qualify_pxd016503,
            args.qualify_pxd021561,
            recovery_index is not None,
            pxd021060_index is not None,
            pxd021561_index is not None,
            listed_selection is not None,
        )
        require(
            len(selected_listed) <= 1 and sum(selected_modes) <= 1,
            "fixed payload selectors conflict",
        )
        stage = "source_before"
        require_source(ROOT, args.source_revision)
        if (
            recovery_index is not None
            or pxd021060_index is not None
            or pxd021561_index is not None
            or listed_selection is not None
        ):
            receipt["source_before_validated"] = True
        stage = "input_contract"
        sources = load_input(ROOT)
        stage = "source_bindings"
        source_paths = CODE + ([PXD016503_RECOVERY_CONTRACT] if recovery_index is not None else [])
        if pxd021060_index is not None:
            source_paths.append(PXD021060_CONTRACT)
        if pxd021561_index is not None:
            source_paths.append(PXD021561_RECOVERY_CONTRACT)
        if listed_selection is not None:
            source_paths.append(PRIDE_LISTED_SUBSETS[listed_selection[0]]["contract"])
        receipt["source_bindings"] = {
            path: acquisition.digest(acquisition.local_path(ROOT, path).read_bytes())
            for path in source_paths
        }
        stage = "native_inventory"
        if recovery_index is not None:
            enumerate_sources(ROOT, work, sources, receipt, pxd016503_recovery_index=recovery_index)
        elif pxd021561_index is not None:
            enumerate_sources(
                ROOT, work, sources, receipt, pxd021561_recovery_index=pxd021561_index
            )
        elif pxd021060_index is not None:
            enumerate_sources(ROOT, work, sources, receipt, pxd021060_object_index=pxd021060_index)
        elif listed_selection is not None:
            enumerate_sources(
                ROOT, work, sources, receipt, listed_subset_selection=listed_selection
            )
        elif args.qualify_pxd021561:
            enumerate_sources(ROOT, work, sources, receipt, qualify_pxd021561_bytes=True)
        else:
            enumerate_sources(ROOT, work, sources, receipt, qualify_payloads=args.qualify_pxd016503)
        stage = "source_after"
        require_source(ROOT, args.source_revision)
        if (
            recovery_index is not None
            or pxd021060_index is not None
            or pxd021561_index is not None
            or listed_selection is not None
        ):
            receipt["source_after_validated"] = True
        qualified = not args.qualify_pxd016503 or all(
            receipt.get(key, {}).get("status") == "qualified"
            for key in ("payload_qualification", "companion_qualification")
        )
        if args.qualify_pxd021561:
            qualified = receipt.get("pxd021561_qualification", {}).get("status") == "qualified"
        if recovery_index is not None:
            qualified = all(
                receipt.get(key, {}).get("status") == "qualified"
                for key in ("pxd016503_recovery", "companion_qualification")
            )
        if pxd021060_index is not None:
            qualified = receipt.get("pxd021060_qualification", {}).get("status") == "qualified"
        if pxd021561_index is not None:
            qualified = receipt.get("pxd021561_recovery", {}).get("status") == "qualified"
        if listed_selection is not None:
            qualified = receipt.get("listed_subset_qualification", {}).get("status") == "qualified"
        code = int(receipt["status"] != "fixed_native_subset_enumerated" or not qualified)
    except Exception as error:
        # Never print native provider exception strings, command output or source paths.
        receipt["status"] = "failed"
        receipt["failure"] = "fixed_metadata_boundary_failed"
        receipt.update(failure_fields(error, stage))
        code = 1
    receipt["completed_at_utc"] = datetime.now(UTC).isoformat()
    try:
        write_receipt(args.receipt, args.work_dir, receipt)
    except (OSError, ValueError):
        return 1
    return code


if __name__ == "__main__":
    raise SystemExit(main())
