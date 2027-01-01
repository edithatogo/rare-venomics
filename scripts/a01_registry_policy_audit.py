#!/usr/bin/env python3
"""Offline A01.registry_policy governance, DAG, and ruleset safety auditor."""

from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Final, cast

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-A01-REGISTRY-POLICY-AUDIT-01"
MILESTONE_ID: Final[str] = "A01.registry_policy"
DEFAULT_AUDIT_DATE: Final[str] = "2026-12-15"

MILESTONE_ID_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z0-9_.-]+$")
HEX_SHA_40_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{40}$")

ALLOWED_MILESTONE_STATUSES: Final[frozenset[str]] = frozenset(
    {
        "blocked_external",
        "complete",
        "conditional",
        "in_progress",
        "not_observed",
        "pending",
        "planned",
    }
)

GUARDED_EMPIRICAL_MILESTONES: Final[tuple[str, ...]] = (
    "T02.results",
    "T03.results",
    "T04.results",
    "T05.regulatory_model_eval",
    "T05.results",
    "T05.structure_context",
    "T06.clinical_susceptibility_feasibility",
    "T06.pgx_benchmark",
    "T06.pgx_reference",
    "T06.toxicology_sources",
    "V01.extraction_method",
    "V01.model_reference",
    "V01.model_successor",
    "V01.model_synthesis",
    "V01.therapeutic_evidence_model",
)

REQUIRED_STATUS_CHECK_BINDINGS: Final[tuple[tuple[str, int], ...]] = (
    ("strict-verification", 15368),
    ("privacy-and-secrets", 15368),
    ("dependency-review", 15368),
    ("codecov/patch", 254),
)

REQUIRED_STATUS_CHECK_CONTEXTS: Final[tuple[str, ...]] = tuple(
    ctx for ctx, _ in REQUIRED_STATUS_CHECK_BINDINGS
)


class DuplicateJsonKeyError(ValueError):
    """Raised when a JSON object contains duplicate keys."""


@dataclass(frozen=True)
class AuditFinding:
    """Single deterministic governance, DAG, or ruleset finding."""

    code: str
    severity: str
    category: str
    path: str
    subject: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "severity": self.severity,
            "category": self.category,
            "path": self.path,
            "subject": self.subject,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class GovernanceFileSpec:
    """Required repository governance or registry artifact specification."""

    rel_path: str
    kind: str
    required_markers: tuple[str, ...]


GOVERNANCE_SPECS: Final[tuple[GovernanceFileSpec, ...]] = (
    GovernanceFileSpec(
        rel_path="AGENTS.md",
        kind="text",
        required_markers=(
            "# ",
            "conductor/policy/current.md",
            "conductor/dependencies.json",
            "work package",
        ),
    ),
    GovernanceFileSpec(
        rel_path="SECURITY.md",
        kind="text",
        required_markers=("# ", "vulnerability", "CONTRIBUTING.md"),
    ),
    GovernanceFileSpec(
        rel_path="CONTRIBUTING.md",
        kind="text",
        required_markers=("# ", "AGENTS.md", "SECURITY.md"),
    ),
    GovernanceFileSpec(
        rel_path="security-insights.yml",
        kind="text",
        required_markers=(
            "header:",
            "schema-version:",
            "project:",
            "repository:",
            "vulnerability-reporting:",
        ),
    ),
    GovernanceFileSpec(
        rel_path=".bestpractices.json",
        kind="json",
        required_markers=("name", "repo_url", "license"),
    ),
    GovernanceFileSpec(
        rel_path="CITATION.cff",
        kind="text",
        required_markers=(
            "cff-version:",
            "title:",
            "authors:",
            "repository-code:",
            "license:",
        ),
    ),
    GovernanceFileSpec(
        rel_path="codemeta.json",
        kind="json",
        required_markers=(
            "@context",
            "@type",
            "name",
            "codeRepository",
            "license",
            "author",
        ),
    ),
    GovernanceFileSpec(
        rel_path="conductor/policy/current.md",
        kind="text",
        required_markers=("# ", "AGENTS.md", "dependencies.json"),
    ),
    GovernanceFileSpec(
        rel_path="conductor/workflow.md",
        kind="text",
        required_markers=("# ", "work-packages.json", "dependencies.json"),
    ),
    GovernanceFileSpec(
        rel_path="conductor/dependencies.json",
        kind="json",
        required_markers=("schema_version", "milestones"),
    ),
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateJsonKeyError(f"Duplicate JSON key: {key!r}")
        result[key] = value
    return result


def parse_json_strict(text: str) -> Any:
    """Parse JSON strictly, rejecting duplicate object keys at any nesting depth."""
    return json.loads(text, object_pairs_hook=_reject_duplicate_keys)


def load_json_object_strict(path: Path) -> dict[str, Any]:
    """Read a UTF-8 JSON object from disk while rejecting duplicate keys."""
    raw = parse_json_strict(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return cast(dict[str, Any], raw)


def _is_non_negative_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _sort_provider_ids(ids: set[int | None]) -> list[int | None]:
    ints = sorted(v for v in ids if v is not None)
    result: list[int | None] = list(ints)
    if None in ids:
        result.append(None)
    return result


def _relative_display_path(target: Path, repo_root: Path) -> str:
    try:
        return target.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return target.name


def audit_governance_files(repo_root: Path) -> tuple[list[dict[str, Any]], list[AuditFinding]]:
    """Audit presence, non-emptiness, and structural markers across governance files."""
    root_resolved = repo_root.resolve()
    records: list[dict[str, Any]] = []
    findings: list[AuditFinding] = []

    for spec in GOVERNANCE_SPECS:
        raw_target = repo_root / spec.rel_path
        resolved = raw_target.resolve()
        try:
            resolved.relative_to(root_resolved)
        except ValueError:
            findings.append(
                AuditFinding(
                    code="unsafe_governance_path",
                    severity="high",
                    category="governance_presence",
                    path=spec.rel_path,
                    subject=spec.rel_path,
                    detail="Governance file path resolves outside repository root.",
                )
            )
            records.append(
                {
                    "path": spec.rel_path,
                    "kind": spec.kind,
                    "present": False,
                    "non_empty": False,
                    "size_bytes": 0,
                    "sha256": None,
                    "required_markers": list(spec.required_markers),
                    "missing_markers": list(spec.required_markers),
                    "passed": False,
                }
            )
            continue

        if not resolved.is_file():
            findings.append(
                AuditFinding(
                    code="missing_governance_file",
                    severity="high",
                    category="governance_presence",
                    path=spec.rel_path,
                    subject=spec.rel_path,
                    detail=f"Required governance file {spec.rel_path!r} is missing.",
                )
            )
            records.append(
                {
                    "path": spec.rel_path,
                    "kind": spec.kind,
                    "present": False,
                    "non_empty": False,
                    "size_bytes": 0,
                    "sha256": None,
                    "required_markers": list(spec.required_markers),
                    "missing_markers": list(spec.required_markers),
                    "passed": False,
                }
            )
            continue

        raw_bytes = resolved.read_bytes()
        digest = _sha256_bytes(raw_bytes)
        size_bytes = len(raw_bytes)

        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            findings.append(
                AuditFinding(
                    code="invalid_governance_encoding",
                    severity="high",
                    category="governance_presence",
                    path=spec.rel_path,
                    subject=spec.rel_path,
                    detail=f"File is not valid UTF-8: {exc}.",
                )
            )
            records.append(
                {
                    "path": spec.rel_path,
                    "kind": spec.kind,
                    "present": True,
                    "non_empty": size_bytes > 0,
                    "size_bytes": size_bytes,
                    "sha256": digest,
                    "required_markers": list(spec.required_markers),
                    "missing_markers": list(spec.required_markers),
                    "passed": False,
                }
            )
            continue

        if not text.strip():
            findings.append(
                AuditFinding(
                    code="empty_governance_file",
                    severity="high",
                    category="governance_presence",
                    path=spec.rel_path,
                    subject=spec.rel_path,
                    detail=f"Required governance file {spec.rel_path!r} is empty.",
                )
            )
            records.append(
                {
                    "path": spec.rel_path,
                    "kind": spec.kind,
                    "present": True,
                    "non_empty": False,
                    "size_bytes": size_bytes,
                    "sha256": digest,
                    "required_markers": list(spec.required_markers),
                    "missing_markers": list(spec.required_markers),
                    "passed": False,
                }
            )
            continue

        missing_markers: list[str] = []
        file_passed = True

        if spec.kind == "json":
            try:
                parsed = parse_json_strict(text)
            except DuplicateJsonKeyError as exc:
                file_passed = False
                missing_markers = list(spec.required_markers)
                findings.append(
                    AuditFinding(
                        code="duplicate_json_key",
                        severity="high",
                        category="governance_presence",
                        path=spec.rel_path,
                        subject=spec.rel_path,
                        detail=str(exc),
                    )
                )
            except json.JSONDecodeError as exc:
                file_passed = False
                missing_markers = list(spec.required_markers)
                findings.append(
                    AuditFinding(
                        code="invalid_governance_json",
                        severity="high",
                        category="governance_presence",
                        path=spec.rel_path,
                        subject=spec.rel_path,
                        detail=f"Malformed JSON: {exc.msg}.",
                    )
                )
            else:
                if not isinstance(parsed, dict):
                    file_passed = False
                    missing_markers = list(spec.required_markers)
                    findings.append(
                        AuditFinding(
                            code="invalid_governance_json",
                            severity="high",
                            category="governance_presence",
                            path=spec.rel_path,
                            subject=spec.rel_path,
                            detail="Expected top-level JSON object.",
                        )
                    )
                else:
                    obj = cast(dict[str, Any], parsed)
                    for marker in spec.required_markers:
                        val = obj.get(marker)
                        if marker not in obj or val is None or val == "":
                            missing_markers.append(marker)
        else:
            for marker in spec.required_markers:
                if marker not in text:
                    missing_markers.append(marker)

        if file_passed and missing_markers:
            file_passed = False
            for marker in missing_markers:
                findings.append(
                    AuditFinding(
                        code="missing_structural_marker",
                        severity="medium",
                        category="governance_presence",
                        path=spec.rel_path,
                        subject=marker,
                        detail=(f"Required marker {marker!r} not found in {spec.rel_path!r}."),
                    )
                )

        records.append(
            {
                "path": spec.rel_path,
                "kind": spec.kind,
                "present": True,
                "non_empty": True,
                "size_bytes": size_bytes,
                "sha256": digest,
                "required_markers": list(spec.required_markers),
                "missing_markers": missing_markers,
                "passed": file_passed,
            }
        )

    return records, findings


def audit_dependency_dag(
    deps_path: Path,
    guarded_milestones: tuple[str, ...] = GUARDED_EMPIRICAL_MILESTONES,
    *,
    display_path: str = "conductor/dependencies.json",
) -> tuple[dict[str, Any], list[AuditFinding]]:
    """Audit dependencies.json strict JSON, statuses, Kahn DAG acyclicity, and non-promotion."""
    findings: list[AuditFinding] = []
    if not deps_path.is_file():
        findings.append(
            AuditFinding(
                code="missing_dependencies_file",
                severity="high",
                category="dependency_dag",
                path=display_path,
                subject=display_path,
                detail="Dependency manifest file is missing.",
            )
        )
        return (
            {
                "path": display_path,
                "sha256": None,
                "milestone_count": 0,
                "edge_count": 0,
                "status_counts": {},
                "dag_acyclic": False,
                "topological_order_count": 0,
                "cyclic_or_blocked_milestones": [],
                "guarded_empirical_milestones": {mid: "missing" for mid in guarded_milestones},
                "passed": False,
            },
            findings,
        )

    raw_bytes = deps_path.read_bytes()
    digest = _sha256_bytes(raw_bytes)
    try:
        data = load_json_object_strict(deps_path)
    except DuplicateJsonKeyError as exc:
        findings.append(
            AuditFinding(
                code="duplicate_json_key",
                severity="high",
                category="dependency_dag",
                path=display_path,
                subject=display_path,
                detail=str(exc),
            )
        )
        return (
            {
                "path": display_path,
                "sha256": digest,
                "milestone_count": 0,
                "edge_count": 0,
                "status_counts": {},
                "dag_acyclic": False,
                "topological_order_count": 0,
                "cyclic_or_blocked_milestones": [],
                "guarded_empirical_milestones": {mid: "unverified" for mid in guarded_milestones},
                "passed": False,
            },
            findings,
        )
    except (json.JSONDecodeError, ValueError, UnicodeDecodeError) as exc:
        findings.append(
            AuditFinding(
                code="invalid_dependencies_schema",
                severity="high",
                category="dependency_dag",
                path=display_path,
                subject=display_path,
                detail=f"Unable to parse dependency manifest as JSON object: {exc}.",
            )
        )
        return (
            {
                "path": display_path,
                "sha256": digest,
                "milestone_count": 0,
                "edge_count": 0,
                "status_counts": {},
                "dag_acyclic": False,
                "topological_order_count": 0,
                "cyclic_or_blocked_milestones": [],
                "guarded_empirical_milestones": {mid: "unverified" for mid in guarded_milestones},
                "passed": False,
            },
            findings,
        )

    milestones_raw = data.get("milestones")
    if not isinstance(milestones_raw, list):
        findings.append(
            AuditFinding(
                code="invalid_dependencies_schema",
                severity="high",
                category="dependency_dag",
                path=display_path,
                subject="milestones",
                detail="Field 'milestones' must be a JSON list.",
            )
        )
        return (
            {
                "path": display_path,
                "sha256": digest,
                "milestone_count": 0,
                "edge_count": 0,
                "status_counts": {},
                "dag_acyclic": False,
                "topological_order_count": 0,
                "cyclic_or_blocked_milestones": [],
                "guarded_empirical_milestones": {mid: "unverified" for mid in guarded_milestones},
                "passed": False,
            },
            findings,
        )

    milestone_status: dict[str, str] = {}
    prereqs_by_id: dict[str, list[str]] = {}
    status_counts: Counter[str] = Counter()

    for idx, entry in enumerate(cast(list[Any], milestones_raw)):
        if not isinstance(entry, dict):
            findings.append(
                AuditFinding(
                    code="invalid_milestone_entry",
                    severity="high",
                    category="dependency_dag",
                    path=display_path,
                    subject=f"milestones[{idx}]",
                    detail="Milestone entry must be a JSON object.",
                )
            )
            continue

        item = cast(dict[str, Any], entry)
        raw_id = item.get("id")
        if not isinstance(raw_id, str) or MILESTONE_ID_RE.fullmatch(raw_id) is None:
            findings.append(
                AuditFinding(
                    code="invalid_milestone_id",
                    severity="high",
                    category="dependency_dag",
                    path=display_path,
                    subject=f"milestones[{idx}]",
                    detail=f"Invalid milestone identifier: {raw_id!r}.",
                )
            )
            continue

        if raw_id in milestone_status:
            findings.append(
                AuditFinding(
                    code="duplicate_milestone_id",
                    severity="high",
                    category="dependency_dag",
                    path=display_path,
                    subject=raw_id,
                    detail=f"Duplicate milestone identifier {raw_id!r}.",
                )
            )
            continue

        raw_status = item.get("status")
        if not isinstance(raw_status, str) or raw_status not in ALLOWED_MILESTONE_STATUSES:
            findings.append(
                AuditFinding(
                    code="invalid_milestone_status",
                    severity="high",
                    category="dependency_dag",
                    path=display_path,
                    subject=raw_id,
                    detail=f"Disallowed milestone status {raw_status!r} for {raw_id!r}.",
                )
            )
            milestone_status[raw_id] = str(raw_status)
        else:
            milestone_status[raw_id] = raw_status
            status_counts[raw_status] += 1

        raw_prereqs: Any = item["requires"] if "requires" in item else item.get("depends_on")
        if not isinstance(raw_prereqs, list) or not all(
            isinstance(dep, str) and MILESTONE_ID_RE.fullmatch(dep) is not None
            for dep in cast(list[Any], raw_prereqs)
        ):
            findings.append(
                AuditFinding(
                    code="invalid_milestone_prerequisites",
                    severity="high",
                    category="dependency_dag",
                    path=display_path,
                    subject=raw_id,
                    detail=(
                        f"Milestone {raw_id!r} must define a list of valid prerequisite IDs "
                        "under 'requires' or 'depends_on'."
                    ),
                )
            )
            prereqs_by_id[raw_id] = []
        else:
            prereqs_by_id[raw_id] = list(cast(list[str], raw_prereqs))

    dependents: dict[str, list[str]] = {mid: [] for mid in milestone_status}
    in_degree: dict[str, int] = {mid: 0 for mid in milestone_status}
    edge_count = 0

    for mid in sorted(prereqs_by_id):
        for prereq in prereqs_by_id[mid]:
            if prereq not in milestone_status:
                findings.append(
                    AuditFinding(
                        code="dangling_dependency_reference",
                        severity="high",
                        category="dependency_dag",
                        path=display_path,
                        subject=f"{mid}->{prereq}",
                        detail=(
                            f"Milestone {mid!r} references nonexistent prerequisite {prereq!r}."
                        ),
                    )
                )
                continue
            dependents[prereq].append(mid)
            in_degree[mid] += 1
            edge_count += 1

    ready_heap: list[str] = [mid for mid, deg in in_degree.items() if deg == 0]
    heapq.heapify(ready_heap)
    topo_order: list[str] = []

    while ready_heap:
        current = heapq.heappop(ready_heap)
        topo_order.append(current)
        for dependent in dependents[current]:
            in_degree[dependent] -= 1
            if in_degree[dependent] == 0:
                heapq.heappush(ready_heap, dependent)

    cyclic_or_blocked = sorted(mid for mid, deg in in_degree.items() if deg > 0)
    dag_acyclic = len(cyclic_or_blocked) == 0
    if not dag_acyclic:
        findings.append(
            AuditFinding(
                code="dependency_cycle_detected",
                severity="high",
                category="dependency_dag",
                path=display_path,
                subject=",".join(cyclic_or_blocked),
                detail=(
                    "Kahn topological sort failed to resolve all milestones; "
                    f"cycle involves: {', '.join(cyclic_or_blocked)}."
                ),
            )
        )

    guarded_status: dict[str, str] = {}
    for guarded_id in guarded_milestones:
        observed = milestone_status.get(guarded_id)
        if observed is None:
            guarded_status[guarded_id] = "missing"
            findings.append(
                AuditFinding(
                    code="missing_guarded_milestone",
                    severity="high",
                    category="empirical_non_promotion",
                    path=display_path,
                    subject=guarded_id,
                    detail=f"Guarded empirical milestone {guarded_id!r} is missing.",
                )
            )
        else:
            guarded_status[guarded_id] = observed
            if observed == "complete":
                findings.append(
                    AuditFinding(
                        code="unauthorized_empirical_promotion",
                        severity="high",
                        category="empirical_non_promotion",
                        path=display_path,
                        subject=guarded_id,
                        detail=f"Guarded empirical milestone {guarded_id!r} is marked 'complete'.",
                    )
                )

    summary: dict[str, Any] = {
        "path": display_path,
        "sha256": digest,
        "milestone_count": len(milestone_status),
        "edge_count": edge_count,
        "status_counts": dict(sorted(status_counts.items())),
        "dag_acyclic": dag_acyclic,
        "topological_order_count": len(topo_order),
        "cyclic_or_blocked_milestones": cyclic_or_blocked,
        "guarded_empirical_milestones": guarded_status,
        "passed": len(findings) == 0,
    }
    return summary, findings


def _extract_bypass_count(
    payload: dict[str, Any],
    source_label: str,
    findings: list[AuditFinding],
) -> int | None:
    if "bypass_actors" in payload:
        actors = payload["bypass_actors"]
        if isinstance(actors, list):
            return len(cast(list[Any], actors))
        findings.append(
            AuditFinding(
                code="malformed_ruleset_field",
                severity="high",
                category="ruleset_safety",
                path=source_label,
                subject="bypass_actors",
                detail="Field 'bypass_actors' must be a list.",
            )
        )
        return None

    ruleset_obj = payload.get("ruleset")
    if isinstance(ruleset_obj, dict):
        rs = cast(dict[str, Any], ruleset_obj)
        if "bypass_actors" in rs:
            actors = rs["bypass_actors"]
            if isinstance(actors, list):
                return len(cast(list[Any], actors))
            findings.append(
                AuditFinding(
                    code="malformed_ruleset_field",
                    severity="high",
                    category="ruleset_safety",
                    path=source_label,
                    subject="ruleset.bypass_actors",
                    detail="Field 'ruleset.bypass_actors' must be a list.",
                )
            )
            return None
        if "bypass_count" in rs:
            count_val = rs["bypass_count"]
            if _is_non_negative_int(count_val):
                return cast(int, count_val)
            findings.append(
                AuditFinding(
                    code="malformed_ruleset_field",
                    severity="high",
                    category="ruleset_safety",
                    path=source_label,
                    subject="ruleset.bypass_count",
                    detail="Field 'ruleset.bypass_count' must be a non-negative integer.",
                )
            )
            return None

    findings.append(
        AuditFinding(
            code="malformed_ruleset_field",
            severity="high",
            category="ruleset_safety",
            path=source_label,
            subject="bypass_actors",
            detail="Missing 'bypass_actors' or 'ruleset.bypass_count' field.",
        )
    )
    return None


def _extract_rules_list(
    payload: dict[str, Any],
    source_label: str,
    findings: list[AuditFinding],
) -> list[dict[str, Any]] | None:
    raw_rules: Any = None
    field_name = "rules"
    if "rules" in payload:
        raw_rules = payload["rules"]
    elif "effective_rules" in payload:
        raw_rules = payload["effective_rules"]
        field_name = "effective_rules"
    elif isinstance(payload.get("ruleset"), dict) and "rules" in cast(
        dict[str, Any], payload["ruleset"]
    ):
        raw_rules = cast(dict[str, Any], payload["ruleset"])["rules"]
        field_name = "ruleset.rules"
    else:
        findings.append(
            AuditFinding(
                code="malformed_ruleset_field",
                severity="high",
                category="ruleset_safety",
                path=source_label,
                subject="rules",
                detail="Missing 'rules' or 'effective_rules' array in ruleset payload.",
            )
        )
        return None

    if not isinstance(raw_rules, list):
        findings.append(
            AuditFinding(
                code="malformed_ruleset_field",
                severity="high",
                category="ruleset_safety",
                path=source_label,
                subject=field_name,
                detail=f"Field {field_name!r} must be a list.",
            )
        )
        return None

    validated: list[dict[str, Any]] = []
    for idx, item in enumerate(cast(list[Any], raw_rules)):
        if not isinstance(item, dict) or not isinstance(
            cast(dict[str, Any], item).get("type"), str
        ):
            findings.append(
                AuditFinding(
                    code="malformed_ruleset_field",
                    severity="high",
                    category="ruleset_safety",
                    path=source_label,
                    subject=f"{field_name}[{idx}]",
                    detail="Each rule entry must be an object with a string 'type'.",
                )
            )
            return None
        validated.append(cast(dict[str, Any], item))
    return validated


def audit_ruleset_payload(
    payload: Any,
    *,
    source_label: str = "<ruleset>",
    required_bindings: tuple[tuple[str, int], ...] = REQUIRED_STATUS_CHECK_BINDINGS,
) -> tuple[dict[str, Any], list[AuditFinding]]:
    """Validate an offline GitHub ruleset payload for lockout safety and required checks."""
    expected_providers = dict(required_bindings)
    required_contexts = tuple(expected_providers.keys())
    findings: list[AuditFinding] = []
    if not isinstance(payload, dict):
        findings.append(
            AuditFinding(
                code="malformed_ruleset_field",
                severity="high",
                category="ruleset_safety",
                path=source_label,
                subject="<root>",
                detail="Ruleset payload must be a JSON object.",
            )
        )
        return (
            {
                "provided": True,
                "source": source_label,
                "enforcement": None,
                "bypass_count": None,
                "solo_maintainer_lockout_safe": False,
                "required_approving_review_count": None,
                "require_code_owner_review": None,
                "require_last_push_approval": None,
                "required_review_thread_resolution": None,
                "strict_required_status_checks_policy": None,
                "observed_status_check_contexts": [],
                "observed_status_check_providers": {},
                "missing_status_check_contexts": list(required_contexts),
                "mismatched_status_check_providers": [],
                "passed": False,
            },
            findings,
        )

    data = cast(dict[str, Any], payload)
    enforcement_raw: Any = data.get("enforcement")
    if enforcement_raw is None and isinstance(data.get("ruleset"), dict):
        enforcement_raw = cast(dict[str, Any], data["ruleset"]).get("enforcement")
    enforcement: str | None = None
    if enforcement_raw is not None:
        if not isinstance(enforcement_raw, str):
            findings.append(
                AuditFinding(
                    code="malformed_ruleset_field",
                    severity="high",
                    category="ruleset_safety",
                    path=source_label,
                    subject="enforcement",
                    detail="Field 'enforcement' must be a string when present.",
                )
            )
        else:
            enforcement = enforcement_raw
            if enforcement != "active":
                findings.append(
                    AuditFinding(
                        code="ruleset_not_active",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="enforcement",
                        detail=f"Ruleset enforcement is {enforcement!r}, expected 'active'.",
                    )
                )

    bypass_count = _extract_bypass_count(data, source_label, findings)
    rules = _extract_rules_list(data, source_label, findings)

    pr_params_list: list[dict[str, Any]] = []
    rsc_params_list: list[dict[str, Any]] = []
    pr_lockout_malformed = False
    if rules is not None:
        for rule in rules:
            rule_type = cast(str, rule["type"])
            params = rule.get("parameters")
            if rule_type == "pull_request":
                if isinstance(params, dict):
                    pr_params_list.append(cast(dict[str, Any], params))
                else:
                    pr_lockout_malformed = True
                    findings.append(
                        AuditFinding(
                            code="malformed_ruleset_field",
                            severity="high",
                            category="ruleset_safety",
                            path=source_label,
                            subject="pull_request.parameters",
                            detail="Rule 'pull_request' must have an object 'parameters' field.",
                        )
                    )
            elif rule_type == "required_status_checks":
                if isinstance(params, dict):
                    rsc_params_list.append(cast(dict[str, Any], params))
                else:
                    findings.append(
                        AuditFinding(
                            code="malformed_ruleset_field",
                            severity="high",
                            category="ruleset_safety",
                            path=source_label,
                            subject="required_status_checks.parameters",
                            detail=(
                                "Rule 'required_status_checks' must have an object "
                                "'parameters' field."
                            ),
                        )
                    )

    req_approvals: int | None = None
    req_code_owner: bool | None = None
    req_last_push: bool | None = None
    req_thread_res: bool | None = None
    lockout_triggered = False

    if rules is not None and not pr_params_list:
        findings.append(
            AuditFinding(
                code="missing_pull_request_rule",
                severity="high",
                category="ruleset_safety",
                path=source_label,
                subject="pull_request",
                detail="Ruleset lacks a 'pull_request' rule with object parameters.",
            )
        )
    elif pr_params_list:
        approvals_vals: list[int] = []
        code_owner_vals: list[bool] = []
        last_push_vals: list[bool] = []
        thread_res_vals: list[bool] = []
        for pr_params in pr_params_list:
            raw_count = pr_params.get("required_approving_review_count")
            if _is_non_negative_int(raw_count):
                approvals_vals.append(cast(int, raw_count))
            else:
                pr_lockout_malformed = True
                findings.append(
                    AuditFinding(
                        code="malformed_ruleset_field",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="required_approving_review_count",
                        detail="Must be a non-negative integer.",
                    )
                )

            raw_code_owner = pr_params.get("require_code_owner_review")
            if isinstance(raw_code_owner, bool):
                code_owner_vals.append(raw_code_owner)
            else:
                pr_lockout_malformed = True
                findings.append(
                    AuditFinding(
                        code="malformed_ruleset_field",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="require_code_owner_review",
                        detail="Must be a boolean.",
                    )
                )

            raw_last_push = pr_params.get("require_last_push_approval")
            if isinstance(raw_last_push, bool):
                last_push_vals.append(raw_last_push)
            else:
                pr_lockout_malformed = True
                findings.append(
                    AuditFinding(
                        code="malformed_ruleset_field",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="require_last_push_approval",
                        detail="Must be a boolean.",
                    )
                )

            raw_thread_res = pr_params.get("required_review_thread_resolution")
            if isinstance(raw_thread_res, bool):
                thread_res_vals.append(raw_thread_res)
            else:
                findings.append(
                    AuditFinding(
                        code="malformed_ruleset_field",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="required_review_thread_resolution",
                        detail="Must be a boolean.",
                    )
                )

        if approvals_vals:
            req_approvals = max(approvals_vals)
        if code_owner_vals:
            req_code_owner = any(code_owner_vals)
        if last_push_vals:
            req_last_push = any(last_push_vals)
        if thread_res_vals:
            req_thread_res = any(thread_res_vals)
            if not req_thread_res:
                findings.append(
                    AuditFinding(
                        code="review_thread_resolution_disabled",
                        severity="medium",
                        category="ruleset_safety",
                        path=source_label,
                        subject="required_review_thread_resolution",
                        detail="required_review_thread_resolution must be true.",
                    )
                )

        if bypass_count == 0:
            if req_approvals is not None and req_approvals >= 1:
                lockout_triggered = True
                findings.append(
                    AuditFinding(
                        code="solo_maintainer_lockout",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="required_approving_review_count",
                        detail=(
                            "Solo-maintainer lockout: bypass_actors is empty while "
                            f"required_approving_review_count={req_approvals} >= 1."
                        ),
                    )
                )
            if req_code_owner is True:
                lockout_triggered = True
                findings.append(
                    AuditFinding(
                        code="solo_maintainer_lockout",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="require_code_owner_review",
                        detail=(
                            "Solo-maintainer lockout: bypass_actors is empty while "
                            "require_code_owner_review=true."
                        ),
                    )
                )
            if req_last_push is True:
                lockout_triggered = True
                findings.append(
                    AuditFinding(
                        code="solo_maintainer_lockout",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="require_last_push_approval",
                        detail=(
                            "Solo-maintainer lockout: bypass_actors is empty while "
                            "require_last_push_approval=true."
                        ),
                    )
                )

    strict_policy: bool | None = None
    observed_contexts: list[str] = []
    observed_providers_summary: dict[str, list[int | None]] = {}
    missing_contexts: list[str] = list(required_contexts)
    mismatched_providers: list[str] = []

    if rules is not None and not rsc_params_list:
        findings.append(
            AuditFinding(
                code="missing_required_status_checks_rule",
                severity="high",
                category="ruleset_safety",
                path=source_label,
                subject="required_status_checks",
                detail="Ruleset lacks a 'required_status_checks' rule with object parameters.",
            )
        )
    elif rsc_params_list:
        strict_vals: list[bool] = []
        contexts_valid = True
        observed_providers: dict[str, set[int | None]] = {}
        for rsc_params in rsc_params_list:
            raw_strict = rsc_params.get("strict_required_status_checks_policy")
            if isinstance(raw_strict, bool):
                strict_vals.append(raw_strict)
            else:
                findings.append(
                    AuditFinding(
                        code="malformed_ruleset_field",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="strict_required_status_checks_policy",
                        detail="Must be a boolean.",
                    )
                )

            raw_checks = rsc_params.get("required_status_checks")
            if not isinstance(raw_checks, list):
                contexts_valid = False
                findings.append(
                    AuditFinding(
                        code="malformed_ruleset_field",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="required_status_checks",
                        detail="Field 'required_status_checks' must be a list.",
                    )
                )
            else:
                for idx, entry in enumerate(cast(list[Any], raw_checks)):
                    if not isinstance(entry, dict):
                        contexts_valid = False
                        findings.append(
                            AuditFinding(
                                code="malformed_ruleset_field",
                                severity="high",
                                category="ruleset_safety",
                                path=source_label,
                                subject=f"required_status_checks[{idx}]",
                                detail="Status check entry must be an object with 'context'.",
                            )
                        )
                        continue
                    entry_dict = cast(dict[str, Any], entry)
                    ctx = entry_dict.get("context")
                    if not isinstance(ctx, str) or not ctx.strip():
                        contexts_valid = False
                        findings.append(
                            AuditFinding(
                                code="malformed_ruleset_field",
                                severity="high",
                                category="ruleset_safety",
                                path=source_label,
                                subject=f"required_status_checks[{idx}].context",
                                detail="Status check context must be a non-empty string.",
                            )
                        )
                        continue
                    raw_integration = entry_dict.get("integration_id")
                    if raw_integration is not None and not _is_positive_int(raw_integration):
                        contexts_valid = False
                        findings.append(
                            AuditFinding(
                                code="malformed_ruleset_field",
                                severity="high",
                                category="ruleset_safety",
                                path=source_label,
                                subject=f"required_status_checks[{idx}].integration_id",
                                detail="Status check integration_id must be a positive integer or null.",
                            )
                        )
                        continue
                    integration_id = cast(int | None, raw_integration)
                    observed_providers.setdefault(ctx, set()).add(integration_id)

        if strict_vals:
            strict_policy = any(strict_vals)
            if not strict_policy:
                findings.append(
                    AuditFinding(
                        code="strict_status_checks_disabled",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject="strict_required_status_checks_policy",
                        detail="strict_required_status_checks_policy must be true.",
                    )
                )

        observed_contexts = sorted(observed_providers.keys())
        observed_providers_summary = {
            ctx: _sort_provider_ids(ids) for ctx, ids in sorted(observed_providers.items())
        }
        missing_contexts = [ctx for ctx in required_contexts if ctx not in observed_providers]
        for ctx, expected_id in expected_providers.items():
            if ctx in observed_providers and observed_providers[ctx] != {expected_id}:
                mismatched_providers.append(ctx)

        if contexts_valid:
            for ctx in missing_contexts:
                findings.append(
                    AuditFinding(
                        code="missing_required_status_check",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject=ctx,
                        detail=f"Required status check context {ctx!r} is missing.",
                    )
                )
            for ctx in mismatched_providers:
                expected_id = expected_providers[ctx]
                observed_ids = observed_providers_summary[ctx]
                findings.append(
                    AuditFinding(
                        code="status_check_provider_mismatch",
                        severity="high",
                        category="ruleset_safety",
                        path=source_label,
                        subject=ctx,
                        detail=(
                            f"Required status check {ctx!r} must be bound exclusively to "
                            f"integration_id={expected_id}; observed {observed_ids!r}."
                        ),
                    )
                )

    lockout_safe = (
        not lockout_triggered
        and not pr_lockout_malformed
        and bypass_count is not None
        and req_approvals is not None
        and req_code_owner is not None
        and req_last_push is not None
    )

    summary: dict[str, Any] = {
        "provided": True,
        "source": source_label,
        "enforcement": enforcement,
        "bypass_count": bypass_count,
        "solo_maintainer_lockout_safe": lockout_safe,
        "required_approving_review_count": req_approvals,
        "require_code_owner_review": req_code_owner,
        "require_last_push_approval": req_last_push,
        "required_review_thread_resolution": req_thread_res,
        "strict_required_status_checks_policy": strict_policy,
        "observed_status_check_contexts": observed_contexts,
        "observed_status_check_providers": observed_providers_summary,
        "missing_status_check_contexts": missing_contexts,
        "mismatched_status_check_providers": mismatched_providers,
        "passed": len(findings) == 0,
    }
    return summary, findings


def audit_ruleset_file(
    ruleset_path: Path,
    *,
    source_label: str | None = None,
) -> tuple[dict[str, Any], list[AuditFinding]]:
    """Load an offline ruleset JSON file strictly and validate all safety invariants."""
    label = source_label if source_label is not None else ruleset_path.name
    if not ruleset_path.is_file():
        finding = AuditFinding(
            code="missing_ruleset_file",
            severity="high",
            category="ruleset_safety",
            path=label,
            subject=label,
            detail=f"Ruleset JSON file {label!r} was not found.",
        )
        return (
            {
                "provided": True,
                "source": label,
                "sha256": None,
                "passed": False,
            },
            [finding],
        )

    raw_bytes = ruleset_path.read_bytes()
    digest = _sha256_bytes(raw_bytes)
    try:
        parsed = parse_json_strict(raw_bytes.decode("utf-8"))
    except DuplicateJsonKeyError as exc:
        finding = AuditFinding(
            code="duplicate_json_key",
            severity="high",
            category="ruleset_safety",
            path=label,
            subject=label,
            detail=str(exc),
        )
        return (
            {
                "provided": True,
                "source": label,
                "sha256": digest,
                "passed": False,
            },
            [finding],
        )
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        finding = AuditFinding(
            code="malformed_ruleset_json",
            severity="high",
            category="ruleset_safety",
            path=label,
            subject=label,
            detail=f"Unable to parse ruleset JSON: {exc}.",
        )
        return (
            {
                "provided": True,
                "source": label,
                "sha256": digest,
                "passed": False,
            },
            [finding],
        )

    summary, findings = audit_ruleset_payload(parsed, source_label=label)
    summary["sha256"] = digest
    return summary, findings


def _build_synthetic_repo(repo_dir: Path) -> None:
    """Create a minimal clean synthetic repository passing all governance and DAG checks."""
    (repo_dir / "conductor" / "policy").mkdir(parents=True, exist_ok=True)
    (repo_dir / "AGENTS.md").write_text(
        "# Agent instructions\n"
        "See conductor/policy/current.md and conductor/dependencies.json.\n"
        "Deliver a coherent work package.\n",
        encoding="utf-8",
    )
    (repo_dir / "SECURITY.md").write_text(
        "# Security policy\nReport a vulnerability privately. See CONTRIBUTING.md.\n",
        encoding="utf-8",
    )
    (repo_dir / "CONTRIBUTING.md").write_text(
        "# Contributing\nRead AGENTS.md and SECURITY.md.\n",
        encoding="utf-8",
    )
    (repo_dir / "security-insights.yml").write_text(
        "header:\n  schema-version: 2.2.0\nproject:\n  name: Synthetic\n"
        "  vulnerability-reporting:\n    reports-accepted: true\nrepository:\n  status: active\n",
        encoding="utf-8",
    )
    (repo_dir / ".bestpractices.json").write_text(
        json.dumps(
            {
                "name": "Synthetic Repo",
                "repo_url": "https://example.org/synthetic",
                "license": "Apache-2.0",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (repo_dir / "CITATION.cff").write_text(
        "cff-version: 1.2.0\ntitle: Synthetic\nauthors:\n  - family-names: Doe\n"
        "repository-code: https://example.org/synthetic\nlicense: Apache-2.0\n",
        encoding="utf-8",
    )
    (repo_dir / "codemeta.json").write_text(
        json.dumps(
            {
                "@context": "https://w3id.org/codemeta/3.0",
                "@type": "SoftwareSourceCode",
                "name": "Synthetic",
                "codeRepository": "https://example.org/synthetic",
                "license": "Apache-2.0",
                "author": [{"@type": "Person", "givenName": "Jane"}],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (repo_dir / "conductor" / "policy" / "current.md").write_text(
        "# Effective project policy\nAGENTS.md and dependencies.json govern work.\n",
        encoding="utf-8",
    )
    (repo_dir / "conductor" / "workflow.md").write_text(
        "# Work-package workflow\nSee work-packages.json and dependencies.json.\n",
        encoding="utf-8",
    )
    milestones: list[dict[str, Any]] = [
        {"id": "T00.context", "status": "complete", "requires": []},
        {"id": "A01.registry_policy", "status": "in_progress", "requires": ["T00.context"]},
    ]
    for guarded_id in GUARDED_EMPIRICAL_MILESTONES:
        milestones.append(
            {
                "id": guarded_id,
                "status": "conditional",
                "requires": ["T00.context"],
            }
        )
    (repo_dir / "conductor" / "dependencies.json").write_text(
        json.dumps({"schema_version": 1, "milestones": milestones}, indent=2) + "\n",
        encoding="utf-8",
    )


def _valid_synthetic_ruleset() -> dict[str, Any]:
    return {
        "id": 999999,
        "enforcement": "active",
        "bypass_actors": [],
        "rules": [
            {
                "type": "pull_request",
                "parameters": {
                    "required_approving_review_count": 0,
                    "require_code_owner_review": False,
                    "require_last_push_approval": False,
                    "required_review_thread_resolution": True,
                },
            },
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": True,
                    "required_status_checks": [
                        {"context": ctx, "integration_id": integration_id}
                        for ctx, integration_id in REQUIRED_STATUS_CHECK_BINDINGS
                    ],
                },
            },
        ],
    }


def run_synthetic_controls() -> dict[str, Any]:
    """Execute deterministic positive and negative synthetic controls."""
    cases: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="a01-controls-") as tmp_str:
        tmp_root = Path(tmp_str)

        pos_repo = tmp_root / "pos_repo"
        _build_synthetic_repo(pos_repo)
        _, gov_findings = audit_governance_files(pos_repo)
        _, dag_findings = audit_dependency_dag(pos_repo / "conductor" / "dependencies.json")
        _, rs_findings = audit_ruleset_payload(_valid_synthetic_ruleset(), source_label="pos")
        pos_codes = sorted({f.code for f in [*gov_findings, *dag_findings, *rs_findings]})
        cases.append(
            {
                "name": "positive_valid_repo_and_ruleset",
                "kind": "positive",
                "expected_code": None,
                "observed_codes": pos_codes,
                "passed": len(pos_codes) == 0,
            }
        )

        lockout_cases = (
            ("negative_lockout_approving_reviews", "required_approving_review_count", 1),
            ("negative_lockout_code_owner_review", "require_code_owner_review", True),
            ("negative_lockout_last_push_approval", "require_last_push_approval", True),
        )
        for case_name, param_key, param_val in lockout_cases:
            payload = _valid_synthetic_ruleset()
            cast(dict[str, Any], payload["rules"][0]["parameters"])[param_key] = param_val
            _, flist = audit_ruleset_payload(payload, source_label=case_name)
            codes = sorted({f.code for f in flist})
            cases.append(
                {
                    "name": case_name,
                    "kind": "negative",
                    "expected_code": "solo_maintainer_lockout",
                    "observed_codes": codes,
                    "passed": "solo_maintainer_lockout" in codes,
                }
            )

        multi_rule_lockout = _valid_synthetic_ruleset()
        cast(list[dict[str, Any]], multi_rule_lockout["rules"]).insert(
            0,
            {
                "type": "pull_request",
                "parameters": {
                    "required_approving_review_count": 1,
                    "require_code_owner_review": False,
                    "require_last_push_approval": False,
                    "required_review_thread_resolution": True,
                },
            },
        )
        _, flist = audit_ruleset_payload(multi_rule_lockout, source_label="multi_rule_lockout")
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_multi_rule_lockout",
                "kind": "negative",
                "expected_code": "solo_maintainer_lockout",
                "observed_codes": codes,
                "passed": "solo_maintainer_lockout" in codes,
            }
        )

        missing_ctx_payload = _valid_synthetic_ruleset()
        checks_list = cast(
            list[dict[str, Any]],
            missing_ctx_payload["rules"][1]["parameters"]["required_status_checks"],
        )
        missing_ctx_payload["rules"][1]["parameters"]["required_status_checks"] = [
            c for c in checks_list if c["context"] != "codecov/patch"
        ]
        _, flist = audit_ruleset_payload(missing_ctx_payload, source_label="missing_ctx")
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_missing_required_context",
                "kind": "negative",
                "expected_code": "missing_required_status_check",
                "observed_codes": codes,
                "passed": "missing_required_status_check" in codes,
            }
        )

        wrong_provider_payload = _valid_synthetic_ruleset()
        wrong_provider_payload["rules"][1]["parameters"]["required_status_checks"] = [
            {"context": ctx, "integration_id": 999999} for ctx, _ in REQUIRED_STATUS_CHECK_BINDINGS
        ]
        _, flist = audit_ruleset_payload(wrong_provider_payload, source_label="wrong_provider")
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_wrong_status_check_provider",
                "kind": "negative",
                "expected_code": "status_check_provider_mismatch",
                "observed_codes": codes,
                "passed": "status_check_provider_mismatch" in codes,
            }
        )

        missing_provider_payload = _valid_synthetic_ruleset()
        missing_provider_payload["rules"][1]["parameters"]["required_status_checks"] = [
            {"context": ctx} for ctx, _ in REQUIRED_STATUS_CHECK_BINDINGS
        ]
        _, flist = audit_ruleset_payload(missing_provider_payload, source_label="missing_provider")
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_missing_status_check_provider",
                "kind": "negative",
                "expected_code": "status_check_provider_mismatch",
                "observed_codes": codes,
                "passed": "status_check_provider_mismatch" in codes,
            }
        )

        no_strict = _valid_synthetic_ruleset()
        no_strict["rules"][1]["parameters"]["strict_required_status_checks_policy"] = False
        _, flist = audit_ruleset_payload(no_strict, source_label="no_strict")
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_strict_checks_disabled",
                "kind": "negative",
                "expected_code": "strict_status_checks_disabled",
                "observed_codes": codes,
                "passed": "strict_status_checks_disabled" in codes,
            }
        )

        no_thread = _valid_synthetic_ruleset()
        no_thread["rules"][0]["parameters"]["required_review_thread_resolution"] = False
        _, flist = audit_ruleset_payload(no_thread, source_label="no_thread")
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_thread_resolution_disabled",
                "kind": "negative",
                "expected_code": "review_thread_resolution_disabled",
                "observed_codes": codes,
                "passed": "review_thread_resolution_disabled" in codes,
            }
        )

        cycle_deps = tmp_root / "cycle_deps.json"
        cycle_milestones: list[dict[str, Any]] = [
            {"id": "M.a", "status": "in_progress", "requires": ["M.b"]},
            {"id": "M.b", "status": "in_progress", "requires": ["M.a"]},
        ] + [
            {"id": gid, "status": "conditional", "requires": []}
            for gid in GUARDED_EMPIRICAL_MILESTONES
        ]
        cycle_deps.write_text(
            json.dumps({"schema_version": 1, "milestones": cycle_milestones}),
            encoding="utf-8",
        )
        _, flist = audit_dependency_dag(cycle_deps)
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_dag_cycle",
                "kind": "negative",
                "expected_code": "dependency_cycle_detected",
                "observed_codes": codes,
                "passed": "dependency_cycle_detected" in codes,
            }
        )

        dangling_deps = tmp_root / "dangling_deps.json"
        dangling_milestones: list[dict[str, Any]] = [
            {"id": "M.root", "status": "in_progress", "requires": ["M.nonexistent"]},
        ] + [
            {"id": gid, "status": "conditional", "requires": []}
            for gid in GUARDED_EMPIRICAL_MILESTONES
        ]
        dangling_deps.write_text(
            json.dumps({"schema_version": 1, "milestones": dangling_milestones}),
            encoding="utf-8",
        )
        _, flist = audit_dependency_dag(dangling_deps)
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_dangling_dependency",
                "kind": "negative",
                "expected_code": "dangling_dependency_reference",
                "observed_codes": codes,
                "passed": "dangling_dependency_reference" in codes,
            }
        )

        promo_deps = tmp_root / "promo_deps.json"
        promo_milestones: list[dict[str, Any]] = [
            {
                "id": gid,
                "status": "complete" if gid == "T02.results" else "conditional",
                "requires": [],
            }
            for gid in GUARDED_EMPIRICAL_MILESTONES
        ]
        promo_deps.write_text(
            json.dumps({"schema_version": 1, "milestones": promo_milestones}),
            encoding="utf-8",
        )
        _, flist = audit_dependency_dag(promo_deps)
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_unauthorized_promotion",
                "kind": "negative",
                "expected_code": "unauthorized_empirical_promotion",
                "observed_codes": codes,
                "passed": "unauthorized_empirical_promotion" in codes,
            }
        )

        missing_repo = tmp_root / "missing_repo"
        _build_synthetic_repo(missing_repo)
        (missing_repo / "SECURITY.md").unlink()
        _, flist = audit_governance_files(missing_repo)
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_missing_governance_file",
                "kind": "negative",
                "expected_code": "missing_governance_file",
                "observed_codes": codes,
                "passed": "missing_governance_file" in codes,
            }
        )

        dup_deps = tmp_root / "dup_deps.json"
        dup_deps.write_text(
            '{"schema_version": 1, "schema_version": 2, "milestones": []}\n',
            encoding="utf-8",
        )
        _, flist = audit_dependency_dag(dup_deps)
        codes = sorted({f.code for f in flist})
        cases.append(
            {
                "name": "negative_duplicate_json_key",
                "kind": "negative",
                "expected_code": "duplicate_json_key",
                "observed_codes": codes,
                "passed": "duplicate_json_key" in codes,
            }
        )

    passed_count = sum(1 for item in cases if item["passed"])
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "promotes_a01": False,
        "promotes_milestones": False,
        "controls_total": len(cases),
        "controls_passed": passed_count,
        "all_passed": passed_count == len(cases),
        "cases": cases,
    }


def _detect_source_revision(repo_root: Path, explicit: str | None) -> str:
    if explicit is not None:
        return explicit
    try:
        output = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=15,
        ).strip()
        if HEX_SHA_40_RE.fullmatch(output):
            return output
    except (OSError, subprocess.SubprocessError):
        pass
    return "unknown"


def _ensure_writable_targets(targets: list[Path], *, overwrite: bool) -> None:
    if overwrite:
        return
    existing = [path for path in targets if path.exists()]
    if existing:
        joined = ", ".join(str(path) for path in existing)
        raise FileExistsError(
            f"Refusing to overwrite existing output without --overwrite: {joined}"
        )


def build_review_document(
    receipt: dict[str, Any],
    *,
    receipt_rel_path: str,
    receipt_sha256: str,
) -> dict[str, Any]:
    """Construct the SHA-256 bound deterministic review.json artifact."""
    findings = cast(list[dict[str, str]], receipt["findings"])
    findings_by_code = cast(dict[str, int], receipt["summary"]["findings_by_code"])
    gov_files = cast(list[dict[str, Any]], receipt["governance_files"])
    ruleset = cast(dict[str, Any], receipt["ruleset_audit"])
    controls = cast(dict[str, Any], receipt["synthetic_controls"])

    governance_bindings = [
        {
            "path": item["path"],
            "present": item["present"],
            "non_empty": item["non_empty"],
            "passed": item["passed"],
            "sha256": item["sha256"],
        }
        for item in gov_files
    ]

    disposition = (
        "offline_audit_passed_non_promoting"
        if receipt["audit_passed"]
        else "findings_recorded_without_relabeling"
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "review_date": receipt["audit_date"],
        "source_revision": receipt["source_revision"],
        "review_kind": ("Deterministic offline automated self-audit; no human approval inferred."),
        "independent_human_review": False,
        "promotes_a01": False,
        "promotes_milestones": False,
        "receipt_binding": {
            "path": receipt_rel_path,
            "sha256": receipt_sha256,
        },
        "governance_file_bindings": governance_bindings,
        "dependency_dag_binding": {
            "path": receipt["dependency_dag"]["path"],
            "sha256": receipt["dependency_dag"]["sha256"],
            "milestone_count": receipt["dependency_dag"]["milestone_count"],
            "edge_count": receipt["dependency_dag"]["edge_count"],
            "dag_acyclic": receipt["dependency_dag"]["dag_acyclic"],
            "guarded_milestones_checked": len(
                receipt["dependency_dag"]["guarded_empirical_milestones"]
            ),
        },
        "ruleset_binding": {
            "provided": ruleset["provided"],
            "source": ruleset.get("source"),
            "sha256": ruleset.get("sha256"),
            "passed": ruleset.get("passed"),
        },
        "synthetic_controls_summary": {
            "controls_total": controls["controls_total"],
            "controls_passed": controls["controls_passed"],
            "all_passed": controls["all_passed"],
        },
        "disposition": disposition,
        "finding_count": len(findings),
        "findings_by_code": findings_by_code,
        "recorded_findings": findings,
        "limits": [
            "Offline static check only; live GitHub provider settings and MFA stay separate.",
            "Non-promoting audit: neither A01.registry_policy nor empirical milestones advance.",
        ],
    }


def _audit_day(value: str) -> str:
    """Bind the reproduction command to the original calendar date."""
    if date.fromisoformat(value).isoformat() != value:
        raise ValueError("Expected an audit date in YYYY-MM-DD format")
    return value


def render_readme(receipt: dict[str, Any]) -> str:
    """Render an MD013/MD022/MD047-compliant README.md summary of the A01 audit."""
    summary = cast(dict[str, Any], receipt["summary"])
    dag = cast(dict[str, Any], receipt["dependency_dag"])
    ruleset = cast(dict[str, Any], receipt["ruleset_audit"])
    controls = cast(dict[str, Any], receipt["synthetic_controls"])
    gov_files = cast(list[dict[str, Any]], receipt["governance_files"])
    findings = cast(list[dict[str, str]], receipt["findings"])

    source_rev = str(receipt["source_revision"])
    short_rev = source_rev[:12] if len(source_rev) >= 12 else source_rev
    ruleset_state = (
        "passed"
        if ruleset["provided"] and ruleset["passed"]
        else "failed"
        if ruleset["provided"]
        else "not supplied"
    )
    status_label = "passed" if receipt["audit_passed"] else "findings_recorded"

    lines: list[str] = [
        "# A01 Registry Policy Offline Audit Qualification",
        "",
        f"Work package: `{WORK_PACKAGE_ID}` (`{MILESTONE_ID}`).",
        f"Source revision: `{source_rev}` (`{short_rev}`).",
        f"Audit date: `{receipt['audit_date']}`.",
        "Promotion state: `promotes_a01: false`, `promotes_milestones: false`.",
        "",
        "## Artifacts",
        "",
        "- [receipt.json](receipt.json): governance, DAG, ruleset, and control audit.",
        "- [review.json](review.json): SHA-256 bound deterministic review.",
        "",
        "## Audit Summary",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Audit status | {status_label} |",
        (
            f"| Governance files passed | "
            f"{summary['governance_files_passed']} / {summary['governance_files_checked']} |"
        ),
        f"| Milestones validated | {dag['milestone_count']} |",
        f"| Dependency edges | {dag['edge_count']} |",
        f"| DAG acyclic (Kahn sort) | {'yes' if dag['dag_acyclic'] else 'no'} |",
        (
            f"| Guarded milestones non-promoted | "
            f"{summary['guarded_milestones_non_promoted']} / "
            f"{summary['guarded_milestones_checked']} |"
        ),
        f"| Offline ruleset validation | {ruleset_state} |",
        (
            f"| Synthetic controls passed | "
            f"{controls['controls_passed']} / {controls['controls_total']} |"
        ),
        f"| Recorded findings | {summary['total_findings']} |",
        "",
        "## Governance and Registry Digests",
        "",
    ]

    for item in gov_files:
        sha = item["sha256"] or "missing"
        lines.append(f"- `{item['path']}`:")
        lines.append(f"  `{sha}`")

    if ruleset["provided"]:
        src = str(ruleset["source"])
        src_path = Path(src)
        lines.extend(
            [
                "",
                "## Offline Ruleset Validation",
                "",
                f"- Snapshot file: `{src_path.name}`",
                f"- Snapshot dir: `{src_path.parent.as_posix()}`",
                f"- SHA-256: `{ruleset.get('sha256') or 'none'}`",
                f"- Bypass count: `{ruleset.get('bypass_count')}`",
                f"- Lockout safe: `{ruleset.get('solo_maintainer_lockout_safe')}`",
                f"- Strict checks: `{ruleset.get('strict_required_status_checks_policy')}`",
                f"- Thread resolution: `{ruleset.get('required_review_thread_resolution')}`",
            ]
        )

    if findings:
        lines.extend(["", "## Recorded Findings", ""])
        for item in findings:
            lines.append(f"- `{item['code']}` (`{item['subject']}`)")
            lines.append(f"  `{item['path']}`")

    day = _audit_day(receipt["audit_date"])
    lines.extend(
        [
            "",
            "## Reproduction",
            "",
            "Start from a clean checkout of the recorded revision. Set `AUDIT_OUT`",
            "to a fresh absolute path outside the checkout for hosted receipts.",
            "For local receipts inside the repository, use the original relative path",
            "in a clean copy to preserve the review's receipt binding.",
        ]
    )
    command = [
        "python3 scripts/a01_registry_policy_audit.py audit-repo",
        "  --repo-root .",
        f"  --audit-date {day}",
    ]
    if ruleset["provided"]:
        lines.extend(
            [
                "Set `RULESET_JSON` to the recorded snapshot. Preserve the file name",
                "and its location relative to the checkout. Check its SHA-256 above.",
            ]
        )
        command.append('  --ruleset-json "${RULESET_JSON:?Set RULESET_JSON to the snapshot}"')
    command.append('  --out-dir "${AUDIT_OUT:?Set AUDIT_OUT to a fresh directory}"')
    lines.extend(
        [
            "",
            "```sh",
            " \\\n".join(command),
            "```",
            "",
            "## Scope and Non-Goals",
            "",
            "- Read-only offline audit; modifies no existing file on `main`.",
            "- Does not promote `A01.registry_policy` or any empirical milestone.",
            "- Live GitHub account MFA and provider state remain separate.",
        ]
    )

    return "\n".join(lines) + "\n"


def run_audit_repo(
    repo_root: Path,
    out_dir: Path,
    *,
    ruleset_json: Path | None = None,
    source_revision: str | None = None,
    audit_date: str = DEFAULT_AUDIT_DATE,
    overwrite: bool = False,
) -> tuple[dict[str, Any], int]:
    """Run the full offline A01 repository audit and persist qualification artifacts."""
    receipt_path = out_dir / "receipt.json"
    review_path = out_dir / "review.json"
    readme_path = out_dir / "README.md"
    _ensure_writable_targets([receipt_path, review_path, readme_path], overwrite=overwrite)

    gov_records, gov_findings = audit_governance_files(repo_root)
    dag_summary, dag_findings = audit_dependency_dag(repo_root / "conductor" / "dependencies.json")

    if ruleset_json is not None:
        ruleset_label = _relative_display_path(ruleset_json, repo_root)
        ruleset_summary, ruleset_findings = audit_ruleset_file(
            ruleset_json,
            source_label=ruleset_label,
        )
    else:
        ruleset_summary = {
            "provided": False,
            "source": None,
            "sha256": None,
            "passed": None,
            "note": "No offline ruleset JSON supplied.",
        }
        ruleset_findings = []

    controls_report = run_synthetic_controls()

    all_findings = [*gov_findings, *dag_findings, *ruleset_findings]
    findings_by_code = dict(sorted(Counter(f.code for f in all_findings).items()))
    guarded_map = cast(dict[str, str], dag_summary["guarded_empirical_milestones"])
    guarded_non_promoted = sum(
        1 for st in guarded_map.values() if st not in ("complete", "missing", "unverified")
    )
    gov_passed_count = sum(1 for rec in gov_records if rec["passed"])
    audit_passed = len(all_findings) == 0 and bool(controls_report["all_passed"])

    resolved_revision = _detect_source_revision(repo_root, source_revision)
    receipt: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "audit_date": _audit_day(audit_date),
        "source_revision": resolved_revision,
        "offline_only": True,
        "promotes_a01": False,
        "promotes_milestones": False,
        "audit_passed": audit_passed,
        "audit_status": "passed" if audit_passed else "findings_recorded",
        "summary": {
            "governance_files_checked": len(gov_records),
            "governance_files_passed": gov_passed_count,
            "milestones_validated": dag_summary["milestone_count"],
            "dependency_edges": dag_summary["edge_count"],
            "dag_acyclic": dag_summary["dag_acyclic"],
            "guarded_milestones_checked": len(guarded_map),
            "guarded_milestones_non_promoted": guarded_non_promoted,
            "ruleset_provided": ruleset_summary["provided"],
            "ruleset_passed": ruleset_summary["passed"],
            "synthetic_controls_total": controls_report["controls_total"],
            "synthetic_controls_passed": controls_report["controls_passed"],
            "total_findings": len(all_findings),
            "findings_by_code": findings_by_code,
        },
        "findings": [f.to_dict() for f in all_findings],
        "governance_files": gov_records,
        "dependency_dag": dag_summary,
        "ruleset_audit": ruleset_summary,
        "synthetic_controls": controls_report,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    receipt_text = json.dumps(receipt, indent=2) + "\n"
    receipt_path.write_text(receipt_text, encoding="utf-8")
    receipt_sha = _sha256_bytes(receipt_text.encode("utf-8"))

    receipt_rel = _relative_display_path(receipt_path, repo_root)
    review_doc = build_review_document(
        receipt,
        receipt_rel_path=receipt_rel,
        receipt_sha256=receipt_sha,
    )
    review_path.write_text(json.dumps(review_doc, indent=2) + "\n", encoding="utf-8")
    readme_path.write_text(render_readme(receipt), encoding="utf-8")

    return receipt, (0 if audit_passed else 1)


def run_verify_controls(out_dir: Path, *, overwrite: bool = False) -> tuple[dict[str, Any], int]:
    """Run deterministic synthetic controls and persist controls-receipt.json."""
    target = out_dir / "controls-receipt.json"
    _ensure_writable_targets([target], overwrite=overwrite)
    report = run_synthetic_controls()
    out_dir.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report, (0 if report["all_passed"] else 1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Offline A01.registry_policy governance, DAG, and ruleset safety auditor."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser(
        "audit-repo",
        help="Audit repository governance files, dependency DAG, and optional ruleset JSON.",
    )
    audit_parser.add_argument("--repo-root", type=Path, required=True)
    audit_parser.add_argument("--out-dir", type=Path, required=True)
    audit_parser.add_argument("--ruleset-json", type=Path, default=None)
    audit_parser.add_argument("--source-revision", type=str, default=None)
    audit_parser.add_argument("--audit-date", type=str, default=DEFAULT_AUDIT_DATE)
    audit_parser.add_argument("--overwrite", action="store_true")

    controls_parser = subparsers.add_parser(
        "verify-controls",
        help="Run deterministic positive and negative synthetic control checks.",
    )
    controls_parser.add_argument("--out-dir", type=Path, required=True)
    controls_parser.add_argument("--overwrite", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "audit-repo":
            receipt, code = run_audit_repo(
                repo_root=args.repo_root,
                out_dir=args.out_dir,
                ruleset_json=args.ruleset_json,
                source_revision=args.source_revision,
                audit_date=args.audit_date,
                overwrite=bool(args.overwrite),
            )
            print(json.dumps(receipt["summary"], indent=2))
            return code
        report, code = run_verify_controls(
            out_dir=args.out_dir,
            overwrite=bool(args.overwrite),
        )
        print(
            json.dumps(
                {
                    "controls_total": report["controls_total"],
                    "controls_passed": report["controls_passed"],
                    "all_passed": report["all_passed"],
                },
                indent=2,
            )
        )
        return code
    except (FileExistsError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
