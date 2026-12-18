#!/usr/bin/env python3
"""Read-only offline GitHub Actions and lockfile supply-chain auditor for A02."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, cast

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-A02-SUPPLY-CHAIN-AUDIT-01"
MILESTONE_ID: Final[str] = "A02.security_supply_chain"
DEFAULT_AUDIT_DATE: Final[str] = "2026-12-15"

HEX_SHA_40_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{40}$")
MAX_VERSION_LENGTH: Final[int] = 128
CARGO_SEMVER_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
    r"(?:-(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)
PEP440_VERSION_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?:[0-9]+!)?"
    r"[0-9]+(?:\.[0-9]+)*"
    r"(?:[-_.]?(?:alpha|beta|preview|pre|rc|a|b|c)(?:[-_.]?[0-9]+)?)?"
    r"(?:(?:-[0-9]+)|(?:[-_.]?(?:post|rev|r)(?:[-_.]?[0-9]+)?))?"
    r"(?:[-_.]?dev(?:[-_.]?[0-9]+)?)?"
    r"(?:\+[0-9A-Za-z]+(?:[._-][0-9A-Za-z]+)*)?$",
    re.IGNORECASE,
)
BLOCK_SCALAR_RE: Final[re.Pattern[str]] = re.compile(r"^[|>][+-]?[1-9]?$")

DEFAULT_LOCKFILES: Final[tuple[tuple[str, str], ...]] = (
    ("tools/hf-release/uv.lock", "python-uv"),
    ("tools/catalogue/Cargo.lock", "rust-cargo"),
    ("tools/sesame-rs/Cargo.lock", "rust-cargo"),
)


@dataclass(frozen=True)
class AuditFinding:
    """Single factual supply-chain finding without relabeling or suppression."""

    code: str
    severity: str
    category: str
    path: str
    line: int | None
    subject: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "category": self.category,
            "path": self.path,
            "line": self.line,
            "subject": self.subject,
            "detail": self.detail,
        }


def _empty_str_dict() -> dict[str, str]:
    return {}


def _empty_step_list() -> list[_StepRecord]:
    return []


def _empty_flow_error_list() -> list[tuple[int, str]]:
    return []


@dataclass
class _StepRecord:
    line: int
    indent: int
    key_indent: int | None = None
    uses_line: int | None = None
    uses_value: str | None = None
    with_inputs: dict[str, str] = field(default_factory=_empty_str_dict)
    unsupported_flow_line: int | None = None
    unsupported_flow_detail: str | None = None


@dataclass
class _JobRecord:
    name: str
    line: int
    indent: int
    has_permissions: bool = False
    permissions_mode: str = "inherited"
    permissions_line: int | None = None
    permissions_scopes: dict[str, str] = field(default_factory=_empty_str_dict)
    reusable_uses_line: int | None = None
    reusable_uses_value: str | None = None
    steps: list[_StepRecord] = field(default_factory=_empty_step_list)
    unsupported_flow_entries: list[tuple[int, str]] = field(default_factory=_empty_flow_error_list)


@dataclass(frozen=True)
class _ParsedWorkflow:
    top_permissions_present: bool
    top_permissions_mode: str
    top_permissions_line: int | None
    top_permissions_scopes: dict[str, str]
    jobs: list[_JobRecord]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _strip_yaml_comment(line: str) -> str:
    """Strip unquoted YAML comments in linear time without backtracking regexes."""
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


def _unquote_yaml_scalar(value: str) -> str:
    text = value.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        return text[1:-1].strip()
    return text


def _split_mapping_entry(text: str) -> tuple[str, str] | None:
    """Split a simple YAML mapping entry 'key: value' without regex backtracking."""
    key, sep, rest = text.partition(":")
    if not sep or (rest and not rest[0].isspace()):
        return None
    clean_key = _unquote_yaml_scalar(key)
    if not clean_key:
        return None
    return clean_key, rest.strip()


def _is_block_scalar(value: str) -> bool:
    return bool(value) and BLOCK_SCALAR_RE.fullmatch(value) is not None


def _classify_permissions_value(value: str) -> tuple[str, bool]:
    """Return (mode, expects_mapping_children) for a permissions: declaration."""
    scalar = _unquote_yaml_scalar(value)
    if scalar == "":
        return ("mapping", True)
    if scalar == "{}":
        return ("empty", False)
    return (scalar.lower(), False)


def _split_flow_entry(entry: str) -> tuple[str, str] | None:
    """Split one YAML flow mapping 'key: value' entry in linear time."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(entry):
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
            elif ch in ("{", "["):
                return None
            elif ch == ":":
                raw_key = entry[:idx].strip()
                raw_val = entry[idx + 1 :]
                key_quoted = (
                    len(raw_key) >= 2 and raw_key[0] == raw_key[-1] and raw_key[0] in ("'", '"')
                )
                if key_quoted or not raw_val or raw_val[0].isspace():
                    clean_key = _unquote_yaml_scalar(raw_key)
                    if not clean_key:
                        return None
                    return clean_key, raw_val.strip()
    return None


def _parse_flow_mapping(text: str) -> dict[str, str] | None:
    """Parse a single-line YAML flow mapping '{k: v, ...}' in linear time."""
    if not (text.startswith("{") and text.endswith("}")):
        return None
    inner = text[1:-1].strip()
    if not inner:
        return {}

    parts: list[str] = []
    start = 0
    in_single = False
    in_double = False
    escaped = False
    brace_depth = 0
    bracket_depth = 0

    for idx, ch in enumerate(inner):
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
            elif ch == "{":
                brace_depth += 1
            elif ch == "}":
                brace_depth -= 1
                if brace_depth < 0:
                    return None
            elif ch == "[":
                bracket_depth += 1
            elif ch == "]":
                bracket_depth -= 1
                if bracket_depth < 0:
                    return None
            elif ch == "," and brace_depth == 0 and bracket_depth == 0:
                parts.append(inner[start:idx].strip())
                start = idx + 1

    if in_single or in_double or brace_depth != 0 or bracket_depth != 0:
        return None
    tail = inner[start:].strip()
    if tail:
        parts.append(tail)

    mapping: dict[str, str] = {}
    for part in parts:
        if not part:
            return None
        parsed = _split_flow_entry(part)
        if parsed is None:
            return None
        mapping[parsed[0]] = parsed[1]
    return mapping


def _apply_step_with_flow(step: _StepRecord, line_no: int, val: str) -> None:
    """Parse an inline YAML flow mapping for a step's 'with' field."""
    parsed_with = _parse_flow_mapping(val)
    if parsed_with is None:
        step.unsupported_flow_line = line_no
        step.unsupported_flow_detail = (
            f"Unsupported or malformed YAML flow mapping in step 'with' field: {val!r}."
        )
        return
    for with_key, with_val in parsed_with.items():
        step.with_inputs[with_key] = _unquote_yaml_scalar(with_val)


def _apply_flow_step(step: _StepRecord, line_no: int, text: str) -> None:
    """Parse a flow-style workflow step '{uses: ..., with: {...}}' or fail closed."""
    parsed_step = _parse_flow_mapping(text)
    if parsed_step is None:
        step.unsupported_flow_line = line_no
        step.unsupported_flow_detail = (
            f"Unsupported or malformed YAML flow mapping in workflow step: {text!r}."
        )
        return
    if "uses" in parsed_step:
        step.uses_line = line_no
        step.uses_value = _unquote_yaml_scalar(parsed_step["uses"])
    if "with" in parsed_step:
        with_val = parsed_step["with"]
        if with_val.startswith("{"):
            _apply_step_with_flow(step, line_no, with_val)
        elif with_val:
            step.unsupported_flow_line = line_no
            step.unsupported_flow_detail = (
                f"Unsupported non-mapping 'with' value in flow-style step: {with_val!r}."
            )


def _apply_step_field(
    step: _StepRecord,
    line_no: int,
    field_indent: int,
    key: str,
    val: str,
) -> tuple[bool, int | None, int | None]:
    """Apply a key/value field inside a workflow step.

    Returns (in_step_with, with_indent, block_indent).
    """
    if key == "uses":
        step.uses_line = line_no
        step.uses_value = _unquote_yaml_scalar(val)
        return (False, None, None)
    if key == "with":
        if val == "":
            return (True, field_indent, None)
        if val.startswith("{"):
            _apply_step_with_flow(step, line_no, val)
        return (False, None, None)
    if _is_block_scalar(val):
        return (False, None, field_indent)
    return (False, None, None)


def _parse_workflow_yaml(text: str) -> _ParsedWorkflow:
    """Parse GitHub Actions workflow structure using linear-time stdlib scanning."""
    top_permissions_present = False
    top_permissions_mode = "missing"
    top_permissions_line: int | None = None
    top_permissions_scopes: dict[str, str] = {}

    jobs: list[_JobRecord] = []
    block_indent: int | None = None
    in_top_permissions = False
    in_jobs = False
    job_indent: int | None = None
    current_job: _JobRecord | None = None
    job_prop_indent: int | None = None
    in_job_permissions = False
    job_perm_indent: int | None = None
    in_steps = False
    steps_indent: int | None = None
    step_indent: int | None = None
    current_step: _StepRecord | None = None
    in_step_with = False
    with_indent: int | None = None

    for line_no, raw_line in enumerate(text.splitlines(), 1):
        stripped_raw = raw_line.strip()
        if not stripped_raw or stripped_raw.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if block_indent is not None:
            if indent > block_indent:
                continue
            block_indent = None

        stripped = _strip_yaml_comment(raw_line).strip()
        if indent == 0:
            in_top_permissions = False
            in_jobs = False
            job_indent = None
            current_job = None
            job_prop_indent = None
            in_job_permissions = False
            job_perm_indent = None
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
                    top_permissions_present = True
                    top_permissions_line = line_no
                    top_permissions_mode, in_top_permissions = _classify_permissions_value(val)
                elif key == "jobs":
                    in_jobs = True
                elif _is_block_scalar(val):
                    block_indent = indent
            continue

        if in_top_permissions:
            entry = _split_mapping_entry(stripped)
            if entry is not None:
                top_permissions_scopes[entry[0]] = _unquote_yaml_scalar(entry[1]).lower()
            continue

        if not in_jobs:
            entry = _split_mapping_entry(stripped)
            if entry is not None and _is_block_scalar(entry[1]):
                block_indent = indent
            continue

        if job_indent is None:
            job_indent = indent

        if indent == job_indent and not stripped.startswith("-"):
            entry = _split_mapping_entry(stripped)
            if entry is not None:
                current_job = _JobRecord(name=entry[0], line=line_no, indent=indent)
                if entry[1]:
                    current_job.unsupported_flow_entries.append(
                        (
                            line_no,
                            f"Unsupported inline value for job '{entry[0]}': {entry[1]!r}.",
                        )
                    )
                jobs.append(current_job)
                job_prop_indent = None
                in_job_permissions = False
                job_perm_indent = None
                in_steps = False
                steps_indent = None
                step_indent = None
                current_step = None
                in_step_with = False
                with_indent = None
            continue

        if current_job is None:
            continue

        if in_job_permissions and job_perm_indent is not None and indent > job_perm_indent:
            entry = _split_mapping_entry(stripped)
            if entry is not None:
                current_job.permissions_scopes[entry[0]] = _unquote_yaml_scalar(entry[1]).lower()
            continue
        in_job_permissions = False
        job_perm_indent = None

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
                    current_step = _StepRecord(line=line_no, indent=indent, key_indent=key_col)
                    current_job.steps.append(current_step)
                    if remainder and key_col is not None:
                        if remainder.startswith("{"):
                            _apply_flow_step(current_step, line_no, remainder)
                        else:
                            entry = _split_mapping_entry(remainder)
                            if entry is not None:
                                in_step_with, with_indent, block_indent = _apply_step_field(
                                    current_step, line_no, key_col, entry[0], entry[1]
                                )
                    continue

                if current_step is not None:
                    if in_step_with and with_indent is not None and indent > with_indent:
                        entry = _split_mapping_entry(stripped)
                        if entry is not None:
                            if _is_block_scalar(entry[1]):
                                block_indent = indent
                            else:
                                current_step.with_inputs[entry[0]] = _unquote_yaml_scalar(entry[1])
                        continue
                    in_step_with = False
                    with_indent = None

                    if current_step.key_indent is None:
                        current_step.key_indent = indent
                        if stripped.startswith("{"):
                            _apply_flow_step(current_step, line_no, stripped)
                            continue
                    entry = _split_mapping_entry(stripped)
                    if entry is not None:
                        if indent == current_step.key_indent:
                            in_step_with, with_indent, block_indent = _apply_step_field(
                                current_step, line_no, indent, entry[0], entry[1]
                            )
                        elif _is_block_scalar(entry[1]):
                            block_indent = indent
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
                mode, expects_children = _classify_permissions_value(val)
                current_job.permissions_mode = mode
                in_job_permissions = expects_children
                job_perm_indent = indent if expects_children else None
            elif key == "uses":
                current_job.reusable_uses_line = line_no
                current_job.reusable_uses_value = _unquote_yaml_scalar(val)
            elif key == "steps":
                in_steps = True
                steps_indent = indent
                step_indent = None
                current_step = None
                in_step_with = False
                with_indent = None
                if val and val != "[]":
                    current_job.unsupported_flow_entries.append(
                        (
                            line_no,
                            f"Unsupported inline flow sequence for 'steps': {val!r}.",
                        )
                    )
            elif _is_block_scalar(val):
                block_indent = indent
        elif _is_block_scalar(val):
            block_indent = indent

    return _ParsedWorkflow(
        top_permissions_present=top_permissions_present,
        top_permissions_mode=top_permissions_mode,
        top_permissions_line=top_permissions_line,
        top_permissions_scopes=top_permissions_scopes,
        jobs=jobs,
    )


def _check_uses_reference(
    *,
    rel_path: str,
    job_name: str,
    line_no: int,
    uses_value: str,
    findings: list[AuditFinding],
) -> tuple[bool, bool]:
    """Check one uses: reference. Returns (is_external, is_sha_pinned)."""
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
            findings.append(
                AuditFinding(
                    code="unpinned_action_ref",
                    severity="high",
                    category="workflow_pinning",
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
            findings.append(
                AuditFinding(
                    code="unpinned_action_ref",
                    severity="high",
                    category="workflow_pinning",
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
        findings.append(
            AuditFinding(
                code="unpinned_action_ref",
                severity="high",
                category="workflow_pinning",
                path=rel_path,
                line=line_no,
                subject=f"job:{job_name}",
                detail=(
                    f"Action reference '{uses_value}' is not pinned to a "
                    "40-character lowercase hexadecimal commit SHA."
                ),
            )
        )
        return (True, False)
    return (True, True)


def classify_uses_scalar(value: str) -> tuple[str, bool, bool]:
    """Reuse the reference checker on a complete YAML scalar, retaining invalid text."""
    reference = _unquote_yaml_scalar(_strip_yaml_comment(value))
    external, pinned = _check_uses_reference(
        rel_path="",
        job_name="",
        line_no=0,
        uses_value=reference,
        findings=[],
    )
    return reference, external, pinned


def audit_workflow_file(
    repo_root: Path, workflow_path: Path
) -> tuple[dict[str, Any], list[AuditFinding]]:
    """Audit one GitHub Actions workflow file without modifying it."""
    rel_path = workflow_path.relative_to(repo_root).as_posix()
    raw_bytes = workflow_path.read_bytes()
    parsed = _parse_workflow_yaml(raw_bytes.decode("utf-8"))

    findings: list[AuditFinding] = []
    if not parsed.top_permissions_present:
        findings.append(
            AuditFinding(
                code="missing_top_level_permissions",
                severity="medium",
                category="workflow_permissions",
                path=rel_path,
                line=None,
                subject="workflow",
                detail="Workflow does not declare an explicit top-level permissions block.",
            )
        )
    elif parsed.top_permissions_mode == "write-all":
        findings.append(
            AuditFinding(
                code="permissions_write_all",
                severity="high",
                category="workflow_permissions",
                path=rel_path,
                line=parsed.top_permissions_line,
                subject="workflow",
                detail="Workflow declares overly broad top-level 'permissions: write-all'.",
            )
        )
    elif parsed.top_permissions_mode == "mapping" and not parsed.top_permissions_scopes:
        findings.append(
            AuditFinding(
                code="empty_permissions_mapping",
                severity="medium",
                category="workflow_permissions",
                path=rel_path,
                line=parsed.top_permissions_line,
                subject="workflow",
                detail="Top-level permissions block declares no scopes (use '{}' for none).",
            )
        )

    external_uses_count = 0
    local_uses_count = 0
    pinned_uses_count = 0
    checkout_steps_count = 0
    checkout_hardened_count = 0
    step_jobs_count = 0
    reusable_jobs_count = 0
    harden_runner_jobs_count = 0
    job_summaries: list[dict[str, Any]] = []

    for job in parsed.jobs:
        if job.has_permissions:
            if job.permissions_mode == "write-all":
                findings.append(
                    AuditFinding(
                        code="permissions_write_all",
                        severity="high",
                        category="workflow_permissions",
                        path=rel_path,
                        line=job.permissions_line,
                        subject=f"job:{job.name}",
                        detail=f"Job '{job.name}' declares overly broad 'permissions: write-all'.",
                    )
                )
            elif job.permissions_mode == "mapping" and not job.permissions_scopes:
                findings.append(
                    AuditFinding(
                        code="empty_permissions_mapping",
                        severity="medium",
                        category="workflow_permissions",
                        path=rel_path,
                        line=job.permissions_line,
                        subject=f"job:{job.name}",
                        detail=f"Job '{job.name}' declares a permissions block with no scopes.",
                    )
                )
        elif not parsed.top_permissions_present:
            findings.append(
                AuditFinding(
                    code="missing_job_permissions",
                    severity="medium",
                    category="workflow_permissions",
                    path=rel_path,
                    line=job.line,
                    subject=f"job:{job.name}",
                    detail=(
                        f"Job '{job.name}' has no explicit job-level or top-level permissions."
                    ),
                )
            )

        is_reusable = job.reusable_uses_value is not None and not job.steps
        has_harden_runner = False
        job_checkouts = 0
        job_checkouts_hardened = 0

        if job.reusable_uses_value is not None and job.reusable_uses_line is not None:
            is_ext, is_pinned = _check_uses_reference(
                rel_path=rel_path,
                job_name=job.name,
                line_no=job.reusable_uses_line,
                uses_value=job.reusable_uses_value,
                findings=findings,
            )
            if is_ext:
                external_uses_count += 1
                if is_pinned:
                    pinned_uses_count += 1
            else:
                local_uses_count += 1

        for flow_line, flow_detail in job.unsupported_flow_entries:
            findings.append(
                AuditFinding(
                    code="unsupported_flow_syntax",
                    severity="high",
                    category="workflow_pinning",
                    path=rel_path,
                    line=flow_line,
                    subject=f"job:{job.name}",
                    detail=flow_detail,
                )
            )

        for step in job.steps:
            if step.unsupported_flow_line is not None and step.unsupported_flow_detail is not None:
                findings.append(
                    AuditFinding(
                        code="unsupported_flow_syntax",
                        severity="high",
                        category="workflow_pinning",
                        path=rel_path,
                        line=step.unsupported_flow_line,
                        subject=f"job:{job.name}",
                        detail=step.unsupported_flow_detail,
                    )
                )
            if step.uses_value is None or step.uses_line is None:
                continue
            is_ext, is_pinned = _check_uses_reference(
                rel_path=rel_path,
                job_name=job.name,
                line_no=step.uses_line,
                uses_value=step.uses_value,
                findings=findings,
            )
            if is_ext:
                external_uses_count += 1
                if is_pinned:
                    pinned_uses_count += 1
            else:
                local_uses_count += 1

            action_repo = step.uses_value.partition("@")[0].lower()
            if action_repo == "step-security/harden-runner":
                has_harden_runner = True
            elif action_repo == "actions/checkout":
                checkout_steps_count += 1
                job_checkouts += 1
                persist_val = step.with_inputs.get("persist-credentials")
                if persist_val is not None and persist_val.lower() == "false":
                    checkout_hardened_count += 1
                    job_checkouts_hardened += 1
                else:
                    detail = (
                        "actions/checkout step omits 'persist-credentials: false' "
                        "(defaults to true)."
                        if persist_val is None
                        else (
                            f"actions/checkout step sets 'persist-credentials: {persist_val}' "
                            "instead of 'false'."
                        )
                    )
                    findings.append(
                        AuditFinding(
                            code="checkout_persist_credentials_not_false",
                            severity="medium",
                            category="workflow_hardening",
                            path=rel_path,
                            line=step.uses_line,
                            subject=f"job:{job.name}",
                            detail=detail,
                        )
                    )

        if is_reusable:
            reusable_jobs_count += 1
            harden_status = "reusable_workflow"
        else:
            step_jobs_count += 1
            if has_harden_runner:
                harden_runner_jobs_count += 1
                harden_status = "present"
            else:
                harden_status = "missing"
                findings.append(
                    AuditFinding(
                        code="missing_harden_runner",
                        severity="medium",
                        category="workflow_hardening",
                        path=rel_path,
                        line=job.line,
                        subject=f"job:{job.name}",
                        detail=f"Job '{job.name}' does not invoke 'step-security/harden-runner'.",
                    )
                )

        job_summaries.append(
            {
                "name": job.name,
                "line": job.line,
                "kind": "reusable_workflow" if is_reusable else "steps",
                "permissions_mode": job.permissions_mode,
                "permissions_scopes": dict(sorted(job.permissions_scopes.items())),
                "harden_runner": harden_status,
                "checkout_steps": job_checkouts,
                "checkout_persist_credentials_false": job_checkouts_hardened,
            }
        )

    summary = {
        "path": rel_path,
        "sha256": _sha256_bytes(raw_bytes),
        "size_bytes": len(raw_bytes),
        "top_level_permissions": {
            "declared": parsed.top_permissions_present,
            "mode": parsed.top_permissions_mode,
            "scopes": dict(sorted(parsed.top_permissions_scopes.items())),
        },
        "job_count": len(parsed.jobs),
        "step_job_count": step_jobs_count,
        "reusable_job_count": reusable_jobs_count,
        "harden_runner_jobs": harden_runner_jobs_count,
        "external_action_refs": external_uses_count,
        "pinned_external_action_refs": pinned_uses_count,
        "local_action_refs": local_uses_count,
        "checkout_steps": checkout_steps_count,
        "checkout_persist_credentials_false": checkout_hardened_count,
        "finding_count": len(findings),
        "jobs": job_summaries,
    }
    return summary, findings


def _is_valid_pinned_version(ecosystem: str, version: str) -> bool:
    """Validate a concrete resolved package version using ecosystem-specific syntax."""
    if not version or len(version) > MAX_VERSION_LENGTH:
        return False
    if ecosystem == "rust-cargo":
        return CARGO_SEMVER_RE.fullmatch(version) is not None
    if ecosystem == "python-uv":
        return PEP440_VERSION_RE.fullmatch(version) is not None
    return False


def _package_has_hash(ecosystem: str, pkg: dict[str, object]) -> bool:
    if ecosystem == "rust-cargo":
        checksum = pkg.get("checksum")
        return isinstance(checksum, str) and bool(checksum.strip())
    sdist = pkg.get("sdist")
    if isinstance(sdist, dict):
        sdist_map = cast(dict[str, object], sdist)
        sdist_hash = sdist_map.get("hash")
        if isinstance(sdist_hash, str) and bool(sdist_hash.strip()):
            return True
    wheels = pkg.get("wheels")
    if isinstance(wheels, list):
        for wheel in cast(list[object], wheels):
            if isinstance(wheel, dict):
                wheel_map = cast(dict[str, object], wheel)
                wheel_hash = wheel_map.get("hash")
                if isinstance(wheel_hash, str) and bool(wheel_hash.strip()):
                    return True
    return False


def _package_is_local(ecosystem: str, pkg: dict[str, object]) -> bool:
    source = pkg.get("source")
    if ecosystem == "rust-cargo":
        return source is None
    if isinstance(source, dict):
        source_map = cast(dict[str, object], source)
        return "virtual" in source_map or "editable" in source_map or "directory" in source_map
    return source is None


def _empty_lockfile_report(
    rel_path: str,
    ecosystem: str,
    *,
    exists: bool,
    non_empty: bool,
    size_bytes: int,
    sha256: str | None,
    fmt_version: int | None = None,
) -> dict[str, Any]:
    return {
        "path": rel_path,
        "ecosystem": ecosystem,
        "exists": exists,
        "non_empty": non_empty,
        "valid_lockfile": False,
        "size_bytes": size_bytes,
        "sha256": sha256,
        "lockfile_format_version": fmt_version,
        "package_count": 0,
        "external_package_count": 0,
        "local_package_count": 0,
        "hashed_external_package_count": 0,
        "invalid_packages": [],
    }


def audit_lockfile(
    repo_root: Path, rel_path: str, ecosystem: str
) -> tuple[dict[str, Any], list[AuditFinding]]:
    """Verify a lockfile exists, is non-empty, parses valid pinned versions, and hash it."""
    findings: list[AuditFinding] = []
    target = repo_root / rel_path
    resolved_root = repo_root.resolve()
    resolved_target = target.resolve()

    if (
        not resolved_target.is_relative_to(resolved_root)
        or target.is_symlink()
        or not target.is_file()
    ):
        findings.append(
            AuditFinding(
                code="lockfile_missing",
                severity="high",
                category="lockfile_sbom_readiness",
                path=rel_path,
                line=None,
                subject=ecosystem,
                detail=f"Required lockfile '{rel_path}' is missing or not a regular repo file.",
            )
        )
        return (
            _empty_lockfile_report(
                rel_path, ecosystem, exists=False, non_empty=False, size_bytes=0, sha256=None
            ),
            findings,
        )

    raw_bytes = target.read_bytes()
    digest = _sha256_bytes(raw_bytes)
    size_bytes = len(raw_bytes)
    if size_bytes == 0:
        findings.append(
            AuditFinding(
                code="lockfile_empty",
                severity="high",
                category="lockfile_sbom_readiness",
                path=rel_path,
                line=None,
                subject=ecosystem,
                detail=f"Lockfile '{rel_path}' is empty (0 bytes).",
            )
        )
        return (
            _empty_lockfile_report(
                rel_path, ecosystem, exists=True, non_empty=False, size_bytes=0, sha256=digest
            ),
            findings,
        )

    try:
        parsed: dict[str, Any] = tomllib.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        findings.append(
            AuditFinding(
                code="lockfile_parse_error",
                severity="high",
                category="lockfile_sbom_readiness",
                path=rel_path,
                line=None,
                subject=ecosystem,
                detail=f"Failed to parse TOML lockfile '{rel_path}': {exc}",
            )
        )
        return (
            _empty_lockfile_report(
                rel_path,
                ecosystem,
                exists=True,
                non_empty=True,
                size_bytes=size_bytes,
                sha256=digest,
            ),
            findings,
        )

    fmt_version: object = parsed.get("version")
    packages_raw: object = parsed.get("package")
    valid_fmt_ver = isinstance(fmt_version, int) and not isinstance(fmt_version, bool)
    package_items: list[object] | None = (
        cast(list[object], packages_raw) if isinstance(packages_raw, list) else None
    )
    if not valid_fmt_ver or package_items is None or len(package_items) == 0:
        findings.append(
            AuditFinding(
                code="lockfile_invalid_schema",
                severity="high",
                category="lockfile_sbom_readiness",
                path=rel_path,
                line=None,
                subject=ecosystem,
                detail=(
                    f"Lockfile '{rel_path}' lacks integer format version or non-empty "
                    "[[package]] entries."
                ),
            )
        )
        recorded_ver = cast(int, fmt_version) if valid_fmt_ver else None
        return (
            _empty_lockfile_report(
                rel_path,
                ecosystem,
                exists=True,
                non_empty=True,
                size_bytes=size_bytes,
                sha256=digest,
                fmt_version=recorded_ver,
            ),
            findings,
        )

    invalid_packages: list[str] = []
    external_count = 0
    local_count = 0
    hashed_external_count = 0

    for idx, entry in enumerate(package_items):
        if not isinstance(entry, dict):
            invalid_packages.append(f"index:{idx}")
            continue
        pkg = cast(dict[str, object], entry)
        name = pkg.get("name")
        version = pkg.get("version")
        if (
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(version, str)
            or not _is_valid_pinned_version(ecosystem, version)
        ):
            label = name if isinstance(name, str) and name.strip() else f"index:{idx}"
            invalid_packages.append(label)
            continue
        if _package_is_local(ecosystem, pkg):
            local_count += 1
        else:
            external_count += 1
            if _package_has_hash(ecosystem, pkg):
                hashed_external_count += 1

    if invalid_packages:
        findings.append(
            AuditFinding(
                code="lockfile_unpinned_package",
                severity="high",
                category="lockfile_sbom_readiness",
                path=rel_path,
                line=None,
                subject=ecosystem,
                detail=(
                    f"Lockfile '{rel_path}' has {len(invalid_packages)} package entries "
                    f"without valid pinned versions: {', '.join(invalid_packages[:5])}."
                ),
            )
        )

    return (
        {
            "path": rel_path,
            "ecosystem": ecosystem,
            "exists": True,
            "non_empty": True,
            "valid_lockfile": len(findings) == 0,
            "size_bytes": size_bytes,
            "sha256": digest,
            "lockfile_format_version": cast(int, fmt_version),
            "package_count": len(package_items),
            "external_package_count": external_count,
            "local_package_count": local_count,
            "hashed_external_package_count": hashed_external_count,
            "invalid_packages": invalid_packages,
        },
        findings,
    )


def audit_repository(
    repo_root: Path,
    *,
    source_revision: str = "unspecified",
    audit_date: str = DEFAULT_AUDIT_DATE,
    lockfiles: tuple[tuple[str, str], ...] = DEFAULT_LOCKFILES,
) -> dict[str, Any]:
    """Run read-only offline GitHub Actions and lockfile supply-chain audit."""
    root = repo_root.resolve()
    workflows_dir = root / ".github" / "workflows"
    all_findings: list[AuditFinding] = []
    workflow_reports: list[dict[str, Any]] = []

    if workflows_dir.is_dir():
        workflow_paths = sorted(
            p for p in workflows_dir.glob("*.yml") if p.is_file() and not p.is_symlink()
        )
    else:
        workflow_paths = []
        all_findings.append(
            AuditFinding(
                code="workflows_directory_missing",
                severity="high",
                category="workflow_pinning",
                path=".github/workflows",
                line=None,
                subject="repository",
                detail="Workflows directory '.github/workflows' does not exist.",
            )
        )

    for wf_path in workflow_paths:
        wf_summary, wf_findings = audit_workflow_file(root, wf_path)
        workflow_reports.append(wf_summary)
        all_findings.extend(wf_findings)

    lockfile_reports: list[dict[str, Any]] = []
    for rel_path, ecosystem in lockfiles:
        lf_summary, lf_findings = audit_lockfile(root, rel_path, ecosystem)
        lockfile_reports.append(lf_summary)
        all_findings.extend(lf_findings)

    finding_counts_by_code: dict[str, int] = {}
    for finding in all_findings:
        finding_counts_by_code[finding.code] = finding_counts_by_code.get(finding.code, 0) + 1

    total_jobs = sum(int(w["job_count"]) for w in workflow_reports)
    total_step_jobs = sum(int(w["step_job_count"]) for w in workflow_reports)
    total_reusable_jobs = sum(int(w["reusable_job_count"]) for w in workflow_reports)
    total_harden_jobs = sum(int(w["harden_runner_jobs"]) for w in workflow_reports)
    total_ext_uses = sum(int(w["external_action_refs"]) for w in workflow_reports)
    total_pinned_uses = sum(int(w["pinned_external_action_refs"]) for w in workflow_reports)
    total_local_uses = sum(int(w["local_action_refs"]) for w in workflow_reports)
    total_checkouts = sum(int(w["checkout_steps"]) for w in workflow_reports)
    total_hardened_checkouts = sum(
        int(w["checkout_persist_credentials_false"]) for w in workflow_reports
    )
    valid_lockfiles = sum(1 for lf in lockfile_reports if lf["valid_lockfile"])
    total_locked_packages = sum(int(lf["package_count"]) for lf in lockfile_reports)

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "audit_date": audit_date,
        "source_revision": source_revision,
        "offline_only": True,
        "promotes_a02": False,
        "admits_real_cohorts": False,
        "audit_status": "clean" if not all_findings else "findings_recorded",
        "summary": {
            "workflows_scanned": len(workflow_reports),
            "jobs_total": total_jobs,
            "step_jobs": total_step_jobs,
            "reusable_workflow_jobs": total_reusable_jobs,
            "harden_runner_jobs": total_harden_jobs,
            "external_action_refs": total_ext_uses,
            "pinned_external_action_refs": total_pinned_uses,
            "unpinned_external_action_refs": total_ext_uses - total_pinned_uses,
            "local_action_refs": total_local_uses,
            "checkout_steps": total_checkouts,
            "checkout_persist_credentials_false": total_hardened_checkouts,
            "lockfiles_checked": len(lockfile_reports),
            "lockfiles_valid": valid_lockfiles,
            "locked_packages_total": total_locked_packages,
            "total_findings": len(all_findings),
            "findings_by_code": dict(sorted(finding_counts_by_code.items())),
        },
        "findings": [f.to_dict() for f in all_findings],
        "workflows": workflow_reports,
        "lockfiles": lockfile_reports,
        "limitations": [
            "Read-only offline static audit; does not query GitHub API, OSV, or Scorecard.",
            "Does not promote A02.security_supply_chain or alter conductor/dependencies.json.",
            "Does not admit real cohorts or modify workflow or lockfile contents.",
        ],
    }


def build_review_record(
    receipt: dict[str, Any], receipt_sha256: str, receipt_rel_path: str
) -> dict[str, Any]:
    """Build deterministic offline review record bound to receipt and audited lockfiles."""
    summary = cast(dict[str, Any], receipt["summary"])
    findings = cast(list[dict[str, Any]], receipt["findings"])
    lockfiles = cast(list[dict[str, Any]], receipt["lockfiles"])
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "review_date": receipt["audit_date"],
        "source_revision": receipt["source_revision"],
        "review_kind": "Deterministic offline automated self-audit; no human approval inferred.",
        "independent_human_review": False,
        "promotes_a02": False,
        "admits_real_cohorts": False,
        "receipt_binding": {
            "path": receipt_rel_path,
            "sha256": receipt_sha256,
        },
        "lockfile_bindings": [
            {
                "path": lf["path"],
                "ecosystem": lf["ecosystem"],
                "valid_lockfile": lf["valid_lockfile"],
                "package_count": lf["package_count"],
                "sha256": lf["sha256"],
            }
            for lf in lockfiles
        ],
        "disposition": (
            "clean_offline_audit"
            if summary["total_findings"] == 0
            else "real_gaps_recorded_without_relabeling"
        ),
        "finding_count": summary["total_findings"],
        "findings_by_code": summary["findings_by_code"],
        "recorded_findings": [
            {
                "code": item["code"],
                "path": item["path"],
                "line": item["line"],
                "subject": item["subject"],
                "detail": item["detail"],
            }
            for item in findings
        ],
        "limits": [
            "Offline static check only; provider branch protection and live CI remain separate.",
            "Recorded workflow gaps are preserved verbatim without workflow edits in this WP.",
        ],
    }


def render_readme(receipt: dict[str, Any]) -> str:
    """Render MD013-compliant (<=80 chars per line) Markdown summary of the audit."""
    summary = cast(dict[str, Any], receipt["summary"])
    findings = cast(list[dict[str, Any]], receipt["findings"])
    lockfiles = cast(list[dict[str, Any]], receipt["lockfiles"])
    src_rev = str(receipt["source_revision"])
    short_rev = src_rev[:12] if len(src_rev) >= 12 else src_rev

    lines: list[str] = [
        "# A02 Supply-Chain Offline Audit Qualification",
        "",
        f"Work package: `{WORK_PACKAGE_ID}` (`{MILESTONE_ID}`).",
        f"Source revision: `{src_rev}` (`{short_rev}`).",
        f"Audit date: `{receipt['audit_date']}`.",
        "Promotion state: `promotes_a02: false`, `admits_real_cohorts: false`.",
        "",
        "## Artifacts",
        "",
        "- [receipt.json](receipt.json): full workflow and lockfile audit.",
        "- [review.json](review.json): SHA-256 bound deterministic review.",
        "",
        "## Audit Summary",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Workflows scanned | {summary['workflows_scanned']} |",
        f"| Jobs total (step / reusable) | {summary['jobs_total']} "
        f"({summary['step_jobs']} / {summary['reusable_workflow_jobs']}) |",
        f"| Step jobs with harden-runner | {summary['harden_runner_jobs']} / "
        f"{summary['step_jobs']} |",
        f"| External uses pinned (40-hex SHA) | "
        f"{summary['pinned_external_action_refs']} / {summary['external_action_refs']} |",
        f"| Local ./ and $/ uses references | {summary['local_action_refs']} |",
        f"| Checkouts with persist-credentials false | "
        f"{summary['checkout_persist_credentials_false']} / {summary['checkout_steps']} |",
        f"| Valid lockfiles | {summary['lockfiles_valid']} / {summary['lockfiles_checked']} |",
        f"| Total locked packages | {summary['locked_packages_total']} |",
        f"| Recorded findings | {summary['total_findings']} |",
        "",
        "## Recorded Findings",
        "",
    ]

    if not findings:
        lines.append("No workflow or lockfile supply-chain findings recorded.")
    else:
        lines.append("Real gaps observed on `main` are preserved verbatim without relabeling:")
        lines.append("")
        for item in findings:
            loc = f"{item['path']}:{item['line']}" if item["line"] is not None else item["path"]
            lines.append(f"- `{item['code']}` (`{item['subject']}`)")
            lines.append(f"  `{loc}`")

    lines.extend(
        [
            "",
            "## Lockfile SBOM Readiness",
            "",
            "| Lockfile | Ecosystem | Packages | Valid |",
            "| --- | --- | ---: | --- |",
        ]
    )
    for lf in lockfiles:
        valid_str = "yes" if lf["valid_lockfile"] else "no"
        lines.append(
            f"| `{lf['path']}` | `{lf['ecosystem']}` | {lf['package_count']} | {valid_str} |"
        )

    lines.extend(["", "Lockfile SHA-256 digests:", ""])
    for lf in lockfiles:
        sha = lf["sha256"] if lf["sha256"] is not None else "missing"
        lines.append(f"- `{lf['path']}`:")
        lines.append(f"  `{sha}`")

    lines.extend(
        [
            "",
            "## Reproduction",
            "",
            "```sh",
            "python3 scripts/a02_supply_chain_audit.py \\",
            "  --repo-root . \\",
            f"  --source-revision {src_rev} \\",
            "  --output research/qualification/a02-supply-chain-audit-2026-12-15",
            "```",
            "",
            "## Scope and Non-Goals",
            "",
            "- Read-only offline audit; modifies no workflow or lockfile.",
            "- Does not promote `A02.security_supply_chain` in `dependencies.json`.",
            "- Does not admit real cohorts or claim hosted provider acceptance.",
        ]
    )
    return "\n".join(lines) + "\n"


def write_audit_output(receipt: dict[str, Any], output: Path, repo_root: Path) -> None:
    """Write either a single JSON receipt file or a full qualification directory bundle."""
    receipt_json = json.dumps(receipt, indent=2) + "\n"
    if output.suffix == ".json":
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(receipt_json, encoding="utf-8")
        return

    output.mkdir(parents=True, exist_ok=True)
    receipt_path = output / "receipt.json"
    receipt_path.write_text(receipt_json, encoding="utf-8")
    receipt_sha = _sha256_bytes(receipt_json.encode("utf-8"))
    resolved_root = repo_root.resolve()
    resolved_receipt = receipt_path.resolve()
    if resolved_receipt.is_relative_to(resolved_root):
        receipt_rel = resolved_receipt.relative_to(resolved_root).as_posix()
    else:
        receipt_rel = receipt_path.name
    review = build_review_record(receipt, receipt_sha, receipt_rel)
    (output / "review.json").write_text(json.dumps(review, indent=2) + "\n", encoding="utf-8")
    (output / "README.md").write_text(render_readme(receipt), encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory to audit.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional .json file path or output directory for qualification bundle.",
    )
    parser.add_argument(
        "--source-revision",
        default="unspecified",
        help="Optional Git commit SHA bound into receipt metadata.",
    )
    parser.add_argument(
        "--audit-date",
        default=DEFAULT_AUDIT_DATE,
        help="Deterministic ISO audit date recorded in artifacts.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    receipt = audit_repository(
        args.repo_root,
        source_revision=args.source_revision,
        audit_date=args.audit_date,
    )
    if args.output is not None:
        write_audit_output(receipt, args.output, args.repo_root)
    else:
        print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
