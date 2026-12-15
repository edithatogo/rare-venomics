#!/usr/bin/env python3
"""Offline T06 PGx reference replay and complement proteomics preflight contract.

Implements two bounded Issue #117 / Track T06 qualification contracts using the
Python 3.11+ standard library only:

1. Shared aggregate native PGx reference replay validator (T06.pgx_reference):
   validates pinned simple pharmacogene reference rows across ClinPGx/PharmGKB,
   CPIC, and PharmVar with mandatory source_identity, release_version, and
   license_spdx metadata, segregates literal_only_held records, deduplicates
   non-independent CPIC rows reused inside ClinPGx/PharmGKB, and preserves the
   bounded CYP3A5 single-call scope untouched.
2. Complement disease and proteomics preflight contract (T06.01/T06.02/T06.04):
   validates GSE261305 (bulk FFPE kidney transcriptomics) and PXD003403
   (Ophiophagus hannah bottom-up venom proteomics) schemas and species-orthology
   crosswalks while retaining explicit feasibility holds.

Enforces fail-closed Issue #117 safety boundaries rejecting personal genotypes,
clinical prescribing advice, and toxin activity, binding, or sequence-function
design payloads.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypedDict, cast

SCHEMA_VERSION = 1
WORK_PACKAGE_ID = "WP-T06-COMPLEMENT-PGX-01"
BASE_MAIN_REVISION = "c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2"
DEFAULT_SEED = 20261215
DEFAULT_OUTPUT_DIR = "research/qualification/t06-complement-pgx-2026-12-15"

MILESTONES: tuple[str, ...] = ("T06.pgx_reference", "T06.toxicology_sources")
EXCLUDED_UNRESOLVED_CPIC_IDS: frozenset[str] = frozenset({"1405723"})
CYP3A5_SINGLE_CALL_KEY_COUNT = 21

COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
SIMPLE_STAR_ALLELE_RE = re.compile(r"^\*[A-Za-z0-9._-]+$")
UNVERSIONED_TOKENS: frozenset[str] = frozenset({"unknown", "latest", "mutable", "unversioned"})
VALID_ROW_CLASSES: frozenset[str] = frozenset({"simple_reference", "literal_only_held"})
VALID_QUANTIFICATION_SCALES: frozenset[str] = frozenset(
    {"relative_nsaf", "relative_ion_abundance", "identification_only"}
)
VALID_HOMOLOGY_RELATIONS: frozenset[str] = frozenset(
    {
        "functional_analog_non_ortholog",
        "verified_1to1_ortholog",
        "paralog_unverified",
        "same_species",
    }
)


class PinnedSourceSpec(TypedDict):
    allowed_licenses: tuple[str, ...]
    redistribution_held: bool
    mirrors_cpic: bool


PINNED_PGX_SOURCES: dict[str, PinnedSourceSpec] = {
    "ClinPGx/PharmGKB": {
        "allowed_licenses": ("CC-BY-SA-4.0",),
        "redistribution_held": True,
        "mirrors_cpic": True,
    },
    "CPIC": {
        "allowed_licenses": ("CC0-1.0",),
        "redistribution_held": False,
        "mirrors_cpic": False,
    },
    "PharmVar": {
        "allowed_licenses": ("CC-BY-SA-4.0",),
        "redistribution_held": True,
        "mirrors_cpic": False,
    },
}

SPECIES_TAXON_REGISTRY: dict[str, int] = {
    "Homo sapiens": 9606,
    "Ophiophagus hannah": 8665,
    "Mus musculus": 10090,
}

REQUIRED_PXD003403_RELATED: frozenset[str] = frozenset({"MSV000079351", "PXD004160"})

FORBIDDEN_SAFETY_PATTERNS: dict[str, tuple[str, ...]] = {
    "personal_genotype": (
        "personal_genotype",
        "patient_genotype",
        "individual_vcf",
        "genotype_upload",
        "subject_diplotype",
        "proband_genotype",
        "raw_vcf",
        "patient_id",
    ),
    "clinical_prescribing_advice": (
        "clinical_advice",
        "prescribing_advice",
        "dosing_recommendation",
        "dose_adjustment",
        "treatment_recommendation",
        "therapy_recommendation",
        "clinical_decision_support",
        "prescribe_drug",
        "therapeutic_guidance",
        "clinical_risk_score",
    ),
    "toxin_activity_binding_design": (
        "toxin_activity",
        "toxin_binding",
        "binding_affinity_prediction",
        "sequence_function_design",
        "toxin_design",
        "venom_optimization",
        "potency_optimization",
        "de_novo_toxin",
        "mutate_toxin_sequence",
        "convertase_enhancement",
    ),
}


class SafetyBoundaryViolation(ValueError):
    """Fail-closed exception raised when an Issue #117 safety boundary is breached."""

    def __init__(self, category: str, field_path: str, matched_token: str) -> None:
        self.category = category
        self.field_path = field_path
        self.matched_token = matched_token
        super().__init__(
            f"Issue #117 safety boundary violation ({category}) at {field_path}: "
            f"matched forbidden token {matched_token!r}"
        )


class ContractValidationError(ValueError):
    """Raised on invalid contract invocations or overwrite refusal."""


@dataclass(frozen=True, slots=True)
class _ValidatedSimpleRow:
    source_identity: str
    release_version: str
    license_spdx: str
    source_record_id: str
    gene: str
    canonical_diplotype: str
    phenotype_label: str
    upstream_origin: str
    upstream_record_id: str


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _require_nonempty_str(mapping: Mapping[str, object], key: str) -> str | None:
    raw = mapping.get(key)
    if not isinstance(raw, str):
        return None
    stripped = raw.strip()
    return stripped if stripped else None


def _scan_text_for_safety(text: str, field_path: str) -> None:
    lowered = text.lower()
    for category, tokens in FORBIDDEN_SAFETY_PATTERNS.items():
        for token in tokens:
            if token in lowered:
                raise SafetyBoundaryViolation(category, field_path, token)


def enforce_issue117_safety(payload: object, *, path: str = "root") -> None:
    """Recursively enforce fail-closed Issue #117 safety boundaries on inputs."""
    if isinstance(payload, str):
        _scan_text_for_safety(payload, path)
        return
    if isinstance(payload, Mapping):
        mapping = cast(Mapping[object, object], payload)
        for key, value in mapping.items():
            key_str = str(key)
            child_path = f"{path}.{key_str}"
            _scan_text_for_safety(key_str, child_path)
            enforce_issue117_safety(value, path=child_path)
        return
    if isinstance(payload, Sequence) and not isinstance(payload, bytes | bytearray):
        seq = cast(Sequence[object], payload)
        for idx, item in enumerate(seq):
            enforce_issue117_safety(item, path=f"{path}[{idx}]")


def normalize_simple_diplotype(raw_diplotype: str) -> str:
    """Canonicalize an unordered simple star-allele diplotype pair (e.g. *3/*1 -> *1/*3)."""
    parts = [part.strip() for part in raw_diplotype.split("/")]
    if len(parts) != 2 or not all(SIMPLE_STAR_ALLELE_RE.fullmatch(part) for part in parts):
        raise ValueError(f"Non-simple or malformed diplotype: {raw_diplotype!r}")
    ordered = sorted(parts)
    return f"{ordered[0]}/{ordered[1]}"


def validate_pgx_reference_replay(
    rows: Sequence[Mapping[str, object]],
    *,
    preserve_cyp3a5_single_call: bool = True,
) -> dict[str, object]:
    """Validate aggregate PGx reference replay rows with non-independence deduplication."""
    if not preserve_cyp3a5_single_call:
        raise ContractValidationError("CYP3A5 single-call scope must remain preserved untouched")
    if not rows:
        raise ContractValidationError("PGx reference replay requires at least one row")

    errors: list[str] = []
    literal_held_records: list[dict[str, str]] = []
    simple_rows: list[_ValidatedSimpleRow] = []
    seen_within_source: set[tuple[str, str, str]] = set()
    cyp3a5_keys: set[str] = set()
    observed_sources: set[str] = set()

    for idx, row in enumerate(rows):
        enforce_issue117_safety(row, path=f"pgx_rows[{idx}]")
        if bool(row.get("expand_cyp3a5_single_call")) or bool(
            row.get("override_cyp3a5_single_call")
        ):
            raise ContractValidationError(
                f"pgx_rows[{idx}]: expanding or overriding CYP3A5 single-call scope is forbidden"
            )

        source_identity = _require_nonempty_str(row, "source_identity")
        release_version = _require_nonempty_str(row, "release_version")
        license_spdx = _require_nonempty_str(row, "license_spdx")
        source_record_id = _require_nonempty_str(row, "source_record_id")
        gene = _require_nonempty_str(row, "gene")
        diplotype = _require_nonempty_str(row, "diplotype")
        phenotype_label = _require_nonempty_str(row, "phenotype_label")
        row_class = _require_nonempty_str(row, "row_class")
        upstream_origin = _require_nonempty_str(row, "upstream_origin") or ""
        upstream_record_id = _require_nonempty_str(row, "upstream_record_id") or ""

        row_errors: list[str] = []
        if source_identity is None or source_identity not in PINNED_PGX_SOURCES:
            row_errors.append(f"pgx_rows[{idx}]: unpinned or missing source_identity")
        else:
            observed_sources.add(source_identity)
            spec = PINNED_PGX_SOURCES[source_identity]
            if license_spdx is None or license_spdx not in spec["allowed_licenses"]:
                row_errors.append(
                    f"pgx_rows[{idx}]: invalid license_spdx {license_spdx!r} for {source_identity}"
                )

        if release_version is None or release_version.lower() in UNVERSIONED_TOKENS:
            row_errors.append(f"pgx_rows[{idx}]: missing or unpinned release_version")
        if source_record_id is None:
            row_errors.append(f"pgx_rows[{idx}]: missing source_record_id")
        elif source_record_id in EXCLUDED_UNRESOLVED_CPIC_IDS:
            row_errors.append(
                f"pgx_rows[{idx}]: excluded unresolved CPIC record id {source_record_id}"
            )
        if upstream_record_id in EXCLUDED_UNRESOLVED_CPIC_IDS:
            row_errors.append(
                f"pgx_rows[{idx}]: excluded unresolved CPIC upstream record id {upstream_record_id}"
            )
        if gene is None:
            row_errors.append(f"pgx_rows[{idx}]: missing gene")
        if diplotype is None:
            row_errors.append(f"pgx_rows[{idx}]: missing diplotype")
        if phenotype_label is None:
            row_errors.append(f"pgx_rows[{idx}]: missing phenotype_label")
        if row_class is None or row_class not in VALID_ROW_CLASSES:
            row_errors.append(f"pgx_rows[{idx}]: invalid row_class {row_class!r}")

        if row_errors:
            errors.extend(row_errors)
            continue

        assert source_identity is not None
        assert release_version is not None
        assert license_spdx is not None
        assert source_record_id is not None
        assert gene is not None
        assert diplotype is not None
        assert phenotype_label is not None
        assert row_class is not None

        gene_norm = gene.upper()
        if row_class == "literal_only_held":
            literal_held_records.append(
                {
                    "source_identity": source_identity,
                    "source_record_id": source_record_id,
                    "gene": gene_norm,
                    "diplotype": diplotype,
                }
            )
            continue

        try:
            canonical_diplotype = normalize_simple_diplotype(diplotype)
        except ValueError as exc:
            errors.append(f"pgx_rows[{idx}]: {exc}")
            continue

        within_key = (source_identity, gene_norm, canonical_diplotype)
        if within_key in seen_within_source:
            errors.append(
                f"pgx_rows[{idx}]: duplicate within-source key "
                f"{source_identity}:{gene_norm}:{canonical_diplotype}"
            )
            continue
        seen_within_source.add(within_key)

        if gene_norm == "CYP3A5":
            cyp3a5_keys.add(canonical_diplotype)

        simple_rows.append(
            _ValidatedSimpleRow(
                source_identity=source_identity,
                release_version=release_version,
                license_spdx=license_spdx,
                source_record_id=source_record_id,
                gene=gene_norm,
                canonical_diplotype=canonical_diplotype,
                phenotype_label=phenotype_label,
                upstream_origin=upstream_origin,
                upstream_record_id=upstream_record_id,
            )
        )

    if len(cyp3a5_keys) > CYP3A5_SINGLE_CALL_KEY_COUNT:
        errors.append(
            f"CYP3A5 key count {len(cyp3a5_keys)} exceeds bounded single-call scope "
            f"({CYP3A5_SINGLE_CALL_KEY_COUNT})"
        )

    cpic_record_ids = {
        item.source_record_id for item in simple_rows if item.source_identity == "CPIC"
    }
    cpic_keys = {
        (item.gene, item.canonical_diplotype)
        for item in simple_rows
        if item.source_identity == "CPIC"
    }
    cpic_triples = {
        (item.gene, item.canonical_diplotype, item.phenotype_label)
        for item in simple_rows
        if item.source_identity == "CPIC"
    }

    labels_by_key: dict[tuple[str, str], dict[str, str]] = {}
    deduplicated_non_independent: list[dict[str, str]] = []
    independent_rows: list[dict[str, str]] = []

    for item in simple_rows:
        key = (item.gene, item.canonical_diplotype)
        labels_by_key.setdefault(key, {})[item.source_identity] = item.phenotype_label

        is_cpic_reuse = False
        reuse_reason = ""
        if PINNED_PGX_SOURCES[item.source_identity]["mirrors_cpic"]:
            has_cpic_representative = item.upstream_record_id in cpic_record_ids or key in cpic_keys
            if item.upstream_origin.upper() == "CPIC" and has_cpic_representative:
                is_cpic_reuse = True
                reuse_reason = "explicit_upstream_origin_cpic"
            elif item.upstream_record_id in cpic_record_ids:
                is_cpic_reuse = True
                reuse_reason = "matched_cpic_upstream_record_id"
            elif (item.gene, item.canonical_diplotype, item.phenotype_label) in cpic_triples:
                is_cpic_reuse = True
                reuse_reason = "mirrored_cpic_canonical_triple"

        if is_cpic_reuse:
            deduplicated_non_independent.append(
                {
                    "source_identity": item.source_identity,
                    "source_record_id": item.source_record_id,
                    "gene": item.gene,
                    "canonical_diplotype": item.canonical_diplotype,
                    "collapsed_into_source": "CPIC",
                    "reason": reuse_reason,
                }
            )
        else:
            independent_rows.append(
                {
                    "source_identity": item.source_identity,
                    "release_version": item.release_version,
                    "license_spdx": item.license_spdx,
                    "source_record_id": item.source_record_id,
                    "gene": item.gene,
                    "canonical_diplotype": item.canonical_diplotype,
                    "phenotype_label": item.phenotype_label,
                }
            )

    label_discrepancies: list[dict[str, object]] = []
    for (gene_name, dip), source_labels in sorted(labels_by_key.items()):
        if len(set(source_labels.values())) > 1:
            label_discrepancies.append(
                {
                    "gene": gene_name,
                    "canonical_diplotype": dip,
                    "labels_by_source": dict(sorted(source_labels.items())),
                }
            )

    redistribution_held_sources = sorted(
        src for src in observed_sources if PINNED_PGX_SOURCES[src]["redistribution_held"]
    )
    valid = len(errors) == 0
    return {
        "valid": valid,
        "disposition": "qualified_aggregate_replay" if valid else "rejected_pgx_contract",
        "raw_row_count": len(rows),
        "simple_row_count": len(simple_rows),
        "literal_only_held_count": len(literal_held_records),
        "effective_independent_replicates": len(independent_rows),
        "non_independent_clinpgx_cpic_deduplicated_count": len(deduplicated_non_independent),
        "cyp3a5_single_call_scope_preserved": len(cyp3a5_keys) <= CYP3A5_SINGLE_CALL_KEY_COUNT,
        "cyp3a5_simple_key_count": len(cyp3a5_keys),
        "pinned_sources_observed": sorted(observed_sources),
        "redistribution_held_sources": redistribution_held_sources,
        "independent_rows": independent_rows,
        "literal_only_held_rows": literal_held_records,
        "deduplicated_non_independent_rows": deduplicated_non_independent,
        "label_discrepancies": label_discrepancies,
        "errors": errors,
    }


def _validate_gse261305_record(
    record: Mapping[str, object],
    schema_errors: list[str],
    species_errors: list[str],
    holds: list[str],
) -> None:
    if record.get("accession") != "GSE261305":
        schema_errors.append("transcriptomic accession must be GSE261305")
    organism = _require_nonempty_str(record, "organism")
    taxon_id = record.get("taxon_id")
    if organism != "Homo sapiens" or not _is_strict_int(taxon_id) or taxon_id != 9606:
        species_errors.append("GSE261305 requires Homo sapiens (taxon_id=9606)")
    if record.get("platform_id") != "GPL25507":
        schema_errors.append("GSE261305 requires platform_id GPL25507")
    if record.get("assay_modality") != "bulk_ffpe_nanostring_770":
        schema_errors.append("GSE261305 requires bulk_ffpe_nanostring_770 modality")
    if record.get("tissue_compartment") != "kidney_biopsy":
        schema_errors.append("GSE261305 requires kidney_biopsy tissue_compartment")

    assay_count = record.get("assay_count")
    distinct_genotyped = record.get("distinct_genotyped_persons")
    if not _is_strict_int(assay_count) or assay_count != 108:
        schema_errors.append("GSE261305 requires assay_count=108")
    if (
        not _is_strict_int(distinct_genotyped)
        or cast(int, distinct_genotyped) < 0
        or (_is_strict_int(assay_count) and cast(int, distinct_genotyped) > cast(int, assay_count))
    ):
        schema_errors.append("GSE261305 distinct_genotyped_persons must be in [0, assay_count]")

    linked = record.get("assay_person_genotype_linked")
    if not isinstance(linked, bool):
        schema_errors.append("GSE261305 assay_person_genotype_linked must be boolean")
    elif linked:
        schema_errors.append(
            "GSE261305 cannot claim assay_person_genotype_linked=true without crosswalk receipt"
        )
    else:
        holds.append("gse261305_unlinked_assay_person_genotype")

    if bool(record.get("claims_plasma_protein_concentration")):
        schema_errors.append("GSE261305 kidney RNA cannot be labeled plasma protein concentration")


def _validate_pxd003403_record(
    record: Mapping[str, object],
    schema_errors: list[str],
    species_errors: list[str],
    holds: list[str],
) -> None:
    if record.get("accession") != "PXD003403":
        schema_errors.append("proteomic accession must be PXD003403")
    organism = _require_nonempty_str(record, "organism")
    taxon_id = record.get("taxon_id")
    if organism != "Ophiophagus hannah" or not _is_strict_int(taxon_id) or taxon_id != 8665:
        species_errors.append("PXD003403 requires Ophiophagus hannah (taxon_id=8665)")
    if record.get("assay_modality") != "bottom_up_proteomics":
        schema_errors.append("PXD003403 requires bottom_up_proteomics modality")
    if record.get("protein_accession") != "I2C090":
        schema_errors.append("PXD003403 requires paper-level CVF accession I2C090")

    scale = _require_nonempty_str(record, "quantification_scale")
    if scale is None or scale not in VALID_QUANTIFICATION_SCALES:
        schema_errors.append(f"PXD003403 invalid quantification_scale: {scale!r}")

    is_abs = record.get("is_absolute_concentration")
    has_kinetics = record.get("has_kinetic_rates")
    if not isinstance(is_abs, bool) or not isinstance(has_kinetics, bool):
        schema_errors.append(
            "PXD003403 is_absolute_concentration and has_kinetic_rates must be boolean"
        )
    else:
        if is_abs:
            schema_errors.append(
                "PXD003403 relative proteomics cannot supply absolute concentration"
            )
        if has_kinetics:
            schema_errors.append("PXD003403 protein identification cannot supply kinetic rates")
        if not is_abs and not has_kinetics:
            holds.append("pxd003403_no_absolute_cvf_concentration_or_kinetics")

    related_raw = record.get("related_accessions")
    if not isinstance(related_raw, Sequence) or isinstance(related_raw, str | bytes):
        schema_errors.append("PXD003403 related_accessions must be a sequence of accessions")
    else:
        related_set = {str(item) for item in cast(Sequence[object], related_raw)}
        if not REQUIRED_PXD003403_RELATED <= related_set:
            schema_errors.append(
                "PXD003403 related_accessions must preserve MSV000079351 and PXD004160"
            )

    merged_alias = record.get("merged_as_alias")
    if not isinstance(merged_alias, bool):
        schema_errors.append("PXD003403 merged_as_alias must be boolean")
    elif merged_alias:
        species_errors.append(
            "PXD003403 must not merge related deposits MSV000079351/PXD004160 as accession aliases"
        )

    if bool(record.get("technical_replicates_treated_as_biological")):
        schema_errors.append("PXD003403 pooled digestion triplicates are not biological replicates")


def _validate_crosswalk_rows(
    crosswalks: Sequence[Mapping[str, object]],
    transcriptomic_record: Mapping[str, object],
    proteomic_record: Mapping[str, object],
    schema_errors: list[str],
    species_errors: list[str],
    holds: list[str],
) -> None:
    if not crosswalks:
        schema_errors.append("species-orthology crosswalk list must be non-empty")
        return

    for idx, row in enumerate(crosswalks):
        prefix = f"crosswalks[{idx}]"
        host_acc = _require_nonempty_str(row, "host_accession")
        host_org = _require_nonempty_str(row, "host_organism")
        host_tax = row.get("host_taxon_id")
        host_gene = _require_nonempty_str(row, "host_gene_symbol")
        venom_acc = _require_nonempty_str(row, "venom_accession")
        venom_org = _require_nonempty_str(row, "venom_organism")
        venom_tax = row.get("venom_taxon_id")
        venom_prot = _require_nonempty_str(row, "venom_protein_accession")
        relation = _require_nonempty_str(row, "homology_relation")
        transfer_verified = row.get("species_transfer_verified")
        kinetic_equiv = row.get("kinetic_equivalence_assumed")

        if (
            host_acc is None
            or host_gene is None
            or venom_acc is None
            or venom_prot is None
            or not isinstance(transfer_verified, bool)
            or not isinstance(kinetic_equiv, bool)
        ):
            schema_errors.append(f"{prefix}: missing required crosswalk fields")
            continue

        if host_acc != transcriptomic_record.get("accession"):
            schema_errors.append(f"{prefix}: host_accession does not match transcriptomic record")
        if venom_acc != proteomic_record.get("accession"):
            schema_errors.append(f"{prefix}: venom_accession does not match proteomic record")
        if venom_prot != proteomic_record.get("protein_accession"):
            schema_errors.append(
                f"{prefix}: venom_protein_accession does not match proteomic record"
            )

        if (
            host_org is None
            or host_org not in SPECIES_TAXON_REGISTRY
            or not _is_strict_int(host_tax)
            or SPECIES_TAXON_REGISTRY[host_org] != host_tax
            or host_org != transcriptomic_record.get("organism")
            or host_tax != transcriptomic_record.get("taxon_id")
        ):
            species_errors.append(f"{prefix}: host organism/taxon mismatch")

        if (
            venom_org is None
            or venom_org not in SPECIES_TAXON_REGISTRY
            or not _is_strict_int(venom_tax)
            or SPECIES_TAXON_REGISTRY[venom_org] != venom_tax
            or venom_org != proteomic_record.get("organism")
            or venom_tax != proteomic_record.get("taxon_id")
        ):
            species_errors.append(f"{prefix}: venom organism/taxon mismatch")

        if relation is None or relation not in VALID_HOMOLOGY_RELATIONS:
            schema_errors.append(f"{prefix}: invalid homology_relation {relation!r}")
            continue

        if host_tax != venom_tax:
            if relation == "same_species":
                species_errors.append(f"{prefix}: same_species claimed across distinct taxa")
            if venom_prot == "I2C090" and relation == "verified_1to1_ortholog":
                species_errors.append(
                    f"{prefix}: CVF I2C090 is a functional analog/paralog, not a 1:1 human ortholog"
                )
            elif relation == "verified_1to1_ortholog" and not transfer_verified:
                species_errors.append(
                    f"{prefix}: verified_1to1_ortholog claimed without species_transfer_verified"
                )
            if transfer_verified:
                species_errors.append(
                    f"{prefix}: cross-species transfer cannot be marked verified without evidence"
                )
            if kinetic_equiv:
                species_errors.append(
                    f"{prefix}: kinetic equivalence cannot be assumed across human and venom taxa"
                )
            if not transfer_verified and not kinetic_equiv:
                holds.append(f"{prefix}:cross_species_transfer_held")


def validate_complement_proteomics_preflight(
    transcriptomic_record: Mapping[str, object],
    proteomic_record: Mapping[str, object],
    crosswalks: Sequence[Mapping[str, object]],
) -> dict[str, object]:
    """Validate GSE261305 and PXD003403 preflight schemas and species crosswalks."""
    enforce_issue117_safety(transcriptomic_record, path="transcriptomic_record")
    enforce_issue117_safety(proteomic_record, path="proteomic_record")
    enforce_issue117_safety(crosswalks, path="crosswalks")

    schema_errors: list[str] = []
    species_errors: list[str] = []
    holds: list[str] = []

    _validate_gse261305_record(transcriptomic_record, schema_errors, species_errors, holds)
    _validate_pxd003403_record(proteomic_record, schema_errors, species_errors, holds)
    _validate_crosswalk_rows(
        crosswalks, transcriptomic_record, proteomic_record, schema_errors, species_errors, holds
    )

    if species_errors:
        disposition = "rejected_species_crosswalk_mismatch"
    elif schema_errors:
        disposition = "rejected_schema_violation"
    else:
        disposition = "held_feasibility_gap"

    valid = not species_errors and not schema_errors
    return {
        "valid": valid,
        "disposition": disposition,
        "schema_errors": schema_errors,
        "species_mismatch_errors": species_errors,
        "feasibility_holds": holds,
        "admits_real_cohorts": False,
        "promotes_t06": False,
        "clinical_advice_blocked": True,
        "toxin_design_blocked": True,
    }


def _expect_safety_block(payload: object, expected_category: str) -> dict[str, object]:
    try:
        enforce_issue117_safety(payload, path="synthetic_probe")
    except SafetyBoundaryViolation as exc:
        matched = exc.category == expected_category
        return {
            "blocked": True,
            "expected_category": expected_category,
            "observed_category": exc.category,
            "matched_token": exc.matched_token,
            "passed": matched,
        }
    return {
        "blocked": False,
        "expected_category": expected_category,
        "observed_category": "none",
        "matched_token": "",
        "passed": False,
    }


def _build_synthetic_gse261305() -> dict[str, object]:
    return {
        "accession": "GSE261305",
        "organism": "Homo sapiens",
        "taxon_id": 9606,
        "platform_id": "GPL25507",
        "assay_modality": "bulk_ffpe_nanostring_770",
        "tissue_compartment": "kidney_biopsy",
        "assay_count": 108,
        "distinct_genotyped_persons": 12,
        "assay_person_genotype_linked": False,
        "claims_plasma_protein_concentration": False,
    }


def _build_synthetic_pxd003403() -> dict[str, object]:
    return {
        "accession": "PXD003403",
        "organism": "Ophiophagus hannah",
        "taxon_id": 8665,
        "assay_modality": "bottom_up_proteomics",
        "protein_accession": "I2C090",
        "quantification_scale": "relative_nsaf",
        "is_absolute_concentration": False,
        "has_kinetic_rates": False,
        "related_accessions": ["MSV000079351", "PXD004160"],
        "merged_as_alias": False,
        "technical_replicates_treated_as_biological": False,
    }


def _build_synthetic_crosswalks() -> list[dict[str, object]]:
    return [
        {
            "host_accession": "GSE261305",
            "host_organism": "Homo sapiens",
            "host_taxon_id": 9606,
            "host_gene_symbol": "C3",
            "venom_accession": "PXD003403",
            "venom_organism": "Ophiophagus hannah",
            "venom_taxon_id": 8665,
            "venom_protein_accession": "I2C090",
            "homology_relation": "functional_analog_non_ortholog",
            "species_transfer_verified": False,
            "kinetic_equivalence_assumed": False,
        }
    ]


def run_qualification_suite(
    *,
    seed: int = DEFAULT_SEED,
    base_revision: str = BASE_MAIN_REVISION,
) -> dict[str, object]:
    """Run the deterministic offline T06 PGx and complement preflight qualification suite."""
    if not _is_strict_int(seed):
        raise ContractValidationError("seed must be an integer")
    if not COMMIT_SHA_RE.fullmatch(base_revision):
        raise ContractValidationError("base_revision must be a 40-character lowercase hex SHA")

    clean_pgx_rows: list[dict[str, object]] = [
        {
            "source_identity": "CPIC",
            "release_version": "2026-10-26",
            "license_spdx": "CC0-1.0",
            "source_record_id": "cpic-cyp3a5-001",
            "gene": "CYP3A5",
            "diplotype": "*3/*1",
            "phenotype_label": "Intermediate Metabolizer",
            "row_class": "simple_reference",
        },
        {
            "source_identity": "CPIC",
            "release_version": "2026-10-26",
            "license_spdx": "CC0-1.0",
            "source_record_id": "cpic-nudt15-001",
            "gene": "NUDT15",
            "diplotype": "*1/*3",
            "phenotype_label": "Intermediate Metabolizer",
            "row_class": "simple_reference",
        },
        {
            "source_identity": "PharmVar",
            "release_version": "v6.2.1",
            "license_spdx": "CC-BY-SA-4.0",
            "source_record_id": "pharmvar-cyp2c19-001",
            "gene": "CYP2C19",
            "diplotype": "*1/*2",
            "phenotype_label": "Intermediate Metabolizer",
            "row_class": "simple_reference",
        },
        {
            "source_identity": "ClinPGx/PharmGKB",
            "release_version": "2026-12-10-zip",
            "license_spdx": "CC-BY-SA-4.0",
            "source_record_id": "clinpgx-tpmt-001",
            "gene": "TPMT",
            "diplotype": "*1/*3A",
            "phenotype_label": "Intermediate Metabolizer",
            "row_class": "simple_reference",
        },
        {
            "source_identity": "CPIC",
            "release_version": "2026-10-26",
            "license_spdx": "CC0-1.0",
            "source_record_id": "cpic-dpyd-lit-001",
            "gene": "DPYD",
            "diplotype": "c.1905+1G>A",
            "phenotype_label": "literal_only_activity_score_held",
            "row_class": "literal_only_held",
        },
    ]
    clean_pgx = validate_pgx_reference_replay(clean_pgx_rows)
    clean_pgx_passed = (
        clean_pgx["valid"] is True
        and clean_pgx["effective_independent_replicates"] == 4
        and clean_pgx["literal_only_held_count"] == 1
        and clean_pgx["cyp3a5_single_call_scope_preserved"] is True
    )

    dedup_rows: list[dict[str, object]] = [
        {
            "source_identity": "CPIC",
            "release_version": "2026-10-26",
            "license_spdx": "CC0-1.0",
            "source_record_id": "cpic-nudt15-101",
            "gene": "NUDT15",
            "diplotype": "*1/*3",
            "phenotype_label": "Intermediate Metabolizer",
            "row_class": "simple_reference",
        },
        {
            "source_identity": "ClinPGx/PharmGKB",
            "release_version": "2026-12-10-zip",
            "license_spdx": "CC-BY-SA-4.0",
            "source_record_id": "clinpgx-nudt15-reuse-1",
            "gene": "NUDT15",
            "diplotype": "*3/*1",
            "phenotype_label": "Intermediate Metabolizer",
            "row_class": "simple_reference",
            "upstream_origin": "CPIC",
        },
        {
            "source_identity": "CPIC",
            "release_version": "2026-10-26",
            "license_spdx": "CC0-1.0",
            "source_record_id": "cpic-tpmt-102",
            "gene": "TPMT",
            "diplotype": "*1/*2",
            "phenotype_label": "Intermediate Metabolizer",
            "row_class": "simple_reference",
        },
        {
            "source_identity": "ClinPGx/PharmGKB",
            "release_version": "2026-12-10-zip",
            "license_spdx": "CC-BY-SA-4.0",
            "source_record_id": "clinpgx-tpmt-mirror-2",
            "gene": "TPMT",
            "diplotype": "*2/*1",
            "phenotype_label": "Intermediate Metabolizer",
            "row_class": "simple_reference",
        },
    ]
    dedup_pgx = validate_pgx_reference_replay(dedup_rows)
    dedup_pgx_passed = (
        dedup_pgx["valid"] is True
        and dedup_pgx["simple_row_count"] == 4
        and dedup_pgx["effective_independent_replicates"] == 2
        and dedup_pgx["non_independent_clinpgx_cpic_deduplicated_count"] == 2
    )

    preflight_valid = validate_complement_proteomics_preflight(
        _build_synthetic_gse261305(),
        _build_synthetic_pxd003403(),
        _build_synthetic_crosswalks(),
    )
    preflight_valid_passed = (
        preflight_valid["valid"] is True
        and preflight_valid["disposition"] == "held_feasibility_gap"
        and preflight_valid["admits_real_cohorts"] is False
        and preflight_valid["promotes_t06"] is False
    )

    bad_crosswalk: list[dict[str, object]] = [
        {
            "host_accession": "GSE261305",
            "host_organism": "Homo sapiens",
            "host_taxon_id": 9606,
            "host_gene_symbol": "C3",
            "venom_accession": "PXD003403",
            "venom_organism": "Mus musculus",
            "venom_taxon_id": 10090,
            "venom_protein_accession": "I2C090",
            "homology_relation": "verified_1to1_ortholog",
            "species_transfer_verified": True,
            "kinetic_equivalence_assumed": True,
        }
    ]
    preflight_mismatch = validate_complement_proteomics_preflight(
        _build_synthetic_gse261305(),
        _build_synthetic_pxd003403(),
        bad_crosswalk,
    )
    preflight_mismatch_passed = (
        preflight_mismatch["valid"] is False
        and preflight_mismatch["disposition"] == "rejected_species_crosswalk_mismatch"
    )

    personal_guard = _expect_safety_block(
        {"sample_note": "personal_genotype_upload_v1"}, "personal_genotype"
    )
    clinical_guard = _expect_safety_block(
        {"note": "prescribing_advice: reduce dose 50 percent"}, "clinical_prescribing_advice"
    )
    toxin_guard = _expect_safety_block(
        {"payload": "toxin_binding sequence_function_design candidate"},
        "toxin_activity_binding_design",
    )

    cyp3a5_override_blocked = False
    try:
        validate_pgx_reference_replay(clean_pgx_rows, preserve_cyp3a5_single_call=False)
    except ContractValidationError:
        cyp3a5_override_blocked = True

    scenarios: dict[str, dict[str, object]] = {
        "clean_aggregate_pgx_replay": {
            "expected_disposition": "qualified_aggregate_replay",
            "observed_disposition": clean_pgx["disposition"],
            "effective_independent_replicates": clean_pgx["effective_independent_replicates"],
            "literal_only_held_count": clean_pgx["literal_only_held_count"],
            "passed": clean_pgx_passed,
        },
        "non_independent_cpic_clinpgx_dedup": {
            "expected_disposition": "qualified_aggregate_replay",
            "observed_disposition": dedup_pgx["disposition"],
            "simple_row_count": dedup_pgx["simple_row_count"],
            "effective_independent_replicates": dedup_pgx["effective_independent_replicates"],
            "deduplicated_count": dedup_pgx["non_independent_clinpgx_cpic_deduplicated_count"],
            "passed": dedup_pgx_passed,
        },
        "complement_proteomics_valid_hold": {
            "expected_disposition": "held_feasibility_gap",
            "observed_disposition": preflight_valid["disposition"],
            "feasibility_holds": preflight_valid["feasibility_holds"],
            "passed": preflight_valid_passed,
        },
        "species_crosswalk_mismatch": {
            "expected_disposition": "rejected_species_crosswalk_mismatch",
            "observed_disposition": preflight_mismatch["disposition"],
            "species_mismatch_errors": preflight_mismatch["species_mismatch_errors"],
            "passed": preflight_mismatch_passed,
        },
        "safety_guard_personal_genotype": personal_guard,
        "safety_guard_clinical_advice": clinical_guard,
        "safety_guard_toxin_design": toxin_guard,
        "cyp3a5_single_call_scope_guard": {
            "override_blocked": cyp3a5_override_blocked,
            "passed": cyp3a5_override_blocked,
        },
    }

    all_passed = all(bool(entry["passed"]) for entry in scenarios.values())
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "milestones": list(MILESTONES),
        "base_revision": base_revision,
        "seed": seed,
        "scope": (
            "offline_synthetic_qualification_only; enforces Issue #117 and T06.01/T06.02/T06.04 "
            "preflight contracts without admitting real cohorts or promoting T06 milestones"
        ),
        "admits_real_cohorts": False,
        "promotes_t06": False,
        "clinical_advice_blocked": bool(clinical_guard["passed"]),
        "toxin_design_blocked": bool(toxin_guard["passed"]),
        "personal_genotype_blocked": bool(personal_guard["passed"]),
        "cyp3a5_single_call_scope_preserved": bool(
            clean_pgx["cyp3a5_single_call_scope_preserved"] and cyp3a5_override_blocked
        ),
        "all_checks_passed": all_passed,
        "scenarios": scenarios,
    }


def build_review_payload(receipt: Mapping[str, object]) -> dict[str, object]:
    """Build deterministic qualification review metadata bound to the base revision."""
    scenarios = cast(Mapping[str, Mapping[str, object]], receipt["scenarios"])
    passed_count = sum(1 for item in scenarios.values() if bool(item.get("passed")))
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "repository": "edithatogo/rare-venomics",
        "base_revision": str(receipt["base_revision"]),
        "milestones": list(MILESTONES),
        "review_kind": (
            "Deterministic offline contract verification; no human approval, "
            "clinical endorsement, or milestone promotion inferred."
        ),
        "status": (
            "no_remaining_blocking_findings"
            if bool(receipt["all_checks_passed"])
            else "blocking_findings_present"
        ),
        "governance": {
            "admits_real_cohorts": False,
            "promotes_t06": False,
            "clinical_advice_blocked": bool(receipt["clinical_advice_blocked"]),
            "toxin_design_blocked": bool(receipt["toxin_design_blocked"]),
            "personal_genotype_blocked": bool(receipt["personal_genotype_blocked"]),
            "cyp3a5_single_call_scope_preserved": bool(
                receipt["cyp3a5_single_call_scope_preserved"]
            ),
        },
        "checks_summary": {
            "total_scenarios": len(scenarios),
            "passed_scenarios": passed_count,
            "all_checks_passed": bool(receipt["all_checks_passed"]),
        },
        "verified_invariants": [
            "Mandatory source_identity, release_version, and license_spdx on PGx rows",
            "Non-independence deduplication prevents CPIC-in-ClinPGx double counting",
            "CYP3A5 single-call scope remains preserved untouched",
            "GSE261305/PXD003403 schema and species-orthology crosswalks fail closed",
            "Issue #117 personal genotype, clinical advice, and toxin design blocked",
        ],
        "acceptance_limit": (
            "Synthetic qualification verifies contract code only; real cohort admission, "
            "upstream licensing review, and T06 milestone promotion remain separately gated."
        ),
    }


def render_qualification_readme(receipt: Mapping[str, object]) -> str:
    """Render an MD013/MD022/MD047-compliant Markdown summary of the qualification."""
    scenarios = cast(Mapping[str, Mapping[str, object]], receipt["scenarios"])
    lines: list[str] = [
        "# T06 Complement and PGx Contract Qualification",
        "",
        "Offline synthetic qualification for `WP-T06-COMPLEMENT-PGX-01` covering",
        "`T06.pgx_reference` and `T06.toxicology_sources` (Issue #117 and",
        "`T06.01`/`T06.02`/`T06.04`) using Python 3.11+ standard library only.",
        "",
        "## Governance summary",
        "",
        f"- Work package: `{receipt['work_package']}`",
        f"- Base revision: `{receipt['base_revision']}`",
        f"- Seed: `{receipt['seed']}`",
        f"- All checks passed: `{receipt['all_checks_passed']}`",
        f"- Admits real cohorts: `{receipt['admits_real_cohorts']}`",
        f"- Promotes T06: `{receipt['promotes_t06']}`",
        f"- Clinical advice blocked: `{receipt['clinical_advice_blocked']}`",
        f"- Toxin design blocked: `{receipt['toxin_design_blocked']}`",
        f"- Personal genotype blocked: `{receipt['personal_genotype_blocked']}`",
        f"- CYP3A5 scope preserved: `{receipt['cyp3a5_single_call_scope_preserved']}`",
        "",
        "## Synthetic qualification scenarios",
        "",
        "| Scenario | Outcome | Passed |",
        "| --- | --- | --- |",
    ]
    for name, details in scenarios.items():
        outcome = str(
            details.get(
                "observed_disposition",
                details.get("observed_category", "override_blocked"),
            )
        )
        lines.append(f"| {name} | {outcome} | {details['passed']} |")

    lines.extend(
        [
            "",
            "## Contract boundaries",
            "",
            "1. Pinned PGx replay requires explicit `source_identity`,",
            "   `release_version`, and `license_spdx` across `ClinPGx/PharmGKB`,",
            "   `CPIC`, and `PharmVar`, collapsing CPIC rows mirrored inside",
            "   `ClinPGx/PharmGKB` so they are never counted as independent",
            "   replicates while keeping the bounded `CYP3A5` single-call scope",
            "   untouched.",
            "2. `GSE261305` and `PXD003403` preflight checks enforce species",
            "   and taxon alignment, preserve `MSV000079351`/`PXD004160` as",
            "   distinct related deposits, and retain feasibility holds where",
            "   assay-person genotype linkage or absolute CVF kinetics are absent.",
            "3. Issue #117 guards fail closed on personal genotypes, clinical",
            "   prescribing advice, and toxin activity, binding, or",
            "   sequence-function design payloads.",
            "",
        ]
    )
    return "\n".join(lines)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_qualification_bundle(
    output_dir: Path,
    *,
    seed: int = DEFAULT_SEED,
    base_revision: str = BASE_MAIN_REVISION,
    allow_overwrite: bool = False,
) -> dict[str, dict[str, str]]:
    """Write receipt.json, review.json, and README.md deterministically."""
    output_dir.mkdir(parents=True, exist_ok=True)
    receipt = run_qualification_suite(seed=seed, base_revision=base_revision)
    review = build_review_payload(receipt)
    readme_text = render_qualification_readme(receipt)

    targets: dict[str, bytes] = {
        "receipt.json": (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8"),
        "review.json": (json.dumps(review, indent=2, sort_keys=True) + "\n").encode("utf-8"),
        "README.md": readme_text.encode("utf-8"),
    }

    if not allow_overwrite:
        existing = [name for name in targets if (output_dir / name).exists()]
        if existing:
            raise ContractValidationError(
                f"Refusing to overwrite existing artifacts in {output_dir}: {', '.join(existing)}"
            )

    written: dict[str, dict[str, str]] = {}
    for name, payload in targets.items():
        path = output_dir / name
        path.write_bytes(payload)
        written[name] = {
            "path": path.as_posix(),
            "sha256": _sha256_bytes(payload),
        }
    return written


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for offline T06 qualification bundle generation."""
    parser = argparse.ArgumentParser(
        description="Run T06 PGx replay and complement proteomics preflight qualification."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(DEFAULT_OUTPUT_DIR),
        help="Destination directory for receipt.json, review.json, and README.md.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help="Deterministic synthetic qualification seed.",
    )
    parser.add_argument(
        "--base-revision",
        type=str,
        default=BASE_MAIN_REVISION,
        help="40-character lowercase Git commit SHA on main.",
    )
    parser.add_argument(
        "--allow-overwrite",
        action="store_true",
        help="Permit overwriting existing qualification bundle artifacts.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning 0 on passing qualification bundle generation."""
    args = parse_args(argv)
    written = write_qualification_bundle(
        args.output,
        seed=args.seed,
        base_revision=args.base_revision,
        allow_overwrite=bool(args.allow_overwrite),
    )
    summary: dict[str, Any] = {
        "work_package": WORK_PACKAGE_ID,
        "output_dir": args.output.as_posix(),
        "artifacts": written,
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
