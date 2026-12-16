#!/usr/bin/env python3
"""Offline V01.source_metadata bibliographic, provenance, and rights-boundary auditor.

Pure Python 3.11+ standard-library implementation. Audits canonical bibliographic
identifiers (DOI, PMID, PMCID), immutable SHA-256 byte digests, provenance schema
completeness, cross-record duplicate/conflict detection, retraction/hold and rights
boundaries, and tracked V01/venomics qualification JSON artifacts.

Governance boundary: offline read-only metadata audit and synthetic controls only.
Sets promotes_v01_source_metadata=False, promotes_v01_event_source_bytes=False,
admits_event_rows=False, and admits_clinical_inference=False.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import textwrap
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

SCHEMA_VERSION = 1
WORK_PACKAGE_ID = "WP-V01-SOURCE-METADATA-AUDIT-01"
REPOSITORY_NAME = "edithatogo/rare-venomics"
BRANCH_NAME = "feat/v01-source-metadata-audit-20261215"
BASE_REVISION = "acff81187f583a468b25f25f383148b44ec2cdd0"
DEFAULT_OUTPUT_DIR = "research/qualification/v01-source-metadata-audit-2026-12-15"
DEFAULT_EXCLUDED_DIRS: tuple[str, ...] = ("v01-source-metadata-audit-2026-12-15",)
SCANNED_PREFIXES: tuple[str, ...] = ("v01", "venomics-")

DOI_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)", re.IGNORECASE)
DOI_RE = re.compile(r"^10\.\d{4,9}/[^\s\x00-\x1f\x7f]+$")
PMID_RE = re.compile(r"^[1-9][0-9]*$")
PMCID_RE = re.compile(r"^PMC[1-9][0-9]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
YEAR_RE = re.compile(r"^(?:1[89]\d{2}|20\d{2}|2100)$")

PUBLIC_RIGHTS_DISPOSITIONS = frozenset(
    {
        "public_metadata_only",
        "cc_by_3_0_au_attribution",
        "cc_by_4_0",
        "public_aggregate_with_notice",
    }
)
RESTRICTED_RIGHTS_DISPOSITIONS = frozenset(
    {
        "private_held",
        "logo_bearing_restricted",
        "unreleased_restricted",
        "rights_unresolved",
    }
)
ALLOWED_RIGHTS_DISPOSITIONS = PUBLIC_RIGHTS_DISPOSITIONS | RESTRICTED_RIGHTS_DISPOSITIONS

RETRACTION_HOLD_STATUSES = frozenset(
    {
        "retracted",
        "withdrawn",
        "corrected",
        "expression_of_concern",
    }
)
ALLOWED_RETRACTION_STATUSES = frozenset({"none"}) | RETRACTION_HOLD_STATUSES

NON_PROMOTION_KEYS: tuple[str, ...] = (
    "promotes_v01_source_metadata",
    "promotes_v01_event_source_bytes",
    "admits_event_rows",
    "admits_clinical_inference",
)

FORBIDDEN_TRUE_REPO_FLAGS = frozenset(
    {
        "clinical_inference_admitted",
        "promotes_v01",
        "promotes_v01_milestones",
        "promotes_v01_source_metadata",
        "promotes_v01_event_source_bytes",
        "promotes_v02",
        "admits_event_rows",
        "admits_clinical_inference",
        "admits_clinical_deployment",
        "admits_real_cohorts",
        "public_release_approved",
        "public_release_admitted",
        "original_logo_bearing_workbook_published",
    }
)

DOI_FIELD_NAMES = frozenset({"doi", "canonical_doi", "source_doi"})
PMID_FIELD_NAMES = frozenset({"pmid", "pubmed_id", "from_pmid", "to_pmid", "canonical_pmid"})
PMCID_FIELD_NAMES = frozenset({"pmcid", "pmc_id", "canonical_pmcid"})
SHA256_FIELD_NAMES = frozenset({"sha256", "byte_digest_sha256", "content_sha256"})
SHA256_NON_DIGEST_KEYS = frozenset({"download_sha256", "lfs_sha256", "lfs_metadata_sha256"})
DISPOSITION_SHORT_CODES: dict[str, str] = {
    "qualified_v01_source_metadata": "qualified",
    "held_invalid_identifier_or_schema": "invalid_schema",
    "held_identifier_conflict": "id_conflict",
    "held_retraction_boundary_violation": "retraction",
    "held_rights_boundary_violation": "rights",
    "held_duplicate_json_key": "dup_key",
    "held_non_promotion_violation": "non_promo",
}

NON_PROMOTION_FINDING_CODES = frozenset(
    {
        "non_promotion_boundary_violation",
        "clinical_inference_boundary_violation",
    }
)
RETRACTION_FINDING_CODES = frozenset(
    {
        "retraction_public_admission_violation",
        "retraction_clinical_admission_violation",
    }
)
RIGHTS_FINDING_CODES = frozenset(
    {
        "rights_public_admission_violation",
        "rights_clinical_admission_violation",
    }
)
CONFLICT_FINDING_CODES = frozenset(
    {
        "duplicate_source_id",
        "duplicate_doi",
        "duplicate_pmid",
        "duplicate_pmcid",
        "conflicting_duplicate_doi",
        "conflicting_duplicate_pmid",
        "conflicting_duplicate_pmcid",
    }
)


@dataclass(frozen=True)
class AuditFinding:
    """Single deterministic finding emitted by the V01 source metadata auditor."""

    code: str
    record_id: str
    field: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "record_id": self.record_id,
            "field": self.field,
            "detail": self.detail,
        }


def boundary_invariants() -> dict[str, bool]:
    """Return the mandatory non-promotion and non-adjudication boundary flags."""
    return {
        "promotes_v01_source_metadata": False,
        "promotes_v01_event_source_bytes": False,
        "admits_event_rows": False,
        "admits_clinical_inference": False,
    }


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def parse_json_strict(text: str) -> Any:
    """Parse JSON text while rejecting any duplicate object keys."""
    return json.loads(text, object_pairs_hook=_reject_duplicate_keys)


def load_json_strict(path: Path) -> Any:
    """Read and parse a UTF-8 JSON file while rejecting duplicate object keys."""
    return parse_json_strict(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    """Compute the lowercase hex SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_doi(raw: object) -> str:
    """Validate and canonically normalize a DOI string.

    Strips leading/trailing whitespace and recognized URL/scheme prefixes
    (https://doi.org/, http://doi.org/, https://dx.doi.org/, http://dx.doi.org/,
    doi:), rejects internal whitespace or malformed prefixes, and case-folds.
    """
    if not isinstance(raw, str):
        raise ValueError("DOI must be a string")
    stripped = raw.strip()
    if not stripped:
        raise ValueError("DOI must not be empty")
    without_prefix = DOI_PREFIX_RE.sub("", stripped, count=1)
    if not without_prefix or any(ch.isspace() for ch in without_prefix):
        raise ValueError("DOI contains whitespace or empty body")
    if not DOI_RE.fullmatch(without_prefix):
        raise ValueError(f"malformed DOI structure: {raw!r}")
    return without_prefix.lower()


def normalize_pmid(raw: object) -> str:
    """Validate and normalize a PubMed ID (strict positive integer, no leading zeros)."""
    if isinstance(raw, bool):
        raise ValueError("PMID must not be a boolean")
    if isinstance(raw, int):
        if raw <= 0:
            raise ValueError(f"PMID must be positive: {raw}")
        return str(raw)
    if not isinstance(raw, str):
        raise ValueError("PMID must be an integer or numeric string")
    stripped = raw.strip()
    if not PMID_RE.fullmatch(stripped):
        raise ValueError(f"malformed PMID: {raw!r}")
    return stripped


def normalize_pmcid(raw: object) -> str:
    """Validate and normalize a PubMed Central ID to canonical uppercase PMC digits."""
    if not isinstance(raw, str):
        raise ValueError("PMCID must be a string")
    stripped = raw.strip().upper()
    if not PMCID_RE.fullmatch(stripped):
        raise ValueError(f"malformed PMCID: {raw!r}")
    return stripped


def normalize_sha256(raw: object) -> str:
    """Validate a strict lowercase 64-character hexadecimal SHA-256 digest."""
    if not isinstance(raw, str):
        raise ValueError("SHA-256 digest must be a string")
    stripped = raw.strip()
    if not SHA256_RE.fullmatch(stripped):
        raise ValueError(f"malformed SHA-256 digest: {raw!r}")
    return stripped


def normalize_pub_year(raw: object) -> int:
    """Validate and normalize a publication year (integer or 4-digit year string)."""
    if isinstance(raw, bool):
        raise ValueError("pub_year must not be a boolean")
    if isinstance(raw, int):
        year_str = str(raw)
    elif isinstance(raw, str):
        year_str = raw.strip()
    else:
        raise ValueError("pub_year must be an integer or 4-digit string")
    if not YEAR_RE.fullmatch(year_str):
        raise ValueError(f"malformed pub_year: {raw!r}")
    return int(year_str)


def _normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", title.strip()).lower()


def _require_nonempty_str(
    record: Mapping[str, Any],
    field: str,
    record_id: str,
    findings: list[AuditFinding],
) -> str | None:
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        findings.append(
            AuditFinding(
                "missing_provenance_field",
                record_id,
                field,
                f"required non-empty string field {field!r} is missing or blank",
            )
        )
        return None
    return value.strip()


def _require_bool(
    record: Mapping[str, Any],
    field: str,
    record_id: str,
    findings: list[AuditFinding],
) -> bool | None:
    value = record.get(field)
    if not isinstance(value, bool):
        findings.append(
            AuditFinding(
                "invalid_boolean_flag",
                record_id,
                field,
                f"required boolean field {field!r} must be true or false",
            )
        )
        return None
    return value


def _optional_bool(
    record: Mapping[str, Any],
    field: str,
    record_id: str,
    findings: list[AuditFinding],
) -> bool:
    if field not in record or record[field] is None:
        return False
    value = record[field]
    if not isinstance(value, bool):
        findings.append(
            AuditFinding(
                "invalid_boolean_flag",
                record_id,
                field,
                f"optional boolean field {field!r} must be true or false",
            )
        )
        return False
    return value


def _resolve_disposition(findings: Sequence[AuditFinding]) -> str:
    if not findings:
        return "qualified_v01_source_metadata"
    codes = {item.code for item in findings}
    if codes & NON_PROMOTION_FINDING_CODES:
        return "held_non_promotion_violation"
    if codes & RETRACTION_FINDING_CODES:
        return "held_retraction_boundary_violation"
    if codes & RIGHTS_FINDING_CODES:
        return "held_rights_boundary_violation"
    if codes & CONFLICT_FINDING_CODES:
        return "held_identifier_conflict"
    return "held_invalid_identifier_or_schema"


def audit_metadata_records(
    records: Sequence[Mapping[str, Any]],
    *,
    boundary_flags: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit a batch of V01 source metadata records offline.

    Checks canonical DOI/PMID/PMCID/SHA-256 validity, required provenance fields,
    duplicate/conflicting identifiers, retraction/correction/withdrawal holds,
    rights/logo/private-only release boundaries, and non-promotion invariants.
    """
    findings: list[AuditFinding] = []
    if boundary_flags is not None:
        for flag_name in NON_PROMOTION_KEYS:
            if flag_name in boundary_flags and boundary_flags[flag_name] is not False:
                findings.append(
                    AuditFinding(
                        "non_promotion_boundary_violation",
                        "<batch>",
                        flag_name,
                        f"boundary flag {flag_name} must remain False",
                    )
                )

    seen_source_ids: set[str] = set()
    id_index: dict[
        str,
        dict[str, list[tuple[str, str, int | None, str | None, str | None, str | None]]],
    ] = {
        "doi": {},
        "pmid": {},
        "pmcid": {},
    }
    normalized_records: list[dict[str, Any]] = []
    valid_sha256_count = 0

    for idx, record in enumerate(records):
        raw_source_id = record.get("source_id")
        if isinstance(raw_source_id, str) and raw_source_id.strip():
            record_id = raw_source_id.strip()
            if record_id in seen_source_ids:
                findings.append(
                    AuditFinding(
                        "duplicate_source_id",
                        record_id,
                        "source_id",
                        f"duplicate source_id {record_id!r}",
                    )
                )
            seen_source_ids.add(record_id)
        else:
            record_id = f"record[{idx}]"
            findings.append(
                AuditFinding(
                    "missing_provenance_field",
                    record_id,
                    "source_id",
                    "required non-empty string field 'source_id' is missing or blank",
                )
            )

        citation_key = _require_nonempty_str(record, "citation_key", record_id, findings)
        title = _require_nonempty_str(record, "title", record_id, findings)
        rights = _require_nonempty_str(record, "rights_disposition", record_id, findings)
        if rights is not None and rights not in ALLOWED_RIGHTS_DISPOSITIONS:
            findings.append(
                AuditFinding(
                    "invalid_rights_disposition",
                    record_id,
                    "rights_disposition",
                    f"unrecognized rights_disposition {rights!r}",
                )
            )

        pub_year: int | None = None
        if "pub_year" not in record or record["pub_year"] is None:
            findings.append(
                AuditFinding(
                    "missing_provenance_field",
                    record_id,
                    "pub_year",
                    "required field 'pub_year' is missing",
                )
            )
        else:
            try:
                pub_year = normalize_pub_year(record["pub_year"])
            except ValueError as exc:
                findings.append(AuditFinding("invalid_pub_year", record_id, "pub_year", str(exc)))

        public_admitted = _require_bool(record, "public_release_admitted", record_id, findings)
        clinical_admitted = _require_bool(
            record, "clinical_inference_admitted", record_id, findings
        )

        is_retracted = _optional_bool(record, "is_retracted", record_id, findings)
        is_withdrawn = _optional_bool(record, "is_withdrawn", record_id, findings)
        has_correction_hold = _optional_bool(record, "has_correction_hold", record_id, findings)
        contains_logo = _optional_bool(record, "contains_logo", record_id, findings)
        private_only = _optional_bool(record, "private_only", record_id, findings)
        claims_immutable = _optional_bool(record, "claims_immutable_bytes", record_id, findings)

        raw_retraction = record.get("retraction_status", "none")
        if not isinstance(raw_retraction, str) or raw_retraction not in ALLOWED_RETRACTION_STATUSES:
            findings.append(
                AuditFinding(
                    "invalid_retraction_status",
                    record_id,
                    "retraction_status",
                    f"invalid retraction_status {raw_retraction!r}",
                )
            )
            retraction_status = "invalid"
        else:
            retraction_status = raw_retraction

        for flag_name in NON_PROMOTION_KEYS:
            if flag_name in record and record[flag_name] is not False:
                findings.append(
                    AuditFinding(
                        "non_promotion_boundary_violation",
                        record_id,
                        flag_name,
                        f"record boundary flag {flag_name} must remain False",
                    )
                )

        retraction_flagged = (
            is_retracted
            or is_withdrawn
            or has_correction_hold
            or retraction_status in RETRACTION_HOLD_STATUSES
        )
        rights_restricted = (
            private_only or contains_logo or rights in RESTRICTED_RIGHTS_DISPOSITIONS
        )

        if retraction_flagged and public_admitted is True:
            findings.append(
                AuditFinding(
                    "retraction_public_admission_violation",
                    record_id,
                    "public_release_admitted",
                    "retracted, withdrawn, or hold-flagged record cannot be admitted for public release",
                )
            )
        if retraction_flagged and clinical_admitted is True:
            findings.append(
                AuditFinding(
                    "retraction_clinical_admission_violation",
                    record_id,
                    "clinical_inference_admitted",
                    "retracted, withdrawn, or hold-flagged record cannot be admitted for clinical inference",
                )
            )
        if rights_restricted and public_admitted is True:
            findings.append(
                AuditFinding(
                    "rights_public_admission_violation",
                    record_id,
                    "public_release_admitted",
                    "private-only, logo-bearing, or restricted-rights record cannot be admitted for public release",
                )
            )
        if rights_restricted and clinical_admitted is True:
            findings.append(
                AuditFinding(
                    "rights_clinical_admission_violation",
                    record_id,
                    "clinical_inference_admitted",
                    "private-only, logo-bearing, or restricted-rights record cannot be admitted for clinical inference",
                )
            )
        if clinical_admitted is True and not retraction_flagged and not rights_restricted:
            findings.append(
                AuditFinding(
                    "clinical_inference_boundary_violation",
                    record_id,
                    "clinical_inference_admitted",
                    "V01.source_metadata records cannot admit clinical inference",
                )
            )

        norm_doi: str | None = None
        if record.get("doi") not in (None, ""):
            try:
                norm_doi = normalize_doi(record["doi"])
            except ValueError as exc:
                findings.append(AuditFinding("invalid_doi", record_id, "doi", str(exc)))

        norm_pmid: str | None = None
        if record.get("pmid") not in (None, ""):
            try:
                norm_pmid = normalize_pmid(record["pmid"])
            except ValueError as exc:
                findings.append(AuditFinding("invalid_pmid", record_id, "pmid", str(exc)))

        norm_pmcid: str | None = None
        if record.get("pmcid") not in (None, ""):
            try:
                norm_pmcid = normalize_pmcid(record["pmcid"])
            except ValueError as exc:
                findings.append(AuditFinding("invalid_pmcid", record_id, "pmcid", str(exc)))

        raw_sha = record.get("byte_digest_sha256", record.get("sha256"))
        norm_sha: str | None = None
        if raw_sha not in (None, ""):
            try:
                norm_sha = normalize_sha256(raw_sha)
                valid_sha256_count += 1
            except ValueError as exc:
                findings.append(
                    AuditFinding("invalid_sha256", record_id, "byte_digest_sha256", str(exc))
                )
        elif claims_immutable:
            findings.append(
                AuditFinding(
                    "missing_claimed_sha256",
                    record_id,
                    "byte_digest_sha256",
                    "record claims immutable bytes without a valid SHA-256 digest",
                )
            )

        norm_title = _normalize_title(title) if title is not None else ""
        index_entry = (record_id, norm_title, pub_year, norm_doi, norm_pmid, norm_pmcid)
        if norm_doi is not None:
            id_index["doi"].setdefault(norm_doi, []).append(index_entry)
        if norm_pmid is not None:
            id_index["pmid"].setdefault(norm_pmid, []).append(index_entry)
        if norm_pmcid is not None:
            id_index["pmcid"].setdefault(norm_pmcid, []).append(index_entry)

        normalized_records.append(
            {
                "source_id": record_id,
                "citation_key": citation_key,
                "doi": norm_doi,
                "pmid": norm_pmid,
                "pmcid": norm_pmcid,
                "pub_year": pub_year,
                "rights_disposition": rights,
                "byte_digest_sha256": norm_sha,
            }
        )

    for id_kind, mapping in id_index.items():
        for canonical_id, entries in sorted(mapping.items()):
            if len(entries) <= 1:
                continue
            has_conflict = any(
                len({val for val in values if val}) > 1
                for values in (
                    [entry[1] for entry in entries],
                    [entry[2] for entry in entries],
                    [entry[3] for entry in entries],
                    [entry[4] for entry in entries],
                    [entry[5] for entry in entries],
                )
            )
            involved = ", ".join(entry[0] for entry in entries)
            if has_conflict:
                findings.append(
                    AuditFinding(
                        f"conflicting_duplicate_{id_kind}",
                        involved,
                        id_kind,
                        (
                            f"canonical {id_kind.upper()} {canonical_id!r} maps to "
                            "conflicting title/year/identifier metadata"
                        ),
                    )
                )
            else:
                findings.append(
                    AuditFinding(
                        f"duplicate_{id_kind}",
                        involved,
                        id_kind,
                        f"duplicate canonical {id_kind.upper()} {canonical_id!r} across records",
                    )
                )

    disposition = _resolve_disposition(findings)
    invariants = boundary_invariants()
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "passed" if not findings else "failed",
        "disposition": disposition,
        "audit_passed": len(findings) == 0,
        **invariants,
        "record_count": len(records),
        "normalized_identifier_counts": {
            "unique_dois": len(id_index["doi"]),
            "unique_pmids": len(id_index["pmid"]),
            "unique_pmcids": len(id_index["pmcid"]),
            "valid_sha256s": valid_sha256_count,
        },
        "finding_count": len(findings),
        "findings": [item.to_dict() for item in findings],
        "normalized_records": normalized_records,
    }


def discover_v01_qualification_json_files(
    repo_root: Path,
    *,
    excluded_dirs: Sequence[str] = DEFAULT_EXCLUDED_DIRS,
) -> list[Path]:
    """Discover read-only V01 and venomics JSON artifacts under research/qualification."""
    qual_dir = repo_root / "research" / "qualification"
    if not qual_dir.is_dir():
        raise FileNotFoundError(f"Missing qualification directory: {qual_dir}")
    excluded = set(excluded_dirs)
    discovered: list[Path] = []
    for entry in sorted(qual_dir.iterdir(), key=lambda p: p.name):
        if entry.name in excluded:
            continue
        if not entry.name.startswith(SCANNED_PREFIXES):
            continue
        if entry.is_file() and entry.suffix == ".json":
            discovered.append(entry)
        elif entry.is_dir():
            for sub in sorted(entry.rglob("*.json"), key=lambda p: p.as_posix()):
                if sub.is_file():
                    discovered.append(sub)
    return discovered


def _is_doi_key(key_lower: str) -> bool:
    if key_lower.endswith(("_count", "_present")):
        return False
    return key_lower in DOI_FIELD_NAMES or key_lower.endswith("_doi")


def _is_pmid_key(key_lower: str) -> bool:
    if key_lower.endswith(("_count", "_present")):
        return False
    return key_lower in PMID_FIELD_NAMES or key_lower.endswith("_pmid")


def _is_pmcid_key(key_lower: str) -> bool:
    if key_lower.endswith(("_count", "_present")):
        return False
    return key_lower in PMCID_FIELD_NAMES or key_lower.endswith("_pmcid")


def _is_sha256_key(key_lower: str) -> bool:
    if key_lower.startswith(("_", "matches_", "match_", "has_", "is_")):
        return False
    if key_lower in SHA256_NON_DIGEST_KEYS:
        return False
    if key_lower.endswith(("_count", "_present", "_verified", "_match", "_matches")):
        return False
    return key_lower in SHA256_FIELD_NAMES or key_lower.endswith("_sha256")


def _is_absent_optional_value(value: Any) -> bool:
    return value is None or value == ""


def audit_repository(
    repo_root: Path,
    *,
    excluded_dirs: Sequence[str] = DEFAULT_EXCLUDED_DIRS,
) -> dict[str, Any]:
    """Read-only audit of tracked V01 and venomics qualification JSON artifacts."""
    root = repo_root.resolve()
    files = discover_v01_qualification_json_files(root, excluded_dirs=excluded_dirs)

    findings: list[AuditFinding] = []
    json_errors = 0
    doi_occurrences = 0
    pmid_occurrences = 0
    pmcid_occurrences = 0
    sha256_occurrences = 0
    invalid_dois = 0
    invalid_pmids = 0
    invalid_pmcids = 0
    invalid_sha256s = 0
    unique_dois: set[str] = set()
    unique_pmids: set[str] = set()
    unique_pmcids: set[str] = set()
    unique_sha256s: set[str] = set()
    boundary_flag_counts: Counter[str] = Counter()
    boundary_flag_violations = 0
    bib_by_id: dict[str, dict[str, dict[str, set[str]]]] = {
        "doi": {},
        "pmid": {},
        "pmcid": {},
    }

    def inspect_node(rel: str, node: Any, path_prefix: str) -> None:
        nonlocal doi_occurrences, pmid_occurrences, pmcid_occurrences, sha256_occurrences
        nonlocal invalid_dois, invalid_pmids, invalid_pmcids, invalid_sha256s
        nonlocal boundary_flag_violations

        if isinstance(node, list):
            for idx, item in enumerate(cast(list[Any], node)):
                inspect_node(rel, item, f"{path_prefix}[{idx}]")
            return
        if not isinstance(node, dict):
            return

        mapping = cast(dict[str, Any], node)
        raw_title = mapping.get("title")
        raw_year = mapping.get("pub_year", mapping.get("year"))
        title_str = _normalize_title(raw_title) if isinstance(raw_title, str) else ""
        year_str = (
            str(raw_year).strip()
            if isinstance(raw_year, (str, int)) and not isinstance(raw_year, bool)
            else ""
        )
        node_dois: set[str] = set()
        node_pmids: set[str] = set()
        node_pmcids: set[str] = set()

        for key, value in mapping.items():
            key_lower = key.lower()
            field_path = f"{path_prefix}.{key}" if path_prefix else key

            if key_lower in FORBIDDEN_TRUE_REPO_FLAGS:
                boundary_flag_counts[key_lower] += 1
                if not isinstance(value, bool):
                    boundary_flag_violations += 1
                    findings.append(
                        AuditFinding(
                            "invalid_repo_boundary_flag",
                            rel,
                            field_path,
                            (
                                f"forbidden promotion/admission flag {key_lower!r} "
                                f"must be boolean False, got {type(value).__name__}"
                            ),
                        )
                    )
                elif value is True:
                    boundary_flag_violations += 1
                    findings.append(
                        AuditFinding(
                            "repo_boundary_flag_violation",
                            rel,
                            field_path,
                            f"forbidden promotion/admission flag {key_lower!r} is True",
                        )
                    )

            if key_lower == "pmids":
                if isinstance(value, list):
                    for idx, item in enumerate(cast(list[Any], value)):
                        pmid_occurrences += 1
                        try:
                            unique_pmids.add(normalize_pmid(item))
                        except ValueError as exc:
                            invalid_pmids += 1
                            findings.append(
                                AuditFinding("invalid_pmid", rel, f"{field_path}[{idx}]", str(exc))
                            )
                    continue
                if value is not None:
                    pmid_occurrences += 1
                    invalid_pmids += 1
                    findings.append(
                        AuditFinding(
                            "invalid_pmid",
                            rel,
                            field_path,
                            f"pmids must be a list of valid PMIDs, got {type(value).__name__}",
                        )
                    )
            elif _is_doi_key(key_lower):
                if not _is_absent_optional_value(value):
                    doi_occurrences += 1
                    try:
                        norm = normalize_doi(value)
                        unique_dois.add(norm)
                        if key_lower in {"doi", "canonical_doi"}:
                            node_dois.add(norm)
                    except ValueError as exc:
                        invalid_dois += 1
                        findings.append(AuditFinding("invalid_doi", rel, field_path, str(exc)))
            elif _is_pmid_key(key_lower):
                if not _is_absent_optional_value(value):
                    pmid_occurrences += 1
                    try:
                        norm = normalize_pmid(value)
                        unique_pmids.add(norm)
                        if key_lower in {"pmid", "pubmed_id", "canonical_pmid"}:
                            node_pmids.add(norm)
                    except ValueError as exc:
                        invalid_pmids += 1
                        findings.append(AuditFinding("invalid_pmid", rel, field_path, str(exc)))
            elif _is_pmcid_key(key_lower):
                if not _is_absent_optional_value(value):
                    pmcid_occurrences += 1
                    try:
                        norm = normalize_pmcid(value)
                        unique_pmcids.add(norm)
                        if key_lower in {"pmcid", "pmc_id", "canonical_pmcid"}:
                            node_pmcids.add(norm)
                    except ValueError as exc:
                        invalid_pmcids += 1
                        findings.append(AuditFinding("invalid_pmcid", rel, field_path, str(exc)))
            elif _is_sha256_key(key_lower):
                if key_lower not in SHA256_FIELD_NAMES and isinstance(value, dict):
                    for digest_key, digest_val in cast(dict[str, Any], value).items():
                        sha256_occurrences += 1
                        try:
                            unique_sha256s.add(normalize_sha256(digest_val))
                        except ValueError as exc:
                            invalid_sha256s += 1
                            findings.append(
                                AuditFinding(
                                    "invalid_sha256",
                                    rel,
                                    f"{field_path}.{digest_key}",
                                    str(exc),
                                )
                            )
                    continue
                if not _is_absent_optional_value(value):
                    sha256_occurrences += 1
                    try:
                        unique_sha256s.add(normalize_sha256(value))
                    except ValueError as exc:
                        invalid_sha256s += 1
                        findings.append(AuditFinding("invalid_sha256", rel, field_path, str(exc)))

            if isinstance(value, (dict, list)):
                inspect_node(rel, value, field_path)

        is_bib_record = "files" not in mapping and (
            bool(title_str) or (len(node_dois) + len(node_pmids) + len(node_pmcids) >= 2)
        )
        if is_bib_record:
            for id_kind, id_values in (
                ("doi", node_dois),
                ("pmid", node_pmids),
                ("pmcid", node_pmcids),
            ):
                for norm_id in id_values:
                    bucket = bib_by_id[id_kind].setdefault(
                        norm_id,
                        {
                            "titles": set(),
                            "years": set(),
                            "dois": set(),
                            "pmids": set(),
                            "pmcids": set(),
                        },
                    )
                    if title_str:
                        bucket["titles"].add(title_str)
                    if year_str:
                        bucket["years"].add(year_str)
                    bucket["dois"].update(node_dois)
                    bucket["pmids"].update(node_pmids)
                    bucket["pmcids"].update(node_pmcids)

    for path in files:
        rel = path.relative_to(root).as_posix()
        try:
            payload = load_json_strict(path)
        except (OSError, ValueError) as exc:
            json_errors += 1
            findings.append(
                AuditFinding("json_parse_or_duplicate_key_error", rel, "<file>", str(exc))
            )
            continue
        inspect_node(rel, payload, "")

    cross_file_conflicts = 0
    for id_kind, mapping in bib_by_id.items():
        for canonical_id, attrs in sorted(mapping.items()):
            conflict_axes = [
                axis
                for axis in ("titles", "years", "dois", "pmids", "pmcids")
                if len(attrs[axis]) > 1
            ]
            if conflict_axes:
                cross_file_conflicts += 1
                axes_str = ", ".join(conflict_axes)
                findings.append(
                    AuditFinding(
                        f"repo_conflicting_{id_kind}",
                        canonical_id,
                        id_kind,
                        (
                            f"canonical {id_kind.upper()} maps to conflicting "
                            f"{axes_str} across repo files"
                        ),
                    )
                )

    invariants = boundary_invariants()
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "repository": REPOSITORY_NAME,
        "base_revision": BASE_REVISION,
        "scope": (
            "Read-only offline audit of tracked research/qualification/v01* and "
            "venomics-* JSON artifacts; no existing files modified and no milestones promoted."
        ),
        **invariants,
        "audit_passed": len(findings) == 0,
        "scanned_prefixes": list(SCANNED_PREFIXES),
        "excluded_dirs": sorted(set(excluded_dirs)),
        "scanned_file_count": len(files),
        "json_parse_or_duplicate_key_errors": json_errors,
        "identifier_summary": {
            "doi_occurrences": doi_occurrences,
            "unique_dois": len(unique_dois),
            "invalid_dois": invalid_dois,
            "pmid_occurrences": pmid_occurrences,
            "unique_pmids": len(unique_pmids),
            "invalid_pmids": invalid_pmids,
            "pmcid_occurrences": pmcid_occurrences,
            "unique_pmcids": len(unique_pmcids),
            "invalid_pmcids": invalid_pmcids,
            "sha256_occurrences": sha256_occurrences,
            "unique_sha256s": len(unique_sha256s),
            "invalid_sha256s": invalid_sha256s,
            "cross_file_bibliographic_conflicts": cross_file_conflicts,
        },
        "boundary_flag_summary": {
            "checked_flag_occurrences": sum(boundary_flag_counts.values()),
            "violations_count": boundary_flag_violations,
            "flag_counts": dict(sorted(boundary_flag_counts.items())),
        },
        "finding_count": len(findings),
        "findings": [item.to_dict() for item in findings],
    }


def _valid_sha(tag: str) -> str:
    return hashlib.sha256(tag.encode("utf-8")).hexdigest()


def run_verification_controls() -> dict[str, Any]:
    """Execute the deterministic offline positive and negative verification control suite."""
    controls: dict[str, dict[str, Any]] = {}

    def record_control(
        name: str,
        description: str,
        expected_disposition: str,
        required_codes: set[str],
        result: dict[str, Any],
    ) -> None:
        observed_disposition = str(result["disposition"])
        observed_codes = {item["code"] for item in cast(list[dict[str, str]], result["findings"])}
        passed = observed_disposition == expected_disposition and required_codes <= observed_codes
        controls[name] = {
            "description": description,
            "expected_disposition": expected_disposition,
            "observed_disposition": observed_disposition,
            "required_finding_codes": sorted(required_codes),
            "observed_finding_codes": sorted(observed_codes),
            "finding_count": int(result["finding_count"]),
            "passed": passed,
            "audit": result,
        }

    # 1. Positive control: valid normalized records with URL/scheme prefixes and digests
    positive_records = [
        {
            "source_id": "V01-CTL-001",
            "citation_key": "little1998irukandji",
            "title": "Irukandji syndrome: a clinical study of 62 cases",
            "pub_year": 1998,
            "doi": "https://doi.org/10.5694/J.1326-5377.1998.TB123443.X",
            "pmid": "9887916",
            "pmcid": "pmc13630295",
            "rights_disposition": "public_metadata_only",
            "public_release_admitted": True,
            "clinical_inference_admitted": False,
            "claims_immutable_bytes": True,
            "byte_digest_sha256": _valid_sha("V01-CTL-001"),
            **boundary_invariants(),
        },
        {
            "source_id": "V01-CTL-002",
            "citation_key": "huynh2003carukia",
            "title": "Severity of Irukandji syndrome and nematocyst identification",
            "pub_year": "2003",
            "doi": "http://dx.doi.org/10.5694/j.1326-5377.2003.tb05041.x",
            "pmid": 12492390,
            "rights_disposition": "cc_by_3_0_au_attribution",
            "public_release_admitted": True,
            "clinical_inference_admitted": False,
            "byte_digest_sha256": _valid_sha("V01-CTL-002"),
        },
        {
            "source_id": "V01-CTL-003",
            "citation_key": "aihw2022workbook",
            "title": "Contact with animals workbook private archival metadata",
            "pub_year": 2022,
            "doi": "doi:10.1093/jamia/ocag136",
            "rights_disposition": "logo_bearing_restricted",
            "contains_logo": True,
            "private_only": True,
            "public_release_admitted": False,
            "clinical_inference_admitted": False,
        },
    ]
    record_control(
        "positive_valid_normalized_records",
        "Valid V01 records with URL/scheme DOIs, integer/string PMIDs, lowercase PMCID, SHA-256 digests, and held restricted record.",
        "qualified_v01_source_metadata",
        set(),
        audit_metadata_records(positive_records, boundary_flags=boundary_invariants()),
    )

    # 2. Negative control: malformed DOI, PMID, PMCID, and SHA-256
    malformed_records = [
        {
            "source_id": "V01-NEG-ID-01",
            "citation_key": "bad_identifiers_1",
            "title": "Synthetic malformed identifier control",
            "pub_year": 2025,
            "doi": "11.1234/bad prefix",
            "pmid": "012345",
            "pmcid": "PMC00123",
            "byte_digest_sha256": "ABCDEF" * 10 + "1234",
            "rights_disposition": "public_metadata_only",
            "public_release_admitted": False,
            "clinical_inference_admitted": False,
        }
    ]
    record_control(
        "negative_malformed_identifiers",
        "Rejects malformed DOI prefix/whitespace, leading-zero PMID, leading-zero PMCID, and uppercase SHA-256.",
        "held_invalid_identifier_or_schema",
        {"invalid_doi", "invalid_pmid", "invalid_pmcid", "invalid_sha256"},
        audit_metadata_records(malformed_records),
    )

    # 3. Negative control: duplicate canonical IDs mapped to conflicting metadata
    conflict_records = [
        {
            "source_id": "V01-NEG-DUP-01",
            "citation_key": "dup_record_a",
            "title": "Clinical series A of marine stings",
            "pub_year": 2020,
            "doi": "https://doi.org/10.1016/J.TOXICON.2026.109305",
            "pmid": "42731606",
            "rights_disposition": "public_metadata_only",
            "public_release_admitted": False,
            "clinical_inference_admitted": False,
        },
        {
            "source_id": "V01-NEG-DUP-02",
            "citation_key": "dup_record_b",
            "title": "Unrelated conflicting marine sting report",
            "pub_year": 2026,
            "doi": "10.1016/j.toxicon.2026.109305",
            "pmid": "42731606",
            "rights_disposition": "public_metadata_only",
            "public_release_admitted": False,
            "clinical_inference_admitted": False,
        },
    ]
    record_control(
        "negative_duplicate_id_conflict",
        "Detects canonicalized duplicate DOI and PMID mapped to conflicting titles and publication years.",
        "held_identifier_conflict",
        {"conflicting_duplicate_doi", "conflicting_duplicate_pmid"},
        audit_metadata_records(conflict_records),
    )

    # 4. Negative control: retracted/withdrawn record illegally promoted
    retracted_records = [
        {
            "source_id": "V01-NEG-RET-01",
            "citation_key": "retracted_study_1",
            "title": "Retracted envenoming cohort study",
            "pub_year": 2021,
            "doi": "10.1000/retracted.001",
            "retraction_status": "retracted",
            "is_retracted": True,
            "rights_disposition": "public_metadata_only",
            "public_release_admitted": True,
            "clinical_inference_admitted": False,
        },
        {
            "source_id": "V01-NEG-RET-02",
            "citation_key": "withdrawn_study_2",
            "title": "Withdrawn clinical commentary",
            "pub_year": 2022,
            "retraction_status": "withdrawn",
            "rights_disposition": "public_metadata_only",
            "public_release_admitted": False,
            "clinical_inference_admitted": True,
        },
    ]
    record_control(
        "negative_retracted_record_promotion",
        "Refuses public release or clinical inference admission on retracted or withdrawn records.",
        "held_retraction_boundary_violation",
        {"retraction_public_admission_violation", "retraction_clinical_admission_violation"},
        audit_metadata_records(retracted_records),
    )

    # 5. Negative control: private/logo-bearing rights-boundary violation
    rights_records = [
        {
            "source_id": "V01-NEG-RTS-01",
            "citation_key": "logo_workbook_leak",
            "title": "Logo-bearing restricted national workbook",
            "pub_year": 2022,
            "rights_disposition": "logo_bearing_restricted",
            "contains_logo": True,
            "private_only": True,
            "public_release_admitted": True,
            "clinical_inference_admitted": False,
        }
    ]
    record_control(
        "negative_private_logo_rights_violation",
        "Refuses public release admission on private-only or logo-bearing restricted source records.",
        "held_rights_boundary_violation",
        {"rights_public_admission_violation"},
        audit_metadata_records(rights_records),
    )

    # 6. Negative control: missing provenance fields and missing claimed SHA-256
    incomplete_records = [
        {
            "source_id": "V01-NEG-SCH-01",
            "title": "Incomplete provenance record",
            "claims_immutable_bytes": True,
            "public_release_admitted": False,
            "clinical_inference_admitted": False,
        }
    ]
    record_control(
        "negative_missing_provenance_and_digest",
        "Rejects missing citation_key, rights_disposition, pub_year, and missing SHA-256 when immutable bytes are claimed.",
        "held_invalid_identifier_or_schema",
        {"missing_provenance_field", "missing_claimed_sha256"},
        audit_metadata_records(incomplete_records),
    )

    # 7. Negative control: duplicate JSON key rejection
    dup_json_payload = '{"source_id": "V01-NEG-JSON-01", "source_id": "V01-NEG-JSON-02"}'
    dup_json_findings: list[AuditFinding] = []
    try:
        parse_json_strict(dup_json_payload)
    except ValueError as exc:
        dup_json_findings.append(
            AuditFinding("duplicate_json_key", "<synthetic-json>", "source_id", str(exc))
        )
    dup_json_result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "status": "failed" if dup_json_findings else "passed",
        "disposition": "held_duplicate_json_key" if dup_json_findings else "unexpected_accept",
        "audit_passed": len(dup_json_findings) == 0,
        **boundary_invariants(),
        "finding_count": len(dup_json_findings),
        "findings": [item.to_dict() for item in dup_json_findings],
    }
    record_control(
        "negative_duplicate_json_key_rejection",
        "Strict JSON parser fails closed when duplicate object keys appear in metadata payloads.",
        "held_duplicate_json_key",
        {"duplicate_json_key"},
        dup_json_result,
    )

    # 8. Negative control: non-promotion & non-adjudication boundary violation
    non_promo_records = [
        {
            "source_id": "V01-NEG-PRM-01",
            "citation_key": "illegal_promotion",
            "title": "Synthetic illegal promotion attempt",
            "pub_year": 2026,
            "rights_disposition": "public_metadata_only",
            "public_release_admitted": False,
            "clinical_inference_admitted": True,
            "promotes_v01_source_metadata": True,
        }
    ]
    record_control(
        "negative_non_promotion_boundary_violation",
        "Refuses milestone promotion, event-row admission, or clinical inference admission flags.",
        "held_non_promotion_violation",
        {"non_promotion_boundary_violation", "clinical_inference_boundary_violation"},
        audit_metadata_records(
            non_promo_records,
            boundary_flags={"admits_event_rows": True, "promotes_v01_event_source_bytes": True},
        ),
    )

    all_passed = all(bool(item["passed"]) for item in controls.values())
    invariants = boundary_invariants()
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "base_revision": BASE_REVISION,
        "scope": (
            "Offline synthetic verification controls for V01.source_metadata; "
            "no real clinical rows or empirical cohorts accessed."
        ),
        **invariants,
        "all_controls_passed": all_passed,
        "control_count": len(controls),
        "controls_passed_count": sum(1 for item in controls.values() if bool(item["passed"])),
        "controls": controls,
    }


def build_qualification_receipt(
    repo_root: Path,
    *,
    excluded_dirs: Sequence[str] = DEFAULT_EXCLUDED_DIRS,
) -> dict[str, Any]:
    """Run both repository audit and synthetic controls and build one receipt."""
    repo_audit = audit_repository(repo_root, excluded_dirs=excluded_dirs)
    controls = run_verification_controls()
    invariants = boundary_invariants()
    all_passed = bool(repo_audit["audit_passed"]) and bool(controls["all_controls_passed"])
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "repository": REPOSITORY_NAME,
        "branch": BRANCH_NAME,
        "base_revision": BASE_REVISION,
        "scope": (
            "Offline V01.source_metadata repository audit and synthetic verification "
            "controls; read-only over tracked artifacts with no milestone promotion."
        ),
        **invariants,
        "all_checks_passed": all_passed,
        "repo_audit": repo_audit,
        "verification_controls": controls,
    }


def _wrap_prose(text: str) -> list[str]:
    return textwrap.wrap(
        text,
        width=78,
        break_long_words=False,
        break_on_hyphens=False,
    )


def render_markdown_report(payload: Mapping[str, Any]) -> str:
    """Render a deterministic MD013/MD022/MD047-compliant Markdown summary."""
    lines: list[str] = [
        "# V01 Source Metadata Audit Qualification",
        "",
    ]
    lines.extend(
        _wrap_prose(
            "Scope: offline read-only V01.source_metadata bibliographic "
            "identifier, provenance, deduplication, and rights-boundary audit "
            "plus deterministic synthetic verification controls."
        )
    )
    lines.append("")

    if "repo_audit" in payload and "verification_controls" in payload:
        repo_audit = cast(dict[str, Any], payload["repo_audit"])
        controls = cast(dict[str, Any], payload["verification_controls"])
        lines.extend(
            [
                "## Qualification summary",
                "",
                f"- Work package: `{payload['work_package_id']}`.",
                f"- Base revision: `{payload['base_revision']}`.",
                f"- All checks passed: {payload['all_checks_passed']}.",
                f"- Promotes V01.source_metadata: {payload['promotes_v01_source_metadata']}.",
                f"- Promotes V01.event_source_bytes: {payload['promotes_v01_event_source_bytes']}.",
                f"- Admits event rows: {payload['admits_event_rows']}.",
                f"- Admits clinical inference: {payload['admits_clinical_inference']}.",
                "",
            ]
        )
        lines.extend(_render_repo_audit_section(repo_audit))
        lines.extend(_render_controls_section(controls))
    elif "scanned_file_count" in payload:
        lines.extend(_render_repo_audit_section(payload))
    else:
        lines.extend(_render_controls_section(payload))

    lines.extend(
        [
            "## Governance boundary",
            "",
        ]
    )
    lines.extend(
        _wrap_prose(
            "This auditor executes offline over tracked JSON metadata artifacts "
            "and synthetic controls only. It does not modify existing files, "
            "adjudicate person or event identities, admit event rows or "
            "clinical inference, or promote V01.source_metadata or "
            "V01.event_source_bytes."
        )
    )
    return "\n".join(lines) + "\n"


def _render_repo_audit_section(repo_audit: Mapping[str, Any]) -> list[str]:
    ids = cast(dict[str, Any], repo_audit["identifier_summary"])
    flags = cast(dict[str, Any], repo_audit["boundary_flag_summary"])
    return [
        "## Repository read-only audit",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Audit passed | {repo_audit['audit_passed']} |",
        f"| Scanned JSON files | {repo_audit['scanned_file_count']} |",
        f"| Duplicate-key or parse errors | {repo_audit['json_parse_or_duplicate_key_errors']} |",
        f"| DOI occurrences / unique / invalid | {ids['doi_occurrences']} / {ids['unique_dois']} / {ids['invalid_dois']} |",
        f"| PMID occurrences / unique / invalid | {ids['pmid_occurrences']} / {ids['unique_pmids']} / {ids['invalid_pmids']} |",
        f"| PMCID occurrences / unique / invalid | {ids['pmcid_occurrences']} / {ids['unique_pmcids']} / {ids['invalid_pmcids']} |",
        f"| SHA-256 occurrences / unique / invalid | {ids['sha256_occurrences']} / {ids['unique_sha256s']} / {ids['invalid_sha256s']} |",
        f"| Cross-file bibliographic conflicts | {ids['cross_file_bibliographic_conflicts']} |",
        f"| Boundary flags checked / violations | {flags['checked_flag_occurrences']} / {flags['violations_count']} |",
        f"| Total findings | {repo_audit['finding_count']} |",
        "",
    ]


def _render_controls_section(controls_payload: Mapping[str, Any]) -> list[str]:
    controls = cast(dict[str, dict[str, Any]], controls_payload["controls"])
    lines = [
        "## Synthetic verification controls",
        "",
        f"- Controls evaluated: {controls_payload['control_count']}.",
        f"- Controls passed: {controls_payload['controls_passed_count']}.",
        f"- All controls passed: {controls_payload['all_controls_passed']}.",
        "",
        "| Control | Disposition | Findings | Passed |",
        "| --- | --- | --- | --- |",
    ]
    for name, entry in controls.items():
        disp = str(entry["expected_disposition"])
        short_disp = DISPOSITION_SHORT_CODES.get(disp, disp)
        lines.append(
            f"| `{name}` | `{short_disp}` | {entry['finding_count']} | {entry['passed']} |"
        )
    lines.extend(
        [
            "",
            "### Disposition codes",
            "",
            *[f"- `{short}`: `{full}`" for full, short in DISPOSITION_SHORT_CODES.items()],
            "",
        ]
    )
    return lines


def build_review_record(
    repo_root: Path,
    *,
    receipt: Mapping[str, Any],
    reviewed_rel_paths: Sequence[str],
    recorded_date: str = "2026-12-15",
) -> dict[str, Any]:
    """Construct a deterministic offline review record binding SHA-256 digests."""
    root = repo_root.resolve()
    reviewed_files: dict[str, str] = {}
    for rel_path in reviewed_rel_paths:
        target = root / rel_path
        if not target.is_file():
            raise FileNotFoundError(f"Reviewed file not found: {rel_path}")
        reviewed_files[rel_path] = sha256_file(target)

    repo_audit = cast(dict[str, Any], receipt["repo_audit"])
    controls = cast(dict[str, Any], receipt["verification_controls"])
    invariants = boundary_invariants()
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "repository": REPOSITORY_NAME,
        "branch": BRANCH_NAME,
        "base_revision": BASE_REVISION,
        "recorded_date": recorded_date,
        "review_kind": (
            "Offline technical qualification and contract verification record; "
            "no human approval, hosted CI acceptance, or milestone promotion inferred."
        ),
        "scope": receipt["scope"],
        **invariants,
        "status": (
            "passed_offline_qualification"
            if bool(receipt["all_checks_passed"])
            else "failed_offline_qualification"
        ),
        "reviewed_files": reviewed_files,
        "summary": {
            "scanned_file_count": int(repo_audit["scanned_file_count"]),
            "repo_audit_passed": bool(repo_audit["audit_passed"]),
            "repo_finding_count": int(repo_audit["finding_count"]),
            "controls_total": int(controls["control_count"]),
            "controls_passed": int(controls["controls_passed_count"]),
            "all_controls_passed": bool(controls["all_controls_passed"]),
        },
        "invariants_verified": [
            "Strict DOI, PMID, PMCID, and lowercase 64-hex SHA-256 canonical validation.",
            "Strict JSON parsing with duplicate object-key rejection across tracked V01/venomics files.",
            "Cross-record duplicate and conflicting bibliographic identifier detection.",
            "Fail-closed refusal of public release or clinical inference on retracted, withdrawn, private-only, or logo-bearing records.",
            "Non-promotion and non-adjudication boundary invariants preserved across repo audit and synthetic controls.",
        ],
        "limitations": [
            "Offline metadata audit and synthetic controls only; no external API queries or live DOI resolution performed.",
            "Does not adjudicate person or event identities, admit event rows, or admit clinical inference.",
            "Does not promote V01.source_metadata, V01.event_source_bytes, or any Conductor milestone.",
            "Hosted Strict CI, central privacy-and-secrets checks, and independent receiving review remain required on the pull request.",
        ],
    }


def write_text_utf8_lf(path: Path, content: str) -> None:
    """Write UTF-8 text with LF line endings and a single trailing newline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n").rstrip("\n") + "\n"
    path.write_text(normalized, encoding="utf-8", newline="\n")


def write_json_canonical(path: Path, payload: Mapping[str, Any]) -> None:
    """Write canonical indented JSON with UTF-8 encoding and trailing newline."""
    write_text_utf8_lf(path, json.dumps(payload, indent=2, ensure_ascii=True))


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for the V01 source metadata auditor."""
    parser = argparse.ArgumentParser(
        description=(
            "Offline V01.source_metadata bibliographic identifier, provenance, "
            "deduplication, and rights-boundary auditor."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    repo_parser = subparsers.add_parser(
        "audit-repo",
        help="Scan tracked research/qualification/v01* and venomics-* JSON artifacts.",
    )
    repo_parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory.",
    )
    repo_parser.add_argument(
        "--exclude-dir",
        action="append",
        default=None,
        help="Top-level qualification directory name to exclude (repeatable).",
    )
    repo_parser.add_argument("--output-json", type=Path, help="Write JSON output to this path.")
    repo_parser.add_argument("--output-md", type=Path, help="Write Markdown output to this path.")
    repo_parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if any repository audit finding is detected.",
    )

    ctrl_parser = subparsers.add_parser(
        "verify-controls",
        help="Run deterministic positive and negative synthetic verification controls.",
    )
    ctrl_parser.add_argument("--output-json", type=Path, help="Write JSON output to this path.")
    ctrl_parser.add_argument("--output-md", type=Path, help="Write Markdown output to this path.")
    ctrl_parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if any synthetic control fails.",
    )

    qual_parser = subparsers.add_parser(
        "qualify",
        help="Run audit-repo and verify-controls and emit receipt.json, README.md, and review.json.",
    )
    qual_parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory.",
    )
    qual_parser.add_argument(
        "--exclude-dir",
        action="append",
        default=None,
        help="Top-level qualification directory name to exclude (repeatable).",
    )
    qual_parser.add_argument(
        "--output-dir",
        type=Path,
        help="Directory where receipt.json, README.md, and review.json are written.",
    )
    qual_parser.add_argument("--output-json", type=Path, help="Write combined receipt JSON path.")
    qual_parser.add_argument("--output-md", type=Path, help="Write Markdown report path.")
    qual_parser.add_argument("--output-review", type=Path, help="Write review.json path.")
    qual_parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if repository audit or synthetic controls fail.",
    )
    return parser


def _emit_outputs(
    payload: Mapping[str, Any],
    *,
    output_json: Path | None,
    output_md: Path | None,
) -> None:
    if output_json is not None:
        write_json_canonical(output_json, payload)
    if output_md is not None:
        write_text_utf8_lf(output_md, render_markdown_report(payload))
    if output_json is None and output_md is None:
        print(json.dumps(payload, indent=2, ensure_ascii=True))


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "audit-repo":
        excluded = tuple(args.exclude_dir) if args.exclude_dir else DEFAULT_EXCLUDED_DIRS
        payload = audit_repository(args.repo_root, excluded_dirs=excluded)
        _emit_outputs(payload, output_json=args.output_json, output_md=args.output_md)
        if args.check and not bool(payload["audit_passed"]):
            return 1
        return 0

    if args.command == "verify-controls":
        payload = run_verification_controls()
        _emit_outputs(payload, output_json=args.output_json, output_md=args.output_md)
        if args.check and not bool(payload["all_controls_passed"]):
            return 1
        return 0

    excluded = tuple(args.exclude_dir) if args.exclude_dir else DEFAULT_EXCLUDED_DIRS
    repo_root: Path = args.repo_root.resolve()
    receipt = build_qualification_receipt(repo_root, excluded_dirs=excluded)

    out_dir: Path | None = args.output_dir
    json_path = args.output_json or (out_dir / "receipt.json" if out_dir is not None else None)
    md_path = args.output_md or (out_dir / "README.md" if out_dir is not None else None)
    review_path = args.output_review or (out_dir / "review.json" if out_dir is not None else None)

    _emit_outputs(receipt, output_json=json_path, output_md=md_path)
    if review_path is not None:
        reviewed_rel_paths = [
            "scripts/v01_source_metadata_audit.py",
            "scripts/tests/test_v01_source_metadata_audit.py",
        ]
        if json_path is not None:
            reviewed_rel_paths.append(json_path.resolve().relative_to(repo_root).as_posix())
        if md_path is not None:
            reviewed_rel_paths.append(md_path.resolve().relative_to(repo_root).as_posix())
        review = build_review_record(
            repo_root,
            receipt=receipt,
            reviewed_rel_paths=reviewed_rel_paths,
        )
        write_json_canonical(review_path, review)

    if args.check and not bool(receipt["all_checks_passed"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
