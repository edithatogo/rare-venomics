#!/usr/bin/env python3
"""Audit Conductor work-package receiving integrity and empirical non-promotion."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
# Mirror RESERVED and STATUSES in the pinned central work-package engine.
ACTIVE_STATUSES = frozenset({"active", "review", "held"})
PACKAGE_STATUSES = ACTIVE_STATUSES | {"planned", "received"}

NON_PROMOTED_SYNTHETIC_MILESTONES: tuple[str, ...] = (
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


@dataclass(frozen=True)
class AuditFinding:
    """Single deterministic violation detected during receiving audit."""

    code: str
    package_id: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "package_id": self.package_id,
            "detail": self.detail,
        }


def literal_reservation(path: str) -> bool:
    """Reject globs, traversal and empty segments in a writer reservation."""
    return (
        bool(path)
        and len(path) <= 1024
        and not any(char in path for char in "\\:*?[]\x00\n\r")
        and all(piece not in {"", ".", "..", ".git"} for piece in path.removesuffix("/").split("/"))
    )


def covers_path(owned: str, path: str) -> bool:
    """Only a trailing slash reserves a directory in Conductor."""
    return path == owned.rstrip("/") or (owned.endswith("/") and path.startswith(owned))


def paths_overlap(left: str, right: str) -> bool:
    """Compare two literal writer reservations, including directory aliases."""
    return covers_path(left, right.rstrip("/")) or covers_path(right, left.rstrip("/"))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json(path: Path) -> dict[str, Any]:
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return cast(dict[str, Any], raw)


def audit_repository(
    root: Path,
    guarded_milestones: tuple[str, ...] = NON_PROMOTED_SYNTHETIC_MILESTONES,
) -> dict[str, Any]:
    """Audit Conductor work packages, evidence digests, overlaps, and non-promotion."""
    wp_dir = root / "conductor" / "work-packages"
    deps_path = root / "conductor" / "dependencies.json"
    if not wp_dir.is_dir():
        raise FileNotFoundError(f"Missing work-packages directory: {wp_dir}")
    if not deps_path.is_file():
        raise FileNotFoundError(f"Missing dependencies manifest: {deps_path}")

    packages: list[dict[str, Any]] = []
    for path in sorted(wp_dir.glob("*.json")):
        packages.append(_load_json(path))

    deps = _load_json(deps_path)
    milestones_raw = cast(list[dict[str, Any]], deps.get("milestones", []))
    milestone_status: dict[str, str] = {
        str(item["id"]): str(item["status"]) for item in milestones_raw
    }

    findings: list[AuditFinding] = []
    seen_prs: dict[int, str] = {}
    status_counts: Counter[str] = Counter()
    active_reservations: list[tuple[str, str, str]] = []
    checked_evidence = 0

    for pkg in packages:
        pkg_id = str(pkg.get("id", "<unknown>"))
        status = str(pkg.get("status", "<unknown>"))
        status_counts[status] += 1
        if status not in PACKAGE_STATUSES:
            findings.append(
                AuditFinding("invalid_package_status", pkg_id, "unknown package status")
            )

        pr_num = pkg.get("pull_request")
        if pr_num is not None:
            if not isinstance(pr_num, int) or isinstance(pr_num, bool) or pr_num <= 0:
                findings.append(
                    AuditFinding("invalid_pull_request", pkg_id, f"invalid PR value {pr_num!r}")
                )
            elif pr_num in seen_prs:
                findings.append(
                    AuditFinding(
                        "duplicate_pull_request",
                        pkg_id,
                        f"PR #{pr_num} also claimed by {seen_prs[pr_num]}",
                    )
                )
            else:
                seen_prs[pr_num] = pkg_id
        elif status == "received":
            findings.append(
                AuditFinding("missing_pull_request", pkg_id, "received package lacks pull_request")
            )

        evidence_raw = pkg.get("evidence", [])
        if not isinstance(evidence_raw, list):
            findings.append(AuditFinding("invalid_evidence", pkg_id, "evidence must be a list"))
            evidence_list: list[dict[str, Any]] = []
        else:
            evidence_list = cast(list[dict[str, Any]], evidence_raw)

        sourced_kinds: set[str] = set()
        for entry in evidence_list:
            kind = str(entry.get("kind", ""))
            rel_path = str(entry.get("path", ""))
            declared_sha = str(entry.get("sha256", ""))
            source_sha = entry.get("source_sha")
            checked_evidence += 1

            if not SHA256_RE.fullmatch(declared_sha):
                findings.append(
                    AuditFinding("invalid_sha256", pkg_id, f"{rel_path}: malformed sha256")
                )
            if source_sha is not None:
                if not isinstance(source_sha, str) or not COMMIT_SHA_RE.fullmatch(source_sha):
                    findings.append(
                        AuditFinding(
                            "invalid_source_sha", pkg_id, f"{rel_path}: malformed source_sha"
                        )
                    )
                else:
                    sourced_kinds.add(kind)

            target = (root / rel_path).resolve()
            root_resolved = root.resolve()
            try:
                target.relative_to(root_resolved)
            except ValueError:
                findings.append(
                    AuditFinding("unsafe_evidence_path", pkg_id, f"{rel_path}: escapes root")
                )
                continue

            if not target.is_file():
                findings.append(
                    AuditFinding("missing_evidence_file", pkg_id, f"{rel_path}: file not found")
                )
            elif SHA256_RE.fullmatch(declared_sha):
                observed = _sha256_file(target)
                if observed != declared_sha:
                    findings.append(
                        AuditFinding(
                            "evidence_sha256_mismatch",
                            pkg_id,
                            f"{rel_path}: expected {declared_sha[:12]}, got {observed[:12]}",
                        )
                    )

        if status == "received" and not {"acceptance", "receiving"} <= sourced_kinds:
            missing = sorted({"acceptance", "receiving"} - sourced_kinds)
            findings.append(
                AuditFinding(
                    "missing_receiving_receipts",
                    pkg_id,
                    f"missing source-bound evidence kinds: {', '.join(missing)}",
                )
            )

        if status in ACTIVE_STATUSES:
            writers = cast(list[dict[str, Any]], pkg.get("writers", []))
            for writer in writers:
                owner = str(writer.get("owner", "unknown"))
                for raw_path in cast(list[str], writer.get("paths", [])):
                    if not literal_reservation(raw_path):
                        findings.append(
                            AuditFinding("invalid_reservation", pkg_id, "invalid writer path")
                        )
                        continue
                    active_reservations.append((pkg_id, owner, raw_path))

    for idx, (pkg_a, owner_a, path_a) in enumerate(active_reservations):
        for pkg_b, owner_b, path_b in active_reservations[idx + 1 :]:
            if paths_overlap(path_a, path_b):
                findings.append(
                    AuditFinding(
                        "active_writer_overlap",
                        pkg_a,
                        f"{pkg_a}:{owner_a}:{path_a} overlaps {pkg_b}:{owner_b}:{path_b}",
                    )
                )

    non_promotion_checks: dict[str, str] = {}
    for milestone_id in guarded_milestones:
        current = milestone_status.get(milestone_id)
        if current is None:
            findings.append(
                AuditFinding(
                    "missing_guarded_milestone",
                    "conductor/dependencies.json",
                    f"milestone {milestone_id} not found",
                )
            )
            non_promotion_checks[milestone_id] = "missing"
        else:
            non_promotion_checks[milestone_id] = current
            if current == "complete":
                findings.append(
                    AuditFinding(
                        "unexpected_empirical_promotion",
                        "conductor/dependencies.json",
                        f"guarded synthetic milestone {milestone_id} marked complete",
                    )
                )

    active_ids = sorted(
        str(pkg["id"]) for pkg in packages if str(pkg.get("status")) in ACTIVE_STATUSES
    )
    received_ids = sorted(
        str(pkg["id"]) for pkg in packages if str(pkg.get("status")) == "received"
    )

    return {
        "schema_version": 1,
        "audit_passed": len(findings) == 0,
        "package_count": len(packages),
        "status_counts": dict(sorted(status_counts.items())),
        "active_packages": active_ids,
        "received_count": len(received_ids),
        "checked_evidence_entries": checked_evidence,
        "guarded_empirical_milestones": non_promotion_checks,
        "findings": [item.to_dict() for item in findings],
    }


def render_audit_markdown(report: dict[str, Any]) -> str:
    """Render an MD013-compliant Markdown summary of the receiving audit."""
    status_word = "PASSED" if report["audit_passed"] else "FAILED"
    lines: list[str] = [
        "# Conductor Work-Package Receiving Audit",
        "",
        f"Audit status: **{status_word}**.",
        "",
        "## Summary Counts",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Total work packages | {report['package_count']} |",
        f"| Received work packages | {report['received_count']} |",
        f"| Active work packages | {len(report['active_packages'])} |",
        f"| Verified evidence entries | {report['checked_evidence_entries']} |",
        f"| Findings | {len(report['findings'])} |",
        "",
        "## Remaining Active Work Packages",
        "",
    ]
    active_pkgs = cast(list[str], report["active_packages"])
    if active_pkgs:
        for pkg_id in active_pkgs:
            lines.append(f"- `{pkg_id}`")
    else:
        lines.append("- None")

    lines.extend(
        [
            "",
            "## Guarded Empirical Milestones (Non-Promotion Check)",
            "",
            "| Milestone | Status |",
            "| --- | --- |",
        ]
    )
    guarded = cast(dict[str, str], report["guarded_empirical_milestones"])
    for milestone_id, status in sorted(guarded.items()):
        lines.append(f"| `{milestone_id}` | `{status}` |")

    findings = cast(list[dict[str, str]], report["findings"])
    if findings:
        lines.extend(["", "## Findings", ""])
        for item in findings:
            lines.append(f"- `{item['code']}` ({item['package_id']}): {item['detail']}")

    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit Conductor work-package receiving integrity and non-promotion."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional path to write JSON audit report.",
    )
    parser.add_argument(
        "--md-out",
        type=Path,
        default=None,
        help="Optional path to write Markdown audit summary.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Return exit code 1 if any audit finding is reported.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = audit_repository(args.root)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.md_out is not None:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(render_audit_markdown(report), encoding="utf-8")
    if args.json_out is None and args.md_out is None:
        print(json.dumps(report, indent=2))
    if args.check and not report["audit_passed"]:
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
