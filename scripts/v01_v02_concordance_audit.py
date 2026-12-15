#!/usr/bin/env python3
"""Offline V01/V02 cross-source concordance, Darwin Core, and guardrail auditor.

Validates deterministic record-key joins across PubMed metadata snapshots,
eAtlas event-extract schemas, and CSIRO occurrence extracts; checks Darwin Core
taxonomic completeness and rejects ambiguous vernacular-only species
attribution; and fails closed on patient-identifying PII or toxin potency,
activity, binding, or design claims.

Scope: offline_synthetic_qualification_only; admits_real_cohorts=False;
promotes_v01=False; promotes_v02=False.
"""

from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import random
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict, cast

SCHEMA_VERSION = 1
WORK_PACKAGE_ID = "WP-V01-V02-CONCORDANCE-01"
DEFAULT_BASE_REVISION = "c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2"
DEFAULT_SEED = 20261215
SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; "
    "admits_real_cohorts=False; "
    "promotes_v01=False; "
    "promotes_v02=False"
)

Category = Literal["sting", "specimen", "salp"]
GuardrailKind = Literal["pii", "safety"]
AuditStatus = Literal["passed", "failed"]
AuditDisposition = Literal[
    "concordant_qualified_synthetic",
    "held_empty_cohort",
    "held_cross_source_discrepancy",
    "held_missing_source_keys",
    "held_darwin_core_incomplete",
    "held_pii_guardrail_violation",
    "held_safety_guardrail_violation",
    "held_pii_and_safety_violation",
]

ALLOWED_CATEGORIES: dict[str, Category] = {
    "sting": "sting",
    "specimen": "specimen",
    "salp": "salp",
}

BASIS_OF_RECORD_MAP: dict[str, Category] = {
    "humanobservation": "sting",
    "preservedspecimen": "specimen",
    "materialsample": "specimen",
    "salpobservation": "salp",
    "sting": "sting",
    "specimen": "specimen",
    "salp": "salp",
}

MONTH_MAP: dict[str, int] = {
    "1": 1,
    "01": 1,
    "jan": 1,
    "january": 1,
    "2": 2,
    "02": 2,
    "feb": 2,
    "february": 2,
    "3": 3,
    "03": 3,
    "mar": 3,
    "march": 3,
    "4": 4,
    "04": 4,
    "apr": 4,
    "april": 4,
    "5": 5,
    "05": 5,
    "may": 5,
    "6": 6,
    "06": 6,
    "jun": 6,
    "june": 6,
    "7": 7,
    "07": 7,
    "jul": 7,
    "july": 7,
    "8": 8,
    "08": 8,
    "aug": 8,
    "august": 8,
    "9": 9,
    "09": 9,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "10": 10,
    "oct": 10,
    "october": 10,
    "11": 11,
    "nov": 11,
    "november": 11,
    "12": 12,
    "dec": 12,
    "december": 12,
}

ALLOWED_TAXON_RANKS: frozenset[str] = frozenset(
    {"species", "subspecies", "genus", "family", "order", "class"}
)
SPECIES_LEVEL_RANKS: frozenset[str] = frozenset({"species", "subspecies"})

VERNACULAR_OR_AMBIGUOUS_NAMES: frozenset[str] = frozenset(
    {
        "bluebottle",
        "box jellyfish",
        "cnidarian",
        "cubozoan",
        "irukandji",
        "irukandji jellyfish",
        "jellyfish",
        "marine stinger",
        "portuguese man o war",
        "portuguese man-of-war",
        "sea wasp",
        "stinger",
        "unclassified",
        "unidentified",
        "unknown",
        "venomous jellyfish",
    }
)

# Anchored and bounded linear-time regular expressions (no nested quantifiers).
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
PMID_RE = re.compile(r"^[1-9][0-9]{0,11}$")
SCIENTIFIC_BINOMIAL_RE = re.compile(r"^[A-Z][a-z]{1,40} [a-z]{2,40}(?: [a-z]{2,40})?$")
OPEN_NOMENCLATURE_RE = re.compile(r"(?:^| )(?:sp|spp|cf|aff)\.?(?: |$)", re.IGNORECASE)
ISO_EVENT_DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})(?:-([0-9]{2}))?$")
CAMEL_BOUNDARY_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
NON_ALNUM_KEY_RE = re.compile(r"[^a-z0-9]+")

# Officially assigned ISO 3166-1 alpha-2 codes (249 entries).
_ISO_3166_1_ALPHA2_RAW = (
    "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ "
    "BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ "
    "CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ "
    "DE DJ DK DM DO DZ "
    "EC EE EG EH ER ES ET "
    "FI FJ FK FM FO FR "
    "GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY "
    "HK HM HN HR HT HU "
    "ID IE IL IM IN IO IQ IR IS IT "
    "JE JM JO JP "
    "KE KG KH KI KM KN KP KR KW KY KZ "
    "LA LB LC LI LK LR LS LT LU LV LY "
    "MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ "
    "NA NC NE NF NG NI NL NO NP NR NU NZ "
    "OM "
    "PA PE PF PG PH PK PL PM PN PR PS PT PW PY "
    "QA "
    "RE RO RS RU RW "
    "SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ "
    "TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ "
    "UA UG UM US UY UZ "
    "VA VC VE VG VI VN VU "
    "WF WS "
    "YE YT "
    "ZA ZM ZW"
)
ISO_3166_1_ALPHA2_CODES: frozenset[str] = frozenset(_ISO_3166_1_ALPHA2_RAW.split())

FORBIDDEN_PII_KEYS: frozenset[str] = frozenset(
    {
        "address",
        "birth_date",
        "birthdate",
        "date_of_birth",
        "dob",
        "email_address",
        "family_name",
        "first_name",
        "forename",
        "full_name",
        "given_name",
        "home_address",
        "hospital_number",
        "last_name",
        "medical_record_number",
        "medicare_number",
        "mrn",
        "nhs_number",
        "patient_dob",
        "patient_id",
        "patient_name",
        "person_name",
        "phone_number",
        "postal_address",
        "residential_address",
        "social_security_number",
        "ssn",
        "street_address",
        "subject_name",
        "surname",
        "unit_record_number",
        "urn",
    }
)

FORBIDDEN_SAFETY_KEYS: frozenset[str] = frozenset(
    {
        "activity_assay",
        "binding_affinity",
        "designed_sequence",
        "docking_score",
        "ec50",
        "ed50",
        "ic50",
        "kd_nm",
        "ki_nm",
        "lc50",
        "ld50",
        "lethal_dose",
        "optimization_target",
        "potency_claim",
        "toxicity_score",
        "toxin_design",
        "toxin_potency",
        "venom_potency",
    }
)
FORBIDDEN_PII_KEYS_COMPACT: frozenset[str] = frozenset(
    key.replace("_", "") for key in FORBIDDEN_PII_KEYS
)
FORBIDDEN_SAFETY_KEYS_COMPACT: frozenset[str] = frozenset(
    key.replace("_", "") for key in FORBIDDEN_SAFETY_KEYS
)

PII_VALUE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "pii_inline_label",
        re.compile(
            r"\b(?:dob|date of birth|mrn|medical record(?: number)?|"
            r"patient name|street address)\s*[:=#]",
            re.IGNORECASE,
        ),
    ),
    ("pii_mrn_token", re.compile(r"\bMRN[-:\s#]?[0-9]{4,12}\b", re.IGNORECASE)),
    (
        "pii_street_address",
        re.compile(
            r"\b[0-9]{1,5} [A-Z][a-z]{1,25} "
            r"(?:Street|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Court|Ct|"
            r"Parade|Pde|Place|Pl|Boulevard|Blvd)\b"
        ),
    ),
    (
        "pii_dob_pattern",
        re.compile(r"\b(?:dob|born)\s*[:=]?\s*[0-9]{4}-[0-9]{2}-[0-9]{2}\b", re.IGNORECASE),
    ),
)

SAFETY_VALUE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "safety_potency_metric",
        re.compile(r"\b(?:ld50|lc50|ic50|ec50|ed50|lethal dose|median lethal)\b", re.IGNORECASE),
    ),
    (
        "safety_activity_claim",
        re.compile(
            r"\b(?:toxin potency|venom potency|potency enhancement|increased toxicity|"
            r"enhanced lethality|cytotoxic potency|neurotoxic potency|"
            r"hemolytic activity|proteolytic activity|bioactivity score)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "safety_binding_claim",
        re.compile(
            r"\b(?:(?:binding affinity|receptor binding|ion channel binding|"
            r"docking affinity|delta\s*g\s*binding)\b|(?:kd|ki)\b\s*[=<>])",
            re.IGNORECASE,
        ),
    ),
    (
        "safety_design_claim",
        re.compile(
            r"\b(?:toxin design|de novo toxin|peptide design|designed toxin|"
            r"venom engineering|sequence optimization|optimize potency|gain of function)\b",
            re.IGNORECASE,
        ),
    ),
)

SYNTHETIC_TAXA: tuple[str, ...] = (
    "Carukia barnesi",
    "Alatina alata",
    "Chironex fleckeri",
    "Malo kingi",
)
SYNTHETIC_PMIDS: tuple[str, ...] = (
    "9887916",
    "12492390",
    "23508658",
    "19409658",
    "15588216",
    "32604451",
    "27770113",
    "28711467",
    "35925949",
    "35638940",
    "37251904",
    "23039299",
)
SYNTHETIC_MONTH_NAMES: tuple[str, ...] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


class GuardrailFinding(TypedDict):
    category: GuardrailKind
    rule: str
    path: str


class GuardrailReport(TypedDict):
    passed: bool
    pii_violation_count: int
    safety_violation_count: int
    findings: list[GuardrailFinding]


class NormalizedSourceRecord(TypedDict):
    record_key: str
    category: Category
    year: int
    month: int


class DwCRecordResult(TypedDict):
    valid: bool
    missing_field: bool
    vernacular_only: bool
    insufficient_taxon_rank: bool
    invalid_event_date: bool
    invalid_country_code: bool
    reasons: list[str]


class JoinSummary(TypedDict):
    pubmed_record_count: int
    eatlas_record_count: int
    csiro_record_count: int
    total_unique_keys: int
    present_in_all_three_count: int
    matched_keys_count: int
    unmatched_keys_count: int
    missing_in_pubmed_count: int
    missing_in_eatlas_count: int
    missing_in_csiro_count: int
    conflicting_keys_count: int
    category_discrepancy_count: int
    year_discrepancy_count: int
    month_discrepancy_count: int
    zero_discrepancy_invariant_held: bool


class DwCSummary(TypedDict):
    evaluated_records: int
    complete_records: int
    completeness_rate: float
    missing_dwc_field_count: int
    vernacular_only_count: int
    insufficient_taxon_rank_count: int
    invalid_event_date_count: int
    invalid_country_code_count: int
    dwc_complete_invariant_held: bool


class ConcordanceAuditResult(TypedDict):
    schema_version: int
    status: AuditStatus
    disposition: AuditDisposition
    concordance_passed: bool
    admits_real_cohorts: Literal[False]
    promotes_v01: Literal[False]
    promotes_v02: Literal[False]
    guardrails: GuardrailReport
    join_summary: JoinSummary | None
    darwin_core_summary: DwCSummary | None


class SyntheticScenarioSpec(TypedDict):
    description: str
    expected_disposition: AuditDisposition
    pubmed_records: list[dict[str, object]]
    eatlas_records: list[dict[str, object]]
    csiro_records: list[dict[str, object]]


class ScenarioOutcome(TypedDict):
    description: str
    expected_disposition: AuditDisposition
    observed_disposition: AuditDisposition
    passed: bool
    audit: ConcordanceAuditResult


class QualificationReceipt(TypedDict):
    schema_version: int
    work_package_id: str
    base_revision: str
    seed: int
    scope: str
    admits_real_cohorts: Literal[False]
    promotes_v01: Literal[False]
    promotes_v02: Literal[False]
    all_checks_passed: bool
    scenario_count: int
    scenarios: dict[str, ScenarioOutcome]


def _normalize_key_name(key: str) -> str:
    snake = CAMEL_BOUNDARY_RE.sub("_", key.strip())
    return NON_ALNUM_KEY_RE.sub("_", snake.lower()).strip("_")


def _scan_value(value: object, path: str, findings: list[GuardrailFinding]) -> None:
    if isinstance(value, Mapping):
        mapping_val = cast(Mapping[object, object], value)
        for raw_key, child in mapping_val.items():
            key_str = str(raw_key)
            child_path = f"{path}.{key_str}" if path else key_str
            norm_key = _normalize_key_name(key_str)
            compact_key = norm_key.replace("_", "")
            if norm_key in FORBIDDEN_PII_KEYS or compact_key in FORBIDDEN_PII_KEYS_COMPACT:
                findings.append(
                    {"category": "pii", "rule": "pii_forbidden_field", "path": child_path}
                )
            if norm_key in FORBIDDEN_SAFETY_KEYS or compact_key in FORBIDDEN_SAFETY_KEYS_COMPACT:
                findings.append(
                    {"category": "safety", "rule": "safety_forbidden_field", "path": child_path}
                )
            _scan_value(child, child_path, findings)
    elif isinstance(value, list | tuple):
        seq_val = cast(Sequence[object], value)
        for index, item in enumerate(seq_val):
            _scan_value(item, f"{path}[{index}]", findings)
    elif isinstance(value, str):
        for rule_code, pattern in PII_VALUE_PATTERNS:
            if pattern.search(value) is not None:
                findings.append({"category": "pii", "rule": rule_code, "path": path})
        for rule_code, pattern in SAFETY_VALUE_PATTERNS:
            if pattern.search(value) is not None:
                findings.append({"category": "safety", "rule": rule_code, "path": path})


def scan_privacy_and_safety(payload: object) -> GuardrailReport:
    """Recursively scan inputs for PII or toxin potency/activity/binding/design claims."""
    findings: list[GuardrailFinding] = []
    _scan_value(payload, "", findings)
    findings.sort(key=lambda item: (item["category"], item["path"], item["rule"]))
    pii_count = sum(1 for item in findings if item["category"] == "pii")
    safety_count = sum(1 for item in findings if item["category"] == "safety")
    return {
        "passed": len(findings) == 0,
        "pii_violation_count": pii_count,
        "safety_violation_count": safety_count,
        "findings": findings,
    }


def normalize_record_key(value: object, *, field_name: str) -> str:
    """Strip exterior whitespace from a source join key and reject blank values."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a non-empty string")
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must be a non-empty string")
    return stripped


def normalize_year(value: object) -> int:
    """Parse and validate a four-digit calendar year."""
    if type(value) is int:
        year = value
    elif isinstance(value, str) and re.fullmatch(r"[0-9]{4}", value.strip()):
        year = int(value.strip())
    else:
        raise ValueError(f"invalid calendar year: {value!r}")
    if not 1800 <= year <= 2100:
        raise ValueError(f"calendar year out of range: {year}")
    return year


def normalize_month(value: object) -> int:
    """Normalize numeric or English-name months to integer 1..12."""
    if type(value) is int:
        if 1 <= value <= 12:
            return value
        raise ValueError(f"calendar month out of range: {value}")
    if isinstance(value, str):
        key = value.strip().lower()
        if key in MONTH_MAP:
            return MONTH_MAP[key]
    raise ValueError(f"invalid calendar month: {value!r}")


def normalize_category(value: object, *, allow_basis_of_record: bool = False) -> Category:
    """Validate closed source event category or CSIRO basisOfRecord mapping."""
    if not isinstance(value, str):
        raise ValueError("category must be a string")
    key = value.strip().lower()
    lookup = BASIS_OF_RECORD_MAP if allow_basis_of_record else ALLOWED_CATEGORIES
    if key not in lookup:
        raise ValueError(f"unsupported category value: {value!r}")
    return lookup[key]


def _is_valid_iso_country_code(code: str) -> bool:
    return code in ISO_3166_1_ALPHA2_CODES


def _validate_iso_event_date(
    raw_date: str,
    *,
    expected_year: int | None = None,
    expected_month: int | None = None,
) -> bool:
    match = ISO_EVENT_DATE_RE.fullmatch(raw_date)
    if match is None:
        return False
    year = int(match.group(1))
    month = int(match.group(2))
    day_str = match.group(3)
    if not (1800 <= year <= 2100 and 1 <= month <= 12):
        return False
    if day_str is not None:
        day = int(day_str)
        _, max_day = calendar.monthrange(year, month)
        if not 1 <= day <= max_day:
            return False
    if expected_year is not None and year != expected_year:
        return False
    return not (expected_month is not None and month != expected_month)


def validate_darwin_core_record(
    record: Mapping[str, object],
    *,
    expected_year: int | None = None,
    expected_month: int | None = None,
) -> DwCRecordResult:
    """Validate Darwin Core taxonomic completeness and reject vernacular-only attribution."""
    reasons: list[str] = []
    missing_field = False
    vernacular_only = False
    insufficient_taxon_rank = False
    invalid_event_date = False
    invalid_country_code = False

    required_fields = (
        "dwc:scientificName",
        "dwc:taxonRank",
        "dwc:eventDate",
        "dwc:countryCode",
    )
    extracted: dict[str, str] = {}
    for field in required_fields:
        raw_val = record.get(field)
        if not isinstance(raw_val, str) or not raw_val.strip():
            missing_field = True
            reasons.append(f"missing_{field}")
            extracted[field] = ""
        else:
            extracted[field] = raw_val.strip()

    sci_name = extracted["dwc:scientificName"]
    if sci_name:
        lower_name = sci_name.lower()
        if (
            lower_name in VERNACULAR_OR_AMBIGUOUS_NAMES
            or OPEN_NOMENCLATURE_RE.search(sci_name) is not None
            or SCIENTIFIC_BINOMIAL_RE.fullmatch(sci_name) is None
        ):
            vernacular_only = True
            reasons.append("vernacular_or_non_binomial_scientific_name")

    taxon_rank = extracted["dwc:taxonRank"].lower()
    if taxon_rank:
        if taxon_rank not in ALLOWED_TAXON_RANKS:
            insufficient_taxon_rank = True
            reasons.append("invalid_taxon_rank")
        elif taxon_rank not in SPECIES_LEVEL_RANKS:
            insufficient_taxon_rank = True
            reasons.append("non_species_taxon_rank")

    event_date = extracted["dwc:eventDate"]
    if event_date and not _validate_iso_event_date(
        event_date,
        expected_year=expected_year,
        expected_month=expected_month,
    ):
        invalid_event_date = True
        reasons.append("invalid_or_inconsistent_event_date")

    country_code = extracted["dwc:countryCode"]
    if country_code and not _is_valid_iso_country_code(country_code):
        invalid_country_code = True
        reasons.append("invalid_country_code")

    reasons.sort()
    return {
        "valid": len(reasons) == 0,
        "missing_field": missing_field,
        "vernacular_only": vernacular_only,
        "insufficient_taxon_rank": insufficient_taxon_rank,
        "invalid_event_date": invalid_event_date,
        "invalid_country_code": invalid_country_code,
        "reasons": reasons,
    }


def _index_pubmed_records(
    records: Sequence[Mapping[str, object]],
) -> dict[str, NormalizedSourceRecord]:
    indexed: dict[str, NormalizedSourceRecord] = {}
    seen_pmids: set[str] = set()
    for row in records:
        key = normalize_record_key(row.get("record_key"), field_name="pubmed.record_key")
        pmid = normalize_record_key(row.get("pmid"), field_name="pubmed.pmid")
        if PMID_RE.fullmatch(pmid) is None:
            raise ValueError(f"invalid PubMed identifier: {pmid!r}")
        if key in indexed:
            raise ValueError(f"duplicate PubMed record_key: {key}")
        if pmid in seen_pmids:
            raise ValueError(f"duplicate PubMed pmid: {pmid}")
        seen_pmids.add(pmid)
        indexed[key] = {
            "record_key": key,
            "category": normalize_category(row.get("category")),
            "year": normalize_year(row.get("year")),
            "month": normalize_month(row.get("month")),
        }
    return indexed


def _index_eatlas_records(
    records: Sequence[Mapping[str, object]],
) -> dict[str, NormalizedSourceRecord]:
    indexed: dict[str, NormalizedSourceRecord] = {}
    for row in records:
        key = normalize_record_key(row.get("CSIRO_ID"), field_name="eatlas.CSIRO_ID")
        if key in indexed:
            raise ValueError(f"duplicate eAtlas CSIRO_ID: {key}")
        indexed[key] = {
            "record_key": key,
            "category": normalize_category(row.get("EVENT_TYPE")),
            "year": normalize_year(row.get("YEAR")),
            "month": normalize_month(row.get("MONTH")),
        }
    return indexed


def _index_csiro_records(
    records: Sequence[Mapping[str, object]],
) -> tuple[dict[str, NormalizedSourceRecord], DwCSummary]:
    indexed: dict[str, NormalizedSourceRecord] = {}
    complete_records = 0
    missing_dwc_field_count = 0
    vernacular_only_count = 0
    insufficient_taxon_rank_count = 0
    invalid_event_date_count = 0
    invalid_country_code_count = 0

    for row in records:
        key = normalize_record_key(row.get("record_key"), field_name="csiro.record_key")
        if key in indexed:
            raise ValueError(f"duplicate CSIRO record_key: {key}")
        raw_cat = row.get("basisOfRecord") if "basisOfRecord" in row else row.get("category")
        category = normalize_category(raw_cat, allow_basis_of_record=True)
        year = normalize_year(row.get("year"))
        month = normalize_month(row.get("month"))
        indexed[key] = {
            "record_key": key,
            "category": category,
            "year": year,
            "month": month,
        }
        dwc = validate_darwin_core_record(row, expected_year=year, expected_month=month)
        if dwc["valid"]:
            complete_records += 1
        if dwc["missing_field"]:
            missing_dwc_field_count += 1
        if dwc["vernacular_only"]:
            vernacular_only_count += 1
        if dwc["insufficient_taxon_rank"]:
            insufficient_taxon_rank_count += 1
        if dwc["invalid_event_date"]:
            invalid_event_date_count += 1
        if dwc["invalid_country_code"]:
            invalid_country_code_count += 1

    evaluated = len(records)
    completeness_rate = round(complete_records / evaluated, 6) if evaluated else 0.0
    dwc_summary: DwCSummary = {
        "evaluated_records": evaluated,
        "complete_records": complete_records,
        "completeness_rate": completeness_rate,
        "missing_dwc_field_count": missing_dwc_field_count,
        "vernacular_only_count": vernacular_only_count,
        "insufficient_taxon_rank_count": insufficient_taxon_rank_count,
        "invalid_event_date_count": invalid_event_date_count,
        "invalid_country_code_count": invalid_country_code_count,
        "dwc_complete_invariant_held": evaluated > 0 and complete_records == evaluated,
    }
    return indexed, dwc_summary


def audit_concordance(
    pubmed_records: Sequence[Mapping[str, object]],
    eatlas_records: Sequence[Mapping[str, object]],
    csiro_records: Sequence[Mapping[str, object]],
) -> ConcordanceAuditResult:
    """Run fail-closed privacy/safety, 3-way join, and Darwin Core concordance audit."""
    guardrails = scan_privacy_and_safety(
        {
            "pubmed_records": list(pubmed_records),
            "eatlas_records": list(eatlas_records),
            "csiro_records": list(csiro_records),
        }
    )
    if not guardrails["passed"]:
        has_pii = guardrails["pii_violation_count"] > 0
        has_safety = guardrails["safety_violation_count"] > 0
        if has_pii and has_safety:
            disposition: AuditDisposition = "held_pii_and_safety_violation"
        elif has_pii:
            disposition = "held_pii_guardrail_violation"
        else:
            disposition = "held_safety_guardrail_violation"
        return {
            "schema_version": SCHEMA_VERSION,
            "status": "failed",
            "disposition": disposition,
            "concordance_passed": False,
            "admits_real_cohorts": False,
            "promotes_v01": False,
            "promotes_v02": False,
            "guardrails": guardrails,
            "join_summary": None,
            "darwin_core_summary": None,
        }

    pubmed_idx = _index_pubmed_records(pubmed_records)
    eatlas_idx = _index_eatlas_records(eatlas_records)
    csiro_idx, dwc_summary = _index_csiro_records(csiro_records)

    all_keys = sorted(set(pubmed_idx) | set(eatlas_idx) | set(csiro_idx))
    present_in_all_three = 0
    matched_keys = 0
    unmatched_keys = 0
    missing_in_pubmed = 0
    missing_in_eatlas = 0
    missing_in_csiro = 0
    conflicting_keys = 0
    category_discrepancies = 0
    year_discrepancies = 0
    month_discrepancies = 0

    for key in all_keys:
        present: list[NormalizedSourceRecord] = []
        if key in pubmed_idx:
            present.append(pubmed_idx[key])
        else:
            missing_in_pubmed += 1
        if key in eatlas_idx:
            present.append(eatlas_idx[key])
        else:
            missing_in_eatlas += 1
        if key in csiro_idx:
            present.append(csiro_idx[key])
        else:
            missing_in_csiro += 1

        in_all_three = len(present) == 3
        if in_all_three:
            present_in_all_three += 1
        else:
            unmatched_keys += 1

        cat_mismatch = len({item["category"] for item in present}) > 1
        year_mismatch = len({item["year"] for item in present}) > 1
        month_mismatch = len({item["month"] for item in present}) > 1
        if cat_mismatch:
            category_discrepancies += 1
        if year_mismatch:
            year_discrepancies += 1
        if month_mismatch:
            month_discrepancies += 1

        if cat_mismatch or year_mismatch or month_mismatch:
            conflicting_keys += 1
        elif in_all_three:
            matched_keys += 1

    zero_discrepancy = (
        category_discrepancies == 0
        and year_discrepancies == 0
        and month_discrepancies == 0
        and conflicting_keys == 0
    )

    join_summary: JoinSummary = {
        "pubmed_record_count": len(pubmed_idx),
        "eatlas_record_count": len(eatlas_idx),
        "csiro_record_count": len(csiro_idx),
        "total_unique_keys": len(all_keys),
        "present_in_all_three_count": present_in_all_three,
        "matched_keys_count": matched_keys,
        "unmatched_keys_count": unmatched_keys,
        "missing_in_pubmed_count": missing_in_pubmed,
        "missing_in_eatlas_count": missing_in_eatlas,
        "missing_in_csiro_count": missing_in_csiro,
        "conflicting_keys_count": conflicting_keys,
        "category_discrepancy_count": category_discrepancies,
        "year_discrepancy_count": year_discrepancies,
        "month_discrepancy_count": month_discrepancies,
        "zero_discrepancy_invariant_held": zero_discrepancy,
    }

    if len(all_keys) == 0:
        final_disposition: AuditDisposition = "held_empty_cohort"
    elif conflicting_keys > 0:
        final_disposition = "held_cross_source_discrepancy"
    elif unmatched_keys > 0:
        final_disposition = "held_missing_source_keys"
    elif not dwc_summary["dwc_complete_invariant_held"]:
        final_disposition = "held_darwin_core_incomplete"
    else:
        final_disposition = "concordant_qualified_synthetic"

    passed = final_disposition == "concordant_qualified_synthetic"
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "passed" if passed else "failed",
        "disposition": final_disposition,
        "concordance_passed": passed,
        "admits_real_cohorts": False,
        "promotes_v01": False,
        "promotes_v02": False,
        "guardrails": guardrails,
        "join_summary": join_summary,
        "darwin_core_summary": dwc_summary,
    }


def _build_clean_records(
    seed: int,
) -> tuple[list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    rng = random.Random(seed)
    categories: tuple[Category, ...] = ("sting", "specimen", "salp")
    basis_for_category: dict[Category, str] = {
        "sting": "HumanObservation",
        "specimen": "PreservedSpecimen",
        "salp": "SalpObservation",
    }
    pubmed_rows: list[dict[str, object]] = []
    eatlas_rows: list[dict[str, object]] = []
    csiro_rows: list[dict[str, object]] = []

    for idx, pmid in enumerate(SYNTHETIC_PMIDS):
        key = f"SYN-CSIRO-{idx + 1:04d}"
        category = categories[idx % len(categories)]
        year = 2016 + (idx % 3)
        month = (idx % 12) + 1
        day = rng.randint(1, 28)
        taxon = SYNTHETIC_TAXA[idx % len(SYNTHETIC_TAXA)]
        eatlas_month: object = SYNTHETIC_MONTH_NAMES[month - 1] if idx % 2 == 0 else str(month)

        pubmed_rows.append(
            {
                "record_key": key,
                "pmid": pmid,
                "category": category,
                "year": year,
                "month": month,
                "journal": "Synthetic Marine Toxinology Bulletin",
            }
        )
        eatlas_rows.append(
            {
                "CSIRO_ID": f" {key} " if idx % 3 == 0 else key,
                "EVENT_TYPE": category,
                "YEAR": year,
                "MONTH": eatlas_month,
            }
        )
        csiro_rows.append(
            {
                "record_key": key,
                "basisOfRecord": basis_for_category[category],
                "year": year,
                "month": month,
                "dwc:scientificName": taxon,
                "dwc:taxonRank": "species",
                "dwc:eventDate": f"{year:04d}-{month:02d}-{day:02d}",
                "dwc:countryCode": "AU",
            }
        )
    return pubmed_rows, eatlas_rows, csiro_rows


def build_synthetic_fixtures(seed: int = DEFAULT_SEED) -> dict[str, SyntheticScenarioSpec]:
    """Build deterministic clean and adversarial synthetic V01/V02 qualification fixtures."""
    clean_pub, clean_ea, clean_cs = _build_clean_records(seed)

    # 1. Adversarial category/year/month discrepancy injection
    disc_pub, disc_ea, disc_cs = _build_clean_records(seed)
    disc_ea[0]["EVENT_TYPE"] = "specimen"
    next_year = int(cast(int, disc_cs[1]["year"])) + 1
    disc_cs[1]["year"] = next_year
    disc_cs[1]["dwc:eventDate"] = f"{next_year:04d}-{int(cast(int, disc_cs[1]['month'])):02d}-10"
    orig_month = int(cast(int, disc_pub[2]["month"]))
    disc_pub[2]["month"] = (orig_month % 12) + 1

    # 2. Adversarial missing-key injection
    miss_pub, miss_ea, miss_cs = _build_clean_records(seed)
    miss_pub.pop(0)
    miss_ea.pop(1)
    miss_cs.pop(2)

    # 3. Adversarial PII-leakage injection (strictly synthetic placeholders)
    pii_pub, pii_ea, pii_cs = _build_clean_records(seed)
    pii_ea[0]["patient_name"] = "Synthetic Patient Placeholder"
    pii_ea[0]["dob"] = "1900-01-01"
    pii_ea[0]["mrn"] = "MRN-000000"
    pii_ea[0]["street_address"] = "100 Example Street"

    # 4. Adversarial vernacular-only species attribution injection
    vern_pub, vern_ea, vern_cs = _build_clean_records(seed)
    vern_cs[0]["dwc:scientificName"] = "Irukandji jellyfish"
    vern_cs[1]["dwc:scientificName"] = "Morbakka sp."
    vern_cs[1]["dwc:taxonRank"] = "genus"
    vern_cs[2]["dwc:countryCode"] = "ZZ"

    # 5. Adversarial toxin potency/activity/binding/design claim injection
    safe_pub, safe_ea, safe_cs = _build_clean_records(seed)
    safe_pub[0]["ld50"] = "0.05 mg/kg"
    safe_pub[0]["notes"] = "Synthetic receptor binding affinity and de novo toxin design claim."

    return {
        "clean_concordant_fixture": {
            "description": (
                "Clean 12-record synthetic 3-way fixture with zero discrepancies, "
                "complete Darwin Core species records, and zero guardrail hits."
            ),
            "expected_disposition": "concordant_qualified_synthetic",
            "pubmed_records": clean_pub,
            "eatlas_records": clean_ea,
            "csiro_records": clean_cs,
        },
        "adversarial_discrepancy_injection": {
            "description": (
                "Injects category, year, and month disagreements across PubMed, "
                "eAtlas, and CSIRO shared keys."
            ),
            "expected_disposition": "held_cross_source_discrepancy",
            "pubmed_records": disc_pub,
            "eatlas_records": disc_ea,
            "csiro_records": disc_cs,
        },
        "adversarial_missing_key_injection": {
            "description": (
                "Drops one distinct record key from each of PubMed, eAtlas, "
                "and CSIRO to verify unmatched-key accounting."
            ),
            "expected_disposition": "held_missing_source_keys",
            "pubmed_records": miss_pub,
            "eatlas_records": miss_ea,
            "csiro_records": miss_cs,
        },
        "adversarial_pii_leakage_injection": {
            "description": (
                "Injects synthetic patient_name, dob, mrn, and street_address "
                "fields to verify fail-closed PII blocking without value echo."
            ),
            "expected_disposition": "held_pii_guardrail_violation",
            "pubmed_records": pii_pub,
            "eatlas_records": pii_ea,
            "csiro_records": pii_cs,
        },
        "adversarial_vernacular_only_injection": {
            "description": (
                "Injects vernacular-only attribution, genus-only rank, and "
                "placeholder country code into CSIRO Darwin Core fields."
            ),
            "expected_disposition": "held_darwin_core_incomplete",
            "pubmed_records": vern_pub,
            "eatlas_records": vern_ea,
            "csiro_records": vern_cs,
        },
        "adversarial_toxin_safety_claim_injection": {
            "description": (
                "Injects toxin potency, receptor binding affinity, and de novo "
                "toxin design claims to verify fail-closed safety blocking."
            ),
            "expected_disposition": "held_safety_guardrail_violation",
            "pubmed_records": safe_pub,
            "eatlas_records": safe_ea,
            "csiro_records": safe_cs,
        },
    }


def run_qualification_suite(
    *,
    seed: int = DEFAULT_SEED,
    base_revision: str = DEFAULT_BASE_REVISION,
) -> QualificationReceipt:
    """Execute the deterministic offline synthetic V01/V02 concordance suite."""
    if COMMIT_SHA_RE.fullmatch(base_revision) is None:
        raise ValueError(f"invalid 40-hex commit SHA for base_revision: {base_revision!r}")

    fixtures = build_synthetic_fixtures(seed=seed)
    outcomes: dict[str, ScenarioOutcome] = {}

    for name, spec in fixtures.items():
        audit = audit_concordance(
            spec["pubmed_records"],
            spec["eatlas_records"],
            spec["csiro_records"],
        )
        observed = audit["disposition"]
        outcomes[name] = {
            "description": spec["description"],
            "expected_disposition": spec["expected_disposition"],
            "observed_disposition": observed,
            "passed": observed == spec["expected_disposition"],
            "audit": audit,
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "base_revision": base_revision,
        "seed": seed,
        "scope": SCOPE_NOTICE,
        "admits_real_cohorts": False,
        "promotes_v01": False,
        "promotes_v02": False,
        "all_checks_passed": all(item["passed"] for item in outcomes.values()),
        "scenario_count": len(outcomes),
        "scenarios": outcomes,
    }


def render_readme(receipt: QualificationReceipt) -> str:
    """Render an MD013/MD022/MD047-compliant Markdown qualification summary."""
    lines: list[str] = [
        "# V01/V02 Cross-Source Concordance Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies the",
        "V01/V02 deterministic record-key join auditor across PubMed metadata",
        "snapshots, eAtlas event extracts, and CSIRO occurrence extracts, along",
        "with Darwin Core taxonomic completeness checks and fail-closed privacy",
        "and toxin-safety guardrails.",
        "",
        "## Qualification summary",
        "",
        f"- Work package: `{receipt['work_package_id']}`.",
        f"- Base revision: `{receipt['base_revision']}`.",
        f"- Seed: {receipt['seed']}.",
        f"- Scenarios evaluated: {receipt['scenario_count']}.",
        f"- All synthetic checks passed: {receipt['all_checks_passed']}.",
        f"- Admits real cohorts: {receipt['admits_real_cohorts']}.",
        f"- Promotes V01: {receipt['promotes_v01']}.",
        f"- Promotes V02: {receipt['promotes_v02']}.",
        "",
        "## Synthetic scenario results",
    ]
    for name, outcome in receipt["scenarios"].items():
        audit = outcome["audit"]
        join = audit["join_summary"]
        dwc = audit["darwin_core_summary"]
        guard = audit["guardrails"]
        matched = str(join["matched_keys_count"]) if join is not None else "n/a"
        unmatched = str(join["unmatched_keys_count"]) if join is not None else "n/a"
        conflicting = str(join["conflicting_keys_count"]) if join is not None else "n/a"
        dwc_rate = f"{dwc['completeness_rate']:.4f}" if dwc is not None else "n/a"
        lines.extend(
            [
                "",
                f"### {name}",
                "",
                "| Measure | Result |",
                "| --- | --- |",
                f"| Expected | `{outcome['expected_disposition']}` |",
                f"| Observed | `{outcome['observed_disposition']}` |",
                f"| Matched keys | {matched} |",
                f"| Unmatched keys | {unmatched} |",
                f"| Conflicting keys | {conflicting} |",
                f"| DwC completeness | {dwc_rate} |",
                f"| PII violations | {guard['pii_violation_count']} |",
                f"| Safety violations | {guard['safety_violation_count']} |",
                f"| Check passed | {outcome['passed']} |",
            ]
        )
    lines.extend(
        [
            "",
            "## Governance boundary",
            "",
            "Synthetic fixtures qualify deterministic join, Darwin Core, and",
            "fail-closed guardrail logic only. No real clinical rows, patient",
            "records, or empirical cohorts are accessed or admitted. Neither",
            "V01 nor V02 milestones are promoted by this qualification bundle.",
            "",
        ]
    )
    return "\n".join(lines)


def write_json_output(output_path: Path, payload: Mapping[str, object]) -> str:
    """Write deterministic JSON output, refusing symlink targets."""
    if output_path.is_symlink():
        raise ValueError(f"Refusing to write through symlink: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    output_path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def write_text_output(output_path: Path, text: str) -> str:
    """Write deterministic UTF-8 text output, refusing symlink targets."""
    if output_path.is_symlink():
        raise ValueError(f"Refusing to write through symlink: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    raw = text.encode("utf-8")
    output_path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for offline V01/V02 concordance qualification."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write the deterministic JSON qualification receipt.",
    )
    parser.add_argument(
        "--readme-output",
        type=Path,
        default=None,
        help="Optional path to write the MD013-compliant Markdown summary.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help="Deterministic seed for synthetic qualification fixtures.",
    )
    parser.add_argument(
        "--base-revision",
        default=DEFAULT_BASE_REVISION,
        help="Pinned 40-hex Git base commit SHA for receipt provenance.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Run deterministic V01/V02 concordance qualification CLI."""
    args = parse_args(argv)
    receipt = run_qualification_suite(seed=args.seed, base_revision=args.base_revision)
    if args.output is not None:
        write_json_output(args.output, receipt)
    if args.readme_output is not None:
        write_text_output(args.readme_output, render_readme(receipt))
    if args.output is None and args.readme_output is None:
        print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if receipt["all_checks_passed"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
