"""Bind the complete deterministic assurance bundle to one checked-out Actions run."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any, cast

from a01_registry_policy_audit import build_review_document
from a03_universal_health_preflight import build_review_artifact
from qualification_manifest import loads_strict_json

INDEX = "assurance-receipt.json"
MAX_FILE_BYTES = 4 * 1024 * 1024
# Fixed gates. A03 reports existing findings separately from workflow findings.
PASS_FIELDS = {
    "work_package_receiving.json": "audit_passed",
    "a01/receipt.json": "audit_passed",
    "a04_a06.json": "all_checks_passed",
    "a04_reuse.json": "all_checks_passed",
    "a04_reuse_controls.json": "all_controls_passed",
    "a05_controls.json": "all_controls_passed",
    "a08.json": "overall_passed",
}
REVISION_FIELDS = {"a02.json", "a04_a06.json", "a07.json"}
BOUNDS = {
    "a01/receipt.json": ("promotes_a01", "promotes_milestones"),
    "a01/review.json": ("promotes_a01", "promotes_milestones", "independent_human_review"),
    "a02.json": ("promotes_a02", "admits_real_cohorts"),
    "a03/receipt.json": ("promotes_a03", "promotes_milestones"),
    "a03/review.json": ("promotes_a03", "promotes_milestones", "independent_human_review"),
    "a04_a06.json": ("promotes_a04", "promotes_a06", "admits_real_cohorts"),
    "a04_reuse.json": ("promotes_a04_a06", "admits_real_cohorts"),
    "a04_reuse_controls.json": ("promotes_a04_a06",),
    "a05_controls.json": ("promotes_a05", "promotes_milestones", "admits_real_cohorts"),
    "a07.json": ("promotes_a07", "admits_real_cohorts"),
    "a08.json": ("promotes_a08", "admits_real_cohorts", "network_transport_used"),
}
FILES = {*BOUNDS, "work_package_receiving.json", "a01/README.md", "a03/README.md"}


def _check(name: str, report: dict[str, Any], sha: str, day: str) -> None:
    if type(report.get("schema_version")) is not int or report["schema_version"] != 1:
        raise ValueError(f"{name} has an unexpected schema")
    if name in PASS_FIELDS and report.get(PASS_FIELDS[name]) is not True:
        raise ValueError(f"{name} did not pass")
    if name in REVISION_FIELDS or name.startswith(("a01/", "a03/")):
        if report.get("source_revision") != sha:
            raise ValueError(f"{name} revision mismatch")
    if name == "a08.json" and report.get("source_sha") != sha:
        raise ValueError("A08 revision mismatch")
    if name.startswith(("a01/", "a03/")) or name == "a02.json":
        field = "review_date" if name.endswith("/review.json") else "audit_date"
        if report.get(field) != day:
            raise ValueError(f"{name} audit day mismatch")
    if any(report.get(key) is not False for key in BOUNDS.get(name, ())):
        raise ValueError(f"{name} lacks its review or admission boundary")
    for key, value in report.items():
        if (
            key.startswith("promotes_")
            or key in {"independent_human_review", "admits_real_cohorts"}
        ) and value is not False:
            raise ValueError(f"{name} claims promotion, admission or human review")


def _review(name: str, reports: dict[str, dict[str, Any]], sha: str) -> None:
    receipt = reports[f"{name}/receipt.json"]
    review = reports[f"{name}/review.json"]
    summary = receipt["summary"]
    count = summary.get("total_findings" if name == "a01" else "finding_count")
    findings = receipt["findings"]
    expected = Counter(item["code"] for item in findings)
    if (
        type(count) is not int
        or count != len(findings)
        or (name == "a01" and count)
        or summary["findings_by_code"] != dict(expected)
        or any(type(n) is not int for n in summary["findings_by_code"].values())
    ):
        raise ValueError(f"{name} inconsistent findings")
    builder = build_review_document if name == "a01" else build_review_artifact
    rebuilt = builder(receipt, receipt_rel_path="receipt.json", receipt_sha256=sha)
    # JSON comparison distinguishes false from 0 and true from 1.
    if json.dumps(review, sort_keys=True) != json.dumps(rebuilt, sort_keys=True):
        raise ValueError(f"{name} review does not match the receipt")


def _object(value: object, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object for {label}")
    return cast(dict[str, Any], value)


def _rows(value: object) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ValueError("Invalid A07 inventory rows")
    return [_object(row, "A07 inventory row") for row in cast(list[object], value)]


def _count(report: dict[str, Any], field: str, expected: int) -> None:
    if type(report.get(field)) is not int or report[field] != expected:
        raise ValueError(f"Inconsistent A07 {field}")


def _schedules(audit: dict[str, Any], findings: list[dict[str, Any]], paths: set[str]) -> None:
    schedule = _object(audit.get("cron_schedule_audit"), "A07 schedule")
    slots = _rows(schedule.get("utc_collisions"))
    _count(schedule, "utc_collision_count", 0)
    _count(schedule, "utc_time_coincidence_count", len(slots))
    if len(slots) != len(findings):
        raise ValueError("A07 schedule finding count differs from UTC slots")
    times: set[str] = set()
    for slot, item in zip(slots, findings, strict=True):
        time = slot.get("utc_time")
        names = slot.get("workflows")
        if (
            not isinstance(time, str)
            or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", time)
            or time in times
            or slot.get("calendar_overlap") is not False
            or not isinstance(names, list)
            or not names
            or not all(
                isinstance(name, str) and name in paths for name in cast(list[object], names)
            )
            or item.get("code") != "cron_utc_time_coincidence"
            or item.get("calendar_overlap") is not False
            or item.get("utc_time") != time
            or item.get("workflows") != names
        ):
            raise ValueError("Unexpected A07 schedule finding")
        times.add(time)


def _budget(report: dict[str, Any]) -> int:
    boundary = _object(report.get("honesty_boundary"), "A07 boundary")
    audit = _object(report.get("workflow_budget_audit"), "A07 budget")
    workflows = _rows(audit.get("workflows"))
    findings = _rows(audit.get("findings"))
    paths: set[str] = set()
    per_workflow: list[dict[str, Any]] = []
    jobs = 0
    for workflow in workflows:
        path = workflow.get("path")
        if (
            not isinstance(path, str)
            or not re.fullmatch(r"\.github/workflows/[^/\\\r\n]+\.ya?ml", path)
            or path in paths
        ):
            raise ValueError("Invalid or repeated A07 workflow path")
        paths.add(path)
        ids: set[str] = set()
        for job in _rows(workflow.get("jobs")):
            identity = job.get("job_id")
            if not isinstance(identity, str) or not identity.strip() or identity in ids:
                raise ValueError("Invalid or repeated A07 job identifier")
            ids.add(identity)
        if not ids:
            raise ValueError("Empty A07 job inventory")
        jobs += len(ids)
        for item in _rows(workflow.get("findings")):
            if item.get("workflow") != path:
                raise ValueError("A07 finding belongs to another workflow")
            per_workflow.append(item)
    # The producer appends cross-workflow schedule findings after the individual rows.
    if findings[: len(per_workflow)] != per_workflow:
        raise ValueError("A07 finding inventory differs from workflow rows")
    _schedules(audit, findings[len(per_workflow) :], paths)
    _count(audit, "workflow_count", len(paths))
    _count(audit, "job_count", jobs)
    _count(audit, "advisory_finding_count", len(findings))
    _count(audit, "budget_violation_count", 0)
    if (
        any(boundary.get(key) is not False for key in BOUNDS["a07.json"])
        or any(
            boundary.get(key) is not True or report.get(key) is not True
            for key in ("timestamp_proxy_is_not_mttr", "timestamp_proxy_is_not_queue_cpu")
        )
        or not paths
        or any(item.get("severity") != "advisory" for item in findings)
    ):
        raise ValueError("A07 workflow budget or measurement boundary failed")
    return len(findings)


def inventory(
    root: Path, sha: str, day: str, repository_id: int, run_id: int, run_attempt: int
) -> dict[str, Any]:
    """Recompute the receipt from fixed paths and externally observed run identity."""
    if (
        not re.fullmatch("[0-9a-f]{40}", sha)
        or date.fromisoformat(day).isoformat() != day
        or any(type(value) is not int for value in (repository_id, run_id, run_attempt))
        or repository_id != 1467227964
        or min(run_id, run_attempt) < 1
    ):
        raise ValueError("Invalid assurance run identity")
    files: list[dict[str, Any]] = []
    if any(p.is_symlink() for p in (root, *root.parents)) or any(
        p.is_symlink() for p in root.rglob("*")
    ):
        raise ValueError("Unexpected symbolic link in assurance output")
    names = {p.relative_to(root).as_posix() for p in root.rglob("*") if not p.is_dir()}
    if names - {INDEX} != FILES:
        raise ValueError("Incomplete or unexpected assurance output")
    reports: dict[str, dict[str, Any]] = {}
    for name in sorted(FILES):
        path = root / name
        if not path.is_file():
            raise ValueError(f"Invalid type for {name}")
        with path.open("rb") as stream:
            data = stream.read(MAX_FILE_BYTES + 1)
        if not 0 < len(data) <= MAX_FILE_BYTES:
            raise ValueError(f"Invalid size or type for {name}")
        if name.endswith(".json"):
            reports[name] = _object(loads_strict_json(data.decode("utf-8")), name)
            _check(name, reports[name], sha, day)
        files.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    for stage in ("a01", "a03"):
        _review(
            stage,
            reports,
            next(row["sha256"] for row in files if row["path"] == f"{stage}/receipt.json"),
        )
    advisory = _budget(reports["a07.json"])
    health = reports["a03/receipt.json"]
    findings = health["findings"]
    if (
        type(reports["a02.json"]["summary"]["unpinned_external_action_refs"]) is not int
        or reports["a02.json"]["summary"]["unpinned_external_action_refs"] != 0
        or any(
            "unpin" in row["code"].lower() or row["path"].startswith(".github/workflows/")
            for row in findings
        )
    ):
        raise ValueError("Workflow pinning or health gate failed")
    return {
        "schema_version": 1,
        "source_revision": sha,
        "audit_date": day,
        "repository_id": repository_id,
        "run_id": run_id,
        "run_attempt": run_attempt,
        "a03_recorded_findings": len(findings),
        "a07_advisory_findings": advisory,
        "a08_validator_baseline": reports["a08.json"]["recorded_date"],
        "promotes_milestones": False,
        "admits_real_cohorts": False,
        "files": files,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--audit-date", required=True)
    parser.add_argument("--repository-id", type=int, required=True)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--run-attempt", type=int, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    result = inventory(
        args.directory,
        args.source_revision,
        args.audit_date,
        args.repository_id,
        args.run_id,
        args.run_attempt,
    )
    raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    index = args.directory / INDEX
    if args.verify:
        if not index.is_file() or index.stat().st_size != len(raw) or index.read_bytes() != raw:
            raise ValueError("Assurance inventory differs from run or files")
        attempt = f"{args.run_id}/attempts/{args.run_attempt}"
        print(
            "### Assurance receipt readback\n\n"
            f"[Run {args.run_id}, attempt {args.run_attempt}]"
            f"(https://github.com/edithatogo/rare-venomics/actions/runs/{attempt}) "
            f"verified {len(result['files'])} files for `{args.source_revision}` "
            f"on {args.audit_date} UTC.\n\n"
            "| Report | Count |\n| --- | ---: |\n"
            f"| A03 recorded findings | {result['a03_recorded_findings']} |\n"
            f"| A07 advisories | {result['a07_advisory_findings']} |\n\n"
            f"Inventory SHA-256 `{hashlib.sha256(raw).hexdigest()}`"
        )
    else:
        with index.open("xb") as output:
            output.write(raw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
