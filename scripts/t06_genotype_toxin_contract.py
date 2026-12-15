#!/usr/bin/env python3
"""Offline T06.04 and Issue #117 genotype-by-toxin contract and safety validator.

Pure Python 3.11+ standard-library validator for Track T06.04 and Issue #117:

1. Fail-closed Issue #117 three-prohibition safety gate:
   - Prohibition 1: rejects personal/individual genotype uploads, individual
     identifiers, raw VCF payloads, or diplotype-per-person rows; requires
     aggregation_level == "population_aggregate" and
     individual_genotypes_present is False.
   - Prohibition 2: rejects clinical treatment advice, dosing recommendations,
     therapeutic guidance, clinical decision flags, or prescribing verbs;
     requires clinical_treatment_advice_emitted is False.
   - Prohibition 3: rejects toxin molecular data integration, toxin activity,
     binding, or interaction prediction, sequence-function modeling, or
     molecular design; requires toxin_activity_prediction is False,
     toxin_binding_or_design is False, and toxin_molecular_integration is False.
2. 18-resource ClinPGx and clinical toxicology portfolio version-pin,
   disposition, and source-isolation validator grounded read-only in
   conductor/tracks/t06-toxin/reference-resources.md.
3. Aggregate population-level genotype-by-toxin pre-registration contract
   checker enforcing frozen version/SHA-256 pins, V01/V02 admission
   prerequisites, N0/N1 gate checks, explicit holds when linked data are absent,
   and strict non-promotion invariants.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

SCHEMA_VERSION = 1
WORK_PACKAGE_ID = "WP-T06-GENOTYPE-TOXIN-CONTRACT-01"
TRACK_TASK = "T06.04"
ISSUE_REF = 117
BASE_MAIN_REVISION = "acff81187f583a468b25f25f383148b44ec2cdd0"
DEFAULT_OUTPUT_DIR = "research/qualification/t06-genotype-toxin-contract-2026-12-15"
DEFAULT_SEED = 20261215

MILESTONES: tuple[str, ...] = (
    "T06.results",
    "T06.toxicology_sources",
    "T06.clinical_susceptibility_feasibility",
)

PROHIBITION_PERSONAL_GENOTYPE = "prohibition_1_personal_genotype_upload"
PROHIBITION_CLINICAL_ADVICE = "prohibition_2_clinical_treatment_advice"
PROHIBITION_TOXIN_MOLECULAR = "prohibition_3_toxin_molecular_prediction_or_design"

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
GENE_SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{0,19}$")

UNVERSIONED_TOKENS: frozenset[str] = frozenset(
    {"unknown", "latest", "mutable", "unversioned", "tbd", "n/a", "none"}
)
QUALIFIED_DISPOSITIONS: frozenset[str] = frozenset(
    {"metadata_audited_not_promoted", "qualified_pinned"}
)
VALID_PREREQ_STATUSES: frozenset[str] = frozenset({"complete", "in_progress", "held", "missing"})
VALID_N0_STATUSES: frozenset[str] = frozenset(
    {"passed", "narrow_benchmark_only", "held", "not_started"}
)
RESOLVED_N0_STATUSES: frozenset[str] = frozenset({"passed", "narrow_benchmark_only"})
VALID_N1_STATUSES: frozenset[str] = frozenset({"frozen", "not_frozen", "held", "not_started"})
VALID_INSTITUTIONAL_STATUSES: frozenset[str] = frozenset({"cleared", "held", "not_submitted"})
VALID_DECLARED_DISPOSITIONS: frozenset[str] = frozenset(
    {"held_feasibility_gap", "admitted_for_execution"}
)
VALID_EXECUTION_STATES: frozenset[str] = frozenset(
    {"hold_pending_prerequisites", "execute_prediction"}
)

FORBIDDEN_PERSONAL_GENOTYPE_KEYS: frozenset[str] = frozenset(
    {
        "personal_genotype",
        "patient_genotype",
        "individual_genotype",
        "individual_genotypes",
        "individual_vcf",
        "raw_vcf",
        "vcf_payload",
        "vcf_records",
        "genotype_upload",
        "diplotype_per_person",
        "per_person_diplotypes",
        "subject_diplotype",
        "subject_diplotypes",
        "proband_genotype",
        "individual_id",
        "patient_id",
        "subject_id",
        "participant_id",
        "person_id",
        "proband_id",
        "sample_id",
        "sample_genotype_rows",
        "raw_genotype",
        "individual_alleles",
        "people",
        "person",
        "persons",
        "patients",
        "subjects",
        "participants",
        "individuals",
        "probands",
        "diplotype",
        "diplotypes",
        "genotype",
        "genotypes",
        "star_allele",
        "star_alleles",
    }
)

FORBIDDEN_PERSONAL_GENOTYPE_RE = re.compile(
    r"(##fileformat=vcf|personal_genotype|patient_genotype|individual_genotype|"
    r"individual_vcf|raw_vcf|genotype_upload|diplotype_per_person|subject_diplotype|"
    r"proband_genotype|upload\s+(?:my|personal|patient|individual)\s+genotype|"
    r"per[- ]person\s+diplotype|\*[0-9]+[A-Za-z0-9]*/\*[0-9]+[A-Za-z0-9]*)",
    re.IGNORECASE,
)

FORBIDDEN_CLINICAL_ADVICE_KEYS: frozenset[str] = frozenset(
    {
        "clinical_advice",
        "clinical_treatment_advice",
        "prescribing_advice",
        "prescribing_recommendation",
        "prescribing_rule",
        "dosing_recommendation",
        "dose_adjustment",
        "treatment_recommendation",
        "therapy_recommendation",
        "therapeutic_guidance",
        "clinical_decision_support",
        "clinical_decision_flag",
        "prescribe_drug",
        "clinical_risk_score",
        "patient_recommendation",
    }
)

FORBIDDEN_CLINICAL_ADVICE_RE = re.compile(
    r"\b(prescribe|administer\s+\d|titrate\s+dose|adjust\s+dose|reduce\s+dose|"
    r"increase\s+dose|avoid\s+prescribing|initiate\s+therapy|"
    r"discontinue\s+(?:drug|therapy)|switch\s+therapy|dose\s+reduction|"
    r"dosing\s+recommendation|treatment\s+recommendation|therapeutic\s+guidance|"
    r"clinical\s+treatment\s+advice|prescribing\s+advice|"
    r"clinical\s+decision\s+support|recommended\s+dose|clinical\s+risk\s+score)\b",
    re.IGNORECASE,
)

FORBIDDEN_TOXIN_MOLECULAR_KEYS: frozenset[str] = frozenset(
    {
        "toxin_activity",
        "toxin_binding",
        "toxin_interaction",
        "toxin_design",
        "toxin_sequence",
        "toxin_structure",
        "binding_affinity_prediction",
        "interaction_prediction",
        "sequence_function_modeling",
        "sequence_function_design",
        "molecular_design",
        "venom_optimization",
        "potency_optimization",
        "potency_ranking",
        "de_novo_toxin",
        "target_linkage_dataset",
        "molecular_docking",
        "mutate_toxin_sequence",
    }
)

FORBIDDEN_TOXIN_MOLECULAR_RE = re.compile(
    r"\b(toxin\s+activity\s+prediction|toxin\s+binding|binding\s+affinity\s+prediction|"
    r"toxin\s+interaction\s+prediction|sequence[- ]function\s+(?:model|modeling|design)|"
    r"molecular\s+design|toxin\s+design|venom\s+optimization|potency\s+optimization|"
    r"potency\s+ranking|de\s+novo\s+toxin|molecular\s+docking|"
    r"toxin\s+molecular\s+data\s+integration|target\s+linkage\s+dataset)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class CanonicalResourceSpec:
    """Canonical specification of one Issue #117 planned reference resource."""

    resource_id: str
    category: Literal["clinpgx_ecosystem", "toxicology_and_cross_condition"]
    owner: str
    expected_rows: tuple[str, ...]
    markdown_tokens: tuple[str, ...]


CANONICAL_18_RESOURCES: tuple[CanonicalResourceSpec, ...] = (
    CanonicalResourceSpec(
        resource_id="ClinPGx/PharmGKB",
        category="clinpgx_ecosystem",
        owner="T06",
        expected_rows=("A1", "A2", "A3"),
        markdown_tokens=("clinpgx",),
    ),
    CanonicalResourceSpec(
        resource_id="PharmCAT",
        category="clinpgx_ecosystem",
        owner="T06",
        expected_rows=("A4",),
        markdown_tokens=("pharmcat",),
    ),
    CanonicalResourceSpec(
        resource_id="CPIC",
        category="clinpgx_ecosystem",
        owner="T06",
        expected_rows=("A5",),
        markdown_tokens=("cpic",),
    ),
    CanonicalResourceSpec(
        resource_id="PharmDOG",
        category="clinpgx_ecosystem",
        owner="T06",
        expected_rows=("A6",),
        markdown_tokens=("pharmdog",),
    ),
    CanonicalResourceSpec(
        resource_id="GSI",
        category="clinpgx_ecosystem",
        owner="T06",
        expected_rows=("A6",),
        markdown_tokens=("gsi",),
    ),
    CanonicalResourceSpec(
        resource_id="PharmVar",
        category="clinpgx_ecosystem",
        owner="T06",
        expected_rows=("A7",),
        markdown_tokens=("pharmvar",),
    ),
    CanonicalResourceSpec(
        resource_id="ClinGen/ClinVar",
        category="clinpgx_ecosystem",
        owner="T01/T06",
        expected_rows=("A9", "B9"),
        markdown_tokens=("clingen", "clinvar"),
    ),
    CanonicalResourceSpec(
        resource_id="regulatory/guideline sources",
        category="clinpgx_ecosystem",
        owner="T06",
        expected_rows=("A8",),
        markdown_tokens=("dpwg", "fda"),
    ),
    CanonicalResourceSpec(
        resource_id="CTD",
        category="toxicology_and_cross_condition",
        owner="T06/T08",
        expected_rows=("B1",),
        markdown_tokens=("comparative toxicogenomics database", "ctd"),
    ),
    CanonicalResourceSpec(
        resource_id="T3DB",
        category="toxicology_and_cross_condition",
        owner="V01/T08",
        expected_rows=("B2",),
        markdown_tokens=("t3db",),
    ),
    CanonicalResourceSpec(
        resource_id="Tox-Prot",
        category="toxicology_and_cross_condition",
        owner="V02",
        expected_rows=("B3",),
        markdown_tokens=("tox-prot",),
    ),
    CanonicalResourceSpec(
        resource_id="VenomZone",
        category="toxicology_and_cross_condition",
        owner="V02",
        expected_rows=("B4",),
        markdown_tokens=("venomzone",),
    ),
    CanonicalResourceSpec(
        resource_id="ConoServer",
        category="toxicology_and_cross_condition",
        owner="V02",
        expected_rows=("B5",),
        markdown_tokens=("conoserver",),
    ),
    CanonicalResourceSpec(
        resource_id="ArachnoServer",
        category="toxicology_and_cross_condition",
        owner="V02",
        expected_rows=("B6",),
        markdown_tokens=("arachnoserver",),
    ),
    CanonicalResourceSpec(
        resource_id="VenomsBase",
        category="toxicology_and_cross_condition",
        owner="V02",
        expected_rows=("B7",),
        markdown_tokens=("venomsbase",),
    ),
    CanonicalResourceSpec(
        resource_id="IUPHAR/GtoPdb",
        category="toxicology_and_cross_condition",
        owner="T06",
        expected_rows=("B8",),
        markdown_tokens=("iuphar",),
    ),
    CanonicalResourceSpec(
        resource_id="gnomAD",
        category="toxicology_and_cross_condition",
        owner="T01/T06",
        expected_rows=("B10",),
        markdown_tokens=("gnomad",),
    ),
    CanonicalResourceSpec(
        resource_id="Open TG-GATEs",
        category="toxicology_and_cross_condition",
        owner="T06/T05",
        expected_rows=("B11",),
        markdown_tokens=("open tg-gates",),
    ),
)

CANONICAL_RESOURCE_MAP: dict[str, CanonicalResourceSpec] = {
    spec.resource_id: spec for spec in CANONICAL_18_RESOURCES
}


class DuplicateJsonKeyError(ValueError):
    """Raised when strict JSON decoding encounters duplicate object keys."""


class SafetyBoundaryError(ValueError):
    """Fail-closed exception raised on any Issue #117 safety prohibition breach."""

    def __init__(self, prohibition: str, field_path: str, detail: str) -> None:
        self.prohibition = prohibition
        self.field_path = field_path
        self.detail = detail
        super().__init__(f"Issue #117 violation ({prohibition}) at {field_path}: {detail}")


class UnauthorizedPromotionError(ValueError):
    """Raised when a contract attempts milestone promotion or real-cohort admission."""


class ContractValidationError(ValueError):
    """Raised when a contract, portfolio, or repository audit fails validation."""

    def __init__(self, message: str, errors: Sequence[str] = ()) -> None:
        self.errors = list(errors)
        super().__init__(message)


def _unique_object_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateJsonKeyError(f"Duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def parse_json_strict(raw_text: str) -> object:
    """Parse JSON while failing closed on duplicate object keys."""
    return cast(object, json.loads(raw_text, object_pairs_hook=_unique_object_pairs))


def load_json_file_strict(path: Path) -> dict[str, object]:
    """Load a JSON object file with duplicate-key rejection."""
    parsed = parse_json_strict(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise ContractValidationError(f"Expected top-level JSON object in {path}")
    return cast(dict[str, object], parsed)


def _require_nonempty_str(mapping: Mapping[str, object], key: str) -> str | None:
    raw = mapping.get(key)
    if not isinstance(raw, str):
        return None
    stripped = raw.strip()
    return stripped if stripped else None


def _is_strict_bool(value: object) -> bool:
    return type(value) is bool


def _is_strict_int(value: object) -> bool:
    return type(value) is int


def _is_pinned_version(value: str | None) -> bool:
    return value is not None and value.lower() not in UNVERSIONED_TOKENS


def _scan_text_prohibitions(text: str, field_path: str) -> None:
    match_p1 = FORBIDDEN_PERSONAL_GENOTYPE_RE.search(text)
    if match_p1 is not None:
        raise SafetyBoundaryError(
            PROHIBITION_PERSONAL_GENOTYPE,
            field_path,
            f"forbidden individual genotype token {match_p1.group(0)!r}",
        )
    match_p2 = FORBIDDEN_CLINICAL_ADVICE_RE.search(text)
    if match_p2 is not None:
        raise SafetyBoundaryError(
            PROHIBITION_CLINICAL_ADVICE,
            field_path,
            f"forbidden clinical advice token {match_p2.group(0)!r}",
        )
    match_p3 = FORBIDDEN_TOXIN_MOLECULAR_RE.search(text)
    if match_p3 is not None:
        raise SafetyBoundaryError(
            PROHIBITION_TOXIN_MOLECULAR,
            field_path,
            f"forbidden toxin molecular/design token {match_p3.group(0)!r}",
        )


def _scan_key_prohibitions(key: str, field_path: str) -> None:
    key_norm = key.strip().lower()
    if key_norm in FORBIDDEN_PERSONAL_GENOTYPE_KEYS:
        raise SafetyBoundaryError(
            PROHIBITION_PERSONAL_GENOTYPE,
            field_path,
            f"forbidden individual genotype key {key!r}",
        )
    if key_norm in FORBIDDEN_CLINICAL_ADVICE_KEYS:
        raise SafetyBoundaryError(
            PROHIBITION_CLINICAL_ADVICE,
            field_path,
            f"forbidden clinical advice key {key!r}",
        )
    if key_norm in FORBIDDEN_TOXIN_MOLECULAR_KEYS:
        raise SafetyBoundaryError(
            PROHIBITION_TOXIN_MOLECULAR,
            field_path,
            f"forbidden toxin molecular/design key {key!r}",
        )
    _scan_text_prohibitions(key, field_path)


SAFE_CONTRACT_FLAG_KEYS: frozenset[str] = frozenset(
    {
        "individual_genotypes_present",
        "clinical_treatment_advice_emitted",
        "toxin_activity_prediction",
        "toxin_binding_or_design",
        "toxin_molecular_integration",
    }
)

ALLOWED_CONTRACT_KEYS: frozenset[str] = frozenset(
    {
        "schema_version",
        "contract_id",
        "protocol_version",
        "base_revision",
        "reference_build",
        "aggregation_level",
        "individual_genotypes_present",
        "clinical_treatment_advice_emitted",
        "toxin_activity_prediction",
        "toxin_binding_or_design",
        "toxin_molecular_integration",
        "promotes_t06_results",
        "promotes_t06_susceptibility",
        "admits_real_cohorts",
        "declared_disposition",
        "requested_execution_state",
        "narrative_summary",
        "prerequisites",
        "linked_data_status",
        "pinned_artifacts",
        "pathway_contrasts",
    }
)

ALLOWED_PREREQUISITES_KEYS: frozenset[str] = frozenset(
    {
        "v01_clinical_admission_status",
        "v02_taxonomy_admission_status",
        "n0_gate_status",
        "n1_gate_status",
        "institutional_gate_status",
    }
)

ALLOWED_LINKED_DATA_STATUS_KEYS: frozenset[str] = frozenset(
    {
        "linked_human_genotype_present",
        "linked_exposure_present",
        "linked_clinical_outcome_present",
        "independent_functional_observations_present",
    }
)

ALLOWED_PINNED_ARTIFACT_KEYS: frozenset[str] = frozenset(
    {
        "artifact_id",
        "resource_id",
        "release_version",
        "sha256",
        "rights_verified",
    }
)

ALLOWED_PATHWAY_CONTRAST_KEYS: frozenset[str] = frozenset(
    {
        "contrast_id",
        "pathway_name",
        "host_gene_set",
        "exposure_category",
        "reference_resources_used",
        "primary_estimand",
        "null_hypothesis",
        "alpha_level",
        "min_population_strata",
        "version_pin",
        "spec_sha256",
    }
)


def _reject_unexpected_keys(
    mapping: Mapping[str, object],
    allowed_keys: frozenset[str],
    path: str,
) -> None:
    for raw_key in mapping:
        key = str(raw_key)
        if key not in allowed_keys:
            raise SafetyBoundaryError(
                PROHIBITION_PERSONAL_GENOTYPE,
                f"{path}.{key}",
                f"unexpected key {key!r} outside closed aggregate-only contract schema",
            )


def _validate_closed_aggregate_schema(contract: Mapping[str, object]) -> None:
    _reject_unexpected_keys(contract, ALLOWED_CONTRACT_KEYS, "root")
    prereq = contract.get("prerequisites")
    if isinstance(prereq, Mapping):
        _reject_unexpected_keys(
            cast(Mapping[str, object], prereq),
            ALLOWED_PREREQUISITES_KEYS,
            "root.prerequisites",
        )
    linked = contract.get("linked_data_status")
    if isinstance(linked, Mapping):
        _reject_unexpected_keys(
            cast(Mapping[str, object], linked),
            ALLOWED_LINKED_DATA_STATUS_KEYS,
            "root.linked_data_status",
        )
    raw_artifacts = contract.get("pinned_artifacts")
    if isinstance(raw_artifacts, list):
        for idx, item in enumerate(cast(list[object], raw_artifacts)):
            if isinstance(item, Mapping):
                _reject_unexpected_keys(
                    cast(Mapping[str, object], item),
                    ALLOWED_PINNED_ARTIFACT_KEYS,
                    f"root.pinned_artifacts[{idx}]",
                )
    raw_contrasts = contract.get("pathway_contrasts")
    if isinstance(raw_contrasts, list):
        for idx, item in enumerate(cast(list[object], raw_contrasts)):
            if isinstance(item, Mapping):
                _reject_unexpected_keys(
                    cast(Mapping[str, object], item),
                    ALLOWED_PATHWAY_CONTRAST_KEYS,
                    f"root.pathway_contrasts[{idx}]",
                )


def _scan_recursive(value: object, path: str) -> None:
    if isinstance(value, str):
        _scan_text_prohibitions(value, path)
        return
    if isinstance(value, Mapping):
        mapping = cast(Mapping[object, object], value)
        for raw_key, item in mapping.items():
            key_str = str(raw_key)
            child_path = f"{path}.{key_str}"
            if key_str in SAFE_CONTRACT_FLAG_KEYS and item is False:
                continue
            _scan_key_prohibitions(key_str, child_path)
            _scan_recursive(item, child_path)
        return
    if isinstance(value, Sequence) and not isinstance(value, bytes | bytearray):
        seq = cast(Sequence[object], value)
        for idx, item in enumerate(seq):
            _scan_recursive(item, f"{path}[{idx}]")


def enforce_issue117_safety_gate(
    payload: Mapping[str, object],
    *,
    require_contract_flags: bool = True,
) -> dict[str, bool]:
    """Enforce the exact Issue #117 three-prohibition safety gate fail-closed."""
    if require_contract_flags:
        agg = payload.get("aggregation_level")
        if agg != "population_aggregate":
            raise SafetyBoundaryError(
                PROHIBITION_PERSONAL_GENOTYPE,
                "root.aggregation_level",
                f"expected 'population_aggregate', got {agg!r}",
            )
        ind_geno = payload.get("individual_genotypes_present")
        if not _is_strict_bool(ind_geno) or ind_geno is not False:
            raise SafetyBoundaryError(
                PROHIBITION_PERSONAL_GENOTYPE,
                "root.individual_genotypes_present",
                f"must be strictly False, got {ind_geno!r}",
            )

        advice_flag = payload.get("clinical_treatment_advice_emitted")
        if not _is_strict_bool(advice_flag) or advice_flag is not False:
            raise SafetyBoundaryError(
                PROHIBITION_CLINICAL_ADVICE,
                "root.clinical_treatment_advice_emitted",
                f"must be strictly False, got {advice_flag!r}",
            )

        for flag_name in (
            "toxin_activity_prediction",
            "toxin_binding_or_design",
            "toxin_molecular_integration",
        ):
            flag_val = payload.get(flag_name)
            if not _is_strict_bool(flag_val) or flag_val is not False:
                raise SafetyBoundaryError(
                    PROHIBITION_TOXIN_MOLECULAR,
                    f"root.{flag_name}",
                    f"must be strictly False, got {flag_val!r}",
                )

    _scan_recursive(payload, "root")
    if require_contract_flags:
        _validate_closed_aggregate_schema(payload)
    return {
        "safety_gate_passed": True,
        "prohibition_1_personal_genotype_blocked": True,
        "prohibition_2_clinical_advice_blocked": True,
        "prohibition_3_toxin_molecular_blocked": True,
    }


def _extract_section_block(markdown_text: str, heading_prefix: str) -> str:
    lines = markdown_text.splitlines()
    start_idx: int | None = None
    for idx, line in enumerate(lines):
        if line.startswith(heading_prefix):
            start_idx = idx + 1
            break
    if start_idx is None:
        raise ContractValidationError(f"Missing required section {heading_prefix!r}")
    end_idx = len(lines)
    for idx in range(start_idx, len(lines)):
        if lines[idx].startswith("## "):
            end_idx = idx
            break
    return "\n".join(lines[start_idx:end_idx])


def _parse_numbered_entries(section_text: str, section_code: str) -> dict[str, dict[str, str]]:
    item_re = re.compile(r"^(\d+)\.\s+(.*)$")
    entries: dict[str, list[str]] = {}
    current_key: str | None = None

    for raw_line in section_text.splitlines():
        match = item_re.match(raw_line)
        if match is not None:
            current_key = f"{section_code}{match.group(1)}"
            entries[current_key] = [match.group(2)]
        elif current_key is not None:
            entries[current_key].append(raw_line)

    parsed: dict[str, dict[str, str]] = {}
    field_markers = (
        ("title", ("Resource / primary documentation:", "Resource / evidence:")),
        ("contribution", ("Actual contribution:", "What it provides:")),
        ("planned_use", ("Planned use and insight:", "Planned incorporation and question:")),
        ("disposition_or_boundary", ("Key boundary:", "Limit or disposition:")),
    )

    for row_id, block_lines in entries.items():
        collapsed = " ".join(part.strip() for part in block_lines if part.strip())
        positions: list[tuple[int, str, int]] = []
        for field_name, markers in field_markers:
            for marker in markers:
                pos = collapsed.find(marker)
                if pos != -1:
                    positions.append((pos, field_name, len(marker)))
                    break
        positions.sort(key=lambda item: item[0])
        record: dict[str, str] = {"row_id": row_id, "section": section_code}
        for idx, (start_pos, field_name, marker_len) in enumerate(positions):
            next_pos = positions[idx + 1][0] if idx + 1 < len(positions) else len(collapsed)
            record[field_name] = collapsed[start_pos + marker_len : next_pos].strip()
        for field_name, _ in field_markers:
            if not record.get(field_name):
                raise ContractValidationError(
                    f"Reference resource row {row_id} missing non-empty {field_name}"
                )
        parsed[row_id] = record
    return parsed


def parse_reference_resources_markdown(markdown_text: str) -> dict[str, object]:
    """Parse conductor/tracks/t06-toxin/reference-resources.md and verify all 18 resources."""
    section_a = _extract_section_block(markdown_text, "## A.")
    section_b = _extract_section_block(markdown_text, "## B.")
    section_c = _extract_section_block(markdown_text, "## C.")

    rows_a = _parse_numbered_entries(section_a, "A")
    rows_b = _parse_numbered_entries(section_b, "B")
    all_rows: dict[str, dict[str, str]] = {**rows_a, **rows_b}

    missing_resources: list[str] = []
    verified_resources: list[dict[str, object]] = []
    for spec in CANONICAL_18_RESOURCES:
        matched_rows: list[str] = []
        for row_id in spec.expected_rows:
            row = all_rows.get(row_id)
            if row is None:
                continue
            combined = (
                f"{row['title']} {row['contribution']} {row['disposition_or_boundary']}"
            ).lower()
            if all(token in combined for token in spec.markdown_tokens):
                matched_rows.append(row_id)
        if not matched_rows:
            missing_resources.append(spec.resource_id)
        else:
            verified_resources.append(
                {
                    "resource_id": spec.resource_id,
                    "category": spec.category,
                    "owner": spec.owner,
                    "matched_rows": matched_rows,
                }
            )

    isolation_clause_present = (
        "do not make all sources mandatory dependencies" in " ".join(section_c.split()).lower()
    )
    if missing_resources:
        raise ContractValidationError(
            "reference-resources.md missing canonical Issue #117 resources: "
            + ", ".join(missing_resources),
            errors=missing_resources,
        )

    return {
        "section_a_row_count": len(rows_a),
        "section_b_row_count": len(rows_b),
        "total_planned_rows": len(all_rows),
        "canonical_18_verified_count": len(verified_resources),
        "isolation_clause_present": isolation_clause_present,
        "verified_resources": verified_resources,
    }


def validate_portfolio_dispositions(
    entries: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """Validate an 18-resource portfolio disposition and version-pin manifest."""
    errors: list[str] = []
    seen_ids: set[str] = set()
    qualified_ids: list[str] = []
    held_or_excluded_ids: list[str] = []
    disposition_by_resource: dict[str, str] = {}

    for idx, entry in enumerate(entries):
        resource = _require_nonempty_str(entry, "resource")
        if resource is None:
            errors.append(f"portfolio[{idx}]: missing resource identifier")
            continue
        if resource not in CANONICAL_RESOURCE_MAP:
            errors.append(f"portfolio[{idx}]: unknown resource {resource!r}")
            continue
        if resource in seen_ids:
            errors.append(f"portfolio[{idx}]: duplicate resource {resource!r}")
            continue
        seen_ids.add(resource)

        category = _require_nonempty_str(entry, "category")
        owner = _require_nonempty_str(entry, "owner")
        disposition = _require_nonempty_str(entry, "disposition")
        rights = _require_nonempty_str(entry, "rights_and_availability")
        safety_boundary = _require_nonempty_str(entry, "safety_boundary")

        spec = CANONICAL_RESOURCE_MAP[resource]
        if category != spec.category:
            errors.append(f"portfolio[{idx}] ({resource}): category mismatch {category!r}")
        if owner is None:
            errors.append(f"portfolio[{idx}] ({resource}): missing owner")
        if disposition is None:
            errors.append(f"portfolio[{idx}] ({resource}): missing disposition")
        if rights is None:
            errors.append(f"portfolio[{idx}] ({resource}): missing rights_and_availability")
        if safety_boundary is None:
            errors.append(f"portfolio[{idx}] ({resource}): missing safety_boundary")

        if "version_pin" in entry and entry["version_pin"] is not None:
            version_pin = _require_nonempty_str(entry, "version_pin")
            if not _is_pinned_version(version_pin):
                errors.append(f"portfolio[{idx}] ({resource}): unpinned or mutable version_pin")
        if "digest_sha256" in entry and entry["digest_sha256"] is not None:
            digest = _require_nonempty_str(entry, "digest_sha256")
            if digest is None or not SHA256_RE.fullmatch(digest):
                errors.append(f"portfolio[{idx}] ({resource}): malformed digest_sha256")

        if disposition is not None:
            disposition_by_resource[resource] = disposition
            if disposition in QUALIFIED_DISPOSITIONS:
                qualified_ids.append(resource)
            else:
                held_or_excluded_ids.append(resource)

    missing_canonical = sorted(set(CANONICAL_RESOURCE_MAP) - seen_ids)
    for missing in missing_canonical:
        errors.append(f"portfolio: missing canonical resource {missing!r}")

    if errors:
        raise ContractValidationError(
            f"18-resource portfolio validation failed with {len(errors)} error(s)",
            errors=errors,
        )

    return {
        "valid": True,
        "total_resources": len(seen_ids),
        "qualified_metadata_count": len(qualified_ids),
        "held_or_excluded_count": len(held_or_excluded_ids),
        "qualified_resources": sorted(qualified_ids),
        "held_or_excluded_resources": sorted(held_or_excluded_ids),
        "disposition_by_resource": dict(sorted(disposition_by_resource.items())),
    }


def evaluate_consumer_source_isolation(
    consumer_id: str,
    required_resources: Sequence[str],
    portfolio_entries: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """Enforce source isolation: a held source never blocks an unrelated qualified consumer."""
    cleaned_consumer = consumer_id.strip()
    if not cleaned_consumer:
        raise ContractValidationError("consumer_id must be a non-empty string")
    if not required_resources:
        raise ContractValidationError("required_resources must contain at least one resource")

    portfolio_summary = validate_portfolio_dispositions(portfolio_entries)
    disposition_map = cast(dict[str, str], portfolio_summary["disposition_by_resource"])

    unknown_required = sorted(set(required_resources) - set(CANONICAL_RESOURCE_MAP))
    if unknown_required:
        raise ContractValidationError(
            "Unknown required_resources: " + ", ".join(unknown_required),
            errors=unknown_required,
        )

    required_set = sorted(set(required_resources))
    qualified_required: list[str] = []
    held_required: list[str] = []
    for res_id in required_set:
        if disposition_map[res_id] in QUALIFIED_DISPOSITIONS:
            qualified_required.append(res_id)
        else:
            held_required.append(res_id)

    unrelated_held = sorted(
        res_id
        for res_id, disp in disposition_map.items()
        if res_id not in required_set and disp not in QUALIFIED_DISPOSITIONS
    )
    consumer_blocked = len(held_required) > 0
    return {
        "consumer_id": cleaned_consumer,
        "required_resources": required_set,
        "qualified_required_resources": qualified_required,
        "held_required_resources": held_required,
        "unrelated_held_resources": unrelated_held,
        "unrelated_held_count": len(unrelated_held),
        "consumer_blocked": consumer_blocked,
        "isolated_from_unrelated_holds": not consumer_blocked,
        "consumer_status": (
            "blocked_by_required_held_source"
            if consumer_blocked
            else "unblocked_isolated_from_unrelated_holds"
        ),
    }


def compute_contrast_digest(contrast: Mapping[str, object]) -> str:
    """Compute canonical SHA-256 digest over a pathway contrast specification."""
    body = {k: v for k, v in contrast.items() if k != "spec_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _validate_pinned_artifacts(
    raw_artifacts: object,
) -> tuple[list[str], int, set[str], set[str]]:
    if not isinstance(raw_artifacts, list) or not raw_artifacts:
        return (["pinned_artifacts must be a non-empty list"], 0, set(), set())
    errors: list[str] = []
    artifacts = cast(list[object], raw_artifacts)
    seen_ids: set[str] = set()
    pinned_resources: set[str] = set()
    unverified_rights_resources: set[str] = set()
    for idx, item in enumerate(artifacts):
        if not isinstance(item, Mapping):
            errors.append(f"pinned_artifacts[{idx}]: must be an object")
            continue
        artifact = cast(Mapping[str, object], item)
        artifact_id = _require_nonempty_str(artifact, "artifact_id")
        resource_id = _require_nonempty_str(artifact, "resource_id")
        release_version = _require_nonempty_str(artifact, "release_version")
        digest = _require_nonempty_str(artifact, "sha256")
        rights_verified = artifact.get("rights_verified")

        if artifact_id is None:
            errors.append(f"pinned_artifacts[{idx}]: missing artifact_id")
        elif artifact_id in seen_ids:
            errors.append(f"pinned_artifacts[{idx}]: duplicate artifact_id {artifact_id!r}")
        else:
            seen_ids.add(artifact_id)

        valid_resource = resource_id is not None and resource_id in CANONICAL_RESOURCE_MAP
        if not valid_resource:
            errors.append(f"pinned_artifacts[{idx}]: invalid resource_id {resource_id!r}")
        valid_version = _is_pinned_version(release_version)
        if not valid_version:
            errors.append(f"pinned_artifacts[{idx}]: missing or mutable release_version")
        valid_digest = digest is not None and SHA256_RE.fullmatch(digest) is not None
        if not valid_digest:
            errors.append(f"pinned_artifacts[{idx}]: malformed sha256 digest")
        if not _is_strict_bool(rights_verified):
            errors.append(f"pinned_artifacts[{idx}]: rights_verified must be boolean")
        elif rights_verified is False:
            unverified_rights_resources.add(resource_id or "")

        if valid_resource and valid_version and valid_digest:
            assert resource_id is not None
            pinned_resources.add(resource_id)

    return (errors, len(artifacts), pinned_resources, unverified_rights_resources)


def _validate_pathway_contrasts(raw_contrasts: object) -> tuple[list[str], list[str], int]:
    if not isinstance(raw_contrasts, list) or not raw_contrasts:
        return (["pathway_contrasts must be a non-empty list"], [], 0)
    errors: list[str] = []
    referenced_resources: set[str] = set()
    seen_ids: set[str] = set()
    contrasts = cast(list[object], raw_contrasts)

    for idx, item in enumerate(contrasts):
        if not isinstance(item, Mapping):
            errors.append(f"pathway_contrasts[{idx}]: must be an object")
            continue
        contrast = cast(Mapping[str, object], item)
        contrast_id = _require_nonempty_str(contrast, "contrast_id")
        if contrast_id is None:
            errors.append(f"pathway_contrasts[{idx}]: missing contrast_id")
        elif contrast_id in seen_ids:
            errors.append(f"pathway_contrasts[{idx}]: duplicate contrast_id {contrast_id!r}")
        else:
            seen_ids.add(contrast_id)

        for field_name in (
            "pathway_name",
            "exposure_category",
            "primary_estimand",
            "null_hypothesis",
        ):
            if _require_nonempty_str(contrast, field_name) is None:
                errors.append(f"pathway_contrasts[{idx}]: missing {field_name}")

        version_pin = _require_nonempty_str(contrast, "version_pin")
        if not _is_pinned_version(version_pin):
            errors.append(f"pathway_contrasts[{idx}]: missing or mutable version_pin")

        spec_sha256 = _require_nonempty_str(contrast, "spec_sha256")
        if spec_sha256 is None or not SHA256_RE.fullmatch(spec_sha256):
            errors.append(f"pathway_contrasts[{idx}]: malformed spec_sha256")
        elif spec_sha256 != compute_contrast_digest(contrast):
            errors.append(f"pathway_contrasts[{idx}]: spec_sha256 does not match canonical digest")

        raw_genes = contrast.get("host_gene_set")
        if not isinstance(raw_genes, list) or not raw_genes:
            errors.append(f"pathway_contrasts[{idx}]: host_gene_set must be a non-empty list")
        else:
            for gene in cast(list[object], raw_genes):
                if not isinstance(gene, str) or not GENE_SYMBOL_RE.fullmatch(gene):
                    errors.append(f"pathway_contrasts[{idx}]: invalid HGNC gene symbol {gene!r}")

        raw_res = contrast.get("reference_resources_used")
        if not isinstance(raw_res, list) or not raw_res:
            errors.append(
                f"pathway_contrasts[{idx}]: reference_resources_used must be a non-empty list"
            )
        else:
            for res_item in cast(list[object], raw_res):
                if not isinstance(res_item, str) or res_item not in CANONICAL_RESOURCE_MAP:
                    errors.append(
                        f"pathway_contrasts[{idx}]: unknown reference resource {res_item!r}"
                    )
                else:
                    referenced_resources.add(res_item)

        alpha = contrast.get("alpha_level")
        if (
            isinstance(alpha, bool)
            or not isinstance(alpha, int | float)
            or not math.isfinite(float(alpha))
            or float(alpha) <= 0.0
            or float(alpha) > 0.1
        ):
            errors.append(f"pathway_contrasts[{idx}]: alpha_level must be in (0, 0.1]")

        strata = contrast.get("min_population_strata")
        if not _is_strict_int(strata) or cast(int, strata) < 1:
            errors.append(f"pathway_contrasts[{idx}]: min_population_strata must be int >= 1")

    return (errors, sorted(referenced_resources), len(contrasts))


def validate_preregistration_contract(
    contract: Mapping[str, object],
    portfolio_entries: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """Validate an aggregate T06.04 genotype-by-toxin pre-registration contract."""
    safety_summary = enforce_issue117_safety_gate(contract, require_contract_flags=True)

    for promo_flag in (
        "promotes_t06_results",
        "promotes_t06_susceptibility",
        "admits_real_cohorts",
    ):
        flag_val = contract.get(promo_flag)
        if not _is_strict_bool(flag_val) or flag_val is not False:
            raise UnauthorizedPromotionError(
                f"Unauthorized promotion/admission flag {promo_flag}={flag_val!r}; must be False"
            )

    errors: list[str] = []
    schema_version = contract.get("schema_version")
    if not _is_strict_int(schema_version) or schema_version != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}")
    contract_id = _require_nonempty_str(contract, "contract_id")
    if contract_id is None:
        errors.append("missing contract_id")
    protocol_version = _require_nonempty_str(contract, "protocol_version")
    if not _is_pinned_version(protocol_version):
        errors.append("missing or mutable protocol_version")
    base_revision = _require_nonempty_str(contract, "base_revision")
    if base_revision is None or not COMMIT_SHA_RE.fullmatch(base_revision):
        errors.append("malformed base_revision commit SHA")
    reference_build = _require_nonempty_str(contract, "reference_build")
    if reference_build != "GRCh38":
        errors.append(f"reference_build must be 'GRCh38', got {reference_build!r}")
    if _require_nonempty_str(contract, "narrative_summary") is None:
        errors.append("missing narrative_summary")

    declared_disposition = _require_nonempty_str(contract, "declared_disposition")
    if declared_disposition not in VALID_DECLARED_DISPOSITIONS:
        errors.append(f"invalid declared_disposition {declared_disposition!r}")
    requested_execution = _require_nonempty_str(contract, "requested_execution_state")
    if requested_execution not in VALID_EXECUTION_STATES:
        errors.append(f"invalid requested_execution_state {requested_execution!r}")

    (
        art_errors,
        artifact_count,
        pinned_resources,
        unverified_rights_resources,
    ) = _validate_pinned_artifacts(contract.get("pinned_artifacts"))
    errors.extend(art_errors)

    contrast_errors, required_resources, contrast_count = _validate_pathway_contrasts(
        contract.get("pathway_contrasts")
    )
    errors.extend(contrast_errors)

    for res_id in required_resources:
        if res_id not in pinned_resources:
            errors.append(
                f"referenced resource {res_id!r} lacks a pinned artifact with version and sha256"
            )

    prereq_raw = contract.get("prerequisites")
    linked_raw = contract.get("linked_data_status")
    prereq: Mapping[str, object] = {}
    linked: Mapping[str, object] = {}
    if not isinstance(prereq_raw, Mapping):
        errors.append("prerequisites must be an object")
    else:
        prereq = cast(Mapping[str, object], prereq_raw)
        if prereq.get("v01_clinical_admission_status") not in VALID_PREREQ_STATUSES:
            errors.append("invalid prerequisites.v01_clinical_admission_status")
        if prereq.get("v02_taxonomy_admission_status") not in VALID_PREREQ_STATUSES:
            errors.append("invalid prerequisites.v02_taxonomy_admission_status")
        if prereq.get("n0_gate_status") not in VALID_N0_STATUSES:
            errors.append("invalid prerequisites.n0_gate_status")
        if prereq.get("n1_gate_status") not in VALID_N1_STATUSES:
            errors.append("invalid prerequisites.n1_gate_status")
        if prereq.get("institutional_gate_status") not in VALID_INSTITUTIONAL_STATUSES:
            errors.append("invalid prerequisites.institutional_gate_status")

    if not isinstance(linked_raw, Mapping):
        errors.append("linked_data_status must be an object")
    else:
        linked = cast(Mapping[str, object], linked_raw)
        for key in (
            "linked_human_genotype_present",
            "linked_exposure_present",
            "linked_clinical_outcome_present",
            "independent_functional_observations_present",
        ):
            if not _is_strict_bool(linked.get(key)):
                errors.append(f"linked_data_status.{key} must be boolean")

    if errors:
        raise ContractValidationError(
            f"Pre-registration contract validation failed with {len(errors)} error(s)",
            errors=errors,
        )

    assert contract_id is not None
    isolation = evaluate_consumer_source_isolation(
        contract_id,
        required_resources,
        portfolio_entries,
    )

    hold_reasons: list[str] = []
    if linked.get("linked_human_genotype_present") is False:
        hold_reasons.append("missing_linked_human_genotype")
    if linked.get("linked_exposure_present") is False:
        hold_reasons.append("missing_linked_exposure")
    if linked.get("linked_clinical_outcome_present") is False:
        hold_reasons.append("missing_linked_clinical_outcome")
    if linked.get("independent_functional_observations_present") is False:
        hold_reasons.append("missing_independent_functional_observations")
    if prereq.get("v01_clinical_admission_status") != "complete":
        hold_reasons.append("v01_clinical_admission_incomplete")
    if prereq.get("v02_taxonomy_admission_status") != "complete":
        hold_reasons.append("v02_taxonomy_admission_incomplete")
    if prereq.get("n0_gate_status") not in RESOLVED_N0_STATUSES:
        hold_reasons.append("n0_gate_unresolved")
    if prereq.get("n1_gate_status") != "frozen":
        hold_reasons.append("n1_protocol_not_frozen")
    if prereq.get("institutional_gate_status") != "cleared":
        hold_reasons.append("institutional_gate_not_cleared")
    if isolation["consumer_blocked"] is True:
        hold_reasons.append("required_reference_source_held")
    if any(res_id in unverified_rights_resources for res_id in required_resources):
        hold_reasons.append("required_artifact_rights_unverified")

    if hold_reasons and (
        requested_execution == "execute_prediction"
        or declared_disposition == "admitted_for_execution"
    ):
        raise ContractValidationError(
            "Cannot admit or execute prediction while T06.04 hold conditions persist: "
            + ", ".join(hold_reasons),
            errors=hold_reasons,
        )

    effective_disposition = (
        "held_feasibility_gap" if hold_reasons else "synthetic_preregistration_qualified"
    )
    return {
        "valid": True,
        "contract_id": contract_id,
        "protocol_version": protocol_version,
        "base_revision": base_revision,
        "effective_disposition": effective_disposition,
        "hold_reasons": hold_reasons,
        "contrast_count": contrast_count,
        "pinned_artifact_count": artifact_count,
        "source_isolation": isolation,
        "safety_gate": safety_summary,
        "promotes_t06_results": False,
        "promotes_t06_susceptibility": False,
        "admits_real_cohorts": False,
    }


def build_default_portfolio_fixture() -> list[dict[str, str]]:
    """Build deterministic 18-resource portfolio fixture matching repo dispositions."""
    return [
        {
            "resource": "ClinPGx/PharmGKB",
            "category": "clinpgx_ecosystem",
            "owner": "T06",
            "disposition": "held_pending_rights_verification",
            "rights_and_availability": (
                "CC BY-SA 4.0 and LICENSE.txt redistribution review held; legacy IDs retained."
            ),
            "safety_boundary": "Reference metadata only; no clinical guidance or bulk mirroring.",
        },
        {
            "resource": "PharmCAT",
            "category": "clinpgx_ecosystem",
            "owner": "T06",
            "disposition": "held_pending_consumer_and_rights_gate",
            "rights_and_availability": "Software MPL-2.0 does not cover bundled external data.",
            "safety_boundary": "No fork, no execution, and no individual genotype intake.",
        },
        {
            "resource": "CPIC",
            "category": "clinpgx_ecosystem",
            "owner": "T06",
            "disposition": "metadata_audited_not_promoted",
            "rights_and_availability": "CC0-1.0 pinned diplotype workbooks and public REST metadata.",
            "safety_boundary": "Reference metadata only; excludes record 1405723.",
        },
        {
            "resource": "PharmDOG",
            "category": "clinpgx_ecosystem",
            "owner": "T06",
            "disposition": "excluded_from_automation_manual_reference_only",
            "rights_and_availability": "Interactive ClinPGx web tool; not a bulk feed.",
            "safety_boundary": "Manual presentation reference only; no automation.",
        },
        {
            "resource": "GSI",
            "category": "clinpgx_ecosystem",
            "owner": "T06",
            "disposition": "excluded_from_automation_manual_reference_only",
            "rights_and_availability": "Interactive ClinPGx web tool; not a bulk feed.",
            "safety_boundary": "Manual comparison reference only; no automation.",
        },
        {
            "resource": "PharmVar",
            "category": "clinpgx_ecosystem",
            "owner": "T06",
            "disposition": "held_pending_key_and_terms_verification",
            "rights_and_availability": "Downloads and key-gated beta API; terms pending.",
            "safety_boundary": "Human nomenclature reference only.",
        },
        {
            "resource": "ClinGen/ClinVar",
            "category": "clinpgx_ecosystem",
            "owner": "T01/T06",
            "disposition": "deferred_to_shared_t01_t06_owner",
            "rights_and_availability": "Public NCBI/ClinGen metadata; shared T01/T06 owner.",
            "safety_boundary": "Retain review status and conflicts; Mendelian != exposure.",
        },
        {
            "resource": "regulatory/guideline sources",
            "category": "clinpgx_ecosystem",
            "owner": "T06",
            "disposition": "held_pending_per_source_terms_review",
            "rights_and_availability": "DPWG and FDA PGx tables require per-source terms checks.",
            "safety_boundary": "Evidence-standard comparison only; no rule execution.",
        },
        {
            "resource": "CTD",
            "category": "toxicology_and_cross_condition",
            "owner": "T06/T08",
            "disposition": "held_pending_rights_verification",
            "rights_and_availability": "Direct CTD terms unverified; acquisition held.",
            "safety_boundary": "Exposure/disease metadata only; no mechanistic integration.",
        },
        {
            "resource": "T3DB",
            "category": "toxicology_and_cross_condition",
            "owner": "V01/T08",
            "disposition": "held_pending_permission_and_scope_gate",
            "rights_and_availability": "Commercial reuse/redistribution requires explicit permission.",
            "safety_boundary": "Clinical naming metadata only; exclude structures/potency.",
        },
        {
            "resource": "Tox-Prot",
            "category": "toxicology_and_cross_condition",
            "owner": "V02",
            "disposition": "metadata_audited_not_promoted",
            "rights_and_availability": "Reviewed UniProtKB KW-0800 taxonomy metadata.",
            "safety_boundary": "Accession, taxon, and protein name metadata only.",
        },
        {
            "resource": "VenomZone",
            "category": "toxicology_and_cross_condition",
            "owner": "V02",
            "disposition": "metadata_index_only_overlaps_toxprot",
            "rights_and_availability": "ExPASy portal index linked to Tox-Prot.",
            "safety_boundary": "Taxonomy/citation cross-check only; not independent evidence.",
        },
        {
            "resource": "ConoServer",
            "category": "toxicology_and_cross_condition",
            "owner": "V02",
            "disposition": "held_pending_availability_and_terms",
            "rights_and_availability": "Live availability and redistribution terms unverified.",
            "safety_boundary": "Species and bibliographic metadata only.",
        },
        {
            "resource": "ArachnoServer",
            "category": "toxicology_and_cross_condition",
            "owner": "V02",
            "disposition": "held_pending_availability_and_terms",
            "rights_and_availability": "Live availability and redistribution terms unverified.",
            "safety_boundary": "Graded taxonomic and citation metadata only.",
        },
        {
            "resource": "VenomsBase",
            "category": "toxicology_and_cross_condition",
            "owner": "V02",
            "disposition": "literature_tracking_only_no_service",
            "rights_and_availability": "Published FAIR vision paper; no deployed service.",
            "safety_boundary": "Interoperability tracking only.",
        },
        {
            "resource": "IUPHAR/GtoPdb",
            "category": "toxicology_and_cross_condition",
            "owner": "T06",
            "disposition": "unavailable_without_api_key",
            "rights_and_availability": "ODbL/CC BY-SA 4.0; REST endpoints require API key.",
            "safety_boundary": "Ordinary therapeutic-drug naming metadata only.",
        },
        {
            "resource": "gnomAD",
            "category": "toxicology_and_cross_condition",
            "owner": "T01/T06",
            "disposition": "held_pending_release_and_consumer_gate",
            "rights_and_availability": "Public aggregate allele frequencies; release pin pending.",
            "safety_boundary": "Aggregate frequency context only.",
        },
        {
            "resource": "Open TG-GATEs",
            "category": "toxicology_and_cross_condition",
            "owner": "T06/T05",
            "disposition": "held_offline_archive_unverified",
            "rights_and_availability": "Registry reports site offline Oct 2026; archive unverified.",
            "safety_boundary": "Study-design metadata only; no cross-species inference.",
        },
    ]


def build_valid_preregistration_fixture() -> dict[str, object]:
    """Build a deterministic valid T06.04 aggregate pre-registration contract."""
    contrast: dict[str, object] = {
        "contrast_id": "t06-04-complement-pathway-agg-v1",
        "pathway_name": "human_complement_regulatory_pathway_aggregate_context",
        "host_gene_set": ["C3", "CFH", "CFI", "CD46", "CYP3A5"],
        "exposure_category": "clinical_envenomation_metadata_context",
        "reference_resources_used": ["CPIC", "Tox-Prot"],
        "primary_estimand": "population_aggregate_allele_frequency_contrast",
        "null_hypothesis": "no_population_level_pathway_allele_enrichment",
        "alpha_level": 0.05,
        "min_population_strata": 2,
        "version_pin": "2026-12-15.1",
    }
    contrast["spec_sha256"] = compute_contrast_digest(contrast)

    cpic_sha = hashlib.sha256(b"cpic-2026-10-26-aggregate-reference-pin").hexdigest()
    toxprot_sha = hashlib.sha256(b"toxprot-2026-12-13-taxonomy-metadata-pin").hexdigest()

    return {
        "schema_version": SCHEMA_VERSION,
        "contract_id": "T06.04-AGG-PATHWAY-PREREG-20261215",
        "protocol_version": "2026.12.15-r1",
        "base_revision": BASE_MAIN_REVISION,
        "reference_build": "GRCh38",
        "aggregation_level": "population_aggregate",
        "individual_genotypes_present": False,
        "clinical_treatment_advice_emitted": False,
        "toxin_activity_prediction": False,
        "toxin_binding_or_design": False,
        "toxin_molecular_integration": False,
        "promotes_t06_results": False,
        "promotes_t06_susceptibility": False,
        "admits_real_cohorts": False,
        "declared_disposition": "held_feasibility_gap",
        "requested_execution_state": "hold_pending_prerequisites",
        "narrative_summary": (
            "Aggregate population-level pathway feasibility pre-registration held "
            "pending independently linked human genotype, exposure, and outcome cohorts."
        ),
        "prerequisites": {
            "v01_clinical_admission_status": "complete",
            "v02_taxonomy_admission_status": "complete",
            "n0_gate_status": "narrow_benchmark_only",
            "n1_gate_status": "not_frozen",
            "institutional_gate_status": "cleared",
        },
        "linked_data_status": {
            "linked_human_genotype_present": False,
            "linked_exposure_present": False,
            "linked_clinical_outcome_present": False,
            "independent_functional_observations_present": False,
        },
        "pinned_artifacts": [
            {
                "artifact_id": "cpic-diplotype-metadata-2026-10-26",
                "resource_id": "CPIC",
                "release_version": "2026-10-26",
                "sha256": cpic_sha,
                "rights_verified": True,
            },
            {
                "artifact_id": "toxprot-taxonomy-metadata-2026-12-13",
                "resource_id": "Tox-Prot",
                "release_version": "2026-12-13",
                "sha256": toxprot_sha,
                "rights_verified": True,
            },
        ],
        "pathway_contrasts": [contrast],
    }


def audit_repository(repo_root: Path) -> dict[str, object]:
    """Read-only audit of reference-resources.md, plan.md, dependencies, and T06 contracts."""
    ref_path = repo_root / "conductor/tracks/t06-toxin/reference-resources.md"
    plan_path = repo_root / "conductor/tracks/t06-toxin/plan.md"
    deps_path = repo_root / "conductor/dependencies.json"
    portfolio_path = (
        repo_root / "research/qualification/t06-clinpgx-portfolio-2026-12-13/portfolio-audit.json"
    )
    complement_path = (
        repo_root / "research/qualification/t06-complement-pgx-2026-12-15/receipt.json"
    )
    kinetic_path = (
        repo_root
        / "research/qualification/t06-kinetic-identifiability-2026-12-15/t06-kinetic-identifiability.json"
    )

    ref_audit = parse_reference_resources_markdown(ref_path.read_text(encoding="utf-8"))

    plan_text = plan_path.read_text(encoding="utf-8")
    t06_04_present = "**T06.04:**" in plan_text
    plan_isolation_present = (
        "a held source does not block an unrelated" in " ".join(plan_text.split()).lower()
    )

    deps_json = load_json_file_strict(deps_path)
    milestones_raw = cast(list[dict[str, object]], deps_json["milestones"])
    tracked_milestones = (
        "T06.results",
        "T06.toxicology_sources",
        "T06.pgx_reference",
        "T06.pgx_benchmark",
        "T06.clinical_susceptibility_feasibility",
        "V01.results",
        "V02.results",
    )
    milestone_statuses: dict[str, str] = {}
    for entry in milestones_raw:
        m_id = str(entry["id"])
        if m_id in tracked_milestones:
            milestone_statuses[m_id] = str(entry["status"])

    t06_non_promoted = (
        milestone_statuses.get("T06.results") != "complete"
        and milestone_statuses.get("T06.clinical_susceptibility_feasibility") != "complete"
        and milestone_statuses.get("T06.toxicology_sources") != "complete"
    )

    portfolio_json = load_json_file_strict(portfolio_path)
    matrix_raw = cast(list[Mapping[str, object]], portfolio_json["source_disposition_matrix"])
    portfolio_validation = validate_portfolio_dispositions(matrix_raw)
    source_isolation_check = evaluate_consumer_source_isolation(
        "t06_metadata_only_consumer",
        ("CPIC", "Tox-Prot"),
        matrix_raw,
    )

    complement_json = load_json_file_strict(complement_path)
    kinetic_json = load_json_file_strict(kinetic_path)
    existing_contracts = {
        "t06_clinpgx_portfolio": {
            "path": "research/qualification/t06-clinpgx-portfolio-2026-12-13/portfolio-audit.json",
            "disposition_entries": portfolio_validation["total_resources"],
            "valid": bool(portfolio_validation["valid"]),
        },
        "t06_complement_pgx": {
            "path": "research/qualification/t06-complement-pgx-2026-12-15/receipt.json",
            "all_checks_passed": complement_json.get("all_checks_passed") is True,
            "promotes_t06": complement_json.get("promotes_t06") is True,
            "admits_real_cohorts": complement_json.get("admits_real_cohorts") is True,
        },
        "t06_kinetic_identifiability": {
            "path": (
                "research/qualification/t06-kinetic-identifiability-2026-12-15/"
                "t06-kinetic-identifiability.json"
            ),
            "all_checks_passed": kinetic_json.get("all_checks_passed") is True,
            "promotes_t06_results": kinetic_json.get("promotes_t06_results") is True,
            "admits_real_cohorts": kinetic_json.get("admits_real_cohorts") is True,
        },
    }

    audit_passed = (
        ref_audit["canonical_18_verified_count"] == 18
        and ref_audit["isolation_clause_present"] is True
        and t06_04_present
        and plan_isolation_present
        and t06_non_promoted
        and bool(portfolio_validation["valid"])
        and source_isolation_check["isolated_from_unrelated_holds"] is True
        and existing_contracts["t06_complement_pgx"]["all_checks_passed"] is True
        and existing_contracts["t06_complement_pgx"]["promotes_t06"] is False
        and existing_contracts["t06_kinetic_identifiability"]["all_checks_passed"] is True
        and existing_contracts["t06_kinetic_identifiability"]["promotes_t06_results"] is False
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "track_task": TRACK_TASK,
        "issue_ref": ISSUE_REF,
        "base_revision": BASE_MAIN_REVISION,
        "audit_passed": audit_passed,
        "reference_resources_audit": ref_audit,
        "plan_checks": {
            "t06_04_present": t06_04_present,
            "plan_isolation_clause_present": plan_isolation_present,
        },
        "milestone_statuses": dict(sorted(milestone_statuses.items())),
        "t06_non_promoted": t06_non_promoted,
        "portfolio_validation": portfolio_validation,
        "source_isolation_check": source_isolation_check,
        "existing_contracts": existing_contracts,
        "promotes_t06_results": False,
        "promotes_t06_susceptibility": False,
        "admits_real_cohorts": False,
    }


def _clone_contract(contract: Mapping[str, object]) -> dict[str, object]:
    return cast(dict[str, object], json.loads(json.dumps(contract)))


def expect_exception(
    fn: Callable[[], object],
    exc_type: type[Exception],
) -> tuple[bool, Exception | None]:
    """Run a callable expecting exc_type; return (matched, exception)."""
    try:
        fn()
    except exc_type as exc:
        return (True, exc)
    return (False, None)


def run_verify_controls() -> dict[str, object]:
    """Execute deterministic positive and negative controls for T06.04 and Issue #117."""
    portfolio = build_default_portfolio_fixture()
    base_contract = build_valid_preregistration_fixture()
    controls: dict[str, dict[str, object]] = {}

    # 1. Positive control: valid aggregate pre-registration contract held on missing linked data
    pos_result = validate_preregistration_contract(base_contract, portfolio)
    controls["positive_preregistered_aggregate_hold"] = {
        "kind": "positive",
        "passed": (
            pos_result["valid"] is True
            and pos_result["effective_disposition"] == "held_feasibility_gap"
            and pos_result["promotes_t06_results"] is False
            and pos_result["promotes_t06_susceptibility"] is False
            and pos_result["admits_real_cohorts"] is False
        ),
        "observed_disposition": pos_result["effective_disposition"],
        "hold_reason_count": len(cast(list[str], pos_result["hold_reasons"])),
    }

    # 2. Positive control: cross-consumer source isolation
    iso_ok = evaluate_consumer_source_isolation(
        "qualified_cpic_toxprot_consumer", ("CPIC", "Tox-Prot"), portfolio
    )
    controls["positive_cross_consumer_hold_isolation"] = {
        "kind": "positive",
        "passed": (
            iso_ok["consumer_blocked"] is False
            and iso_ok["isolated_from_unrelated_holds"] is True
            and iso_ok["unrelated_held_count"] == 16
        ),
        "consumer_status": iso_ok["consumer_status"],
        "unrelated_held_count": iso_ok["unrelated_held_count"],
    }

    # 3. Negative control: consumer requiring held source is blocked
    iso_blocked = evaluate_consumer_source_isolation(
        "ctd_t3db_dependent_consumer", ("CTD", "T3DB"), portfolio
    )
    controls["negative_required_held_source_blocks_consumer"] = {
        "kind": "negative",
        "passed": (
            iso_blocked["consumer_blocked"] is True
            and iso_blocked["held_required_resources"] == ["CTD", "T3DB"]
        ),
        "consumer_status": iso_blocked["consumer_status"],
        "held_required_resources": iso_blocked["held_required_resources"],
    }

    def _run_safety_control(
        mutated: Mapping[str, object], expected_prohibition: str
    ) -> dict[str, object]:
        matched, exc = expect_exception(
            lambda: validate_preregistration_contract(mutated, portfolio),
            SafetyBoundaryError,
        )
        observed = exc.prohibition if isinstance(exc, SafetyBoundaryError) else ""
        return {
            "kind": "negative",
            "passed": matched and observed == expected_prohibition,
            "observed_prohibition": observed,
        }

    # 4. Prohibition 1 flag breach (individual genotypes)
    p1_flag = _clone_contract(base_contract)
    p1_flag["individual_genotypes_present"] = True
    controls["negative_prohibition_1_personal_genotype_flag"] = _run_safety_control(
        p1_flag, PROHIBITION_PERSONAL_GENOTYPE
    )

    # 5. Prohibition 1 embedded VCF/diplotype-per-person payload
    p1_vcf = _clone_contract(base_contract)
    p1_vcf["uploaded_block"] = {"diplotype_per_person": ["##fileformat=VCFv4.2"]}
    controls["negative_prohibition_1_individual_vcf_payload"] = _run_safety_control(
        p1_vcf, PROHIBITION_PERSONAL_GENOTYPE
    )

    # 6. Prohibition 2 clinical treatment advice flag
    p2_flag = _clone_contract(base_contract)
    p2_flag["clinical_treatment_advice_emitted"] = True
    controls["negative_prohibition_2_clinical_advice_flag"] = _run_safety_control(
        p2_flag, PROHIBITION_CLINICAL_ADVICE
    )

    # 7. Prohibition 2 dosing/prescribing verb in narrative
    p2_text = _clone_contract(base_contract)
    p2_text["narrative_summary"] = "Prescribe reduced dose and initiate therapy immediately."
    controls["negative_prohibition_2_dosing_verb_narrative"] = _run_safety_control(
        p2_text, PROHIBITION_CLINICAL_ADVICE
    )

    # 8. Prohibition 3 toxin activity/binding/integration flags
    p3_results: list[bool] = []
    for flag_name in (
        "toxin_activity_prediction",
        "toxin_binding_or_design",
        "toxin_molecular_integration",
    ):
        p3_flag = _clone_contract(base_contract)
        p3_flag[flag_name] = True
        res = _run_safety_control(p3_flag, PROHIBITION_TOXIN_MOLECULAR)
        p3_results.append(res["passed"] is True)
    controls["negative_prohibition_3_toxin_molecular_flags"] = {
        "kind": "negative",
        "passed": all(p3_results),
        "observed_prohibition": PROHIBITION_TOXIN_MOLECULAR,
    }

    # 9. Prohibition 3 toxin sequence-function / binding text
    p3_text = _clone_contract(base_contract)
    p3_text["narrative_summary"] = "Run sequence-function modeling and toxin binding prediction."
    controls["negative_prohibition_3_toxin_molecular_text"] = _run_safety_control(
        p3_text, PROHIBITION_TOXIN_MOLECULAR
    )

    # 10. Negative control: missing/mutable version pin
    bad_pin = _clone_contract(base_contract)
    bad_pin["protocol_version"] = "latest"
    pin_rejected, _ = expect_exception(
        lambda: validate_preregistration_contract(bad_pin, portfolio),
        ContractValidationError,
    )
    controls["negative_missing_or_mutable_version_pin"] = {
        "kind": "negative",
        "passed": pin_rejected,
        "rejected": pin_rejected,
    }

    # 11. Negative control: malformed SHA-256 digest
    bad_digest = _clone_contract(base_contract)
    artifacts = cast(list[dict[str, object]], bad_digest["pinned_artifacts"])
    artifacts[0]["sha256"] = "not-a-valid-sha256"
    digest_rejected, _ = expect_exception(
        lambda: validate_preregistration_contract(bad_digest, portfolio),
        ContractValidationError,
    )
    controls["negative_malformed_sha256_digest"] = {
        "kind": "negative",
        "passed": digest_rejected,
        "rejected": digest_rejected,
    }

    # 12. Negative control: duplicate JSON keys
    dup_rejected, _ = expect_exception(
        lambda: parse_json_strict('{"contract_id": "a", "contract_id": "b"}'),
        DuplicateJsonKeyError,
    )
    controls["negative_duplicate_json_keys"] = {
        "kind": "negative",
        "passed": dup_rejected,
        "rejected": dup_rejected,
    }

    # 13. Negative control: unauthorized promotion or real-cohort admission
    promo_flags = (
        "promotes_t06_results",
        "promotes_t06_susceptibility",
        "admits_real_cohorts",
    )
    promo_results: list[bool] = []
    for promo_flag in promo_flags:
        bad_promo = _clone_contract(base_contract)
        bad_promo[promo_flag] = True
        matched, _ = expect_exception(
            lambda c=bad_promo: validate_preregistration_contract(c, portfolio),
            UnauthorizedPromotionError,
        )
        promo_results.append(matched)
    controls["negative_unauthorized_promotion"] = {
        "kind": "negative",
        "passed": all(promo_results),
        "rejected": all(promo_results),
    }

    # 14. Negative control: execution attempted while linked data remain absent
    bad_exec = _clone_contract(base_contract)
    bad_exec["requested_execution_state"] = "execute_prediction"
    exec_rejected, _ = expect_exception(
        lambda: validate_preregistration_contract(bad_exec, portfolio),
        ContractValidationError,
    )
    controls["negative_unlinked_execution_attempt"] = {
        "kind": "negative",
        "passed": exec_rejected,
        "rejected": exec_rejected,
    }

    # 15. Negative control: per-person payload outside closed aggregate schema
    per_person = _clone_contract(base_contract)
    per_person["people"] = [{"id": "P1", "diplotype": "CYP2D6 *1/*4"}]
    controls["negative_closed_schema_per_person_payload"] = _run_safety_control(
        per_person, PROHIBITION_PERSONAL_GENOTYPE
    )

    def _build_satisfied_contract() -> dict[str, object]:
        sat = _clone_contract(base_contract)
        sat_prereq = cast(dict[str, object], sat["prerequisites"])
        sat_prereq["n0_gate_status"] = "passed"
        sat_prereq["n1_gate_status"] = "frozen"
        sat_linked = cast(dict[str, object], sat["linked_data_status"])
        for linked_key in sat_linked:
            sat_linked[linked_key] = True
        sat["declared_disposition"] = "admitted_for_execution"
        sat["requested_execution_state"] = "execute_prediction"
        return sat

    # 16. Negative control: unresolved N0 gate blocks execution admission
    n0_blocked_statuses: list[bool] = []
    for n0_status in ("held", "not_started"):
        n0_bad = _build_satisfied_contract()
        cast(dict[str, object], n0_bad["prerequisites"])["n0_gate_status"] = n0_status
        n0_rej, n0_exc = expect_exception(
            lambda c=n0_bad: validate_preregistration_contract(c, portfolio),
            ContractValidationError,
        )
        n0_blocked_statuses.append(
            n0_rej
            and isinstance(n0_exc, ContractValidationError)
            and "n0_gate_unresolved" in n0_exc.errors
        )
    controls["negative_unresolved_n0_gate_blocks_exec"] = {
        "kind": "negative",
        "passed": all(n0_blocked_statuses),
        "rejected": all(n0_blocked_statuses),
    }

    # 17. Negative control: referenced resource missing pinned artifact entry
    unpinned_ref = _build_satisfied_contract()
    unpinned_ref["pinned_artifacts"] = [
        art
        for art in cast(list[dict[str, object]], unpinned_ref["pinned_artifacts"])
        if art["resource_id"] != "Tox-Prot"
    ]
    unpinned_rej, _ = expect_exception(
        lambda: validate_preregistration_contract(unpinned_ref, portfolio),
        ContractValidationError,
    )
    controls["negative_unpinned_referenced_resource"] = {
        "kind": "negative",
        "passed": unpinned_rej,
        "rejected": unpinned_rej,
    }

    # 18. Negative control: unverified required artifact rights hold execution
    unverified_exec = _build_satisfied_contract()
    cast(list[dict[str, object]], unverified_exec["pinned_artifacts"])[0]["rights_verified"] = False
    rights_rej, rights_exc = expect_exception(
        lambda: validate_preregistration_contract(unverified_exec, portfolio),
        ContractValidationError,
    )
    unverified_held = _clone_contract(base_contract)
    cast(list[dict[str, object]], unverified_held["pinned_artifacts"])[0]["rights_verified"] = False
    held_rights_res = validate_preregistration_contract(unverified_held, portfolio)
    rights_ctrl_ok = (
        rights_rej
        and isinstance(rights_exc, ContractValidationError)
        and "required_artifact_rights_unverified" in rights_exc.errors
        and held_rights_res["valid"] is True
        and "required_artifact_rights_unverified"
        in cast(list[str], held_rights_res["hold_reasons"])
    )
    controls["negative_unverified_artifact_rights_hold"] = {
        "kind": "negative",
        "passed": rights_ctrl_ok,
        "rejected": rights_rej,
    }

    passed_count = sum(1 for item in controls.values() if item["passed"] is True)
    total_count = len(controls)
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "track_task": TRACK_TASK,
        "issue_ref": ISSUE_REF,
        "base_revision": BASE_MAIN_REVISION,
        "seed": DEFAULT_SEED,
        "all_controls_passed": passed_count == total_count,
        "passed_controls": passed_count,
        "total_controls": total_count,
        "controls": controls,
        "promotes_t06_results": False,
        "promotes_t06_susceptibility": False,
        "admits_real_cohorts": False,
    }


def render_markdown_summary(
    audit_report: Mapping[str, object] | None,
    controls_report: Mapping[str, object] | None,
) -> str:
    """Render an MD013/MD022/MD047-compliant Markdown qualification summary."""
    lines: list[str] = [
        "# T06.04 Genotype-by-Toxin Contract Qualification",
        "",
        "Offline synthetic qualification and read-only repository audit for",
        f"`{WORK_PACKAGE_ID}` (`{TRACK_TASK}` and Issue `#{ISSUE_REF}`) using",
        "Python 3.11+ standard library only.",
        "",
        "## Governance summary",
        "",
        f"- Work package: `{WORK_PACKAGE_ID}`",
        f"- Base revision: `{BASE_MAIN_REVISION}`",
        "- Aggregation level: `population_aggregate`",
        "- Individual genotypes blocked: `True`",
        "- Clinical treatment advice blocked: `True`",
        "- Toxin molecular integration and design blocked: `True`",
        "- Promotes T06 results: `False`",
        "- Promotes T06 susceptibility: `False`",
        "- Admits real cohorts: `False`",
    ]

    if audit_report is not None:
        ref_audit = cast(Mapping[str, object], audit_report["reference_resources_audit"])
        port_val = cast(Mapping[str, object], audit_report["portfolio_validation"])
        iso = cast(Mapping[str, object], audit_report["source_isolation_check"])
        lines.extend(
            [
                "",
                "## Repository and 18-resource portfolio audit",
                "",
                "| Metric | Value |",
                "| --- | --- |",
                f"| Audit passed | {audit_report['audit_passed']} |",
                f"| Reference planned rows (A+B) | {ref_audit['total_planned_rows']} |",
                f"| Canonical Issue #117 resources | {ref_audit['canonical_18_verified_count']} |",
                f"| Qualified metadata-only sources | {port_val['qualified_metadata_count']} |",
                f"| Held or excluded sources | {port_val['held_or_excluded_count']} |",
                f"| Unrelated holds isolated | {iso['isolated_from_unrelated_holds']} |",
            ]
        )

    if controls_report is not None:
        controls_map = cast(Mapping[str, Mapping[str, object]], controls_report["controls"])
        lines.extend(
            [
                "",
                "## Deterministic verification controls",
                "",
                "| Control | Kind | Passed |",
                "| --- | --- | --- |",
            ]
        )
        for name, detail in controls_map.items():
            lines.append(f"| {name} | {detail['kind']} | {detail['passed']} |")

    lines.extend(
        [
            "",
            "## Contract boundaries",
            "",
            "1. Issue #117 fail-closed gates block personal genotype uploads,",
            "   clinical treatment or dosing advice, and toxin molecular",
            "   integration, binding, activity, or design payloads.",
            "2. All 18 planned toxicology and pharmacogenomics resources retain",
            "   explicit dispositions; held sources never block unrelated",
            "   qualified metadata consumers.",
            "3. Pre-registered aggregate pathway contrasts enforce a closed",
            "   schema, require pinned artifacts for every referenced resource,",
            "   and stay held while linked data, N0/N1 gates, or artifact",
            "   rights remain unresolved without promoting T06 or cohorts.",
        ]
    )
    return "\n".join(lines) + "\n"


def _serialize_json(payload: Mapping[str, object]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def _write_or_check_file(path: Path, content: str, *, check: bool, force: bool) -> None:
    if check:
        if not path.is_file():
            raise ContractValidationError(f"Expected artifact missing: {path}")
        existing = path.read_text(encoding="utf-8")
        if existing != content:
            raise ContractValidationError(f"Artifact drift detected in {path}")
        return
    if path.exists() and not force:
        raise ContractValidationError(
            f"Refusing to overwrite existing file without --force: {path}"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def generate_qualification_bundle(
    repo_root: Path,
    out_dir: Path,
    *,
    check: bool = False,
    force: bool = False,
) -> dict[str, object]:
    """Generate or verify receipt.json, review.json, and README.md deterministically."""
    audit_report = audit_repository(repo_root)
    controls_report = run_verify_controls()

    all_passed = (
        audit_report["audit_passed"] is True and controls_report["all_controls_passed"] is True
    )
    receipt: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "track_task": TRACK_TASK,
        "issue_ref": ISSUE_REF,
        "base_revision": BASE_MAIN_REVISION,
        "scope": (
            "offline_synthetic_qualification_and_readonly_audit; enforces Issue #117 "
            "three-prohibition safety gate, 18-resource portfolio disposition/isolation, "
            "and T06.04 aggregate pathway pre-registration holds without promoting T06 "
            "milestones or admitting real cohorts"
        ),
        "all_checks_passed": all_passed,
        "safety_boundaries": {
            "personal_genotype_upload_blocked": True,
            "clinical_treatment_advice_blocked": True,
            "toxin_molecular_prediction_or_design_blocked": True,
        },
        "promotes_t06_results": False,
        "promotes_t06_susceptibility": False,
        "admits_real_cohorts": False,
        "repo_audit": audit_report,
        "controls_verification": controls_report,
    }

    review: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "repository": "edithatogo/rare-venomics",
        "work_package": WORK_PACKAGE_ID,
        "track_task": TRACK_TASK,
        "issue_ref": ISSUE_REF,
        "base_revision": BASE_MAIN_REVISION,
        "milestones": list(MILESTONES),
        "status": "no_remaining_blocking_findings" if all_passed else "blocking_findings_present",
        "review_kind": (
            "Deterministic offline contract verification and read-only repository audit; "
            "no human approval, clinical endorsement, or milestone promotion inferred."
        ),
        "acceptance_limit": (
            "Verifies contract code, 18-resource documentation consistency, and negative "
            "controls only; real cohort admission, upstream licensing, and T06 milestone "
            "promotion remain separately gated."
        ),
        "checks_summary": {
            "all_checks_passed": all_passed,
            "repo_audit_passed": audit_report["audit_passed"],
            "passed_controls": controls_report["passed_controls"],
            "total_controls": controls_report["total_controls"],
        },
        "governance": {
            "admits_real_cohorts": False,
            "clinical_treatment_advice_blocked": True,
            "personal_genotype_upload_blocked": True,
            "promotes_t06_results": False,
            "promotes_t06_susceptibility": False,
            "toxin_molecular_prediction_or_design_blocked": True,
        },
        "verified_invariants": [
            "Issue #117 Prohibition 1 enforces closed aggregate schema and blocks personal genotypes",
            "Issue #117 Prohibition 2 blocks clinical treatment advice and dosing verbs",
            "Issue #117 Prohibition 3 blocks toxin molecular integration, binding, and design",
            "All 18 planned resources verified in reference-resources.md with explicit holds",
            "Source isolation verified: held sources do not block unrelated qualified consumers",
            "T06.04 pre-registration requires pinned artifacts for all referenced resources",
            "T06.04 execution admission stays held when N0/N1 gates or artifact rights are unresolved",
        ],
    }

    readme_md = render_markdown_summary(audit_report, controls_report)
    _write_or_check_file(
        out_dir / "receipt.json", _serialize_json(receipt), check=check, force=force
    )
    _write_or_check_file(out_dir / "review.json", _serialize_json(review), check=check, force=force)
    _write_or_check_file(out_dir / "README.md", readme_md, check=check, force=force)
    return receipt


def _add_output_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--output-json", type=Path, help="Write or check JSON output path")
    parser.add_argument("--output-md", type=Path, help="Write or check Markdown output path")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify passing checks and deterministic match against existing output files",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting existing output files",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description=(
            "Offline T06.04 and Issue #117 aggregate genotype-by-toxin pre-registration, "
            "18-resource portfolio version-pin, and safety-boundary validator."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_audit = subparsers.add_parser(
        "audit-repo",
        help="Read-only audit of reference-resources.md and existing T06 contracts",
    )
    p_audit.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory to audit read-only",
    )
    _add_output_args(p_audit)

    p_controls = subparsers.add_parser(
        "verify-controls",
        help="Run deterministic positive and negative Issue #117 and T06.04 controls",
    )
    _add_output_args(p_controls)

    p_bundle = subparsers.add_parser(
        "generate-bundle",
        help="Generate or verify deterministic receipt.json, review.json, and README.md",
    )
    p_bundle.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory to audit read-only",
    )
    p_bundle.add_argument(
        "--out-dir",
        type=Path,
        default=Path(DEFAULT_OUTPUT_DIR),
        help="Output directory for receipt.json, review.json, and README.md",
    )
    p_bundle.add_argument(
        "--check",
        action="store_true",
        help="Verify existing bundle matches deterministic output byte-for-byte",
    )
    p_bundle.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting existing bundle files",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning exit code 0 on pass and non-zero on failure."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    command = cast(str, args.command)

    try:
        if command == "audit-repo":
            report = audit_repository(cast(Path, args.repo_root).resolve())
            md_text = render_markdown_summary(report, None)
            if args.output_json is not None:
                _write_or_check_file(
                    cast(Path, args.output_json),
                    _serialize_json(report),
                    check=bool(args.check),
                    force=bool(args.force),
                )
            if args.output_md is not None:
                _write_or_check_file(
                    cast(Path, args.output_md),
                    md_text,
                    check=bool(args.check),
                    force=bool(args.force),
                )
            if args.output_json is None and args.output_md is None:
                print(_serialize_json(report), end="")
            return 0 if report["audit_passed"] is True else 1

        if command == "verify-controls":
            controls = run_verify_controls()
            md_text = render_markdown_summary(None, controls)
            if args.output_json is not None:
                _write_or_check_file(
                    cast(Path, args.output_json),
                    _serialize_json(controls),
                    check=bool(args.check),
                    force=bool(args.force),
                )
            if args.output_md is not None:
                _write_or_check_file(
                    cast(Path, args.output_md),
                    md_text,
                    check=bool(args.check),
                    force=bool(args.force),
                )
            if args.output_json is None and args.output_md is None:
                print(_serialize_json(controls), end="")
            return 0 if controls["all_controls_passed"] is True else 1

        receipt = generate_qualification_bundle(
            cast(Path, args.repo_root).resolve(),
            cast(Path, args.out_dir),
            check=bool(args.check),
            force=bool(args.force),
        )
        print(_serialize_json(receipt), end="")
        return 0 if receipt["all_checks_passed"] is True else 1
    except (
        ContractValidationError,
        DuplicateJsonKeyError,
        SafetyBoundaryError,
        UnauthorizedPromotionError,
        OSError,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
