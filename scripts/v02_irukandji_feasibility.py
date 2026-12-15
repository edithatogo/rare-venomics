#!/usr/bin/env python3
"""Offline V02 Irukandji taxonomic, Darwin Core, and comparator power gate.

Scope: offline_synthetic_qualification_only; qualifies V02.animal_evidence hold
checks for Irukandji taxonomic-synonym deduplication, Darwin Core specimen-event
linkage completeness, and exact two-proportion power / minimum-detectable risk
difference (MDE) using Python 3.11+ standard library only. Does not promote V02
milestones or admit clinical linkage.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict, cast

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/v02-irukandji-feasibility-2026-12-15"
SCHEMA_VERSION = 1
QUALIFICATION_SEED = 20261215
DEFAULT_ALPHA = 0.05
DEFAULT_TARGET_POWER = 0.80
DEFAULT_BASELINE_SEVERE_RATE = 0.20
DEFAULT_TARGET_RISK_DIFFERENCE = 0.25
DEFAULT_MAX_ACCEPTABLE_MDE = 0.25
DEFAULT_MIN_LINKAGE_COMPLETENESS = 0.80
MAX_EXACT_TOTAL_N = 1000
MDE_BISECTION_STEPS = 50
FISHER_TIE_TOLERANCE = 1e-12

SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; "
    "promotes_v02_milestones=False; "
    "admits_clinical_linkage=False"
)

LifeStage = Literal["adult", "medusa", "larval", "polyp", "unknown"]
ComparatorMode = Literal["identified_species", "life_stage"]
TaxonRank = Literal["species", "genus_only", "unidentified"]
IdentificationTier = Literal[
    "voucher_or_genetic_species",
    "unverified_species",
    "genus_only",
    "unidentified",
]
WormsDisposition = Literal[
    "accepted",
    "unaccepted_junior_synonym",
    "unaccepted_synonym_via_a_moseri",
    "unmapped",
]
FeasibilityDisposition = Literal[
    "held_unlinked_specimen_event",
    "held_insufficient_comparator_evidence",
    "admitted_comparator_feasible",
]
MdeDirection = Literal["increase", "decrease", "unattainable"]

LIFE_STAGE_MAP: dict[str, LifeStage] = {
    "adult": "adult",
    "medusa": "medusa",
    "larval": "larval",
    "polyp": "polyp",
    "unknown": "unknown",
}

COMPARATOR_MODE_MAP: dict[str, ComparatorMode] = {
    "identified_species": "identified_species",
    "life_stage": "life_stage",
}

REQUIRED_RECORD_KEYS = frozenset(
    {
        "record_id",
        "reported_taxon",
        "life_stage",
        "material_entity_id",
        "occurrence_id",
        "event_id",
        "voucher_or_genetic_verified",
        "clinical_outcome_linked",
        "outcome_severe",
    }
)

GENUS_ONLY_RE = re.compile(r"^([a-z]+)(?:\s+(?:sp\.?|spp\.?|cf\..*|aff\..*))?$")
BINOMIAL_RE = re.compile(r"^([a-z]+)\s+([a-z-]+)$")
UNIDENTIFIED_LABELS = frozenset(
    {"unidentified", "unknown", "unidentified jellyfish", "unknown jellyfish"}
)


class SynonymRule(TypedDict):
    canonical_taxon: str
    reported_aphia_id: int
    canonical_aphia_id: int
    worms_disposition: WormsDisposition
    is_synonym: bool


HISTORICAL_SYNONYM_MAP: dict[str, SynonymRule] = {
    "alatina alata": {
        "canonical_taxon": "Alatina alata",
        "reported_aphia_id": 289378,
        "canonical_aphia_id": 289378,
        "worms_disposition": "accepted",
        "is_synonym": False,
    },
    "alatina moseri": {
        "canonical_taxon": "Alatina alata",
        "reported_aphia_id": 289382,
        "canonical_aphia_id": 289378,
        "worms_disposition": "unaccepted_junior_synonym",
        "is_synonym": True,
    },
    "alatina mordens": {
        "canonical_taxon": "Alatina alata",
        "reported_aphia_id": 289381,
        "canonical_aphia_id": 289378,
        "worms_disposition": "unaccepted_synonym_via_a_moseri",
        "is_synonym": True,
    },
}


class SpecimenEventRecord(TypedDict):
    record_id: str
    reported_taxon: str
    life_stage: LifeStage
    material_entity_id: str | None
    occurrence_id: str | None
    event_id: str | None
    voucher_or_genetic_verified: bool
    clinical_outcome_linked: bool
    outcome_severe: bool | None


class TaxonResolution(TypedDict):
    reported_taxon: str
    canonical_taxon: str
    taxon_rank: TaxonRank
    is_synonym_mapped: bool
    reported_aphia_id: int | None
    canonical_aphia_id: int | None
    worms_disposition: WormsDisposition


class SynonymCollapseEntry(TypedDict):
    record_id: str
    reported_taxon: str
    canonical_taxon: str
    reported_aphia_id: int | None
    canonical_aphia_id: int | None
    worms_disposition: WormsDisposition


class ResolvedRecordSummary(TypedDict):
    record_id: str
    reported_taxon: str
    canonical_taxon: str
    taxon_rank: TaxonRank
    identification_tier: IdentificationTier
    is_synonym_mapped: bool
    life_stage: LifeStage
    material_entity_id: str | None
    occurrence_id: str | None
    event_id: str | None
    voucher_or_genetic_verified: bool
    clinical_outcome_linked: bool
    outcome_severe: bool | None


class TaxonomicAuditResult(TypedDict):
    total_records: int
    raw_reported_taxon_labels: list[str]
    canonical_species_labels: list[str]
    synonym_collapsed_records: list[SynonymCollapseEntry]
    collapsed_synonym_groups: dict[str, list[str]]
    synonym_pseudo_arm_inflation_detected: bool
    genus_only_records: list[str]
    unidentified_records: list[str]
    unverified_species_records: list[str]
    voucher_verified_species_records: list[str]
    resolved_records: list[ResolvedRecordSummary]


class DarwinCoreLinkageAuditResult(TypedDict):
    total_records: int
    records_with_material_entity_id: int
    records_with_occurrence_id: int
    records_with_event_id: int
    records_with_distinct_dwc_ids: int
    records_with_clinical_outcome_linked: int
    fully_linked_clinical_records: int
    conflated_dwc_id_records: list[str]
    duplicate_material_entity_records: list[str]
    unique_material_entity_count: int
    unique_occurrence_count: int
    unique_event_count: int
    independent_biological_unit_count: int
    multi_specimen_cluster_count: int
    clustered_specimen_records: list[str]
    unresolved_biological_unit_records: list[str]
    dwc_linkage_completeness_rate: float
    clinical_linkage_completeness_rate: float
    dwc_separation_preserved: bool
    biological_unit_resolution_preserved: bool


class _ResolvedBiologicalUnit(TypedDict):
    unit_id: str
    canonical_taxon: str
    identification_tier: IdentificationTier
    life_stage: LifeStage
    clinical_outcome_linked: bool
    outcome_severe: bool | None
    reported_taxa: list[str]
    material_entity_ids: list[str]
    occurrence_ids: list[str]
    event_ids: list[str]


class ComparatorArmSummary(TypedDict):
    arm_label: str
    n_units: int
    n_severe: int
    severe_rate: float
    source_reported_taxa: list[str]
    life_stage_counts: dict[str, int]
    material_entity_ids: list[str]
    occurrence_ids: list[str]
    event_ids: list[str]
    biological_unit_ids: list[str]


class PowerAuditResult(TypedDict):
    primary_pair: list[str] | None
    arm_a_n: int
    arm_b_n: int
    alpha: float
    target_power: float
    baseline_severe_rate: float
    target_risk_difference: float
    alternative_severe_rate: float
    max_acceptable_mde: float
    achieved_power: float
    mde: float | None
    mde_direction: MdeDirection
    observed_risk_difference: float | None
    observed_fisher_exact_p: float | None
    power_gate_passed: bool


class FeasibilityEvaluationResult(TypedDict):
    schema_version: int
    scope: str
    promotes_v02_milestones: Literal[False]
    admits_clinical_linkage: Literal[False]
    comparator_mode: ComparatorMode
    taxonomic_audit: TaxonomicAuditResult
    linkage_audit: DarwinCoreLinkageAuditResult
    comparator_arms: list[ComparatorArmSummary]
    power_audit: PowerAuditResult
    blocking_reasons: list[str]
    disposition: FeasibilityDisposition


class ScenarioQualificationResult(TypedDict):
    description: str
    comparator_mode: ComparatorMode
    expected_disposition: FeasibilityDisposition
    observed_disposition: FeasibilityDisposition
    passed: bool
    evaluation: FeasibilityEvaluationResult


class QualificationSuiteResult(TypedDict):
    schema_version: int
    work_package: str
    milestones: list[str]
    seed: int
    scope: str
    promotes_v02_milestones: Literal[False]
    admits_clinical_linkage: Literal[False]
    all_checks_passed: bool
    scenarios: dict[str, ScenarioQualificationResult]


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    promotes_v02_milestones: Literal[False]
    admits_clinical_linkage: Literal[False]
    all_checks_passed: bool
    scenarios_evaluated: list[str]
    artifact_sha256: dict[str, str]


def _require_non_empty_str(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value


def _optional_non_empty_str(value: object, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be None or a non-empty string")
    return value.strip()


def _require_bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ValueError(f"{field} must be a boolean")
    return value


def _optional_bool(value: object, field: str) -> bool | None:
    if value is None:
        return None
    if type(value) is not bool:
        raise ValueError(f"{field} must be None or a boolean")
    return value


def _require_finite_float(value: object, field: str) -> float:
    if type(value) is bool or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{field} must be a finite number")
    return result


def _require_non_negative_int(value: object, field: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return value


def _require_record_mapping(value: object, index: int) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"Record at index {index} must be a mapping")
    mapping = cast(Mapping[object, object], value)
    result: dict[str, object] = {}
    for key, item in mapping.items():
        if not isinstance(key, str):
            raise ValueError(f"Record at index {index} has non-string key: {key!r}")
        result[key] = item
    return result


def _require_comparator_mode(value: object) -> ComparatorMode:
    if not isinstance(value, str) or value not in COMPARATOR_MODE_MAP:
        raise ValueError(f"Unsupported comparator_mode: {value!r}")
    return COMPARATOR_MODE_MAP[value]


def _require_mde_direction(value: object) -> Literal["increase", "decrease"]:
    if value == "increase":
        return "increase"
    if value == "decrease":
        return "decrease"
    raise ValueError(f"Unsupported MDE direction: {value!r}")


def canonicalize_taxon(reported_taxon: str) -> TaxonResolution:
    """Resolve historical Irukandji synonyms while preserving the raw literal."""
    raw_literal = _require_non_empty_str(reported_taxon, "reported_taxon")
    normalized = " ".join(raw_literal.strip().lower().split())

    if normalized in UNIDENTIFIED_LABELS:
        return {
            "reported_taxon": raw_literal,
            "canonical_taxon": "unidentified",
            "taxon_rank": "unidentified",
            "is_synonym_mapped": False,
            "reported_aphia_id": None,
            "canonical_aphia_id": None,
            "worms_disposition": "unmapped",
        }

    genus_match = GENUS_ONLY_RE.fullmatch(normalized)
    if genus_match is not None:
        genus = genus_match.group(1).capitalize()
        return {
            "reported_taxon": raw_literal,
            "canonical_taxon": f"{genus} sp.",
            "taxon_rank": "genus_only",
            "is_synonym_mapped": False,
            "reported_aphia_id": None,
            "canonical_aphia_id": None,
            "worms_disposition": "unmapped",
        }

    if normalized in HISTORICAL_SYNONYM_MAP:
        rule = HISTORICAL_SYNONYM_MAP[normalized]
        return {
            "reported_taxon": raw_literal,
            "canonical_taxon": rule["canonical_taxon"],
            "taxon_rank": "species",
            "is_synonym_mapped": rule["is_synonym"],
            "reported_aphia_id": rule["reported_aphia_id"],
            "canonical_aphia_id": rule["canonical_aphia_id"],
            "worms_disposition": rule["worms_disposition"],
        }

    binomial_match = BINOMIAL_RE.fullmatch(normalized)
    if binomial_match is not None:
        canonical = f"{binomial_match.group(1).capitalize()} {binomial_match.group(2)}"
        return {
            "reported_taxon": raw_literal,
            "canonical_taxon": canonical,
            "taxon_rank": "species",
            "is_synonym_mapped": False,
            "reported_aphia_id": None,
            "canonical_aphia_id": None,
            "worms_disposition": "unmapped",
        }

    raise ValueError(f"Unrecognized reported_taxon format: {raw_literal!r}")


def validate_specimen_records(
    records: Sequence[Mapping[str, object]],
) -> list[SpecimenEventRecord]:
    """Validate specimen-event linkage records fail-closed."""
    if not records:
        raise ValueError("At least one specimen-event record is required")

    validated: list[SpecimenEventRecord] = []
    seen_record_ids: set[str] = set()
    entity_signatures: dict[str, tuple[str, LifeStage, bool | None]] = {}

    for index, raw_entry in enumerate(records):
        raw_row = _require_record_mapping(raw_entry, index)
        keys = frozenset(raw_row.keys())
        if keys != REQUIRED_RECORD_KEYS:
            missing = sorted(REQUIRED_RECORD_KEYS - keys)
            extra = sorted(keys - REQUIRED_RECORD_KEYS)
            raise ValueError(
                f"Record at index {index} schema mismatch (missing={missing}, extra={extra})"
            )

        record_id = _require_non_empty_str(raw_row["record_id"], "record_id").strip()
        if record_id in seen_record_ids:
            raise ValueError(f"Duplicate record_id detected: {record_id!r}")
        seen_record_ids.add(record_id)

        reported_taxon = _require_non_empty_str(raw_row["reported_taxon"], "reported_taxon")
        resolution = canonicalize_taxon(reported_taxon)

        raw_stage = raw_row["life_stage"]
        if not isinstance(raw_stage, str) or raw_stage not in LIFE_STAGE_MAP:
            raise ValueError(f"Invalid life_stage for {record_id!r}: {raw_stage!r}")
        life_stage = LIFE_STAGE_MAP[raw_stage]

        material_entity_id = _optional_non_empty_str(
            raw_row["material_entity_id"], "material_entity_id"
        )
        occurrence_id = _optional_non_empty_str(raw_row["occurrence_id"], "occurrence_id")
        event_id = _optional_non_empty_str(raw_row["event_id"], "event_id")

        voucher_verified = _require_bool(
            raw_row["voucher_or_genetic_verified"], "voucher_or_genetic_verified"
        )
        clinical_linked = _require_bool(
            raw_row["clinical_outcome_linked"], "clinical_outcome_linked"
        )
        outcome_severe = _optional_bool(raw_row["outcome_severe"], "outcome_severe")

        if clinical_linked and outcome_severe is None:
            raise ValueError(
                f"Record {record_id!r} has clinical_outcome_linked=True but outcome_severe=None"
            )
        if not clinical_linked and outcome_severe is not None:
            raise ValueError(
                f"Record {record_id!r} has clinical_outcome_linked=False but non-null outcome_severe"
            )

        if material_entity_id is not None:
            sig = (resolution["canonical_taxon"], life_stage, outcome_severe)
            existing = entity_signatures.get(material_entity_id)
            if existing is not None and existing != sig:
                raise ValueError(
                    f"Conflicting attributes for repeated material_entity_id {material_entity_id!r}"
                )
            entity_signatures[material_entity_id] = sig

        validated.append(
            {
                "record_id": record_id,
                "reported_taxon": reported_taxon,
                "life_stage": life_stage,
                "material_entity_id": material_entity_id,
                "occurrence_id": occurrence_id,
                "event_id": event_id,
                "voucher_or_genetic_verified": voucher_verified,
                "clinical_outcome_linked": clinical_linked,
                "outcome_severe": outcome_severe,
            }
        )

    return validated


def _identification_tier(rank: TaxonRank, voucher_verified: bool) -> IdentificationTier:
    if rank == "species":
        return "voucher_or_genetic_species" if voucher_verified else "unverified_species"
    if rank == "genus_only":
        return "genus_only"
    return "unidentified"


def audit_taxonomic_deduplication(
    records: Sequence[SpecimenEventRecord],
) -> TaxonomicAuditResult:
    """Canonicalize historical synonyms, preserve raw labels, and separate genus-only rows."""
    raw_labels: set[str] = set()
    canonical_species: set[str] = set()
    synonym_collapses: list[SynonymCollapseEntry] = []
    canonical_to_raws: dict[str, set[str]] = {}
    genus_only_records: list[str] = []
    unidentified_records: list[str] = []
    unverified_species_records: list[str] = []
    voucher_verified_species_records: list[str] = []
    resolved_records: list[ResolvedRecordSummary] = []

    for rec in records:
        res = canonicalize_taxon(rec["reported_taxon"])
        raw_labels.add(rec["reported_taxon"])
        canonical = res["canonical_taxon"]
        rank = res["taxon_rank"]

        if rank == "species":
            canonical_species.add(canonical)
            canonical_to_raws.setdefault(canonical, set()).add(rec["reported_taxon"])
            if rec["voucher_or_genetic_verified"]:
                tier: IdentificationTier = "voucher_or_genetic_species"
                voucher_verified_species_records.append(rec["record_id"])
            else:
                tier = "unverified_species"
                unverified_species_records.append(rec["record_id"])
        elif rank == "genus_only":
            tier = "genus_only"
            genus_only_records.append(rec["record_id"])
        else:
            tier = "unidentified"
            unidentified_records.append(rec["record_id"])

        if res["is_synonym_mapped"]:
            synonym_collapses.append(
                {
                    "record_id": rec["record_id"],
                    "reported_taxon": rec["reported_taxon"],
                    "canonical_taxon": canonical,
                    "reported_aphia_id": res["reported_aphia_id"],
                    "canonical_aphia_id": res["canonical_aphia_id"],
                    "worms_disposition": res["worms_disposition"],
                }
            )

        resolved_records.append(
            {
                "record_id": rec["record_id"],
                "reported_taxon": rec["reported_taxon"],
                "canonical_taxon": canonical,
                "taxon_rank": rank,
                "identification_tier": tier,
                "is_synonym_mapped": res["is_synonym_mapped"],
                "life_stage": rec["life_stage"],
                "material_entity_id": rec["material_entity_id"],
                "occurrence_id": rec["occurrence_id"],
                "event_id": rec["event_id"],
                "voucher_or_genetic_verified": rec["voucher_or_genetic_verified"],
                "clinical_outcome_linked": rec["clinical_outcome_linked"],
                "outcome_severe": rec["outcome_severe"],
            }
        )

    collapsed_groups: dict[str, list[str]] = {}
    for canonical, raws in sorted(canonical_to_raws.items()):
        has_synonym_in_group = any(
            entry["canonical_taxon"] == canonical for entry in synonym_collapses
        )
        if len(raws) > 1 or has_synonym_in_group:
            collapsed_groups[canonical] = sorted(raws)

    synonym_inflation = bool(synonym_collapses) or any(
        len(raws) > 1 for raws in canonical_to_raws.values()
    )

    return {
        "total_records": len(records),
        "raw_reported_taxon_labels": sorted(raw_labels),
        "canonical_species_labels": sorted(canonical_species),
        "synonym_collapsed_records": synonym_collapses,
        "collapsed_synonym_groups": collapsed_groups,
        "synonym_pseudo_arm_inflation_detected": synonym_inflation,
        "genus_only_records": genus_only_records,
        "unidentified_records": unidentified_records,
        "unverified_species_records": unverified_species_records,
        "voucher_verified_species_records": voucher_verified_species_records,
        "resolved_records": resolved_records,
    }


def _partition_biological_units(
    records: Sequence[SpecimenEventRecord],
) -> tuple[DarwinCoreLinkageAuditResult, list[_ResolvedBiologicalUnit]]:
    """Audit DwC separation and cluster records into independent biological/exposure units."""
    all_occurrence_ids = {
        rec["occurrence_id"] for rec in records if rec["occurrence_id"] is not None
    }
    all_event_ids = {rec["event_id"] for rec in records if rec["event_id"] is not None}

    with_material = 0
    with_occurrence = 0
    with_event = 0
    with_distinct_triad = 0
    with_clinical = 0
    fully_linked_clinical = 0
    conflated_records: list[str] = []
    duplicate_material_records: list[str] = []
    seen_material_ids: set[str] = set()
    record_has_distinct_triad: list[bool] = []

    for rec in records:
        mat_id = rec["material_entity_id"]
        occ_id = rec["occurrence_id"]
        evt_id = rec["event_id"]

        if mat_id is not None:
            with_material += 1
            if mat_id in seen_material_ids:
                duplicate_material_records.append(rec["record_id"])
            else:
                seen_material_ids.add(mat_id)
        if occ_id is not None:
            with_occurrence += 1
        if evt_id is not None:
            with_event += 1
        if rec["clinical_outcome_linked"]:
            with_clinical += 1

        is_conflated = (
            mat_id is not None and (mat_id in all_occurrence_ids or mat_id in all_event_ids)
        ) or (occ_id is not None and occ_id in all_event_ids)
        if is_conflated:
            conflated_records.append(rec["record_id"])

        has_distinct_triad = (
            mat_id is not None and occ_id is not None and evt_id is not None and not is_conflated
        )
        record_has_distinct_triad.append(has_distinct_triad)
        if has_distinct_triad:
            with_distinct_triad += 1
            if rec["clinical_outcome_linked"]:
                fully_linked_clinical += 1

    parent = list(range(len(records)))

    def find(idx: int) -> int:
        while parent[idx] != idx:
            parent[idx] = parent[parent[idx]]
            idx = parent[idx]
        return idx

    def union(a: int, b: int) -> None:
        ra = find(a)
        rb = find(b)
        if ra != rb:
            parent[rb] = ra

    first_by_token: dict[tuple[str, str], int] = {}
    for idx, rec in enumerate(records):
        for kind, value in (
            ("material", rec["material_entity_id"]),
            ("occurrence", rec["occurrence_id"]),
            ("event", rec["event_id"]),
        ):
            if value is not None:
                token = (kind, value)
                prev = first_by_token.get(token)
                if prev is None:
                    first_by_token[token] = idx
                else:
                    union(prev, idx)

    grouped: dict[int, list[int]] = {}
    for idx in range(len(records)):
        grouped.setdefault(find(idx), []).append(idx)

    resolved_units: list[_ResolvedBiologicalUnit] = []
    multi_specimen_cluster_count = 0
    clustered_specimen_records: list[str] = []
    unresolved_biological_unit_records: list[str] = []

    for member_indices in grouped.values():
        member_records = [records[idx] for idx in member_indices]
        record_ids = [rec["record_id"] for rec in member_records]
        mat_ids = sorted(
            {mat for rec in member_records if (mat := rec["material_entity_id"]) is not None}
        )
        occ_ids = sorted(
            {occ for rec in member_records if (occ := rec["occurrence_id"]) is not None}
        )
        evt_ids = sorted({evt for rec in member_records if (evt := rec["event_id"]) is not None})
        if len(mat_ids) > 1:
            multi_specimen_cluster_count += 1
            clustered_specimen_records.extend(record_ids)

        all_complete_triad = all(record_has_distinct_triad[idx] for idx in member_indices)
        sigs: set[tuple[str, IdentificationTier, LifeStage, bool, bool | None]] = set()
        for rec in member_records:
            tax = canonicalize_taxon(rec["reported_taxon"])
            tier = _identification_tier(tax["taxon_rank"], rec["voucher_or_genetic_verified"])
            sigs.add(
                (
                    tax["canonical_taxon"],
                    tier,
                    rec["life_stage"],
                    rec["clinical_outcome_linked"],
                    rec["outcome_severe"],
                )
            )

        if len(member_indices) > 1 and (len(sigs) > 1 or not all_complete_triad):
            unresolved_biological_unit_records.extend(record_ids)
            continue
        if not all_complete_triad:
            continue

        canonical_taxon, tier, life_stage, clinical_linked, outcome_severe = next(iter(sigs))
        resolved_units.append(
            {
                "unit_id": f"{occ_ids[0]}|{evt_ids[0]}|{mat_ids[0]}",
                "canonical_taxon": canonical_taxon,
                "identification_tier": tier,
                "life_stage": life_stage,
                "clinical_outcome_linked": clinical_linked,
                "outcome_severe": outcome_severe,
                "reported_taxa": sorted({rec["reported_taxon"] for rec in member_records}),
                "material_entity_ids": mat_ids,
                "occurrence_ids": occ_ids,
                "event_ids": evt_ids,
            }
        )

    total = len(records)
    audit: DarwinCoreLinkageAuditResult = {
        "total_records": total,
        "records_with_material_entity_id": with_material,
        "records_with_occurrence_id": with_occurrence,
        "records_with_event_id": with_event,
        "records_with_distinct_dwc_ids": with_distinct_triad,
        "records_with_clinical_outcome_linked": with_clinical,
        "fully_linked_clinical_records": fully_linked_clinical,
        "conflated_dwc_id_records": conflated_records,
        "duplicate_material_entity_records": duplicate_material_records,
        "unique_material_entity_count": len(seen_material_ids),
        "unique_occurrence_count": len(all_occurrence_ids),
        "unique_event_count": len(all_event_ids),
        "independent_biological_unit_count": len(resolved_units),
        "multi_specimen_cluster_count": multi_specimen_cluster_count,
        "clustered_specimen_records": clustered_specimen_records,
        "unresolved_biological_unit_records": unresolved_biological_unit_records,
        "dwc_linkage_completeness_rate": with_distinct_triad / total,
        "clinical_linkage_completeness_rate": fully_linked_clinical / total,
        "dwc_separation_preserved": not conflated_records,
        "biological_unit_resolution_preserved": not unresolved_biological_unit_records,
    }
    return audit, resolved_units


def audit_darwin_core_linkage(
    records: Sequence[SpecimenEventRecord],
) -> DarwinCoreLinkageAuditResult:
    """Audit Darwin Core materialEntityID, occurrenceID, and eventID completeness and separation."""
    audit, _ = _partition_biological_units(records)
    return audit


def _log_factorials(limit: int) -> list[float]:
    return [math.lgamma(i + 1) for i in range(limit + 1)]


def _binomial_pmf(n: int, p: float, lg: Sequence[float]) -> list[float]:
    if p <= 0.0:
        return [1.0] + [0.0] * n
    if p >= 1.0:
        return [0.0] * n + [1.0]
    log_p = math.log(p)
    log_q = math.log1p(-p)
    return [math.exp(lg[n] - lg[k] - lg[n - k] + k * log_p + (n - k) * log_q) for k in range(n + 1)]


def fisher_exact_two_sided_p(x1: int, n1: int, x2: int, n2: int) -> float:
    """Compute the exact two-sided Fisher-Irwin p-value for a 2x2 table."""
    _require_non_negative_int(x1, "x1")
    _require_non_negative_int(n1, "n1")
    _require_non_negative_int(x2, "x2")
    _require_non_negative_int(n2, "n2")
    if x1 > n1 or x2 > n2:
        raise ValueError("Event counts must satisfy 0 <= x1 <= n1 and 0 <= x2 <= n2")
    total = n1 + n2
    if total > MAX_EXACT_TOTAL_N:
        raise ValueError(f"Total sample size exceeds MAX_EXACT_TOTAL_N ({MAX_EXACT_TOTAL_N})")
    if n1 == 0 or n2 == 0:
        return 1.0

    lg = _log_factorials(total)
    margin = x1 + x2
    denom = lg[total] - lg[margin] - lg[total - margin]

    def hypergeom_prob(k: int) -> float:
        c1 = lg[n1] - lg[k] - lg[n1 - k]
        c2 = lg[n2] - lg[margin - k] - lg[n2 - (margin - k)]
        return math.exp(c1 + c2 - denom)

    k_min = max(0, margin - n2)
    k_max = min(n1, margin)
    obs_prob = hypergeom_prob(x1)
    cutoff = obs_prob * (1.0 + FISHER_TIE_TOLERANCE)
    p_value = sum(prob for k in range(k_min, k_max + 1) if (prob := hypergeom_prob(k)) <= cutoff)
    return min(1.0, max(0.0, p_value))


def _fisher_rejection_table(n1: int, n2: int, alpha: float) -> list[list[int]]:
    """Precompute exact two-sided Fisher rejection indices x2 for each x1 in 0..n1."""
    total = n1 + n2
    lg = _log_factorials(total)
    rejected: list[list[int]] = [[] for _ in range(n1 + 1)]

    for margin in range(total + 1):
        k_min = max(0, margin - n2)
        k_max = min(n1, margin)
        denom = lg[total] - lg[margin] - lg[total - margin]
        probs = [
            math.exp(
                (lg[n1] - lg[k] - lg[n1 - k])
                + (lg[n2] - lg[margin - k] - lg[n2 - (margin - k)])
                - denom
            )
            for k in range(k_min, k_max + 1)
        ]
        order = sorted(range(len(probs)), key=lambda idx: probs[idx])
        cum = 0.0
        idx = 0
        count = len(order)
        pvals = [0.0] * count
        while idx < count:
            end = idx + 1
            ref = probs[order[idx]]
            group_sum = ref
            while end < count and probs[order[end]] <= ref * (1.0 + FISHER_TIE_TOLERANCE):
                group_sum += probs[order[end]]
                end += 1
            cum = min(1.0, cum + group_sum)
            for pos in range(idx, end):
                pvals[order[pos]] = cum
            idx = end
        for offset, pval in enumerate(pvals):
            if pval <= alpha + 1e-15:
                x1 = k_min + offset
                rejected[x1].append(margin - x1)

    return rejected


def _power_from_rejection_table(
    n1: int,
    n2: int,
    p1: float,
    p2: float,
    rejected: Sequence[Sequence[int]],
    lg: Sequence[float],
) -> float:
    pmf1 = _binomial_pmf(n1, p1, lg)
    pmf2 = _binomial_pmf(n2, p2, lg)
    power = 0.0
    for x1, x2_list in enumerate(rejected):
        if x2_list:
            power += pmf1[x1] * sum(pmf2[x2] for x2 in x2_list)
    return min(1.0, max(0.0, power))


def _validate_power_inputs(
    n1: int,
    n2: int,
    alpha: float,
    p1: float,
    p2: float | None = None,
    target_power: float | None = None,
) -> tuple[int, int, float, float]:
    n1_val = _require_non_negative_int(n1, "n1")
    n2_val = _require_non_negative_int(n2, "n2")
    if n1_val + n2_val > MAX_EXACT_TOTAL_N:
        raise ValueError(f"Total sample size exceeds MAX_EXACT_TOTAL_N ({MAX_EXACT_TOTAL_N})")
    alpha_val = _require_finite_float(alpha, "alpha")
    if not 0.0 < alpha_val < 1.0:
        raise ValueError("alpha must lie strictly between 0 and 1")
    p1_val = _require_finite_float(p1, "p1")
    if not 0.0 <= p1_val <= 1.0:
        raise ValueError("p1 must lie in [0, 1]")
    if p2 is not None:
        p2_val = _require_finite_float(p2, "p2")
        if not 0.0 <= p2_val <= 1.0:
            raise ValueError("p2 must lie in [0, 1]")
    if target_power is not None:
        tp_val = _require_finite_float(target_power, "target_power")
        if not 0.0 < tp_val < 1.0:
            raise ValueError("target_power must lie strictly between 0 and 1")
    return n1_val, n2_val, alpha_val, p1_val


def exact_two_proportion_power(
    n1: int,
    n2: int,
    p1: float,
    p2: float,
    *,
    alpha: float = DEFAULT_ALPHA,
) -> float:
    """Compute exact two-sided Fisher-binomial power for two independent proportions."""
    n1_val, n2_val, alpha_val, p1_val = _validate_power_inputs(n1, n2, alpha, p1, p2=p2)
    p2_val = float(p2)
    if n1_val == 0 or n2_val == 0:
        return 0.0
    lg = _log_factorials(max(n1_val, n2_val))
    rejected = _fisher_rejection_table(n1_val, n2_val, alpha_val)
    return _power_from_rejection_table(n1_val, n2_val, p1_val, p2_val, rejected, lg)


def exact_two_proportion_mde(
    n1: int,
    n2: int,
    baseline_rate: float,
    *,
    alpha: float = DEFAULT_ALPHA,
    target_power: float = DEFAULT_TARGET_POWER,
    direction: Literal["increase", "decrease"] = "increase",
) -> tuple[float | None, MdeDirection]:
    """Compute exact directional minimum-detectable risk difference (MDE) at target_power."""
    n1_val, n2_val, alpha_val, p0 = _validate_power_inputs(
        n1, n2, alpha, baseline_rate, target_power=target_power
    )
    dir_val = _require_mde_direction(direction)
    tp_val = float(target_power)
    if n1_val == 0 or n2_val == 0:
        return None, "unattainable"

    lg = _log_factorials(max(n1_val, n2_val))
    rejected = _fisher_rejection_table(n1_val, n2_val, alpha_val)

    if dir_val == "increase":
        span = 1.0 - p0
        if span <= 0.0 or (
            _power_from_rejection_table(n1_val, n2_val, p0, 1.0, rejected, lg) < tp_val
        ):
            return None, "unattainable"
        lo = 0.0
        hi = span
        for _ in range(MDE_BISECTION_STEPS):
            mid = 0.5 * (lo + hi)
            if _power_from_rejection_table(n1_val, n2_val, p0, p0 + mid, rejected, lg) >= tp_val:
                hi = mid
            else:
                lo = mid
        return hi, "increase"

    span = p0
    if span <= 0.0 or _power_from_rejection_table(n1_val, n2_val, p0, 0.0, rejected, lg) < tp_val:
        return None, "unattainable"
    lo = 0.0
    hi = span
    for _ in range(MDE_BISECTION_STEPS):
        mid = 0.5 * (lo + hi)
        if _power_from_rejection_table(n1_val, n2_val, p0, p0 - mid, rejected, lg) >= tp_val:
            hi = mid
        else:
            lo = mid
    return hi, "decrease"


def _build_comparator_arms(
    resolved_units: Sequence[_ResolvedBiologicalUnit],
    comparator_mode: ComparatorMode,
) -> list[ComparatorArmSummary]:
    """Group resolved independent biological/exposure units into comparator arms."""
    arms_units: dict[str, list[_ResolvedBiologicalUnit]] = {}

    for unit in resolved_units:
        if (
            unit["outcome_severe"] is None
            or unit["identification_tier"] != "voucher_or_genetic_species"
        ):
            continue

        if comparator_mode == "identified_species":
            arm_label = unit["canonical_taxon"]
        else:
            stage = unit["life_stage"]
            if stage == "adult":
                arm_label = "adult"
            elif stage in {"medusa", "larval"}:
                arm_label = "medusa_or_larval"
            else:
                continue

        arms_units.setdefault(arm_label, []).append(unit)

    summaries: list[ComparatorArmSummary] = []
    for arm_label, units in arms_units.items():
        n_units = len(units)
        n_severe = sum(1 for unit in units if unit["outcome_severe"])
        source_taxa = sorted({taxon for unit in units for taxon in unit["reported_taxa"]})
        stage_counts: dict[str, int] = {}
        material_ids: set[str] = set()
        occurrence_ids: set[str] = set()
        event_ids: set[str] = set()
        unit_ids: list[str] = []
        for unit in units:
            stage = unit["life_stage"]
            stage_counts[stage] = stage_counts.get(stage, 0) + 1
            material_ids.update(unit["material_entity_ids"])
            occurrence_ids.update(unit["occurrence_ids"])
            event_ids.update(unit["event_ids"])
            unit_ids.append(unit["unit_id"])
        summaries.append(
            {
                "arm_label": arm_label,
                "n_units": n_units,
                "n_severe": n_severe,
                "severe_rate": n_severe / n_units,
                "source_reported_taxa": source_taxa,
                "life_stage_counts": dict(sorted(stage_counts.items())),
                "material_entity_ids": sorted(material_ids),
                "occurrence_ids": sorted(occurrence_ids),
                "event_ids": sorted(event_ids),
                "biological_unit_ids": sorted(unit_ids),
            }
        )

    summaries.sort(key=lambda item: (-item["n_units"], item["arm_label"]))
    return summaries


def evaluate_irukandji_feasibility(
    records: Sequence[Mapping[str, object]],
    *,
    comparator_mode: ComparatorMode = "identified_species",
    alpha: float = DEFAULT_ALPHA,
    target_power: float = DEFAULT_TARGET_POWER,
    baseline_severe_rate: float = DEFAULT_BASELINE_SEVERE_RATE,
    target_risk_difference: float = DEFAULT_TARGET_RISK_DIFFERENCE,
    max_acceptable_mde: float = DEFAULT_MAX_ACCEPTABLE_MDE,
    min_linkage_completeness: float = DEFAULT_MIN_LINKAGE_COMPLETENESS,
) -> FeasibilityEvaluationResult:
    """Run full fail-closed taxonomic, Darwin Core, and exact power feasibility audit."""
    mode = _require_comparator_mode(comparator_mode)

    alpha_val = _require_finite_float(alpha, "alpha")
    target_power_val = _require_finite_float(target_power, "target_power")
    baseline_val = _require_finite_float(baseline_severe_rate, "baseline_severe_rate")
    delta_val = _require_finite_float(target_risk_difference, "target_risk_difference")
    max_mde_val = _require_finite_float(max_acceptable_mde, "max_acceptable_mde")
    min_link_val = _require_finite_float(min_linkage_completeness, "min_linkage_completeness")

    if not 0.0 < alpha_val < 1.0:
        raise ValueError("alpha must lie strictly between 0 and 1")
    if not 0.0 < target_power_val < 1.0:
        raise ValueError("target_power must lie strictly between 0 and 1")
    if not 0.0 <= baseline_val <= 1.0:
        raise ValueError("baseline_severe_rate must lie in [0, 1]")
    if not 0.0 < delta_val <= 1.0:
        raise ValueError("target_risk_difference must lie in (0, 1]")
    if not 0.0 < max_mde_val <= 1.0:
        raise ValueError("max_acceptable_mde must lie in (0, 1]")
    if not 0.0 < min_link_val <= 1.0:
        raise ValueError("min_linkage_completeness must lie in (0, 1]")

    if baseline_val + delta_val <= 1.0:
        alt_rate = baseline_val + delta_val
        target_direction: Literal["increase", "decrease"] = "increase"
    elif baseline_val - delta_val >= 0.0:
        alt_rate = baseline_val - delta_val
        target_direction = "decrease"
    else:
        raise ValueError(
            "target_risk_difference cannot be applied to baseline_severe_rate within [0, 1]"
        )

    validated = validate_specimen_records(records)
    taxonomic_audit = audit_taxonomic_deduplication(validated)
    linkage_audit, resolved_units = _partition_biological_units(validated)
    comparator_arms = _build_comparator_arms(resolved_units, mode)

    if len(comparator_arms) >= 2:
        arm_a = comparator_arms[0]
        arm_b = comparator_arms[1]
        n1 = arm_a["n_units"]
        n2 = arm_b["n_units"]
        achieved_power = exact_two_proportion_power(n1, n2, baseline_val, alt_rate, alpha=alpha_val)
        mde_val, mde_dir = exact_two_proportion_mde(
            n1,
            n2,
            baseline_val,
            alpha=alpha_val,
            target_power=target_power_val,
            direction=target_direction,
        )
        obs_rd: float | None = arm_b["severe_rate"] - arm_a["severe_rate"]
        obs_p: float | None = fisher_exact_two_sided_p(arm_a["n_severe"], n1, arm_b["n_severe"], n2)
        primary_pair: list[str] | None = [arm_a["arm_label"], arm_b["arm_label"]]
        power_gate_passed = (
            achieved_power >= target_power_val and mde_val is not None and mde_val <= max_mde_val
        )
    else:
        n1 = comparator_arms[0]["n_units"] if comparator_arms else 0
        n2 = 0
        achieved_power = 0.0
        mde_val = None
        mde_dir = "unattainable"
        obs_rd = None
        obs_p = None
        primary_pair = None
        power_gate_passed = False

    linkage_reasons: list[str] = []
    if not linkage_audit["dwc_separation_preserved"]:
        linkage_reasons.append("dwc_triad_identifiers_conflated")
    if not linkage_audit["biological_unit_resolution_preserved"]:
        linkage_reasons.append("unresolved_biological_unit_cluster")
    if linkage_audit["dwc_linkage_completeness_rate"] < min_link_val:
        linkage_reasons.append("incomplete_darwin_core_specimen_event_linkage")
    if linkage_audit["clinical_linkage_completeness_rate"] < min_link_val:
        linkage_reasons.append("unlinked_clinical_outcomes_below_completeness_threshold")

    comparator_reasons: list[str] = []
    if len(comparator_arms) < 2:
        comparator_reasons.append("fewer_than_two_qualified_comparator_arms")
        if (
            mode == "identified_species"
            and taxonomic_audit["synonym_pseudo_arm_inflation_detected"]
        ):
            comparator_reasons.append("synonym_collapse_leaves_single_species_arm")
        if taxonomic_audit["genus_only_records"] or taxonomic_audit["unverified_species_records"]:
            comparator_reasons.append("genus_only_or_unverified_records_excluded_from_arms")
    elif not power_gate_passed:
        if achieved_power < target_power_val:
            comparator_reasons.append("underpowered_exact_two_proportion")
        if mde_val is None or mde_val > max_mde_val:
            comparator_reasons.append("mde_unattainable_or_exceeds_threshold")
        if linkage_audit["multi_specimen_cluster_count"] > 0:
            comparator_reasons.append("specimen_clustering_reduced_independent_units")

    blocking_reasons = [*linkage_reasons, *comparator_reasons]
    if linkage_reasons:
        disposition: FeasibilityDisposition = "held_unlinked_specimen_event"
    elif comparator_reasons:
        disposition = "held_insufficient_comparator_evidence"
    else:
        disposition = "admitted_comparator_feasible"

    power_audit: PowerAuditResult = {
        "primary_pair": primary_pair,
        "arm_a_n": n1,
        "arm_b_n": n2,
        "alpha": alpha_val,
        "target_power": target_power_val,
        "baseline_severe_rate": baseline_val,
        "target_risk_difference": delta_val,
        "alternative_severe_rate": alt_rate,
        "max_acceptable_mde": max_mde_val,
        "achieved_power": achieved_power,
        "mde": mde_val,
        "mde_direction": mde_dir,
        "observed_risk_difference": obs_rd,
        "observed_fisher_exact_p": obs_p,
        "power_gate_passed": power_gate_passed,
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "promotes_v02_milestones": False,
        "admits_clinical_linkage": False,
        "comparator_mode": mode,
        "taxonomic_audit": taxonomic_audit,
        "linkage_audit": linkage_audit,
        "comparator_arms": comparator_arms,
        "power_audit": power_audit,
        "blocking_reasons": blocking_reasons,
        "disposition": disposition,
    }


def _make_record(
    prefix: str,
    idx: int,
    reported_taxon: str,
    life_stage: LifeStage,
    *,
    voucher_verified: bool = True,
    clinical_linked: bool = True,
    outcome_severe: bool | None = False,
    missing_material: bool = False,
    conflate_material_with_occurrence: bool = False,
    occurrence_id: str | None = None,
    event_id: str | None = None,
) -> dict[str, object]:
    occ_id = occurrence_id if occurrence_id is not None else f"{prefix}-OCC-{idx:04d}"
    evt_id = event_id if event_id is not None else f"{prefix}-EVT-{idx:04d}"
    if missing_material:
        mat_id: str | None = None
    elif conflate_material_with_occurrence:
        mat_id = occ_id
    else:
        mat_id = f"{prefix}-MAT-{idx:04d}"
    return {
        "record_id": f"{prefix}-REC-{idx:04d}",
        "reported_taxon": reported_taxon,
        "life_stage": life_stage,
        "material_entity_id": mat_id,
        "occurrence_id": occ_id,
        "event_id": evt_id,
        "voucher_or_genetic_verified": voucher_verified,
        "clinical_outcome_linked": clinical_linked,
        "outcome_severe": outcome_severe if clinical_linked else None,
    }


def _synthetic_severity(rng: random.Random, probability: float) -> bool:
    return rng.random() < probability


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuiteResult:
    """Run deterministic offline synthetic qualification scenarios for WP-V02-IRUKANDJI."""
    _require_non_negative_int(seed, "seed")
    rng = random.Random(seed)

    # Scenario 1: Historical synonyms + genus-only Morbakka sp. leave only one canonical arm.
    s1_records: list[dict[str, object]] = []
    idx = 1
    for label, count in (
        ("Alatina alata", 10),
        ("Alatina moseri", 10),
        ("Alatina mordens", 10),
    ):
        for _ in range(count):
            s1_records.append(
                _make_record(
                    "S1",
                    idx,
                    label,
                    "adult",
                    outcome_severe=_synthetic_severity(rng, 0.25),
                )
            )
            idx += 1
    for _ in range(12):
        s1_records.append(
            _make_record(
                "S1",
                idx,
                "Morbakka sp.",
                "adult",
                voucher_verified=False,
                outcome_severe=_synthetic_severity(rng, 0.45),
            )
        )
        idx += 1

    # Scenario 2: Unlinked clinical records + Darwin Core materialEntityID == occurrenceID.
    s2_records: list[dict[str, object]] = []
    idx = 1
    for _ in range(8):
        s2_records.append(
            _make_record(
                "S2",
                idx,
                "Alatina alata",
                "adult",
                conflate_material_with_occurrence=True,
                outcome_severe=_synthetic_severity(rng, 0.20),
            )
        )
        idx += 1
    for _ in range(8):
        s2_records.append(
            _make_record(
                "S2",
                idx,
                "Carukia barnesi",
                "adult",
                missing_material=True,
                clinical_linked=False,
            )
        )
        idx += 1

    # Scenario 3: Fully linked & verified sparse species arms -> exact power severely low.
    s3_records: list[dict[str, object]] = []
    idx = 1
    for label, count in (("Alatina alata", 3), ("Alatina moseri", 3)):
        for _ in range(count):
            s3_records.append(
                _make_record(
                    "S3",
                    idx,
                    label,
                    "adult",
                    outcome_severe=_synthetic_severity(rng, 0.20),
                )
            )
            idx += 1
    for _ in range(5):
        s3_records.append(
            _make_record(
                "S3",
                idx,
                "Carukia barnesi",
                "adult",
                outcome_severe=_synthetic_severity(rng, 0.45),
            )
        )
        idx += 1

    # Scenario 4: Sparse adult vs medusa/larval life-stage comparator.
    s4_records: list[dict[str, object]] = []
    idx = 1
    for _ in range(12):
        s4_records.append(
            _make_record(
                "S4",
                idx,
                "Alatina alata",
                "adult",
                outcome_severe=_synthetic_severity(rng, 0.20),
            )
        )
        idx += 1
    s4_stages: tuple[LifeStage, ...] = ("medusa", "medusa", "larval", "larval")
    for stage in s4_stages:
        s4_records.append(
            _make_record(
                "S4",
                idx,
                "Alatina mordens",
                stage,
                outcome_severe=_synthetic_severity(rng, 0.50),
            )
        )
        idx += 1

    # Scenario 5: Positive synthetic control for identified_species (with synonym merge).
    s5_records: list[dict[str, object]] = []
    idx = 1
    for label, count in (
        ("Alatina alata", 24),
        ("Alatina moseri", 22),
        ("Alatina mordens", 22),
    ):
        for _ in range(count):
            s5_records.append(
                _make_record(
                    "S5",
                    idx,
                    label,
                    "adult",
                    outcome_severe=_synthetic_severity(rng, 0.20),
                )
            )
            idx += 1
    for _ in range(68):
        s5_records.append(
            _make_record(
                "S5",
                idx,
                "Carukia barnesi",
                "adult",
                outcome_severe=_synthetic_severity(rng, 0.48),
            )
        )
        idx += 1

    # Scenario 6: Positive synthetic control for adult vs medusa/larval life-stage comparison.
    s6_records: list[dict[str, object]] = []
    idx = 1
    for _ in range(68):
        s6_records.append(
            _make_record(
                "S6",
                idx,
                "Alatina alata",
                "adult",
                outcome_severe=_synthetic_severity(rng, 0.20),
            )
        )
        idx += 1
    s6_stages: tuple[tuple[LifeStage, int], ...] = (("medusa", 34), ("larval", 34))
    for stage, count in s6_stages:
        for _ in range(count):
            s6_records.append(
                _make_record(
                    "S6",
                    idx,
                    "Alatina moseri",
                    stage,
                    outcome_severe=_synthetic_severity(rng, 0.48),
                )
            )
            idx += 1

    # Scenario 7: 68 distinct materialEntityIDs per species sharing one occurrence/event each.
    s7_records: list[dict[str, object]] = []
    idx = 1
    for _ in range(68):
        s7_records.append(
            _make_record(
                "S7",
                idx,
                "Alatina alata",
                "adult",
                outcome_severe=False,
                occurrence_id="S7-OCC-ALATINA",
                event_id="S7-EVT-ALATINA",
            )
        )
        idx += 1
    for _ in range(68):
        s7_records.append(
            _make_record(
                "S7",
                idx,
                "Carukia barnesi",
                "adult",
                outcome_severe=True,
                occurrence_id="S7-OCC-CARUKIA",
                event_id="S7-EVT-CARUKIA",
            )
        )
        idx += 1

    scenario_specs: list[
        tuple[str, str, ComparatorMode, FeasibilityDisposition, list[dict[str, object]]]
    ] = [
        (
            "synonym_inflation_and_genus_only_blocked",
            "Historical Alatina synonyms collapse into one arm while Morbakka sp. is excluded.",
            "identified_species",
            "held_insufficient_comparator_evidence",
            s1_records,
        ),
        (
            "unlinked_specimen_event_and_dwc_conflation_blocked",
            "Missing materialEntityID, unlinked outcomes, and DwC ID conflation trigger hold.",
            "identified_species",
            "held_unlinked_specimen_event",
            s2_records,
        ),
        (
            "sparse_verified_species_underpowered_blocked",
            "Linked voucher-verified Alatina alata vs Carukia barnesi arms (n=6 vs 5) lack power.",
            "identified_species",
            "held_insufficient_comparator_evidence",
            s3_records,
        ),
        (
            "life_stage_adult_vs_medusa_larval_sparse_blocked",
            "Sparse adult (n=12) vs medusa/larval (n=4) records fail exact power and MDE gates.",
            "life_stage",
            "held_insufficient_comparator_evidence",
            s4_records,
        ),
        (
            "qualified_species_comparator_feasible",
            "Positive synthetic control: 68 deduplicated Alatina alata vs 68 Carukia barnesi.",
            "identified_species",
            "admitted_comparator_feasible",
            s5_records,
        ),
        (
            "qualified_life_stage_comparator_feasible",
            "Positive synthetic control: 68 adult vs 68 medusa/larval Alatina alata units.",
            "life_stage",
            "admitted_comparator_feasible",
            s6_records,
        ),
        (
            "shared_occurrence_event_pseudoreplication_blocked",
            "68 distinct materialEntityIDs per species sharing one occurrence/event collapse to 1v1.",
            "identified_species",
            "held_insufficient_comparator_evidence",
            s7_records,
        ),
    ]

    scenarios: dict[str, ScenarioQualificationResult] = {}
    all_passed = True
    for name, description, mode, expected, payload in scenario_specs:
        evaluation = evaluate_irukandji_feasibility(payload, comparator_mode=mode)
        observed = evaluation["disposition"]
        passed = (
            observed == expected
            and evaluation["promotes_v02_milestones"] is False
            and evaluation["admits_clinical_linkage"] is False
        )
        all_passed = all_passed and passed
        scenarios[name] = {
            "description": description,
            "comparator_mode": mode,
            "expected_disposition": expected,
            "observed_disposition": observed,
            "passed": passed,
            "evaluation": evaluation,
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": "WP-V02-IRUKANDJI-FEASIBILITY-01",
        "milestones": ["V02.animal_evidence"],
        "seed": seed,
        "scope": SCOPE_NOTICE,
        "promotes_v02_milestones": False,
        "admits_clinical_linkage": False,
        "all_checks_passed": all_passed,
        "scenarios": scenarios,
    }


def build_method_spec() -> dict[str, object]:
    """Return the deterministic machine-readable method specification."""
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": "WP-V02-IRUKANDJI-FEASIBILITY-01",
        "milestones": ["V02.animal_evidence"],
        "scope": SCOPE_NOTICE,
        "promotes_v02_milestones": False,
        "admits_clinical_linkage": False,
        "record_schema": sorted(REQUIRED_RECORD_KEYS),
        "life_stages": list(LIFE_STAGE_MAP.keys()),
        "comparator_modes": list(COMPARATOR_MODE_MAP.keys()),
        "historical_synonyms": {
            "Alatina moseri": {
                "canonical_taxon": "Alatina alata",
                "reported_aphia_id": 289382,
                "canonical_aphia_id": 289378,
                "worms_disposition": "unaccepted_junior_synonym",
            },
            "Alatina mordens": {
                "canonical_taxon": "Alatina alata",
                "reported_aphia_id": 289381,
                "canonical_aphia_id": 289378,
                "worms_disposition": "unaccepted_synonym_via_a_moseri",
            },
        },
        "darwin_core_rules": {
            "distinct_triad": ["material_entity_id", "occurrence_id", "event_id"],
            "material_entity_distinct_from_occurrence_and_event": True,
            "occurrence_distinct_from_event": True,
            "independent_unit_clustering_keys": [
                "material_entity_id",
                "occurrence_id",
                "event_id",
            ],
            "unresolved_cluster_policy": "hold_unlinked_specimen_event",
            "min_linkage_completeness": DEFAULT_MIN_LINKAGE_COMPLETENESS,
        },
        "power_model": {
            "test_family": "exact_two_sided_fisher_irwin_product_binomial",
            "exact_mde_method": "bisection_over_exact_fisher_rejection_region",
            "max_exact_total_n": MAX_EXACT_TOTAL_N,
            "default_alpha": DEFAULT_ALPHA,
            "default_target_power": DEFAULT_TARGET_POWER,
            "default_baseline_severe_rate": DEFAULT_BASELINE_SEVERE_RATE,
            "default_target_risk_difference": DEFAULT_TARGET_RISK_DIFFERENCE,
            "default_max_acceptable_mde": DEFAULT_MAX_ACCEPTABLE_MDE,
        },
        "dispositions": [
            "held_unlinked_specimen_event",
            "held_insufficient_comparator_evidence",
            "admitted_comparator_feasible",
        ],
    }


def render_readme(suite: QualificationSuiteResult) -> str:
    """Render an MD013-compliant (<= 80 chars every line) summary README."""
    lines = [
        "# V02 Irukandji Taxonomic, Linkage, and Power Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies the",
        "V02.animal_evidence Irukandji fail-closed record validator, historical",
        "synonym canonicalization (Alatina moseri and Alatina mordens to",
        "Alatina alata), Darwin Core materialEntityID versus occurrenceID and",
        "eventID separation, independent biological/exposure unit clustering,",
        "and exact two-proportion power and MDE gates.",
        "",
        "## Qualification summary",
        "",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Promotes V02 milestones: {suite['promotes_v02_milestones']}.",
        f"- Admits clinical linkage: {suite['admits_clinical_linkage']}.",
    ]
    for name, item in suite["scenarios"].items():
        ev = item["evaluation"]
        pw = ev["power_audit"]
        link = ev["linkage_audit"]
        mde_val = pw["mde"]
        mde_text = f"{mde_val:.4f}" if mde_val is not None else "unattainable"
        lines.extend(
            [
                "",
                f"### {name}",
                "",
                "| Measure | Result |",
                "| --- | --- |",
                f"| Mode | {item['comparator_mode']} |",
                f"| Expected | {item['expected_disposition']} |",
                f"| Observed | {item['observed_disposition']} |",
                f"| DwC completeness | {link['dwc_linkage_completeness_rate']:.4f} |",
                f"| Independent units | {link['independent_biological_unit_count']} |",
                f"| Arm sizes | {pw['arm_a_n']} vs {pw['arm_b_n']} |",
                f"| Exact power | {pw['achieved_power']:.4f} |",
                f"| Exact MDE | {mde_text} |",
                f"| Check passed | {item['passed']} |",
            ]
        )
    lines.extend(
        [
            "",
            "## Governance boundary",
            "",
            "Synthetic scenarios qualify software and hold-gate logic only. Raw",
            "reported_taxon literals remain preserved, genus-only assignments",
            "(Morbakka sp.) stay separated from voucher-verified species arms,",
            "and this run neither promotes V02 milestones nor admits clinical",
            "linkage.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_artifacts(
    out_dir: Path,
    *,
    seed: int = QUALIFICATION_SEED,
) -> ArtifactReceipt:
    """Write deterministic qualification JSON, method spec, and README artifacts."""
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Output path already exists or is a symlink: {out_dir}")

    suite = run_qualification_suite(seed=seed)
    if not suite["all_checks_passed"]:
        raise RuntimeError("One or more V02 Irukandji qualification checks failed")
    spec = build_method_spec()
    readme = render_readme(suite)

    files: dict[str, bytes] = {
        "v02-irukandji-feasibility.json": (json.dumps(suite, indent=2) + "\n").encode("utf-8"),
        "method-spec.json": (json.dumps(spec, indent=2) + "\n").encode("utf-8"),
        "README.md": readme.encode("utf-8"),
    }

    out_dir.mkdir(parents=True, exist_ok=False)
    hashes: dict[str, str] = {}
    for filename, content in files.items():
        with (out_dir / filename).open("xb") as stream:
            stream.write(content)
        hashes[filename] = hashlib.sha256(content).hexdigest()

    return {
        "scope": SCOPE_NOTICE,
        "out_dir": str(out_dir),
        "promotes_v02_milestones": False,
        "admits_clinical_linkage": False,
        "all_checks_passed": suite["all_checks_passed"],
        "scenarios_evaluated": list(suite["scenarios"].keys()),
        "artifact_sha256": hashes,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT / OUT_DIR_DEFAULT,
        help="Fresh non-existent directory for deterministic qualification artifacts",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=QUALIFICATION_SEED,
        help="Deterministic random seed for synthetic qualification scenarios",
    )
    args = parser.parse_args(argv)
    receipt = write_qualification_artifacts(args.out_dir, seed=args.seed)
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
