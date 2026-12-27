#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""T02 selected40 empirical bundle assembler, provenance verifier, and round-trip qualifier.

Assembles frozen native CpG exports for GSE97362 (11 cases + 11 native controls)
and GSE116300 (9 cases + 9 native controls) under frozen protocol
86911df6d17efa330ac4fc02f20f94bde9b8a86fc5756ab03a38c80929df0417.
Only the explicitly synthetic round-trip uses the runner's qualify-synthetic
entry point. A sealed bundle does not grant regional/pathway admission.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final, Literal, NoReturn, TypedDict, cast

from t02_dmr_pathway_harness import benjamini_hochberg
from t02_regional_pathway_runner import (
    CohortInferenceOutput,
    build_transfer_receipt,
    run_qualify_synthetic,
)

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-T02-SELECTED40-BUNDLE-BUILDER-01"
EXPECTED_PROTOCOL_SHA256: Final[str] = (
    "86911df6d17efa330ac4fc02f20f94bde9b8a86fc5756ab03a38c80929df0417"
)
DISCOVERY_COHORT_ID: Final[str] = "GSE97362"
DISCOVERY_CASES: Final[int] = 11
DISCOVERY_CONTROLS: Final[int] = 11
REPLICATION_COHORT_ID: Final[str] = "GSE116300"
REPLICATION_CASES: Final[int] = 9
REPLICATION_CONTROLS: Final[int] = 9
EXPECTED_TOTAL_SAMPLES: Final[int] = (
    DISCOVERY_CASES + DISCOVERY_CONTROLS + REPLICATION_CASES + REPLICATION_CONTROLS
)

BUNDLE_FILENAME: Final[str] = "t02-selected40-admitted-bundle.json"
BUNDLE_RECEIPT_FILENAME: Final[str] = "t02-selected40-bundle-receipt.json"
ROUNDTRIP_RECEIPT_FILENAME: Final[str] = "t02-selected40-roundtrip-receipt.json"
PROVENANCE_SIDECAR_SUFFIX: Final[str] = ".provenance.json"

HEX_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-fA-F]{64}$")
VALID_CHROM_RE: Final[re.Pattern[str]] = re.compile(r"^(?:chr)?(?:[1-9]|1[0-9]|2[0-2]|X|Y|M|MT)$")
MULTI_DELIM_RE: Final[re.Pattern[str]] = re.compile(r"[;|]")

PUBLIC_ACCESS_CLASSES: Final[frozenset[str]] = frozenset(
    {
        "public",
        "open",
        "open_public",
        "public_open",
        "public_geo",
        "public_only",
        "geo_public",
    }
)
FORBIDDEN_ACCESS_TOKENS: Final[tuple[str, ...]] = (
    "private",
    "restricted",
    "controlled",
    "dbgap",
    "ega",
    "confidential",
    "phi",
    "pii",
    "clinical_restricted",
    "patient_level",
)
AFFIRMATIVE_LICENSES_AND_ADMISSIONS: Final[frozenset[str]] = frozenset(
    {
        "cc0-1.0",
        "cc-by-4.0",
        "cc-by-3.0",
        "cc-by-sa-4.0",
        "apache-2.0",
        "mit",
        "bsd-3-clause",
        "bsd-2-clause",
        "isc",
        "ogl-uk-3.0",
        "unlicense",
        "0bsd",
        "public-domain",
        "public_domain",
        "geo_reviewed_public_admission",
        "reviewed_geo_admission",
        "ncbi_geo_public_open",
    }
)
FORBIDDEN_LICENSE_SUBSTRINGS: Final[tuple[str, ...]] = (
    "proprietary",
    "restricted",
    "confidential",
    "private",
    "noassertion",
    "nonredistributable",
    "non-redistributable",
    "non_redistributable",
    "all-rights-reserved",
    "all rights reserved",
)
FORBIDDEN_BOOL_RIGHTS_FLAGS: Final[tuple[str, ...]] = (
    "contains_private_data",
    "contains_private_clinical_narratives",
    "contains_patient_level_records",
    "contains_restricted_human_data",
    "contains_phi",
    "contains_pii",
    "restricted_access",
)
FORBIDDEN_PROMOTION_FLAGS: Final[tuple[str, ...]] = (
    "promotes_t02_results",
    "promotes_scientific_milestone",
)
REQUIRED_RUNNER_FILES: Final[tuple[str, ...]] = (
    "frozen-discovery-config.json",
    "discovery-results.json",
    "replication-results.json",
    "transfer-receipt.json",
    "execution-manifest.json",
)
SYSTEM_ROOT_PREFIXES: Final[frozenset[Path]] = frozenset({Path("/var"), Path("/tmp"), Path("/etc")})


class InputFileDigest(TypedDict):
    path: str
    bytes: int
    sha256: str


class BundleProbe(TypedDict):
    probe_id: str
    chrom: str
    pos: int
    pval: float | None
    masked: bool
    effect: float


class BundleGene(TypedDict):
    gene_id: str
    stat: float
    residuals: list[float] | None


class BundleRegion(TypedDict):
    region_id: str
    chrom: str
    start: int
    end: int
    probe_ids: list[str]


class BundlePathway(TypedDict):
    pathway_id: str
    pathway_name: str
    gene_ids: list[str]


class BundleCohort(TypedDict):
    cohort_id: str
    cases: int
    controls: int
    probes: list[BundleProbe]
    genes: list[BundleGene]


class SampleAuditSummary(TypedDict):
    discovery_cohort_id: str
    discovery_cases: int
    discovery_controls: int
    discovery_samples: int
    discovery_case_sample_ids: list[str]
    discovery_control_sample_ids: list[str]
    replication_cohort_id: str
    replication_cases: int
    replication_controls: int
    replication_samples: int
    replication_case_sample_ids: list[str]
    replication_control_sample_ids: list[str]
    total_unique_samples: int
    intra_cohort_overlap_count: Literal[0]
    cross_cohort_overlap_count: Literal[0]
    access_classes: list[str]
    licenses_or_admissions: list[str]
    synthetic_roundtrip_fixture: bool


class AdmittedBundle(TypedDict):
    schema_version: int
    work_package_id: str
    cohort_admission_approved: Literal[True]
    protocol_sha256: str
    synthetic_roundtrip_fixture: bool
    promotes_t02_results: Literal[False]
    promotes_scientific_milestone: Literal[False]
    selected40_sample_audit: SampleAuditSummary
    regions: list[BundleRegion]
    pathways: list[BundlePathway]
    discovery: BundleCohort
    replication: BundleCohort


class BundleCounts(TypedDict):
    discovery_cases: int
    discovery_controls: int
    discovery_samples: int
    replication_cases: int
    replication_controls: int
    replication_samples: int
    total_unique_samples: int
    discovery_probes: int
    replication_probes: int
    discovery_genes: int
    replication_genes: int
    regions: int
    pathways: int


class BundleAdmissionChecks(TypedDict):
    protocol_sha256_matched: Literal[True]
    discovery_counts_exact: Literal[True]
    replication_counts_exact: Literal[True]
    zero_case_control_overlap: Literal[True]
    zero_cross_cohort_overlap: Literal[True]
    public_rights_verified: Literal[True]
    open_license_or_geo_admission_verified: Literal[True]
    cohort_export_provenance_bound: Literal[True]
    cohort_sample_ids_bound: Literal[True]
    non_synthetic_policy_enforced: Literal[True]
    finite_statistics_verified: Literal[True]
    region_probe_mappings_verified: Literal[True]
    pathway_mappings_verified: Literal[True]


class BundleReceipt(TypedDict):
    schema_version: int
    work_package_id: str
    mode: Literal["build-bundle"]
    protocol_sha256: str
    synthetic_roundtrip_fixture: bool
    promotes_t02_results: Literal[False]
    promotes_scientific_milestone: Literal[False]
    strict_json_verified: Literal[True]
    bundle_path: str
    bundle_bytes: int
    bundle_sha256: str
    input_digests: dict[str, InputFileDigest]
    counts: BundleCounts
    admission_checks: BundleAdmissionChecks


class RoundtripCheck(TypedDict):
    check: str
    passed: bool
    detail: str


class RoundtripReceipt(TypedDict):
    schema_version: int
    work_package_id: str
    mode: Literal["verify-roundtrip"]
    protocol_sha256: str
    synthetic_roundtrip_fixture: Literal[True]
    promotes_t02_results: Literal[False]
    promotes_scientific_milestone: Literal[False]
    strict_json_verified: bool
    all_checks_passed: bool
    bundle_path: str
    bundle_sha256: str
    runner_exit_code: int
    json_files_verified: int
    frozen_region_count: int
    held_missing_probes_region_count: int
    checks: list[RoundtripCheck]
    artifacts: list[InputFileDigest]


def _reject_json_constant(token: str) -> NoReturn:
    raise ValueError(f"Non-standard JSON numeric token rejected: {token}")


def loads_strict_json(raw_text: str) -> object:
    """Reject non-finite constants and ambiguous nested declarations."""

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        items = dict(pairs)
        if len(items) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return items

    return cast(
        object, json.loads(raw_text, parse_constant=_reject_json_constant, object_pairs_hook=unique)
    )


def dumps_strict_json(payload: object, *, indent: int | None = 2) -> str:
    """Serialize payload as strict RFC 8259 JSON with allow_nan=False."""
    return json.dumps(payload, indent=indent, allow_nan=False)


def verify_strict_json_file(path: Path) -> object:
    """Verify a JSON file parses strictly without non-finite numeric tokens."""
    return loads_strict_json(path.read_text(encoding="utf-8"))


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_strict_json_file(path: Path, payload: object) -> tuple[int, str]:
    text = dumps_strict_json(payload, indent=2) + "\n"
    loads_strict_json(text)
    raw = text.encode("utf-8")
    path.write_bytes(raw)
    return len(raw), _sha256_bytes(raw)


def _reject_symlink_and_resolve(path: Path, *, label: str) -> Path:
    """Resolve a caller-relative path after rejecting symlink targets and path segments."""
    raw = path if path.is_absolute() else Path.cwd() / path
    if raw.is_symlink():
        raise ValueError(f"{label} must not be a symlink: {path}")
    if not path.is_absolute():
        cursor = Path.cwd()
        for part in path.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise ValueError(f"{label} traverses a symlink segment ({cursor}): {path}")
    else:
        cursor = Path(path.anchor)
        for part in path.parts[1:]:
            cursor = cursor / part
            if cursor not in SYSTEM_ROOT_PREFIXES and cursor.is_symlink():
                raise ValueError(f"{label} traverses a symlink segment ({cursor}): {path}")
    return raw.resolve()


def _resolve_input_file(path: Path, *, label: str) -> Path:
    resolved = _reject_symlink_and_resolve(path, label=label)
    if not resolved.is_file():
        raise FileNotFoundError(f"{label} file not found: {path}")
    return resolved


def _prepare_output_dir(output_dir: Path) -> Path:
    resolved = _reject_symlink_and_resolve(output_dir, label="output_dir")
    if resolved.exists() and not resolved.is_dir():
        raise ValueError(f"output_dir exists and is not a directory: {output_dir}")
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _require_absent(path: Path, *, label: str) -> None:
    if path.exists() or path.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing {label}: {path}")


def _validate_sha256_hex(value: object, *, label: str) -> str:
    if not isinstance(value, str) or HEX_SHA256_RE.fullmatch(value.strip()) is None:
        raise ValueError(f"{label} must be a 64-character hexadecimal SHA-256 string")
    return value.strip().lower()


def _validate_protocol_sha256(
    value: object,
    *,
    label: str = "protocol_sha256",
    expected: str = EXPECTED_PROTOCOL_SHA256,
) -> str:
    normalized = _validate_sha256_hex(value, label=label)
    if normalized != expected:
        raise ValueError(f"{label} mismatch: expected {expected}, got {normalized}")
    return normalized


def _require_non_empty_str(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value.strip()


def _normalize_chrom(value: object, label: str) -> str:
    text = _require_non_empty_str(value, label)
    if VALID_CHROM_RE.fullmatch(text) is None:
        raise ValueError(f"{label} has malformed chromosome value: {text!r}")
    return text if text.startswith("chr") else f"chr{text}"


def _parse_non_negative_int(value: object, label: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a non-negative integer; got boolean {value!r}")
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned or not re.fullmatch(r"[+-]?[0-9]+", cleaned):
            raise ValueError(f"{label} must be a non-negative integer; got {value!r}")
        parsed = int(cleaned)
    else:
        raise ValueError(f"{label} must be a non-negative integer; got {value!r}")
    if parsed < 0:
        raise ValueError(f"{label} must be >= 0; got {parsed}")
    return parsed


def _parse_finite_float(value: object, label: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a finite real number; got boolean {value!r}")
    if isinstance(value, (int, float)):
        numeric = float(value)
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            raise ValueError(f"{label} must be a finite real number; got empty string")
        try:
            numeric = float(cleaned)
        except ValueError as exc:
            raise ValueError(f"{label} must be a finite real number; got {value!r}") from exc
    else:
        raise ValueError(f"{label} must be a finite real number; got {value!r}")
    if not math.isfinite(numeric):
        raise ValueError(f"{label} must be finite; got {value!r}")
    return numeric


def _parse_bool(value: object, label: str, *, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        cleaned = value.strip().lower()
        if cleaned == "":
            return default
        if cleaned in {"true", "1", "yes"}:
            return True
        if cleaned in {"false", "0", "no"}:
            return False
    raise ValueError(f"{label} must be a boolean; got {value!r}")


def _parse_delimited_ids(value: object, label: str) -> list[str]:
    if isinstance(value, list):
        raw_items = cast(list[object], value)
        parsed = [
            _require_non_empty_str(item, f"{label}[{idx}]") for idx, item in enumerate(raw_items)
        ]
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            raise ValueError(f"{label} must be non-empty")
        parsed = [token.strip() for token in MULTI_DELIM_RE.split(cleaned) if token.strip()]
    else:
        raise ValueError(f"{label} must be a non-empty list or delimited string")
    if not parsed:
        raise ValueError(f"{label} must contain at least one identifier")
    return parsed


def _parse_unique_id_set(value: object, label: str) -> frozenset[str]:
    parsed = _parse_delimited_ids(value, label)
    unique = frozenset(parsed)
    if len(unique) != len(parsed):
        raise ValueError(f"{label} contains duplicate identifiers")
    return unique


def _has_value(record: Mapping[str, object], key: str) -> bool:
    if key not in record:
        return False
    val = record[key]
    return val is not None and not (isinstance(val, str) and not val.strip())


def _read_tabular_rows(path: Path, *, label: str) -> tuple[list[str], list[dict[str, str]]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        delimiter = ","
    elif suffix == ".tsv":
        delimiter = "\t"
    else:
        raise ValueError(
            f"{label} has unsupported file format {suffix!r}; expected .csv, .tsv, or .json"
        )
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        if reader.fieldnames is None:
            raise ValueError(f"{label} is missing a header row")
        fieldnames = [name.strip() for name in reader.fieldnames]
        rows: list[dict[str, str]] = []
        for idx, raw_row in enumerate(reader, start=2):
            if None in raw_row:
                raise ValueError(f"{label} line {idx} has extra unaligned columns")
            cleaned: dict[str, str] = {}
            for key, val in raw_row.items():
                if val is None:
                    raise ValueError(f"{label} line {idx} has missing columns")
                cleaned[key.strip()] = val.strip()
            rows.append(cleaned)
    if not rows:
        raise ValueError(f"{label} must contain at least one data row")
    return fieldnames, rows


def _require_columns(fieldnames: Sequence[str], required: Sequence[str], label: str) -> None:
    missing = [col for col in required if col not in fieldnames]
    if missing:
        raise ValueError(f"{label} missing required columns: {', '.join(missing)}")


def _validate_access_class(value: object, label: str) -> str:
    text = _require_non_empty_str(value, label).lower()
    if any(token in text for token in FORBIDDEN_ACCESS_TOKENS):
        raise ValueError(f"{label} indicates restricted/private data rights: {text!r}")
    if text not in PUBLIC_ACCESS_CLASSES:
        raise ValueError(f"{label} is not an admitted public access class: {text!r}")
    return text


def _validate_license_or_admission(value: object, label: str) -> str:
    text = _require_non_empty_str(value, label)
    lowered = text.lower()
    if any(token in lowered for token in FORBIDDEN_LICENSE_SUBSTRINGS):
        raise ValueError(f"{label} is rejected by open/public admission policy: {text!r}")
    if lowered not in AFFIRMATIVE_LICENSES_AND_ADMISSIONS:
        raise ValueError(
            f"{label} must carry an affirmative open license or reviewed GEO admission: {text!r}"
        )
    return text


def _validate_forbidden_rights_flags(record: Mapping[str, object], label: str) -> None:
    for flag in FORBIDDEN_BOOL_RIGHTS_FLAGS:
        if flag in record and _parse_bool(record[flag], f"{label}.{flag}", default=False):
            raise ValueError(f"{label}.{flag} must not be true for public-only admission")


def _validate_non_promotion_flags(record: Mapping[str, object], label: str) -> None:
    for flag in FORBIDDEN_PROMOTION_FLAGS:
        if flag in record and _parse_bool(record[flag], f"{label}.{flag}", default=False):
            raise ValueError(
                f"{label}.{flag} must not be true; this builder never promotes results "
                "or scientific milestones"
            )


def _validate_synthetic_policy(
    record: Mapping[str, object],
    *,
    label: str,
    allow_synthetic_roundtrip: bool,
    required_when_allowed: bool,
) -> bool:
    has_syn = _has_value(record, "synthetic_roundtrip_fixture")
    syn_flag = (
        _parse_bool(record["synthetic_roundtrip_fixture"], f"{label}.synthetic_roundtrip_fixture")
        if has_syn
        else False
    )
    is_syn = (
        _parse_bool(record["is_synthetic"], f"{label}.is_synthetic")
        if _has_value(record, "is_synthetic")
        else False
    )
    if not allow_synthetic_roundtrip:
        if syn_flag or is_syn:
            raise ValueError(
                f"{label} declares a synthetic fixture, which is rejected unless "
                "--allow-synthetic-roundtrip is set"
            )
        return False
    if is_syn and not syn_flag:
        raise ValueError(f"{label} sets is_synthetic=true without synthetic_roundtrip_fixture=true")
    if required_when_allowed and not syn_flag:
        raise ValueError(
            f"{label} must explicitly declare synthetic_roundtrip_fixture=true when "
            "--allow-synthetic-roundtrip is set"
        )
    if has_syn and not syn_flag:
        raise ValueError(
            f"{label}.synthetic_roundtrip_fixture must be true when "
            "--allow-synthetic-roundtrip is set"
        )
    return syn_flag


def _validate_cohort_provenance_mapping(
    record: Mapping[str, object],
    *,
    label: str,
    expected_cohort_id: str,
    expected_case_ids: frozenset[str],
    expected_control_ids: frozenset[str],
    expected_protocol_sha256: str,
    allow_synthetic_roundtrip: bool,
    strict_booleans: bool,
    require_all_fields: bool,
) -> None:
    """Bind cohort export metadata strictly to frozen protocol and sample-sheet admission."""
    _validate_forbidden_rights_flags(record, label)
    _validate_non_promotion_flags(record, label)
    if _has_value(record, "access_class"):
        _validate_access_class(record["access_class"], f"{label}.access_class")
    if _has_value(record, "license_or_admission"):
        _validate_license_or_admission(
            record["license_or_admission"], f"{label}.license_or_admission"
        )
    _validate_synthetic_policy(
        record,
        label=label,
        allow_synthetic_roundtrip=allow_synthetic_roundtrip,
        required_when_allowed=require_all_fields,
    )

    if _has_value(record, "protocol_sha256"):
        _validate_protocol_sha256(
            record["protocol_sha256"],
            label=f"{label}.protocol_sha256",
            expected=expected_protocol_sha256,
        )
    elif require_all_fields:
        raise ValueError(f"{label}.protocol_sha256 is required to bind export to frozen protocol")

    has_cid = _has_value(record, "cohort_id")
    has_geo = _has_value(record, "geo_accession")
    if require_all_fields and not (has_cid or has_geo):
        raise ValueError(
            f"{label} must declare cohort_id or geo_accession matching {expected_cohort_id!r}"
        )
    if has_cid:
        cid = _require_non_empty_str(record["cohort_id"], f"{label}.cohort_id")
        if cid != expected_cohort_id:
            raise ValueError(f"{label}.cohort_id must be {expected_cohort_id!r}; got {cid!r}")
    if has_geo:
        geo = _require_non_empty_str(record["geo_accession"], f"{label}.geo_accession")
        if geo != expected_cohort_id:
            raise ValueError(f"{label}.geo_accession must be {expected_cohort_id!r}; got {geo!r}")

    for field, expected_n in (
        ("cases", len(expected_case_ids)),
        ("controls", len(expected_control_ids)),
    ):
        if _has_value(record, field):
            observed_n = _parse_non_negative_int(record[field], f"{label}.{field}")
            if observed_n != expected_n:
                raise ValueError(
                    f"{label}.{field} mismatch: expected {expected_n}, got {observed_n}"
                )
        elif require_all_fields:
            raise ValueError(f"{label}.{field} is required")

    if _has_value(record, "cohort_admission_approved"):
        approved_val = record["cohort_admission_approved"]
        approved = (
            approved_val is True
            if strict_booleans
            else _parse_bool(approved_val, f"{label}.cohort_admission_approved")
        )
        if not approved:
            raise ValueError(f"{label}.cohort_admission_approved must be explicitly true")
    elif require_all_fields:
        raise ValueError(f"{label}.cohort_admission_approved must be explicitly true")

    has_case_ids = _has_value(record, "case_sample_ids")
    has_ctrl_ids = _has_value(record, "control_sample_ids")
    has_all_ids = _has_value(record, "sample_ids")
    if has_case_ids != has_ctrl_ids:
        raise ValueError(
            f"{label} must declare both case_sample_ids and control_sample_ids together"
        )
    if require_all_fields and not (has_case_ids or has_all_ids):
        raise ValueError(
            f"{label} must bind sample_ids or (case_sample_ids + control_sample_ids) "
            "to the admitted sample sheet"
        )
    if has_case_ids:
        obs_cases = _parse_unique_id_set(record["case_sample_ids"], f"{label}.case_sample_ids")
        obs_ctrls = _parse_unique_id_set(
            record["control_sample_ids"], f"{label}.control_sample_ids"
        )
        if obs_cases != expected_case_ids:
            raise ValueError(
                f"{label}.case_sample_ids does not match admitted sample sheet "
                f"for {expected_cohort_id}"
            )
        if obs_ctrls != expected_control_ids:
            raise ValueError(
                f"{label}.control_sample_ids does not match admitted sample sheet "
                f"for {expected_cohort_id}"
            )
    if has_all_ids:
        obs_all = _parse_unique_id_set(record["sample_ids"], f"{label}.sample_ids")
        if obs_all != (expected_case_ids | expected_control_ids):
            raise ValueError(
                f"{label}.sample_ids does not match admitted sample sheet for {expected_cohort_id}"
            )


def _parse_sample_group(value: object, label: str) -> Literal["case", "control"]:
    text = _require_non_empty_str(value, label).lower()
    if text == "case":
        return "case"
    if text in {"control", "native_control"}:
        return "control"
    raise ValueError(f"{label} must be 'case', 'control', or 'native_control'; got {value!r}")


def _load_and_validate_sample_sheet(
    path: Path,
    *,
    expected_protocol_sha256: str,
    allow_synthetic_roundtrip: bool = False,
) -> tuple[SampleAuditSummary, dict[str, tuple[frozenset[str], frozenset[str]]]]:
    """Parse sample sheet (CSV/TSV/JSON) and enforce exact selected40 admission rules."""
    records: list[Mapping[str, object]] = []
    top_access: str | None = None
    top_license: str | None = None
    is_json_sheet = path.suffix.lower() == ".json"

    if is_json_sheet:
        parsed = loads_strict_json(path.read_text(encoding="utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("sample_sheet JSON root must be an object")
        root = cast(dict[str, object], parsed)
        _validate_forbidden_rights_flags(root, "sample_sheet")
        _validate_non_promotion_flags(root, "sample_sheet")
        if "cohort_admission_approved" in root and root["cohort_admission_approved"] is not True:
            raise ValueError("sample_sheet.cohort_admission_approved must not be false")
        if "protocol_sha256" in root:
            _validate_protocol_sha256(
                root["protocol_sha256"],
                label="sample_sheet.protocol_sha256",
                expected=expected_protocol_sha256,
            )
        if "access_class" in root:
            top_access = _validate_access_class(root["access_class"], "sample_sheet.access_class")
        if "license_or_admission" in root:
            top_license = _validate_license_or_admission(
                root["license_or_admission"], "sample_sheet.license_or_admission"
            )
        _validate_synthetic_policy(
            root,
            label="sample_sheet",
            allow_synthetic_roundtrip=allow_synthetic_roundtrip,
            required_when_allowed=True,
        )
        raw_samples = root.get("samples")
        if not isinstance(raw_samples, list) or not raw_samples:
            raise ValueError("sample_sheet.samples must be a non-empty JSON array")
        for idx, item in enumerate(cast(list[object], raw_samples)):
            if not isinstance(item, dict):
                raise ValueError(f"sample_sheet.samples[{idx}] must be a JSON object")
            records.append(cast(Mapping[str, object], item))
    else:
        fieldnames, rows = _read_tabular_rows(path, label="sample_sheet")
        _require_columns(
            fieldnames,
            ("sample_id", "cohort_id", "group", "access_class", "license_or_admission"),
            "sample_sheet",
        )
        records.extend(rows)

    cohort_cases: dict[str, set[str]] = {DISCOVERY_COHORT_ID: set(), REPLICATION_COHORT_ID: set()}
    cohort_controls: dict[str, set[str]] = {
        DISCOVERY_COHORT_ID: set(),
        REPLICATION_COHORT_ID: set(),
    }
    access_classes: set[str] = set()
    licenses: set[str] = set()
    if top_access is not None:
        access_classes.add(top_access)
    if top_license is not None:
        licenses.add(top_license)

    for idx, rec in enumerate(records):
        row_label = f"sample_sheet[{idx}]"
        _validate_forbidden_rights_flags(rec, row_label)
        _validate_non_promotion_flags(rec, row_label)
        if _has_value(rec, "cohort_admission_approved"):
            approved_ok = (
                rec["cohort_admission_approved"] is True
                if is_json_sheet
                else _parse_bool(
                    rec["cohort_admission_approved"], f"{row_label}.cohort_admission_approved"
                )
            )
            if not approved_ok:
                raise ValueError(f"{row_label}.cohort_admission_approved must not be false")
        if _has_value(rec, "protocol_sha256"):
            _validate_protocol_sha256(
                rec["protocol_sha256"],
                label=f"{row_label}.protocol_sha256",
                expected=expected_protocol_sha256,
            )
        _validate_synthetic_policy(
            rec,
            label=row_label,
            allow_synthetic_roundtrip=allow_synthetic_roundtrip,
            required_when_allowed=not is_json_sheet,
        )

        sample_id = _require_non_empty_str(rec.get("sample_id"), f"{row_label}.sample_id")
        cohort_id = _require_non_empty_str(rec.get("cohort_id"), f"{row_label}.cohort_id")
        if cohort_id not in cohort_cases:
            raise ValueError(
                f"{row_label}.cohort_id must be {DISCOVERY_COHORT_ID!r} or "
                f"{REPLICATION_COHORT_ID!r}; got {cohort_id!r}"
            )
        group = _parse_sample_group(rec.get("group"), f"{row_label}.group")

        raw_access = rec.get("access_class")
        if raw_access is None or (isinstance(raw_access, str) and not raw_access.strip()):
            if top_access is None:
                raise ValueError(f"{row_label}.access_class is required")
        else:
            access_classes.add(_validate_access_class(raw_access, f"{row_label}.access_class"))

        raw_license = rec.get("license_or_admission")
        if raw_license is None or (isinstance(raw_license, str) and not raw_license.strip()):
            if top_license is None:
                raise ValueError(f"{row_label}.license_or_admission is required")
        else:
            licenses.add(
                _validate_license_or_admission(raw_license, f"{row_label}.license_or_admission")
            )

        if group == "case":
            if sample_id in cohort_controls[cohort_id]:
                raise ValueError(
                    f"Sample overlaps between case and control in {cohort_id}: {sample_id}"
                )
            if sample_id in cohort_cases[cohort_id]:
                raise ValueError(f"Duplicate case sample_id in {cohort_id}: {sample_id}")
            cohort_cases[cohort_id].add(sample_id)
        else:
            if sample_id in cohort_cases[cohort_id]:
                raise ValueError(
                    f"Sample overlaps between case and control in {cohort_id}: {sample_id}"
                )
            if sample_id in cohort_controls[cohort_id]:
                raise ValueError(f"Duplicate control sample_id in {cohort_id}: {sample_id}")
            cohort_controls[cohort_id].add(sample_id)

    disc_samples = cohort_cases[DISCOVERY_COHORT_ID] | cohort_controls[DISCOVERY_COHORT_ID]
    rep_samples = cohort_cases[REPLICATION_COHORT_ID] | cohort_controls[REPLICATION_COHORT_ID]

    cross_overlap = sorted(disc_samples & rep_samples)
    if cross_overlap:
        raise ValueError(
            f"Cross-cohort shared sample_ids between {DISCOVERY_COHORT_ID} and "
            f"{REPLICATION_COHORT_ID}: {', '.join(cross_overlap)}"
        )

    disc_cases_n = len(cohort_cases[DISCOVERY_COHORT_ID])
    disc_ctrl_n = len(cohort_controls[DISCOVERY_COHORT_ID])
    if disc_cases_n != DISCOVERY_CASES or disc_ctrl_n != DISCOVERY_CONTROLS:
        raise ValueError(
            f"{DISCOVERY_COHORT_ID} requires exactly {DISCOVERY_CASES} cases and "
            f"{DISCOVERY_CONTROLS} controls; got {disc_cases_n} cases and {disc_ctrl_n} controls"
        )

    rep_cases_n = len(cohort_cases[REPLICATION_COHORT_ID])
    rep_ctrl_n = len(cohort_controls[REPLICATION_COHORT_ID])
    if rep_cases_n != REPLICATION_CASES or rep_ctrl_n != REPLICATION_CONTROLS:
        raise ValueError(
            f"{REPLICATION_COHORT_ID} requires exactly {REPLICATION_CASES} cases and "
            f"{REPLICATION_CONTROLS} controls; got {rep_cases_n} cases and {rep_ctrl_n} controls"
        )

    audit: SampleAuditSummary = {
        "discovery_cohort_id": DISCOVERY_COHORT_ID,
        "discovery_cases": disc_cases_n,
        "discovery_controls": disc_ctrl_n,
        "discovery_samples": len(disc_samples),
        "discovery_case_sample_ids": sorted(cohort_cases[DISCOVERY_COHORT_ID]),
        "discovery_control_sample_ids": sorted(cohort_controls[DISCOVERY_COHORT_ID]),
        "replication_cohort_id": REPLICATION_COHORT_ID,
        "replication_cases": rep_cases_n,
        "replication_controls": rep_ctrl_n,
        "replication_samples": len(rep_samples),
        "replication_case_sample_ids": sorted(cohort_cases[REPLICATION_COHORT_ID]),
        "replication_control_sample_ids": sorted(cohort_controls[REPLICATION_COHORT_ID]),
        "total_unique_samples": len(disc_samples) + len(rep_samples),
        "intra_cohort_overlap_count": 0,
        "cross_cohort_overlap_count": 0,
        "access_classes": sorted(access_classes),
        "licenses_or_admissions": sorted(licenses),
        "synthetic_roundtrip_fixture": allow_synthetic_roundtrip,
    }
    bindings: dict[str, tuple[frozenset[str], frozenset[str]]] = {
        DISCOVERY_COHORT_ID: (
            frozenset(cohort_cases[DISCOVERY_COHORT_ID]),
            frozenset(cohort_controls[DISCOVERY_COHORT_ID]),
        ),
        REPLICATION_COHORT_ID: (
            frozenset(cohort_cases[REPLICATION_COHORT_ID]),
            frozenset(cohort_controls[REPLICATION_COHORT_ID]),
        ),
    }
    return audit, bindings


def _parse_probe_record(
    record: Mapping[str, object],
    *,
    label: str,
) -> tuple[BundleProbe, str | None, float | None]:
    probe_id = _require_non_empty_str(record.get("probe_id"), f"{label}.probe_id")
    chrom = _normalize_chrom(record.get("chrom"), f"{label}.chrom")
    pos = _parse_non_negative_int(record.get("pos"), f"{label}.pos")
    masked = _parse_bool(record.get("masked"), f"{label}.masked", default=False)
    effect = _parse_finite_float(record.get("effect"), f"{label}.effect")

    raw_pval = record.get("pval")
    pval: float | None
    if masked:
        if raw_pval is not None and not (isinstance(raw_pval, str) and raw_pval.strip() == ""):
            parsed_masked_p = _parse_finite_float(raw_pval, f"{label}.pval")
            if parsed_masked_p <= 0.0 or parsed_masked_p > 1.0:
                raise ValueError(f"{label}.pval must be in (0, 1]; got {parsed_masked_p}")
        pval = None
    else:
        parsed_p = _parse_finite_float(raw_pval, f"{label}.pval")
        if parsed_p <= 0.0 or parsed_p > 1.0:
            raise ValueError(f"{label}.pval must be in (0, 1]; got {parsed_p}")
        pval = parsed_p

    raw_gene = record.get("gene_id")
    gene_id: str | None = None
    if raw_gene is not None and str(raw_gene).strip():
        gene_id = _require_non_empty_str(raw_gene, f"{label}.gene_id")

    gene_contrib: float | None = None
    raw_tstat = record.get("t_stat")
    raw_se = record.get("se")
    if raw_tstat is not None and not (isinstance(raw_tstat, str) and raw_tstat.strip() == ""):
        gene_contrib = _parse_finite_float(raw_tstat, f"{label}.t_stat")
    elif raw_se is not None and not (isinstance(raw_se, str) and raw_se.strip() == ""):
        se_val = _parse_finite_float(raw_se, f"{label}.se")
        if se_val <= 0.0:
            raise ValueError(f"{label}.se must be > 0; got {se_val}")
        gene_contrib = effect / se_val
    else:
        gene_contrib = effect

    probe: BundleProbe = {
        "probe_id": probe_id,
        "chrom": chrom,
        "pos": pos,
        "pval": pval,
        "masked": masked,
        "effect": effect,
    }
    return probe, gene_id, (None if masked else gene_contrib)


def _parse_explicit_genes(raw_genes: object, label: str) -> list[BundleGene]:
    if not isinstance(raw_genes, list) or not raw_genes:
        raise ValueError(f"{label}.genes must be a non-empty JSON array")
    genes: list[BundleGene] = []
    seen_ids: set[str] = set()
    residual_len: int | None = None
    for idx, raw_item in enumerate(cast(list[object], raw_genes)):
        if not isinstance(raw_item, dict):
            raise ValueError(f"{label}.genes[{idx}] must be a JSON object")
        entry = cast(Mapping[str, object], raw_item)
        gene_id = _require_non_empty_str(entry.get("gene_id"), f"{label}.genes[{idx}].gene_id")
        if gene_id in seen_ids:
            raise ValueError(f"Duplicate gene_id in {label}: {gene_id}")
        seen_ids.add(gene_id)
        stat = _parse_finite_float(entry.get("stat"), f"{label}.genes[{idx}].stat")
        raw_res = entry.get("residuals")
        residuals: list[float] | None
        if raw_res is None:
            residuals = None
        else:
            if not isinstance(raw_res, list) or len(cast(list[object], raw_res)) < 2:
                raise ValueError(f"{label}.genes[{idx}].residuals must be an array of length >= 2")
            res_seq = cast(list[object], raw_res)
            if residual_len is None:
                residual_len = len(res_seq)
            elif len(res_seq) != residual_len:
                raise ValueError(f"{label}.genes[{idx}].residuals length mismatch")
            residuals = [
                _parse_finite_float(val, f"{label}.genes[{idx}].residuals[{r_idx}]")
                for r_idx, val in enumerate(res_seq)
            ]
        genes.append({"gene_id": gene_id, "stat": stat, "residuals": residuals})
    return genes


def _load_cohort_export(
    path: Path,
    *,
    label: str,
    expected_cohort_id: str,
    expected_case_ids: frozenset[str],
    expected_control_ids: frozenset[str],
    expected_protocol_sha256: str,
    allow_synthetic_roundtrip: bool = False,
) -> tuple[BundleCohort, Path | None]:
    """Parse native CpG export (CSV/TSV/JSON) bound strictly to selected40 admission evidence."""
    probe_records: list[Mapping[str, object]] = []
    explicit_genes: list[BundleGene] | None = None
    sidecar_path: Path | None = None

    if path.suffix.lower() == ".json":
        parsed = loads_strict_json(path.read_text(encoding="utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError(
                f"{label} JSON must be an object carrying cohort provenance metadata and probes"
            )
        root = cast(Mapping[str, object], parsed)
        _validate_cohort_provenance_mapping(
            root,
            label=label,
            expected_cohort_id=expected_cohort_id,
            expected_case_ids=expected_case_ids,
            expected_control_ids=expected_control_ids,
            expected_protocol_sha256=expected_protocol_sha256,
            allow_synthetic_roundtrip=allow_synthetic_roundtrip,
            strict_booleans=True,
            require_all_fields=True,
        )
        raw_probes = root.get("probes")
        if not isinstance(raw_probes, list) or not raw_probes:
            raise ValueError(f"{label}.probes must be a non-empty JSON array")
        for idx, item in enumerate(cast(list[object], raw_probes)):
            if not isinstance(item, dict):
                raise ValueError(f"{label}.probes[{idx}] must be a JSON object")
            probe_records.append(cast(Mapping[str, object], item))
        if "genes" in root and root["genes"] is not None:
            explicit_genes = _parse_explicit_genes(root["genes"], label)
    else:
        fieldnames, rows = _read_tabular_rows(path, label=label)
        _require_columns(fieldnames, ("probe_id", "chrom", "pos", "pval", "effect"), label)
        sidecar_candidate = path.with_name(path.name + PROVENANCE_SIDECAR_SUFFIX)
        if sidecar_candidate.exists() or sidecar_candidate.is_symlink():
            sidecar_path = _resolve_input_file(sidecar_candidate, label=f"{label}_provenance")
            sidecar_parsed = loads_strict_json(sidecar_path.read_text(encoding="utf-8"))
            if not isinstance(sidecar_parsed, dict):
                raise ValueError(f"{label}_provenance JSON root must be an object")
            sidecar_root = cast(Mapping[str, object], sidecar_parsed)
            declared_sha = _validate_sha256_hex(
                sidecar_root.get("export_sha256"),
                label=f"{label}_provenance.export_sha256",
            )
            actual_sha = _sha256_bytes(path.read_bytes())
            if declared_sha != actual_sha:
                raise ValueError(
                    f"{label}_provenance.export_sha256 mismatch: expected {actual_sha}, "
                    f"got {declared_sha}"
                )
            _validate_cohort_provenance_mapping(
                sidecar_root,
                label=f"{label}_provenance",
                expected_cohort_id=expected_cohort_id,
                expected_case_ids=expected_case_ids,
                expected_control_ids=expected_control_ids,
                expected_protocol_sha256=expected_protocol_sha256,
                allow_synthetic_roundtrip=allow_synthetic_roundtrip,
                strict_booleans=True,
                require_all_fields=True,
            )
            for idx, row in enumerate(rows):
                _validate_cohort_provenance_mapping(
                    row,
                    label=f"{label}.rows[{idx}]",
                    expected_cohort_id=expected_cohort_id,
                    expected_case_ids=expected_case_ids,
                    expected_control_ids=expected_control_ids,
                    expected_protocol_sha256=expected_protocol_sha256,
                    allow_synthetic_roundtrip=allow_synthetic_roundtrip,
                    strict_booleans=False,
                    require_all_fields=False,
                )
        else:
            for idx, row in enumerate(rows):
                _validate_cohort_provenance_mapping(
                    row,
                    label=f"{label}.rows[{idx}]",
                    expected_cohort_id=expected_cohort_id,
                    expected_case_ids=expected_case_ids,
                    expected_control_ids=expected_control_ids,
                    expected_protocol_sha256=expected_protocol_sha256,
                    allow_synthetic_roundtrip=allow_synthetic_roundtrip,
                    strict_booleans=False,
                    require_all_fields=True,
                )
        probe_records.extend(rows)

    probes: list[BundleProbe] = []
    seen_probe_ids: set[str] = set()
    gene_buckets: dict[str, list[float]] = defaultdict(list)

    for idx, raw_rec in enumerate(probe_records):
        probe, gene_id, gene_contrib = _parse_probe_record(raw_rec, label=f"{label}.probes[{idx}]")
        if probe["probe_id"] in seen_probe_ids:
            raise ValueError(f"Duplicate probe_id in {label}: {probe['probe_id']}")
        seen_probe_ids.add(probe["probe_id"])
        probes.append(probe)
        if gene_id is not None and gene_contrib is not None:
            gene_buckets[gene_id].append(gene_contrib)

    genes: list[BundleGene]
    if explicit_genes is not None:
        genes = explicit_genes
    else:
        if not gene_buckets:
            raise ValueError(
                f"{label} produced zero gene statistics; supply 'genes' in JSON or 'gene_id' column"
            )
        genes = [
            {
                "gene_id": gid,
                "stat": sum(vals) / len(vals),
                "residuals": None,
            }
            for gid, vals in sorted(gene_buckets.items())
        ]

    cohort: BundleCohort = {
        "cohort_id": expected_cohort_id,
        "cases": len(expected_case_ids),
        "controls": len(expected_control_ids),
        "probes": probes,
        "genes": genes,
    }
    return cohort, sidecar_path


def _load_and_validate_regions(
    path: Path,
    *,
    discovery_probes: Mapping[str, BundleProbe],
    expected_protocol_sha256: str = EXPECTED_PROTOCOL_SHA256,
    allow_synthetic_roundtrip: bool = False,
) -> list[BundleRegion]:
    """Parse region definitions (CSV/TSV/JSON) and verify all probe mappings in discovery."""
    raw_records: list[Mapping[str, object]] = []
    if path.suffix.lower() == ".json":
        parsed = loads_strict_json(path.read_text(encoding="utf-8"))
        raw_list: object
        if isinstance(parsed, dict):
            root = cast(Mapping[str, object], parsed)
            _validate_non_promotion_flags(root, "regions")
            _validate_synthetic_policy(
                root,
                label="regions",
                allow_synthetic_roundtrip=allow_synthetic_roundtrip,
                required_when_allowed=False,
            )
            if _has_value(root, "protocol_sha256"):
                _validate_protocol_sha256(
                    root["protocol_sha256"],
                    label="regions.protocol_sha256",
                    expected=expected_protocol_sha256,
                )
            raw_list = root.get("regions")
        else:
            raw_list = parsed
        if not isinstance(raw_list, list) or not raw_list:
            raise ValueError("regions JSON must contain a non-empty array")
        for idx, item in enumerate(cast(list[object], raw_list)):
            if not isinstance(item, dict):
                raise ValueError(f"regions[{idx}] must be a JSON object")
            raw_records.append(cast(Mapping[str, object], item))
    else:
        fieldnames, rows = _read_tabular_rows(path, label="regions")
        _require_columns(fieldnames, ("region_id", "chrom", "probe_ids"), "regions")
        if "start" not in fieldnames and "start_bp" not in fieldnames:
            raise ValueError("regions missing required column: start or start_bp")
        if "end" not in fieldnames and "end_bp" not in fieldnames:
            raise ValueError("regions missing required column: end or end_bp")
        raw_records.extend(rows)

    regions: list[BundleRegion] = []
    seen_region_ids: set[str] = set()
    for idx, rec in enumerate(raw_records):
        row_label = f"regions[{idx}]"
        region_id = _require_non_empty_str(rec.get("region_id"), f"{row_label}.region_id")
        if region_id in seen_region_ids:
            raise ValueError(f"Duplicate region_id: {region_id}")
        seen_region_ids.add(region_id)
        chrom = _normalize_chrom(rec.get("chrom"), f"{row_label}.chrom")
        raw_start = rec["start"] if "start" in rec else rec.get("start_bp")
        raw_end = rec["end"] if "end" in rec else rec.get("end_bp")
        start = _parse_non_negative_int(raw_start, f"{row_label}.start")
        end = _parse_non_negative_int(raw_end, f"{row_label}.end")
        if end < start:
            raise ValueError(f"{row_label} has end ({end}) < start ({start})")

        raw_pids = _parse_delimited_ids(rec.get("probe_ids"), f"{row_label}.probe_ids")
        unique_pids: list[str] = []
        seen_pids: set[str] = set()
        for pid in raw_pids:
            if pid in seen_pids:
                raise ValueError(f"{row_label} has duplicate probe_id: {pid}")
            seen_pids.add(pid)
            probe = discovery_probes.get(pid)
            if probe is None:
                raise ValueError(
                    f"{row_label} references probe_id missing from discovery export: {pid}"
                )
            if probe["chrom"] != chrom:
                raise ValueError(
                    f"{row_label} probe {pid} chrom ({probe['chrom']}) does not match "
                    f"region chrom ({chrom})"
                )
            if probe["pos"] < start or probe["pos"] > end:
                raise ValueError(
                    f"{row_label} probe {pid} pos ({probe['pos']}) outside [{start}, {end}]"
                )
            unique_pids.append(pid)

        regions.append(
            {
                "region_id": region_id,
                "chrom": chrom,
                "start": start,
                "end": end,
                "probe_ids": unique_pids,
            }
        )
    return regions


def _load_and_validate_pathways(
    path: Path,
    *,
    discovery_genes: Mapping[str, BundleGene],
    discovery_probes: Mapping[str, BundleProbe],
    expected_protocol_sha256: str = EXPECTED_PROTOCOL_SHA256,
    allow_synthetic_roundtrip: bool = False,
) -> list[BundlePathway]:
    """Parse pathway definitions (CSV/TSV/JSON) and verify gene/probe mappings in discovery."""
    raw_records: list[Mapping[str, object]] = []
    if path.suffix.lower() == ".json":
        parsed = loads_strict_json(path.read_text(encoding="utf-8"))
        raw_list: object
        if isinstance(parsed, dict):
            root = cast(Mapping[str, object], parsed)
            _validate_non_promotion_flags(root, "pathways")
            _validate_synthetic_policy(
                root,
                label="pathways",
                allow_synthetic_roundtrip=allow_synthetic_roundtrip,
                required_when_allowed=False,
            )
            if _has_value(root, "protocol_sha256"):
                _validate_protocol_sha256(
                    root["protocol_sha256"],
                    label="pathways.protocol_sha256",
                    expected=expected_protocol_sha256,
                )
            raw_list = root.get("pathways")
        else:
            raw_list = parsed
        if not isinstance(raw_list, list) or not raw_list:
            raise ValueError("pathways JSON must contain a non-empty array")
        for idx, item in enumerate(cast(list[object], raw_list)):
            if not isinstance(item, dict):
                raise ValueError(f"pathways[{idx}] must be a JSON object")
            raw_records.append(cast(Mapping[str, object], item))
    else:
        fieldnames, rows = _read_tabular_rows(path, label="pathways")
        _require_columns(fieldnames, ("pathway_id", "pathway_name", "gene_ids"), "pathways")
        raw_records.extend(rows)

    pathways: list[BundlePathway] = []
    seen_pathway_ids: set[str] = set()
    for idx, rec in enumerate(raw_records):
        row_label = f"pathways[{idx}]"
        pathway_id = _require_non_empty_str(rec.get("pathway_id"), f"{row_label}.pathway_id")
        if pathway_id in seen_pathway_ids:
            raise ValueError(f"Duplicate pathway_id: {pathway_id}")
        seen_pathway_ids.add(pathway_id)
        pathway_name = _require_non_empty_str(rec.get("pathway_name"), f"{row_label}.pathway_name")

        raw_gids = _parse_delimited_ids(rec.get("gene_ids"), f"{row_label}.gene_ids")
        gene_ids: list[str] = []
        seen_gids: set[str] = set()
        for gid in raw_gids:
            if gid not in discovery_genes:
                raise ValueError(
                    f"{row_label} references gene_id missing from discovery cohort: {gid}"
                )
            if gid not in seen_gids:
                seen_gids.add(gid)
                gene_ids.append(gid)

        raw_pids = rec.get("probe_ids")
        if raw_pids is not None and not (isinstance(raw_pids, str) and not raw_pids.strip()):
            for pid in _parse_delimited_ids(raw_pids, f"{row_label}.probe_ids"):
                if pid not in discovery_probes:
                    raise ValueError(
                        f"{row_label} references probe_id missing from discovery export: {pid}"
                    )

        pathways.append(
            {
                "pathway_id": pathway_id,
                "pathway_name": pathway_name,
                "gene_ids": gene_ids,
            }
        )
    return pathways


def _digest_file(path: Path) -> InputFileDigest:
    raw = path.read_bytes()
    return {
        "path": str(path),
        "bytes": len(raw),
        "sha256": _sha256_bytes(raw),
    }


def build_bundle(
    *,
    discovery_export: Path,
    replication_export: Path,
    regions_path: Path,
    pathways_path: Path,
    sample_sheet_path: Path,
    output_dir: Path,
    protocol_sha256: str = EXPECTED_PROTOCOL_SHA256,
    allow_synthetic_roundtrip: bool = False,
) -> BundleReceipt:
    """Assemble and seal a selected40 bundle without granting regional/pathway admission."""
    validated_protocol = _validate_protocol_sha256(protocol_sha256)

    disc_file = _resolve_input_file(discovery_export, label="discovery_export")
    rep_file = _resolve_input_file(replication_export, label="replication_export")
    reg_file = _resolve_input_file(regions_path, label="regions")
    path_file = _resolve_input_file(pathways_path, label="pathways")
    sheet_file = _resolve_input_file(sample_sheet_path, label="sample_sheet")
    resolved_out_dir = _prepare_output_dir(output_dir)

    bundle_out = resolved_out_dir / BUNDLE_FILENAME
    receipt_out = resolved_out_dir / BUNDLE_RECEIPT_FILENAME
    _require_absent(bundle_out, label="bundle file")
    _require_absent(receipt_out, label="bundle receipt")

    sample_audit, cohort_bindings = _load_and_validate_sample_sheet(
        sheet_file,
        expected_protocol_sha256=validated_protocol,
        allow_synthetic_roundtrip=allow_synthetic_roundtrip,
    )
    disc_case_ids, disc_ctrl_ids = cohort_bindings[DISCOVERY_COHORT_ID]
    rep_case_ids, rep_ctrl_ids = cohort_bindings[REPLICATION_COHORT_ID]

    discovery, disc_sidecar = _load_cohort_export(
        disc_file,
        label="discovery_export",
        expected_cohort_id=DISCOVERY_COHORT_ID,
        expected_case_ids=disc_case_ids,
        expected_control_ids=disc_ctrl_ids,
        expected_protocol_sha256=validated_protocol,
        allow_synthetic_roundtrip=allow_synthetic_roundtrip,
    )
    replication, rep_sidecar = _load_cohort_export(
        rep_file,
        label="replication_export",
        expected_cohort_id=REPLICATION_COHORT_ID,
        expected_case_ids=rep_case_ids,
        expected_control_ids=rep_ctrl_ids,
        expected_protocol_sha256=validated_protocol,
        allow_synthetic_roundtrip=allow_synthetic_roundtrip,
    )

    discovery_probe_map = {probe["probe_id"]: probe for probe in discovery["probes"]}
    discovery_gene_map = {gene["gene_id"]: gene for gene in discovery["genes"]}

    regions = _load_and_validate_regions(
        reg_file,
        discovery_probes=discovery_probe_map,
        expected_protocol_sha256=validated_protocol,
        allow_synthetic_roundtrip=allow_synthetic_roundtrip,
    )
    pathways = _load_and_validate_pathways(
        path_file,
        discovery_genes=discovery_gene_map,
        discovery_probes=discovery_probe_map,
        expected_protocol_sha256=validated_protocol,
        allow_synthetic_roundtrip=allow_synthetic_roundtrip,
    )

    bundle: AdmittedBundle = {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "cohort_admission_approved": True,
        "protocol_sha256": validated_protocol,
        "synthetic_roundtrip_fixture": allow_synthetic_roundtrip,
        "promotes_t02_results": False,
        "promotes_scientific_milestone": False,
        "selected40_sample_audit": sample_audit,
        "regions": regions,
        "pathways": pathways,
        "discovery": discovery,
        "replication": replication,
    }
    bundle_bytes, bundle_sha256 = _write_strict_json_file(bundle_out, bundle)
    verify_strict_json_file(bundle_out)

    input_digests: dict[str, InputFileDigest] = {
        "discovery_export": _digest_file(disc_file),
        "replication_export": _digest_file(rep_file),
        "regions": _digest_file(reg_file),
        "pathways": _digest_file(path_file),
        "sample_sheet": _digest_file(sheet_file),
    }
    if disc_sidecar is not None:
        input_digests["discovery_export_provenance"] = _digest_file(disc_sidecar)
    if rep_sidecar is not None:
        input_digests["replication_export_provenance"] = _digest_file(rep_sidecar)

    receipt: BundleReceipt = {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "mode": "build-bundle",
        "protocol_sha256": validated_protocol,
        "synthetic_roundtrip_fixture": allow_synthetic_roundtrip,
        "promotes_t02_results": False,
        "promotes_scientific_milestone": False,
        "strict_json_verified": True,
        "bundle_path": BUNDLE_FILENAME,
        "bundle_bytes": bundle_bytes,
        "bundle_sha256": bundle_sha256,
        "input_digests": input_digests,
        "counts": {
            "discovery_cases": DISCOVERY_CASES,
            "discovery_controls": DISCOVERY_CONTROLS,
            "discovery_samples": sample_audit["discovery_samples"],
            "replication_cases": REPLICATION_CASES,
            "replication_controls": REPLICATION_CONTROLS,
            "replication_samples": sample_audit["replication_samples"],
            "total_unique_samples": EXPECTED_TOTAL_SAMPLES,
            "discovery_probes": len(discovery["probes"]),
            "replication_probes": len(replication["probes"]),
            "discovery_genes": len(discovery["genes"]),
            "replication_genes": len(replication["genes"]),
            "regions": len(regions),
            "pathways": len(pathways),
        },
        "admission_checks": {
            "protocol_sha256_matched": True,
            "discovery_counts_exact": True,
            "replication_counts_exact": True,
            "zero_case_control_overlap": True,
            "zero_cross_cohort_overlap": True,
            "public_rights_verified": True,
            "open_license_or_geo_admission_verified": True,
            "cohort_export_provenance_bound": True,
            "cohort_sample_ids_bound": True,
            "non_synthetic_policy_enforced": True,
            "finite_statistics_verified": True,
            "region_probe_mappings_verified": True,
            "pathway_mappings_verified": True,
        },
    }
    _write_strict_json_file(receipt_out, receipt)
    verify_strict_json_file(receipt_out)
    return receipt


def _generate_synthetic_roundtrip_fixtures(fixture_dir: Path) -> dict[str, Path]:
    """Write deterministic synthetic selected40-shaped native exports for round-trip checks."""
    fixture_dir.mkdir(parents=True, exist_ok=False)

    disc_case_ids = [f"SYN_GSE97362_CASE_{idx:02d}" for idx in range(1, DISCOVERY_CASES + 1)]
    disc_ctrl_ids = [f"SYN_GSE97362_CTRL_{idx:02d}" for idx in range(1, DISCOVERY_CONTROLS + 1)]
    rep_case_ids = [f"SYN_GSE116300_CASE_{idx:02d}" for idx in range(1, REPLICATION_CASES + 1)]
    rep_ctrl_ids = [f"SYN_GSE116300_CTRL_{idx:02d}" for idx in range(1, REPLICATION_CONTROLS + 1)]

    discovery_tsv = fixture_dir / "gse97362-synthetic-discovery.tsv"
    discovery_rows = [
        ("cg00000001", "chr1", "1000", "0.0004", "0.82", "0.22", "false", "G1"),
        ("cg00000002", "chr1", "1300", "0.0009", "0.75", "0.23", "false", "G2"),
        ("cg00000003", "chr1", "1600", "0.0018", "0.68", "0.22", "false", "G3"),
        ("cg00000004", "chr1", "1900", "0.0029", "0.61", "0.21", "false", "G4"),
        ("cg00000005", "chr2", "5000", "0.0080", "-0.48", "0.18", "false", "G5"),
        ("cg00000006", "chr2", "5400", "0.0150", "-0.42", "0.18", "false", "G6"),
        ("cg00000007", "chr2", "5800", "0.0220", "-0.37", "0.17", "false", "G7"),
        ("cg00000008", "chr3", "9000", "0.0120", "0.31", "0.14", "false", "G8"),
        ("cg00000009", "chr3", "9250", "0.0250", "0.27", "0.14", "false", "G9"),
        ("cg00000010", "chr3", "9500", "0.0380", "0.24", "0.14", "false", "G10"),
        ("cg00000011", "chr4", "20000", "0.4100", "0.04", "0.15", "false", "G11"),
        ("cg00000012", "chr4", "25000", "0.6200", "-0.03", "0.15", "false", "G12"),
    ]
    with discovery_tsv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["probe_id", "chrom", "pos", "pval", "effect", "se", "masked", "gene_id"])
        writer.writerows(discovery_rows)
    _write_strict_json_file(
        discovery_tsv.with_name(discovery_tsv.name + PROVENANCE_SIDECAR_SUFFIX),
        {
            "schema_version": SCHEMA_VERSION,
            "cohort_id": DISCOVERY_COHORT_ID,
            "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
            "cases": DISCOVERY_CASES,
            "controls": DISCOVERY_CONTROLS,
            "cohort_admission_approved": True,
            "synthetic_roundtrip_fixture": True,
            "access_class": "public_geo",
            "license_or_admission": "geo_reviewed_public_admission",
            "case_sample_ids": disc_case_ids,
            "control_sample_ids": disc_ctrl_ids,
            "export_sha256": _sha256_bytes(discovery_tsv.read_bytes()),
        },
    )

    replication_csv = fixture_dir / "gse116300-synthetic-replication.csv"
    replication_rows = [
        ("cg00000001", "chr1", "1000", "0.0005", "0.78", "0.23", "false", "G1"),
        ("cg00000002", "chr1", "1300", "0.0011", "0.71", "0.24", "false", "G2"),
        ("cg00000003", "chr1", "1600", "0.0019", "0.64", "0.23", "false", "G3"),
        ("cg00000004", "chr1", "1900", "0.0032", "0.57", "0.22", "false", "G4"),
        # Region chr2:5000-5800 intentionally retains 1 observed probe + 1 masked + 1 absent
        # so qualify-synthetic emits an explicit held_missing_probes row.
        ("cg00000005", "chr2", "5000", "0.0450", "-0.26", "0.19", "false", "G5"),
        ("cg00000006", "chr2", "5400", "", "-0.12", "0.19", "true", "G6"),
        ("cg00000008", "chr3", "9000", "0.0180", "0.29", "0.15", "false", "G8"),
        ("cg00000009", "chr3", "9250", "0.0310", "0.25", "0.15", "false", "G9"),
        ("cg00000010", "chr3", "9500", "0.0440", "0.21", "0.15", "false", "G10"),
        ("cg00000011", "chr4", "20000", "0.5200", "-0.02", "0.16", "false", "G11"),
        ("cg00000012", "chr4", "25000", "0.7100", "0.01", "0.16", "false", "G12"),
    ]
    with replication_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["probe_id", "chrom", "pos", "pval", "effect", "se", "masked", "gene_id"])
        writer.writerows(replication_rows)
    _write_strict_json_file(
        replication_csv.with_name(replication_csv.name + PROVENANCE_SIDECAR_SUFFIX),
        {
            "schema_version": SCHEMA_VERSION,
            "cohort_id": REPLICATION_COHORT_ID,
            "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
            "cases": REPLICATION_CASES,
            "controls": REPLICATION_CONTROLS,
            "cohort_admission_approved": True,
            "synthetic_roundtrip_fixture": True,
            "access_class": "public_geo",
            "license_or_admission": "geo_reviewed_public_admission",
            "case_sample_ids": rep_case_ids,
            "control_sample_ids": rep_ctrl_ids,
            "export_sha256": _sha256_bytes(replication_csv.read_bytes()),
        },
    )

    regions_tsv = fixture_dir / "selected40-regions.tsv"
    with regions_tsv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["region_id", "chrom", "start", "end", "probe_ids"])
        writer.writerow(
            [
                "chr1:1000-1900",
                "chr1",
                "1000",
                "1900",
                "cg00000001;cg00000002;cg00000003;cg00000004",
            ]
        )
        writer.writerow(
            ["chr2:5000-5800", "chr2", "5000", "5800", "cg00000005;cg00000006;cg00000007"]
        )
        writer.writerow(
            ["chr3:9000-9500", "chr3", "9000", "9500", "cg00000008;cg00000009;cg00000010"]
        )

    pathways_json = fixture_dir / "selected40-pathways.json"
    _write_strict_json_file(
        pathways_json,
        {
            "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
            "synthetic_roundtrip_fixture": True,
            "pathways": [
                {
                    "pathway_id": "R-HSA-000001",
                    "pathway_name": "Synthetic Chromatin Remodeling",
                    "gene_ids": ["G1", "G2", "G3", "G4"],
                    "probe_ids": ["cg00000001", "cg00000002", "cg00000003", "cg00000004"],
                },
                {
                    "pathway_id": "R-HSA-000002",
                    "pathway_name": "Synthetic Developmental Signaling",
                    "gene_ids": ["G8", "G9", "G10"],
                    "probe_ids": ["cg00000008", "cg00000009", "cg00000010"],
                },
                {
                    "pathway_id": "R-HSA-000003",
                    "pathway_name": "Synthetic Small Held Set",
                    "gene_ids": ["G11", "G12"],
                },
            ],
        },
    )

    samples: list[dict[str, object]] = []
    for sample_id in disc_case_ids:
        samples.append(
            {
                "sample_id": sample_id,
                "cohort_id": DISCOVERY_COHORT_ID,
                "group": "case",
                "access_class": "public_geo",
                "license_or_admission": "geo_reviewed_public_admission",
            }
        )
    for sample_id in disc_ctrl_ids:
        samples.append(
            {
                "sample_id": sample_id,
                "cohort_id": DISCOVERY_COHORT_ID,
                "group": "native_control",
                "access_class": "public_geo",
                "license_or_admission": "geo_reviewed_public_admission",
            }
        )
    for sample_id in rep_case_ids:
        samples.append(
            {
                "sample_id": sample_id,
                "cohort_id": REPLICATION_COHORT_ID,
                "group": "case",
                "access_class": "public_geo",
                "license_or_admission": "geo_reviewed_public_admission",
            }
        )
    for sample_id in rep_ctrl_ids:
        samples.append(
            {
                "sample_id": sample_id,
                "cohort_id": REPLICATION_COHORT_ID,
                "group": "native_control",
                "access_class": "public_geo",
                "license_or_admission": "geo_reviewed_public_admission",
            }
        )

    sample_sheet_json = fixture_dir / "selected40-sample-sheet.json"
    _write_strict_json_file(
        sample_sheet_json,
        {
            "schema_version": SCHEMA_VERSION,
            "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
            "cohort_admission_approved": True,
            "synthetic_roundtrip_fixture": True,
            "access_class": "public_geo",
            "license_or_admission": "geo_reviewed_public_admission",
            "samples": samples,
        },
    )

    return {
        "discovery_export": discovery_tsv,
        "replication_export": replication_csv,
        "regions": regions_tsv,
        "pathways": pathways_json,
        "sample_sheet": sample_sheet_json,
    }


def _runner_environment(repo_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONWARNINGS"] = "error"
    scripts_dir = str(repo_root / "scripts")
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{scripts_dir}{os.pathsep}{existing}" if existing else scripts_dir
    return env


# Independent, ordered control for the selected40 synthetic fixture only.
FIXTURE_REGIONS: Final[tuple[tuple[str, int, tuple[int, ...]], ...]] = (
    ("chr1", 1, (1000, 1300, 1600, 1900)),
    ("chr2", 5, (5000, 5400, 5800)),
    ("chr3", 8, (9000, 9250, 9500)),
    ("chr4", 11, (20000,)),
    ("chr4", 12, (25000,)),
)


def _qualifies_family(cohort: CohortInferenceOutput, *, replication: bool) -> bool:
    """Check both ordered families of the selected40 synthetic control before transfer."""
    regions = cohort["regions"]
    paths = cohort["pathways"]
    region_ids = [
        f"{chrom}:{positions[0]}-{positions[-1]}" for chrom, _, positions in FIXTURE_REGIONS
    ]
    if (
        [r["region_id"] for r in regions] != region_ids
        or [p["pathway_id"] for p in paths] != [f"R-HSA-{n:06d}" for n in range(1, 4)]
        or cohort["missing_frozen_gene_ids"] != (["G6", "G7"] if replication else [])
        or cohort["excluded_extra_gene_count"] != 0
    ):
        return False
    for i, region in enumerate(regions):
        chrom, first, positions = FIXTURE_REGIONS[i]
        lost = replication and i == 1
        count = len(positions)
        present = [f"cg{n:08d}" for n in range(first, first + count) if not lost or n == first]
        tested = i < 3 and not lost
        status = (
            "tested" if tested else "held_missing_probes" if lost else "held_insufficient_probes"
        )
        if (
            region["chrom"] != chrom
            or region["start_bp"] != positions[0]
            or region["end_bp"] != positions[-1]
            or region["present_probe_ids"] != present
            or region["discovery_probe_count"] != count
            or region["probe_count"] != count
            or region["replication_probe_count"] != (len(present) if replication else None)
            or region["observed_count"] != len(present)
            or region["missing_count"] != count - len(present)
            or region["status"] != status
            or region["disposition"] != status
            or region["missing_probe_ids"] != (["cg00000006", "cg00000007"] if lost else [])
            or (region["p_brown"] is not None) != tested
            or region["p_brown"] != region["p_value"]
            or region["q_bh"] != region["bh_q_value"]
        ):
            return False
    for i, path in enumerate(paths):
        size = (4, 3, 2)[i]
        status = (
            "held_insufficient_genes"
            if i == 2
            else "held_missing_frozen_genes"
            if replication
            else "tested"
        )
        if (
            path["set_size"] != size
            or path["complement_size"] != 12 - size
            or path["missing_set_size"] != 0
            or path["missing_complement_size"] != (2 if replication else 0)
            or path["disposition"] != status
            or any(
                (value is not None) != (status == "tested")
                for value in (
                    path["t_camera"],
                    path["p_camera"],
                    path["q_bh"],
                    path["t_naive"],
                    path["p_naive"],
                )
            )
        ):
            return False
    regional_bh = benjamini_hochberg([r["p_brown"] for r in regions])
    pathway_bh = benjamini_hochberg([r["p_camera"] for r in paths])
    return (
        cohort["total_regions"] == len(regions)
        and cohort["held_regions"] == regional_bh["missing_count"]
        and cohort["tested_regions"] == regional_bh["tested_count"]
        and json.dumps(cohort["regional_bh"], sort_keys=True)
        == json.dumps(regional_bh, sort_keys=True)
        and json.dumps(cohort["pathway_bh"], sort_keys=True)
        == json.dumps(pathway_bh, sort_keys=True)
        and [r["q_bh"] for r in regions] == [b["q_bh"] for b in regional_bh["results"]]
        and [r["q_bh"] for r in paths] == [b["q_bh"] for b in pathway_bh["results"]]
    )


def _competitive_family_matches(outputs: dict[str, dict[str, object]]) -> bool:
    """Receive the fixed synthetic family and separately replay all transfer rows."""
    try:
        config = outputs["frozen-discovery-config.json"]
        discovery = cast(CohortInferenceOutput, outputs["discovery-results.json"])
        replication = cast(CohortInferenceOutput, outputs["replication-results.json"])
        paths = cast(list[dict[str, object]], config["frozen_pathways"])
        if (
            config["frozen_gene_ids"] != sorted(f"G{i}" for i in range(1, 13))
            or [path["gene_ids"] for path in paths]
            != [["G1", "G2", "G3", "G4"], ["G10", "G8", "G9"], ["G11", "G12"]]
            or not _qualifies_family(discovery, replication=False)
            or not _qualifies_family(replication, replication=True)
            or [path["pathway_id"] for path in paths]
            != [p["pathway_id"] for p in discovery["pathways"]]
        ):
            return False
        expected = build_transfer_receipt(discovery, replication, bh_alpha=0.05)
        return (
            expected["summary"]["matched_tested_pathways"] == 0
            and expected["summary"]["pathway_direction_denominator"] == 0
            and expected["summary"]["matched_tested_regions"] == 2
            and json.dumps(outputs["transfer-receipt.json"], sort_keys=True, allow_nan=False)
            == json.dumps(expected, sort_keys=True, allow_nan=False)
        )
    except (KeyError, TypeError, ValueError, IndexError):
        return False


def run_verify_roundtrip(
    output_dir: Path,
    *,
    repo_root: Path | None = None,
    runner_script: Path | None = None,
    python_executable: str = sys.executable,
    timeout_s: float = 120.0,
) -> tuple[int, RoundtripReceipt]:
    """Run synthetic selected40 build-bundle and qualify-synthetic end-to-end round-trip."""
    resolved_repo_root = (
        _reject_symlink_and_resolve(repo_root, label="repo_root")
        if repo_root is not None
        else Path(__file__).resolve().parents[1]
    )
    resolved_runner = (
        _resolve_input_file(runner_script, label="runner_script")
        if runner_script is not None
        else _resolve_input_file(
            resolved_repo_root / "scripts" / "t02_regional_pathway_runner.py",
            label="runner_script",
        )
    )
    resolved_out_dir = _prepare_output_dir(output_dir)

    fixture_dir = resolved_out_dir / "fixtures"
    bundle_dir = resolved_out_dir / "bundle"
    exec_dir = resolved_out_dir / "qualify-synthetic"
    receipt_path = resolved_out_dir / ROUNDTRIP_RECEIPT_FILENAME

    for target, target_label in (
        (fixture_dir, "fixtures directory"),
        (bundle_dir, "bundle directory"),
        (exec_dir, "qualify-synthetic directory"),
        (receipt_path, "roundtrip receipt"),
    ):
        _require_absent(target, label=target_label)

    fixtures = _generate_synthetic_roundtrip_fixtures(fixture_dir)
    bundle_receipt = build_bundle(
        discovery_export=fixtures["discovery_export"],
        replication_export=fixtures["replication_export"],
        regions_path=fixtures["regions"],
        pathways_path=fixtures["pathways"],
        sample_sheet_path=fixtures["sample_sheet"],
        output_dir=bundle_dir,
        protocol_sha256=EXPECTED_PROTOCOL_SHA256,
        allow_synthetic_roundtrip=True,
    )
    bundle_path = bundle_dir / BUNDLE_FILENAME
    bundle_sha256 = bundle_receipt["bundle_sha256"]

    cmd = [
        python_executable,
        str(resolved_runner),
        "qualify-synthetic",
        "--cohort-bundle",
        str(bundle_path),
        "--expected-sha256",
        bundle_sha256,
        "--out-dir",
        str(exec_dir),
        "--protocol-sha256",
        EXPECTED_PROTOCOL_SHA256,
    ]
    completed = subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout_s,
        cwd=str(resolved_repo_root),
        env=_runner_environment(resolved_repo_root),
    )

    checks: list[RoundtripCheck] = []
    artifacts: list[InputFileDigest] = []
    parsed_outputs: dict[str, dict[str, object]] = {}
    strict_json_ok = True
    json_files_verified = 0

    def record(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "passed": passed, "detail": detail})

    record(
        "synthetic_fixture_labeled",
        bundle_receipt["synthetic_roundtrip_fixture"] is True
        and bundle_receipt["promotes_t02_results"] is False
        and bundle_receipt["promotes_scientific_milestone"] is False,
        (
            "Sealed round-trip bundle and receipt assert synthetic_roundtrip_fixture=true "
            "and non-promotion flags"
        ),
    )
    record(
        "qualify_synthetic_exit_zero",
        completed.returncode == 0,
        (
            "t02_regional_pathway_runner qualify-synthetic exited 0"
            if completed.returncode == 0
            else f"qualify-synthetic exited {completed.returncode}: {completed.stderr.strip()}"
        ),
    )

    missing_files: list[str] = []
    if exec_dir.is_dir():
        for path in sorted(exec_dir.rglob("*")):
            if path.is_symlink():
                strict_json_ok = False
                record("no_symlink_outputs", False, f"Symlink output rejected: {path.name}")
                continue
            if not path.is_file():
                continue
            raw = path.read_bytes()
            rel = path.relative_to(resolved_out_dir).as_posix()
            artifacts.append({"path": rel, "bytes": len(raw), "sha256": _sha256_bytes(raw)})
            if path.suffix == ".json":
                try:
                    obj = loads_strict_json(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                    strict_json_ok = False
                    record(f"strict_json:{path.name}", False, f"Strict JSON failure: {exc}")
                else:
                    json_files_verified += 1
                    if isinstance(obj, dict):
                        parsed_outputs[path.name] = cast(dict[str, object], obj)
                    else:
                        strict_json_ok = False
                        record(
                            f"strict_json_object:{path.name}",
                            False,
                            "Expected JSON object root",
                        )
        for req_name in REQUIRED_RUNNER_FILES:
            if req_name not in parsed_outputs:
                missing_files.append(req_name)
    else:
        missing_files.extend(REQUIRED_RUNNER_FILES)

    record(
        "required_runner_outputs_present",
        len(missing_files) == 0,
        (
            f"All {len(REQUIRED_RUNNER_FILES)} required runner JSON outputs present"
            if not missing_files
            else f"Missing required runner JSON outputs: {', '.join(missing_files)}"
        ),
    )
    record(
        "strict_json_verified",
        strict_json_ok and json_files_verified >= len(REQUIRED_RUNNER_FILES),
        f"Verified {json_files_verified} strict RFC 8259 JSON files",
    )

    promo_violations: list[str] = []
    for name in REQUIRED_RUNNER_FILES:
        payload = parsed_outputs.get(name)
        if payload is None:
            continue
        if (
            payload.get("promotes_t02_results") is not False
            or payload.get("scientific_admission") is not False
            or payload.get("synthetic_roundtrip_fixture") is not True
        ):
            promo_violations.append(f"{name}:synthetic scope or non-promotion guard missing")
    record(
        "non_promotion_preserved",
        len(missing_files) == 0 and len(promo_violations) == 0,
        (
            "All runner outputs assert promotes_t02_results: false"
            if not promo_violations and not missing_files
            else f"Promotion guard violation: {', '.join(promo_violations) or 'missing outputs'}"
        ),
    )

    expected_files = [
        {
            "path": item["path"].removeprefix("qualify-synthetic/"),
            "bytes": item["bytes"],
            "sha256": item["sha256"],
        }
        for item in artifacts
        if item["path"] != "qualify-synthetic/execution-manifest.json"
    ]
    manifest = parsed_outputs.get("execution-manifest.json")
    manifest_ok = (
        manifest is not None
        and manifest.get("mode") == "qualify-synthetic"
        and manifest.get("result_scope") == "synthetic_qualification_only"
        and manifest.get("synthetic_roundtrip_fixture") is True
        and manifest.get("scientific_admission") is False
        and manifest.get("cohort_bundle_sha256") == bundle_sha256
        and manifest.get("protocol_sha256") == EXPECTED_PROTOCOL_SHA256
        and manifest.get("requires_independent_receiving") is True
        and manifest.get("strict_json_verified") is True
        and manifest.get("files") == expected_files
        and manifest.get("file_count") == manifest.get("json_files_verified") == len(expected_files)
        and [item["path"] for item in expected_files]
        == sorted(set(REQUIRED_RUNNER_FILES) - {"execution-manifest.json"})
        and _sha256_bytes(bundle_path.read_bytes()) == bundle_sha256
    )
    record(
        "execution_manifest_provenance",
        manifest_ok,
        (
            "execution-manifest.json matches bundle SHA-256 and frozen protocol"
            if manifest_ok
            else "execution-manifest.json failed provenance verification"
        ),
    )

    # Internally consistent altered statistics can also reproduce their own
    # adjusted values, transfers and digests. Recompute from the sealed input
    # in this process, independently of the supplied runner executable.
    replay_matches = False
    if manifest_ok and strict_json_ok and not missing_files:
        with tempfile.TemporaryDirectory() as scratch:
            replay = run_qualify_synthetic(bundle_path, bundle_sha256, Path(scratch) / "expected")
            # The manifest includes hashes and sizes of all four output files.
            replay_matches = json.dumps(replay, sort_keys=True) == json.dumps(
                manifest, sort_keys=True
            )
    record(
        "sealed_fixture_replay",
        replay_matches,
        "Recomputed frozen configuration, both result families and transfer must match the sealed fixture.",
    )

    frozen_cfg = parsed_outputs.get("frozen-discovery-config.json")
    frozen_region_count = 0
    frozen_membership_ok = False
    if frozen_cfg is not None and isinstance(frozen_cfg.get("frozen_regions"), list):
        raw_frozen = cast(list[object], frozen_cfg["frozen_regions"])
        frozen_region_count = len(raw_frozen)
        frozen_membership_ok = frozen_region_count == len(FIXTURE_REGIONS)
        for item, (chrom, first, positions) in zip(raw_frozen, FIXTURE_REGIONS, strict=False):
            if not isinstance(item, dict):
                frozen_membership_ok = False
                break
            row = cast(dict[str, object], item)
            ids = [f"cg{n:08d}" for n in range(first, first + len(positions))]
            if (
                row.get("chrom") != chrom
                or row.get("probe_positions") != list(positions)
                or row.get("discovery_probe_count") != len(ids)
                or row.get("discovery_observed_count") != len(ids)
                or row.get("probe_ids") != ids
                or row.get("region_id") != f"{chrom}:{positions[0]}-{positions[-1]}"
            ):
                frozen_membership_ok = False
                break
    record(
        "discovery_frozen_region_membership",
        frozen_membership_ok,
        (
            f"Preserved discovery-frozen region membership across {frozen_region_count} regions"
            if frozen_membership_ok
            else "Discovery-frozen region membership did not match expected fixture regions"
        ),
    )

    rep_results = parsed_outputs.get("replication-results.json")
    transfer_receipt = parsed_outputs.get("transfer-receipt.json")
    record(
        "discovery_frozen_competitive_family",
        _competitive_family_matches(parsed_outputs),
        "The selected40 fixture must keep all three pathways and hold both comparisons missing G6 and G7.",
    )
    held_rep_count = 0
    held_transfer_count = 0
    if rep_results is not None and isinstance(rep_results.get("regions"), list):
        for row in cast(list[object], rep_results["regions"]):
            if isinstance(row, dict):
                row_map = cast(Mapping[str, object], row)
                if (
                    row_map.get("status") == "held_missing_probes"
                    and isinstance(row_map.get("missing_probe_ids"), list)
                    and len(cast(list[object], row_map["missing_probe_ids"])) > 0
                ):
                    held_rep_count += 1
    if transfer_receipt is not None and isinstance(transfer_receipt.get("regional_transfer"), list):
        for row in cast(list[object], transfer_receipt["regional_transfer"]):
            if isinstance(row, dict):
                row_map = cast(Mapping[str, object], row)
                if (
                    row_map.get("status") == "held_missing_probes"
                    and isinstance(row_map.get("missing_probe_ids"), list)
                    and len(cast(list[object], row_map["missing_probe_ids"])) > 0
                ):
                    held_transfer_count += 1
    held_ok = held_rep_count == held_transfer_count == 1
    record(
        "explicit_held_missing_probes_preserved",
        held_ok,
        (
            f"Preserved {held_rep_count} replication and {held_transfer_count} transfer "
            "held_missing_probes region row(s)"
            if held_ok
            else "Missing explicit held_missing_probes rows in replication or transfer outputs"
        ),
    )

    all_passed = all(item["passed"] for item in checks)
    receipt: RoundtripReceipt = {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "mode": "verify-roundtrip",
        "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
        "synthetic_roundtrip_fixture": True,
        "promotes_t02_results": False,
        "promotes_scientific_milestone": False,
        "strict_json_verified": strict_json_ok,
        "all_checks_passed": all_passed,
        "bundle_path": f"bundle/{BUNDLE_FILENAME}",
        "bundle_sha256": bundle_sha256,
        "runner_exit_code": completed.returncode,
        "json_files_verified": json_files_verified,
        "frozen_region_count": frozen_region_count,
        "held_missing_probes_region_count": held_rep_count,
        "checks": checks,
        "artifacts": artifacts,
    }
    _write_strict_json_file(receipt_path, receipt)
    verify_strict_json_file(receipt_path)
    return (0 if all_passed else 1), receipt


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser_cmd = subparsers.add_parser(
        "build-bundle",
        help="Validate selected40 native exports and emit a sealed JSON bundle",
    )
    build_parser_cmd.add_argument("--discovery-export", type=Path, required=True)
    build_parser_cmd.add_argument("--replication-export", type=Path, required=True)
    build_parser_cmd.add_argument("--regions", type=Path, required=True)
    build_parser_cmd.add_argument("--pathways", type=Path, required=True)
    build_parser_cmd.add_argument("--sample-sheet", type=Path, required=True)
    build_parser_cmd.add_argument("--output-dir", type=Path, required=True)
    build_parser_cmd.add_argument(
        "--protocol-sha256",
        type=str,
        default=EXPECTED_PROTOCOL_SHA256,
        help="Expected 64-character frozen protocol SHA-256 hex digest",
    )
    build_parser_cmd.add_argument(
        "--allow-synthetic-roundtrip",
        action="store_true",
        default=False,
        help=(
            "Explicit opt-in for synthetic_roundtrip_fixture inputs; forbidden for admitted "
            "empirical builds"
        ),
    )

    rt_parser = subparsers.add_parser(
        "verify-roundtrip",
        help="Run synthetic selected40 build-bundle and qualify-synthetic end-to-end verification",
    )
    rt_parser.add_argument("--output-dir", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "build-bundle":
            receipt = build_bundle(
                discovery_export=args.discovery_export,
                replication_export=args.replication_export,
                regions_path=args.regions,
                pathways_path=args.pathways,
                sample_sheet_path=args.sample_sheet,
                output_dir=args.output_dir,
                protocol_sha256=args.protocol_sha256,
                allow_synthetic_roundtrip=args.allow_synthetic_roundtrip,
            )
            print(
                dumps_strict_json(
                    {
                        "mode": receipt["mode"],
                        "bundle_path": receipt["bundle_path"],
                        "bundle_sha256": receipt["bundle_sha256"],
                        "protocol_sha256": receipt["protocol_sha256"],
                        "synthetic_roundtrip_fixture": receipt["synthetic_roundtrip_fixture"],
                        "promotes_t02_results": receipt["promotes_t02_results"],
                        "promotes_scientific_milestone": receipt["promotes_scientific_milestone"],
                    },
                    indent=None,
                )
            )
            return 0

        rc, rt_receipt = run_verify_roundtrip(args.output_dir)
        print(
            dumps_strict_json(
                {
                    "mode": rt_receipt["mode"],
                    "all_checks_passed": rt_receipt["all_checks_passed"],
                    "bundle_sha256": rt_receipt["bundle_sha256"],
                    "runner_exit_code": rt_receipt["runner_exit_code"],
                    "synthetic_roundtrip_fixture": rt_receipt["synthetic_roundtrip_fixture"],
                    "promotes_t02_results": rt_receipt["promotes_t02_results"],
                    "promotes_scientific_milestone": rt_receipt["promotes_scientific_milestone"],
                },
                indent=None,
            )
        )
        return rc
    except (FileExistsError, FileNotFoundError, OSError, RuntimeError, ValueError) as exc:
        print(f"t02_selected40_bundle_builder error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
