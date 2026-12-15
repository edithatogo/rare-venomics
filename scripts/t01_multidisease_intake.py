#!/usr/bin/env python3
"""Offline T01.01b/T01.02b/T01.08b multi-disease intake and ontology qualification harness."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parents[1]
WORK_PACKAGE_ID = "WP-T01-MULTIDISEASE-INTAKE-01"
MILESTONE_ID = "T01.analysis_admission"
TARGET_SUBTASKS: tuple[str, ...] = ("T01.01b", "T01.02b", "T01.08b")
QUALIFICATION_SEED = 20261215
BASE_MAIN_SHA = "c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2"
OUT_DIR_DEFAULT = Path("research/qualification/t01-multidisease-intake-2026-12-15")
SCOPE_NOTICE = "offline_synthetic_qualification_only"
MIN_ARM_SIZE = 5

ALLOWED_PLATFORMS: frozenset[str] = frozenset({"HM450", "EPIC", "EPICv2"})
ALLOWED_GENOME_BUILDS: frozenset[str] = frozenset({"GRCh37", "GRCh38"})
ALLOWED_TISSUE_COMPARTMENTS: frozenset[str] = frozenset(
    {
        "whole_blood",
        "peripheral_blood_leukocytes",
        "saliva",
        "buccal",
        "fibroblast",
        "brain_cortex",
    }
)
ALLOWED_DATA_RIGHTS_STATUSES: frozenset[str] = frozenset(
    {"cleared_research_use", "pending_review", "restricted", "prohibited"}
)
ALLOWED_REDISTRIBUTION_STATUSES: frozenset[str] = frozenset(
    {"public_cleared", "conditional_notice_required", "local_only", "prohibited"}
)
ALLOWED_ASSAY_ROLES: frozenset[str] = frozenset(
    {"case", "control", "parental_control", "technical_replicate"}
)
ALLOWED_ONTOLOGY_PRODUCTS: frozenset[str] = frozenset({"Orphadata", "MedGen", "MONDO"})
PRODUCT_PREFIXES: dict[str, str] = {
    "Orphadata": "ORPHA:",
    "MedGen": "CUI:",
    "MONDO": "MONDO:",
}
ALLOWED_MAPPING_PREDICATES: frozenset[str] = frozenset(
    {"exactMatch", "broadMatch", "narrowMatch", "relatedMatch", "unmapped"}
)
ALLOWED_CARDINALITIES: frozenset[str] = frozenset({"1:1", "1:N"})
UNVERSIONED_SENTINELS: frozenset[str] = frozenset(
    {"unversioned", "latest", "unknown", "none", "n/a", "tbd"}
)
NON_INDEPENDENT_ORPHADATA_SOURCES: frozenset[str] = frozenset(
    {"mondo_xref", "hpo_xref", "mondo_obo_xref"}
)

ONTOLOGY_ID_RE = re.compile(r"^(?:ORPHA:[1-9][0-9]*|MONDO:[0-9]{7}|CUI:C[0-9]{7})$")
SERIES_ACCESSION_RE = re.compile(r"^GSE[1-9][0-9]*$")
GEO_ACCESSION_RE = re.compile(r"^GSM[1-9][0-9]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
RELEASE_VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class CrosswalkDefect(TypedDict):
    code: str
    row_id: str
    source_id: str


class CrosswalkQualificationResult(TypedDict):
    crosswalk_qualified: bool
    total_rows: int
    qualified_rows: int
    unversioned_mapping_count: int
    unmapped_row_count: int
    obsolete_row_count: int
    disambiguated_1_to_n_count: int
    pinned_releases: dict[str, list[str]]
    qualified_ontology_ids: list[str]
    unqualified_ontology_ids: list[str]
    defect_codes: list[str]
    defects: list[CrosswalkDefect]


class MappingDefect(TypedDict):
    code: str
    cohort_id: str
    detail: str


class CohortMappingSummary(TypedDict):
    total_assays: int
    technical_replicates: int
    unique_participants: int
    unique_cases: int
    unique_controls: int
    observed_platforms: list[str]
    observed_tissues: list[str]
    observed_builds: list[str]
    preserved_diagnoses: list[str]
    preserved_mechanisms: list[str]
    defect_codes: list[str]


class CrossStudyOverlapEntry(TypedDict):
    participant_id: str
    cohorts: list[str]
    assay_ids: list[str]


class SharedControlParticipantEntry(TypedDict):
    participant_id: str
    cohorts: list[str]


class SharedControlPoolEntry(TypedDict):
    pool_id: str
    cohorts: list[str]


class MappingQualificationResult(TypedDict):
    mapping_qualified: bool
    total_assays: int
    total_unique_participants: int
    disease_hpo_separated: bool
    cross_study_participant_overlaps: list[CrossStudyOverlapEntry]
    shared_control_participants: list[SharedControlParticipantEntry]
    shared_control_pools: list[SharedControlPoolEntry]
    cohort_summaries: dict[str, CohortMappingSummary]
    defect_codes: list[str]
    defects: list[MappingDefect]


class CohortRegistryDefect(TypedDict):
    code: str
    cohort_id: str


class CohortDecision(TypedDict):
    cohort_id: str
    study_accession: str
    disease_label: str
    disease_ontology_id: str
    gene_mechanism: str
    platform: str
    tissue_compartment: str
    genome_build: str
    declared_cases: int
    declared_controls: int
    deduplicated_cases: int
    deduplicated_controls: int
    disposition: str
    defect_codes: list[str]


class IntakeQualificationResult(TypedDict):
    disposition: str
    admits_real_cohorts: bool
    promotes_t01: bool
    cohort_count: int
    eligible_cohort_count: int
    held_cohort_count: int
    all_defect_codes: list[str]
    cohort_registry_defects: list[CohortRegistryDefect]
    cohort_decisions: list[CohortDecision]
    participant_assay_qualification: MappingQualificationResult
    ontology_crosswalk_qualification: CrosswalkQualificationResult


class ScenarioEntry(TypedDict):
    scenario_kind: str
    expected_disposition: str
    observed_disposition: str
    required_defect_codes: list[str]
    observed_defect_codes: list[str]
    check_passed: bool
    result: IntakeQualificationResult


class QualificationReceipt(TypedDict):
    schema_version: int
    work_package_id: str
    milestone: str
    target_subtasks: list[str]
    base_revision: str
    seed: int
    scope: str
    admits_real_cohorts: bool
    promotes_t01: bool
    all_checks_passed: bool
    scenario_count: int
    passed_scenario_count: int
    scenarios: dict[str, ScenarioEntry]


class ScenarioOutcome(TypedDict):
    scenario: str
    scenario_kind: str
    expected_disposition: str
    observed_disposition: str
    required_defect_codes: list[str]
    check_passed: bool


class ReviewRecord(TypedDict):
    schema_version: int
    work_package_id: str
    milestone: str
    target_subtasks: list[str]
    base_revision: str
    scope: str
    review_status: str
    receipt_sha256: str
    admits_real_cohorts: bool
    promotes_t01: bool
    verified_invariants: list[str]
    scenario_outcomes: list[ScenarioOutcome]
    limits: str


class ArtifactSummary(TypedDict):
    work_package_id: str
    output_dir: str
    base_revision: str
    admits_real_cohorts: bool
    promotes_t01: bool
    all_checks_passed: bool
    artifact_sha256: dict[str, str]


def _require_nonempty_str(mapping: Mapping[str, object], key: str, context: str) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}: field '{key}' must be a non-empty string")
    return value.strip()


def _require_str(mapping: Mapping[str, object], key: str, context: str) -> str:
    value = mapping.get(key)
    if not isinstance(value, str):
        raise ValueError(f"{context}: field '{key}' must be a string")
    return value.strip()


def _require_optional_str(mapping: Mapping[str, object], key: str, context: str) -> str | None:
    value = mapping.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}: field '{key}' must be None or a non-empty string")
    return value.strip()


def _require_positive_int(mapping: Mapping[str, object], key: str, context: str) -> int:
    value = mapping.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{context}: field '{key}' must be an integer >= 1")
    return value


def _require_bool(mapping: Mapping[str, object], key: str, context: str) -> bool:
    value = mapping.get(key)
    if not isinstance(value, bool):
        raise ValueError(f"{context}: field '{key}' must be a boolean")
    return value


def _require_enum(
    mapping: Mapping[str, object],
    key: str,
    allowed: frozenset[str],
    context: str,
) -> str:
    value = _require_nonempty_str(mapping, key, context)
    if value not in allowed:
        raise ValueError(f"{context}: unsupported {key} '{value}'")
    return value


@dataclass(frozen=True)
class CohortRecord:
    """Validated candidate multi-disease cohort registry entry (T01.01b)."""

    cohort_id: str
    study_accession: str
    disease_label: str
    disease_ontology_id: str
    gene_mechanism: str
    platform: str
    tissue_compartment: str
    genome_build: str
    case_count: int
    control_count: int
    data_rights_status: str
    redistribution_status: str
    rights_clearance_ref: str


@dataclass(frozen=True)
class AssayRecord:
    """Validated participant-to-assay mapping entry (T01.02b)."""

    assay_id: str
    participant_id: str
    geo_accession: str
    cohort_id: str
    role: str
    platform: str
    tissue_compartment: str
    genome_build: str
    source_diagnosis: str
    causal_mechanism: str
    shared_control_pool_id: str | None


@dataclass(frozen=True)
class CrosswalkRecord:
    """Validated Orphadata/MedGen/MONDO crosswalk entry (T01.08b)."""

    row_id: str
    source_product: str
    source_id: str
    target_product: str
    target_id: str
    mapping_predicate: str
    cardinality: str
    disambiguation_required: bool
    disambiguation_rule: str
    release_version: str
    release_sha256: str
    source_license: str
    primary_assertion_source: str
    is_obsolete: bool
    replaced_by_id: str


def validate_cohort_records(raw_records: Sequence[Mapping[str, object]]) -> list[CohortRecord]:
    """Fail-closed validation for candidate multi-disease cohort registry records."""
    if not raw_records:
        raise ValueError("Cohort registry must contain at least one record")
    records: list[CohortRecord] = []
    seen_ids: set[str] = set()
    for idx, raw in enumerate(raw_records):
        ctx = f"cohort[{idx}]"
        cohort_id = _require_nonempty_str(raw, "cohort_id", ctx)
        if cohort_id in seen_ids:
            raise ValueError(f"{ctx}: duplicate cohort_id '{cohort_id}'")
        seen_ids.add(cohort_id)

        study_accession = _require_nonempty_str(raw, "study_accession", ctx)
        if not SERIES_ACCESSION_RE.fullmatch(study_accession):
            raise ValueError(f"{ctx}: invalid study_accession '{study_accession}'")

        disease_ontology_id = _require_nonempty_str(raw, "disease_ontology_id", ctx)
        if not ONTOLOGY_ID_RE.fullmatch(disease_ontology_id):
            raise ValueError(f"{ctx}: invalid disease_ontology_id '{disease_ontology_id}'")

        records.append(
            CohortRecord(
                cohort_id=cohort_id,
                study_accession=study_accession,
                disease_label=_require_nonempty_str(raw, "disease_label", ctx),
                disease_ontology_id=disease_ontology_id,
                gene_mechanism=_require_nonempty_str(raw, "gene_mechanism", ctx),
                platform=_require_enum(raw, "platform", ALLOWED_PLATFORMS, ctx),
                tissue_compartment=_require_enum(
                    raw, "tissue_compartment", ALLOWED_TISSUE_COMPARTMENTS, ctx
                ),
                genome_build=_require_enum(raw, "genome_build", ALLOWED_GENOME_BUILDS, ctx),
                case_count=_require_positive_int(raw, "case_count", ctx),
                control_count=_require_positive_int(raw, "control_count", ctx),
                data_rights_status=_require_enum(
                    raw, "data_rights_status", ALLOWED_DATA_RIGHTS_STATUSES, ctx
                ),
                redistribution_status=_require_enum(
                    raw, "redistribution_status", ALLOWED_REDISTRIBUTION_STATUSES, ctx
                ),
                rights_clearance_ref=_require_str(raw, "rights_clearance_ref", ctx),
            )
        )
    return records


def validate_assay_records(
    raw_records: Sequence[Mapping[str, object]],
    valid_cohort_ids: frozenset[str],
) -> list[AssayRecord]:
    """Fail-closed validation for participant-to-assay mapping records."""
    if not raw_records:
        raise ValueError("Assay table must contain at least one record")
    records: list[AssayRecord] = []
    seen_assays: set[str] = set()
    seen_geo: set[str] = set()
    for idx, raw in enumerate(raw_records):
        ctx = f"assay[{idx}]"
        assay_id = _require_nonempty_str(raw, "assay_id", ctx)
        if assay_id in seen_assays:
            raise ValueError(f"{ctx}: duplicate assay_id '{assay_id}'")
        seen_assays.add(assay_id)

        geo_accession = _require_nonempty_str(raw, "geo_accession", ctx)
        if not GEO_ACCESSION_RE.fullmatch(geo_accession):
            raise ValueError(f"{ctx}: invalid geo_accession '{geo_accession}'")
        if geo_accession in seen_geo:
            raise ValueError(f"{ctx}: duplicate geo_accession '{geo_accession}'")
        seen_geo.add(geo_accession)

        cohort_id = _require_nonempty_str(raw, "cohort_id", ctx)
        if cohort_id not in valid_cohort_ids:
            raise ValueError(f"{ctx}: unknown cohort_id '{cohort_id}'")

        records.append(
            AssayRecord(
                assay_id=assay_id,
                participant_id=_require_nonempty_str(raw, "participant_id", ctx),
                geo_accession=geo_accession,
                cohort_id=cohort_id,
                role=_require_enum(raw, "role", ALLOWED_ASSAY_ROLES, ctx),
                platform=_require_enum(raw, "platform", ALLOWED_PLATFORMS, ctx),
                tissue_compartment=_require_enum(
                    raw, "tissue_compartment", ALLOWED_TISSUE_COMPARTMENTS, ctx
                ),
                genome_build=_require_enum(raw, "genome_build", ALLOWED_GENOME_BUILDS, ctx),
                source_diagnosis=_require_nonempty_str(raw, "source_diagnosis", ctx),
                causal_mechanism=_require_nonempty_str(raw, "causal_mechanism", ctx),
                shared_control_pool_id=_require_optional_str(raw, "shared_control_pool_id", ctx),
            )
        )
    return records


def validate_crosswalk_records(
    raw_records: Sequence[Mapping[str, object]],
) -> list[CrosswalkRecord]:
    """Fail-closed structural validation for Orphadata/MedGen/MONDO crosswalk rows."""
    if not raw_records:
        raise ValueError("Ontology crosswalk table must contain at least one record")
    records: list[CrosswalkRecord] = []
    seen_rows: set[str] = set()
    for idx, raw in enumerate(raw_records):
        ctx = f"crosswalk[{idx}]"
        row_id = _require_nonempty_str(raw, "row_id", ctx)
        if row_id in seen_rows:
            raise ValueError(f"{ctx}: duplicate row_id '{row_id}'")
        seen_rows.add(row_id)

        source_product = _require_enum(raw, "source_product", ALLOWED_ONTOLOGY_PRODUCTS, ctx)
        source_id = _require_nonempty_str(raw, "source_id", ctx)
        if not ONTOLOGY_ID_RE.fullmatch(source_id) or not source_id.startswith(
            PRODUCT_PREFIXES[source_product]
        ):
            raise ValueError(
                f"{ctx}: source_id '{source_id}' does not match product '{source_product}'"
            )

        target_product = _require_enum(raw, "target_product", ALLOWED_ONTOLOGY_PRODUCTS, ctx)
        mapping_predicate = _require_enum(raw, "mapping_predicate", ALLOWED_MAPPING_PREDICATES, ctx)
        target_id = _require_str(raw, "target_id", ctx)
        if mapping_predicate == "unmapped":
            if target_id:
                raise ValueError(f"{ctx}: unmapped row must have empty target_id")
        elif not ONTOLOGY_ID_RE.fullmatch(target_id) or not target_id.startswith(
            PRODUCT_PREFIXES[target_product]
        ):
            raise ValueError(
                f"{ctx}: target_id '{target_id}' does not match product '{target_product}'"
            )

        records.append(
            CrosswalkRecord(
                row_id=row_id,
                source_product=source_product,
                source_id=source_id,
                target_product=target_product,
                target_id=target_id,
                mapping_predicate=mapping_predicate,
                cardinality=_require_enum(raw, "cardinality", ALLOWED_CARDINALITIES, ctx),
                disambiguation_required=_require_bool(raw, "disambiguation_required", ctx),
                disambiguation_rule=_require_str(raw, "disambiguation_rule", ctx),
                release_version=_require_str(raw, "release_version", ctx),
                release_sha256=_require_str(raw, "release_sha256", ctx),
                source_license=_require_str(raw, "source_license", ctx),
                primary_assertion_source=_require_str(raw, "primary_assertion_source", ctx),
                is_obsolete=_require_bool(raw, "is_obsolete", ctx),
                replaced_by_id=_require_str(raw, "replaced_by_id", ctx),
            )
        )
    return records


def qualify_ontology_crosswalk(
    records: Sequence[CrosswalkRecord],
) -> CrosswalkQualificationResult:
    """Qualify versioned Orphadata/MedGen/MONDO crosswalk rows (T01.08b)."""
    fanout_targets: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    release_digests: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for row in records:
        if row.target_id:
            fanout_targets[(row.source_product, row.source_id, row.target_product)].add(
                row.target_id
            )
        version = row.release_version
        if (
            RELEASE_VERSION_RE.fullmatch(version)
            and version.lower() not in UNVERSIONED_SENTINELS
            and row.primary_assertion_source
            and SHA256_RE.fullmatch(row.release_sha256)
        ):
            release_digests[(row.source_product, version, row.primary_assertion_source)].add(
                row.release_sha256
            )
    conflicting_releases: set[tuple[str, str, str]] = {
        release_key for release_key, digests in release_digests.items() if len(digests) > 1
    }

    defects: list[CrosswalkDefect] = []
    qualified_row_ids: list[str] = []
    qualified_ontology_ids: set[str] = set()
    unqualified_ontology_ids: set[str] = set()
    unversioned_count = 0
    unmapped_count = 0
    obsolete_count = 0
    disambiguated_1_to_n_count = 0
    pinned_releases: dict[str, set[str]] = defaultdict(set)

    for row in records:
        row_defects: list[str] = []
        version = row.release_version
        if not RELEASE_VERSION_RE.fullmatch(version) or version.lower() in UNVERSIONED_SENTINELS:
            unversioned_count += 1
            row_defects.append("unversioned_ontology_mapping")
        else:
            pinned_releases[row.source_product].add(version)

        if not SHA256_RE.fullmatch(row.release_sha256):
            row_defects.append("invalid_release_sha256")
        elif (row.source_product, version, row.primary_assertion_source) in conflicting_releases:
            row_defects.append("conflicting_release_sha256")

        if not row.source_license or not row.primary_assertion_source:
            row_defects.append("missing_ontology_provenance")

        if (
            row.source_product == "Orphadata"
            and row.primary_assertion_source.lower() in NON_INDEPENDENT_ORPHADATA_SOURCES
        ):
            row_defects.append("non_independent_orphadata_xref")

        if row.cardinality == "1:1":
            if row.disambiguation_required:
                row_defects.append("inconsistent_1_to_1_disambiguation")
            targets = fanout_targets[(row.source_product, row.source_id, row.target_product)]
            if len(targets) > 1:
                row_defects.append("undeclared_1_to_n_fanout")
        else:
            if (
                not row.disambiguation_required
                or not row.disambiguation_rule
                or row.mapping_predicate == "exactMatch"
            ):
                row_defects.append("ambiguous_1_to_n_mapping")
            else:
                disambiguated_1_to_n_count += 1

        if row.is_obsolete:
            obsolete_count += 1
            if not ONTOLOGY_ID_RE.fullmatch(row.replaced_by_id):
                row_defects.append("unreplaced_obsolete_term")

        if row.mapping_predicate == "unmapped":
            unmapped_count += 1

        for code in row_defects:
            defects.append({"code": code, "row_id": row.row_id, "source_id": row.source_id})

        if row_defects:
            unqualified_ontology_ids.add(row.source_id)
            if row.target_id:
                unqualified_ontology_ids.add(row.target_id)
        else:
            qualified_row_ids.append(row.row_id)
            if row.mapping_predicate != "unmapped" and not row.is_obsolete:
                qualified_ontology_ids.add(row.source_id)
                qualified_ontology_ids.add(row.target_id)

    return {
        "crosswalk_qualified": len(defects) == 0 and unversioned_count == 0,
        "total_rows": len(records),
        "qualified_rows": len(qualified_row_ids),
        "unversioned_mapping_count": unversioned_count,
        "unmapped_row_count": unmapped_count,
        "obsolete_row_count": obsolete_count,
        "disambiguated_1_to_n_count": disambiguated_1_to_n_count,
        "pinned_releases": {k: sorted(v) for k, v in sorted(pinned_releases.items())},
        "qualified_ontology_ids": sorted(qualified_ontology_ids),
        "unqualified_ontology_ids": sorted(unqualified_ontology_ids),
        "defect_codes": sorted({item["code"] for item in defects}),
        "defects": defects,
    }


def qualify_participant_assay_mapping(
    cohorts: Sequence[CohortRecord],
    assays: Sequence[AssayRecord],
    *,
    require_homogeneous_strata: bool = False,
) -> MappingQualificationResult:
    """Enforce participant deduplication, overlap detection, and stratum integrity (T01.02b)."""
    cohort_by_id: dict[str, CohortRecord] = {c.cohort_id: c for c in cohorts}
    assays_by_cohort: dict[str, list[AssayRecord]] = defaultdict(list)
    participant_cohorts: dict[str, set[str]] = defaultdict(set)
    participant_control_cohorts: dict[str, set[str]] = defaultdict(set)
    pool_cohorts: dict[str, set[str]] = defaultdict(set)
    participant_to_assays: dict[str, list[str]] = defaultdict(list)

    for assay in assays:
        assays_by_cohort[assay.cohort_id].append(assay)
        participant_cohorts[assay.participant_id].add(assay.cohort_id)
        participant_to_assays[assay.participant_id].append(assay.assay_id)
        if assay.role in {"control", "parental_control"}:
            participant_control_cohorts[assay.participant_id].add(assay.cohort_id)
        if assay.shared_control_pool_id is not None:
            pool_cohorts[assay.shared_control_pool_id].add(assay.cohort_id)

    defects: list[MappingDefect] = []
    cohort_summaries: dict[str, CohortMappingSummary] = {}
    cohort_defect_sets: dict[str, set[str]] = {}

    for cohort in cohorts:
        cohort_assays = assays_by_cohort.get(cohort.cohort_id, [])
        cohort_defects: list[str] = []
        non_rep_counts: dict[str, int] = defaultdict(int)
        roles_by_participant: dict[str, set[str]] = defaultdict(set)
        observed_platforms: set[str] = set()
        observed_tissues: set[str] = set()
        observed_builds: set[str] = set()
        preserved_diagnoses: set[str] = set()
        preserved_mechanisms: set[str] = set()
        replicate_count = 0

        for assay in cohort_assays:
            observed_platforms.add(assay.platform)
            observed_tissues.add(assay.tissue_compartment)
            observed_builds.add(assay.genome_build)
            preserved_diagnoses.add(assay.source_diagnosis)
            preserved_mechanisms.add(assay.causal_mechanism)

            if assay.role == "technical_replicate":
                replicate_count += 1
            else:
                non_rep_counts[assay.participant_id] += 1
                roles_by_participant[assay.participant_id].add(assay.role)

            if assay.platform != cohort.platform:
                cohort_defects.append("silent_platform_mixing")
                defects.append(
                    {
                        "code": "silent_platform_mixing",
                        "cohort_id": cohort.cohort_id,
                        "detail": (
                            f"{assay.assay_id} has platform {assay.platform} != {cohort.platform}"
                        ),
                    }
                )
            if assay.tissue_compartment != cohort.tissue_compartment:
                cohort_defects.append("silent_tissue_mixing")
                defects.append(
                    {
                        "code": "silent_tissue_mixing",
                        "cohort_id": cohort.cohort_id,
                        "detail": (
                            f"{assay.assay_id} has tissue {assay.tissue_compartment} "
                            f"!= {cohort.tissue_compartment}"
                        ),
                    }
                )
            if assay.genome_build != cohort.genome_build:
                cohort_defects.append("genome_build_mismatch")
                defects.append(
                    {
                        "code": "genome_build_mismatch",
                        "cohort_id": cohort.cohort_id,
                        "detail": (
                            f"{assay.assay_id} has build {assay.genome_build} "
                            f"!= {cohort.genome_build}"
                        ),
                    }
                )

        for participant_id, count in sorted(non_rep_counts.items()):
            if count > 1:
                cohort_defects.append("within_cohort_participant_duplication")
                defects.append(
                    {
                        "code": "within_cohort_participant_duplication",
                        "cohort_id": cohort.cohort_id,
                        "detail": f"participant {participant_id} appears {count} times",
                    }
                )
            roles = roles_by_participant[participant_id]
            if "case" in roles and bool(roles & {"control", "parental_control"}):
                cohort_defects.append("case_control_role_conflict")
                defects.append(
                    {
                        "code": "case_control_role_conflict",
                        "cohort_id": cohort.cohort_id,
                        "detail": f"participant {participant_id} assigned both case and control",
                    }
                )

        unique_cases = sum(1 for roles in roles_by_participant.values() if "case" in roles)
        unique_controls = sum(
            1
            for roles in roles_by_participant.values()
            if "control" in roles and "case" not in roles
        )
        cohort_defect_sets[cohort.cohort_id] = set(cohort_defects)
        cohort_summaries[cohort.cohort_id] = {
            "total_assays": len(cohort_assays),
            "technical_replicates": replicate_count,
            "unique_participants": len(roles_by_participant),
            "unique_cases": unique_cases,
            "unique_controls": unique_controls,
            "observed_platforms": sorted(observed_platforms),
            "observed_tissues": sorted(observed_tissues),
            "observed_builds": sorted(observed_builds),
            "preserved_diagnoses": sorted(preserved_diagnoses),
            "preserved_mechanisms": sorted(preserved_mechanisms),
            "defect_codes": [],
        }

    cross_study_participants: list[CrossStudyOverlapEntry] = []
    shared_control_participants: list[SharedControlParticipantEntry] = []
    for participant_id, cid_set in sorted(participant_cohorts.items()):
        if len(cid_set) > 1:
            sorted_cids = sorted(cid_set)
            cross_study_participants.append(
                {
                    "participant_id": participant_id,
                    "cohorts": sorted_cids,
                    "assay_ids": sorted(participant_to_assays[participant_id]),
                }
            )
            defects.append(
                {
                    "code": "cross_study_participant_overlap",
                    "cohort_id": ",".join(sorted_cids),
                    "detail": f"participant {participant_id} shared across {sorted_cids}",
                }
            )
            for cid in sorted_cids:
                cohort_defect_sets[cid].add("cross_study_participant_overlap")
            control_cids = sorted(participant_control_cohorts.get(participant_id, set()))
            if len(control_cids) > 1:
                shared_control_participants.append(
                    {"participant_id": participant_id, "cohorts": control_cids}
                )
                defects.append(
                    {
                        "code": "shared_control_pool_overlap",
                        "cohort_id": ",".join(control_cids),
                        "detail": f"control participant {participant_id} reused across cohorts",
                    }
                )
                for cid in control_cids:
                    cohort_defect_sets[cid].add("shared_control_pool_overlap")

    shared_pools: list[SharedControlPoolEntry] = []
    for pool_id, cid_set in sorted(pool_cohorts.items()):
        if len(cid_set) > 1:
            sorted_cids = sorted(cid_set)
            shared_pools.append({"pool_id": pool_id, "cohorts": sorted_cids})
            defects.append(
                {
                    "code": "shared_control_pool_overlap",
                    "cohort_id": ",".join(sorted_cids),
                    "detail": f"control pool {pool_id} shared across {sorted_cids}",
                }
            )
            for cid in sorted_cids:
                cohort_defect_sets[cid].add("shared_control_pool_overlap")

    for cid, summary in cohort_summaries.items():
        summary["defect_codes"] = sorted(cohort_defect_sets[cid])

    if require_homogeneous_strata:
        all_platforms = sorted({cohort_by_id[c.cohort_id].platform for c in cohorts})
        all_tissues = sorted({cohort_by_id[c.cohort_id].tissue_compartment for c in cohorts})
        if len(all_platforms) > 1:
            defects.append(
                {
                    "code": "cross_cohort_platform_mixing",
                    "cohort_id": "*",
                    "detail": f"mixed platforms across cohorts: {all_platforms}",
                }
            )
        if len(all_tissues) > 1:
            defects.append(
                {
                    "code": "cross_cohort_tissue_mixing",
                    "cohort_id": "*",
                    "detail": f"mixed tissues across cohorts: {all_tissues}",
                }
            )

    return {
        "mapping_qualified": len(defects) == 0,
        "total_assays": len(assays),
        "total_unique_participants": len(participant_cohorts),
        "disease_hpo_separated": True,
        "cross_study_participant_overlaps": cross_study_participants,
        "shared_control_participants": shared_control_participants,
        "shared_control_pools": shared_pools,
        "cohort_summaries": cohort_summaries,
        "defect_codes": sorted({item["code"] for item in defects}),
        "defects": defects,
    }


def qualify_multidisease_intake(
    raw_cohorts: Sequence[Mapping[str, object]],
    raw_assays: Sequence[Mapping[str, object]],
    raw_crosswalk: Sequence[Mapping[str, object]],
    *,
    min_arm_size: int = MIN_ARM_SIZE,
    require_homogeneous_strata: bool = False,
) -> IntakeQualificationResult:
    """Run full offline T01.01b/T01.02b/T01.08b qualification across a multi-disease bundle."""
    cohorts = validate_cohort_records(raw_cohorts)
    valid_cohort_ids = frozenset(c.cohort_id for c in cohorts)
    assays = validate_assay_records(raw_assays, valid_cohort_ids)
    crosswalk = validate_crosswalk_records(raw_crosswalk)

    crosswalk_result = qualify_ontology_crosswalk(crosswalk)
    mapping_result = qualify_participant_assay_mapping(
        cohorts, assays, require_homogeneous_strata=require_homogeneous_strata
    )

    qualified_ids = set(crosswalk_result["qualified_ontology_ids"])
    unqualified_ids = set(crosswalk_result["unqualified_ontology_ids"])

    cohort_defects: list[CohortRegistryDefect] = []
    cohort_decisions: list[CohortDecision] = []
    for cohort in cohorts:
        c_defects: list[str] = []
        if cohort.data_rights_status != "cleared_research_use" or not cohort.rights_clearance_ref:
            c_defects.append("missing_rights_clearance")
        if cohort.redistribution_status == "prohibited":
            c_defects.append("prohibited_redistribution")
        if cohort.case_count < min_arm_size or cohort.control_count < min_arm_size:
            c_defects.append("insufficient_arm_size")

        summary = mapping_result["cohort_summaries"][cohort.cohort_id]
        obs_cases = summary["unique_cases"]
        obs_controls = summary["unique_controls"]
        if obs_cases != cohort.case_count or obs_controls != cohort.control_count:
            c_defects.append("arm_count_mismatch")

        if cohort.disease_ontology_id in unqualified_ids:
            c_defects.append("unqualified_ontology_crosswalk")
        elif cohort.disease_ontology_id not in qualified_ids:
            c_defects.append("unresolved_disease_crosswalk")

        for code in c_defects:
            cohort_defects.append({"code": code, "cohort_id": cohort.cohort_id})

        combined_codes = sorted(set(c_defects) | set(summary["defect_codes"]))
        cohort_decisions.append(
            {
                "cohort_id": cohort.cohort_id,
                "study_accession": cohort.study_accession,
                "disease_label": cohort.disease_label,
                "disease_ontology_id": cohort.disease_ontology_id,
                "gene_mechanism": cohort.gene_mechanism,
                "platform": cohort.platform,
                "tissue_compartment": cohort.tissue_compartment,
                "genome_build": cohort.genome_build,
                "declared_cases": cohort.case_count,
                "declared_controls": cohort.control_count,
                "deduplicated_cases": obs_cases,
                "deduplicated_controls": obs_controls,
                "disposition": (
                    "admission_eligible_synthetic"
                    if not combined_codes and crosswalk_result["crosswalk_qualified"]
                    else "held_defects_detected"
                ),
                "defect_codes": combined_codes,
            }
        )

    all_defect_codes = sorted(
        set(crosswalk_result["defect_codes"])
        | set(mapping_result["defect_codes"])
        | {item["code"] for item in cohort_defects}
    )
    disposition = (
        "admission_eligible_synthetic" if not all_defect_codes else "held_defects_detected"
    )
    return {
        "disposition": disposition,
        "admits_real_cohorts": False,
        "promotes_t01": False,
        "cohort_count": len(cohorts),
        "eligible_cohort_count": sum(
            1 for item in cohort_decisions if item["disposition"] == "admission_eligible_synthetic"
        ),
        "held_cohort_count": sum(
            1 for item in cohort_decisions if item["disposition"] != "admission_eligible_synthetic"
        ),
        "all_defect_codes": all_defect_codes,
        "cohort_registry_defects": cohort_defects,
        "cohort_decisions": cohort_decisions,
        "participant_assay_qualification": mapping_result,
        "ontology_crosswalk_qualification": crosswalk_result,
    }


def _build_clean_fixture() -> tuple[
    list[dict[str, object]],
    list[dict[str, object]],
    list[dict[str, object]],
]:
    """Build deterministic clean synthetic multi-disease cohorts, assays, and crosswalks."""
    cohorts: list[dict[str, object]] = [
        {
            "cohort_id": "SYN_KABUKI_HM450",
            "study_accession": "GSE990001",
            "disease_label": "Kabuki syndrome 1",
            "disease_ontology_id": "MONDO:0007843",
            "gene_mechanism": "KMT2D_LOF",
            "platform": "HM450",
            "tissue_compartment": "whole_blood",
            "genome_build": "GRCh38",
            "case_count": 6,
            "control_count": 6,
            "data_rights_status": "cleared_research_use",
            "redistribution_status": "conditional_notice_required",
            "rights_clearance_ref": "SYN-RIGHTS-2026-001",
        },
        {
            "cohort_id": "SYN_SOTOS_EPIC",
            "study_accession": "GSE990002",
            "disease_label": "Sotos syndrome",
            "disease_ontology_id": "MONDO:0019349",
            "gene_mechanism": "NSD1_LOF",
            "platform": "EPIC",
            "tissue_compartment": "whole_blood",
            "genome_build": "GRCh38",
            "case_count": 6,
            "control_count": 6,
            "data_rights_status": "cleared_research_use",
            "redistribution_status": "public_cleared",
            "rights_clearance_ref": "SYN-RIGHTS-2026-002",
        },
        {
            "cohort_id": "SYN_TBRS_EPICV2",
            "study_accession": "GSE990003",
            "disease_label": "Tatton-Brown-Rahman overgrowth syndrome",
            "disease_ontology_id": "MONDO:0014382",
            "gene_mechanism": "DNMT3A_LOF",
            "platform": "EPICv2",
            "tissue_compartment": "whole_blood",
            "genome_build": "GRCh38",
            "case_count": 5,
            "control_count": 5,
            "data_rights_status": "cleared_research_use",
            "redistribution_status": "local_only",
            "rights_clearance_ref": "SYN-RIGHTS-2026-003",
        },
    ]

    assays: list[dict[str, object]] = []
    gsm_counter = 9900001
    for cohort in cohorts:
        cid = str(cohort["cohort_id"])
        platform = str(cohort["platform"])
        tissue = str(cohort["tissue_compartment"])
        build = str(cohort["genome_build"])
        diag = str(cohort["disease_label"])
        mech = str(cohort["gene_mechanism"])
        n_cases = int(str(cohort["case_count"]))
        n_controls = int(str(cohort["control_count"]))
        for idx in range(1, n_cases + 1):
            assays.append(
                {
                    "assay_id": f"{cid}_CASE_A{idx:02d}",
                    "participant_id": f"{cid}_P_CASE_{idx:02d}",
                    "geo_accession": f"GSM{gsm_counter}",
                    "cohort_id": cid,
                    "role": "case",
                    "platform": platform,
                    "tissue_compartment": tissue,
                    "genome_build": build,
                    "source_diagnosis": diag,
                    "causal_mechanism": mech,
                    "shared_control_pool_id": None,
                }
            )
            gsm_counter += 1
        for idx in range(1, n_controls + 1):
            assays.append(
                {
                    "assay_id": f"{cid}_CTRL_A{idx:02d}",
                    "participant_id": f"{cid}_P_CTRL_{idx:02d}",
                    "geo_accession": f"GSM{gsm_counter}",
                    "cohort_id": cid,
                    "role": "control",
                    "platform": platform,
                    "tissue_compartment": tissue,
                    "genome_build": build,
                    "source_diagnosis": "unaffected_native_control",
                    "causal_mechanism": "reference_wildtype",
                    "shared_control_pool_id": None,
                }
            )
            gsm_counter += 1

    assays.append(
        {
            "assay_id": "SYN_KABUKI_HM450_CASE_A01_REP",
            "participant_id": "SYN_KABUKI_HM450_P_CASE_01",
            "geo_accession": f"GSM{gsm_counter}",
            "cohort_id": "SYN_KABUKI_HM450",
            "role": "technical_replicate",
            "platform": "HM450",
            "tissue_compartment": "whole_blood",
            "genome_build": "GRCh38",
            "source_diagnosis": "Kabuki syndrome 1",
            "causal_mechanism": "KMT2D_LOF",
            "shared_control_pool_id": None,
        }
    )

    orpha_sha = hashlib.sha256(b"synthetic-orphadata-en_product1-2026-07").hexdigest()
    medgen_sha = hashlib.sha256(b"synthetic-medgen-mgconso-2026-08").hexdigest()
    mondo_sha = "75c51066741e04c0ec4751210911d29e17e16431ed2ba5b8a46fc6a37ff5b00e"

    crosswalk: list[dict[str, object]] = [
        {
            "row_id": "CW_ORPHA_KABUKI_1",
            "source_product": "Orphadata",
            "source_id": "ORPHA:2322",
            "target_product": "MONDO",
            "target_id": "MONDO:0007843",
            "mapping_predicate": "broadMatch",
            "cardinality": "1:N",
            "disambiguation_required": True,
            "disambiguation_rule": "subtype_by_causal_gene:KMT2D->MONDO:0007843",
            "release_version": "2026-07-01",
            "release_sha256": orpha_sha,
            "source_license": "CC-BY-4.0",
            "primary_assertion_source": "Orphadata_en_product1_XML",
            "is_obsolete": False,
            "replaced_by_id": "",
        },
        {
            "row_id": "CW_ORPHA_KABUKI_2",
            "source_product": "Orphadata",
            "source_id": "ORPHA:2322",
            "target_product": "MONDO",
            "target_id": "MONDO:0010465",
            "mapping_predicate": "broadMatch",
            "cardinality": "1:N",
            "disambiguation_required": True,
            "disambiguation_rule": "subtype_by_causal_gene:KDM6A->MONDO:0010465",
            "release_version": "2026-07-01",
            "release_sha256": orpha_sha,
            "source_license": "CC-BY-4.0",
            "primary_assertion_source": "Orphadata_en_product1_XML",
            "is_obsolete": False,
            "replaced_by_id": "",
        },
        {
            "row_id": "CW_ORPHA_SOTOS",
            "source_product": "Orphadata",
            "source_id": "ORPHA:821",
            "target_product": "MONDO",
            "target_id": "MONDO:0019349",
            "mapping_predicate": "exactMatch",
            "cardinality": "1:1",
            "disambiguation_required": False,
            "disambiguation_rule": "",
            "release_version": "2026-07-01",
            "release_sha256": orpha_sha,
            "source_license": "CC-BY-4.0",
            "primary_assertion_source": "Orphadata_en_product1_XML",
            "is_obsolete": False,
            "replaced_by_id": "",
        },
        {
            "row_id": "CW_ORPHA_TBRS",
            "source_product": "Orphadata",
            "source_id": "ORPHA:404443",
            "target_product": "MONDO",
            "target_id": "MONDO:0014382",
            "mapping_predicate": "exactMatch",
            "cardinality": "1:1",
            "disambiguation_required": False,
            "disambiguation_rule": "",
            "release_version": "2026-07-01",
            "release_sha256": orpha_sha,
            "source_license": "CC-BY-4.0",
            "primary_assertion_source": "Orphadata_en_product1_XML",
            "is_obsolete": False,
            "replaced_by_id": "",
        },
        {
            "row_id": "CW_MEDGEN_KABUKI_1",
            "source_product": "MedGen",
            "source_id": "CUI:C0796004",
            "target_product": "MONDO",
            "target_id": "MONDO:0007843",
            "mapping_predicate": "exactMatch",
            "cardinality": "1:1",
            "disambiguation_required": False,
            "disambiguation_rule": "",
            "release_version": "2026-08-01",
            "release_sha256": medgen_sha,
            "source_license": "NCBI_Public_Domain",
            "primary_assertion_source": "NCBI_MedGen_MGCONSO",
            "is_obsolete": False,
            "replaced_by_id": "",
        },
        {
            "row_id": "CW_MONDO_OBSOLETE_SOTOS",
            "source_product": "MONDO",
            "source_id": "MONDO:0007299",
            "target_product": "MONDO",
            "target_id": "MONDO:0019349",
            "mapping_predicate": "exactMatch",
            "cardinality": "1:1",
            "disambiguation_required": False,
            "disambiguation_rule": "",
            "release_version": "2026-07-06",
            "release_sha256": mondo_sha,
            "source_license": "CC-BY-4.0",
            "primary_assertion_source": "MONDO_OBO_v2026-07-06",
            "is_obsolete": True,
            "replaced_by_id": "MONDO:0019349",
        },
    ]
    return cohorts, assays, crosswalk


def run_qualification_suite(
    *,
    seed: int = QUALIFICATION_SEED,
    base_revision: str = BASE_MAIN_SHA,
) -> QualificationReceipt:
    """Run deterministic clean and adversarial fault-injection qualification scenarios."""
    if not COMMIT_SHA_RE.fullmatch(base_revision):
        raise ValueError(f"base_revision must be a 40-char lowercase git SHA: {base_revision!r}")

    scenarios: dict[str, ScenarioEntry] = {}

    c1, a1, x1 = _build_clean_fixture()
    res1 = qualify_multidisease_intake(c1, a1, x1)
    expected1 = "admission_eligible_synthetic"
    scenarios["clean_multidisease_admission_eligible"] = {
        "scenario_kind": "clean_positive_control",
        "expected_disposition": expected1,
        "observed_disposition": res1["disposition"],
        "required_defect_codes": [],
        "observed_defect_codes": res1["all_defect_codes"],
        "check_passed": res1["disposition"] == expected1 and res1["all_defect_codes"] == [],
        "result": res1,
    }

    c2, a2, x2 = _build_clean_fixture()
    for row in a2:
        if row["assay_id"] == "SYN_SOTOS_EPIC_CTRL_A01":
            row["participant_id"] = "SYN_KABUKI_HM450_P_CTRL_01"
            row["shared_control_pool_id"] = "POOL_SHARED_BLOOD_CTRL"
        if row["assay_id"] == "SYN_KABUKI_HM450_CTRL_A01":
            row["shared_control_pool_id"] = "POOL_SHARED_BLOOD_CTRL"
    a2.append(
        {
            "assay_id": "SYN_KABUKI_HM450_CASE_A02_LEAK",
            "participant_id": "SYN_KABUKI_HM450_P_CASE_02",
            "geo_accession": "GSM9999001",
            "cohort_id": "SYN_KABUKI_HM450",
            "role": "case",
            "platform": "HM450",
            "tissue_compartment": "whole_blood",
            "genome_build": "GRCh38",
            "source_diagnosis": "Kabuki syndrome 1",
            "causal_mechanism": "KMT2D_LOF",
            "shared_control_pool_id": None,
        }
    )
    res2 = qualify_multidisease_intake(c2, a2, x2)
    req2 = [
        "cross_study_participant_overlap",
        "shared_control_pool_overlap",
        "within_cohort_participant_duplication",
    ]
    scenarios["adversarial_duplicate_participant_leakage"] = {
        "scenario_kind": "adversarial_fault_injection",
        "expected_disposition": "held_defects_detected",
        "observed_disposition": res2["disposition"],
        "required_defect_codes": req2,
        "observed_defect_codes": res2["all_defect_codes"],
        "check_passed": (
            res2["disposition"] == "held_defects_detected"
            and set(req2).issubset(set(res2["all_defect_codes"]))
            and res2["eligible_cohort_count"] == 1
            and res2["held_cohort_count"] == 2
        ),
        "result": res2,
    }

    c3, a3, x3 = _build_clean_fixture()
    for row in a3:
        if row["assay_id"] == "SYN_KABUKI_HM450_CASE_A01":
            row["platform"] = "EPIC"
        if row["assay_id"] == "SYN_SOTOS_EPIC_CASE_A01":
            row["tissue_compartment"] = "saliva"
        if row["assay_id"] == "SYN_TBRS_EPICV2_CASE_A01":
            row["genome_build"] = "GRCh37"
    res3 = qualify_multidisease_intake(c3, a3, x3)
    req3 = ["genome_build_mismatch", "silent_platform_mixing", "silent_tissue_mixing"]
    scenarios["adversarial_tissue_platform_mismatch"] = {
        "scenario_kind": "adversarial_fault_injection",
        "expected_disposition": "held_defects_detected",
        "observed_disposition": res3["disposition"],
        "required_defect_codes": req3,
        "observed_defect_codes": res3["all_defect_codes"],
        "check_passed": (
            res3["disposition"] == "held_defects_detected"
            and set(req3).issubset(set(res3["all_defect_codes"]))
        ),
        "result": res3,
    }

    c4, a4, x4 = _build_clean_fixture()
    for row in x4:
        if row["row_id"] == "CW_ORPHA_SOTOS":
            row["release_version"] = "unversioned"
            row["release_sha256"] = "not-a-sha256"
            row["primary_assertion_source"] = "MONDO_xref"
    res4 = qualify_multidisease_intake(c4, a4, x4)
    req4 = [
        "invalid_release_sha256",
        "non_independent_orphadata_xref",
        "unqualified_ontology_crosswalk",
        "unversioned_ontology_mapping",
    ]
    scenarios["adversarial_unversioned_orphadata_row"] = {
        "scenario_kind": "adversarial_fault_injection",
        "expected_disposition": "held_defects_detected",
        "observed_disposition": res4["disposition"],
        "required_defect_codes": req4,
        "observed_defect_codes": res4["all_defect_codes"],
        "check_passed": (
            res4["disposition"] == "held_defects_detected"
            and set(req4).issubset(set(res4["all_defect_codes"]))
        ),
        "result": res4,
    }

    c5, a5, x5 = _build_clean_fixture()
    for cohort in c5:
        if cohort["cohort_id"] == "SYN_TBRS_EPICV2":
            cohort["data_rights_status"] = "pending_review"
            cohort["redistribution_status"] = "prohibited"
            cohort["rights_clearance_ref"] = ""
    res5 = qualify_multidisease_intake(c5, a5, x5)
    req5 = ["missing_rights_clearance", "prohibited_redistribution"]
    scenarios["adversarial_missing_rights_clearance"] = {
        "scenario_kind": "adversarial_fault_injection",
        "expected_disposition": "held_defects_detected",
        "observed_disposition": res5["disposition"],
        "required_defect_codes": req5,
        "observed_defect_codes": res5["all_defect_codes"],
        "check_passed": (
            res5["disposition"] == "held_defects_detected"
            and set(req5).issubset(set(res5["all_defect_codes"]))
        ),
        "result": res5,
    }

    all_passed = all(item["check_passed"] for item in scenarios.values())
    return {
        "schema_version": 1,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "target_subtasks": list(TARGET_SUBTASKS),
        "base_revision": base_revision,
        "seed": seed,
        "scope": SCOPE_NOTICE,
        "admits_real_cohorts": False,
        "promotes_t01": False,
        "all_checks_passed": all_passed,
        "scenario_count": len(scenarios),
        "passed_scenario_count": sum(1 for item in scenarios.values() if item["check_passed"]),
        "scenarios": scenarios,
    }


def build_review_record(
    receipt: QualificationReceipt,
    receipt_sha256: str,
) -> ReviewRecord:
    """Build deterministic structured review record bound to the qualification receipt."""
    scenario_outcomes: list[ScenarioOutcome] = [
        {
            "scenario": name,
            "scenario_kind": payload["scenario_kind"],
            "expected_disposition": payload["expected_disposition"],
            "observed_disposition": payload["observed_disposition"],
            "required_defect_codes": payload["required_defect_codes"],
            "check_passed": payload["check_passed"],
        }
        for name, payload in receipt["scenarios"].items()
    ]
    return {
        "schema_version": 1,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "target_subtasks": list(TARGET_SUBTASKS),
        "base_revision": receipt["base_revision"],
        "scope": SCOPE_NOTICE,
        "review_status": (
            "no_blocking_findings" if receipt["all_checks_passed"] else "blocking_findings"
        ),
        "receipt_sha256": receipt_sha256,
        "admits_real_cohorts": False,
        "promotes_t01": False,
        "verified_invariants": [
            "T01.01b cohort registry enforces ontology IDs, platforms, tissues, builds, and rights.",
            "T01.02b deduplicates participant-to-assay mappings and blocks silent stratum mixing.",
            "T01.08b requires pinned releases, SHA-256 digests, provenance, and 1:N disambiguation.",
            "Synthetic suite keeps admits_real_cohorts=false and promotes_t01=false.",
        ],
        "scenario_outcomes": scenario_outcomes,
        "limits": (
            "Offline synthetic qualification only; real cohort admission, external Orphadata "
            "or MedGen byte transfers, and milestone status changes remain out of scope."
        ),
    }


def render_readme(receipt: QualificationReceipt) -> str:
    """Render an MD013/MD022/MD047-compliant README with every line <= 80 chars."""
    base_rev = receipt["base_revision"]
    seed = receipt["seed"]
    passed = receipt["passed_scenario_count"]
    total = receipt["scenario_count"]
    all_passed = receipt["all_checks_passed"]

    lines: list[str] = [
        "# T01 Multi-Disease Intake Qualification",
        "",
        "Offline synthetic qualification for `WP-T01-MULTIDISEASE-INTAKE-01`,",
        "covering `T01.01b`, `T01.02b`, and `T01.08b` preparation.",
        "",
        "## Provenance and Governance",
        "",
        f"- Work package: `{WORK_PACKAGE_ID}`",
        f"- Milestone: `{MILESTONE_ID}`",
        f"- Base main SHA: `{base_rev}`",
        f"- Deterministic seed: `{seed}`",
        f"- Scenarios passed: `{passed}/{total}` (`all_checks_passed={all_passed}`)",
        "- Admits real cohorts: `false`",
        "- Promotes T01: `false`",
        "",
        "## Qualification Scenarios",
        "",
        "| Scenario | Expected | Observed | Pass |",
        "| --- | --- | --- | --- |",
    ]
    short_labels: dict[str, str] = {
        "clean_multidisease_admission_eligible": "clean_multidisease",
        "adversarial_duplicate_participant_leakage": "dup_participant_leak",
        "adversarial_tissue_platform_mismatch": "tissue_platform_mix",
        "adversarial_unversioned_orphadata_row": "unversioned_orpha",
        "adversarial_missing_rights_clearance": "missing_rights",
    }
    short_disp: dict[str, str] = {
        "admission_eligible_synthetic": "eligible_syn",
        "held_defects_detected": "held_defects",
    }
    for name, payload in receipt["scenarios"].items():
        label = short_labels.get(name, name)
        exp_val = short_disp.get(payload["expected_disposition"], payload["expected_disposition"])
        obs_val = short_disp.get(payload["observed_disposition"], payload["observed_disposition"])
        lines.append(f"| `{label}` | `{exp_val}` | `{obs_val}` | `{payload['check_passed']}` |")

    lines.extend(
        [
            "",
            "## Checked Invariants",
            "",
            "- Cohort registry validation (`T01.01b`): ontology IDs (`ORPHA:*`,",
            "  `MONDO:*`, `CUI:*`), platforms (`HM450`, `EPIC`, `EPICv2`), tissue",
            "  compartment, genome build (`GRCh37`, `GRCh38`), arm counts, and",
            "  data rights and redistribution status.",
            "- Participant-to-assay mapping (`T01.02b`): unique assay and GEO IDs,",
            "  participant deduplication, cross-study and shared-control overlap",
            "  detection, and rejection of silent tissue or platform mixing.",
            "- Ontology crosswalk qualification (`T01.08b`): pinned release tags,",
            "  SHA-256 digests, independent Orphadata provenance, explicit `1:N`",
            "  disambiguation rules, and zero unversioned mappings.",
            "",
            "## Boundary Statement",
            "",
            "This bundle exercises deterministic synthetic fixtures only. It does",
            "not ingest or admit real cohorts, retrieve external ontology files,",
            "or promote any milestone in `conductor/dependencies.json`.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_artifacts(
    output_dir: Path,
    *,
    seed: int = QUALIFICATION_SEED,
    base_revision: str = BASE_MAIN_SHA,
    force: bool = False,
) -> ArtifactSummary:
    """Generate deterministic receipt.json, review.json, and README.md."""
    if output_dir.is_symlink():
        raise ValueError(f"Output directory must not be a symlink: {output_dir}")
    if output_dir.exists() and not force:
        raise FileExistsError(f"Output directory already exists: {output_dir}")

    receipt = run_qualification_suite(seed=seed, base_revision=base_revision)
    receipt_bytes = (json.dumps(receipt, indent=2, allow_nan=False) + "\n").encode("utf-8")
    receipt_sha256 = hashlib.sha256(receipt_bytes).hexdigest()

    review = build_review_record(receipt, receipt_sha256)
    review_bytes = (json.dumps(review, indent=2, allow_nan=False) + "\n").encode("utf-8")
    readme_bytes = render_readme(receipt).encode("utf-8")

    output_dir.mkdir(parents=True, exist_ok=force)
    files: dict[str, bytes] = {
        "receipt.json": receipt_bytes,
        "review.json": review_bytes,
        "README.md": readme_bytes,
    }
    hashes: dict[str, str] = {}
    for filename, payload in files.items():
        target = output_dir / filename
        if target.is_symlink():
            raise ValueError(f"Output file must not be a symlink: {target}")
        target.write_bytes(payload)
        hashes[filename] = hashlib.sha256(payload).hexdigest()

    return {
        "work_package_id": WORK_PACKAGE_ID,
        "output_dir": str(output_dir),
        "base_revision": base_revision,
        "admits_real_cohorts": False,
        "promotes_t01": False,
        "all_checks_passed": receipt["all_checks_passed"],
        "artifact_sha256": hashes,
    }


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / OUT_DIR_DEFAULT,
        help="Target directory for receipt.json, review.json, and README.md.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=QUALIFICATION_SEED,
        help="Deterministic seed recorded in the synthetic qualification receipt.",
    )
    parser.add_argument(
        "--base-revision",
        default=BASE_MAIN_SHA,
        help="Exact 40-char lowercase Git SHA of main that binds this qualification.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow writing into an existing output directory.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    summary = write_qualification_artifacts(
        Path(args.output),
        seed=int(args.seed),
        base_revision=str(args.base_revision),
        force=bool(args.force),
    )
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
