#!/usr/bin/env python3
"""T04 (E5) outcome-edge exclusion guard, source-removal ablations, and negative-transfer detector.

Scope: offline synthetic qualification for T04.05 and T04.06 only. Validates
version-bound ontology/regulatory prior graphs (GO, Reactome, regulatory) and
provenance DAGs fail-closed against held-out outcome leakage, runs leave-one-
source-out prior ablations under analytic normal-normal hierarchical shrinkage,
and flags negative transfer relative to unpooled and simple baselines. Does not
admit real clinical cohorts or promote T04.results.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
from collections import deque
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict, cast

DEFAULT_SEED: int = 20261215
Z_95: float = 1.959963984540054
ALLOWED_PRIOR_SOURCES: tuple[str, ...] = ("go", "reactome", "regulatory")
BASE_MAIN_REVISION: str = "c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2"
WORK_PACKAGE_ID: str = "WP-T04-NEG-TRANSFER-GUARD-01"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

DEFAULT_RESTRICTED_OUTCOME_TAGS: tuple[str, ...] = (
    "held_out_disease_outcome",
    "evaluation_cohort_effect",
    "post_holdout_hpo_assertion",
)


class OutcomeEdgeLeakageError(ValueError):
    """Raised fail-closed when a prior graph violates version or outcome-edge guards."""


class PriorSourceRelease(TypedDict):
    source: str
    release_version: str
    release_sha256: str
    frozen_before_holdout: bool


class ProvenanceNode(TypedDict):
    node_id: str
    source: str
    tags: list[str]
    parents: list[str]


class PriorEdge(TypedDict):
    edge_id: str
    source: str
    release_version: str
    module_id: str
    entity_id: str
    relation: str
    weight: float
    provenance_node_id: str
    provenance_tags: list[str]


class LeakageViolation(TypedDict):
    violation_type: Literal[
        "direct_outcome_tag",
        "transitive_outcome_path",
        "provenance_cycle",
        "unversioned_source",
        "release_mismatch",
        "unknown_provenance_node",
    ]
    subject_id: str
    detail: str
    path: list[str]


class PriorGraphAuditResult(TypedDict):
    passed: bool
    fail_closed: bool
    version_bound_sources: dict[str, str]
    edge_count: int
    source_edge_counts: dict[str, int]
    provenance_node_count: int
    cycle_detected: bool
    direct_leak_count: int
    transitive_leak_count: int
    violating_edge_ids: list[str]
    violations: list[LeakageViolation]


class StudyEffectRow(TypedDict):
    study_id: str
    disease: str
    entity_id: str
    region_id: str
    effect: float
    se: float
    n_cases: int
    n_controls: int
    overlap_group: str


class HoldoutPredictionRecord(TypedDict):
    study_id: str
    disease: str
    entity_id: str
    region_id: str
    observed_effect: float
    observed_se: float
    pred_mean: float
    pred_sd: float
    ci_low: float
    ci_high: float
    covered_95: bool
    log_predictive_score: float
    linked_training_studies: int
    shrinkage_weight: float


class ArmEvaluationMetrics(TypedDict):
    arm: str
    active_sources: list[str]
    dropped_source: str | None
    n_holdouts: int
    linked_holdout_fraction: float
    rmse: float
    mae: float
    mean_lps: float
    coverage_95: float
    delta_rmse_vs_unpooled: float
    delta_lps_vs_unpooled: float
    delta_rmse_vs_complete_pooling: float
    delta_lps_vs_complete_pooling: float
    delta_rmse_vs_data_only: float
    delta_lps_vs_data_only: float
    negative_transfer_detected: bool
    negative_transfer_reasons: list[str]
    predictions: list[HoldoutPredictionRecord]


class SourceContributionSummary(TypedDict):
    source: str
    arm_dropped: str
    delta_rmse_when_dropped: float
    delta_lps_when_dropped: float
    rmse_improved_when_dropped: bool
    lps_improved_when_dropped: bool
    harmful_source_flagged: bool


class AblationReport(TypedDict):
    regime: str
    expected_negative_transfer: bool
    k_studies: int
    n_holdouts: int
    prior_audit: PriorGraphAuditResult
    arms: dict[str, ArmEvaluationMetrics]
    source_contributions: list[SourceContributionSummary]
    full_prior_negative_transfer_detected: bool
    negative_transfer_detected: bool
    guard_check_passed: bool


class NegativeTransferGuardSuiteReport(TypedDict):
    schema_version: int
    work_package: str
    scope: str
    base_revision: str
    seed: int
    input_sha256: str
    admits_real_cohorts: bool
    promotes_t04: bool
    promotes_t04_results: bool
    all_checks_passed: bool
    outcome_edge_guard_controls: dict[str, PriorGraphAuditResult]
    regimes: list[AblationReport]


def _require_nonempty_str(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string; got {value!r}")
    return value.strip()


def _require_finite_float(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number; got {value!r}")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"{label} must be finite; got {value!r}")
    return num


def _require_positive_int(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{label} must be an integer > 0; got {value!r}")
    return value


def _require_bool(value: object, label: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{label} must be a bool; got {value!r}")
    return value


def _require_str_list(value: object, label: str) -> list[str]:
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{label} must be a list of strings; got {value!r}")
    items = cast(Sequence[object], value)
    return [_require_nonempty_str(item, f"{label}[{idx}]") for idx, item in enumerate(items)]


def validate_prior_sources(
    sources: Sequence[Mapping[str, object]],
) -> tuple[dict[str, PriorSourceRelease], list[LeakageViolation]]:
    """Validate version-bound ontology/regulatory source releases."""
    if not sources:
        raise ValueError("Prior sources registry must contain at least one source")
    registry: dict[str, PriorSourceRelease] = {}
    violations: list[LeakageViolation] = []
    for idx, item in enumerate(sources):
        src = _require_nonempty_str(item.get("source"), f"sources[{idx}].source")
        if src not in ALLOWED_PRIOR_SOURCES:
            raise ValueError(
                f"sources[{idx}].source must be one of {ALLOWED_PRIOR_SOURCES}; got {src!r}"
            )
        if src in registry:
            raise ValueError(f"Duplicate prior source release entry: {src}")
        version = _require_nonempty_str(
            item.get("release_version"), f"sources[{idx}].release_version"
        )
        digest = _require_nonempty_str(item.get("release_sha256"), f"sources[{idx}].release_sha256")
        frozen = _require_bool(
            item.get("frozen_before_holdout"), f"sources[{idx}].frozen_before_holdout"
        )
        if not SHA256_RE.fullmatch(digest):
            violations.append(
                {
                    "violation_type": "unversioned_source",
                    "subject_id": src,
                    "detail": f"source {src} release_sha256 is not a valid 64-hex digest",
                    "path": [src],
                }
            )
        if not frozen:
            violations.append(
                {
                    "violation_type": "unversioned_source",
                    "subject_id": src,
                    "detail": f"source {src} ({version}) is not frozen before holdout",
                    "path": [src],
                }
            )
        registry[src] = {
            "source": src,
            "release_version": version,
            "release_sha256": digest,
            "frozen_before_holdout": frozen,
        }
    return registry, violations


def validate_provenance_nodes(
    nodes: Sequence[Mapping[str, object]],
) -> dict[str, ProvenanceNode]:
    """Validate provenance DAG node records."""
    parsed: dict[str, ProvenanceNode] = {}
    for idx, item in enumerate(nodes):
        node_id = _require_nonempty_str(item.get("node_id"), f"provenance_nodes[{idx}].node_id")
        if node_id in parsed:
            raise ValueError(f"Duplicate provenance node_id: {node_id}")
        source = _require_nonempty_str(item.get("source"), f"provenance_nodes[{idx}].source")
        tags = _require_str_list(item.get("tags", []), f"provenance_nodes[{idx}].tags")
        parents = _require_str_list(item.get("parents", []), f"provenance_nodes[{idx}].parents")
        parsed[node_id] = {
            "node_id": node_id,
            "source": source,
            "tags": tags,
            "parents": parents,
        }
    return parsed


def validate_prior_edges(edges: Sequence[Mapping[str, object]]) -> list[PriorEdge]:
    """Validate prior graph edges without checking provenance leakage."""
    cleaned: list[PriorEdge] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(edges):
        edge_id = _require_nonempty_str(item.get("edge_id"), f"edges[{idx}].edge_id")
        if edge_id in seen_ids:
            raise ValueError(f"Duplicate edge_id: {edge_id}")
        seen_ids.add(edge_id)
        src = _require_nonempty_str(item.get("source"), f"edges[{idx}].source")
        if src not in ALLOWED_PRIOR_SOURCES:
            raise ValueError(
                f"edges[{idx}].source must be one of {ALLOWED_PRIOR_SOURCES}; got {src!r}"
            )
        version = _require_nonempty_str(
            item.get("release_version"), f"edges[{idx}].release_version"
        )
        module_id = _require_nonempty_str(item.get("module_id"), f"edges[{idx}].module_id")
        entity_id = _require_nonempty_str(item.get("entity_id"), f"edges[{idx}].entity_id")
        relation = _require_nonempty_str(item.get("relation"), f"edges[{idx}].relation")
        weight = _require_finite_float(item.get("weight"), f"edges[{idx}].weight")
        if weight <= 0.0:
            raise ValueError(f"edges[{idx}].weight must be > 0; got {weight}")
        prov_node_id = _require_nonempty_str(
            item.get("provenance_node_id"), f"edges[{idx}].provenance_node_id"
        )
        prov_tags = _require_str_list(
            item.get("provenance_tags", []), f"edges[{idx}].provenance_tags"
        )
        cleaned.append(
            {
                "edge_id": edge_id,
                "source": src,
                "release_version": version,
                "module_id": module_id,
                "entity_id": entity_id,
                "relation": relation,
                "weight": weight,
                "provenance_node_id": prov_node_id,
                "provenance_tags": prov_tags,
            }
        )
    return cleaned


def _detect_provenance_cycles(
    node_map: Mapping[str, ProvenanceNode],
) -> tuple[bool, list[LeakageViolation]]:
    """Detect directed cycles and missing parent references in a provenance DAG."""
    state: dict[str, int] = {}
    stack: list[str] = []
    violations: list[LeakageViolation] = []
    cycle_detected = False

    def dfs(node_id: str) -> None:
        nonlocal cycle_detected
        state[node_id] = 1
        stack.append(node_id)
        for parent_id in node_map[node_id]["parents"]:
            if parent_id not in node_map:
                violations.append(
                    {
                        "violation_type": "unknown_provenance_node",
                        "subject_id": node_id,
                        "detail": f"node {node_id} references missing parent {parent_id}",
                        "path": [node_id, parent_id],
                    }
                )
                continue
            parent_state = state.get(parent_id, 0)
            if parent_state == 1:
                cycle_detected = True
                start_idx = stack.index(parent_id)
                cycle_path = [*stack[start_idx:], parent_id]
                violations.append(
                    {
                        "violation_type": "provenance_cycle",
                        "subject_id": node_id,
                        "detail": f"provenance cycle detected: {' -> '.join(cycle_path)}",
                        "path": cycle_path,
                    }
                )
            elif parent_state == 0:
                dfs(parent_id)
        stack.pop()
        state[node_id] = 2

    for nid in sorted(node_map):
        if state.get(nid, 0) == 0:
            dfs(nid)
    return cycle_detected, violations


def _find_shortest_leak_path(
    start_node_id: str,
    node_map: Mapping[str, ProvenanceNode],
    restricted_tags: frozenset[str],
    restricted_nodes: frozenset[str],
) -> tuple[list[str], str] | None:
    """BFS over provenance ancestors to find shortest path to a restricted outcome tag/node."""
    visited: set[str] = {start_node_id}
    queue: deque[list[str]] = deque([[start_node_id]])
    while queue:
        path = queue.popleft()
        current = path[-1]
        node = node_map[current]
        matched_tags = sorted(restricted_tags.intersection(node["tags"]))
        if current in restricted_nodes:
            return path, f"restricted_node:{current}"
        if matched_tags:
            return path, f"restricted_tag:{matched_tags[0]}"
        for parent_id in node["parents"]:
            if parent_id in node_map and parent_id not in visited:
                visited.add(parent_id)
                queue.append([*path, parent_id])
    return None


def audit_prior_graph(
    sources: Sequence[Mapping[str, object]],
    provenance_nodes: Sequence[Mapping[str, object]],
    edges: Sequence[Mapping[str, object]],
    *,
    restricted_outcome_tags: Sequence[str] = DEFAULT_RESTRICTED_OUTCOME_TAGS,
    restricted_outcome_nodes: Sequence[str] = (),
) -> PriorGraphAuditResult:
    """Audit a version-bound prior graph and its provenance DAG for outcome leakage."""
    source_registry, violations = validate_prior_sources(sources)
    node_map = validate_provenance_nodes(provenance_nodes)
    clean_edges = validate_prior_edges(edges)

    restricted_tags = frozenset(
        _require_nonempty_str(t, f"restricted_outcome_tags[{i}]")
        for i, t in enumerate(restricted_outcome_tags)
    )
    restricted_nodes = frozenset(
        _require_nonempty_str(n, f"restricted_outcome_nodes[{i}]")
        for i, n in enumerate(restricted_outcome_nodes)
    )

    cycle_detected, dag_violations = _detect_provenance_cycles(node_map)
    violations.extend(dag_violations)

    source_edge_counts: dict[str, int] = {src: 0 for src in ALLOWED_PRIOR_SOURCES}
    violating_edge_ids: set[str] = set()
    direct_leaks = 0
    transitive_leaks = 0

    for edge in clean_edges:
        edge_id = edge["edge_id"]
        src = edge["source"]
        source_edge_counts[src] += 1

        if src not in source_registry:
            violating_edge_ids.add(edge_id)
            violations.append(
                {
                    "violation_type": "release_mismatch",
                    "subject_id": edge_id,
                    "detail": f"edge {edge_id} uses unregistered source {src}",
                    "path": [edge_id, src],
                }
            )
        elif edge["release_version"] != source_registry[src]["release_version"]:
            violating_edge_ids.add(edge_id)
            violations.append(
                {
                    "violation_type": "release_mismatch",
                    "subject_id": edge_id,
                    "detail": (
                        f"edge {edge_id} release {edge['release_version']} != "
                        f"pinned {source_registry[src]['release_version']}"
                    ),
                    "path": [edge_id, src],
                }
            )

        direct_edge_tags = sorted(restricted_tags.intersection(edge["provenance_tags"]))
        if direct_edge_tags:
            direct_leaks += 1
            violating_edge_ids.add(edge_id)
            violations.append(
                {
                    "violation_type": "direct_outcome_tag",
                    "subject_id": edge_id,
                    "detail": (
                        f"edge {edge_id} carries restricted outcome tag {direct_edge_tags[0]}"
                    ),
                    "path": [edge_id, direct_edge_tags[0]],
                }
            )

        prov_id = edge["provenance_node_id"]
        if prov_id not in node_map:
            violating_edge_ids.add(edge_id)
            violations.append(
                {
                    "violation_type": "unknown_provenance_node",
                    "subject_id": edge_id,
                    "detail": f"edge {edge_id} references missing provenance node {prov_id}",
                    "path": [edge_id, prov_id],
                }
            )
            continue

        leak_hit = _find_shortest_leak_path(prov_id, node_map, restricted_tags, restricted_nodes)
        if leak_hit is not None:
            leak_path, reason = leak_hit
            violating_edge_ids.add(edge_id)
            if len(leak_path) == 1:
                direct_leaks += 1
                violations.append(
                    {
                        "violation_type": "direct_outcome_tag",
                        "subject_id": edge_id,
                        "detail": f"edge {edge_id} directly backed by {reason} at {prov_id}",
                        "path": [edge_id, *leak_path],
                    }
                )
            else:
                transitive_leaks += 1
                violations.append(
                    {
                        "violation_type": "transitive_outcome_path",
                        "subject_id": edge_id,
                        "detail": (
                            f"edge {edge_id} transitively leaks {reason} via "
                            f"{' -> '.join(leak_path)}"
                        ),
                        "path": [edge_id, *leak_path],
                    }
                )

    passed = len(violations) == 0
    return {
        "passed": passed,
        "fail_closed": not passed,
        "version_bound_sources": {
            src: rel["release_version"] for src, rel in sorted(source_registry.items())
        },
        "edge_count": len(clean_edges),
        "source_edge_counts": source_edge_counts,
        "provenance_node_count": len(node_map),
        "cycle_detected": cycle_detected,
        "direct_leak_count": direct_leaks,
        "transitive_leak_count": transitive_leaks,
        "violating_edge_ids": sorted(violating_edge_ids),
        "violations": violations,
    }


def enforce_outcome_edge_exclusion(
    sources: Sequence[Mapping[str, object]],
    provenance_nodes: Sequence[Mapping[str, object]],
    edges: Sequence[Mapping[str, object]],
    *,
    restricted_outcome_tags: Sequence[str] = DEFAULT_RESTRICTED_OUTCOME_TAGS,
    restricted_outcome_nodes: Sequence[str] = (),
) -> PriorGraphAuditResult:
    """Fail closed with OutcomeEdgeLeakageError if any prior guard violation exists."""
    audit = audit_prior_graph(
        sources,
        provenance_nodes,
        edges,
        restricted_outcome_tags=restricted_outcome_tags,
        restricted_outcome_nodes=restricted_outcome_nodes,
    )
    if not audit["passed"]:
        first = audit["violations"][0]
        raise OutcomeEdgeLeakageError(
            f"Prior graph failed outcome-edge exclusion guard ({len(audit['violations'])} "
            f"violations; first={first['violation_type']}: {first['detail']})"
        )
    return audit


def validate_study_rows(rows: Sequence[Mapping[str, object]]) -> list[StudyEffectRow]:
    """Validate synthetic study effect rows for whole-study holdout evaluation."""
    if not rows:
        raise ValueError("Study effect table must contain at least one row")
    cleaned: list[StudyEffectRow] = []
    seen_keys: set[tuple[str, str]] = set()
    for idx, row in enumerate(rows):
        study_id = _require_nonempty_str(row.get("study_id"), f"rows[{idx}].study_id")
        disease = _require_nonempty_str(row.get("disease"), f"rows[{idx}].disease")
        entity_id = _require_nonempty_str(row.get("entity_id"), f"rows[{idx}].entity_id")
        region_id = _require_nonempty_str(row.get("region_id"), f"rows[{idx}].region_id")
        key = (study_id, region_id)
        if key in seen_keys:
            raise ValueError(f"Duplicate (study_id, region_id) row: {key}")
        seen_keys.add(key)
        effect = _require_finite_float(row.get("effect"), f"rows[{idx}].effect")
        se = _require_finite_float(row.get("se"), f"rows[{idx}].se")
        if se <= 0.0:
            raise ValueError(f"rows[{idx}].se must be > 0; got {se}")
        n_cases = _require_positive_int(row.get("n_cases"), f"rows[{idx}].n_cases")
        n_controls = _require_positive_int(row.get("n_controls"), f"rows[{idx}].n_controls")
        raw_overlap = row.get("overlap_group", study_id)
        overlap_group = _require_nonempty_str(raw_overlap, f"rows[{idx}].overlap_group")
        cleaned.append(
            {
                "study_id": study_id,
                "disease": disease,
                "entity_id": entity_id,
                "region_id": region_id,
                "effect": effect,
                "se": se,
                "n_cases": n_cases,
                "n_controls": n_controls,
                "overlap_group": overlap_group,
            }
        )
    return cleaned


def _q_profile(effects: Sequence[float], ses: Sequence[float], tau2: float) -> float:
    weights = [1.0 / (s * s + tau2) for s in ses]
    sum_w = sum(weights)
    mu = sum(w * y for w, y in zip(weights, effects, strict=True)) / sum_w
    return sum(w * ((y - mu) ** 2) for w, y in zip(weights, effects, strict=True))


def _tau_squared_paule_mandel(
    effects: Sequence[float],
    ses: Sequence[float],
    *,
    tol: float = 1e-12,
    max_iter: int = 200,
) -> float:
    """Solve Q(tau^2) = k - 1 via bisection for Paule-Mandel empirical-Bayes tau^2."""
    k = len(effects)
    if k < 2:
        return 0.0
    target = float(k - 1)
    if _q_profile(effects, ses, 0.0) <= target:
        return 0.0
    low = 0.0
    mean_y = sum(effects) / k
    high = sum((y - mean_y) ** 2 for y in effects) / (k - 1)
    for _ in range(max_iter):
        mid = 0.5 * (low + high)
        q_mid = _q_profile(effects, ses, mid)
        if abs(q_mid - target) <= tol or (high - low) <= tol * mid:
            return mid
        if q_mid > target:
            low = mid
        else:
            high = mid
    return 0.5 * (low + high)


def _gaussian_lps(observed: float, pred_mean: float, pred_var: float) -> float:
    return -0.5 * (math.log(2.0 * math.pi * pred_var) + ((observed - pred_mean) ** 2) / pred_var)


def _build_entity_affinities(
    edges: Sequence[PriorEdge],
    active_sources: frozenset[str],
) -> dict[tuple[str, str], float]:
    """Compute symmetric entity-entity prior affinities across active ontology/regulatory edges."""
    by_module: dict[tuple[str, str], dict[str, float]] = {}
    for edge in edges:
        if edge["source"] not in active_sources:
            continue
        mod_key = (edge["source"], edge["module_id"])
        members = by_module.setdefault(mod_key, {})
        prev = members.get(edge["entity_id"], 0.0)
        members[edge["entity_id"]] = prev + edge["weight"]

    affinities: dict[tuple[str, str], float] = {}
    for members in by_module.values():
        entities = sorted(members)
        for left in entities:
            w_left = members[left]
            for right in entities:
                pair = (left, right)
                affinities[pair] = affinities.get(pair, 0.0) + (w_left * members[right])
    return affinities


def _predict_record(
    held: StudyEffectRow,
    pred_mean: float,
    pred_var: float,
    linked_count: int,
    shrinkage_weight: float,
) -> HoldoutPredictionRecord:
    pred_sd = math.sqrt(pred_var)
    half = Z_95 * pred_sd
    ci_low = pred_mean - half
    ci_high = pred_mean + half
    obs = held["effect"]
    return {
        "study_id": held["study_id"],
        "disease": held["disease"],
        "entity_id": held["entity_id"],
        "region_id": held["region_id"],
        "observed_effect": obs,
        "observed_se": held["se"],
        "pred_mean": pred_mean,
        "pred_sd": pred_sd,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "covered_95": ci_low <= obs <= ci_high,
        "log_predictive_score": _gaussian_lps(obs, pred_mean, pred_var),
        "linked_training_studies": linked_count,
        "shrinkage_weight": shrinkage_weight,
    }


def _evaluate_arm_holdout(
    rows: Sequence[StudyEffectRow],
    edges: Sequence[PriorEdge],
    *,
    active_sources: tuple[str, ...],
    mode: Literal["prior_shrinkage", "unpooled", "complete_pooling", "data_only"],
    prior_null_sd: float,
    single_neighbor_tau_sd: float,
) -> tuple[list[HoldoutPredictionRecord], float, float, float, float, float]:
    """Run region-stratified whole-study holdout predictions for a single arm."""
    unique_studies = sorted({row["study_id"] for row in rows})
    affinities = (
        _build_entity_affinities(edges, frozenset(active_sources))
        if mode == "prior_shrinkage" and active_sources
        else {}
    )
    lambda_null = 1.0 / (prior_null_sd * prior_null_sd)
    predictions: list[HoldoutPredictionRecord] = []

    for held_study in unique_studies:
        held_rows = [row for row in rows if row["study_id"] == held_study]
        excluded_overlaps = {row["overlap_group"] for row in held_rows}
        independent_train_rows = [
            row
            for row in rows
            if row["study_id"] != held_study and row["overlap_group"] not in excluded_overlaps
        ]
        region_train_map: dict[str, list[StudyEffectRow]] = {}
        for tr in independent_train_rows:
            region_train_map.setdefault(tr["region_id"], []).append(tr)

        for held in held_rows:
            region_id = held["region_id"]
            train_rows = region_train_map.get(region_id, [])
            if not train_rows:
                raise ValueError(
                    f"Holdout study {held_study} in region {region_id} has no independent "
                    "training studies in the matching region after excluding overlapping "
                    "participant/control groups"
                )

            obs_var = held["se"] ** 2
            if mode == "unpooled":
                rec = _predict_record(held, 0.0, obs_var + prior_null_sd * prior_null_sd, 0, 0.0)
            elif mode == "complete_pooling":
                train_effects = [row["effect"] for row in train_rows]
                train_ses = [row["se"] for row in train_rows]
                cp_weights = [1.0 / (s * s) for s in train_ses]
                cp_sum_w = sum(cp_weights)
                cp_mean = (
                    sum(w * y for w, y in zip(cp_weights, train_effects, strict=True)) / cp_sum_w
                )
                cp_var = 1.0 / cp_sum_w
                rec = _predict_record(held, cp_mean, obs_var + cp_var, len(train_rows), 1.0)
            elif mode == "data_only":
                train_effects = [row["effect"] for row in train_rows]
                train_ses = [row["se"] for row in train_rows]
                tau2_global = _tau_squared_paule_mandel(train_effects, train_ses)
                re_weights = [1.0 / (s * s + tau2_global) for s in train_ses]
                re_sum_w = sum(re_weights)
                re_mean = (
                    sum(w * y for w, y in zip(re_weights, train_effects, strict=True)) / re_sum_w
                )
                re_var_mu = 1.0 / re_sum_w
                re_shrink = re_sum_w / (re_sum_w + lambda_null)
                rec = _predict_record(
                    held,
                    re_mean,
                    obs_var + tau2_global + re_var_mu,
                    len(train_rows),
                    re_shrink,
                )
            else:
                neighbors: list[tuple[StudyEffectRow, float]] = []
                for tr in train_rows:
                    aff = affinities.get((held["entity_id"], tr["entity_id"]), 0.0)
                    if aff > 0.0:
                        neighbors.append((tr, aff))
                if not neighbors:
                    rec = _predict_record(
                        held, 0.0, obs_var + prior_null_sd * prior_null_sd, 0, 0.0
                    )
                else:
                    if len(neighbors) >= 2:
                        tau2_local = _tau_squared_paule_mandel(
                            [n[0]["effect"] for n in neighbors],
                            [n[0]["se"] for n in neighbors],
                        )
                    else:
                        tau2_local = single_neighbor_tau_sd * single_neighbor_tau_sd
                    max_aff = max(aff for _, aff in neighbors)
                    prec_weights = [
                        (aff / max_aff) / (tr["se"] ** 2 + tau2_local) for tr, aff in neighbors
                    ]
                    sum_prec = sum(prec_weights)
                    total_prec = lambda_null + sum_prec
                    pred_mean = (
                        sum(
                            w * tr["effect"]
                            for w, (tr, _) in zip(prec_weights, neighbors, strict=True)
                        )
                        / total_prec
                    )
                    pred_var = obs_var + tau2_local + (1.0 / total_prec)
                    shrink = sum_prec / total_prec
                    rec = _predict_record(held, pred_mean, pred_var, len(neighbors), shrink)
            predictions.append(rec)

    n = len(predictions)
    rmse = math.sqrt(sum((p["observed_effect"] - p["pred_mean"]) ** 2 for p in predictions) / n)
    mae = sum(abs(p["observed_effect"] - p["pred_mean"]) for p in predictions) / n
    mean_lps = sum(p["log_predictive_score"] for p in predictions) / n
    coverage_95 = sum(1 for p in predictions if p["covered_95"]) / n
    linked_frac = sum(1 for p in predictions if p["linked_training_studies"] > 0) / n
    return predictions, rmse, mae, mean_lps, coverage_95, linked_frac


def run_source_removal_ablation(
    regime: str,
    rows: Sequence[Mapping[str, object]],
    sources: Sequence[Mapping[str, object]],
    provenance_nodes: Sequence[Mapping[str, object]],
    edges: Sequence[Mapping[str, object]],
    *,
    expected_negative_transfer: bool,
    prior_null_sd: float = 1.0,
    single_neighbor_tau_sd: float = 0.20,
    neg_transfer_tol: float = 1e-12,
    restricted_outcome_tags: Sequence[str] = DEFAULT_RESTRICTED_OUTCOME_TAGS,
    restricted_outcome_nodes: Sequence[str] = (),
) -> AblationReport:
    """Enforce outcome-edge guard, run leave-one-source-out ablations, and detect neg transfer."""
    if not math.isfinite(prior_null_sd) or prior_null_sd <= 0.0:
        raise ValueError(f"prior_null_sd must be finite and > 0; got {prior_null_sd}")
    if not math.isfinite(single_neighbor_tau_sd) or single_neighbor_tau_sd < 0.0:
        raise ValueError(
            f"single_neighbor_tau_sd must be finite and >= 0; got {single_neighbor_tau_sd}"
        )

    prior_audit = enforce_outcome_edge_exclusion(
        sources,
        provenance_nodes,
        edges,
        restricted_outcome_tags=restricted_outcome_tags,
        restricted_outcome_nodes=restricted_outcome_nodes,
    )
    clean_edges = validate_prior_edges(edges)
    clean_rows = validate_study_rows(rows)
    unique_studies = sorted({row["study_id"] for row in clean_rows})
    if len(unique_studies) < 2:
        raise ValueError("Whole-study holdout evaluation requires at least 2 distinct studies")

    arm_specs: list[
        tuple[
            str,
            tuple[str, ...],
            str | None,
            Literal["prior_shrinkage", "unpooled", "complete_pooling", "data_only"],
        ]
    ] = [
        ("unpooled_baseline", (), None, "unpooled"),
        ("complete_pooling_baseline", (), None, "complete_pooling"),
        ("data_only_hierarchical_baseline", (), None, "data_only"),
        ("no_prior_baseline", (), None, "prior_shrinkage"),
        ("full_prior", ALLOWED_PRIOR_SOURCES, None, "prior_shrinkage"),
        ("drop_go", ("reactome", "regulatory"), "go", "prior_shrinkage"),
        ("drop_reactome", ("go", "regulatory"), "reactome", "prior_shrinkage"),
        ("drop_regulatory", ("go", "reactome"), "regulatory", "prior_shrinkage"),
    ]

    raw_results: dict[
        str,
        tuple[
            tuple[str, ...],
            str | None,
            list[HoldoutPredictionRecord],
            float,
            float,
            float,
            float,
            float,
        ],
    ] = {}
    for arm_name, active_sources, dropped_source, mode in arm_specs:
        preds, rmse, mae, mean_lps, cov95, linked_frac = _evaluate_arm_holdout(
            clean_rows,
            clean_edges,
            active_sources=active_sources,
            mode=mode,
            prior_null_sd=prior_null_sd,
            single_neighbor_tau_sd=single_neighbor_tau_sd,
        )
        raw_results[arm_name] = (
            active_sources,
            dropped_source,
            preds,
            rmse,
            mae,
            mean_lps,
            cov95,
            linked_frac,
        )

    unpooled_rmse = raw_results["unpooled_baseline"][3]
    unpooled_lps = raw_results["unpooled_baseline"][5]
    cp_rmse = raw_results["complete_pooling_baseline"][3]
    cp_lps = raw_results["complete_pooling_baseline"][5]
    data_rmse = raw_results["data_only_hierarchical_baseline"][3]
    data_lps = raw_results["data_only_hierarchical_baseline"][5]

    arms_out: dict[str, ArmEvaluationMetrics] = {}
    for arm_name, _, _, mode in arm_specs:
        active_sources, dropped_source, preds, rmse, mae, mean_lps, cov95, linked_frac = (
            raw_results[arm_name]
        )
        delta_rmse_unpooled = rmse - unpooled_rmse
        delta_lps_unpooled = mean_lps - unpooled_lps
        delta_rmse_cp = rmse - cp_rmse
        delta_lps_cp = mean_lps - cp_lps
        delta_rmse_data_only = rmse - data_rmse
        delta_lps_data_only = mean_lps - data_lps
        reasons: list[str] = []
        if arm_name not in ("unpooled_baseline", "no_prior_baseline"):
            if delta_rmse_unpooled > neg_transfer_tol:
                reasons.append("rmse_degraded_vs_unpooled_baseline")
            if delta_lps_unpooled < -neg_transfer_tol:
                reasons.append("lps_degraded_vs_unpooled_baseline")
        if mode == "prior_shrinkage" and arm_name != "no_prior_baseline":
            if delta_rmse_cp > neg_transfer_tol:
                reasons.append("rmse_degraded_vs_complete_pooling_baseline")
            if delta_lps_cp < -neg_transfer_tol:
                reasons.append("lps_degraded_vs_complete_pooling_baseline")
            if delta_rmse_data_only > neg_transfer_tol:
                reasons.append("rmse_degraded_vs_data_only_hierarchical_baseline")
            if delta_lps_data_only < -neg_transfer_tol:
                reasons.append("lps_degraded_vs_data_only_hierarchical_baseline")
        neg_detected = len(reasons) > 0
        arms_out[arm_name] = {
            "arm": arm_name,
            "active_sources": list(active_sources),
            "dropped_source": dropped_source,
            "n_holdouts": len(preds),
            "linked_holdout_fraction": linked_frac,
            "rmse": rmse,
            "mae": mae,
            "mean_lps": mean_lps,
            "coverage_95": cov95,
            "delta_rmse_vs_unpooled": delta_rmse_unpooled,
            "delta_lps_vs_unpooled": delta_lps_unpooled,
            "delta_rmse_vs_complete_pooling": delta_rmse_cp,
            "delta_lps_vs_complete_pooling": delta_lps_cp,
            "delta_rmse_vs_data_only": delta_rmse_data_only,
            "delta_lps_vs_data_only": delta_lps_data_only,
            "negative_transfer_detected": neg_detected,
            "negative_transfer_reasons": reasons,
            "predictions": preds,
        }

    full_rmse = arms_out["full_prior"]["rmse"]
    full_lps = arms_out["full_prior"]["mean_lps"]
    contributions: list[SourceContributionSummary] = []
    for src in ALLOWED_PRIOR_SOURCES:
        dropped_arm = f"drop_{src}"
        d_rmse = arms_out[dropped_arm]["rmse"] - full_rmse
        d_lps = arms_out[dropped_arm]["mean_lps"] - full_lps
        rmse_improved = d_rmse < -neg_transfer_tol
        lps_improved = d_lps > neg_transfer_tol
        contributions.append(
            {
                "source": src,
                "arm_dropped": dropped_arm,
                "delta_rmse_when_dropped": d_rmse,
                "delta_lps_when_dropped": d_lps,
                "rmse_improved_when_dropped": rmse_improved,
                "lps_improved_when_dropped": lps_improved,
                "harmful_source_flagged": rmse_improved and lps_improved,
            }
        )

    full_neg = arms_out["full_prior"]["negative_transfer_detected"]
    return {
        "regime": regime,
        "expected_negative_transfer": expected_negative_transfer,
        "k_studies": len(unique_studies),
        "n_holdouts": len(clean_rows),
        "prior_audit": prior_audit,
        "arms": arms_out,
        "source_contributions": contributions,
        "full_prior_negative_transfer_detected": full_neg,
        "negative_transfer_detected": full_neg,
        "guard_check_passed": full_neg == expected_negative_transfer,
    }


def _default_pinned_sources() -> list[PriorSourceRelease]:
    return [
        {
            "source": "go",
            "release_version": "go-basic-2026-11-01",
            "release_sha256": hashlib.sha256(b"go-basic-2026-11-01").hexdigest(),
            "frozen_before_holdout": True,
        },
        {
            "source": "reactome",
            "release_version": "reactome-v98-2026-11-01",
            "release_sha256": hashlib.sha256(b"reactome-v98-2026-11-01").hexdigest(),
            "frozen_before_holdout": True,
        },
        {
            "source": "regulatory",
            "release_version": "encode-ccre-r4-2026-11-01",
            "release_sha256": hashlib.sha256(b"encode-ccre-r4-2026-11-01").hexdigest(),
            "frozen_before_holdout": True,
        },
    ]


def _default_clean_provenance_nodes() -> list[ProvenanceNode]:
    return [
        {
            "node_id": "prov_go_root",
            "source": "go",
            "tags": ["curated_ontology", "pre_holdout_freeze"],
            "parents": [],
        },
        {
            "node_id": "prov_go_curated",
            "source": "go",
            "tags": ["molecular_function"],
            "parents": ["prov_go_root"],
        },
        {
            "node_id": "prov_reactome_root",
            "source": "reactome",
            "tags": ["curated_pathway", "pre_holdout_freeze"],
            "parents": [],
        },
        {
            "node_id": "prov_reactome_curated",
            "source": "reactome",
            "tags": ["pathway_hierarchy"],
            "parents": ["prov_reactome_root"],
        },
        {
            "node_id": "prov_reg_root",
            "source": "regulatory",
            "tags": ["chromatin_reference", "pre_holdout_freeze"],
            "parents": [],
        },
        {
            "node_id": "prov_reg_curated",
            "source": "regulatory",
            "tags": ["cis_regulatory_element"],
            "parents": ["prov_reg_root"],
        },
    ]


def _make_module_edges(
    source: str,
    release_version: str,
    module_id: str,
    entities: Sequence[str],
    relation: str,
    weight: float,
    prov_node_id: str,
    prefix: str,
) -> list[PriorEdge]:
    out: list[PriorEdge] = []
    for idx, ent in enumerate(entities, 1):
        out.append(
            {
                "edge_id": f"{prefix}_{source}_{module_id}_{idx:02d}",
                "source": source,
                "release_version": release_version,
                "module_id": module_id,
                "entity_id": ent,
                "relation": relation,
                "weight": weight,
                "provenance_node_id": prov_node_id,
                "provenance_tags": ["pre_holdout_freeze"],
            }
        )
    return out


def _build_synthetic_cohort(seed: int) -> list[StudyEffectRow]:
    rng = random.Random(seed)
    specs: tuple[tuple[str, str, str, float, float], ...] = (
        ("SYN_POS_01", "ChromatinSyndromeA", "ENT_POS_1", 1.20, 0.14),
        ("SYN_POS_02", "ChromatinSyndromeB", "ENT_POS_2", 1.12, 0.15),
        ("SYN_POS_03", "ChromatinSyndromeC", "ENT_POS_3", 1.24, 0.14),
        ("SYN_POS_04", "ChromatinSyndromeD", "ENT_POS_4", 1.15, 0.16),
        ("SYN_NEG_01", "MetabolicDisorderA", "ENT_NEG_1", -1.18, 0.15),
        ("SYN_NEG_02", "MetabolicDisorderB", "ENT_NEG_2", -1.10, 0.14),
        ("SYN_NEG_03", "MetabolicDisorderC", "ENT_NEG_3", -1.22, 0.15),
        ("SYN_NEG_04", "MetabolicDisorderD", "ENT_NEG_4", -1.14, 0.16),
    )
    rows: list[StudyEffectRow] = []
    for idx, (study_id, disease, entity_id, true_mean, se) in enumerate(specs, 1):
        observed = round(true_mean + rng.gauss(0.0, se), 6)
        rows.append(
            {
                "study_id": study_id,
                "disease": disease,
                "entity_id": entity_id,
                "region_id": "REG_T04_01",
                "effect": observed,
                "se": se,
                "n_cases": 14 + idx,
                "n_controls": 14 + idx,
                "overlap_group": study_id,
            }
        )
    return rows


def _build_well_specified_edges(sources: Sequence[PriorSourceRelease]) -> list[PriorEdge]:
    ver = {s["source"]: s["release_version"] for s in sources}
    edges: list[PriorEdge] = []
    edges.extend(
        _make_module_edges(
            "go",
            ver["go"],
            "GO_CHROMATIN",
            ("ENT_POS_1", "ENT_POS_2", "ENT_POS_3"),
            "annotated_to",
            1.0,
            "prov_go_curated",
            "well",
        )
    )
    edges.extend(
        _make_module_edges(
            "go",
            ver["go"],
            "GO_METABOLIC",
            ("ENT_NEG_1", "ENT_NEG_2", "ENT_NEG_3"),
            "annotated_to",
            1.0,
            "prov_go_curated",
            "well",
        )
    )
    edges.extend(
        _make_module_edges(
            "reactome",
            ver["reactome"],
            "R_CHROMATIN",
            ("ENT_POS_2", "ENT_POS_3", "ENT_POS_4"),
            "pathway_member",
            1.0,
            "prov_reactome_curated",
            "well",
        )
    )
    edges.extend(
        _make_module_edges(
            "reactome",
            ver["reactome"],
            "R_METABOLIC",
            ("ENT_NEG_2", "ENT_NEG_3", "ENT_NEG_4"),
            "pathway_member",
            1.0,
            "prov_reactome_curated",
            "well",
        )
    )
    edges.extend(
        _make_module_edges(
            "regulatory",
            ver["regulatory"],
            "REG_CHROMATIN",
            ("ENT_POS_1", "ENT_POS_4"),
            "cis_regulates",
            1.0,
            "prov_reg_curated",
            "well",
        )
    )
    edges.extend(
        _make_module_edges(
            "regulatory",
            ver["regulatory"],
            "REG_METABOLIC",
            ("ENT_NEG_1", "ENT_NEG_4"),
            "cis_regulates",
            1.0,
            "prov_reg_curated",
            "well",
        )
    )
    return edges


def _build_poisoned_regulatory_edges(sources: Sequence[PriorSourceRelease]) -> list[PriorEdge]:
    ver = {s["source"]: s["release_version"] for s in sources}
    edges: list[PriorEdge] = [
        edge for edge in _build_well_specified_edges(sources) if edge["source"] != "regulatory"
    ]
    poisoned_pairs: tuple[tuple[str, tuple[str, str]], ...] = (
        ("REG_POISON_1", ("ENT_POS_1", "ENT_NEG_1")),
        ("REG_POISON_2", ("ENT_POS_2", "ENT_NEG_2")),
        ("REG_POISON_3", ("ENT_POS_3", "ENT_NEG_3")),
        ("REG_POISON_4", ("ENT_POS_4", "ENT_NEG_4")),
    )
    for mod_id, ents in poisoned_pairs:
        edges.extend(
            _make_module_edges(
                "regulatory",
                ver["regulatory"],
                mod_id,
                ents,
                "cis_regulates",
                6.0,
                "prov_reg_curated",
                "pois",
            )
        )
    return edges


def _build_adversarial_edges(sources: Sequence[PriorSourceRelease]) -> list[PriorEdge]:
    ver = {s["source"]: s["release_version"] for s in sources}
    cross_pairs: tuple[tuple[str, str], ...] = (
        ("ENT_POS_1", "ENT_NEG_1"),
        ("ENT_POS_2", "ENT_NEG_2"),
        ("ENT_POS_3", "ENT_NEG_3"),
        ("ENT_POS_4", "ENT_NEG_4"),
    )
    edges: list[PriorEdge] = []
    source_meta: tuple[tuple[str, str, str], ...] = (
        ("go", "annotated_to", "prov_go_curated"),
        ("reactome", "pathway_member", "prov_reactome_curated"),
        ("regulatory", "cis_regulates", "prov_reg_curated"),
    )
    for src, rel, prov_id in source_meta:
        for idx, ents in enumerate(cross_pairs, 1):
            edges.extend(
                _make_module_edges(
                    src,
                    ver[src],
                    f"{src.upper()}_CROSS_{idx}",
                    ents,
                    rel,
                    1.5,
                    prov_id,
                    "adv",
                )
            )
    return edges


def _run_outcome_edge_guard_controls(
    sources: Sequence[PriorSourceRelease],
    clean_nodes: Sequence[ProvenanceNode],
    clean_edges: Sequence[PriorEdge],
) -> dict[str, PriorGraphAuditResult]:
    clean_audit = audit_prior_graph(sources, clean_nodes, clean_edges)

    direct_edges: list[PriorEdge] = [edge.copy() for edge in clean_edges[:2]]
    direct_edges[0]["provenance_tags"] = ["held_out_disease_outcome"]
    direct_audit = audit_prior_graph(sources, clean_nodes, direct_edges)

    trans_nodes: list[ProvenanceNode] = [
        *clean_nodes,
        {
            "node_id": "outcome_hpo_heldout",
            "source": "evaluation_outcome",
            "tags": ["held_out_disease_outcome"],
            "parents": [],
        },
        {
            "node_id": "aggregator_bridge",
            "source": "aggregator",
            "tags": ["merged_assertion"],
            "parents": ["outcome_hpo_heldout"],
        },
        {
            "node_id": "prov_leaky_leaf",
            "source": "go",
            "tags": ["imported_annotation"],
            "parents": ["aggregator_bridge"],
        },
    ]
    trans_edges: list[PriorEdge] = [edge.copy() for edge in clean_edges[:2]]
    trans_edges[1]["provenance_node_id"] = "prov_leaky_leaf"
    trans_audit = audit_prior_graph(sources, trans_nodes, trans_edges)

    cycle_nodes: list[ProvenanceNode] = [
        *clean_nodes,
        {
            "node_id": "cyc_alpha",
            "source": "go",
            "tags": ["cyclic_test"],
            "parents": ["cyc_beta"],
        },
        {
            "node_id": "cyc_beta",
            "source": "go",
            "tags": ["cyclic_test"],
            "parents": ["cyc_alpha"],
        },
    ]
    cycle_audit = audit_prior_graph(sources, cycle_nodes, clean_edges[:1])

    unfrozen_sources: list[PriorSourceRelease] = [s.copy() for s in sources]
    unfrozen_sources[0]["frozen_before_holdout"] = False
    unfrozen_audit = audit_prior_graph(unfrozen_sources, clean_nodes, clean_edges[:1])

    return {
        "clean_version_bound_graph": clean_audit,
        "direct_outcome_leak_control": direct_audit,
        "transitive_aggregator_leak_control": trans_audit,
        "provenance_cycle_control": cycle_audit,
        "unfrozen_source_control": unfrozen_audit,
    }


def run_negative_transfer_guard_suite(
    *,
    seed: int = DEFAULT_SEED,
    base_revision: str = BASE_MAIN_REVISION,
) -> NegativeTransferGuardSuiteReport:
    """Execute the deterministic T04.05/T04.06 qualification suite."""
    sources = _default_pinned_sources()
    prov_nodes = _default_clean_provenance_nodes()
    cohort = _build_synthetic_cohort(seed)

    well_edges = _build_well_specified_edges(sources)
    poison_edges = _build_poisoned_regulatory_edges(sources)
    adv_edges = _build_adversarial_edges(sources)

    canonical_payload = {
        "seed": seed,
        "sources": sources,
        "provenance_nodes": prov_nodes,
        "cohort": cohort,
        "well_edges": well_edges,
        "poison_edges": poison_edges,
        "adversarial_edges": adv_edges,
    }
    input_sha = hashlib.sha256(
        json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    guard_controls = _run_outcome_edge_guard_controls(sources, prov_nodes, well_edges)

    well_report = run_source_removal_ablation(
        "well_specified_multi_source",
        cohort,
        sources,
        prov_nodes,
        well_edges,
        expected_negative_transfer=False,
    )
    poison_report = run_source_removal_ablation(
        "poisoned_regulatory_source",
        cohort,
        sources,
        prov_nodes,
        poison_edges,
        expected_negative_transfer=True,
    )
    adv_report = run_source_removal_ablation(
        "adversarial_misspecified_prior",
        cohort,
        sources,
        prov_nodes,
        adv_edges,
        expected_negative_transfer=True,
    )
    regimes = [well_report, poison_report, adv_report]

    poison_recovered = not poison_report["arms"]["drop_regulatory"]["negative_transfer_detected"]
    controls_ok = (
        guard_controls["clean_version_bound_graph"]["passed"]
        and guard_controls["direct_outcome_leak_control"]["fail_closed"]
        and guard_controls["direct_outcome_leak_control"]["direct_leak_count"] >= 1
        and guard_controls["transitive_aggregator_leak_control"]["fail_closed"]
        and guard_controls["transitive_aggregator_leak_control"]["transitive_leak_count"] >= 1
        and guard_controls["provenance_cycle_control"]["fail_closed"]
        and guard_controls["provenance_cycle_control"]["cycle_detected"]
        and guard_controls["unfrozen_source_control"]["fail_closed"]
    )
    regimes_ok = all(r["guard_check_passed"] for r in regimes) and poison_recovered

    return {
        "schema_version": 1,
        "work_package": WORK_PACKAGE_ID,
        "scope": (
            "T04.05-T04.06 offline synthetic outcome-edge exclusion, "
            "source-removal prior ablation, and negative-transfer guard"
        ),
        "base_revision": base_revision,
        "seed": seed,
        "input_sha256": input_sha,
        "admits_real_cohorts": False,
        "promotes_t04": False,
        "promotes_t04_results": False,
        "all_checks_passed": controls_ok and regimes_ok,
        "outcome_edge_guard_controls": guard_controls,
        "regimes": regimes,
    }


def render_qualification_readme(report: NegativeTransferGuardSuiteReport) -> str:
    """Render an MD013 (<=80 char), MD022, MD047 compliant qualification README."""
    lines: list[str] = [
        "# T04 Outcome-Edge Exclusion and Negative-Transfer Guard",
        "",
        "Scope: offline synthetic qualification for T04.05 and T04.06 only.",
        "This bundle verifies version-bound ontology and regulatory prior",
        "graphs, fail-closed direct and transitive outcome-edge exclusion,",
        "leave-one-source-out prior ablations, and negative-transfer detection",
        "against unpooled and simple pooling baselines.",
        "",
        "## Governance and Provenance",
        "",
        f"- Work package: `{report['work_package']}`",
        f"- Base revision: `{report['base_revision']}`",
        f"- Deterministic seed: `{report['seed']}`",
        f"- All synthetic checks passed: `{report['all_checks_passed']}`",
        f"- Admits real cohorts: `{report['admits_real_cohorts']}`",
        f"- Promotes T04: `{report['promotes_t04']}`",
        "- Input SHA-256:",
        f"  `{report['input_sha256']}`",
        "",
        "## Outcome-Edge Exclusion Controls",
        "",
        "| Control | Passed | Fail Closed | Direct | Transitive | Cycle |",
        "| --- | --- | --- | ---: | ---: | --- |",
    ]
    for name, audit in report["outcome_edge_guard_controls"].items():
        lines.append(
            f"| {name} | {audit['passed']} | {audit['fail_closed']} | "
            f"{audit['direct_leak_count']} | {audit['transitive_leak_count']} | "
            f"{audit['cycle_detected']} |"
        )

    lines.extend(["", "## Synthetic Ablation and Negative-Transfer Regimes", ""])
    for regime in report["regimes"]:
        lines.extend(
            [
                f"### {regime['regime']}",
                "",
                f"- Expected negative transfer: `{regime['expected_negative_transfer']}`",
                f"- Observed negative transfer: `{regime['negative_transfer_detected']}`",
                f"- Guard check passed: `{regime['guard_check_passed']}`",
                "",
                "| Arm | RMSE | Mean LPS | Cov95 | Neg Transfer |",
                "| --- | ---: | ---: | ---: | --- |",
            ]
        )
        for arm_name, metrics in regime["arms"].items():
            lines.append(
                f"| {arm_name} | {metrics['rmse']:.4f} | {metrics['mean_lps']:.4f} | "
                f"{metrics['coverage_95']:.3f} | {metrics['negative_transfer_detected']} |"
            )
        lines.append("")

    lines.extend(
        [
            "## Governance Boundary",
            "",
            "Synthetic scenarios qualify offline prior-leakage guards, source",
            "ablations, and negative-transfer detectors only. This bundle does",
            "not ingest real cohorts, activate E5 on clinical data, or promote",
            "T04.results.",
        ]
    )
    return "\n".join(lines) + "\n"


def _write_json_fresh(path: Path, payload: Mapping[str, object]) -> None:
    if path.exists() or path.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Fresh JSON path for the T04 negative-transfer qualification receipt.",
    )
    parser.add_argument(
        "--readme-out",
        type=Path,
        default=None,
        help="Optional fresh Markdown path for the MD013-compliant README summary.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help="Deterministic PRNG seed for synthetic cohorts.",
    )
    parser.add_argument(
        "--base-revision",
        type=str,
        default=BASE_MAIN_REVISION,
        help="Git base revision recorded in the qualification receipt.",
    )
    args = parser.parse_args(argv)
    report = run_negative_transfer_guard_suite(
        seed=args.seed,
        base_revision=args.base_revision,
    )
    if args.output is not None:
        _write_json_fresh(args.output, report)
    if args.readme_out is not None:
        if args.readme_out.exists() or args.readme_out.is_symlink():
            raise FileExistsError(f"Refusing to overwrite existing README: {args.readme_out}")
        args.readme_out.parent.mkdir(parents=True, exist_ok=True)
        args.readme_out.write_text(render_qualification_readme(report), encoding="utf-8")
    if args.output is None and args.readme_out is None:
        print(json.dumps(report, indent=2))
    else:
        print(
            json.dumps(
                {
                    "status": "t04_negative_transfer_guard_complete",
                    "all_checks_passed": report["all_checks_passed"],
                    "admits_real_cohorts": report["admits_real_cohorts"],
                    "promotes_t04": report["promotes_t04"],
                    "output": str(args.output) if args.output is not None else None,
                    "readme_out": str(args.readme_out) if args.readme_out is not None else None,
                }
            )
        )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
