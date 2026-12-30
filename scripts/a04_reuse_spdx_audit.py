#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline REUSE 3.3 and SPDX per-file rights mapping auditor for A04/A06."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tempfile
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, cast

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-A04-REUSE-SPDX-AUDIT-01"
MILESTONES: Final[tuple[str, str]] = (
    "A04.fair_research_software",
    "A06.release_assurance",
)
EXPECTED_CODE_LICENSE: Final[str] = "Apache-2.0"
# Reviewed native export entry points and known-truth companion; exact paths only.
METH_ENRICHMENT_REFERENCE_PATH: Final[str] = "scripts/tests/meth_enrichment_reference.R"
METH_ENRICHMENT_KNOWN_TRUTH_PATH: Final[str] = "scripts/tests/meth_enrichment_known_truth.R"
KABUKI_ENRICHMENT_REFERENCE_PATH: Final[str] = "scripts/tests/kabuki_enrichment_reference.R"
REVIEWED_METH_ENRICHMENT_PATHS: Final[frozenset[str]] = frozenset(
    {
        METH_ENRICHMENT_REFERENCE_PATH,
        METH_ENRICHMENT_KNOWN_TRUTH_PATH,
        KABUKI_ENRICHMENT_REFERENCE_PATH,
    }
)
METH_ENRICHMENT_REFERENCE_LICENSE: Final[str] = "GPL-2.0-only"
HGNC_REL_PATH: Final[str] = "research/registries/hgnc-gene-references.json"
HGNC_EXPECTED_LICENSE: Final[str] = "CC0-1.0"
CROSSWALK_REL_PATH: Final[str] = "research/registries/initial-disease-crosswalk.tsv"
CROSSWALK_EXPECTED_LICENSE: Final[str] = "CC-BY-4.0"
RELEASES_PROBE_PATH: Final[str] = "research/releases/__probe__/manifest.json"
QUALIFICATION_PROBE_PATH: Final[str] = "research/qualification/__probe__/README.md"
VALID_PRECEDENCES: Final[frozenset[str]] = frozenset({"closest", "toml", "aggregate"})
SPDX_LINE_RE: Final[re.Pattern[str]] = re.compile(
    r"^\s*(?:#|//|/\*|\*|;|--|<!--)?[ \t]*"
    r"SPDX-License-Identifier:[ \t]*([A-Za-z0-9.+() \t-]+?)"
    r"(?:[ \t]*(?:\*/|-->))?[ \t]*$"
)


@dataclass(frozen=True)
class AuditFinding:
    """Single deterministic finding reported by the REUSE 3.3 / SPDX auditor."""

    code: str
    scope: str
    path: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "scope": self.scope,
            "path": self.path,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class ReuseAnnotation:
    """Validated REUSE.toml annotation rule."""

    index: int
    patterns: tuple[str, ...]
    license_id: str
    copyright_texts: tuple[str, ...]
    precedence: str
    comment: str | None


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _as_nonempty_str(value: object) -> str | None:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    return None


def _as_nonempty_str_tuple(value: object) -> tuple[str, ...] | None:
    single = _as_nonempty_str(value)
    if single is not None:
        return (single,)
    if not isinstance(value, list):
        return None
    items: list[str] = []
    for raw_item in cast(list[object], value):
        cleaned = _as_nonempty_str(raw_item)
        if cleaned is None:
            return None
        items.append(cleaned)
    return tuple(items) if items else None


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Compile a POSIX REUSE.toml path pattern into an exact full-match regex."""
    normalized = pattern.lstrip("/")
    parts: list[str] = ["^"]
    idx = 0
    length = len(normalized)
    while idx < length:
        if normalized.startswith("**/", idx):
            parts.append("(?:.*/)?")
            idx += 3
        elif normalized.startswith("/**", idx) and idx + 3 == length:
            parts.append("(?:/.*)?")
            idx += 3
        elif normalized.startswith("**", idx):
            parts.append(".*")
            idx += 2
        elif normalized[idx] == "*":
            parts.append("[^/]*")
            idx += 1
        elif normalized[idx] == "?":
            parts.append("[^/]")
            idx += 1
        else:
            parts.append(re.escape(normalized[idx]))
            idx += 1
    parts.append("$")
    return re.compile("".join(parts))


def _extract_spdx_identifiers(path: Path) -> tuple[str, ...]:
    """Extract unique SPDX-License-Identifier values from comment or notice lines."""
    if path.is_symlink() or not path.is_file():
        return ()
    text = path.read_bytes().decode("utf-8", errors="replace")
    found: set[str] = set()
    for line in text.splitlines():
        match = SPDX_LINE_RE.match(line)
        if match is not None:
            cleaned = match.group(1).strip()
            if cleaned:
                found.add(cleaned)
    return tuple(sorted(found))


def _read_file_spdx_identifiers(repo_root: Path, rel_path: str) -> tuple[str, ...]:
    """Return SPDX identifiers from `<file>.license` companion or embedded notices."""
    companion = repo_root / f"{rel_path}.license"
    if not companion.is_symlink() and companion.is_file():
        return _extract_spdx_identifiers(companion)
    return _extract_spdx_identifiers(repo_root / rel_path)


def _resolve_license(
    repo_root: Path,
    rel_path: str,
    compiled: list[tuple[ReuseAnnotation, tuple[re.Pattern[str], ...]]],
) -> str | None:
    """Resolve effective SPDX license identifier honoring REUSE 3.3 precedence."""
    matched: list[ReuseAnnotation] = [
        annotation
        for annotation, regexes in compiled
        if any(regex.fullmatch(rel_path) is not None for regex in regexes)
    ]
    if not matched:
        return None

    effective = matched[-1]
    if effective.precedence == "toml":
        return effective.license_id

    file_ids = _read_file_spdx_identifiers(repo_root, rel_path)
    if effective.precedence == "aggregate":
        combined = sorted({*file_ids, effective.license_id})
        return " AND ".join(combined)

    # Default REUSE 3.3 `closest` precedence: companion .license or embedded SPDX wins.
    if file_ids:
        return " AND ".join(file_ids)
    return effective.license_id


def _parse_reuse_toml(
    repo_root: Path,
    findings: list[AuditFinding],
) -> tuple[dict[str, Any], list[ReuseAnnotation]]:
    rel = "REUSE.toml"
    path = repo_root / rel
    if not path.is_file():
        findings.append(
            AuditFinding("missing_reuse_toml", "reuse_toml", rel, "REUSE.toml not found")
        )
        return {
            "path": rel,
            "exists": False,
            "sha256": None,
            "version": None,
            "annotation_count": 0,
            "spdx_identifiers": [],
        }, []

    raw = path.read_bytes()
    digest = _sha256_bytes(raw)
    try:
        parsed = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        findings.append(
            AuditFinding("invalid_reuse_toml", "reuse_toml", rel, f"invalid TOML: {exc}")
        )
        return {
            "path": rel,
            "exists": True,
            "sha256": digest,
            "version": None,
            "annotation_count": 0,
            "spdx_identifiers": [],
        }, []

    version_val = parsed.get("version")
    if type(version_val) is not int or version_val != 1:
        findings.append(
            AuditFinding(
                "invalid_reuse_version",
                "reuse_toml",
                rel,
                f"expected integer version = 1, got {version_val!r}",
            )
        )

    raw_annotations = parsed.get("annotations")
    if not isinstance(raw_annotations, list) or not raw_annotations:
        findings.append(
            AuditFinding(
                "missing_or_empty_annotations",
                "reuse_toml",
                rel,
                "REUSE.toml must define a non-empty [[annotations]] list",
            )
        )
        return {
            "path": rel,
            "exists": True,
            "sha256": digest,
            "version": version_val if type(version_val) is int else None,
            "annotation_count": 0,
            "spdx_identifiers": [],
        }, []

    validated: list[ReuseAnnotation] = []
    for idx, entry in enumerate(cast(list[object], raw_annotations)):
        if not isinstance(entry, dict):
            findings.append(
                AuditFinding(
                    "invalid_annotation_entry",
                    "reuse_toml",
                    rel,
                    f"annotations[{idx}] must be a TOML table",
                )
            )
            continue
        table = cast(dict[str, Any], entry)
        patterns = _as_nonempty_str_tuple(table.get("path"))
        if patterns is None:
            findings.append(
                AuditFinding(
                    "missing_or_invalid_path",
                    "reuse_toml",
                    rel,
                    f"annotations[{idx}].path must be a non-empty string or string list",
                )
            )
        license_id = _as_nonempty_str(table.get("SPDX-License-Identifier"))
        if license_id is None:
            findings.append(
                AuditFinding(
                    "missing_spdx_license_identifier",
                    "reuse_toml",
                    rel,
                    f"annotations[{idx}].SPDX-License-Identifier is required",
                )
            )
        copyright_texts = _as_nonempty_str_tuple(table.get("SPDX-FileCopyrightText"))
        if copyright_texts is None:
            findings.append(
                AuditFinding(
                    "missing_spdx_copyright_text",
                    "reuse_toml",
                    rel,
                    f"annotations[{idx}].SPDX-FileCopyrightText is required",
                )
            )
        raw_precedence = table.get("precedence", "closest")
        precedence = _as_nonempty_str(raw_precedence)
        if precedence is None or precedence not in VALID_PRECEDENCES:
            findings.append(
                AuditFinding(
                    "invalid_precedence",
                    "reuse_toml",
                    rel,
                    f"annotations[{idx}].precedence must be one of {sorted(VALID_PRECEDENCES)}",
                )
            )
            precedence = "closest"

        comment = _as_nonempty_str(table.get("SPDX-FileComment"))
        if license_id is not None and license_id != EXPECTED_CODE_LICENSE and comment is None:
            findings.append(
                AuditFinding(
                    "missing_external_license_provenance_comment",
                    "reuse_toml",
                    rel,
                    (
                        f"annotations[{idx}] uses non-{EXPECTED_CODE_LICENSE} identifier "
                        f"{license_id!r} without an explicit SPDX-FileComment provenance notice"
                    ),
                )
            )

        if patterns is not None and license_id is not None and copyright_texts is not None:
            validated.append(
                ReuseAnnotation(
                    index=idx,
                    patterns=patterns,
                    license_id=license_id,
                    copyright_texts=copyright_texts,
                    precedence=precedence,
                    comment=comment,
                )
            )

    summary = {
        "path": rel,
        "exists": True,
        "sha256": digest,
        "version": version_val if type(version_val) is int else None,
        "annotation_count": len(validated),
        "spdx_identifiers": sorted({item.license_id for item in validated}),
    }
    return summary, validated


def _audit_license_files(repo_root: Path, findings: list[AuditFinding]) -> dict[str, Any]:
    root_license = repo_root / "LICENSE"
    licenses_apache = repo_root / "LICENSES" / "Apache-2.0.txt"

    root_bytes: bytes | None = None
    apache_bytes: bytes | None = None

    if root_license.is_file():
        root_bytes = root_license.read_bytes()
    else:
        findings.append(
            AuditFinding("missing_root_license", "license_files", "LICENSE", "root LICENSE missing")
        )

    if licenses_apache.is_file():
        apache_bytes = licenses_apache.read_bytes()
    else:
        findings.append(
            AuditFinding(
                "missing_licenses_apache_text",
                "license_files",
                "LICENSES/Apache-2.0.txt",
                "LICENSES/Apache-2.0.txt missing",
            )
        )

    byte_identical = (
        root_bytes is not None and apache_bytes is not None and root_bytes == apache_bytes
    )
    if root_bytes is not None and apache_bytes is not None and not byte_identical:
        findings.append(
            AuditFinding(
                "licenses_apache_mismatch",
                "license_files",
                "LICENSES/Apache-2.0.txt",
                "LICENSES/Apache-2.0.txt is not byte-identical to root LICENSE",
            )
        )

    return {
        "root_license_path": "LICENSE",
        "root_license_exists": root_bytes is not None,
        "root_license_bytes": len(root_bytes) if root_bytes is not None else None,
        "root_license_sha256": _sha256_bytes(root_bytes) if root_bytes is not None else None,
        "licenses_apache_path": "LICENSES/Apache-2.0.txt",
        "licenses_apache_exists": apache_bytes is not None,
        "licenses_apache_bytes": len(apache_bytes) if apache_bytes is not None else None,
        "licenses_apache_sha256": _sha256_bytes(apache_bytes) if apache_bytes is not None else None,
        "byte_identical": byte_identical,
    }


def _iter_regular_files(base_dir: Path, repo_root: Path) -> list[str]:
    if not base_dir.is_dir():
        return []
    result: list[str] = []
    for candidate in sorted(base_dir.rglob("*")):
        if candidate.is_symlink() or not candidate.is_file():
            continue
        if "__pycache__" in candidate.parts or candidate.suffix in {".pyc", ".license"}:
            continue
        result.append(candidate.relative_to(repo_root).as_posix())
    return result


def _audit_rights_boundary(
    repo_root: Path,
    compiled: list[tuple[ReuseAnnotation, tuple[re.Pattern[str], ...]]],
    findings: list[AuditFinding],
) -> dict[str, Any]:
    hgnc_resolved = _resolve_license(repo_root, HGNC_REL_PATH, compiled)
    if hgnc_resolved != HGNC_EXPECTED_LICENSE:
        findings.append(
            AuditFinding(
                "rights_conflation_hgnc",
                "rights_boundary",
                HGNC_REL_PATH,
                f"expected {HGNC_EXPECTED_LICENSE}, resolved {hgnc_resolved!r}",
            )
        )

    crosswalk_resolved = _resolve_license(repo_root, CROSSWALK_REL_PATH, compiled)
    if crosswalk_resolved != CROSSWALK_EXPECTED_LICENSE:
        findings.append(
            AuditFinding(
                "rights_conflation_disease_crosswalk",
                "rights_boundary",
                CROSSWALK_REL_PATH,
                f"expected {CROSSWALK_EXPECTED_LICENSE}, resolved {crosswalk_resolved!r}",
            )
        )

    releases_probe_resolved = _resolve_license(repo_root, RELEASES_PROBE_PATH, compiled)
    if releases_probe_resolved is None:
        findings.append(
            AuditFinding(
                "uncovered_releases_path",
                "rights_boundary",
                RELEASES_PROBE_PATH,
                "research/releases/** is not covered by any REUSE.toml annotation",
            )
        )
    elif releases_probe_resolved == EXPECTED_CODE_LICENSE:
        findings.append(
            AuditFinding(
                "rights_conflation_releases",
                "rights_boundary",
                RELEASES_PROBE_PATH,
                "research/releases/** must not be mapped to Apache-2.0",
            )
        )

    release_files = _iter_regular_files(repo_root / "research" / "releases", repo_root)
    release_conflations = 0
    release_uncovered = 0
    for rel_file in release_files:
        resolved = _resolve_license(repo_root, rel_file, compiled)
        if resolved is None:
            release_uncovered += 1
            findings.append(
                AuditFinding(
                    "uncovered_releases_path",
                    "rights_boundary",
                    rel_file,
                    "release artifact is not covered by any REUSE.toml annotation",
                )
            )
        elif resolved == EXPECTED_CODE_LICENSE:
            release_conflations += 1
            findings.append(
                AuditFinding(
                    "rights_conflation_releases",
                    "rights_boundary",
                    rel_file,
                    "release artifact must not be mapped to Apache-2.0",
                )
            )

    qual_probe_resolved = _resolve_license(repo_root, QUALIFICATION_PROBE_PATH, compiled)
    if qual_probe_resolved is None:
        findings.append(
            AuditFinding(
                "uncovered_qualification_path",
                "rights_boundary",
                QUALIFICATION_PROBE_PATH,
                "research/qualification/** is not covered by any REUSE.toml annotation",
            )
        )
    elif qual_probe_resolved == EXPECTED_CODE_LICENSE:
        findings.append(
            AuditFinding(
                "rights_conflation_qualification",
                "rights_boundary",
                QUALIFICATION_PROBE_PATH,
                "research/qualification/** must not be mapped to Apache-2.0",
            )
        )

    return {
        "hgnc_gene_references": {
            "path": HGNC_REL_PATH,
            "expected": HGNC_EXPECTED_LICENSE,
            "resolved": hgnc_resolved,
            "passed": hgnc_resolved == HGNC_EXPECTED_LICENSE,
        },
        "initial_disease_crosswalk": {
            "path": CROSSWALK_REL_PATH,
            "expected": CROSSWALK_EXPECTED_LICENSE,
            "resolved": crosswalk_resolved,
            "passed": crosswalk_resolved == CROSSWALK_EXPECTED_LICENSE,
        },
        "releases_probe": {
            "path": RELEASES_PROBE_PATH,
            "resolved": releases_probe_resolved,
            "not_apache_2_0": (
                releases_probe_resolved is not None
                and releases_probe_resolved != EXPECTED_CODE_LICENSE
            ),
        },
        "releases_files_checked": len(release_files),
        "releases_apache_conflations": release_conflations,
        "releases_uncovered": release_uncovered,
        "qualification_probe": {
            "path": QUALIFICATION_PROBE_PATH,
            "resolved": qual_probe_resolved,
            "not_apache_2_0": (
                qual_probe_resolved is not None and qual_probe_resolved != EXPECTED_CODE_LICENSE
            ),
        },
    }


def _audit_code_coverage(
    repo_root: Path,
    compiled: list[tuple[ReuseAnnotation, tuple[re.Pattern[str], ...]]],
    findings: list[AuditFinding],
) -> dict[str, Any]:
    script_files = _iter_regular_files(repo_root / "scripts", repo_root)
    workflow_files = _iter_regular_files(repo_root / ".github" / "workflows", repo_root)

    def _check_group(rel_paths: list[str], scope_label: str) -> tuple[int, int, int, int]:
        apache_covered = 0
        method_covered = 0
        uncovered = 0
        mismatched = 0
        for rel_file in rel_paths:
            resolved = _resolve_license(repo_root, rel_file, compiled)
            reviewed_method = rel_file in REVIEWED_METH_ENRICHMENT_PATHS
            expected = (
                METH_ENRICHMENT_REFERENCE_LICENSE if reviewed_method else EXPECTED_CODE_LICENSE
            )
            # Neither a companion override nor a broad TOML rule may disguise a
            # different or removed licence notice in this reviewed native source.
            original_notice_matches = not reviewed_method or _extract_spdx_identifiers(
                repo_root / rel_file
            ) == (METH_ENRICHMENT_REFERENCE_LICENSE,)
            if resolved is None:
                uncovered += 1
                findings.append(
                    AuditFinding(
                        "uncovered_code_file",
                        scope_label,
                        rel_file,
                        "code or workflow file is not matched by any REUSE.toml annotation",
                    )
                )
            elif resolved != expected or not original_notice_matches:
                mismatched += 1
                findings.append(
                    AuditFinding(
                        "code_license_mismatch",
                        scope_label,
                        rel_file,
                        f"expected {expected}, resolved {resolved!r}; "
                        f"reviewed original notice matches={original_notice_matches}",
                    )
                )
            elif reviewed_method:
                method_covered += 1
            else:
                apache_covered += 1
        return apache_covered, method_covered, uncovered, mismatched

    scripts_apache, scripts_methods, scripts_uncovered, scripts_mismatched = _check_group(
        script_files, "scripts"
    )
    wf_apache, wf_methods, wf_uncovered, wf_mismatched = _check_group(workflow_files, "workflows")
    total_checked = len(script_files) + len(workflow_files)
    total_apache = scripts_apache + wf_apache
    total_methods = scripts_methods + wf_methods
    total_covered = total_apache + total_methods
    ratio = round(total_covered / total_checked, 6) if total_checked > 0 else 0.0

    return {
        "scripts_files_checked": len(script_files),
        "scripts_apache_covered": scripts_apache,
        "scripts_reviewed_method_covered": scripts_methods,
        "scripts_uncovered": scripts_uncovered,
        "scripts_mismatched": scripts_mismatched,
        "workflow_files_checked": len(workflow_files),
        "workflow_apache_covered": wf_apache,
        "workflow_uncovered": wf_uncovered,
        "workflow_mismatched": wf_mismatched,
        "total_code_files_checked": total_checked,
        "total_code_files_apache_covered": total_apache,
        "total_code_files_reviewed_method_covered": total_methods,
        "total_code_files_covered": total_covered,
        "code_coverage_ratio": ratio,
    }


def audit_repository(repo_root: Path) -> dict[str, Any]:
    """Execute the deterministic offline REUSE 3.3 / SPDX rights audit."""
    findings: list[AuditFinding] = []
    reuse_summary, annotations = _parse_reuse_toml(repo_root, findings)
    compiled = [(ann, tuple(_glob_to_regex(pat) for pat in ann.patterns)) for ann in annotations]
    license_summary = _audit_license_files(repo_root, findings)
    rights_summary = _audit_rights_boundary(repo_root, compiled, findings)
    coverage_summary = _audit_code_coverage(repo_root, compiled, findings)

    finding_codes = Counter(item.code for item in findings)
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "milestones": list(MILESTONES),
        "promotes_a04_a06": False,
        "admits_real_cohorts": False,
        "all_checks_passed": len(findings) == 0,
        "reuse_toml": reuse_summary,
        "license_files": license_summary,
        "rights_boundary_checks": rights_summary,
        "coverage_summary": coverage_summary,
        "counts": {
            "annotation_count": reuse_summary["annotation_count"],
            "finding_count": len(findings),
            "findings_by_code": dict(sorted(finding_codes.items())),
        },
        "findings": [item.to_dict() for item in findings],
    }


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _make_valid_fixture(root: Path) -> None:
    license_text = "Apache License\nVersion 2.0, January 2004\n"
    _write_text(root / "LICENSE", license_text)
    _write_text(root / "LICENSES" / "Apache-2.0.txt", license_text)
    _write_text(
        root / "REUSE.toml",
        (
            "version = 1\n\n"
            "[[annotations]]\n"
            'path = ["scripts/**", ".github/workflows/**"]\n'
            'precedence = "closest"\n'
            'SPDX-FileCopyrightText = "Rare Venomics contributors"\n'
            'SPDX-License-Identifier = "Apache-2.0"\n\n'
            "[[annotations]]\n"
            f'path = "{HGNC_REL_PATH}"\n'
            'precedence = "toml"\n'
            'SPDX-FileCopyrightText = "HGNC"\n'
            f'SPDX-License-Identifier = "{HGNC_EXPECTED_LICENSE}"\n'
            'SPDX-FileComment = "HGNC CC0-1.0 notice."\n\n'
            "[[annotations]]\n"
            f'path = "{CROSSWALK_REL_PATH}"\n'
            'precedence = "toml"\n'
            'SPDX-FileCopyrightText = "MONDO"\n'
            f'SPDX-License-Identifier = "{CROSSWALK_EXPECTED_LICENSE}"\n'
            'SPDX-FileComment = "MONDO CC-BY-4.0 notice."\n\n'
            "[[annotations]]\n"
            'path = ["research/releases/**", "research/qualification/**"]\n'
            'precedence = "toml"\n'
            'SPDX-FileCopyrightText = "Source-specific"\n'
            'SPDX-License-Identifier = "LicenseRef-SourceSpecific"\n'
            'SPDX-FileComment = "Retains per-release source terms."\n'
        ),
    )
    _write_text(root / "scripts" / "example.py", "# SPDX-License-Identifier: Apache-2.0\n")
    _write_text(root / ".github" / "workflows" / "gate.yml", "name: Gate\n")
    _write_text(root / HGNC_REL_PATH, "{}\n")
    _write_text(root / CROSSWALK_REL_PATH, "id\tlabel\n")
    _write_text(root / "research" / "releases" / "r1" / "manifest.json", "{}\n")
    _write_text(root / "research" / "qualification" / "q1" / "README.md", "# Q1\n")


def run_verify_controls() -> dict[str, Any]:
    """Execute deterministic positive and negative controls in isolated temp directories."""
    controls: list[dict[str, Any]] = []

    def _record(name: str, passed: bool, expected: str, observed: list[str]) -> None:
        controls.append(
            {
                "name": name,
                "passed": passed,
                "expected": expected,
                "observed_finding_codes": observed,
            }
        )

    # 1. Positive control: valid synthetic repository.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _make_valid_fixture(root)
        report = audit_repository(root)
        codes = sorted({item["code"] for item in report["findings"]})
        _record("positive_valid_repo", report["all_checks_passed"], "0 findings", codes)

    # 2. Negative control: missing REUSE.toml.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _make_valid_fixture(root)
        (root / "REUSE.toml").unlink()
        report = audit_repository(root)
        codes = sorted({item["code"] for item in report["findings"]})
        _record(
            "negative_missing_reuse_toml",
            "missing_reuse_toml" in codes,
            "missing_reuse_toml",
            codes,
        )

    # 3. Negative control: wrong REUSE.toml version.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _make_valid_fixture(root)
        original = (root / "REUSE.toml").read_text(encoding="utf-8")
        _write_text(root / "REUSE.toml", original.replace("version = 1", "version = 2", 1))
        report = audit_repository(root)
        codes = sorted({item["code"] for item in report["findings"]})
        _record(
            "negative_wrong_version",
            "invalid_reuse_version" in codes,
            "invalid_reuse_version",
            codes,
        )

    # 4. Negative control: Apache-2.0 conflation on research/releases/**.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _make_valid_fixture(root)
        original = (root / "REUSE.toml").read_text(encoding="utf-8")
        _write_text(
            root / "REUSE.toml",
            original.replace(
                'SPDX-License-Identifier = "LicenseRef-SourceSpecific"',
                'SPDX-License-Identifier = "Apache-2.0"',
            ),
        )
        report = audit_repository(root)
        codes = sorted({item["code"] for item in report["findings"]})
        _record(
            "negative_apache_conflation_releases",
            "rights_conflation_releases" in codes,
            "rights_conflation_releases",
            codes,
        )

    # 5. Negative control: mismatched LICENSES/Apache-2.0.txt.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _make_valid_fixture(root)
        _write_text(root / "LICENSES" / "Apache-2.0.txt", "Altered license text\n")
        report = audit_repository(root)
        codes = sorted({item["code"] for item in report["findings"]})
        _record(
            "negative_mismatched_licenses_apache",
            "licenses_apache_mismatch" in codes,
            "licenses_apache_mismatch",
            codes,
        )

    # 6. Negative control: uncovered script file.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _make_valid_fixture(root)
        original = (root / "REUSE.toml").read_text(encoding="utf-8")
        _write_text(root / "REUSE.toml", original.replace("scripts/**", "scripts/example.py", 1))
        _write_text(root / "scripts" / "uncovered.py", "print('uncovered')\n")
        report = audit_repository(root)
        codes = sorted({item["code"] for item in report["findings"]})
        _record(
            "negative_uncovered_script_file",
            "uncovered_code_file" in codes,
            "uncovered_code_file",
            codes,
        )

    # 7. Negative control: embedded MIT SPDX notice under `closest` precedence.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _make_valid_fixture(root)
        _write_text(root / "scripts" / "mit_override.py", "# SPDX-License-Identifier: MIT\n")
        report = audit_repository(root)
        codes = sorted({item["code"] for item in report["findings"]})
        _record(
            "negative_embedded_spdx_closest_override",
            "code_license_mismatch" in codes,
            "code_license_mismatch",
            codes,
        )

    all_passed = all(bool(item["passed"]) for item in controls)
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "milestones": list(MILESTONES),
        "promotes_a04_a06": False,
        "all_controls_passed": all_passed,
        "control_count": len(controls),
        "passed_count": sum(1 for item in controls if item["passed"]),
        "controls": controls,
    }


def _dump_strict_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _emit_json(payload: dict[str, Any], output: Path | None) -> None:
    rendered = _dump_strict_json(payload)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline REUSE 3.3 / SPDX per-file rights mapping auditor."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser(
        "audit-repo",
        help="Audit REUSE.toml, LICENSES/Apache-2.0.txt, rights boundaries, and code coverage.",
    )
    audit_parser.add_argument("--repo-root", type=Path, required=True)
    audit_parser.add_argument("--output", type=Path, default=None)
    audit_parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero when any audit finding is reported.",
    )

    controls_parser = subparsers.add_parser(
        "verify-controls",
        help="Run deterministic positive and negative synthetic controls.",
    )
    controls_parser.add_argument("--output", type=Path, default=None)

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.command == "audit-repo":
        report = audit_repository(cast(Path, args.repo_root))
        _emit_json(report, cast(Path | None, args.output))
        if bool(args.check) and not report["all_checks_passed"]:
            return 1
        return 0

    controls_report = run_verify_controls()
    _emit_json(controls_report, cast(Path | None, args.output))
    return 0 if controls_report["all_controls_passed"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
