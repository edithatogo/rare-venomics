#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Hosted A07 workflow security/hygiene monitor and deterministic snapshot triage CLI."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, Literal, NoReturn, TypedDict, cast

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-A07-HOSTED-TELEMETRY-01"
MILESTONE_ID: Final[str] = "A07.operational_maturity"
DEFAULT_STALE_DAYS: Final[int] = 2
DEFAULT_STAGE_TIMEOUT_S: Final[float] = 120.0

WORKFLOW_HEALTH_RECEIPT_NAME: Final[str] = "a07-workflow-health-receipt.json"
WORKFLOW_HEALTH_REPORT_NAME: Final[str] = "a07-workflow-health-report.md"
SNAPSHOT_TRIAGE_RECEIPT_NAME: Final[str] = "a07-snapshot-triage-receipt.json"
A07_AUDIT_RELPATH: Final[str] = "scripts/a07_ops_telemetry_audit.py"

HEX_SHA_40_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{40}$")
HEX_SHA_64_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-fA-F]{64}$")
BLOCK_SCALAR_RE: Final[re.Pattern[str]] = re.compile(r"^[|>][+-]?[1-9]?$")
EXPR_RE: Final[re.Pattern[str]] = re.compile(r"\$\{\{(.*?)\}\}", re.DOTALL)
UNSAFE_PR_EXPR_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(?:github\.event\.pull_request\.(?:title|body|head\.ref)"
    r"|github\.event\.issue\.(?:title|body)"
    r"|github\.event\.comment\.body"
    r"|github\.head_ref)\b"
)
INPUTS_EXPR_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(?:github\.event\.)?inputs\.[A-Za-z0-9_-]+\b"
)
GUARDED_INPUTS_TERNARY_RE: Final[re.Pattern[str]] = re.compile(
    r"^inputs\.[A-Za-z0-9_-]+\s*==\s*'[^'\n$`;&|<>()]+'"
    r"\s*&&\s*'[^'\n$`;&|<>()]+'"
    r"\s*\|\|\s*'[^'\n$`;&|<>()]+'$",
)

ACTIVE_RUN_STATUSES: Final[frozenset[str]] = frozenset(
    {"in_progress", "queued", "waiting", "requested", "pending"}
)
GREEN_CONCLUSIONS: Final[frozenset[str]] = frozenset({"success", "neutral", "skipped"})
FAILURE_CONCLUSIONS: Final[frozenset[str]] = frozenset(
    {"failure", "timed_out", "startup_failure", "action_required", "cancelled", "stale"}
)

TriageClass = Literal["green", "never_run", "stale_failure", "active_failure", "in_progress"]
StageStatus = Literal["passed", "failed", "not_present"]


class FindingRecord(TypedDict):
    """Structured security or hygiene finding emitted during workflow auditing."""

    code: str
    path: str
    line: int | None
    subject: str
    detail: str


class WorkflowSummary(TypedDict):
    """Per-workflow audit metrics."""

    path: str
    sha256: str
    has_permissions: bool
    job_count: int
    external_uses_count: int
    pinned_uses_count: int
    harden_runner_jobs: int
    checkout_steps: int
    checkout_persist_false: int
    hard_violation_count: int
    advisory_gap_count: int


class TelemetryStageResult(TypedDict):
    """Execution and verification record for scripts/a07_ops_telemetry_audit.py."""

    status: StageStatus
    script: str
    exit_code: int | None
    passed: bool
    budget_violation_count: int | None
    advisory_finding_count: int | None
    receipt_sha256: str | None
    violations: list[str]


class WorkflowHealthReceipt(TypedDict):
    """Top-level receipt emitted by the audit-workflows subcommand."""

    schema_version: int
    work_package_id: str
    milestone: str
    mode: Literal["audit-workflows"]
    workflows_scanned: int
    jobs_scanned: int
    external_uses_scanned: int
    hard_violation_count: int
    advisory_gap_count: int
    hard_violations: list[FindingRecord]
    advisory_gaps: list[FindingRecord]
    workflows: list[WorkflowSummary]
    a07_telemetry_stage: TelemetryStageResult
    all_checks_passed: bool
    promotes_a07: Literal[False]
    promotes_scientific_milestone: Literal[False]


class TriagedWorkflow(TypedDict):
    """Single workflow entry after deterministic snapshot triage."""

    path: str
    name: str
    last_run_id: int | None
    status: str | None
    conclusion: str | None
    created_at: str | None
    age_days: float | None
    classification: TriageClass


class SnapshotTriageReceipt(TypedDict):
    """Top-level receipt emitted by the triage-snapshot subcommand."""

    schema_version: int
    work_package_id: str
    milestone: str
    mode: Literal["triage-snapshot"]
    snapshot_path: str
    snapshot_sha256: str
    expected_sha256: str
    sha256_verified: Literal[True]
    reference_utc: str
    stale_days: int
    total_workflows: int
    counts: dict[str, int]
    fleet_health_rate: float | None
    observed_health_rate: float | None
    workflows: list[TriagedWorkflow]
    fail_on_active_failure: bool
    all_checks_passed: bool
    promotes_a07: Literal[False]
    promotes_scientific_milestone: Literal[False]


@dataclass
class _StepState:
    line: int
    key_indent: int | None
    uses_line: int | None = None
    uses_value: str | None = None
    persist_credentials: str | None = None


@dataclass
class _JobState:
    name: str
    line: int
    has_permissions: bool = False
    permissions_write_all: bool = False
    permissions_line: int | None = None
    reusable_uses_line: int | None = None
    reusable_uses_value: str | None = None
    steps: list[_StepState] | None = None


def _reject_json_constant(token: str) -> NoReturn:
    """Reject non-RFC-8259 JSON constants (NaN, Infinity, -Infinity)."""
    raise ValueError(f"Non-finite JSON constant rejected: {token!r}")


def load_strict_json_bytes(raw_bytes: bytes, label: str) -> object:
    """Decode UTF-8 and parse strict RFC 8259 JSON, rejecting non-finite constants."""
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Invalid UTF-8 in {label}: {exc}") from exc
    try:
        return cast(object, json.loads(text, parse_constant=_reject_json_constant))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON in {label}: {exc}") from exc


def dump_strict_json(payload: object) -> str:
    """Serialize payload as canonical strict RFC 8259 JSON with trailing newline."""
    return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _reject_symlinks(path: Path, label: str) -> None:
    """Reject symlinks on target path or any ancestor component."""
    for candidate in (path, *path.parents):
        if candidate.is_symlink():
            raise ValueError(f"Symlink rejected for {label}: {candidate}")


def resolve_caller_path(raw: Path, label: str, *, must_exist: bool = False) -> Path:
    """Resolve a path relative to the caller's CWD after rejecting symlinks."""
    candidate = raw if raw.is_absolute() else (Path.cwd() / raw)
    _reject_symlinks(candidate, label)
    resolved = candidate.resolve()
    if must_exist and not resolved.exists():
        raise FileNotFoundError(f"{label} does not exist: {raw}")
    return resolved


def parse_iso_utc(value: object, field_name: str) -> datetime:
    """Parse a timezone-aware ISO-8601 timestamp into UTC."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid timestamp for {field_name}: expected non-empty string")
    raw = value.strip()
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"Malformed ISO-8601 timestamp for {field_name}: {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"Timezone-naive timestamp rejected for {field_name}: {value!r}")
    return parsed.astimezone(UTC)


def _strip_yaml_comment(line: str) -> str:
    """Strip an unquoted YAML trailing comment in linear time."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
        elif in_single:
            if ch == "'":
                in_single = False
        else:
            if ch == '"':
                in_double = True
            elif ch == "'":
                in_single = True
            elif ch == "#" and (idx == 0 or line[idx - 1] in (" ", "\t")):
                return line[:idx].rstrip()
    return line.rstrip()


def _unquote_scalar(value: str) -> str:
    text = value.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        return text[1:-1].strip()
    return text


def _split_mapping_entry(text: str) -> tuple[str, str] | None:
    key, sep, rest = text.partition(":")
    if not sep or (rest and not rest[0].isspace()):
        return None
    clean_key = _unquote_scalar(key)
    if not clean_key:
        return None
    return clean_key, rest.strip()


def _is_block_scalar(value: str) -> bool:
    return bool(value) and BLOCK_SCALAR_RE.fullmatch(value) is not None


def _check_run_expressions(
    *,
    rel_path: str,
    job_name: str,
    lines: list[tuple[int, str]],
    hard_violations: list[FindingRecord],
    advisory_gaps: list[FindingRecord],
) -> None:
    """Inspect a complete run: scalar for unsafe GitHub Actions expression interpolation."""
    combined = "\n".join(line_text for _, line_text in lines)
    line_numbers = [line_no for line_no, _ in lines]
    for match in EXPR_RE.finditer(combined):
        expr = match.group(1).strip()
        compact_expr = " ".join(expr.split())
        expr_line = line_numbers[combined.count("\n", 0, match.start())]
        if UNSAFE_PR_EXPR_RE.search(expr) is not None:
            hard_violations.append(
                FindingRecord(
                    code="unsafe_run_expression_interpolation",
                    path=rel_path,
                    line=expr_line,
                    subject=f"job:{job_name}",
                    detail=(
                        f"Untrusted event expression '${{{{ {compact_expr} }}}}' interpolated "
                        "directly in run: block; bind via env: instead."
                    ),
                )
            )
        elif INPUTS_EXPR_RE.search(expr) is not None:
            if GUARDED_INPUTS_TERNARY_RE.fullmatch(expr) is not None:
                advisory_gaps.append(
                    FindingRecord(
                        code="guarded_inputs_ternary_in_run",
                        path=rel_path,
                        line=expr_line,
                        subject=f"job:{job_name}",
                        detail=(
                            "Guarded inputs ternary in run: block evaluates only to static "
                            "literals; prefer env: binding."
                        ),
                    )
                )
            else:
                hard_violations.append(
                    FindingRecord(
                        code="unsafe_run_expression_interpolation",
                        path=rel_path,
                        line=expr_line,
                        subject=f"job:{job_name}",
                        detail=(
                            f"Direct inputs expression '${{{{ {compact_expr} }}}}' interpolated "
                            "in run: block; bind via env: instead."
                        ),
                    )
                )


def _check_uses_pinning(
    *,
    rel_path: str,
    job_name: str,
    line_no: int,
    uses_value: str,
    hard_violations: list[FindingRecord],
) -> tuple[bool, bool]:
    """Check whether a uses: reference is external and pinned to a 40-hex commit SHA."""
    if uses_value.startswith("./"):
        return (False, True)
    is_self = uses_value.startswith("$/")
    if is_self:
        # Support commit-bound self-repository references: $/path@<40-hex-sha>
        # Also accept bare $/path without ref (treated as local, pinned)
        action_path, sep, ref = uses_value.partition("@")
        if not sep:
            # Bare $/path - treat as local reusable workflow
            if re.fullmatch(r"\$/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", action_path) and not any(
                part in (".", "..") for part in action_path[2:].split("/")
            ):
                return (False, True)
            hard_violations.append(
                FindingRecord(
                    code="unpinned_action_ref",
                    path=rel_path,
                    line=line_no,
                    subject=f"job:{job_name}",
                    detail=(
                        f"Self-repository reference '{uses_value}' has an invalid path. "
                        "Valid format: $/<path> or $/<path>@<40-hex-sha>."
                    ),
                )
            )
            return (True, False)
        # $/path@ref - validate path and ref
        if not (
            re.fullmatch(r"\$/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", action_path)
            and not any(part in (".", "..") for part in action_path[2:].split("/"))
            and HEX_SHA_40_RE.fullmatch(ref) is not None
        ):
            hard_violations.append(
                FindingRecord(
                    code="unpinned_action_ref",
                    path=rel_path,
                    line=line_no,
                    subject=f"job:{job_name}",
                    detail=(
                        f"Self-repository reference '{uses_value}' must have a valid path "
                        "and be pinned to a 40-character lowercase hexadecimal commit SHA."
                    ),
                )
            )
            return (True, False)
        return (False, True)
    action_name, sep, ref = uses_value.partition("@")
    if not sep or not action_name or HEX_SHA_40_RE.fullmatch(ref) is None:
        hard_violations.append(
            FindingRecord(
                code="unpinned_action_ref",
                path=rel_path,
                line=line_no,
                subject=f"job:{job_name}",
                detail=(
                    f"External action '{uses_value}' is not pinned to a 40-character "
                    "lowercase hexadecimal commit SHA."
                ),
            )
        )
        return (True, False)
    return (True, True)


def audit_workflow_file(
    workflow_path: Path,
    rel_path: str,
) -> tuple[WorkflowSummary, list[FindingRecord], list[FindingRecord]]:
    """Audit one GitHub Actions workflow YAML file for security and hygiene controls."""
    if workflow_path.is_symlink():
        raise ValueError(f"Symlinked workflow file rejected: {rel_path}")
    raw_bytes = workflow_path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Workflow file is not valid UTF-8: {rel_path}") from exc

    hard_violations: list[FindingRecord] = []
    advisory_gaps: list[FindingRecord] = []

    top_permissions = False
    top_permissions_write_all = False
    top_permissions_line: int | None = None

    jobs: list[_JobState] = []
    in_jobs = False
    job_indent: int | None = None
    current_job: _JobState | None = None
    job_prop_indent: int | None = None
    in_steps = False
    steps_indent: int | None = None
    step_indent: int | None = None
    current_step: _StepState | None = None
    in_step_with = False
    with_indent: int | None = None

    block_indent: int | None = None
    block_is_run = False
    run_block_job: str | None = None
    run_block_lines: list[tuple[int, str]] = []

    def _flush_run_block() -> None:
        nonlocal block_indent, block_is_run, run_block_job, run_block_lines
        if block_is_run and run_block_job is not None:
            _check_run_expressions(
                rel_path=rel_path,
                job_name=run_block_job,
                lines=run_block_lines,
                hard_violations=hard_violations,
                advisory_gaps=advisory_gaps,
            )
        block_indent = None
        block_is_run = False
        run_block_job = None
        run_block_lines = []

    for line_no, raw_line in enumerate(text.splitlines(), 1):
        stripped_raw = raw_line.strip()
        if not stripped_raw:
            if block_is_run:
                run_block_lines.append((line_no, raw_line))
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if block_indent is not None:
            if indent > block_indent:
                if block_is_run:
                    run_block_lines.append((line_no, raw_line))
                continue
            _flush_run_block()

        if stripped_raw.startswith("#"):
            continue

        stripped = _strip_yaml_comment(raw_line).strip()
        if indent == 0:
            in_jobs = False
            job_indent = None
            current_job = None
            job_prop_indent = None
            in_steps = False
            steps_indent = None
            step_indent = None
            current_step = None
            in_step_with = False
            with_indent = None
            entry = _split_mapping_entry(stripped)
            if entry is not None:
                key, val = entry
                if key == "permissions":
                    top_permissions = True
                    top_permissions_line = line_no
                    top_permissions_write_all = _unquote_scalar(val).lower() == "write-all"
                elif key == "jobs":
                    in_jobs = True
                elif _is_block_scalar(val):
                    block_indent = indent
                    block_is_run = False
            continue

        if not in_jobs:
            entry = _split_mapping_entry(stripped)
            if entry is not None and _is_block_scalar(entry[1]):
                block_indent = indent
                block_is_run = False
            continue

        if job_indent is None:
            job_indent = indent

        if indent == job_indent and not stripped.startswith("-"):
            entry = _split_mapping_entry(stripped)
            if entry is not None:
                current_job = _JobState(name=entry[0], line=line_no)
                jobs.append(current_job)
                job_prop_indent = None
                in_steps = False
                steps_indent = None
                step_indent = None
                current_step = None
                in_step_with = False
                with_indent = None
            continue

        if current_job is None:
            continue

        if in_steps and steps_indent is not None:
            is_list_item = stripped == "-" or stripped.startswith("- ")
            if indent < steps_indent or (indent == steps_indent and not is_list_item):
                in_steps = False
                steps_indent = None
                step_indent = None
                current_step = None
                in_step_with = False
                with_indent = None
            else:
                if is_list_item and (step_indent is None or indent == step_indent):
                    step_indent = indent
                    in_step_with = False
                    with_indent = None
                    remainder = stripped[1:].lstrip()
                    key_col = indent + (len(stripped) - len(remainder)) if remainder else None
                    current_step = _StepState(line=line_no, key_indent=key_col)
                    assert current_job.steps is not None
                    current_job.steps.append(current_step)
                    if remainder and key_col is not None:
                        entry = _split_mapping_entry(remainder)
                        if entry is not None:
                            s_key, s_val = entry
                            if s_key == "uses":
                                current_step.uses_line = line_no
                                current_step.uses_value = _unquote_scalar(s_val)
                            elif s_key == "run":
                                block_indent = key_col
                                block_is_run = True
                                run_block_job = current_job.name
                                run_block_lines = (
                                    [] if _is_block_scalar(s_val) else [(line_no, s_val)]
                                )
                            elif s_key == "with" and s_val == "":
                                in_step_with = True
                                with_indent = key_col
                            elif _is_block_scalar(s_val):
                                block_indent = key_col
                                block_is_run = False
                    continue

                if current_step is not None:
                    if in_step_with and with_indent is not None and indent > with_indent:
                        entry = _split_mapping_entry(stripped)
                        if entry is not None:
                            if _is_block_scalar(entry[1]):
                                block_indent = indent
                                block_is_run = False
                            elif entry[0] == "persist-credentials":
                                current_step.persist_credentials = _unquote_scalar(entry[1])
                        continue
                    in_step_with = False
                    with_indent = None

                    if current_step.key_indent is None:
                        current_step.key_indent = indent
                    entry = _split_mapping_entry(stripped)
                    if entry is not None and indent == current_step.key_indent:
                        s_key, s_val = entry
                        if s_key == "uses":
                            current_step.uses_line = line_no
                            current_step.uses_value = _unquote_scalar(s_val)
                        elif s_key == "run":
                            block_indent = indent
                            block_is_run = True
                            run_block_job = current_job.name
                            run_block_lines = [] if _is_block_scalar(s_val) else [(line_no, s_val)]
                        elif s_key == "with" and s_val == "":
                            in_step_with = True
                            with_indent = indent
                        elif _is_block_scalar(s_val):
                            block_indent = indent
                            block_is_run = False
                    elif entry is not None and _is_block_scalar(entry[1]):
                        block_indent = indent
                        block_is_run = False
                continue

        if job_prop_indent is None:
            job_prop_indent = indent
        entry = _split_mapping_entry(stripped)
        if entry is None:
            continue
        key, val = entry
        if indent == job_prop_indent:
            if key == "permissions":
                current_job.has_permissions = True
                current_job.permissions_line = line_no
                current_job.permissions_write_all = _unquote_scalar(val).lower() == "write-all"
            elif key == "uses":
                current_job.reusable_uses_line = line_no
                current_job.reusable_uses_value = _unquote_scalar(val)
            elif key == "steps":
                in_steps = True
                steps_indent = indent
                step_indent = None
                current_step = None
                in_step_with = False
                with_indent = None
                current_job.steps = []
            elif _is_block_scalar(val):
                block_indent = indent
                block_is_run = False
        elif _is_block_scalar(val):
            block_indent = indent
            block_is_run = False

    if block_indent is not None:
        _flush_run_block()

    if not top_permissions:
        hard_violations.append(
            FindingRecord(
                code="missing_permissions",
                path=rel_path,
                line=None,
                subject="workflow",
                detail="Workflow omits an explicit top-level permissions: declaration.",
            )
        )
    elif top_permissions_write_all:
        hard_violations.append(
            FindingRecord(
                code="overbroad_permissions",
                path=rel_path,
                line=top_permissions_line,
                subject="workflow",
                detail="Workflow declares overly broad 'permissions: write-all'.",
            )
        )

    external_uses_count = 0
    pinned_uses_count = 0
    harden_runner_jobs = 0
    checkout_steps = 0
    checkout_persist_false = 0

    for job in jobs:
        if job.has_permissions and job.permissions_write_all:
            hard_violations.append(
                FindingRecord(
                    code="overbroad_permissions",
                    path=rel_path,
                    line=job.permissions_line,
                    subject=f"job:{job.name}",
                    detail=f"Job '{job.name}' declares overly broad 'permissions: write-all'.",
                )
            )
        if job.reusable_uses_value is not None and job.reusable_uses_line is not None:
            is_ext, is_pinned = _check_uses_pinning(
                rel_path=rel_path,
                job_name=job.name,
                line_no=job.reusable_uses_line,
                uses_value=job.reusable_uses_value,
                hard_violations=hard_violations,
            )
            if is_ext:
                external_uses_count += 1
                if is_pinned:
                    pinned_uses_count += 1
            continue

        job_steps = job.steps or []
        has_harden_runner = False
        for step in job_steps:
            if step.uses_value is None or step.uses_line is None:
                continue
            is_ext, is_pinned = _check_uses_pinning(
                rel_path=rel_path,
                job_name=job.name,
                line_no=step.uses_line,
                uses_value=step.uses_value,
                hard_violations=hard_violations,
            )
            if is_ext:
                external_uses_count += 1
                if is_pinned:
                    pinned_uses_count += 1

            action_repo = step.uses_value.partition("@")[0].lower()
            if action_repo == "step-security/harden-runner":
                has_harden_runner = True
            elif action_repo == "actions/checkout":
                checkout_steps += 1
                if (
                    step.persist_credentials is not None
                    and step.persist_credentials.lower() == "false"
                ):
                    checkout_persist_false += 1
                else:
                    advisory_gaps.append(
                        FindingRecord(
                            code="checkout_persist_credentials_not_false",
                            path=rel_path,
                            line=step.uses_line,
                            subject=f"job:{job.name}",
                            detail=(
                                "actions/checkout does not explicitly set "
                                "'persist-credentials: false'."
                            ),
                        )
                    )

        if has_harden_runner:
            harden_runner_jobs += 1
        else:
            advisory_gaps.append(
                FindingRecord(
                    code="missing_harden_runner",
                    path=rel_path,
                    line=job.line,
                    subject=f"job:{job.name}",
                    detail=f"Job '{job.name}' does not invoke step-security/harden-runner.",
                )
            )

    summary = WorkflowSummary(
        path=rel_path,
        sha256=sha256,
        has_permissions=top_permissions,
        job_count=len(jobs),
        external_uses_count=external_uses_count,
        pinned_uses_count=pinned_uses_count,
        harden_runner_jobs=harden_runner_jobs,
        checkout_steps=checkout_steps,
        checkout_persist_false=checkout_persist_false,
        hard_violation_count=len(hard_violations),
        advisory_gap_count=len(advisory_gaps),
    )
    return summary, hard_violations, advisory_gaps


def _verify_a07_telemetry_receipt(
    payload: object,
) -> tuple[list[str], int | None, int | None]:
    """Validate authoritative pass invariants in an a07_ops_telemetry_audit.py receipt."""
    violations: list[str] = []
    if not isinstance(payload, dict):
        return (["A07 telemetry receipt root must be a JSON object."], None, None)
    data = cast(dict[str, Any], payload)

    if data.get("all_checks_passed") is False or data.get("passed") is False:
        violations.append("A07 telemetry receipt reported a failed authoritative pass flag.")

    if data.get("promotes_a07") is not False:
        violations.append("A07 telemetry receipt must assert promotes_a07=false.")
    if data.get("admits_real_cohorts") is not False:
        violations.append("A07 telemetry receipt must assert admits_real_cohorts=false.")
    if data.get("timestamp_proxy_is_not_mttr") is not True:
        violations.append("A07 telemetry receipt must assert timestamp_proxy_is_not_mttr=true.")
    if data.get("timestamp_proxy_is_not_queue_cpu") is not True:
        violations.append(
            "A07 telemetry receipt must assert timestamp_proxy_is_not_queue_cpu=true."
        )

    budget_raw = data.get("workflow_budget_audit")
    if not isinstance(budget_raw, dict):
        violations.append("A07 telemetry receipt missing workflow_budget_audit object.")
        return (violations, None, None)
    budget = cast(dict[str, Any], budget_raw)

    budget_violations = budget.get("budget_violation_count")
    advisory_count = budget.get("advisory_finding_count")
    if type(budget_violations) is not int or budget_violations < 0:
        violations.append("A07 telemetry receipt has invalid budget_violation_count.")
        budget_violations_out: int | None = None
    else:
        budget_violations_out = budget_violations
        if budget_violations != 0:
            violations.append(
                f"A07 telemetry audit reported {budget_violations} budget violation(s)."
            )

    advisory_out = advisory_count if type(advisory_count) is int else None

    timeout_audit = budget.get("timeout_audit")
    if isinstance(timeout_audit, dict):
        ta = cast(dict[str, Any], timeout_audit)
        for field in ("unbounded_timeout_jobs", "excessive_timeout_jobs", "invalid_timeout_jobs"):
            val = ta.get(field)
            if type(val) is not int or val != 0:
                violations.append(f"A07 timeout_audit.{field} expected 0, got {val!r}.")
    else:
        violations.append("A07 telemetry receipt missing timeout_audit object.")

    retention_audit = budget.get("artifact_retention_audit")
    if isinstance(retention_audit, dict):
        ret_val = cast(dict[str, Any], retention_audit).get("retention_violations")
        if type(ret_val) is not int or ret_val != 0:
            violations.append(
                f"A07 artifact_retention_audit.retention_violations expected 0, got {ret_val!r}."
            )
    else:
        violations.append("A07 telemetry receipt missing artifact_retention_audit object.")

    cron_audit = budget.get("cron_schedule_audit")
    if isinstance(cron_audit, dict):
        cron_val = cast(dict[str, Any], cron_audit).get("utc_collision_count")
        if type(cron_val) is not int or cron_val != 0:
            violations.append(
                f"A07 cron_schedule_audit.utc_collision_count expected 0, got {cron_val!r}."
            )
    else:
        violations.append("A07 telemetry receipt missing cron_schedule_audit object.")

    return (violations, budget_violations_out, advisory_out)


def run_a07_telemetry_stage(
    repo_root: Path,
    output_dir: Path,
    *,
    timeout_s: float = DEFAULT_STAGE_TIMEOUT_S,
) -> TelemetryStageResult:
    """Execute scripts/a07_ops_telemetry_audit.py in an isolated subprocess if present."""
    script_path = repo_root / A07_AUDIT_RELPATH
    if not script_path.exists():
        return TelemetryStageResult(
            status="not_present",
            script=A07_AUDIT_RELPATH,
            exit_code=None,
            passed=True,
            budget_violation_count=None,
            advisory_finding_count=None,
            receipt_sha256=None,
            violations=[],
        )
    if script_path.is_symlink():
        return TelemetryStageResult(
            status="failed",
            script=A07_AUDIT_RELPATH,
            exit_code=None,
            passed=False,
            budget_violation_count=None,
            advisory_finding_count=None,
            receipt_sha256=None,
            violations=[f"Symlinked audit script rejected: {A07_AUDIT_RELPATH}"],
        )

    stage_output = output_dir / "a07-ops-telemetry-stage.json"
    env = os.environ.copy()
    env["PYTHONWARNINGS"] = "error"
    cmd = [
        sys.executable,
        str(script_path),
        "--repo-root",
        str(repo_root),
        "--output",
        str(stage_output),
        "--overwrite",
    ]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return TelemetryStageResult(
            status="failed",
            script=A07_AUDIT_RELPATH,
            exit_code=None,
            passed=False,
            budget_violation_count=None,
            advisory_finding_count=None,
            receipt_sha256=None,
            violations=[f"Subprocess timed out after {timeout_s}s."],
        )

    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or "non-zero exit"
        return TelemetryStageResult(
            status="failed",
            script=A07_AUDIT_RELPATH,
            exit_code=proc.returncode,
            passed=False,
            budget_violation_count=None,
            advisory_finding_count=None,
            receipt_sha256=None,
            violations=[f"Subprocess exited with code {proc.returncode}: {detail}"],
        )

    if not stage_output.is_file() or stage_output.is_symlink():
        return TelemetryStageResult(
            status="failed",
            script=A07_AUDIT_RELPATH,
            exit_code=proc.returncode,
            passed=False,
            budget_violation_count=None,
            advisory_finding_count=None,
            receipt_sha256=None,
            violations=["A07 telemetry audit did not produce a regular JSON output file."],
        )

    raw_bytes = stage_output.read_bytes()
    receipt_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    try:
        parsed = load_strict_json_bytes(raw_bytes, str(stage_output))
    except ValueError as exc:
        return TelemetryStageResult(
            status="failed",
            script=A07_AUDIT_RELPATH,
            exit_code=proc.returncode,
            passed=False,
            budget_violation_count=None,
            advisory_finding_count=None,
            receipt_sha256=receipt_sha256,
            violations=[str(exc)],
        )

    violations, budget_count, advisory_count = _verify_a07_telemetry_receipt(parsed)
    passed = len(violations) == 0
    return TelemetryStageResult(
        status="passed" if passed else "failed",
        script=A07_AUDIT_RELPATH,
        exit_code=proc.returncode,
        passed=passed,
        budget_violation_count=budget_count,
        advisory_finding_count=advisory_count,
        receipt_sha256=receipt_sha256,
        violations=violations,
    )


def render_workflow_health_report(receipt: WorkflowHealthReceipt) -> str:
    """Render a deterministic MD013-compliant Markdown report for audit-workflows."""
    lines = [
        "# A07 Workflow Health and Operational Telemetry Report",
        "",
        f"- Work package: `{receipt['work_package_id']}`",
        f"- Milestone: `{receipt['milestone']}`",
        f"- Workflows scanned: `{receipt['workflows_scanned']}`",
        f"- Jobs scanned: `{receipt['jobs_scanned']}`",
        f"- External `uses:` scanned: `{receipt['external_uses_scanned']}`",
        f"- Hard security violations: `{receipt['hard_violation_count']}`",
        f"- Advisory hygiene gaps: `{receipt['advisory_gap_count']}`",
        f"- A07 telemetry stage: `{receipt['a07_telemetry_stage']['status']}`",
        f"- All checks passed: `{receipt['all_checks_passed']}`",
        f"- `promotes_a07`: `{receipt['promotes_a07']}`",
        f"- `promotes_scientific_milestone`: `{receipt['promotes_scientific_milestone']}`",
        "",
        "## Hard Violations",
        "",
    ]
    if not receipt["hard_violations"]:
        lines.append("None.")
    else:
        lines.append("| Code | Path | Line | Subject | Detail |")
        lines.append("| --- | --- | ---: | --- | --- |")
        for item in receipt["hard_violations"]:
            line_str = str(item["line"]) if item["line"] is not None else "-"
            lines.append(
                f"| `{item['code']}` | `{item['path']}` | {line_str} | "
                f"`{item['subject']}` | {item['detail']} |"
            )

    lines.extend(["", "## Advisory Gaps", ""])
    if not receipt["advisory_gaps"]:
        lines.append("None.")
    else:
        lines.append("| Code | Path | Line | Subject | Detail |")
        lines.append("| --- | --- | ---: | --- | --- |")
        for item in receipt["advisory_gaps"]:
            line_str = str(item["line"]) if item["line"] is not None else "-"
            lines.append(
                f"| `{item['code']}` | `{item['path']}` | {line_str} | "
                f"`{item['subject']}` | {item['detail']} |"
            )

    stage = receipt["a07_telemetry_stage"]
    lines.extend(["", "## A07 Telemetry Stage", ""])
    if not stage["violations"]:
        lines.append(f"Stage `{stage['script']}` completed with status `{stage['status']}`.")
    else:
        for violation in stage["violations"]:
            lines.append(f"- {violation}")

    return "\n".join(lines) + "\n"


def run_audit_workflows(
    repo_root: Path,
    output_dir: Path,
    *,
    stage_timeout_s: float = DEFAULT_STAGE_TIMEOUT_S,
) -> WorkflowHealthReceipt:
    """Scan all workflows under repo_root and execute the A07 telemetry audit stage."""
    resolved_repo = resolve_caller_path(repo_root, "repo-root", must_exist=True)
    if not resolved_repo.is_dir():
        raise NotADirectoryError(f"repo-root is not a directory: {repo_root}")
    resolved_out = resolve_caller_path(output_dir, "output-dir", must_exist=False)
    resolved_out.mkdir(parents=True, exist_ok=True)

    workflows_dir = resolved_repo / ".github" / "workflows"
    _reject_symlinks(workflows_dir, ".github/workflows")
    if not workflows_dir.is_dir():
        raise FileNotFoundError(f"Missing workflows directory: {workflows_dir}")

    workflow_files = sorted(
        path
        for path in workflows_dir.iterdir()
        if path.suffix in (".yml", ".yaml") and (path.is_file() or path.is_symlink())
    )
    if not workflow_files:
        raise ValueError(f"No workflow YAML files found under {workflows_dir}")

    summaries: list[WorkflowSummary] = []
    hard_violations: list[FindingRecord] = []
    advisory_gaps: list[FindingRecord] = []
    for wf_path in workflow_files:
        rel_path = f".github/workflows/{wf_path.name}"
        summary, wf_hard, wf_advisory = audit_workflow_file(wf_path, rel_path)
        summaries.append(summary)
        hard_violations.extend(wf_hard)
        advisory_gaps.extend(wf_advisory)

    stage = run_a07_telemetry_stage(resolved_repo, resolved_out, timeout_s=stage_timeout_s)
    all_passed = len(hard_violations) == 0 and stage["passed"]

    receipt = WorkflowHealthReceipt(
        schema_version=SCHEMA_VERSION,
        work_package_id=WORK_PACKAGE_ID,
        milestone=MILESTONE_ID,
        mode="audit-workflows",
        workflows_scanned=len(summaries),
        jobs_scanned=sum(item["job_count"] for item in summaries),
        external_uses_scanned=sum(item["external_uses_count"] for item in summaries),
        hard_violation_count=len(hard_violations),
        advisory_gap_count=len(advisory_gaps),
        hard_violations=hard_violations,
        advisory_gaps=advisory_gaps,
        workflows=summaries,
        a07_telemetry_stage=stage,
        all_checks_passed=all_passed,
        promotes_a07=False,
        promotes_scientific_milestone=False,
    )

    receipt_path = resolved_out / WORKFLOW_HEALTH_RECEIPT_NAME
    report_path = resolved_out / WORKFLOW_HEALTH_REPORT_NAME
    receipt_path.write_text(dump_strict_json(receipt), encoding="utf-8")
    report_path.write_text(render_workflow_health_report(receipt), encoding="utf-8")
    return receipt


def _classify_workflow_entry(
    entry: object,
    idx: int,
    reference_dt: datetime,
    stale_days: int,
) -> TriagedWorkflow:
    """Validate and deterministically classify one workflow snapshot entry."""
    if not isinstance(entry, dict):
        raise ValueError(f"workflows[{idx}] must be a JSON object")
    item = cast(dict[str, Any], entry)

    wf_path = item.get("path")
    wf_name = item.get("name")
    if not isinstance(wf_path, str) or not wf_path.strip():
        raise ValueError(f"workflows[{idx}].path must be a non-empty string")
    if not isinstance(wf_name, str) or not wf_name.strip():
        raise ValueError(f"workflows[{idx}].name must be a non-empty string")

    last_run_id = item.get("last_run_id")
    status = item.get("status")
    conclusion = item.get("conclusion")
    created_raw = item.get("created_at")

    if last_run_id is None:
        if status is not None or conclusion is not None or created_raw is not None:
            raise ValueError(
                f"workflows[{idx}] ({wf_path}) has null last_run_id with non-null run fields"
            )
        return TriagedWorkflow(
            path=wf_path.strip(),
            name=wf_name.strip(),
            last_run_id=None,
            status=None,
            conclusion=None,
            created_at=None,
            age_days=None,
            classification="never_run",
        )

    if type(last_run_id) is not int or last_run_id <= 0:
        raise ValueError(f"workflows[{idx}].last_run_id must be a positive integer or null")
    if not isinstance(status, str) or not status.strip():
        raise ValueError(f"workflows[{idx}].status must be a non-empty string")
    status_norm = status.strip().lower()

    created_dt = parse_iso_utc(created_raw, f"workflows[{idx}].created_at")
    age_seconds = (reference_dt - created_dt).total_seconds()
    if age_seconds < 0:
        raise ValueError(
            f"workflows[{idx}].created_at ({created_dt.isoformat()}) "
            f"is after reference_utc ({reference_dt.isoformat()})"
        )
    age_days = round(age_seconds / 86400.0, 6)

    if status_norm in ACTIVE_RUN_STATUSES:
        if conclusion is not None:
            raise ValueError(
                f"workflows[{idx}] ({wf_path}) is active ({status_norm}) with non-null conclusion"
            )
        return TriagedWorkflow(
            path=wf_path.strip(),
            name=wf_name.strip(),
            last_run_id=last_run_id,
            status=status_norm,
            conclusion=None,
            created_at=created_dt.isoformat(),
            age_days=age_days,
            classification="in_progress",
        )

    if status_norm != "completed":
        raise ValueError(f"workflows[{idx}].status unsupported: {status!r}")
    if not isinstance(conclusion, str) or not conclusion.strip():
        raise ValueError(
            f"workflows[{idx}].conclusion must be a non-empty string when status is completed"
        )
    conclusion_norm = conclusion.strip().lower()

    if conclusion_norm in GREEN_CONCLUSIONS:
        classification: TriageClass = "green"
    elif conclusion_norm in FAILURE_CONCLUSIONS:
        classification = "stale_failure" if age_days > float(stale_days) else "active_failure"
    else:
        raise ValueError(f"workflows[{idx}].conclusion unsupported: {conclusion!r}")

    return TriagedWorkflow(
        path=wf_path.strip(),
        name=wf_name.strip(),
        last_run_id=last_run_id,
        status=status_norm,
        conclusion=conclusion_norm,
        created_at=created_dt.isoformat(),
        age_days=age_days,
        classification=classification,
    )


def run_triage_snapshot(
    snapshot_path: Path,
    expected_sha256: str,
    output_dir: Path,
    *,
    stale_days: int = DEFAULT_STALE_DAYS,
    fail_on_active_failure: bool = False,
) -> SnapshotTriageReceipt:
    """Verify and deterministically triage a workflow-run snapshot JSON file."""
    if not HEX_SHA_64_RE.fullmatch(expected_sha256):
        raise ValueError(f"expected-sha256 must be a 64-character hex digest: {expected_sha256!r}")
    if type(stale_days) is not int or stale_days < 0:
        raise ValueError(f"stale-days must be a non-negative integer: {stale_days!r}")

    resolved_snapshot = resolve_caller_path(snapshot_path, "snapshot", must_exist=True)
    if not resolved_snapshot.is_file():
        raise ValueError(f"snapshot path is not a regular file: {snapshot_path}")
    resolved_out = resolve_caller_path(output_dir, "output-dir", must_exist=False)
    resolved_out.mkdir(parents=True, exist_ok=True)

    raw_bytes = resolved_snapshot.read_bytes()
    actual_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    expected_lower = expected_sha256.lower()
    if actual_sha256 != expected_lower:
        raise ValueError(
            f"Snapshot SHA-256 mismatch: expected {expected_lower}, observed {actual_sha256}"
        )

    parsed = load_strict_json_bytes(raw_bytes, str(snapshot_path))
    if not isinstance(parsed, dict):
        raise ValueError("Snapshot JSON root must be an object")
    snap = cast(dict[str, Any], parsed)

    reference_dt = parse_iso_utc(snap.get("reference_utc"), "reference_utc")
    workflows_raw = snap.get("workflows")
    if not isinstance(workflows_raw, list):
        raise ValueError("Snapshot JSON must contain a 'workflows' list")

    triaged: list[TriagedWorkflow] = []
    seen_paths: set[str] = set()
    for idx, entry in enumerate(cast(list[object], workflows_raw)):
        record = _classify_workflow_entry(entry, idx, reference_dt, stale_days)
        if record["path"] in seen_paths:
            raise ValueError(f"Duplicate workflow path in snapshot: {record['path']}")
        seen_paths.add(record["path"])
        triaged.append(record)

    triaged.sort(key=lambda item: item["path"])
    counter: Counter[str] = Counter(item["classification"] for item in triaged)
    counts: dict[str, int] = {
        "active_failure": counter["active_failure"],
        "green": counter["green"],
        "in_progress": counter["in_progress"],
        "never_run": counter["never_run"],
        "stale_failure": counter["stale_failure"],
    }
    total = len(triaged)
    observed = total - counts["never_run"]
    fleet_health_rate = round(counts["green"] / total, 6) if total > 0 else None
    observed_health_rate = round(counts["green"] / observed, 6) if observed > 0 else None
    all_passed = not (fail_on_active_failure and counts["active_failure"] > 0)

    receipt = SnapshotTriageReceipt(
        schema_version=SCHEMA_VERSION,
        work_package_id=WORK_PACKAGE_ID,
        milestone=MILESTONE_ID,
        mode="triage-snapshot",
        snapshot_path=snapshot_path.as_posix(),
        snapshot_sha256=actual_sha256,
        expected_sha256=expected_lower,
        sha256_verified=True,
        reference_utc=reference_dt.isoformat(),
        stale_days=stale_days,
        total_workflows=total,
        counts=counts,
        fleet_health_rate=fleet_health_rate,
        observed_health_rate=observed_health_rate,
        workflows=triaged,
        fail_on_active_failure=fail_on_active_failure,
        all_checks_passed=all_passed,
        promotes_a07=False,
        promotes_scientific_milestone=False,
    )

    receipt_path = resolved_out / SNAPSHOT_TRIAGE_RECEIPT_NAME
    receipt_path.write_text(dump_strict_json(receipt), encoding="utf-8")
    return receipt


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_p = subparsers.add_parser(
        "audit-workflows",
        help="Scan all .github/workflows/*.yml files and run scripts/a07_ops_telemetry_audit.py",
    )
    audit_p.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root directory containing .github/workflows (default: .)",
    )
    audit_p.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Directory where receipt JSON and Markdown report are written",
    )
    audit_p.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if hard workflow violations or A07 telemetry stage checks fail",
    )

    triage_p = subparsers.add_parser(
        "triage-snapshot",
        help="Verify SHA-256 and deterministically triage a workflow-run snapshot JSON",
    )
    triage_p.add_argument(
        "--snapshot",
        type=Path,
        required=True,
        help="Path to workflow-run snapshot JSON file",
    )
    triage_p.add_argument(
        "--expected-sha256",
        required=True,
        help="Expected 64-character hexadecimal SHA-256 digest of the snapshot file",
    )
    triage_p.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Directory where triage receipt JSON is written",
    )
    triage_p.add_argument(
        "--stale-days",
        type=int,
        default=DEFAULT_STALE_DAYS,
        help="Age threshold in days separating active_failure from stale_failure (default: 2)",
    )
    triage_p.add_argument(
        "--fail-on-active-failure",
        action="store_true",
        help="Exit non-zero when one or more workflows are classified as active_failure",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for the A07 workflow health and operational telemetry monitor."""
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "audit-workflows":
            receipt = run_audit_workflows(args.repo_root, args.output_dir)
            if args.check and not receipt["all_checks_passed"]:
                return 1
            return 0
        triage = run_triage_snapshot(
            args.snapshot,
            args.expected_sha256,
            args.output_dir,
            stale_days=args.stale_days,
            fail_on_active_failure=args.fail_on_active_failure,
        )
        if not triage["all_checks_passed"]:
            return 1
        return 0
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
