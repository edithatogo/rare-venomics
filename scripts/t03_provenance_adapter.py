#!/usr/bin/env python3
"""T03.01/T03.02/T03.05 cohort provenance adapter, overlap graph, and N2 gate.

Scope: offline synthetic qualification only (promotes_t03_results=False,
admits_real_cohorts=False). Validates cohort/specimen provenance manifests
fail-closed, builds a deterministic bipartite participant/control overlap graph
to block shared-control, pooled-parental, small-arm, tissue/platform, and
low-coverage cohorts from independent external replication labeling, and
evaluates the deterministic T03.05 N2 decision rubric.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections import defaultdict, deque
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict, cast

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = 1
QUALIFICATION_SEED = 20261215
OUT_DIR_DEFAULT = Path("research/qualification/t03-provenance-adapter-2026-12-15")
SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; promotes_t03_results=False; admits_real_cohorts=False"
)

DEFAULT_MIN_CASES_PER_ARM = 5
DEFAULT_MIN_CONTROLS_PER_ARM = 5
DEFAULT_MIN_COMMON_PROBE_COVERAGE = 0.70
DEFAULT_REQUIRED_TISSUE = "whole_blood"
DEFAULT_ALLOWED_PLATFORMS: tuple[str, ...] = ("Illumina450K", "IlluminaEPIC")

DEFAULT_MIN_INDEPENDENT_COHORTS_FOR_P1 = 1
DEFAULT_MIN_INDEPENDENT_COHORTS_FOR_P2 = 2
DEFAULT_MIN_TESTED_REGIONS = 10
DEFAULT_MIN_REFERENCE_REGION_COVERAGE = 0.70
DEFAULT_MIN_SHARED_CONCORDANT_FOR_P1 = 3
DEFAULT_MIN_SHARED_CONCORDANT_FOR_P2 = 5
DEFAULT_MIN_DIVERGENT_FOR_P2 = 3
DEFAULT_MIN_CONCORDANT_FRACTION_FOR_P1 = 0.30

REQUIRED_MANIFEST_KEYS: frozenset[str] = frozenset(
    {
        "cohort_id",
        "disease_label",
        "platform",
        "tissue",
        "case_ids",
        "control_ids",
        "pooled_control",
        "parental_pool",
        "common_probe_count",
        "total_probe_count",
    }
)

REQUIRED_CONCORDANCE_KEYS: frozenset[str] = frozenset(
    {
        "n_tested_regions",
        "n_shared_concordant",
        "n_disease_divergent",
        "n_unresolved",
        "reference_region_coverage",
        "distinct_contribution_verified",
        "e5_e6_uncertainty_ready",
        "joint_contrast_covariance_verified",
    }
)

ParticipantRole = Literal["case", "control"]
OverlapKind = Literal["shared_control", "shared_case", "cross_role_participant"]
BlockingReason = Literal[
    "shared_control_overlap",
    "shared_case_overlap",
    "cross_role_participant_overlap",
    "pooled_control_assay",
    "pooled_parental_dna",
    "insufficient_case_arm",
    "missing_native_controls",
    "insufficient_control_arm",
    "incompatible_tissue",
    "incompatible_platform",
    "low_common_probe_coverage",
]
ReplicationLabel = Literal[
    "independent_external_replication",
    "shared_control_joint_model_required",
    "corroborative_or_descriptive_only",
    "blocked_ineligible",
]
N2Disposition = Literal[
    "p1_extension",
    "p2_combined_e5_e6",
    "supporting_context_only",
    "hold_or_stop",
]

CORROBORATIVE_ONLY_REASONS: frozenset[BlockingReason] = frozenset(
    {
        "pooled_control_assay",
        "pooled_parental_dna",
        "insufficient_case_arm",
        "missing_native_controls",
        "insufficient_control_arm",
    }
)


class ValidatedCohortManifest(TypedDict):
    cohort_id: str
    disease_label: str
    platform: str
    tissue: str
    case_ids: list[str]
    control_ids: list[str]
    pooled_control: bool
    parental_pool: bool
    common_probe_count: int
    total_probe_count: int
    common_probe_coverage: float


class BipartiteEdge(TypedDict):
    cohort_id: str
    participant_id: str
    role: ParticipantRole


class ParticipantOverlap(TypedDict):
    participant_id: str
    cohorts: list[str]
    roles_by_cohort: dict[str, ParticipantRole]
    overlap_kind: OverlapKind


class CohortOverlapEdge(TypedDict):
    cohort_a: str
    cohort_b: str
    shared_control_ids: list[str]
    shared_case_ids: list[str]
    cross_role_ids: list[str]
    total_shared_participants: int


class CohortProvenanceAssessment(TypedDict):
    cohort_id: str
    disease_label: str
    platform: str
    tissue: str
    n_cases: int
    n_controls: int
    pooled_control: bool
    parental_pool: bool
    common_probe_count: int
    total_probe_count: int
    common_probe_coverage: float
    shared_control_partners: list[str]
    shared_participant_partners: list[str]
    blocking_reasons: list[BlockingReason]
    admitted_as_independent_replication: bool
    requires_joint_model: bool
    replication_label: ReplicationLabel


class ProvenanceDependencyGraph(TypedDict):
    schema_version: int
    scope: str
    promotes_t03_results: Literal[False]
    admits_real_cohorts: Literal[False]
    thresholds: dict[str, object]
    cohort_nodes: list[str]
    participant_nodes: list[str]
    bipartite_edges: list[BipartiteEdge]
    participant_overlaps: list[ParticipantOverlap]
    cohort_overlap_edges: list[CohortOverlapEdge]
    dependency_components: list[list[str]]
    cohort_assessments: list[CohortProvenanceAssessment]
    independent_cohort_ids: list[str]
    joint_model_required_cohort_ids: list[str]
    blocked_cohort_ids: list[str]
    summary: dict[str, int]


class ValidatedConcordanceEvidence(TypedDict):
    n_tested_regions: int
    n_shared_concordant: int
    n_disease_divergent: int
    n_unresolved: int
    reference_region_coverage: float
    distinct_contribution_verified: bool
    e5_e6_uncertainty_ready: bool
    joint_contrast_covariance_verified: bool


class N2DecisionResult(TypedDict):
    schema_version: int
    scope: str
    promotes_t03_results: Literal[False]
    admits_real_cohorts: Literal[False]
    disposition: N2Disposition
    decision_reason: str
    e5_e6_handoff_eligible: bool
    n_independent_cohorts: int
    n_joint_model_cohorts: int
    n_blocked_cohorts: int
    n_tested_regions: int
    n_shared_concordant: int
    n_disease_divergent: int
    n_unresolved: int
    concordant_fraction: float
    divergent_fraction: float
    reference_region_coverage: float
    coverage_gate_passed: bool
    independent_provenance_gate_passed: bool
    joint_covariance_gate_passed: bool
    blocking_notes: list[str]


class ScenarioOutcome(TypedDict):
    scenario_name: str
    description: str
    expected_disposition: N2Disposition
    observed_disposition: N2Disposition
    expected_independent_cohorts: list[str]
    observed_independent_cohorts: list[str]
    expected_blocked_cohorts: list[str]
    observed_blocked_cohorts: list[str]
    blocked_independent_invariant_ok: bool
    check_passed: bool
    provenance_graph: ProvenanceDependencyGraph
    n2_decision: N2DecisionResult


class QualificationSuite(TypedDict):
    schema_version: int
    work_package: str
    milestones: list[str]
    seed: int
    scope: str
    promotes_t03_results: Literal[False]
    admits_real_cohorts: Literal[False]
    all_checks_passed: bool
    scenarios: dict[str, ScenarioOutcome]


class MethodSpec(TypedDict):
    schema_version: int
    work_package: str
    milestones: list[str]
    scope: str
    promotes_t03_results: Literal[False]
    admits_real_cohorts: Literal[False]
    required_manifest_fields: list[str]
    blocking_reasons: list[str]
    replication_labels: list[str]
    n2_dispositions: list[str]
    provenance_thresholds: dict[str, object]
    n2_thresholds: dict[str, object]
    governance_invariants: list[str]


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    promotes_t03_results: Literal[False]
    admits_real_cohorts: Literal[False]
    all_checks_passed: bool
    scenarios_evaluated: list[str]
    artifact_sha256: dict[str, str]


def _require_non_empty_str(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_strict_bool(value: object, field_name: str) -> bool:
    if type(value) is not bool:
        raise ValueError(f"{field_name} must be a boolean")
    return value


def _require_strict_int(value: object, field_name: str, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field_name} must be an integer >= {minimum}")
    return value


def _require_unit_float(value: object, field_name: str, *, allow_zero: bool = True) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a finite number")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{field_name} must be finite")
    lower_ok = numeric >= 0.0 if allow_zero else numeric > 0.0
    if not lower_ok or numeric > 1.0:
        bound = "[0.0, 1.0]" if allow_zero else "(0.0, 1.0]"
        raise ValueError(f"{field_name} must lie in {bound}")
    return numeric


def _require_mapping(value: object, name: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{name} must be a mapping")
    return cast(Mapping[str, object], value)


def _require_sequence(value: object, name: str) -> Sequence[object]:
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence):
        raise ValueError(f"{name} must be a sequence")
    return cast(Sequence[object], value)


def _require_id_sequence(
    value: object,
    field_name: str,
    *,
    allow_empty: bool,
) -> list[str]:
    items = _require_sequence(value, field_name)
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw_item in items:
        item = _require_non_empty_str(raw_item, f"{field_name} entry")
        if item in seen:
            raise ValueError(f"Duplicate identifier {item!r} in {field_name}")
        seen.add(item)
        cleaned.append(item)
    if not allow_empty and not cleaned:
        raise ValueError(f"{field_name} must be non-empty")
    return sorted(cleaned)


def validate_cohort_manifest(manifest: Mapping[str, object]) -> ValidatedCohortManifest:
    """Validate one cohort/specimen provenance manifest fail-closed."""
    _require_mapping(manifest, "Cohort manifest")
    keys = set(manifest.keys())
    missing = sorted(REQUIRED_MANIFEST_KEYS - keys)
    extra = sorted(keys - REQUIRED_MANIFEST_KEYS)
    if missing or extra:
        raise ValueError(f"Cohort manifest keys mismatch; missing={missing}, unexpected={extra}")

    cohort_id = _require_non_empty_str(manifest["cohort_id"], "cohort_id")
    disease_label = _require_non_empty_str(manifest["disease_label"], "disease_label")
    platform = _require_non_empty_str(manifest["platform"], "platform")
    tissue = _require_non_empty_str(manifest["tissue"], "tissue")
    case_ids = _require_id_sequence(manifest["case_ids"], "case_ids", allow_empty=False)
    control_ids = _require_id_sequence(manifest["control_ids"], "control_ids", allow_empty=True)

    within_overlap = sorted(set(case_ids) & set(control_ids))
    if within_overlap:
        raise ValueError(
            f"Cohort {cohort_id!r} lists participant(s) as both case and control: {within_overlap}"
        )

    pooled_control = _require_strict_bool(manifest["pooled_control"], "pooled_control")
    parental_pool = _require_strict_bool(manifest["parental_pool"], "parental_pool")
    common_probe_count = _require_strict_int(
        manifest["common_probe_count"], "common_probe_count", minimum=0
    )
    total_probe_count = _require_strict_int(
        manifest["total_probe_count"], "total_probe_count", minimum=1
    )
    if common_probe_count > total_probe_count:
        raise ValueError(
            f"Cohort {cohort_id!r} common_probe_count ({common_probe_count}) "
            f"exceeds total_probe_count ({total_probe_count})"
        )

    return {
        "cohort_id": cohort_id,
        "disease_label": disease_label,
        "platform": platform,
        "tissue": tissue,
        "case_ids": case_ids,
        "control_ids": control_ids,
        "pooled_control": pooled_control,
        "parental_pool": parental_pool,
        "common_probe_count": common_probe_count,
        "total_probe_count": total_probe_count,
        "common_probe_coverage": round(common_probe_count / total_probe_count, 6),
    }


def validate_cohort_manifests(
    manifests: Sequence[Mapping[str, object]],
) -> list[ValidatedCohortManifest]:
    """Validate a non-empty collection of cohort manifests with unique cohort IDs."""
    _require_sequence(manifests, "manifests")
    if not manifests:
        raise ValueError("manifests must be non-empty")

    validated: list[ValidatedCohortManifest] = []
    seen_cohorts: set[str] = set()
    for raw in manifests:
        record = validate_cohort_manifest(raw)
        cohort_id = record["cohort_id"]
        if cohort_id in seen_cohorts:
            raise ValueError(f"Duplicate cohort_id in manifests: {cohort_id!r}")
        seen_cohorts.add(cohort_id)
        validated.append(record)
    return sorted(validated, key=lambda item: item["cohort_id"])


def build_provenance_dependency_graph(
    manifests: Sequence[Mapping[str, object]],
    *,
    min_cases_per_arm: int = DEFAULT_MIN_CASES_PER_ARM,
    min_controls_per_arm: int = DEFAULT_MIN_CONTROLS_PER_ARM,
    min_common_probe_coverage: float = DEFAULT_MIN_COMMON_PROBE_COVERAGE,
    reference_tissue: str = DEFAULT_REQUIRED_TISSUE,
    compatible_platforms: Sequence[str] = DEFAULT_ALLOWED_PLATFORMS,
) -> ProvenanceDependencyGraph:
    """Build deterministic bipartite participant/control overlap graph and provenance gates."""
    min_cases = _require_strict_int(min_cases_per_arm, "min_cases_per_arm", minimum=1)
    min_controls = _require_strict_int(min_controls_per_arm, "min_controls_per_arm", minimum=1)
    min_coverage = _require_unit_float(
        min_common_probe_coverage, "min_common_probe_coverage", allow_zero=False
    )
    req_tissue = _require_non_empty_str(reference_tissue, "reference_tissue")
    allowed_platforms_list = _require_id_sequence(
        compatible_platforms, "compatible_platforms", allow_empty=False
    )
    allowed_platforms = set(allowed_platforms_list)

    validated = validate_cohort_manifests(manifests)
    cohort_nodes = [item["cohort_id"] for item in validated]

    bipartite_edges: list[BipartiteEdge] = []
    participant_memberships: dict[str, list[tuple[str, ParticipantRole]]] = defaultdict(list)

    for record in validated:
        cohort_id = record["cohort_id"]
        for participant_id in record["case_ids"]:
            bipartite_edges.append(
                {"cohort_id": cohort_id, "participant_id": participant_id, "role": "case"}
            )
            participant_memberships[participant_id].append((cohort_id, "case"))
        for participant_id in record["control_ids"]:
            bipartite_edges.append(
                {"cohort_id": cohort_id, "participant_id": participant_id, "role": "control"}
            )
            participant_memberships[participant_id].append((cohort_id, "control"))

    bipartite_edges.sort(key=lambda edge: (edge["cohort_id"], edge["participant_id"], edge["role"]))
    participant_nodes = sorted(participant_memberships.keys())

    participant_overlaps: list[ParticipantOverlap] = []
    cohort_has_shared_control: set[str] = set()
    cohort_has_shared_case: set[str] = set()
    cohort_has_cross_role: set[str] = set()
    pair_shared_controls: dict[tuple[str, str], list[str]] = defaultdict(list)
    pair_shared_cases: dict[tuple[str, str], list[str]] = defaultdict(list)
    pair_cross_role: dict[tuple[str, str], list[str]] = defaultdict(list)
    shared_control_partners: dict[str, set[str]] = defaultdict(set)
    shared_participant_partners: dict[str, set[str]] = defaultdict(set)

    for participant_id in participant_nodes:
        memberships = sorted(participant_memberships[participant_id], key=lambda pair: pair[0])
        if len(memberships) < 2:
            continue
        roles_by_cohort: dict[str, ParticipantRole] = {
            cohort_id: role for cohort_id, role in memberships
        }
        roles_set = set(roles_by_cohort.values())
        if roles_set == {"control"}:
            overlap_kind: OverlapKind = "shared_control"
        elif roles_set == {"case"}:
            overlap_kind = "shared_case"
        else:
            overlap_kind = "cross_role_participant"

        involved_cohorts = [cohort_id for cohort_id, _ in memberships]
        participant_overlaps.append(
            {
                "participant_id": participant_id,
                "cohorts": involved_cohorts,
                "roles_by_cohort": roles_by_cohort,
                "overlap_kind": overlap_kind,
            }
        )

        for idx_a in range(len(memberships)):
            cohort_a, role_a = memberships[idx_a]
            for idx_b in range(idx_a + 1, len(memberships)):
                cohort_b, role_b = memberships[idx_b]
                pair_key = (cohort_a, cohort_b)
                shared_participant_partners[cohort_a].add(cohort_b)
                shared_participant_partners[cohort_b].add(cohort_a)
                if role_a == "control" and role_b == "control":
                    pair_shared_controls[pair_key].append(participant_id)
                    shared_control_partners[cohort_a].add(cohort_b)
                    shared_control_partners[cohort_b].add(cohort_a)
                    cohort_has_shared_control.add(cohort_a)
                    cohort_has_shared_control.add(cohort_b)
                elif role_a == "case" and role_b == "case":
                    pair_shared_cases[pair_key].append(participant_id)
                    cohort_has_shared_case.add(cohort_a)
                    cohort_has_shared_case.add(cohort_b)
                else:
                    pair_cross_role[pair_key].append(participant_id)
                    cohort_has_cross_role.add(cohort_a)
                    cohort_has_cross_role.add(cohort_b)

    all_pair_keys = sorted(
        set(pair_shared_controls.keys())
        | set(pair_shared_cases.keys())
        | set(pair_cross_role.keys())
    )
    cohort_overlap_edges: list[CohortOverlapEdge] = []
    adjacency: dict[str, set[str]] = {cohort_id: set() for cohort_id in cohort_nodes}
    for cohort_a, cohort_b in all_pair_keys:
        sc_ids = sorted(pair_shared_controls[(cohort_a, cohort_b)])
        case_shared = sorted(pair_shared_cases[(cohort_a, cohort_b)])
        cr_ids = sorted(pair_cross_role[(cohort_a, cohort_b)])
        cohort_overlap_edges.append(
            {
                "cohort_a": cohort_a,
                "cohort_b": cohort_b,
                "shared_control_ids": sc_ids,
                "shared_case_ids": case_shared,
                "cross_role_ids": cr_ids,
                "total_shared_participants": len(sc_ids) + len(case_shared) + len(cr_ids),
            }
        )
        adjacency[cohort_a].add(cohort_b)
        adjacency[cohort_b].add(cohort_a)

    visited: set[str] = set()
    dependency_components: list[list[str]] = []
    for cohort_id in cohort_nodes:
        if cohort_id in visited:
            continue
        component: list[str] = []
        queue: deque[str] = deque([cohort_id])
        visited.add(cohort_id)
        while queue:
            current = queue.popleft()
            component.append(current)
            for neighbor in sorted(adjacency[current]):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        dependency_components.append(sorted(component))
    dependency_components.sort(key=lambda comp: comp[0])

    cohort_assessments: list[CohortProvenanceAssessment] = []
    independent_cohort_ids: list[str] = []
    joint_model_required_cohort_ids: list[str] = []
    blocked_cohort_ids: list[str] = []

    for record in validated:
        cohort_id = record["cohort_id"]
        n_cases = len(record["case_ids"])
        n_controls = len(record["control_ids"])
        raw_coverage = record["common_probe_count"] / record["total_probe_count"]
        reasons: list[BlockingReason] = []

        if cohort_id in cohort_has_shared_control:
            reasons.append("shared_control_overlap")
        if cohort_id in cohort_has_shared_case:
            reasons.append("shared_case_overlap")
        if cohort_id in cohort_has_cross_role:
            reasons.append("cross_role_participant_overlap")
        if record["pooled_control"]:
            reasons.append("pooled_control_assay")
        if record["parental_pool"]:
            reasons.append("pooled_parental_dna")
        if n_cases < min_cases:
            reasons.append("insufficient_case_arm")
        if n_controls == 0:
            reasons.append("missing_native_controls")
        elif n_controls < min_controls:
            reasons.append("insufficient_control_arm")
        if record["tissue"] != req_tissue:
            reasons.append("incompatible_tissue")
        if record["platform"] not in allowed_platforms:
            reasons.append("incompatible_platform")
        if raw_coverage < min_coverage:
            reasons.append("low_common_probe_coverage")

        if not reasons:
            admitted_indep = True
            requires_joint = False
            label: ReplicationLabel = "independent_external_replication"
            independent_cohort_ids.append(cohort_id)
        elif reasons == ["shared_control_overlap"]:
            admitted_indep = False
            requires_joint = True
            label = "shared_control_joint_model_required"
            joint_model_required_cohort_ids.append(cohort_id)
            blocked_cohort_ids.append(cohort_id)
        elif set(reasons).issubset(CORROBORATIVE_ONLY_REASONS):
            admitted_indep = False
            requires_joint = False
            label = "corroborative_or_descriptive_only"
            blocked_cohort_ids.append(cohort_id)
        else:
            admitted_indep = False
            requires_joint = "shared_control_overlap" in reasons
            label = "blocked_ineligible"
            blocked_cohort_ids.append(cohort_id)

        cohort_assessments.append(
            {
                "cohort_id": cohort_id,
                "disease_label": record["disease_label"],
                "platform": record["platform"],
                "tissue": record["tissue"],
                "n_cases": n_cases,
                "n_controls": n_controls,
                "pooled_control": record["pooled_control"],
                "parental_pool": record["parental_pool"],
                "common_probe_count": record["common_probe_count"],
                "total_probe_count": record["total_probe_count"],
                "common_probe_coverage": record["common_probe_coverage"],
                "shared_control_partners": sorted(shared_control_partners[cohort_id]),
                "shared_participant_partners": sorted(shared_participant_partners[cohort_id]),
                "blocking_reasons": reasons,
                "admitted_as_independent_replication": admitted_indep,
                "requires_joint_model": requires_joint,
                "replication_label": label,
            }
        )

    n_shared_ctrl_nodes = sum(
        1 for item in participant_overlaps if item["overlap_kind"] == "shared_control"
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "promotes_t03_results": False,
        "admits_real_cohorts": False,
        "thresholds": {
            "min_cases_per_arm": min_cases,
            "min_controls_per_arm": min_controls,
            "min_common_probe_coverage": min_coverage,
            "reference_tissue": req_tissue,
            "compatible_platforms": allowed_platforms_list,
        },
        "cohort_nodes": cohort_nodes,
        "participant_nodes": participant_nodes,
        "bipartite_edges": bipartite_edges,
        "participant_overlaps": participant_overlaps,
        "cohort_overlap_edges": cohort_overlap_edges,
        "dependency_components": dependency_components,
        "cohort_assessments": cohort_assessments,
        "independent_cohort_ids": independent_cohort_ids,
        "joint_model_required_cohort_ids": joint_model_required_cohort_ids,
        "blocked_cohort_ids": blocked_cohort_ids,
        "summary": {
            "n_cohorts": len(cohort_nodes),
            "n_participants": len(participant_nodes),
            "n_bipartite_edges": len(bipartite_edges),
            "n_shared_control_participants": n_shared_ctrl_nodes,
            "n_total_overlapping_participants": len(participant_overlaps),
            "n_cohort_overlap_edges": len(cohort_overlap_edges),
            "n_dependency_components": len(dependency_components),
            "n_independent_cohorts": len(independent_cohort_ids),
            "n_joint_model_required_cohorts": len(joint_model_required_cohort_ids),
            "n_blocked_cohorts": len(blocked_cohort_ids),
        },
    }


def validate_concordance_evidence(
    evidence: Mapping[str, object],
) -> ValidatedConcordanceEvidence:
    """Validate concordance and coverage inputs for the T03.05 N2 gate fail-closed."""
    _require_mapping(evidence, "concordance_evidence")
    keys = set(evidence.keys())
    missing = sorted(REQUIRED_CONCORDANCE_KEYS - keys)
    extra = sorted(keys - REQUIRED_CONCORDANCE_KEYS)
    if missing or extra:
        raise ValueError(
            f"concordance_evidence keys mismatch; missing={missing}, unexpected={extra}"
        )

    n_tested = _require_strict_int(evidence["n_tested_regions"], "n_tested_regions", minimum=0)
    n_shared = _require_strict_int(
        evidence["n_shared_concordant"], "n_shared_concordant", minimum=0
    )
    n_divergent = _require_strict_int(
        evidence["n_disease_divergent"], "n_disease_divergent", minimum=0
    )
    n_unresolved = _require_strict_int(evidence["n_unresolved"], "n_unresolved", minimum=0)
    if n_shared + n_divergent + n_unresolved != n_tested:
        raise ValueError(
            "n_shared_concordant + n_disease_divergent + n_unresolved must equal n_tested_regions"
        )

    ref_coverage = _require_unit_float(
        evidence["reference_region_coverage"], "reference_region_coverage", allow_zero=True
    )
    distinct_ok = _require_strict_bool(
        evidence["distinct_contribution_verified"], "distinct_contribution_verified"
    )
    e5_e6_ok = _require_strict_bool(evidence["e5_e6_uncertainty_ready"], "e5_e6_uncertainty_ready")
    joint_cov_ok = _require_strict_bool(
        evidence["joint_contrast_covariance_verified"], "joint_contrast_covariance_verified"
    )

    return {
        "n_tested_regions": n_tested,
        "n_shared_concordant": n_shared,
        "n_disease_divergent": n_divergent,
        "n_unresolved": n_unresolved,
        "reference_region_coverage": round(ref_coverage, 6),
        "distinct_contribution_verified": distinct_ok,
        "e5_e6_uncertainty_ready": e5_e6_ok,
        "joint_contrast_covariance_verified": joint_cov_ok,
    }


def evaluate_n2_decision(
    provenance_graph: ProvenanceDependencyGraph,
    concordance_evidence: Mapping[str, object],
    *,
    min_independent_cohorts_for_p1: int = DEFAULT_MIN_INDEPENDENT_COHORTS_FOR_P1,
    min_independent_cohorts_for_p2: int = DEFAULT_MIN_INDEPENDENT_COHORTS_FOR_P2,
    min_tested_regions: int = DEFAULT_MIN_TESTED_REGIONS,
    min_reference_region_coverage: float = DEFAULT_MIN_REFERENCE_REGION_COVERAGE,
    min_shared_concordant_for_p1: int = DEFAULT_MIN_SHARED_CONCORDANT_FOR_P1,
    min_shared_concordant_for_p2: int = DEFAULT_MIN_SHARED_CONCORDANT_FOR_P2,
    min_divergent_for_p2: int = DEFAULT_MIN_DIVERGENT_FOR_P2,
    min_concordant_fraction_for_p1: float = DEFAULT_MIN_CONCORDANT_FRACTION_FOR_P1,
) -> N2DecisionResult:
    """Evaluate the deterministic T03.05 N2 decision rubric from provenance and concordance."""
    _require_mapping(provenance_graph, "provenance_graph")
    for assessment in provenance_graph["cohort_assessments"]:
        if (
            assessment["blocking_reasons"]
            and assessment["replication_label"] == "independent_external_replication"
        ):
            raise ValueError(
                f"Provenance invariant violated for blocked cohort {assessment['cohort_id']!r}"
            )

    min_indep_p1 = _require_strict_int(
        min_independent_cohorts_for_p1, "min_independent_cohorts_for_p1", minimum=1
    )
    min_indep_p2 = _require_strict_int(
        min_independent_cohorts_for_p2, "min_independent_cohorts_for_p2", minimum=1
    )
    min_tested = _require_strict_int(min_tested_regions, "min_tested_regions", minimum=1)
    min_ref_cov = _require_unit_float(
        min_reference_region_coverage, "min_reference_region_coverage", allow_zero=False
    )
    min_conc_p1 = _require_strict_int(
        min_shared_concordant_for_p1, "min_shared_concordant_for_p1", minimum=1
    )
    min_conc_p2 = _require_strict_int(
        min_shared_concordant_for_p2, "min_shared_concordant_for_p2", minimum=1
    )
    min_div_p2 = _require_strict_int(min_divergent_for_p2, "min_divergent_for_p2", minimum=1)
    min_conc_frac = _require_unit_float(
        min_concordant_fraction_for_p1, "min_concordant_fraction_for_p1", allow_zero=False
    )

    ev = validate_concordance_evidence(concordance_evidence)

    n_indep = len(provenance_graph["independent_cohort_ids"])
    n_joint = len(provenance_graph["joint_model_required_cohort_ids"])
    n_blocked = len(provenance_graph["blocked_cohort_ids"])
    n_tested = ev["n_tested_regions"]
    n_shared = ev["n_shared_concordant"]
    n_divergent = ev["n_disease_divergent"]
    n_unresolved = ev["n_unresolved"]
    ref_cov = ev["reference_region_coverage"]

    concordant_fraction = round(n_shared / n_tested, 6) if n_tested > 0 else 0.0
    divergent_fraction = round(n_divergent / n_tested, 6) if n_tested > 0 else 0.0
    resolved_count = n_shared + n_divergent

    coverage_ok = n_tested >= min_tested and ref_cov >= min_ref_cov
    indep_ok = n_indep >= min_indep_p1
    has_shared_control_or_blocked_mix = (
        n_joint > 0
        or any(
            assessment["requires_joint_model"]
            for assessment in provenance_graph["cohort_assessments"]
        )
        or (n_indep > 0 and n_blocked > 0)
    )
    joint_cov_ok = (not has_shared_control_or_blocked_mix) or ev[
        "joint_contrast_covariance_verified"
    ]

    blocking_notes: list[str] = []
    if not coverage_ok:
        blocking_notes.append("reference_region_coverage_or_tested_family_below_threshold")
    if not indep_ok:
        blocking_notes.append("no_independent_external_replication_cohort_verified")
    if not joint_cov_ok:
        blocking_notes.append("shared_control_joint_contrast_covariance_unverified")
    if resolved_count == 0:
        blocking_notes.append("all_tested_regions_unresolved_or_non_significant")

    if not coverage_ok:
        disposition: N2Disposition = "hold_or_stop"
        reason = "insufficient_region_coverage_or_tested_family"
    elif not joint_cov_ok:
        disposition = "hold_or_stop"
        reason = "unmodeled_shared_control_covariance"
    elif n_indep == 0 and n_joint == 0:
        disposition = "hold_or_stop"
        reason = "no_eligible_independent_or_joint_cohorts"
    elif resolved_count == 0:
        disposition = "hold_or_stop"
        reason = "no_resolved_cross_disease_effects"
    elif not indep_ok:
        disposition = "supporting_context_only"
        reason = "shared_control_joint_contrast_lacks_independent_replication"
    elif (
        n_indep >= min_indep_p2
        and ev["distinct_contribution_verified"]
        and ev["e5_e6_uncertainty_ready"]
        and n_shared >= min_conc_p2
        and n_divergent >= min_div_p2
    ):
        disposition = "p2_combined_e5_e6"
        reason = "distinct_cross_disease_transfer_and_divergence_verified"
    elif n_shared >= min_conc_p1 and concordant_fraction >= min_conc_frac:
        disposition = "p1_extension"
        reason = "independent_shared_concordance_supports_p1_extension"
    else:
        disposition = "supporting_context_only"
        reason = "insufficient_concordant_signal_for_p1_or_p2"

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "promotes_t03_results": False,
        "admits_real_cohorts": False,
        "disposition": disposition,
        "decision_reason": reason,
        "e5_e6_handoff_eligible": disposition == "p2_combined_e5_e6",
        "n_independent_cohorts": n_indep,
        "n_joint_model_cohorts": n_joint,
        "n_blocked_cohorts": n_blocked,
        "n_tested_regions": n_tested,
        "n_shared_concordant": n_shared,
        "n_disease_divergent": n_divergent,
        "n_unresolved": n_unresolved,
        "concordant_fraction": concordant_fraction,
        "divergent_fraction": divergent_fraction,
        "reference_region_coverage": ref_cov,
        "coverage_gate_passed": coverage_ok,
        "independent_provenance_gate_passed": indep_ok,
        "joint_covariance_gate_passed": joint_cov_ok,
        "blocking_notes": blocking_notes,
    }


def _make_ids(rng: random.Random, prefix: str, count: int) -> list[str]:
    tag = f"{rng.randrange(0, 16**4):04x}"
    return [f"{prefix}_{tag}_{idx:03d}" for idx in range(1, count + 1)]


def _evaluate_scenario(
    *,
    scenario_name: str,
    description: str,
    manifests: Sequence[Mapping[str, object]],
    concordance_evidence: Mapping[str, object],
    expected_disposition: N2Disposition,
    expected_independent_cohorts: Sequence[str],
    expected_blocked_cohorts: Sequence[str],
) -> ScenarioOutcome:
    graph = build_provenance_dependency_graph(manifests)
    decision = evaluate_n2_decision(graph, concordance_evidence)
    invariant_ok = all(
        item["replication_label"] != "independent_external_replication"
        for item in graph["cohort_assessments"]
        if item["blocking_reasons"]
    )
    exp_indep = sorted(expected_independent_cohorts)
    exp_blocked = sorted(expected_blocked_cohorts)
    check_passed = (
        decision["disposition"] == expected_disposition
        and graph["independent_cohort_ids"] == exp_indep
        and graph["blocked_cohort_ids"] == exp_blocked
        and invariant_ok
        and graph["promotes_t03_results"] is False
        and graph["admits_real_cohorts"] is False
        and decision["promotes_t03_results"] is False
        and decision["admits_real_cohorts"] is False
    )
    return {
        "scenario_name": scenario_name,
        "description": description,
        "expected_disposition": expected_disposition,
        "observed_disposition": decision["disposition"],
        "expected_independent_cohorts": exp_indep,
        "observed_independent_cohorts": graph["independent_cohort_ids"],
        "expected_blocked_cohorts": exp_blocked,
        "observed_blocked_cohorts": graph["blocked_cohort_ids"],
        "blocked_independent_invariant_ok": invariant_ok,
        "check_passed": check_passed,
        "provenance_graph": graph,
        "n2_decision": decision,
    }


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuite:
    """Run deterministic offline synthetic qualification scenarios for WP-T03-PROVENANCE-ADAPTER."""
    seed_val = _require_strict_int(seed, "seed", minimum=0)
    rng = random.Random(seed_val)

    clean_manifests: list[dict[str, object]] = [
        {
            "cohort_id": "SYN_KABUKI_REF_01",
            "disease_label": "Kabuki_KMT2D",
            "platform": "Illumina450K",
            "tissue": "whole_blood",
            "case_ids": _make_ids(rng, "KAB_CASE", 14),
            "control_ids": _make_ids(rng, "KAB_CTRL", 16),
            "pooled_control": False,
            "parental_pool": False,
            "common_probe_count": 380000,
            "total_probe_count": 450000,
        },
        {
            "cohort_id": "SYN_SOTOS_IND_01",
            "disease_label": "Sotos_NSD1",
            "platform": "IlluminaEPIC",
            "tissue": "whole_blood",
            "case_ids": _make_ids(rng, "SOT_CASE", 12),
            "control_ids": _make_ids(rng, "SOT_CTRL", 14),
            "pooled_control": False,
            "parental_pool": False,
            "common_probe_count": 375000,
            "total_probe_count": 450000,
        },
    ]

    shared_ctrl_ids = _make_ids(rng, "SHARED_BLOOD_CTRL", 20)
    shared_control_manifests: list[dict[str, object]] = [
        {
            "cohort_id": "SYN_GSE74432_SOTOS",
            "disease_label": "Sotos_NSD1",
            "platform": "Illumina450K",
            "tissue": "whole_blood",
            "case_ids": _make_ids(rng, "G74_SOT_CASE", 16),
            "control_ids": list(shared_ctrl_ids),
            "pooled_control": False,
            "parental_pool": False,
            "common_probe_count": 390000,
            "total_probe_count": 450000,
        },
        {
            "cohort_id": "SYN_GSE74432_WEAVER",
            "disease_label": "Weaver_EZH2",
            "platform": "Illumina450K",
            "tissue": "whole_blood",
            "case_ids": _make_ids(rng, "G74_WEA_CASE", 8),
            "control_ids": list(shared_ctrl_ids),
            "pooled_control": False,
            "parental_pool": False,
            "common_probe_count": 390000,
            "total_probe_count": 450000,
        },
    ]

    small_arm_manifests: list[dict[str, object]] = [
        {
            "cohort_id": "SYN_TBRS_SMALL_01",
            "disease_label": "TBRS_DNMT3A",
            "platform": "IlluminaEPIC",
            "tissue": "whole_blood",
            "case_ids": _make_ids(rng, "TBRS_CASE", 2),
            "control_ids": [],
            "pooled_control": False,
            "parental_pool": False,
            "common_probe_count": 360000,
            "total_probe_count": 450000,
        },
        {
            "cohort_id": "SYN_SOTOS_EPIC_POOL",
            "disease_label": "Sotos_NSD1",
            "platform": "IlluminaEPIC",
            "tissue": "whole_blood",
            "case_ids": _make_ids(rng, "EPIC_SOT_CASE", 3),
            "control_ids": _make_ids(rng, "EPIC_SOT_CTRL", 3),
            "pooled_control": True,
            "parental_pool": True,
            "common_probe_count": 365000,
            "total_probe_count": 450000,
        },
        {
            "cohort_id": "SYN_FIBRO_LOWCOV_01",
            "disease_label": "Weaver_EZH2",
            "platform": "TargetedBisulfite",
            "tissue": "dermal_fibroblast",
            "case_ids": _make_ids(rng, "FIB_CASE", 6),
            "control_ids": _make_ids(rng, "FIB_CTRL", 6),
            "pooled_control": False,
            "parental_pool": False,
            "common_probe_count": 120000,
            "total_probe_count": 450000,
        },
    ]

    divergent_manifests: list[dict[str, object]] = [
        {
            "cohort_id": "SYN_SOTOS_EXT_02",
            "disease_label": "Sotos_NSD1",
            "platform": "Illumina450K",
            "tissue": "whole_blood",
            "case_ids": _make_ids(rng, "EXT_SOT_CASE", 15),
            "control_ids": _make_ids(rng, "EXT_SOT_CTRL", 18),
            "pooled_control": False,
            "parental_pool": False,
            "common_probe_count": 395000,
            "total_probe_count": 450000,
        },
        {
            "cohort_id": "SYN_WEAVER_EXT_02",
            "disease_label": "Weaver_EZH2",
            "platform": "IlluminaEPIC",
            "tissue": "whole_blood",
            "case_ids": _make_ids(rng, "EXT_WEA_CASE", 10),
            "control_ids": _make_ids(rng, "EXT_WEA_CTRL", 14),
            "pooled_control": False,
            "parental_pool": False,
            "common_probe_count": 385000,
            "total_probe_count": 450000,
        },
    ]

    scenarios: dict[str, ScenarioOutcome] = {
        "clean_independent_concordant": _evaluate_scenario(
            scenario_name="clean_independent_concordant",
            description=(
                "Disjoint blood cohorts with compatible Illumina arrays, high common-probe "
                "coverage, and strong shared concordance supporting P1 extension."
            ),
            manifests=clean_manifests,
            concordance_evidence={
                "n_tested_regions": 20,
                "n_shared_concordant": 10,
                "n_disease_divergent": 2,
                "n_unresolved": 8,
                "reference_region_coverage": 0.85,
                "distinct_contribution_verified": False,
                "e5_e6_uncertainty_ready": False,
                "joint_contrast_covariance_verified": True,
            },
            expected_disposition="p1_extension",
            expected_independent_cohorts=["SYN_KABUKI_REF_01", "SYN_SOTOS_IND_01"],
            expected_blocked_cohorts=[],
        ),
        "shared_control_overlap": _evaluate_scenario(
            scenario_name="shared_control_overlap",
            description=(
                "GSE74432-style Sotos and Weaver blood arms sharing identical controls; "
                "blocked from independent external replication and held to supporting context."
            ),
            manifests=shared_control_manifests,
            concordance_evidence={
                "n_tested_regions": 20,
                "n_shared_concordant": 8,
                "n_disease_divergent": 4,
                "n_unresolved": 8,
                "reference_region_coverage": 0.86,
                "distinct_contribution_verified": True,
                "e5_e6_uncertainty_ready": True,
                "joint_contrast_covariance_verified": True,
            },
            expected_disposition="supporting_context_only",
            expected_independent_cohorts=[],
            expected_blocked_cohorts=["SYN_GSE74432_SOTOS", "SYN_GSE74432_WEAVER"],
        ),
        "small_arm_and_assay_defects": _evaluate_scenario(
            scenario_name="small_arm_and_assay_defects",
            description=(
                "Two TBRS cases without native controls, three EPIC Sotos cases with pooled "
                "parental DNA, and a low-coverage fibroblast arm; held at hold_or_stop."
            ),
            manifests=small_arm_manifests,
            concordance_evidence={
                "n_tested_regions": 6,
                "n_shared_concordant": 1,
                "n_disease_divergent": 0,
                "n_unresolved": 5,
                "reference_region_coverage": 0.28,
                "distinct_contribution_verified": False,
                "e5_e6_uncertainty_ready": False,
                "joint_contrast_covariance_verified": False,
            },
            expected_disposition="hold_or_stop",
            expected_independent_cohorts=[],
            expected_blocked_cohorts=[
                "SYN_FIBRO_LOWCOV_01",
                "SYN_SOTOS_EPIC_POOL",
                "SYN_TBRS_SMALL_01",
            ],
        ),
        "divergent_distinct_transfer": _evaluate_scenario(
            scenario_name="divergent_distinct_transfer",
            description=(
                "Two disjoint independent comparator cohorts with high coverage, distinct "
                "shared and disease-divergent signal, and E5/E6 readiness routing to P2."
            ),
            manifests=divergent_manifests,
            concordance_evidence={
                "n_tested_regions": 24,
                "n_shared_concordant": 7,
                "n_disease_divergent": 9,
                "n_unresolved": 8,
                "reference_region_coverage": 0.88,
                "distinct_contribution_verified": True,
                "e5_e6_uncertainty_ready": True,
                "joint_contrast_covariance_verified": True,
            },
            expected_disposition="p2_combined_e5_e6",
            expected_independent_cohorts=["SYN_SOTOS_EXT_02", "SYN_WEAVER_EXT_02"],
            expected_blocked_cohorts=[],
        ),
    }

    all_passed = all(item["check_passed"] for item in scenarios.values())
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": "WP-T03-PROVENANCE-ADAPTER-01",
        "milestones": ["T03.results"],
        "seed": seed_val,
        "scope": SCOPE_NOTICE,
        "promotes_t03_results": False,
        "admits_real_cohorts": False,
        "all_checks_passed": all_passed,
        "scenarios": scenarios,
    }


def build_method_spec() -> MethodSpec:
    """Build machine-readable method specification for WP-T03-PROVENANCE-ADAPTER-01."""
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": "WP-T03-PROVENANCE-ADAPTER-01",
        "milestones": ["T03.results"],
        "scope": SCOPE_NOTICE,
        "promotes_t03_results": False,
        "admits_real_cohorts": False,
        "required_manifest_fields": sorted(REQUIRED_MANIFEST_KEYS),
        "blocking_reasons": [
            "shared_control_overlap",
            "shared_case_overlap",
            "cross_role_participant_overlap",
            "pooled_control_assay",
            "pooled_parental_dna",
            "insufficient_case_arm",
            "missing_native_controls",
            "insufficient_control_arm",
            "incompatible_tissue",
            "incompatible_platform",
            "low_common_probe_coverage",
        ],
        "replication_labels": [
            "independent_external_replication",
            "shared_control_joint_model_required",
            "corroborative_or_descriptive_only",
            "blocked_ineligible",
        ],
        "n2_dispositions": [
            "p1_extension",
            "p2_combined_e5_e6",
            "supporting_context_only",
            "hold_or_stop",
        ],
        "provenance_thresholds": {
            "min_cases_per_arm": DEFAULT_MIN_CASES_PER_ARM,
            "min_controls_per_arm": DEFAULT_MIN_CONTROLS_PER_ARM,
            "min_common_probe_coverage": DEFAULT_MIN_COMMON_PROBE_COVERAGE,
            "reference_tissue": DEFAULT_REQUIRED_TISSUE,
            "compatible_platforms": list(DEFAULT_ALLOWED_PLATFORMS),
        },
        "n2_thresholds": {
            "min_independent_cohorts_for_p1": DEFAULT_MIN_INDEPENDENT_COHORTS_FOR_P1,
            "min_independent_cohorts_for_p2": DEFAULT_MIN_INDEPENDENT_COHORTS_FOR_P2,
            "min_tested_regions": DEFAULT_MIN_TESTED_REGIONS,
            "min_reference_region_coverage": DEFAULT_MIN_REFERENCE_REGION_COVERAGE,
            "min_shared_concordant_for_p1": DEFAULT_MIN_SHARED_CONCORDANT_FOR_P1,
            "min_shared_concordant_for_p2": DEFAULT_MIN_SHARED_CONCORDANT_FOR_P2,
            "min_divergent_for_p2": DEFAULT_MIN_DIVERGENT_FOR_P2,
            "min_concordant_fraction_for_p1": DEFAULT_MIN_CONCORDANT_FRACTION_FOR_P1,
        },
        "governance_invariants": [
            "Blocked cohorts can never be labeled independent_external_replication.",
            "Shared-control overlaps require joint contrast covariance modeling.",
            "Non-significant or unresolved regions never count as equivalence.",
            "Offline synthetic qualification never admits real cohorts or promotes T03.results.",
        ],
    }


def render_readme(suite: QualificationSuite) -> str:
    """Render an MD013-compliant (<= 80 chars/line) qualification README."""
    lines = [
        "# T03 Provenance Adapter, Overlap Graph, and N2 Gate Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies",
        "fail-closed cohort provenance validation, deterministic bipartite",
        "control and participant overlap detection, and the T03.05 N2 decision",
        "rubric for `T03.01`, `T03.02`, and `T03.05`.",
        "",
        "## Qualification summary",
        "",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Promotes T03 results: {suite['promotes_t03_results']}.",
        f"- Admits real cohorts: {suite['admits_real_cohorts']}.",
        "",
    ]
    for name, item in suite["scenarios"].items():
        graph_summary = item["provenance_graph"]["summary"]
        n2 = item["n2_decision"]
        lines.extend(
            [
                f"### {name}",
                "",
                "| Measure | Result |",
                "| --- | --- |",
                f"| Expected N2 | {item['expected_disposition']} |",
                f"| Observed N2 | {item['observed_disposition']} |",
                f"| Reason | {n2['decision_reason']} |",
                f"| Independent cohorts | {graph_summary['n_independent_cohorts']} |",
                f"| Blocked cohorts | {graph_summary['n_blocked_cohorts']} |",
                f"| Shared controls | {graph_summary['n_shared_control_participants']} |",
                f"| Ref coverage | {n2['reference_region_coverage']:.2f} |",
                f"| Check passed | {item['check_passed']} |",
                "",
            ]
        )
    lines.extend(
        [
            "## Governance boundary",
            "",
            "Synthetic scenarios qualify provenance and N2 decision logic only.",
            "This bundle does not ingest private or public clinical cohorts,",
            "freeze an N1 protocol, admit real cohorts, or promote `T03.results`.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_artifacts(
    out_dir: Path,
    *,
    seed: int = QUALIFICATION_SEED,
) -> ArtifactReceipt:
    """Write deterministic qualification JSON, method-spec JSON, and README."""
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Output path already exists or is a symlink: {out_dir}")

    suite = run_qualification_suite(seed=seed)
    if not suite["all_checks_passed"]:
        raise RuntimeError("One or more T03 provenance qualification checks failed")
    spec = build_method_spec()
    readme = render_readme(suite)

    qual_bytes = (json.dumps(suite, indent=2, allow_nan=False) + "\n").encode("utf-8")
    spec_bytes = (json.dumps(spec, indent=2, allow_nan=False) + "\n").encode("utf-8")
    files: dict[str, bytes] = {
        "t03-provenance-qualification.json": qual_bytes,
        "method-spec.json": spec_bytes,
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
        "promotes_t03_results": False,
        "admits_real_cohorts": False,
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
    out_dir = Path(args.out_dir)
    seed = int(args.seed)
    receipt = write_qualification_artifacts(out_dir, seed=seed)
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
