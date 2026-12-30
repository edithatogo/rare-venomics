#!/usr/bin/env python3
"""Offline A07 operational-budget and Actions run-snapshot telemetry auditor."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean, median
from typing import Any, cast

from a07_workflow_health_monitor import COMPLETED_OUTCOMES, observed_outcome

SCHEMA_VERSION = 1
WORK_PACKAGE_ID = "WP-A07-OPS-TELEMETRY-01"
MILESTONE_ID = "A07.operational_maturity"
DEFAULT_MAX_TIMEOUT_MINUTES = 120
DEFAULT_MAX_RETENTION_DAYS = 90
UPLOAD_ARTIFACT_ACTION = "actions/upload-artifact"

COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
CRON_TOKEN_RE = re.compile(r"^(?:\*|\d{1,2}(?:-\d{1,2})?)(?:/\d{1,2})?$")
JOB_KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):\s*(?:#.*)?$")
KEY_VALUE_RE = re.compile(r"^([A-Za-z0-9_-]+):\s*(.*)$")
BLOCK_SCALAR_RE = re.compile(r"^[|>][+-]?\d*$")
QUOTED_JSON_ARRAY_RE = re.compile(r"\[[^\[\]]{1,256}\]")

HONESTY_LIMITATIONS: tuple[str, ...] = (
    "Offline audit only; no live GitHub API queries, workflow dispatch, or mutations.",
    "Wall-clock timestamp bounds are completion upper bounds, not queue CPU or billing.",
    "Failure-to-next-success intervals are recovery proxies, not incident-confirmed MTTR.",
    "Static YAML budget auditing cannot observe repository secrets, runner health, or SLAs.",
    "Does not promote A07.operational_maturity or admit any real scientific cohort.",
)


def _strip_yaml_comment(raw: str) -> str:
    """Strip an unquoted YAML trailing comment in a single linear pass."""
    in_single = False
    in_double = False
    prev = ""
    for idx, ch in enumerate(raw):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single and prev != "\\":
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double and (idx == 0 or prev.isspace()):
            return raw[:idx].strip()
        prev = ch
    return raw.strip()


def _unquote_yaml_scalar(raw: str) -> str:
    """Strip comments and matching single or double outer quotes from a YAML scalar."""
    cleaned = _strip_yaml_comment(raw)
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        return cleaned[1:-1]
    return cleaned


def _parse_iso_utc(value: Any, field_name: str) -> datetime:
    """Parse a timezone-aware ISO-8601 timestamp into UTC."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid timestamp for {field_name}: expected non-empty string")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"Malformed ISO-8601 timestamp for {field_name}: {value!r}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"Timezone-naive timestamp rejected for {field_name}: {value!r}")
    return parsed.astimezone(UTC)


def expand_cron_field(
    field: str,
    minimum: int,
    maximum: int,
    *,
    normalize_dow: bool = False,
) -> frozenset[int]:
    """Expand one standard 5-field cron component into its integer value set."""
    if not field:
        raise ValueError("Empty cron field")
    values: set[int] = set()
    for token in field.split(","):
        if not CRON_TOKEN_RE.fullmatch(token):
            raise ValueError(f"Invalid cron token: {token!r}")
        if "/" in token:
            base, step_str = token.split("/", 1)
            step = int(step_str)
            if step <= 0:
                raise ValueError(f"Cron step must be positive: {token!r}")
        else:
            base = token
            step = 1
        if base == "*":
            start, end = minimum, maximum
        elif "-" in base:
            start_str, end_str = base.split("-", 1)
            start, end = int(start_str), int(end_str)
        else:
            start = int(base)
            end = maximum if "/" in token else start
        if start < minimum or end > maximum or start > end:
            raise ValueError(f"Cron range out of bounds [{minimum}, {maximum}]: {token!r}")
        for num in range(start, end + 1, step):
            values.add(0 if normalize_dow and num == 7 else num)
    return frozenset(values)


def parse_cron_expression(expression: str) -> dict[str, Any]:
    """Parse a 5-field UTC cron expression and expand its UTC (hour, minute) slots."""
    parts = expression.strip().split()
    if len(parts) != 5:
        raise ValueError(f"Expected 5-field cron expression, got {len(parts)} fields")
    minutes = expand_cron_field(parts[0], 0, 59)
    hours = expand_cron_field(parts[1], 0, 23)
    days_of_month = expand_cron_field(parts[2], 1, 31)
    months = expand_cron_field(parts[3], 1, 12)
    days_of_week = expand_cron_field(parts[4], 0, 7, normalize_dow=True)
    utc_slots = [(hour, minute) for hour in sorted(hours) for minute in sorted(minutes)]
    return {
        "expression": " ".join(parts),
        "minutes": sorted(minutes),
        "hours": sorted(hours),
        "days_of_month": sorted(days_of_month),
        "months": sorted(months),
        "days_of_week": sorted(days_of_week),
        "utc_slots": utc_slots,
    }


def _extract_runner_labels(raw_value: str, list_items: list[str]) -> tuple[list[str], bool]:
    """Extract normalized runner labels and dynamic-expression indicator from runs-on."""
    if list_items:
        labels = [_unquote_yaml_scalar(item) for item in list_items]
        return [label for label in labels if label], False
    cleaned = _strip_yaml_comment(raw_value)
    if not cleaned:
        return [], False
    if "${{" in cleaned:
        extracted: list[str] = []
        for candidate in QUOTED_JSON_ARRAY_RE.findall(cleaned):
            try:
                parsed = cast(list[object], json.loads(candidate))
            except json.JSONDecodeError:
                continue
            for entry in parsed:
                if isinstance(entry, str) and entry.strip() and entry not in extracted:
                    extracted.append(entry)
        result = extracted if extracted else [cleaned]
        return result, True
    if cleaned.startswith("[") and cleaned.endswith("]"):
        inner = cleaned[1:-1].strip()
        if not inner:
            return [], False
        items = [_unquote_yaml_scalar(part) for part in inner.split(",")]
        return [item for item in items if item], False
    scalar = _unquote_yaml_scalar(cleaned)
    result = [scalar] if scalar else []
    return result, False


def _classify_runner_labels(
    labels: list[str],
    dynamic_expression: bool,
    *,
    reusable_workflow: bool = False,
) -> str:
    """Classify a job's runner labels into a canonical operational category."""
    if not labels:
        return "reusable_workflow_call" if reusable_workflow else "unspecified"
    lowered = [label.lower() for label in labels]
    if "self-hosted" in lowered:
        return "self_hosted"
    if "ubuntu-latest" in lowered:
        return "ubuntu_latest"
    if any(label.startswith("ubuntu-") for label in lowered):
        return "ubuntu_pinned"
    if dynamic_expression:
        return "dynamic_expression"
    return "other_hosted"


def _parse_positive_int(raw: str) -> int | None:
    """Parse a positive base-10 integer scalar, rejecting booleans and expressions."""
    scalar = _unquote_yaml_scalar(raw)
    if not scalar or not scalar.isdigit():
        return None
    value = int(scalar)
    return value if value > 0 else None


def _is_yaml_sequence_entry(stripped: str) -> bool:
    """Return True when a stripped YAML line begins a block sequence entry."""
    return stripped == "-" or stripped.startswith("- ")


def _is_upload_artifact_uses(raw: str) -> bool:
    """Return True if a step uses actions/upload-artifact."""
    target = _unquote_yaml_scalar(raw)
    return target == UPLOAD_ARTIFACT_ACTION or target.startswith(f"{UPLOAD_ARTIFACT_ACTION}@")


def _new_job_record(job_id: str, line_no: int) -> dict[str, Any]:
    return {
        "job_id": job_id,
        "line": line_no,
        "runs_on_raw": "",
        "runs_on_list": [],
        "timeout_minutes_raw": None,
        "has_concurrency": False,
        "reusable_uses": None,
        "artifact_uploads": [],
    }


def _scan_workflow_yaml(text: str) -> dict[str, Any]:
    """Scan a GitHub Actions workflow YAML file with block-scalar skipping."""
    workflow_name: str | None = None
    has_workflow_concurrency = False
    concurrency_group: str | None = None
    cancel_in_progress: bool | None = None
    cron_entries: list[dict[str, Any]] = []
    jobs: list[dict[str, Any]] = []

    top_section: str | None = None
    in_schedule = False
    schedule_indent = -1
    block_scalar_indent: int | None = None

    current_job: dict[str, Any] | None = None
    job_indent = -1
    in_runs_on_list = False
    runs_on_indent = -1
    in_steps = False
    steps_indent = -1
    current_upload: dict[str, Any] | None = None
    upload_step_indent = -1
    in_upload_with = False
    upload_with_indent = -1

    for line_no, raw_line in enumerate(text.splitlines(), 1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))

        if block_scalar_indent is not None:
            if indent > block_scalar_indent:
                continue
            block_scalar_indent = None

        if indent == 0:
            in_schedule = False
            current_job = None
            in_runs_on_list = False
            in_steps = False
            current_upload = None
            in_upload_with = False
            match = KEY_VALUE_RE.match(stripped)
            if match is None:
                top_section = None
                continue
            key, val = match.group(1), match.group(2)
            top_section = key
            if key == "name":
                workflow_name = _unquote_yaml_scalar(val)
            elif key == "concurrency":
                has_workflow_concurrency = True
                inline_group = _unquote_yaml_scalar(val)
                if inline_group:
                    concurrency_group = inline_group
            continue

        if top_section == "concurrency":
            match = KEY_VALUE_RE.match(stripped)
            if match is not None:
                c_key, c_val = match.group(1), match.group(2)
                if c_key == "group":
                    concurrency_group = _unquote_yaml_scalar(c_val)
                elif c_key == "cancel-in-progress":
                    lowered = _unquote_yaml_scalar(c_val).lower()
                    if lowered == "true":
                        cancel_in_progress = True
                    elif lowered == "false":
                        cancel_in_progress = False
            continue

        if top_section == "on":
            if in_schedule and (
                indent < schedule_indent
                or (indent == schedule_indent and not _is_yaml_sequence_entry(stripped))
            ):
                in_schedule = False
            if stripped.startswith("schedule:"):
                in_schedule = True
                schedule_indent = indent
                continue
            if in_schedule:
                item_text = stripped[1:].lstrip() if stripped.startswith("-") else stripped
                if item_text.startswith("cron:"):
                    expr = _unquote_yaml_scalar(item_text[5:])
                    cron_entries.append({"line": line_no, "expression": expr})
            continue

        if top_section != "jobs":
            continue

        if current_job is None or indent <= job_indent:
            job_match = JOB_KEY_RE.match(stripped)
            if job_match is not None and (current_job is None or indent == job_indent):
                job_indent = indent
                current_job = _new_job_record(job_match.group(1), line_no)
                jobs.append(current_job)
                in_runs_on_list = False
                in_steps = False
                current_upload = None
                in_upload_with = False
            continue

        if in_runs_on_list:
            if indent >= runs_on_indent and _is_yaml_sequence_entry(stripped):
                cast(list[str], current_job["runs_on_list"]).append(stripped[1:].strip())
                continue
            in_runs_on_list = False

        if in_steps and (
            indent < steps_indent
            or (indent == steps_indent and not _is_yaml_sequence_entry(stripped))
        ):
            in_steps = False
            current_upload = None
            in_upload_with = False

        if not in_steps:
            kv_match = KEY_VALUE_RE.match(stripped)
            if kv_match is None:
                continue
            j_key, j_val = kv_match.group(1), kv_match.group(2)
            cleaned_val = _strip_yaml_comment(j_val)
            if BLOCK_SCALAR_RE.fullmatch(cleaned_val):
                block_scalar_indent = indent
                continue
            if j_key == "runs-on":
                if cleaned_val:
                    current_job["runs_on_raw"] = j_val
                else:
                    in_runs_on_list = True
                    runs_on_indent = indent
            elif j_key == "timeout-minutes":
                current_job["timeout_minutes_raw"] = j_val
            elif j_key == "concurrency":
                current_job["has_concurrency"] = True
            elif j_key == "uses":
                current_job["reusable_uses"] = _unquote_yaml_scalar(j_val)
            elif j_key == "steps":
                in_steps = True
                steps_indent = indent
            continue

        is_step_start = _is_yaml_sequence_entry(stripped) and (
            current_upload is None or indent <= upload_step_indent
        )
        if is_step_start:
            current_upload = None
            in_upload_with = False
            step_body = stripped[1:].lstrip()
            kv_step = KEY_VALUE_RE.match(step_body)
            if kv_step is not None:
                s_key, s_val = kv_step.group(1), kv_step.group(2)
                if BLOCK_SCALAR_RE.fullmatch(_strip_yaml_comment(s_val)):
                    block_scalar_indent = indent
                elif s_key == "uses" and _is_upload_artifact_uses(s_val):
                    current_upload = {
                        "line": line_no,
                        "uses": _unquote_yaml_scalar(s_val),
                        "retention_days_raw": None,
                    }
                    upload_step_indent = indent
                    cast(list[dict[str, Any]], current_job["artifact_uploads"]).append(
                        current_upload
                    )
            continue

        kv_inner = KEY_VALUE_RE.match(stripped)
        if kv_inner is None:
            continue
        i_key, i_val = kv_inner.group(1), kv_inner.group(2)
        if BLOCK_SCALAR_RE.fullmatch(_strip_yaml_comment(i_val)):
            block_scalar_indent = indent
            continue

        if i_key == "uses" and _is_upload_artifact_uses(i_val):
            current_upload = {
                "line": line_no,
                "uses": _unquote_yaml_scalar(i_val),
                "retention_days_raw": None,
            }
            upload_step_indent = indent - 2
            in_upload_with = False
            cast(list[dict[str, Any]], current_job["artifact_uploads"]).append(current_upload)
            continue

        if current_upload is not None:
            if in_upload_with and indent <= upload_with_indent:
                in_upload_with = False
            if i_key == "with":
                in_upload_with = True
                upload_with_indent = indent
            elif in_upload_with and i_key == "retention-days":
                current_upload["retention_days_raw"] = i_val

    return {
        "workflow_name": workflow_name,
        "has_workflow_concurrency": has_workflow_concurrency,
        "concurrency_group": concurrency_group,
        "cancel_in_progress": cancel_in_progress,
        "cron_entries": cron_entries,
        "jobs": jobs,
    }


def audit_workflow_file(
    path: Path,
    rel_path: str,
    *,
    max_timeout_minutes: int = DEFAULT_MAX_TIMEOUT_MINUTES,
    max_retention_days: int = DEFAULT_MAX_RETENTION_DAYS,
) -> dict[str, Any]:
    """Audit one GitHub Actions workflow file for operational-budget controls."""
    raw_bytes = path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    scanned = _scan_workflow_yaml(raw_bytes.decode("utf-8"))

    findings: list[dict[str, Any]] = []
    parsed_crons: list[dict[str, Any]] = []
    for entry in cast(list[dict[str, Any]], scanned["cron_entries"]):
        expr = str(entry["expression"])
        line_no = int(entry["line"])
        try:
            parsed = parse_cron_expression(expr)
            parsed_crons.append(
                {
                    "line": line_no,
                    "expression": parsed["expression"],
                    "utc_slot_count": len(parsed["utc_slots"]),
                    "parsed": parsed,
                }
            )
        except ValueError as exc:
            findings.append(
                {
                    "severity": "budget_violation",
                    "code": "malformed_cron_expression",
                    "workflow": rel_path,
                    "line": line_no,
                    "detail": str(exc),
                }
            )

    job_reports: list[dict[str, Any]] = []
    jobs_list = cast(list[dict[str, Any]], scanned["jobs"])
    all_jobs_have_concurrency = bool(jobs_list)
    for job in jobs_list:
        job_id = str(job["job_id"])
        job_line = int(job["line"])
        reusable_uses = cast(str | None, job["reusable_uses"])
        if not bool(job["has_concurrency"]):
            all_jobs_have_concurrency = False

        labels, dynamic_expr = _extract_runner_labels(
            str(job["runs_on_raw"]),
            cast(list[str], job["runs_on_list"]),
        )
        runner_class = _classify_runner_labels(
            labels,
            dynamic_expr,
            reusable_workflow=reusable_uses is not None,
        )
        if not labels and reusable_uses is None:
            findings.append(
                {
                    "severity": "budget_violation",
                    "code": "missing_runs_on",
                    "workflow": rel_path,
                    "job": job_id,
                    "line": job_line,
                    "detail": f"Job {job_id!r} omits runs-on",
                }
            )

        timeout_raw = cast(str | None, job["timeout_minutes_raw"])
        timeout_minutes: int | None = None
        timeout_status = "ok"
        if reusable_uses is not None and timeout_raw is None:
            timeout_status = "reusable_workflow_call"
        elif timeout_raw is None:
            timeout_status = "missing"
            findings.append(
                {
                    "severity": "budget_violation",
                    "code": "missing_timeout_minutes",
                    "workflow": rel_path,
                    "job": job_id,
                    "line": job_line,
                    "detail": f"Job {job_id!r} lacks explicit timeout-minutes",
                }
            )
        else:
            timeout_minutes = _parse_positive_int(timeout_raw)
            if timeout_minutes is None:
                timeout_status = "invalid"
                findings.append(
                    {
                        "severity": "budget_violation",
                        "code": "invalid_timeout_minutes",
                        "workflow": rel_path,
                        "job": job_id,
                        "line": job_line,
                        "detail": f"Job {job_id!r} has non-positive or non-integer timeout-minutes",
                    }
                )
            elif timeout_minutes > max_timeout_minutes:
                timeout_status = "exceeds_budget"
                findings.append(
                    {
                        "severity": "budget_violation",
                        "code": "excessive_timeout_minutes",
                        "workflow": rel_path,
                        "job": job_id,
                        "line": job_line,
                        "detail": (
                            f"Job {job_id!r} timeout-minutes={timeout_minutes} "
                            f"exceeds max_timeout_minutes={max_timeout_minutes}"
                        ),
                    }
                )

        upload_reports: list[dict[str, Any]] = []
        for upload in cast(list[dict[str, Any]], job["artifact_uploads"]):
            up_line = int(upload["line"])
            ret_raw = cast(str | None, upload["retention_days_raw"])
            ret_days: int | None = None
            ret_status = "ok"
            if ret_raw is None:
                ret_status = "missing"
                findings.append(
                    {
                        "severity": "budget_violation",
                        "code": "missing_retention_days",
                        "workflow": rel_path,
                        "job": job_id,
                        "line": up_line,
                        "detail": f"Artifact upload in {job_id!r} omits retention-days",
                    }
                )
            else:
                ret_days = _parse_positive_int(ret_raw)
                if ret_days is None:
                    ret_status = "invalid"
                    findings.append(
                        {
                            "severity": "budget_violation",
                            "code": "invalid_retention_days",
                            "workflow": rel_path,
                            "job": job_id,
                            "line": up_line,
                            "detail": f"Artifact upload in {job_id!r} has invalid retention-days",
                        }
                    )
                elif ret_days > max_retention_days:
                    ret_status = "exceeds_budget"
                    findings.append(
                        {
                            "severity": "budget_violation",
                            "code": "excessive_retention_days",
                            "workflow": rel_path,
                            "job": job_id,
                            "line": up_line,
                            "detail": (
                                f"Artifact upload in {job_id!r} retention-days={ret_days} "
                                f"exceeds max_retention_days={max_retention_days}"
                            ),
                        }
                    )
            upload_reports.append(
                {
                    "line": up_line,
                    "uses": str(upload["uses"]),
                    "retention_days": ret_days,
                    "retention_status": ret_status,
                }
            )

        job_reports.append(
            {
                "job_id": job_id,
                "line": job_line,
                "runner_labels": labels,
                "runner_class": runner_class,
                "dynamic_runner_expression": dynamic_expr,
                "timeout_minutes": timeout_minutes,
                "timeout_status": timeout_status,
                "has_job_concurrency": bool(job["has_concurrency"]),
                "artifact_uploads": upload_reports,
            }
        )

    has_concurrency = bool(scanned["has_workflow_concurrency"]) or all_jobs_have_concurrency
    if not has_concurrency:
        findings.append(
            {
                "severity": "advisory",
                "code": "missing_concurrency_group",
                "workflow": rel_path,
                "detail": "Workflow defines no top-level or complete job-level concurrency group",
            }
        )

    return {
        "path": rel_path,
        "sha256": sha256,
        "workflow_name": scanned["workflow_name"],
        "has_concurrency": has_concurrency,
        "concurrency_group": scanned["concurrency_group"],
        "cancel_in_progress": scanned["cancel_in_progress"],
        "schedules": [
            {
                "line": item["line"],
                "expression": item["expression"],
                "utc_slot_count": item["utc_slot_count"],
            }
            for item in parsed_crons
        ],
        "_parsed_crons": parsed_crons,
        "jobs": job_reports,
        "findings": findings,
    }


def _cron_matches_day(parsed: dict[str, Any], dom: int, dow: int) -> bool:
    """Return True if a parsed 5-field cron expression matches (dom, dow)."""
    doms = cast(list[int], parsed["days_of_month"])
    days_of_week = cast(list[int], parsed["days_of_week"])
    if len(doms) < 31 and len(days_of_week) < 7:
        return dom in doms or dow in days_of_week
    return dom in doms and dow in days_of_week


def _calendars_can_overlap(first: dict[str, Any], second: dict[str, Any]) -> bool:
    """Return True if two parsed 5-field cron calendar filters share a calendar day."""
    if not (set(first["months"]) & set(second["months"])):
        return False
    return any(
        _cron_matches_day(first, dom, dow) and _cron_matches_day(second, dom, dow)
        for dom in range(1, 32)
        for dow in range(7)
    )


def audit_workflows_directory(
    repo_root: Path,
    *,
    max_timeout_minutes: int = DEFAULT_MAX_TIMEOUT_MINUTES,
    max_retention_days: int = DEFAULT_MAX_RETENTION_DAYS,
) -> dict[str, Any]:
    """Audit all workflow YAML files under .github/workflows in repo_root."""
    workflows_dir = repo_root / ".github" / "workflows"
    if not workflows_dir.is_dir():
        raise FileNotFoundError(f"Missing workflows directory: {workflows_dir}")

    workflow_files = sorted(
        path
        for path in workflows_dir.iterdir()
        if path.is_file() and not path.is_symlink() and path.suffix in (".yml", ".yaml")
    )

    workflow_reports: list[dict[str, Any]] = []
    all_findings: list[dict[str, Any]] = []
    slot_claims: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    runner_label_counts: Counter[str] = Counter()
    runner_class_counts: Counter[str] = Counter()
    self_hosted_jobs: list[dict[str, Any]] = []
    ubuntu_latest_jobs: list[dict[str, Any]] = []

    job_count = 0
    jobs_with_timeout = 0
    unbounded_timeout_jobs = 0
    excessive_timeout_jobs = 0
    invalid_timeout_jobs = 0
    artifact_upload_step_count = 0
    artifact_retention_violations = 0
    retention_days_histogram: Counter[str] = Counter()
    timeout_minutes_values: list[int] = []

    for wf_path in workflow_files:
        rel_path = f".github/workflows/{wf_path.name}"
        report = audit_workflow_file(
            wf_path,
            rel_path,
            max_timeout_minutes=max_timeout_minutes,
            max_retention_days=max_retention_days,
        )
        parsed_crons = cast(list[dict[str, Any]], report.pop("_parsed_crons"))
        for cron_item in parsed_crons:
            parsed = cast(dict[str, Any], cron_item["parsed"])
            for hour, minute in cast(list[tuple[int, int]], parsed["utc_slots"]):
                slot_claims[(hour, minute)].append(
                    {
                        "workflow": rel_path,
                        "expression": str(parsed["expression"]),
                        "parsed": parsed,
                    }
                )

        for job in cast(list[dict[str, Any]], report["jobs"]):
            job_count += 1
            t_status = str(job["timeout_status"])
            t_val = cast(int | None, job["timeout_minutes"])
            if t_val is not None:
                jobs_with_timeout += 1
                timeout_minutes_values.append(t_val)
            if t_status == "missing":
                unbounded_timeout_jobs += 1
            elif t_status == "exceeds_budget":
                excessive_timeout_jobs += 1
            elif t_status == "invalid":
                invalid_timeout_jobs += 1

            r_class = str(job["runner_class"])
            runner_class_counts[r_class] += 1
            labels = cast(list[str], job["runner_labels"])
            for label in labels:
                runner_label_counts[label] += 1
            if r_class == "self_hosted":
                self_hosted_jobs.append(
                    {
                        "workflow": rel_path,
                        "job_id": str(job["job_id"]),
                        "labels": labels,
                        "dynamic_runner_expression": bool(job["dynamic_runner_expression"]),
                    }
                )
            elif r_class == "ubuntu_latest":
                ubuntu_latest_jobs.append(
                    {
                        "workflow": rel_path,
                        "job_id": str(job["job_id"]),
                        "labels": labels,
                    }
                )

            for upload in cast(list[dict[str, Any]], job["artifact_uploads"]):
                artifact_upload_step_count += 1
                ret_status = str(upload["retention_status"])
                ret_val = cast(int | None, upload["retention_days"])
                if ret_status != "ok":
                    artifact_retention_violations += 1
                retention_days_histogram[str(ret_val) if ret_val is not None else "unset"] += 1

        all_findings.extend(cast(list[dict[str, Any]], report["findings"]))
        workflow_reports.append(report)

    cron_collisions: list[dict[str, Any]] = []
    for (hour, minute), claims in sorted(slot_claims.items()):
        if len(claims) < 2:
            continue
        workflows = sorted({str(item["workflow"]) for item in claims})
        expressions = sorted({str(item["expression"]) for item in claims})
        calendar_overlap = any(
            _calendars_can_overlap(
                cast(dict[str, Any], first["parsed"]),
                cast(dict[str, Any], second["parsed"]),
            )
            for idx, first in enumerate(claims)
            for second in claims[idx + 1 :]
        )
        utc_time = f"{hour:02d}:{minute:02d}"
        collision = {
            "utc_time": utc_time,
            "hour": hour,
            "minute": minute,
            "workflows": workflows,
            "expressions": expressions,
            "calendar_overlap": calendar_overlap,
        }
        cron_collisions.append(collision)
        if calendar_overlap:
            all_findings.append(
                {
                    "severity": "budget_violation",
                    "code": "cron_utc_collision",
                    "utc_time": utc_time,
                    "workflows": workflows,
                    "calendar_overlap": True,
                    "detail": (
                        f"UTC {utc_time} scheduled by {len(claims)} cron entries "
                        f"across {', '.join(workflows)} with overlapping calendars"
                    ),
                }
            )
        else:
            all_findings.append(
                {
                    "severity": "advisory",
                    "code": "cron_utc_time_coincidence",
                    "utc_time": utc_time,
                    "workflows": workflows,
                    "calendar_overlap": False,
                    "detail": (
                        f"UTC {utc_time} shared by {len(claims)} cron entries "
                        f"across {', '.join(workflows)} on disjoint calendar days"
                    ),
                }
            )

    workflows_with_concurrency = [
        str(wf["path"]) for wf in workflow_reports if bool(wf["has_concurrency"])
    ]
    workflows_without_concurrency = [
        str(wf["path"]) for wf in workflow_reports if not bool(wf["has_concurrency"])
    ]
    scheduled_workflows = [
        {
            "workflow": str(wf["path"]),
            "schedules": wf["schedules"],
        }
        for wf in workflow_reports
        if cast(list[dict[str, Any]], wf["schedules"])
    ]
    budget_violations = [f for f in all_findings if f["severity"] == "budget_violation"]
    advisory_findings = [f for f in all_findings if f["severity"] == "advisory"]

    return {
        "workflow_count": len(workflow_reports),
        "job_count": job_count,
        "timeout_audit": {
            "max_timeout_minutes": max_timeout_minutes,
            "jobs_with_timeout": jobs_with_timeout,
            "unbounded_timeout_jobs": unbounded_timeout_jobs,
            "excessive_timeout_jobs": excessive_timeout_jobs,
            "invalid_timeout_jobs": invalid_timeout_jobs,
            "min_timeout_minutes": min(timeout_minutes_values) if timeout_minutes_values else None,
            "max_observed_timeout_minutes": (
                max(timeout_minutes_values) if timeout_minutes_values else None
            ),
        },
        "concurrency_audit": {
            "workflows_with_concurrency": len(workflows_with_concurrency),
            "workflows_without_concurrency": len(workflows_without_concurrency),
            "missing_concurrency_workflows": workflows_without_concurrency,
        },
        "artifact_retention_audit": {
            "max_retention_days": max_retention_days,
            "upload_step_count": artifact_upload_step_count,
            "retention_violations": artifact_retention_violations,
            "retention_days_counts": dict(sorted(retention_days_histogram.items())),
        },
        "cron_schedule_audit": {
            "scheduled_workflow_count": len(scheduled_workflows),
            "cron_expression_count": sum(
                len(cast(list[dict[str, Any]], item["schedules"])) for item in scheduled_workflows
            ),
            "scheduled_workflows": scheduled_workflows,
            "utc_collision_count": sum(
                1 for item in cron_collisions if bool(item["calendar_overlap"])
            ),
            "utc_time_coincidence_count": len(cron_collisions),
            "utc_collisions": cron_collisions,
        },
        "runner_inventory": {
            "label_counts": dict(sorted(runner_label_counts.items())),
            "class_counts": dict(sorted(runner_class_counts.items())),
            "self_hosted_jobs": self_hosted_jobs,
            "ubuntu_latest_jobs": ubuntu_latest_jobs,
        },
        "budget_violation_count": len(budget_violations),
        "advisory_finding_count": len(advisory_findings),
        "findings": all_findings,
        "workflows": workflow_reports,
    }


def summarize_distribution(values: list[float]) -> dict[str, int | float | None]:
    """Compute exact min, p50, nearest-rank p95, max, and mean for numeric proxies."""
    ordered = sorted(values)
    if not ordered:
        return {
            "n": 0,
            "min": None,
            "p50": None,
            "p95": None,
            "max": None,
            "mean": None,
        }
    p95_index = math.ceil(len(ordered) * 0.95) - 1
    return {
        "n": len(ordered),
        "min": round(ordered[0], 3),
        "p50": round(float(median(ordered)), 3),
        "p95": round(ordered[p95_index], 3),
        "max": round(ordered[-1], 3),
        "mean": round(float(mean(ordered)), 3),
    }


def analyze_run_snapshot(snapshot: Any) -> dict[str, Any]:
    """Analyze a captured GitHub Actions run snapshot with explicit A07 honesty flags."""
    if not isinstance(snapshot, dict):
        raise ValueError("Run snapshot must be a JSON object")
    snap = cast(dict[str, Any], snapshot)

    if "schema_version" in snap:
        version = snap["schema_version"]
        if type(version) is not int or version != 1:
            raise ValueError(f"Unsupported snapshot schema_version: {version!r}")

    observed_at_raw = snap.get("observed_at")
    observed = (
        _parse_iso_utc(observed_at_raw, "observed_at") if observed_at_raw is not None else None
    )
    observed_at_iso = observed.isoformat() if observed is not None else None

    runs_raw = snap.get("runs")
    if not isinstance(runs_raw, list):
        raise ValueError("Run snapshot must contain a 'runs' list")
    runs = cast(list[Any], runs_raw)

    pagination_raw = snap.get("pagination")
    if pagination_raw is not None:
        if not isinstance(pagination_raw, dict):
            raise ValueError("Snapshot pagination field must be a JSON object")
        pagination = cast(dict[str, Any], pagination_raw)
        reported_total = pagination.get("reported_total")
        if reported_total is not None and (
            type(reported_total) is not int or reported_total != len(runs)
        ):
            raise ValueError(
                f"Snapshot pagination reported_total={reported_total!r} "
                f"does not match observed runs={len(runs)}"
            )

    if not runs:
        return {
            "snapshot_status": "empty_snapshot",
            "repository": snap.get("repository"),
            "observed_at_utc": observed_at_iso,
            "run_count": 0,
            "workflow_family_count": 0,
            "timestamp_proxy_is_not_mttr": True,
            "timestamp_proxy_is_not_queue_cpu": True,
            "overall_outcomes": {},
            "families": [],
            "findings": [
                {
                    "severity": "advisory",
                    "code": "empty_run_snapshot",
                    "detail": "Snapshot contains zero runs; no rates or duration proxies computed.",
                }
            ],
            "limitations": list(HONESTY_LIMITATIONS),
        }

    seen_ids: set[int] = set()
    grouped: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    overall_outcomes: Counter[str] = Counter()

    for idx, entry in enumerate(runs):
        if not isinstance(entry, dict):
            raise ValueError(f"Run record at index {idx} must be a JSON object")
        run = cast(dict[str, Any], entry)
        run_id = run.get("id")
        workflow_id = run.get("workflow_id")
        if type(run_id) is not int or run_id <= 0:
            raise ValueError(f"Run record at index {idx} has invalid id: {run_id!r}")
        if run_id in seen_ids:
            raise ValueError(f"Duplicate run id in snapshot: {run_id}")
        seen_ids.add(run_id)
        if type(workflow_id) is not int or workflow_id <= 0:
            raise ValueError(f"Run {run_id} has invalid workflow_id: {workflow_id!r}")

        status = run.get("status")
        if not isinstance(status, str) or not status.strip():
            raise ValueError(f"Run {run_id} has invalid status: {status!r}")
        conclusion = run.get("conclusion")
        if conclusion is not None and (not isinstance(conclusion, str) or not conclusion.strip()):
            raise ValueError(f"Run {run_id} has invalid conclusion: {conclusion!r}")

        created = _parse_iso_utc(run.get("created_at"), f"runs[{run_id}].created_at")
        started = (
            _parse_iso_utc(run["run_started_at"], f"runs[{run_id}].run_started_at")
            if run.get("run_started_at") is not None
            else None
        )
        updated = (
            _parse_iso_utc(run["updated_at"], f"runs[{run_id}].updated_at")
            if run.get("updated_at") is not None
            else None
        )
        if started is not None and started < created:
            raise ValueError(f"Run {run_id} has inverted chronology: run_started_at < created_at")
        if updated is not None and (
            updated < created or (started is not None and updated < started)
        ):
            raise ValueError(
                f"Run {run_id} has inverted chronology: updated_at precedes created/start"
            )

        wf_path = str(run.get("path") or f"workflow:{workflow_id}")
        wf_name = str(run.get("name") or wf_path)
        grouped[(wf_path, workflow_id)].append(
            {
                "id": run_id,
                "workflow_id": workflow_id,
                "path": wf_path,
                "name": wf_name,
                "status": status,
                "conclusion": conclusion,
                "created": created,
                "started": started,
                "updated": updated,
            }
        )

    families: list[dict[str, Any]] = []
    for (wf_path, workflow_id), family_runs in sorted(grouped.items()):
        family_runs.sort(
            key=lambda item: (
                cast(datetime, item["updated"] or item["created"]),
                int(item["id"]),
            )
        )
        outcomes: Counter[str] = Counter()
        elapsed_proxies: list[float] = []
        queue_proxies: list[float] = []
        recovery_pairs: list[dict[str, Any]] = []
        active_incident: dict[str, Any] | None = None
        last_success: datetime | None = None
        names_seen: set[str] = set()
        completed_count = 0

        for run in family_runs:
            names_seen.add(str(run["name"]))
            created = cast(datetime, run["created"])
            started = cast(datetime | None, run["started"])
            updated = cast(datetime | None, run["updated"])

            outcome = observed_outcome(run, updated, updated or started or created, observed)
            outcomes[outcome] += 1
            overall_outcomes[outcome] += 1
            if started is not None and (observed is None or started <= observed):
                queue_proxies.append((started - created).total_seconds())
            if updated is None or outcome not in COMPLETED_OUTCOMES:
                continue
            completed_count += 1
            if started is not None:
                elapsed_proxies.append((updated - started).total_seconds())

            if outcome in ("failure", "timed_out"):
                if active_incident is None:
                    active_incident = {
                        "first_failed_run_id": int(run["id"]),
                        "first_failed_updated_at": updated.isoformat(),
                        "failed_runs_in_episode": 0,
                        "prior_success_observed": last_success is not None,
                        "_started_dt": updated,
                    }
                active_incident["failed_runs_in_episode"] = (
                    int(active_incident["failed_runs_in_episode"]) + 1
                )
            elif outcome == "success":
                last_success = updated
                if active_incident is not None:
                    interval_seconds = (
                        updated - cast(datetime, active_incident["_started_dt"])
                    ).total_seconds()
                    recovery_pairs.append(
                        {
                            "first_failed_run_id": active_incident["first_failed_run_id"],
                            "first_failed_updated_at": active_incident["first_failed_updated_at"],
                            "failed_runs_in_episode": active_incident["failed_runs_in_episode"],
                            "prior_success_observed": active_incident["prior_success_observed"],
                            "recovered_by_run_id": int(run["id"]),
                            "recovered_updated_at": updated.isoformat(),
                            "interval_seconds": round(interval_seconds, 3),
                        }
                    )
                    active_incident = None

        unresolved_public: dict[str, Any] | None = None
        if active_incident is not None:
            unresolved_public = {
                "first_failed_run_id": active_incident["first_failed_run_id"],
                "first_failed_updated_at": active_incident["first_failed_updated_at"],
                "failed_runs_in_episode": active_incident["failed_runs_in_episode"],
                "prior_success_observed": active_incident["prior_success_observed"],
            }

        run_count = len(family_runs)
        success_count = outcomes["success"]
        failure_count = outcomes["failure"] + outcomes["timed_out"]
        cancelled_count = outcomes["cancelled"]
        skipped_count = outcomes["skipped"]
        decisive_count = success_count + failure_count

        families.append(
            {
                "workflow_id": workflow_id,
                "path": wf_path,
                "workflow_names": sorted(names_seen),
                "run_count": run_count,
                "completed_count": completed_count,
                "outcomes": dict(sorted(outcomes.items())),
                "success_count": success_count,
                "failure_count": failure_count,
                "cancelled_count": cancelled_count,
                "skipped_count": skipped_count,
                "success_rate": round(success_count / run_count, 6),
                "failure_rate": round(failure_count / run_count, 6),
                "decisive_success_rate": (
                    round(success_count / decisive_count, 6) if decisive_count > 0 else None
                ),
                "elapsed_wall_clock_proxy_seconds": summarize_distribution(elapsed_proxies),
                "queue_start_delay_proxy_seconds": summarize_distribution(queue_proxies),
                "recovery_interval_proxy_seconds": summarize_distribution(
                    [float(pair["interval_seconds"]) for pair in recovery_pairs]
                ),
                "recovery_pairs": recovery_pairs,
                "unresolved_failure_episode": unresolved_public,
                "timestamp_proxy_is_not_mttr": True,
                "timestamp_proxy_is_not_queue_cpu": True,
            }
        )

    return {
        "snapshot_status": "analyzed",
        "repository": snap.get("repository"),
        "observed_at_utc": observed_at_iso,
        "run_count": len(runs),
        "workflow_family_count": len(families),
        "timestamp_proxy_is_not_mttr": True,
        "timestamp_proxy_is_not_queue_cpu": True,
        "overall_outcomes": dict(sorted(overall_outcomes.items())),
        "families": families,
        "findings": [],
        "limitations": list(HONESTY_LIMITATIONS),
    }


def run_audit(
    repo_root: Path,
    snapshot_path: Path | None = None,
    *,
    max_timeout_minutes: int = DEFAULT_MAX_TIMEOUT_MINUTES,
    max_retention_days: int = DEFAULT_MAX_RETENTION_DAYS,
    source_revision: str | None = None,
) -> dict[str, Any]:
    """Run the offline A07 workflow budget audit and optional snapshot telemetry analyzer."""
    if max_timeout_minutes <= 0:
        raise ValueError("max_timeout_minutes must be positive")
    if max_retention_days <= 0:
        raise ValueError("max_retention_days must be positive")
    if source_revision is not None and not COMMIT_SHA_RE.fullmatch(source_revision):
        raise ValueError(f"Invalid 40-hex source_revision: {source_revision!r}")

    workflow_audit = audit_workflows_directory(
        repo_root,
        max_timeout_minutes=max_timeout_minutes,
        max_retention_days=max_retention_days,
    )

    snapshot_telemetry: dict[str, Any] | None = None
    snapshot_input: dict[str, Any] | None = None
    if snapshot_path is not None:
        raw_snapshot = snapshot_path.read_bytes()
        try:
            parsed_snapshot: object = json.loads(raw_snapshot.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Malformed snapshot JSON in {snapshot_path}: {exc}") from exc
        snapshot_telemetry = analyze_run_snapshot(parsed_snapshot)
        try:
            display_path = snapshot_path.resolve().relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            display_path = snapshot_path.name
        snapshot_input = {
            "path": display_path,
            "bytes": len(raw_snapshot),
            "sha256": hashlib.sha256(raw_snapshot).hexdigest(),
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "source_revision": source_revision,
        "promotes_a07": False,
        "admits_real_cohorts": False,
        "timestamp_proxy_is_not_mttr": True,
        "timestamp_proxy_is_not_queue_cpu": True,
        "policy_bounds": {
            "max_timeout_minutes": max_timeout_minutes,
            "max_retention_days": max_retention_days,
        },
        "workflow_budget_audit": workflow_audit,
        "snapshot_input": snapshot_input,
        "snapshot_telemetry": snapshot_telemetry,
        "honesty_boundary": {
            "promotes_a07": False,
            "admits_real_cohorts": False,
            "timestamp_proxy_is_not_mttr": True,
            "timestamp_proxy_is_not_queue_cpu": True,
            "limitations": list(HONESTY_LIMITATIONS),
        },
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root containing .github/workflows",
    )
    parser.add_argument(
        "--snapshot",
        type=Path,
        default=None,
        help="Optional captured Actions run-snapshot JSON file",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional deterministic JSON receipt output path",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow replacing an existing output file",
    )
    parser.add_argument(
        "--max-timeout-minutes",
        type=int,
        default=DEFAULT_MAX_TIMEOUT_MINUTES,
        help="Maximum allowed job timeout-minutes budget (default: 120)",
    )
    parser.add_argument(
        "--max-retention-days",
        type=int,
        default=DEFAULT_MAX_RETENTION_DAYS,
        help="Maximum allowed artifact retention-days budget (default: 90)",
    )
    parser.add_argument(
        "--source-revision",
        default=None,
        help="Optional 40-hex commit SHA to bind into the deterministic receipt",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for offline A07 operational telemetry auditing."""
    args = _build_parser().parse_args(argv)
    if args.output is not None and args.snapshot is not None:
        if args.output.resolve() == args.snapshot.resolve():
            raise ValueError("Refusing to overwrite the input snapshot file")

    receipt = run_audit(
        args.repo_root,
        args.snapshot,
        max_timeout_minutes=args.max_timeout_minutes,
        max_retention_days=args.max_retention_days,
        source_revision=args.source_revision,
    )
    rendered = json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n"

    if args.output is not None:
        if args.output.exists() and not args.overwrite:
            raise FileExistsError(f"Output path already exists: {args.output}")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
