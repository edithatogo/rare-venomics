"""Bind the complete deterministic assurance bundle to one checked-out Actions run."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from a01_registry_policy_audit import build_review_document
from a03_universal_health_preflight import build_review_artifact
from advisory_triage import load_json

INDEX = "assurance-receipt.json"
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


def _budget(report: dict[str, Any]) -> int:
    boundary = report.get("honesty_boundary", {})
    audit = report.get("workflow_budget_audit", {})
    count = audit.get("workflow_count")
    advisory = audit.get("advisory_finding_count")
    violations = audit.get("budget_violation_count")
    if (
        any(boundary.get(key) is not False for key in BOUNDS["a07.json"])
        or any(
            boundary.get(key) is not True or report.get(key) is not True
            for key in ("timestamp_proxy_is_not_mttr", "timestamp_proxy_is_not_queue_cpu")
        )
        or type(count) is not int
        or count < 1
        or count != len(audit.get("workflows", []))
        or type(violations) is not int
        or violations != 0
        or type(advisory) is not int
        or advisory != len(audit["findings"])
        or any(item["severity"] != "advisory" for item in audit["findings"])
    ):
        raise ValueError("A07 workflow budget or measurement boundary failed")
    return advisory


def inventory(
    root: Path, sha: str, day: str, repository_id: int, run_id: int, run_attempt: int
) -> dict[str, Any]:
    """Recompute the receipt from fixed paths and externally observed run identity."""
    if (
        not re.fullmatch("[0-9a-f]{40}", sha)
        or date.fromisoformat(day).isoformat() != day
        or repository_id != 1467227964
        or min(run_id, run_attempt) < 1
    ):
        raise ValueError("Invalid assurance run identity")
    files: list[dict[str, Any]] = []
    if root.is_symlink() or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("Unexpected symbolic link in assurance output")
    names = {p.relative_to(root).as_posix() for p in root.rglob("*") if not p.is_dir()}
    if names - {INDEX} != FILES:
        raise ValueError("Incomplete or unexpected assurance output")
    reports: dict[str, dict[str, Any]] = {}
    for name in sorted(FILES):
        path = root / name
        if not path.is_file() or not 0 < path.stat().st_size <= 4 * 1024 * 1024:
            raise ValueError(f"Invalid size or type for {name}")
        data = path.read_bytes()
        if name.endswith(".json"):
            reports[name] = load_json(path)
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
        if index.read_bytes() != raw:
            raise ValueError("Assurance inventory differs from run or files")
    else:
        with index.open("xb") as output:
            output.write(raw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
