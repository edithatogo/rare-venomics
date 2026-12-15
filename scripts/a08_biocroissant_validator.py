#!/usr/bin/env python3
"""Offline MLCommons Croissant 1.0 + BioCroissant metadata and rights-boundary validator."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeGuard, cast

SCHEMA_VERSION = 1
WORK_PACKAGE_ID = "WP-A08-BIOCROISSANT-01"
MILESTONE_ID = "A08.hub_assurance"
VALIDATOR_NAME = "a08_biocroissant_validator"
DEFAULT_SOURCE_SHA = "c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2"
RECORDED_DATE = "2026-12-15"

REPO_CROISSANT_REL = "research/releases/2026-12-11-assurance-metadata/croissant.json"
REPO_INVENTORY_REL = "research/releases/2026-12-11-assurance-metadata/release-inventory.json"
ASSURANCE_METADATA_REL = "scripts/assurance_metadata.py"

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
NCBI_TAXON_RE = re.compile(r"^NCBITaxon:[1-9][0-9]*$")
ONTOLOGY_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*:[0-9]+$")
MIME_TYPE_RE = re.compile(r"^[a-z0-9][a-z0-9.+-]*/[a-z0-9][a-z0-9.+-]*$")
POSITIVE_SIZE_STR_RE = re.compile(r"^\s*([1-9][0-9]*)\s*(?:B|bytes)?\s*$")

CROISSANT_CONFORMS_TO = frozenset(
    {
        "http://mlcommons.org/croissant/1.0",
        "https://mlcommons.org/croissant/1.0",
        "http://mlcommons.org/croissant/1.1",
        "https://mlcommons.org/croissant/1.1",
    }
)
VALID_DATASET_TYPES = frozenset(
    {
        "sc:Dataset",
        "Dataset",
        "https://schema.org/Dataset",
        "http://schema.org/Dataset",
    }
)
VALID_DATA_TYPES = frozenset(
    {
        "sc:Text",
        "sc:Integer",
        "sc:Float",
        "sc:Boolean",
        "sc:URL",
        "sc:Date",
        "sc:DateTime",
        "sc:ImageObject",
        "cr:Split",
        "cr:Label",
        "https://schema.org/Text",
        "https://schema.org/Integer",
        "https://schema.org/Float",
        "https://schema.org/Boolean",
        "https://schema.org/URL",
        "https://schema.org/Date",
        "https://schema.org/DateTime",
    }
)
REQUIRED_CONTEXT_STRINGS: dict[str, tuple[str, ...]] = {
    "@vocab": ("https://schema.org/", "http://schema.org/"),
    "cr": ("http://mlcommons.org/croissant/", "https://mlcommons.org/croissant/"),
    "sc": ("https://schema.org/", "http://schema.org/"),
    "dct": ("http://purl.org/dc/terms/", "https://purl.org/dc/terms/"),
    "conformsTo": ("dct:conformsTo",),
    "recordSet": ("cr:recordSet",),
    "field": ("cr:field",),
}
DATA_TYPE_CONTEXT_BINDINGS: tuple[str, ...] = (
    "cr:dataType",
    "http://mlcommons.org/croissant/dataType",
    "https://mlcommons.org/croissant/dataType",
)
SOURCE_CONTEXT_BINDINGS: dict[str, tuple[str, ...]] = {
    "source": (
        "cr:source",
        "http://mlcommons.org/croissant/source",
        "https://mlcommons.org/croissant/source",
    ),
    "fileObject": (
        "cr:fileObject",
        "http://mlcommons.org/croissant/fileObject",
        "https://mlcommons.org/croissant/fileObject",
    ),
    "fileSet": (
        "cr:fileSet",
        "http://mlcommons.org/croissant/fileSet",
        "https://mlcommons.org/croissant/fileSet",
    ),
    "extract": (
        "cr:extract",
        "http://mlcommons.org/croissant/extract",
        "https://mlcommons.org/croissant/extract",
    ),
    "containedIn": (
        "cr:containedIn",
        "http://mlcommons.org/croissant/containedIn",
        "https://mlcommons.org/croissant/containedIn",
    ),
    "includes": (
        "cr:includes",
        "http://mlcommons.org/croissant/includes",
        "https://mlcommons.org/croissant/includes",
    ),
    "references": (
        "cr:references",
        "http://mlcommons.org/croissant/references",
        "https://mlcommons.org/croissant/references",
    ),
}
CODE_ONLY_LICENSE_TOKENS: tuple[str, ...] = (
    "apache-2.0",
    "apache 2.0",
    "licenses/license-2.0",
    "spdx.org/licenses/apache-2.0",
)
CONFLATED_RIGHTS_PHRASES: tuple[str, ...] = (
    "apache-2.0",
    "apache 2.0",
    "same as code",
    "inherited from code",
    "blanket redistribution",
    "unrestricted redistribution",
)


@dataclass(frozen=True)
class ValidationFinding:
    """Single fail-closed diagnostic finding."""

    code: str
    path: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "path": self.path,
            "message": self.message,
        }


@dataclass(frozen=True)
class ValidationReport:
    """Structured result of offline Croissant / BioCroissant validation."""

    valid: bool
    mode: str
    conforms_to: tuple[str, ...]
    distribution_count: int
    recordset_count: int
    field_count: int
    inline_row_count: int
    biocroissant_checked: bool
    admits_real_cohorts: bool | None
    promotes_a08: bool | None
    findings: tuple[ValidationFinding, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "mode": self.mode,
            "conforms_to": list(self.conforms_to),
            "distribution_count": self.distribution_count,
            "recordset_count": self.recordset_count,
            "field_count": self.field_count,
            "inline_row_count": self.inline_row_count,
            "biocroissant_checked": self.biocroissant_checked,
            "admits_real_cohorts": self.admits_real_cohorts,
            "promotes_a08": self.promotes_a08,
            "error_count": len(self.findings),
            "findings": [item.to_dict() for item in self.findings],
        }


def sha256_bytes(data: bytes) -> str:
    """Return lowercase hexadecimal SHA-256 digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    """Return lowercase hexadecimal SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json_bytes(payload: Mapping[str, Any]) -> bytes:
    """Return deterministic compact UTF-8 JSON bytes for content hashing."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _is_nonempty_str(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and bool(value.strip())


def _is_strict_int(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_str_dict(value: object) -> TypeGuard[dict[str, Any]]:
    return isinstance(value, dict)


def _extract_ref_id(value: object) -> str | None:
    if _is_nonempty_str(value):
        return value.strip()
    if _is_str_dict(value):
        ref = value.get("@id")
        if _is_nonempty_str(ref):
            return ref.strip()
    return None


def _parse_positive_content_size(value: object) -> int | None:
    if _is_strict_int(value):
        return value if value > 0 else None
    if isinstance(value, str):
        match = POSITIVE_SIZE_STR_RE.fullmatch(value)
        if match is not None:
            return int(match.group(1))
    return None


def _is_code_only_license(value: str) -> bool:
    lowered = value.strip().lower()
    return any(token in lowered for token in CODE_ONLY_LICENSE_TOKENS)


def _has_conflated_rights(value: str) -> bool:
    lowered = value.strip().lower()
    if "does not grant" in lowered or "separate from" in lowered or "distinct from" in lowered:
        # Remove explicit negation clauses before checking for conflation.
        cleaned = re.sub(
            r"apache[- ]2\.0\s+code\s+licen[cs]e\s+does\s+not\s+grant[^;.]*",
            "",
            lowered,
        )
        cleaned = re.sub(r"separate\s+from\s+apache[- ]2\.0[^;.]*", "", cleaned)
        cleaned = re.sub(r"distinct\s+from\s+apache[- ]2\.0[^;.]*", "", cleaned)
        lowered = cleaned
    return any(phrase in lowered for phrase in CONFLATED_RIGHTS_PHRASES)


def _matches_context_binding(value: object, allowed: tuple[str, ...]) -> bool:
    if isinstance(value, str):
        return value in allowed
    if _is_str_dict(value):
        term_id = value.get("@id")
        return isinstance(term_id, str) and term_id in allowed
    return False


def _require_context_binding(
    context: Mapping[str, Any] | None,
    term: str,
    reported_terms: set[str],
    findings: list[ValidationFinding],
) -> bool:
    if context is None:
        return False
    allowed = SOURCE_CONTEXT_BINDINGS[term]
    if _matches_context_binding(context.get(term), allowed):
        return True
    if term not in reported_terms:
        reported_terms.add(term)
        findings.append(
            ValidationFinding(
                "invalid_context_term",
                f"@context.{term}",
                f"Missing or invalid Croissant @context binding for {term}.",
            )
        )
    return False


def _validate_context_and_header(
    doc: Mapping[str, Any],
    findings: list[ValidationFinding],
    *,
    require_version: bool,
) -> list[str]:
    doc_type = doc.get("@type")
    if not _is_nonempty_str(doc_type) or doc_type not in VALID_DATASET_TYPES:
        findings.append(
            ValidationFinding(
                "invalid_dataset_type",
                "@type",
                "Dataset @type must be sc:Dataset or https://schema.org/Dataset.",
            )
        )

    context = doc.get("@context")
    if not _is_str_dict(context):
        findings.append(
            ValidationFinding(
                "missing_required_key",
                "@context",
                "Croissant @context must be a JSON-LD object.",
            )
        )
    else:
        for key, allowed in REQUIRED_CONTEXT_STRINGS.items():
            val = context.get(key)
            if not isinstance(val, str) or val not in allowed:
                findings.append(
                    ValidationFinding(
                        "invalid_context_term",
                        f"@context.{key}",
                        f"Missing or invalid Croissant @context binding for {key}.",
                    )
                )
        valid_dt_ctx = _matches_context_binding(context.get("dataType"), DATA_TYPE_CONTEXT_BINDINGS)
        if not valid_dt_ctx:
            findings.append(
                ValidationFinding(
                    "invalid_context_term",
                    "@context.dataType",
                    "Croissant @context.dataType must bind to cr:dataType.",
                )
            )

    conforms_raw = doc.get("conformsTo")
    matched_conforms: list[str] = []
    if _is_nonempty_str(conforms_raw):
        candidates = [conforms_raw.strip()]
    elif isinstance(conforms_raw, list) and conforms_raw:
        conforms_items = cast(list[object], conforms_raw)
        candidates = [item.strip() for item in conforms_items if _is_nonempty_str(item)]
    else:
        candidates = []

    for item in candidates:
        if item in CROISSANT_CONFORMS_TO:
            matched_conforms.append(item)

    if not matched_conforms:
        findings.append(
            ValidationFinding(
                "invalid_conforms_to",
                "conformsTo",
                "conformsTo must declare MLCommons Croissant 1.0 or 1.1 URI.",
            )
        )

    for key in ("name", "description", "license"):
        if not _is_nonempty_str(doc.get(key)):
            findings.append(
                ValidationFinding(
                    "missing_required_key",
                    key,
                    f"Required Croissant metadata field {key!r} is missing or empty.",
                )
            )

    license_val = doc.get("license")
    if _is_nonempty_str(license_val) and _is_code_only_license(license_val):
        findings.append(
            ValidationFinding(
                "conflated_redistribution_rights",
                "license",
                "Dataset license must not conflate repository Apache-2.0 code license as dataset rights.",
            )
        )

    if require_version and not _is_nonempty_str(doc.get("version")):
        findings.append(
            ValidationFinding(
                "missing_required_key",
                "version",
                "Required Croissant metadata field 'version' is missing or empty.",
            )
        )

    return matched_conforms


def _validate_distribution(
    doc: Mapping[str, Any],
    context: Mapping[str, Any] | None,
    reported_context_terms: set[str],
    findings: list[ValidationFinding],
) -> tuple[dict[str, str], int]:
    if "distribution" not in doc:
        return {}, 0

    dist_raw = doc.get("distribution")
    if not isinstance(dist_raw, list):
        findings.append(
            ValidationFinding(
                "invalid_distribution",
                "distribution",
                "distribution must be a JSON array of cr:FileObject or cr:FileSet entries.",
            )
        )
        return {}, 0

    dist_types: dict[str, str] = {}
    pending_contained_in: list[tuple[str, str, str]] = []
    entries = cast(list[object], dist_raw)

    for idx, entry in enumerate(entries):
        prefix = f"distribution[{idx}]"
        if not _is_str_dict(entry):
            findings.append(
                ValidationFinding(
                    "invalid_distribution_entry",
                    prefix,
                    "Each distribution entry must be a JSON object.",
                )
            )
            continue

        entry_type = entry.get("@type")
        if not isinstance(entry_type, str) or entry_type not in {"cr:FileObject", "cr:FileSet"}:
            findings.append(
                ValidationFinding(
                    "invalid_distribution_type",
                    f"{prefix}.@type",
                    "Distribution entry @type must be cr:FileObject or cr:FileSet.",
                )
            )
            continue

        for ctx_term in ("containedIn", "includes"):
            if ctx_term in entry:
                _require_context_binding(context, ctx_term, reported_context_terms, findings)

        entry_id = entry.get("@id")
        if not _is_nonempty_str(entry_id):
            findings.append(
                ValidationFinding(
                    "missing_required_key",
                    f"{prefix}.@id",
                    "Distribution entry requires a non-empty @id.",
                )
            )
        elif entry_id in dist_types:
            findings.append(
                ValidationFinding(
                    "duplicate_distribution_id",
                    f"{prefix}.@id",
                    f"Duplicate distribution @id: {entry_id}.",
                )
            )
        else:
            dist_types[entry_id] = entry_type

        if not _is_nonempty_str(entry.get("name")):
            findings.append(
                ValidationFinding(
                    "missing_required_key",
                    f"{prefix}.name",
                    "Distribution entry requires a non-empty name.",
                )
            )

        encoding = entry.get("encodingFormat")
        if not _is_nonempty_str(encoding) or MIME_TYPE_RE.fullmatch(encoding.strip()) is None:
            findings.append(
                ValidationFinding(
                    "invalid_encoding_format",
                    f"{prefix}.encodingFormat",
                    "Distribution entry requires a valid MIME encodingFormat.",
                )
            )

        if entry_type == "cr:FileObject":
            digest = entry.get("sha256")
            if not _is_nonempty_str(digest) or SHA256_RE.fullmatch(digest.strip()) is None:
                findings.append(
                    ValidationFinding(
                        "invalid_sha256",
                        f"{prefix}.sha256",
                        "cr:FileObject requires a 64-character lowercase hex sha256 digest.",
                    )
                )
            if _parse_positive_content_size(entry.get("contentSize")) is None:
                findings.append(
                    ValidationFinding(
                        "invalid_content_size",
                        f"{prefix}.contentSize",
                        "cr:FileObject requires a positive integer contentSize.",
                    )
                )
        else:
            if not _is_nonempty_str(entry.get("includes")):
                findings.append(
                    ValidationFinding(
                        "missing_required_key",
                        f"{prefix}.includes",
                        "cr:FileSet requires a non-empty includes glob pattern.",
                    )
                )
            contained = _extract_ref_id(entry.get("containedIn"))
            if contained is None:
                findings.append(
                    ValidationFinding(
                        "missing_required_key",
                        f"{prefix}.containedIn",
                        "cr:FileSet requires a containedIn reference to a distribution object.",
                    )
                )
            else:
                pending_contained_in.append((prefix, str(entry_id or ""), contained))
            if "sha256" in entry:
                file_set_digest = entry.get("sha256")
                if (
                    not _is_nonempty_str(file_set_digest)
                    or SHA256_RE.fullmatch(file_set_digest.strip()) is None
                ):
                    findings.append(
                        ValidationFinding(
                            "invalid_sha256",
                            f"{prefix}.sha256",
                            "cr:FileSet sha256 must be 64 lowercase hex characters when provided.",
                        )
                    )
            if (
                "contentSize" in entry
                and _parse_positive_content_size(entry.get("contentSize")) is None
            ):
                findings.append(
                    ValidationFinding(
                        "invalid_content_size",
                        f"{prefix}.contentSize",
                        "cr:FileSet contentSize must be positive when provided.",
                    )
                )

        if entry_type == "cr:FileObject" and "containedIn" in entry:
            file_object_contained = _extract_ref_id(entry.get("containedIn"))
            if file_object_contained is None:
                findings.append(
                    ValidationFinding(
                        "broken_distribution_ref",
                        f"{prefix}.containedIn",
                        "containedIn must be a non-empty string or @id reference.",
                    )
                )
            else:
                pending_contained_in.append((prefix, str(entry_id or ""), file_object_contained))

    for prefix, self_id, target_id in pending_contained_in:
        if target_id not in dist_types or target_id == self_id:
            findings.append(
                ValidationFinding(
                    "broken_distribution_ref",
                    f"{prefix}.containedIn",
                    f"containedIn target {target_id!r} does not reference another distribution object.",
                )
            )

    return dist_types, len(entries)


def _validate_field_source(
    source_raw: object,
    prefix: str,
    dist_types: Mapping[str, str],
    context: Mapping[str, Any] | None,
    reported_context_terms: set[str],
    findings: list[ValidationFinding],
) -> bool:
    source_ctx_ok = _require_context_binding(context, "source", reported_context_terms, findings)
    if _is_str_dict(source_raw):
        sources: list[object] = [source_raw]
    elif isinstance(source_raw, list) and source_raw:
        sources = cast(list[object], source_raw)
    else:
        findings.append(
            ValidationFinding(
                "broken_recordset_source_ref",
                f"{prefix}.source",
                "Field source must be an object or non-empty list of source objects.",
            )
        )
        return False

    valid_any = False
    for s_idx, src in enumerate(sources):
        src_path = f"{prefix}.source" if len(sources) == 1 else f"{prefix}.source[{s_idx}]"
        if not _is_str_dict(src):
            findings.append(
                ValidationFinding(
                    "broken_recordset_source_ref",
                    src_path,
                    "Field source entry must be a JSON object.",
                )
            )
            continue
        entry_ctx_ok = source_ctx_ok
        for ctx_term in ("fileObject", "fileSet", "extract"):
            if ctx_term in src and not _require_context_binding(
                context, ctx_term, reported_context_terms, findings
            ):
                entry_ctx_ok = False
        file_object_ref = _extract_ref_id(src.get("fileObject"))
        file_set_ref = _extract_ref_id(src.get("fileSet"))
        if (file_object_ref is None and file_set_ref is None) or (
            file_object_ref is not None and file_set_ref is not None
        ):
            findings.append(
                ValidationFinding(
                    "broken_recordset_source_ref",
                    src_path,
                    "Field source must reference exactly one fileObject or fileSet @id.",
                )
            )
            continue
        if file_object_ref is not None:
            if dist_types.get(file_object_ref) != "cr:FileObject":
                findings.append(
                    ValidationFinding(
                        "broken_recordset_source_ref",
                        f"{src_path}.fileObject",
                        f"Field source fileObject {file_object_ref!r} not found in distribution.",
                    )
                )
                continue
        elif dist_types.get(str(file_set_ref)) != "cr:FileSet":
            findings.append(
                ValidationFinding(
                    "broken_recordset_source_ref",
                    f"{src_path}.fileSet",
                    f"Field source fileSet {file_set_ref!r} not found in distribution.",
                )
            )
            continue

        if "extract" in src:
            extract = src.get("extract")
            if not _is_str_dict(extract) or not extract:
                findings.append(
                    ValidationFinding(
                        "invalid_source_extract",
                        f"{src_path}.extract",
                        "Field source extract must be a non-empty object when present.",
                    )
                )
                continue
        if entry_ctx_ok:
            valid_any = True
    return valid_any


def _validate_inline_data(
    data_raw: object,
    declared_field_ids: set[str],
    rs_prefix: str,
    findings: list[ValidationFinding],
) -> int:
    if not isinstance(data_raw, list) or not data_raw:
        findings.append(
            ValidationFinding(
                "invalid_inline_data",
                f"{rs_prefix}.data",
                "Inline RecordSet data must be a non-empty list of row objects.",
            )
        )
        return 0

    rows = cast(list[object], data_raw)
    for row_idx, row in enumerate(rows):
        row_path = f"{rs_prefix}.data[{row_idx}]"
        if not _is_str_dict(row):
            findings.append(
                ValidationFinding(
                    "invalid_inline_data",
                    row_path,
                    "Inline RecordSet row must be a JSON object.",
                )
            )
            continue
        row_keys = set(row.keys())
        if row_keys != declared_field_ids:
            findings.append(
                ValidationFinding(
                    "inline_row_schema_mismatch",
                    row_path,
                    "Inline row keys do not match declared cr:Field @id set.",
                )
            )
        if "releases/rights" in row:
            rights_cell = row.get("releases/rights")
            if not _is_nonempty_str(rights_cell):
                findings.append(
                    ValidationFinding(
                        "missing_rights_boundary",
                        f"{row_path}.releases/rights",
                        "Inline release row releases/rights must be a non-empty string.",
                    )
                )
            elif _has_conflated_rights(rights_cell):
                findings.append(
                    ValidationFinding(
                        "conflated_redistribution_rights",
                        f"{row_path}.releases/rights",
                        "Inline release row conflates dataset redistribution rights.",
                    )
                )
        if "releases/scientific_admission" in row:
            admission_cell = row.get("releases/scientific_admission")
            if (
                not _is_nonempty_str(admission_cell)
                or "not established" not in admission_cell.lower()
            ):
                findings.append(
                    ValidationFinding(
                        "real_cohort_admission_forbidden",
                        f"{row_path}.releases/scientific_admission",
                        "Inline release row must preserve non-established scientific admission.",
                    )
                )
    return len(rows)


def _validate_recordsets(
    doc: Mapping[str, Any],
    dist_types: Mapping[str, str],
    context: Mapping[str, Any] | None,
    reported_context_terms: set[str],
    findings: list[ValidationFinding],
) -> tuple[int, int, int]:
    rs_raw = doc.get("recordSet")
    if not isinstance(rs_raw, list) or not rs_raw:
        findings.append(
            ValidationFinding(
                "missing_required_key",
                "recordSet",
                "Croissant dataset requires a non-empty recordSet array.",
            )
        )
        return 0, 0, 0

    recordsets = cast(list[object], rs_raw)
    seen_rs_ids: set[str] = set()
    all_field_ids: set[str] = set()
    pending_field_refs: list[tuple[str, str]] = []
    total_fields = 0
    total_inline_rows = 0

    for rs_idx, rs in enumerate(recordsets):
        rs_prefix = f"recordSet[{rs_idx}]"
        if not _is_str_dict(rs):
            findings.append(
                ValidationFinding(
                    "invalid_recordset",
                    rs_prefix,
                    "Each recordSet entry must be a JSON object.",
                )
            )
            continue

        if rs.get("@type") != "cr:RecordSet":
            findings.append(
                ValidationFinding(
                    "invalid_recordset_type",
                    f"{rs_prefix}.@type",
                    "RecordSet @type must be cr:RecordSet.",
                )
            )

        rs_id = rs.get("@id")
        if not _is_nonempty_str(rs_id):
            findings.append(
                ValidationFinding(
                    "missing_required_key",
                    f"{rs_prefix}.@id",
                    "RecordSet requires a non-empty @id.",
                )
            )
        elif rs_id in seen_rs_ids:
            findings.append(
                ValidationFinding(
                    "duplicate_recordset_id",
                    f"{rs_prefix}.@id",
                    f"Duplicate RecordSet @id: {rs_id}.",
                )
            )
        else:
            seen_rs_ids.add(rs_id)

        if not _is_nonempty_str(rs.get("name")):
            findings.append(
                ValidationFinding(
                    "missing_required_key",
                    f"{rs_prefix}.name",
                    "RecordSet requires a non-empty name.",
                )
            )

        fields_raw = rs.get("field")
        if not isinstance(fields_raw, list) or not fields_raw:
            findings.append(
                ValidationFinding(
                    "missing_required_key",
                    f"{rs_prefix}.field",
                    "RecordSet requires a non-empty field array.",
                )
            )
            continue

        fields = cast(list[object], fields_raw)
        rs_field_ids: set[str] = set()
        has_valid_source = False

        for f_idx, field in enumerate(fields):
            f_prefix = f"{rs_prefix}.field[{f_idx}]"
            total_fields += 1
            if not _is_str_dict(field):
                findings.append(
                    ValidationFinding(
                        "invalid_field",
                        f_prefix,
                        "Each cr:Field entry must be a JSON object.",
                    )
                )
                continue

            if field.get("@type") != "cr:Field":
                findings.append(
                    ValidationFinding(
                        "invalid_field_type",
                        f"{f_prefix}.@type",
                        "Field @type must be cr:Field.",
                    )
                )

            field_id = field.get("@id")
            if not _is_nonempty_str(field_id):
                findings.append(
                    ValidationFinding(
                        "missing_required_key",
                        f"{f_prefix}.@id",
                        "cr:Field requires a non-empty @id.",
                    )
                )
            elif field_id in all_field_ids:
                findings.append(
                    ValidationFinding(
                        "duplicate_field_id",
                        f"{f_prefix}.@id",
                        f"Duplicate cr:Field @id: {field_id}.",
                    )
                )
            else:
                all_field_ids.add(field_id)
                rs_field_ids.add(field_id)

            if not _is_nonempty_str(field.get("name")):
                findings.append(
                    ValidationFinding(
                        "missing_required_key",
                        f"{f_prefix}.name",
                        "cr:Field requires a non-empty name.",
                    )
                )

            dt_raw = field.get("dataType")
            if _is_nonempty_str(dt_raw):
                dt_values: list[str] = [dt_raw.strip()]
            elif isinstance(dt_raw, list) and dt_raw:
                dt_items = cast(list[object], dt_raw)
                dt_values = [item.strip() for item in dt_items if _is_nonempty_str(item)]
                if len(dt_values) != len(dt_items):
                    dt_values = []
            else:
                dt_values = []

            if not dt_values or any(dt not in VALID_DATA_TYPES for dt in dt_values):
                findings.append(
                    ValidationFinding(
                        "invalid_field_data_type",
                        f"{f_prefix}.dataType",
                        "cr:Field dataType must be a recognized Croissant or Schema.org type.",
                    )
                )

            if "source" in field:
                if _validate_field_source(
                    field.get("source"),
                    f_prefix,
                    dist_types,
                    context,
                    reported_context_terms,
                    findings,
                ):
                    has_valid_source = True

            if "references" in field:
                _require_context_binding(context, "references", reported_context_terms, findings)
                ref_raw = field.get("references")
                target_field: str | None = None
                if _is_str_dict(ref_raw):
                    if "field" in ref_raw:
                        target_field = _extract_ref_id(ref_raw.get("field"))
                    else:
                        target_field = _extract_ref_id(ref_raw)
                if target_field is None:
                    findings.append(
                        ValidationFinding(
                            "broken_field_reference",
                            f"{f_prefix}.references",
                            "Field references must specify a valid target field @id.",
                        )
                    )
                else:
                    pending_field_refs.append((f"{f_prefix}.references", target_field))

        has_inline = "data" in rs
        if has_inline:
            total_inline_rows += _validate_inline_data(
                rs.get("data"), rs_field_ids, rs_prefix, findings
            )
        if not has_inline and not has_valid_source:
            findings.append(
                ValidationFinding(
                    "recordset_missing_data_or_source",
                    rs_prefix,
                    "RecordSet must declare inline data or at least one valid field source ref.",
                )
            )

    for ref_path, target_field_id in pending_field_refs:
        if target_field_id not in all_field_ids:
            findings.append(
                ValidationFinding(
                    "broken_field_reference",
                    ref_path,
                    f"Referenced field @id {target_field_id!r} does not exist.",
                )
            )

    return len(recordsets), total_fields, total_inline_rows


def _validate_biocroissant(
    doc: Mapping[str, Any],
    findings: list[ValidationFinding],
) -> tuple[bool | None, bool | None]:
    if "bioCroissant" in doc:
        bio_raw = doc.get("bioCroissant")
        if not _is_str_dict(bio_raw):
            findings.append(
                ValidationFinding(
                    "invalid_biocroissant_block",
                    "bioCroissant",
                    "bioCroissant metadata block must be a JSON object.",
                )
            )
            return None, None
        bio: Mapping[str, Any] = bio_raw
        prefix = "bioCroissant."
    else:
        bio = doc
        prefix = ""

    organism = bio.get("organism")
    if not _is_str_dict(organism):
        findings.append(
            ValidationFinding(
                "missing_biocroissant_organism",
                f"{prefix}organism",
                "BioCroissant requires an organism object with scientificName and ncbiTaxonId.",
            )
        )
    else:
        if not _is_nonempty_str(organism.get("scientificName")):
            findings.append(
                ValidationFinding(
                    "missing_biocroissant_organism",
                    f"{prefix}organism.scientificName",
                    "BioCroissant organism.scientificName must be a non-empty string.",
                )
            )
        taxon_id = organism.get("ncbiTaxonId")
        if not _is_nonempty_str(taxon_id) or NCBI_TAXON_RE.fullmatch(taxon_id.strip()) is None:
            findings.append(
                ValidationFinding(
                    "invalid_ncbi_taxon_id",
                    f"{prefix}organism.ncbiTaxonId",
                    "BioCroissant organism.ncbiTaxonId must match NCBITaxon:<positive-int>.",
                )
            )

    assay = bio.get("assayType")
    if _is_nonempty_str(assay):
        pass
    elif _is_str_dict(assay):
        if not _is_nonempty_str(assay.get("label")):
            findings.append(
                ValidationFinding(
                    "missing_biocroissant_assay_type",
                    f"{prefix}assayType.label",
                    "BioCroissant assayType.label must be a non-empty string.",
                )
            )
        ont_id = assay.get("ontologyId")
        if not _is_nonempty_str(ont_id) or ONTOLOGY_ID_RE.fullmatch(ont_id.strip()) is None:
            findings.append(
                ValidationFinding(
                    "invalid_assay_ontology_id",
                    f"{prefix}assayType.ontologyId",
                    "BioCroissant assayType.ontologyId must be a CURIE like OBI:0000070.",
                )
            )
    else:
        findings.append(
            ValidationFinding(
                "missing_biocroissant_assay_type",
                f"{prefix}assayType",
                "BioCroissant requires a non-empty assayType string or ontology object.",
            )
        )

    if not _is_nonempty_str(bio.get("protocolReference")):
        findings.append(
            ValidationFinding(
                "missing_biocroissant_protocol_reference",
                f"{prefix}protocolReference",
                "BioCroissant requires a non-empty protocolReference.",
            )
        )

    rights = bio.get("rightsBoundary")
    if not _is_str_dict(rights):
        findings.append(
            ValidationFinding(
                "missing_rights_boundary",
                f"{prefix}rightsBoundary",
                "BioCroissant requires a rightsBoundary separating code and dataset rights.",
            )
        )
    else:
        if not _is_nonempty_str(rights.get("codeLicense")):
            findings.append(
                ValidationFinding(
                    "missing_rights_boundary",
                    f"{prefix}rightsBoundary.codeLicense",
                    "rightsBoundary.codeLicense must be a non-empty string.",
                )
            )
        dataset_rights = rights.get("datasetRedistributionRights")
        if not _is_nonempty_str(dataset_rights):
            findings.append(
                ValidationFinding(
                    "missing_rights_boundary",
                    f"{prefix}rightsBoundary.datasetRedistributionRights",
                    "rightsBoundary.datasetRedistributionRights must be a non-empty string.",
                )
            )
        elif _has_conflated_rights(dataset_rights):
            findings.append(
                ValidationFinding(
                    "conflated_redistribution_rights",
                    f"{prefix}rightsBoundary.datasetRedistributionRights",
                    "Dataset redistribution rights must not conflate Apache-2.0 code license.",
                )
            )
        separated = rights.get("codeAndDataRightsSeparated")
        if separated is not True:
            findings.append(
                ValidationFinding(
                    "conflated_redistribution_rights",
                    f"{prefix}rightsBoundary.codeAndDataRightsSeparated",
                    "rightsBoundary.codeAndDataRightsSeparated must be boolean true.",
                )
            )

    admits_raw = bio.get("admits_real_cohorts")
    admits_val: bool | None = admits_raw if isinstance(admits_raw, bool) else None
    if admits_val is None:
        findings.append(
            ValidationFinding(
                "missing_boundary_flag",
                f"{prefix}admits_real_cohorts",
                "BioCroissant requires explicit boolean admits_real_cohorts == false.",
            )
        )
    elif admits_val is True:
        findings.append(
            ValidationFinding(
                "real_cohort_admission_forbidden",
                f"{prefix}admits_real_cohorts",
                "Offline BioCroissant metadata validation must set admits_real_cohorts == false.",
            )
        )

    promotes_raw = bio.get("promotes_a08")
    promotes_val: bool | None = promotes_raw if isinstance(promotes_raw, bool) else None
    if promotes_val is None:
        findings.append(
            ValidationFinding(
                "missing_boundary_flag",
                f"{prefix}promotes_a08",
                "BioCroissant requires explicit boolean promotes_a08 == false.",
            )
        )
    elif promotes_val is True:
        findings.append(
            ValidationFinding(
                "a08_promotion_forbidden",
                f"{prefix}promotes_a08",
                "Offline BioCroissant metadata validation must set promotes_a08 == false.",
            )
        )

    return admits_val, promotes_val


def validate_croissant_document(
    document: object,
    *,
    require_version: bool = True,
    require_biocroissant: bool = True,
) -> ValidationReport:
    """Validate a Croissant 1.0/1.1 + BioCroissant JSON-LD payload fail-closed."""
    mode = "strict-biocroissant" if require_biocroissant else "croissant-core"
    findings: list[ValidationFinding] = []
    if not _is_str_dict(document):
        findings.append(
            ValidationFinding(
                "invalid_root_document",
                "$",
                "Croissant document root must be a JSON object.",
            )
        )
        return ValidationReport(
            valid=False,
            mode=mode,
            conforms_to=(),
            distribution_count=0,
            recordset_count=0,
            field_count=0,
            inline_row_count=0,
            biocroissant_checked=require_biocroissant,
            admits_real_cohorts=None,
            promotes_a08=None,
            findings=tuple(findings),
        )

    context_raw = document.get("@context")
    context_map: Mapping[str, Any] | None = context_raw if _is_str_dict(context_raw) else None
    reported_context_terms: set[str] = set()

    conforms_to = _validate_context_and_header(document, findings, require_version=require_version)
    dist_types, dist_count = _validate_distribution(
        document, context_map, reported_context_terms, findings
    )
    rs_count, field_count, inline_rows = _validate_recordsets(
        document, dist_types, context_map, reported_context_terms, findings
    )

    admits_val: bool | None = None
    promotes_val: bool | None = None
    if require_biocroissant:
        admits_val, promotes_val = _validate_biocroissant(document, findings)

    return ValidationReport(
        valid=len(findings) == 0,
        mode=mode,
        conforms_to=tuple(conforms_to),
        distribution_count=dist_count,
        recordset_count=rs_count,
        field_count=field_count,
        inline_row_count=inline_rows,
        biocroissant_checked=require_biocroissant,
        admits_real_cohorts=admits_val,
        promotes_a08=promotes_val,
        findings=tuple(findings),
    )


def project_repo_croissant_to_biocroissant(
    repo_croissant: Mapping[str, Any],
    *,
    croissant_sha256: str,
    inventory_sha256: str,
    croissant_size_bytes: int,
    inventory_size_bytes: int,
) -> dict[str, Any]:
    """Build a read-only BioCroissant rights-boundary projection from repo Croissant metadata."""
    projected: dict[str, Any] = copy.deepcopy(dict(repo_croissant))
    projected["version"] = "0.0.0-offline-biocroissant-projection"
    projected["conformsTo"] = [
        "http://mlcommons.org/croissant/1.0",
        "http://mlcommons.org/croissant/1.1",
    ]
    projected["distribution"] = [
        {
            "@type": "cr:FileObject",
            "@id": "assurance-croissant-json",
            "name": "croissant.json",
            "encodingFormat": "application/ld+json",
            "sha256": croissant_sha256,
            "contentSize": croissant_size_bytes,
        },
        {
            "@type": "cr:FileObject",
            "@id": "release-inventory-json",
            "name": "release-inventory.json",
            "encodingFormat": "application/json",
            "sha256": inventory_sha256,
            "contentSize": inventory_size_bytes,
        },
        {
            "@type": "cr:FileSet",
            "@id": "release-metadata-fileset",
            "name": "assurance-metadata-json-files",
            "containedIn": {"@id": "release-inventory-json"},
            "encodingFormat": "application/json",
            "includes": "*.json",
        },
    ]

    record_sets = cast(list[dict[str, Any]], projected.get("recordSet", []))
    record_sets.append(
        {
            "@type": "cr:RecordSet",
            "@id": "biocroissant_rights_projection",
            "name": "biocroissant_rights_projection",
            "description": "Read-only rights-boundary projection linked to inventory FileObject.",
            "field": [
                {
                    "@type": "cr:Field",
                    "@id": "biocroissant_rights_projection/release_id",
                    "name": "release_id",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "release-inventory-json"},
                        "extract": {"jsonPath": "$.releases[*].release_id"},
                    },
                    "references": {"field": {"@id": "releases/release_id"}},
                },
                {
                    "@type": "cr:Field",
                    "@id": "biocroissant_rights_projection/rights",
                    "name": "rights",
                    "dataType": "sc:Text",
                    "source": {
                        "fileObject": {"@id": "release-inventory-json"},
                        "extract": {"jsonPath": "$.releases[*].rights"},
                    },
                },
            ],
        }
    )
    projected["recordSet"] = record_sets
    projected["bioCroissant"] = {
        "organism": {
            "scientificName": "Homo sapiens",
            "ncbiTaxonId": "NCBITaxon:9606",
        },
        "assayType": {
            "label": "Multi-omic release metadata inventory projection",
            "ontologyId": "OBI:0000070",
        },
        "protocolReference": "research/releases/2026-12-11-assurance-metadata/NOTICE.md",
        "rightsBoundary": {
            "codeLicense": "Apache-2.0",
            "datasetRedistributionRights": (
                "source-specific; consult each manifest and retained notice; "
                "Apache-2.0 code license does not grant dataset redistribution"
            ),
            "codeAndDataRightsSeparated": True,
        },
        "admits_real_cohorts": False,
        "promotes_a08": False,
    }
    return projected


def build_synthetic_biocroissant_fixture() -> dict[str, Any]:
    """Construct a self-contained synthetic Croissant 1.0 + BioCroissant metadata fixture."""
    bundle_digest = sha256_bytes(b"synthetic-biocroissant-venomics-fixture-v1")
    table_digest = sha256_bytes(b"synthetic-biocroissant-assay-table-v1")
    return {
        "@context": {
            "@language": "en",
            "@vocab": "https://schema.org/",
            "cr": "http://mlcommons.org/croissant/",
            "sc": "https://schema.org/",
            "dct": "http://purl.org/dc/terms/",
            "conformsTo": "dct:conformsTo",
            "recordSet": "cr:recordSet",
            "field": "cr:field",
            "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
            "fileObject": "cr:fileObject",
            "fileSet": "cr:fileSet",
            "source": "cr:source",
            "extract": "cr:extract",
            "references": "cr:references",
            "containedIn": "cr:containedIn",
            "includes": "cr:includes",
        },
        "@type": "sc:Dataset",
        "name": "Synthetic BioCroissant Venomics Metadata Fixture",
        "description": (
            "Offline synthetic Croissant 1.0 + BioCroissant qualification fixture; "
            "contains no patient records or admitted empirical cohorts."
        ),
        "version": "1.0.0-synthetic-fixture",
        "license": "https://github.com/edithatogo/rare-venomics/blob/main/LICENSES.md",
        "conformsTo": "http://mlcommons.org/croissant/1.0",
        "distribution": [
            {
                "@type": "cr:FileObject",
                "@id": "synthetic-bundle-archive",
                "name": "synthetic_bundle.tar",
                "encodingFormat": "application/x-tar",
                "sha256": bundle_digest,
                "contentSize": 4096,
            },
            {
                "@type": "cr:FileObject",
                "@id": "synthetic-assay-tsv",
                "name": "synthetic_assays.tsv",
                "encodingFormat": "text/tab-separated-values",
                "sha256": table_digest,
                "contentSize": "2048 B",
                "containedIn": {"@id": "synthetic-bundle-archive"},
            },
            {
                "@type": "cr:FileSet",
                "@id": "synthetic-spectra-files",
                "name": "synthetic_spectra",
                "containedIn": {"@id": "synthetic-bundle-archive"},
                "encodingFormat": "application/octet-stream",
                "includes": "spectra/*.mzml",
            },
        ],
        "recordSet": [
            {
                "@type": "cr:RecordSet",
                "@id": "assays",
                "name": "assays",
                "field": [
                    {
                        "@type": "cr:Field",
                        "@id": "assays/sample_id",
                        "name": "sample_id",
                        "dataType": "sc:Text",
                        "source": {
                            "fileObject": {"@id": "synthetic-assay-tsv"},
                            "extract": {"column": "sample_id"},
                        },
                    },
                    {
                        "@type": "cr:Field",
                        "@id": "assays/spectrum_path",
                        "name": "spectrum_path",
                        "dataType": "sc:Text",
                        "source": {
                            "fileSet": {"@id": "synthetic-spectra-files"},
                            "extract": {"fileProperty": "fullpath"},
                        },
                    },
                ],
            }
        ],
        "bioCroissant": {
            "organism": {
                "scientificName": "Carukia barnesi",
                "ncbiTaxonId": "NCBITaxon:640042",
            },
            "assayType": "Synthetic venom proteomics metadata fixture",
            "protocolReference": "research/qualification/a08-biocroissant-2026-12-15/README.md",
            "rightsBoundary": {
                "codeLicense": "Apache-2.0",
                "datasetRedistributionRights": (
                    "synthetic fixture only; source-specific rights apply to external cohorts"
                ),
                "codeAndDataRightsSeparated": True,
            },
            "admits_real_cohorts": False,
            "promotes_a08": False,
        },
    }


def run_negative_control_suite(valid_fixture: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Inject deterministic faults and verify every control fails closed."""
    cases: list[tuple[str, str, dict[str, Any]]] = []

    missing_license = copy.deepcopy(dict(valid_fixture))
    del missing_license["license"]
    cases.append(("missing_required_license", "missing_required_key", missing_license))

    bad_sha = copy.deepcopy(dict(valid_fixture))
    bad_sha["distribution"][0]["sha256"] = "not-a-valid-sha256"
    cases.append(("invalid_fileobject_sha256", "invalid_sha256", bad_sha))

    zero_size = copy.deepcopy(dict(valid_fixture))
    zero_size["distribution"][0]["contentSize"] = 0
    cases.append(("non_positive_content_size", "invalid_content_size", zero_size))

    conflated_license = copy.deepcopy(dict(valid_fixture))
    conflated_license["license"] = "https://spdx.org/licenses/Apache-2.0"
    cases.append(
        ("conflated_top_level_license", "conflated_redistribution_rights", conflated_license)
    )

    conflated_rights = copy.deepcopy(dict(valid_fixture))
    conflated_rights["bioCroissant"]["rightsBoundary"]["codeAndDataRightsSeparated"] = False
    cases.append(
        ("conflated_rights_boundary_flag", "conflated_redistribution_rights", conflated_rights)
    )

    broken_source = copy.deepcopy(dict(valid_fixture))
    broken_source["recordSet"][0]["field"][0]["source"]["fileObject"]["@id"] = "nonexistent-file"
    cases.append(("broken_recordset_source_ref", "broken_recordset_source_ref", broken_source))

    missing_taxon = copy.deepcopy(dict(valid_fixture))
    missing_taxon["bioCroissant"]["organism"]["ncbiTaxonId"] = "9606"
    cases.append(("invalid_ncbi_taxon_id", "invalid_ncbi_taxon_id", missing_taxon))

    admits_true = copy.deepcopy(dict(valid_fixture))
    admits_true["bioCroissant"]["admits_real_cohorts"] = True
    cases.append(
        ("forbidden_real_cohort_admission", "real_cohort_admission_forbidden", admits_true)
    )

    promotes_true = copy.deepcopy(dict(valid_fixture))
    promotes_true["bioCroissant"]["promotes_a08"] = True
    cases.append(("forbidden_a08_promotion", "a08_promotion_forbidden", promotes_true))

    results: list[dict[str, Any]] = []
    for case_name, expected_code, mutated in cases:
        report = validate_croissant_document(
            mutated, require_version=True, require_biocroissant=True
        )
        observed_codes = sorted({item.code for item in report.findings})
        results.append(
            {
                "case": case_name,
                "expected_code": expected_code,
                "rejected": not report.valid,
                "expected_code_observed": expected_code in observed_codes,
                "observed_codes": observed_codes,
            }
        )
    return results


def _load_json_file(path: Path) -> object:
    return cast(object, json.loads(path.read_text(encoding="utf-8")))


def run_qualification(
    repo_root: Path,
    *,
    source_sha: str = DEFAULT_SOURCE_SHA,
) -> dict[str, Any]:
    """Execute read-only offline Croissant + BioCroissant qualification against repo artifacts."""
    if COMMIT_SHA_RE.fullmatch(source_sha) is None:
        raise ValueError(f"source_sha must be a 40-character lowercase hex SHA, got {source_sha!r}")

    croissant_path = repo_root / REPO_CROISSANT_REL
    inventory_path = repo_root / REPO_INVENTORY_REL
    metadata_script_path = repo_root / ASSURANCE_METADATA_REL
    for required_path in (croissant_path, inventory_path, metadata_script_path):
        if not required_path.is_file():
            raise FileNotFoundError(f"Required input artifact missing: {required_path}")

    croissant_bytes = croissant_path.read_bytes()
    inventory_bytes = inventory_path.read_bytes()
    metadata_script_bytes = metadata_script_path.read_bytes()

    croissant_sha = sha256_bytes(croissant_bytes)
    inventory_sha = sha256_bytes(inventory_bytes)
    metadata_script_sha = sha256_bytes(metadata_script_bytes)

    repo_croissant_raw = _load_json_file(croissant_path)
    repo_core_report = validate_croissant_document(
        repo_croissant_raw, require_version=False, require_biocroissant=False
    )
    repo_strict_report = validate_croissant_document(
        repo_croissant_raw, require_version=True, require_biocroissant=True
    )

    if not _is_str_dict(repo_croissant_raw):
        raise ValueError("Repository croissant.json must be a JSON object")

    projected_doc = project_repo_croissant_to_biocroissant(
        repo_croissant_raw,
        croissant_sha256=croissant_sha,
        inventory_sha256=inventory_sha,
        croissant_size_bytes=len(croissant_bytes),
        inventory_size_bytes=len(inventory_bytes),
    )
    projected_report = validate_croissant_document(
        projected_doc, require_version=True, require_biocroissant=True
    )

    synthetic_fixture = build_synthetic_biocroissant_fixture()
    synthetic_report = validate_croissant_document(
        synthetic_fixture, require_version=True, require_biocroissant=True
    )
    negative_controls = run_negative_control_suite(synthetic_fixture)

    all_negatives_passed = all(
        bool(item["rejected"]) and bool(item["expected_code_observed"])
        for item in negative_controls
    )
    overall_passed = (
        repo_core_report.valid
        and not repo_strict_report.valid
        and projected_report.valid
        and synthetic_report.valid
        and all_negatives_passed
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "validator": VALIDATOR_NAME,
        "recorded_date": RECORDED_DATE,
        "source_sha": source_sha,
        "offline_only": True,
        "network_transport_used": False,
        "promotes_a08": False,
        "admits_real_cohorts": False,
        "overall_passed": overall_passed,
        "inputs": {
            REPO_CROISSANT_REL: {
                "sha256": croissant_sha,
                "size_bytes": len(croissant_bytes),
            },
            REPO_INVENTORY_REL: {
                "sha256": inventory_sha,
                "size_bytes": len(inventory_bytes),
            },
            ASSURANCE_METADATA_REL: {
                "sha256": metadata_script_sha,
                "size_bytes": len(metadata_script_bytes),
            },
        },
        "repo_croissant_core_audit": repo_core_report.to_dict(),
        "repo_croissant_strict_gap_audit": {
            "expected_fail_closed": True,
            "observed_fail_closed": not repo_strict_report.valid,
            "report": repo_strict_report.to_dict(),
        },
        "repo_biocroissant_projection_audit": {
            "projection_sha256": sha256_bytes(canonical_json_bytes(projected_doc)),
            "report": projected_report.to_dict(),
        },
        "synthetic_biocroissant_fixture_audit": {
            "fixture_sha256": sha256_bytes(canonical_json_bytes(synthetic_fixture)),
            "report": synthetic_report.to_dict(),
        },
        "negative_controls": negative_controls,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline MLCommons Croissant 1.0 + BioCroissant metadata validator."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory for qualification mode.",
    )
    parser.add_argument(
        "--source-sha",
        default=DEFAULT_SOURCE_SHA,
        help="40-character Git source commit SHA bound into the receipt.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Optional single Croissant/BioCroissant JSON-LD file to validate.",
    )
    parser.add_argument(
        "--mode",
        choices=("strict", "croissant-core"),
        default="strict",
        help="Validation mode for --input (default: strict).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write deterministic JSON receipt (refuses overwrite without --force).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting an existing --output path.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.output is not None and args.output.exists() and not args.force:
        print(f"Refusing to overwrite existing output: {args.output}", file=sys.stderr)
        return 1

    if args.input is not None:
        if COMMIT_SHA_RE.fullmatch(args.source_sha) is None:
            print(
                f"source_sha must be a 40-character lowercase hex SHA, got {args.source_sha!r}",
                file=sys.stderr,
            )
            return 1
        raw_bytes = args.input.read_bytes()
        document = cast(object, json.loads(raw_bytes.decode("utf-8")))
        require_bio = args.mode == "strict"
        report = validate_croissant_document(
            document, require_version=require_bio, require_biocroissant=require_bio
        )
        payload: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "work_package": WORK_PACKAGE_ID,
            "milestone": MILESTONE_ID,
            "validator": VALIDATOR_NAME,
            "recorded_date": RECORDED_DATE,
            "source_sha": args.source_sha,
            "offline_only": True,
            "network_transport_used": False,
            "promotes_a08": False,
            "admits_real_cohorts": False,
            "input_path": str(args.input),
            "input_sha256": sha256_bytes(raw_bytes),
            "overall_passed": report.valid,
            "report": report.to_dict(),
        }
    else:
        payload = run_qualification(args.repo_root, source_sha=args.source_sha)

    rendered = json.dumps(payload, indent=2) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")

    return 0 if bool(payload["overall_passed"]) else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
