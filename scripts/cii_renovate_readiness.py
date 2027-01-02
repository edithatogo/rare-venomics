#!/usr/bin/env python3
"""Offline OpenSSF Best Practices (CII) auditor and Renovate Issue #18 triage evaluator."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from a02_supply_chain_audit import CARGO_SEMVER_RE, MAX_VERSION_LENGTH, classify_uses_scalar

SCHEMA_VERSION = 1
REPOSITORY = "edithatogo/rare-venomics"
REPOSITORY_URL = "https://github.com/edithatogo/rare-venomics"
ISSUE_18_NUMBER = 18
ISSUE_18_URL = f"{REPOSITORY_URL}/issues/{ISSUE_18_NUMBER}"
ISSUE_18_OBSERVED_AT = "2026-12-15T07:18:21Z"
DEFAULT_OBSERVED_DATE = "2026-12-15"

CII_ARTIFACT_NAME = "cii-best-practices-evidence.json"
TRIAGE_ARTIFACT_NAME = "renovate-triage.json"
README_ARTIFACT_NAME = "README.md"

COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
ACTION_USES_RE = re.compile(r"^[ \t]*-?[ \t]*uses:[ \t]*([^\s#]+)")
SELF_WORKFLOW_RE = re.compile(r"\$/\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml")
RUNS_ON_RE = re.compile(r"^[ \t]*runs-on:[ \t]*([^\s#]+)")
UV_VERSION_LINE_RE = re.compile(r"^[ \t]+version:[ \t]*['\"]?([0-9.]+)['\"]?[ \t]*(?:#.*)?$")
DASHBOARD_SECTIONS: dict[str, tuple[str, str | None]] = {
    "pending approval": ("pending_approval", "approve"),
    "awaiting schedule": ("awaiting_schedule", "unschedule"),
    "pending status checks": ("pending_status_checks", "unpend"),
    "pr edited (blocked)": ("pr_edited_blocked", "rebase"),
    "detected dependencies": ("detected_dependencies", None),
}
DASHBOARD_ITEM_RE = re.compile(
    r"^[ \t]*-[ \t]*\[[ xX]\][ \t]*<!--[ \t]*([a-z-]+)-branch=([^\s>]+)[ \t]*-->[ \t]*(.+?)[ \t]*$"
)
TITLE_UPDATE_RE = re.compile(
    r"(?:(?:chore|fix)\(deps\):[ \t]*)?update[ \t]+(?:dependency[ \t]+)?"
    r"(?P<pkg>[A-Za-z0-9_./-]+)(?:[ \t]+action)?[ \t]+to[ \t]+v?(?P<target>[0-9][0-9A-Za-z._-]*)",
    re.IGNORECASE | re.ASCII,
)
RUST_CRATE_UPDATE_RE = re.compile(
    r"update rust crate ([A-Za-z0-9_-]+) to v([0-9]+\.[0-9]+\.[0-9]+)", re.IGNORECASE | re.ASCII
)
DETAILS_FILE_RE = re.compile(r"^<details><summary>([^<]+)\(\d+\)</summary>[ \t]*$")
DETECTED_DEP_RE = re.compile(
    r"^[ \t]*-[ \t]*`(?P<pkg>[A-Za-z0-9_./-]+)[ \t]+(?P<cur>[^`]+?)`(?:[ \t]*→[ \t]*\[Updates:[ \t]*`(?P<upd>[^`]+)`\])?"
)
REQ_PIN_RE = re.compile(r"^([A-Za-z0-9_.-]+)==([0-9][0-9A-Za-z._-]*)", re.M)
PEP508_PIN_RE = re.compile(
    r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?[ \t]*==[ \t]*([0-9][0-9A-Za-z._-]*)$"
)
VERSION_TUPLE_RE = re.compile(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?")

FIXED_AUDIT_PATHS: tuple[str, ...] = (
    "SECURITY.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "CITATION.cff",
    "codemeta.json",
    "pyproject.toml",
    "tools/hf-release/pyproject.toml",
    "security-insights.yml",
    "AGENTS.md",
)

OS_RUNNER_PACKAGES = frozenset({"ubuntu", "macos", "windows"})
CI_ACTION_PREFIXES = (
    "actions/",
    "anchore/",
    "astral-sh/",
    "codecov/",
    "github/",
    "ossf/",
    "step-security/",
    "zizmorcore/",
)
DEV_LINTER_PACKAGES = frozenset({"ruff", "pyright", "coverage", "pip-audit"})
MAJOR_PY313_WATCH_PACKAGES = frozenset({"diff-cover"})

CATEGORY_SHORT_CODES: dict[str, str] = {
    "major_os_runner": "os",
    "major_python_dep": "py",
    "cargo_dependency": "cargo",
    "minor_patch_tool": "tool",
    "pinned_ci_action": "ci",
    "unresolved_update": "review",
}
DISPOSITION_SHORT_CODES: dict[str, str] = {
    "held_pinned_contract": "hold",
    "held_dashboard_review": "hold",
    "safe_minor_candidate": "safe",
    "staged_major_test_required": "stage",
}

# Source-bound Issue #18 Dependency Dashboard excerpt observed at 2026-12-15T07:18:21Z.
BUNDLED_ISSUE_18_DASHBOARD = """## Pending Approval

The following branches are pending approval. To create them, click on a checkbox below.

 - [ ] <!-- approve-branch=renovate/reviewed-molecular-source-workflow -->chore(deps): update dependency astral-sh/uv to v0.13.15
 - [ ] <!-- approve-branch=renovate/backoff-2.x -->chore(deps): update dependency backoff to v2
 - [ ] <!-- approve-branch=renovate/click-8.x -->chore(deps): update dependency click to v8
 - [ ] <!-- approve-branch=renovate/diff-cover-12.x -->chore(deps): update dependency diff-cover to v12
 - [ ] <!-- approve-branch=renovate/major-github-actions -->chore(deps): update dependency ubuntu to v26
 - [ ] <!-- approve-branch=renovate/major-reviewed-molecular-source-workflow -->chore(deps): update dependency ubuntu to v26
 - [ ] <!-- approve-branch=renovate/major-reviewed-v01-publication-workflow -->chore(deps): update dependency ubuntu to v26
 - [ ] <!-- approve-all-pending-prs -->Create all pending approval PRs at once

## Awaiting Schedule

The following updates are awaiting their schedule. To get an update now, click on a checkbox below.

 - [ ] <!-- unschedule-branch=renovate/urllib3-2.x -->chore(deps): update dependency urllib3 to v2.8.1
 - [ ] <!-- unschedule-branch=renovate/github-actions -->chore(deps): update github/codeql-action action to v4.39.7
 - [ ] <!-- unschedule-branch=renovate/docutils-0.x -->chore(deps): update dependency docutils to v0.23.1
 - [ ] <!-- unschedule-branch=renovate/idna-3.x -->chore(deps): update dependency idna to v3.22
 - [ ] <!-- unschedule-branch=renovate/ruamel.yaml-0.x -->chore(deps): update dependency ruamel.yaml to v0.19.1
 - [ ] <!-- unschedule-branch=renovate/ruff-0.x -->chore(deps): update dependency ruff to v0.17.7
 - [ ] <!-- unschedule-branch=renovate/voluptuous-0.x -->chore(deps): update dependency voluptuous to v0.16.0
 - [ ] <!-- unschedule-branch=renovate/rust-1.x -->chore(deps): update rust to v1.100.1
 - [ ] <!-- unschedule-branch=renovate/huggingface-hub-2.x -->fix(deps): update dependency huggingface-hub to v2.7.0
 - [ ] <!-- create-all-awaiting-schedule-prs -->Create all awaiting schedule PRs at once

## Detected Dependencies

<details><summary>.github/workflows/ci.yml (1)</summary>

 - `ubuntu 24.04` → [Updates: `26.04`]

</details>

<details><summary>.github/workflows/molecular-source.yml (2)</summary>

 - `ubuntu 24.04` → [Updates: `26.04`]
 - `astral-sh/uv 0.13.9` → [Updates: `0.13.15`]

</details>

<details><summary>.github/workflows/publish-v01-public-metadata.yml (1)</summary>

 - `ubuntu 24.04` → [Updates: `26.04`]

</details>

<details><summary>.github/workflows/repository-assurance.yml (2)</summary>

 - `github/codeql-action v4.39.6@819595899d1cfe1cc8699600736abce75d59edb3` → [Updates: `v4.39.7`]
 - `ubuntu 24.04` → [Updates: `26.04`]

</details>

<details><summary>.github/workflows/scorecard.yml (1)</summary>

 - `github/codeql-action v4.39.6@819595899d1cfe1cc8699600736abce75d59edb3` → [Updates: `v4.39.7`]

</details>

<details><summary>tools/hf-release/pyproject.toml (4)</summary>

 - `python >=3.11`
 - `huggingface-hub ==2.4.0` → [Updates: `==2.7.0`]
 - `diff-cover ==11.0.5` → [Updates: `==12.0.0`]
 - `ruff ==0.15.13` → [Updates: `==0.17.7`]

</details>

<details><summary>tools/assurance-fair/requirements.txt (7)</summary>

 - `backoff ==1.11.1` → [Updates: `==2.2.1`]
 - `click ==7.1.2` → [Updates: `==8.5.1`]
 - `docutils ==0.16` → [Updates: `==0.23.1`]
 - `idna ==3.21` → [Updates: `==3.22`]
 - `ruamel.yaml ==0.16.13` → [Updates: `==0.19.1`]
 - `urllib3 ==2.8.0` → [Updates: `==2.8.1`]
 - `voluptuous ==0.11.7` → [Updates: `==0.16.0`]

</details>

<details><summary>rust-toolchain.toml (1)</summary>

 - `rust 1.95.0` → [Updates: `1.100.1`]

</details>
"""


@dataclass(frozen=True)
class FileAuditRecord:
    """Read-only digest and presence metadata for one repository file."""

    path: str
    exists: bool
    size_bytes: int | None
    sha256: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "exists": self.exists,
            "path": self.path,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
        }


@dataclass(frozen=True)
class RenovateCandidate:
    """One branch proposal from a recognized Issue #18 section."""

    section: str
    branch: str
    title: str
    package: str
    target_version: str
    current_version: str | None
    source_files: tuple[str, ...]
    possible_sources: tuple[tuple[str, str, str], ...] = ()


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _verify_git_commit(repo_root: Path, sha: str) -> str:
    try:
        output = subprocess.check_output(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{sha}^{{commit}}"],
            cwd=repo_root,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=30,
        ).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            f"source_revision is not a reachable Git commit in {repo_root}: {sha!r}"
        ) from exc
    if output != sha:
        raise ValueError(
            f"source_revision resolved to unexpected commit {output!r} (expected {sha!r})"
        )
    return output


def _load_git_tree_blobs(repo_root: Path, sha: str) -> dict[str, str]:
    raw = subprocess.check_output(
        ["git", "ls-tree", "-r", "-z", sha],
        cwd=repo_root,
        stderr=subprocess.DEVNULL,
        timeout=30,
    )
    blobs: dict[str, str] = {}
    for entry in raw.split(b"\x00"):
        if not entry:
            continue
        meta, sep, path_bytes = entry.partition(b"\t")
        if not sep:
            continue
        parts = meta.decode("ascii", errors="strict").split(" ")
        if len(parts) == 3 and parts[1] == "blob" and parts[0] in {"100644", "100755"}:
            blobs[path_bytes.decode("utf-8", errors="surrogateescape")] = parts[2]
    return blobs


def _read_head_revision(repo_root: Path) -> str:
    try:
        output = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=30,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return "untracked-local-tree"
    if COMMIT_SHA_RE.fullmatch(output):
        return output
    return "untracked-local-tree"


def _is_working_tree_dirty(repo_root: Path) -> bool:
    try:
        output = subprocess.check_output(
            ["git", "status", "--porcelain"],
            cwd=repo_root,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return True
    return bool(output.strip())


class _TreeReader:
    """Read-only accessor for either an immutable Git commit tree or a working tree."""

    def __init__(
        self,
        repo_root: Path,
        *,
        source_revision: str,
        audit_scope: str,
        git_blobs: dict[str, str] | None = None,
    ) -> None:
        self.repo_root = repo_root
        self.source_revision = source_revision
        self.audit_scope = audit_scope
        self._git_blobs = git_blobs
        self._blob_cache: dict[str, bytes] = {}

    @classmethod
    def open(cls, repo_root: Path, explicit_revision: str | None) -> _TreeReader:
        root = repo_root.resolve()
        if explicit_revision is not None:
            if COMMIT_SHA_RE.fullmatch(explicit_revision) is None:
                raise ValueError(
                    f"source_revision must be a 40-char lowercase Git SHA: {explicit_revision!r}"
                )
            resolved = _verify_git_commit(root, explicit_revision)
            blobs = _load_git_tree_blobs(root, resolved)
            return cls(
                root,
                source_revision=resolved,
                audit_scope="git_commit_tree",
                git_blobs=blobs,
            )

        head_rev = _read_head_revision(root)
        if head_rev == "untracked-local-tree":
            scope = "untracked_working_tree"
        else:
            scope = "working_tree_dirty" if _is_working_tree_dirty(root) else "working_tree_clean"
        return cls(
            root,
            source_revision=head_rev,
            audit_scope=scope,
            git_blobs=None,
        )

    def read_bytes(self, rel_path: str) -> bytes | None:
        if self._git_blobs is not None:
            blob_sha = self._git_blobs.get(rel_path)
            if blob_sha is None:
                return None
            cached = self._blob_cache.get(rel_path)
            if cached is not None:
                return cached
            raw = subprocess.check_output(
                ["git", "cat-file", "blob", blob_sha],
                cwd=self.repo_root,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            self._blob_cache[rel_path] = raw
            return raw
        target = self.repo_root / rel_path
        if target.is_symlink() or not target.is_file():
            return None
        return target.read_bytes()

    def read_text(self, rel_path: str) -> str | None:
        raw = self.read_bytes(rel_path)
        if raw is None:
            return None
        return raw.decode("utf-8", errors="replace")

    def audit_file(self, rel_path: str) -> FileAuditRecord:
        raw = self.read_bytes(rel_path)
        if raw is None:
            return FileAuditRecord(path=rel_path, exists=False, size_bytes=None, sha256=None)
        return FileAuditRecord(
            path=rel_path,
            exists=True,
            size_bytes=len(raw),
            sha256=_sha256_bytes(raw),
        )

    def list_regular_files(
        self,
        rel_dir: str,
        *,
        prefix: str = "",
        suffix: str = "",
    ) -> list[str]:
        if self._git_blobs is not None:
            dir_prefix = f"{rel_dir}/"
            matched: list[str] = []
            for path in self._git_blobs:
                if not path.startswith(dir_prefix):
                    continue
                name = path[len(dir_prefix) :]
                if "/" not in name and name.startswith(prefix) and name.endswith(suffix):
                    matched.append(path)
            return sorted(matched)
        directory = self.repo_root / rel_dir
        if not directory.is_dir() or directory.is_symlink():
            return []
        matched = []
        for entry in sorted(directory.iterdir()):
            if entry.is_symlink() or not entry.is_file():
                continue
            if entry.name.startswith(prefix) and entry.name.endswith(suffix):
                matched.append(entry.relative_to(self.repo_root).as_posix())
        return matched


def _parse_toml(reader: _TreeReader, rel_path: str) -> dict[str, Any] | None:
    text = reader.read_text(rel_path)
    if text is None:
        return None
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None


def _parse_json_object(reader: _TreeReader, rel_path: str) -> dict[str, Any] | None:
    text = reader.read_text(rel_path)
    if text is None:
        return None
    try:
        parsed: object = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None
    return cast(dict[str, Any], parsed)


def _validate_observed_date(observed_date: str) -> str:
    if DATE_RE.fullmatch(observed_date) is None:
        raise ValueError(f"observed_date must be YYYY-MM-DD: {observed_date!r}")
    return observed_date


def _parse_version_tuple(raw: str | None) -> tuple[int, int, int] | None:
    if raw is None:
        return None
    cleaned = raw.strip().lstrip("v=").split("@", 1)[0]
    match = VERSION_TUPLE_RE.search(cleaned)
    if match is None:
        return None
    major = int(match.group(1))
    minor = int(match.group(2)) if match.group(2) is not None else 0
    patch = int(match.group(3)) if match.group(3) is not None else 0
    return (major, minor, patch)


def _extract_uv_versions(text: str) -> list[str]:
    """Extract pinned astral-sh/setup-uv versions via a linear single-pass scan."""
    versions: list[str] = []
    in_uv_step = False
    step_key_indent = 0
    in_with = False
    with_indent = 0

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))

        if in_uv_step:
            if indent < step_key_indent or (indent == step_key_indent and stripped.startswith("-")):
                in_uv_step = False
                in_with = False
            elif not in_with:
                if stripped == "with:":
                    in_with = True
                    with_indent = indent
                continue
            elif indent <= with_indent:
                in_with = False
            else:
                version_match = UV_VERSION_LINE_RE.match(line)
                if version_match is not None:
                    versions.append(version_match.group(1))
                    in_uv_step = False
                    in_with = False
                continue

        uses_match = ACTION_USES_RE.match(line)
        if uses_match is not None:
            action_ref = uses_match.group(1).strip("'\"")
            if action_ref.startswith("astral-sh/setup-uv@"):
                in_uv_step = True
                step_key_indent = line.find("uses:")
                in_with = False

    return versions


def _inspect_workflows(reader: _TreeReader) -> dict[str, Any]:
    workflow_files = reader.list_regular_files(".github/workflows", suffix=".yml")
    pinned_uses = 0
    unpinned_uses: list[dict[str, Any]] = []
    local_uses = 0
    runner_counts: Counter[str] = Counter()
    uv_versions: dict[str, list[str]] = {}
    codeql_workflows: list[str] = []
    codeql_bundle_pinned = False
    sast_tools: set[str] = set()
    automated_test_workflows: list[str] = []

    for rel_path in workflow_files:
        text = reader.read_text(rel_path)
        if text is None:
            continue

        for lineno, line in enumerate(text.splitlines(), 1):
            uses_match = ACTION_USES_RE.match(line)
            if uses_match is not None:
                action_ref, is_external, is_pinned = classify_uses_scalar(
                    line[uses_match.start(1) :]
                )
                if action_ref.startswith("$") and SELF_WORKFLOW_RE.fullmatch(action_ref) is None:
                    is_external, is_pinned = True, False
                if not is_external:
                    local_uses += 1
                elif is_pinned:
                    pinned_uses += 1
                else:
                    unpinned_uses.append({"file": rel_path, "line": lineno, "ref": action_ref})
            runner_match = RUNS_ON_RE.match(line)
            if runner_match is not None:
                runner_counts[runner_match.group(1).strip("'\"")] += 1

        for uv_version in _extract_uv_versions(text):
            uv_versions.setdefault(uv_version, []).append(rel_path)

        if "github/codeql-action" in text:
            codeql_workflows.append(rel_path)
        if "codeql-bundle-" in text and "sha256sum --check" in text:
            codeql_bundle_pinned = True

        for marker, tool_name in (
            ("github/codeql-action", "codeql"),
            ("zizmorcore/zizmor-action", "zizmor"),
            ("reusable-opengrep-sast", "opengrep"),
            ("ossf/scorecard-action", "scorecard"),
            ("actions/dependency-review-action", "dependency-review"),
            ("step-security/harden-runner", "harden-runner"),
            ("grype-scan", "grype"),
            ("pip_audit", "pip-audit"),
        ):
            if marker in text:
                sast_tools.add(tool_name)

        if "scripts/verify.py" in text or "scripts/hooks.py" in text or "unittest" in text:
            automated_test_workflows.append(rel_path)

    return {
        "automated_test_workflows": sorted(automated_test_workflows),
        "codeql_bundle_pinned": codeql_bundle_pinned,
        "codeql_workflows": sorted(codeql_workflows),
        "external_uses_pinned": pinned_uses,
        "external_uses_unpinned": unpinned_uses,
        "local_uses": local_uses,
        "runner_counts": dict(sorted(runner_counts.items())),
        "sast_tools_detected": sorted(sast_tools),
        "uv_versions": {key: sorted(val) for key, val in sorted(uv_versions.items())},
        "workflow_count": len(workflow_files),
        "workflow_files": workflow_files,
    }


def _detect_osi_license(license_text: str | None) -> str | None:
    if license_text is None:
        return None
    if "Apache License" in license_text and "Version 2.0" in license_text:
        return "Apache-2.0"
    if (
        "MIT License" in license_text
        and "Permission is hereby granted, free of charge" in license_text
    ):
        return "MIT"
    if "GNU GENERAL PUBLIC LICENSE" in license_text and "Version 3" in license_text:
        return "GPL-3.0"
    return None


def _extract_yaml_scalar(text: str | None, key: str) -> str | None:
    if text is None:
        return None
    match = re.search(
        rf"^[ \t]*{re.escape(key)}:[ \t]*['\"]?([^'\"\n#]+?)['\"]?[ \t]*$",
        text,
        re.M,
    )
    return match.group(1).strip() if match is not None else None


def _extract_hf_pins(hf_toml: dict[str, Any] | None) -> dict[str, str]:
    pins: dict[str, str] = {}
    if hf_toml is None:
        return pins
    project = cast(dict[str, Any], hf_toml.get("project", {}))
    deps = cast(list[str], project.get("dependencies", []))
    dep_groups = cast(dict[str, Any], hf_toml.get("dependency-groups", {}))
    dev_deps = cast(list[str], dep_groups.get("dev", []))
    for spec in [*deps, *dev_deps]:
        match = PEP508_PIN_RE.match(spec.strip())
        if match is not None:
            pins[match.group(1).lower()] = match.group(2)
    return pins


def _extract_fair_hash_pins(req_text: str | None) -> tuple[dict[str, str], int]:
    pins: dict[str, str] = {}
    if req_text is None:
        return pins, 0
    hash_count = req_text.count("--hash=sha256:")
    if hash_count == 0:
        return pins, 0
    for match in REQ_PIN_RE.finditer(req_text):
        pins[match.group(1).lower()] = match.group(2)
    return pins, hash_count


def audit_cii_readiness(
    repo_root: Path,
    *,
    source_revision: str | None = None,
    observed_date: str = DEFAULT_OBSERVED_DATE,
) -> dict[str, Any]:
    """Audit repository files (immutable Git commit or working tree) for CII Passing criteria."""
    reader = _TreeReader.open(repo_root, source_revision)
    checked_date = _validate_observed_date(observed_date)

    audited_records: list[FileAuditRecord] = [reader.audit_file(rel) for rel in FIXED_AUDIT_PATHS]
    workflows = _inspect_workflows(reader)
    for workflow_rel in cast(list[str], workflows["workflow_files"]):
        audited_records.append(reader.audit_file(workflow_rel))

    license_text = reader.read_text("LICENSE")
    security_text = reader.read_text("SECURITY.md")
    contributing_text = reader.read_text("CONTRIBUTING.md")
    citation_text = reader.read_text("CITATION.cff")
    codemeta_obj = _parse_json_object(reader, "codemeta.json")
    root_toml = _parse_toml(reader, "pyproject.toml")
    hf_toml = _parse_toml(reader, "tools/hf-release/pyproject.toml")
    insights_text = reader.read_text("security-insights.yml")
    agents_text = reader.read_text("AGENTS.md")
    fair_req_text = reader.read_text("tools/assurance-fair/requirements.txt")

    criteria: list[dict[str, Any]] = []

    # 1. license_osi
    detected_license = _detect_osi_license(license_text)
    citation_license = _extract_yaml_scalar(citation_text, "license")
    insights_license = _extract_yaml_scalar(insights_text, "expression")
    codemeta_license = str(codemeta_obj.get("license", "")) if codemeta_obj is not None else None
    hf_license = (
        str(cast(dict[str, Any], hf_toml.get("project", {})).get("license", ""))
        if hf_toml is not None
        else None
    )
    license_consistent = (
        detected_license is not None
        and citation_license == detected_license
        and insights_license == detected_license
        and codemeta_license is not None
        and detected_license in codemeta_license
        and hf_license == detected_license
    )
    criteria.append(
        {
            "caveats": [
                "Code license applies to original repository code; dataset rights remain separate."
            ],
            "cii_ids": ["floss_license", "floss_license_osi", "license_location"],
            "criterion_id": "license_osi",
            "details": {
                "citation_cff_license": citation_license,
                "codemeta_license": codemeta_license,
                "detected_license_file": detected_license,
                "hf_release_license": hf_license,
                "security_insights_expression": insights_license,
            },
            "evidence_paths": [
                "LICENSE",
                "CITATION.cff",
                "codemeta.json",
                "tools/hf-release/pyproject.toml",
                "security-insights.yml",
            ],
            "status": "evidenced_locally" if license_consistent else "gap_detected",
            "summary": (
                f"OSI-approved {detected_license} license verified consistently across "
                "LICENSE and machine-readable metadata."
                if license_consistent
                else "Missing or inconsistent OSI license declarations across repository metadata."
            ),
        }
    )

    # 2. security_policy
    security_has_reporting = security_text is not None and (
        "Report a vulnerability" in security_text or "vulnerability" in security_text.lower()
    )
    security_has_private_route = security_text is not None and "private" in security_text.lower()
    insights_accepts = _extract_yaml_scalar(insights_text, "reports-accepted") == "true"
    insights_security_policy = _extract_yaml_scalar(insights_text, "security-policy")
    security_ok = (
        security_has_reporting
        and security_has_private_route
        and insights_accepts
        and insights_security_policy is not None
        and insights_security_policy.endswith("SECURITY.md")
    )
    criteria.append(
        {
            "caveats": [
                "Local policy presence does not verify live GitHub UI private reporting "
                "enablement or response-SLA compliance."
            ],
            "cii_ids": ["vulnerability_report_process", "vulnerability_report_private"],
            "criterion_id": "security_policy",
            "details": {
                "has_private_reporting_guidance": security_has_private_route,
                "has_vulnerability_reporting_process": security_has_reporting,
                "security_insights_policy_url": insights_security_policy,
                "security_insights_reports_accepted": insights_accepts,
            },
            "evidence_paths": ["SECURITY.md", "security-insights.yml"],
            "status": "evidenced_locally" if security_ok else "gap_detected",
            "summary": (
                "SECURITY.md and security-insights.yml document vulnerability reporting "
                "and coordinated private disclosure paths."
                if security_ok
                else "Security policy or security-insights.yml reporting metadata is incomplete."
            ),
        }
    )

    # 3. contributing_guide
    contributing_has_verify = (
        contributing_text is not None and "scripts/verify.py" in contributing_text
    )
    contributing_has_issues = (
        contributing_text is not None and "issues" in contributing_text.lower()
    )
    agents_has_work_packages = agents_text is not None and "work package" in agents_text.lower()
    insights_contributing = _extract_yaml_scalar(insights_text, "contributing-guide")
    contributing_ok = (
        contributing_has_verify
        and contributing_has_issues
        and agents_has_work_packages
        and insights_contributing is not None
        and insights_contributing.endswith("CONTRIBUTING.md")
    )
    criteria.append(
        {
            "caveats": [
                "Sole-maintainer governance model does not enforce a second human reviewer."
            ],
            "cii_ids": ["contribution", "contribution_requirements", "bug_reporting_process"],
            "criterion_id": "contributing_guide",
            "details": {
                "agents_documents_work_packages": agents_has_work_packages,
                "contributing_has_issue_process": contributing_has_issues,
                "contributing_has_verification_steps": contributing_has_verify,
                "security_insights_contributing_url": insights_contributing,
            },
            "evidence_paths": ["CONTRIBUTING.md", "AGENTS.md", "security-insights.yml"],
            "status": "evidenced_locally" if contributing_ok else "gap_detected",
            "summary": (
                "CONTRIBUTING.md, AGENTS.md, and security-insights.yml define setup, "
                "verification, issue reporting, and work-package contribution rules."
                if contributing_ok
                else "Contribution or verification guidance is missing required sections."
            ),
        }
    )

    # 4. automated_test_suite
    test_file_count = len(reader.list_regular_files("scripts/tests", prefix="test_", suffix=".py"))
    coverage_config = (
        cast(dict[str, Any], cast(dict[str, Any], root_toml.get("tool", {})).get("coverage", {}))
        if root_toml is not None
        else {}
    )
    branch_coverage_enabled = bool(
        cast(dict[str, Any], coverage_config.get("run", {})).get("branch") is True
    )
    ci_workflow_present = ".github/workflows/ci.yml" in cast(
        list[str], workflows["automated_test_workflows"]
    )
    tests_ok = ci_workflow_present and branch_coverage_enabled and test_file_count > 0
    criteria.append(
        {
            "caveats": [
                "Offline inspection verifies test suite and CI configuration only; live "
                "GitHub Actions pass status requires hosted execution."
            ],
            "cii_ids": ["test", "test_continuous_integration", "test_most"],
            "criterion_id": "automated_test_suite",
            "details": {
                "automated_test_workflows": workflows["automated_test_workflows"],
                "branch_coverage_configured": branch_coverage_enabled,
                "ci_workflow_present": ci_workflow_present,
                "python_test_module_count": test_file_count,
            },
            "evidence_paths": [".github/workflows/ci.yml", "pyproject.toml"],
            "status": "evidenced_locally" if tests_ok else "gap_detected",
            "summary": (
                f"CI workflow, branch coverage configuration, and {test_file_count} "
                "Python test modules detected locally."
                if tests_ok
                else "Automated CI test workflow, branch coverage config, or tests missing."
            ),
        }
    )

    # 5. static_analysis_sast
    tool_section = cast(dict[str, Any], root_toml.get("tool", {})) if root_toml is not None else {}
    ruff_configured = "ruff" in tool_section
    pyright_config = cast(dict[str, Any], tool_section.get("pyright", {}))
    pyright_strict = pyright_config.get("typeCheckingMode") == "strict"
    detected_sast = set(cast(list[str], workflows["sast_tools_detected"]))
    required_sast = {"codeql", "zizmor", "scorecard"}
    sast_ok = ruff_configured and pyright_strict and required_sast <= detected_sast
    criteria.append(
        {
            "caveats": [
                "OpenGrep pilot is scoped to tools/hf-release; static configuration does "
                "not establish zero open findings across all languages."
            ],
            "cii_ids": ["static_analysis", "static_analysis_common_vulnerabilities"],
            "criterion_id": "static_analysis_sast",
            "details": {
                "pyright_strict_configured": pyright_strict,
                "ruff_configured": ruff_configured,
                "sast_tools_in_workflows": sorted(detected_sast),
            },
            "evidence_paths": [
                "pyproject.toml",
                ".github/workflows/ci.yml",
                ".github/workflows/repository-assurance.yml",
                ".github/workflows/scorecard.yml",
            ],
            "status": "evidenced_locally" if sast_ok else "gap_detected",
            "summary": (
                "Ruff, strict Pyright, CodeQL, Zizmor, and Scorecard static analysis "
                "controls are configured in repository files."
                if sast_ok
                else "Required linting, strict type-checking, or workflow SAST tools missing."
            ),
        }
    )

    # 6. dependency_pinning
    hf_pins = _extract_hf_pins(hf_toml)
    hf_project = cast(dict[str, Any], hf_toml.get("project", {})) if hf_toml is not None else {}
    hf_groups = (
        cast(dict[str, Any], hf_toml.get("dependency-groups", {})) if hf_toml is not None else {}
    )
    hf_declared_total = len(cast(list[str], hf_project.get("dependencies", []))) + len(
        cast(list[str], hf_groups.get("dev", []))
    )
    hf_all_exact = hf_declared_total > 0 and len(hf_pins) == hf_declared_total
    fair_pins, fair_hash_count = _extract_fair_hash_pins(fair_req_text)
    unpinned_actions = cast(list[dict[str, Any]], workflows["external_uses_unpinned"])
    actions_all_pinned = int(workflows["external_uses_pinned"]) > 0 and len(unpinned_actions) == 0
    pinning_ok = actions_all_pinned and hf_all_exact
    criteria.append(
        {
            "caveats": [
                "Action SHA pins and exact Python pins are verified locally; upstream "
                "advisory status still requires hosted dependency-review and Grype runs."
            ],
            "cii_ids": ["build_reproducible", "know_vulnerabilities", "dependency_pinning"],
            "criterion_id": "dependency_pinning",
            "details": {
                "external_action_uses_pinned": workflows["external_uses_pinned"],
                "external_action_uses_unpinned_count": len(unpinned_actions),
                "fair_hash_locked_packages": len(fair_pins),
                "fair_sha256_hash_entries": fair_hash_count,
                "hf_release_declared_deps": hf_declared_total,
                "hf_release_exact_pinned_deps": len(hf_pins),
                "uv_versions_in_workflows": workflows["uv_versions"],
            },
            "evidence_paths": [
                "tools/hf-release/pyproject.toml",
                ".github/workflows/ci.yml",
                ".github/workflows/repository-assurance.yml",
            ],
            "status": "evidenced_locally" if pinning_ok else "gap_detected",
            "summary": (
                f"All {workflows['external_uses_pinned']} external workflow action refs "
                f"use 40-char commit SHAs and all {len(hf_pins)} hf-release packages "
                "are exact-pinned."
                if pinning_ok
                else "Unpinned GitHub Actions references or non-exact Python pins detected."
            ),
        }
    )

    # 7. public_version_control
    citation_repo = _extract_yaml_scalar(citation_text, "repository-code")
    codemeta_repo = (
        str(codemeta_obj.get("codeRepository", "")) if codemeta_obj is not None else None
    )
    insights_repo = _extract_yaml_scalar(insights_text, "url")
    vcs_urls = {citation_repo, codemeta_repo}
    vcs_ok = (
        citation_repo is not None
        and citation_repo.startswith("https://")
        and len(vcs_urls) == 1
        and insights_text is not None
        and citation_repo in insights_text
    )
    criteria.append(
        {
            "caveats": [
                "Local metadata URLs confirm declared public GitHub VCS location; live "
                "repository visibility and branch-protection rules are remote settings."
            ],
            "cii_ids": ["repo_public", "repo_track", "repo_distributed", "interact_https"],
            "criterion_id": "public_version_control",
            "details": {
                "citation_cff_repository_code": citation_repo,
                "codemeta_code_repository": codemeta_repo,
                "security_insights_header_url": insights_repo,
            },
            "evidence_paths": ["CITATION.cff", "codemeta.json", "security-insights.yml"],
            "status": "evidenced_locally" if vcs_ok else "gap_detected",
            "summary": (
                f"Public HTTPS Git repository URL ({citation_repo}) matches across "
                "CITATION.cff, codemeta.json, and security-insights.yml."
                if vcs_ok
                else "Public repository URL declarations are missing or inconsistent."
            ),
        }
    )

    # 8. external_cii_badge_registration (NEVER auto-passed offline)
    criteria.append(
        {
            "caveats": [
                "Offline repository inspection cannot query, submit, or verify an "
                "authenticated bestpractices.dev project registration."
            ],
            "cii_ids": ["badge_registration"],
            "criterion_id": "external_cii_badge_registration",
            "details": {
                "automated_verification_possible": False,
                "owner_action": (
                    "Register edithatogo/rare-venomics on https://www.bestpractices.dev, "
                    "submit verified answers mapped to this evidence bundle, and record "
                    "the issued project ID."
                ),
            },
            "evidence_paths": [],
            "status": "manual_owner_action_required",
            "summary": (
                "External OpenSSF Best Practices badge registration requires manual "
                "maintainer authentication and submission on bestpractices.dev."
            ),
        }
    )

    # 9. maintainer_mfa_verification (NEVER auto-passed offline)
    criteria.append(
        {
            "caveats": [
                "GitHub account MFA, passkeys, and recovery readiness are private "
                "account settings unavailable to local repository inspection (OSPS AC-01.01)."
            ],
            "cii_ids": ["authentication_mfa"],
            "criterion_id": "maintainer_mfa_verification",
            "details": {
                "automated_verification_possible": False,
                "owner_action": (
                    "Confirm GitHub account 2FA/passkey enforcement and offline recovery "
                    "codes directly in account security settings without committing secrets."
                ),
            },
            "evidence_paths": ["security-insights.yml"],
            "status": "manual_owner_action_required",
            "summary": (
                "Maintainer MFA enforcement cannot be verified from repository files "
                "and remains an explicit manual owner verification item."
            ),
        }
    )

    status_counts = Counter(str(item["status"]) for item in criteria)
    return {
        "artifact": "openssf_cii_passing_readiness_evidence",
        "audit_scope": reader.audit_scope,
        "audited_files": [record.to_dict() for record in audited_records],
        "criteria": criteria,
        "guarantees": {
            "cii_badge_claimed": False,
            "external_controls_verified": False,
            "fabricated_passes": 0,
            "offline_audit_only": True,
        },
        "observed_date": checked_date,
        "repository": REPOSITORY,
        "schema_version": SCHEMA_VERSION,
        "source_revision": reader.source_revision,
        "summary": {
            "evidenced_locally": status_counts["evidenced_locally"],
            "gap_detected": status_counts["gap_detected"],
            "manual_owner_action_required": status_counts["manual_owner_action_required"],
            "total_criteria": len(criteria),
        },
        "workflow_summary": workflows,
    }


def _cargo_release_target(
    file: str,
    line: str,
    row: re.Match[str],
) -> str | None:
    """Read one literal release comparison, excluding ranges and partial matches."""
    path = Path(file)
    if (
        path.name not in ("Cargo.toml", "Cargo.lock")
        or path.is_absolute()
        or path.as_posix() != file
        or ".." in path.parts
        or "\\" in file
        or ":" in file
        or row.end() != len(line.rstrip())
    ):
        return None

    raw_current = row.group("cur")
    raw_target = row.group("upd") or ""
    if raw_current.startswith("=") and raw_target.startswith("lock file @ "):
        return None
    current = raw_current.removeprefix("=")
    target = re.sub(r"^(?:=|lock file @ )", "", raw_target, count=1)
    for value in (current, target):
        if (
            len(value) > MAX_VERSION_LENGTH
            or not CARGO_SEMVER_RE.fullmatch(value)
            or "-" in value
            or "+" in value
        ):
            return None
    if tuple(map(int, current.split("."))) >= tuple(map(int, target.split("."))):
        return None
    return target


def parse_renovate_dashboard(
    markdown_text: str,
) -> tuple[list[RenovateCandidate], dict[str, list[dict[str, str]]]]:
    """Read branch proposals and detected dependencies from Renovate Issue #18."""
    section: str | None = None
    action: str | None = None
    exact_cargo: dict[str, str] = {}
    seen_branches: set[str] = set()
    raw_items: list[tuple[str, str, str]] = []
    detected_by_package: dict[str, list[dict[str, str]]] = {}
    current_file: str | None = None

    for line in markdown_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            heading = stripped[3:].strip().lower()
            section, action = DASHBOARD_SECTIONS.get(heading, (None, None))
            current_file = None
            continue

        if section is not None and action is not None:
            item_match = DASHBOARD_ITEM_RE.match(line)
            if item_match is None:
                continue
            if item_match.group(1) != action:
                raise ValueError(f"Unexpected branch action in {section}")
            branch = item_match.group(2)
            if branch in seen_branches:
                raise ValueError("Duplicate branch in Renovate dashboard")
            seen_branches.add(branch)
            raw_items.append((section, branch, item_match.group(3).strip()))
        elif section == "detected_dependencies":
            # Never inherit a path across a manager heading or malformed file block.
            if stripped.startswith("<details") or stripped == "</details>":
                current_file = None
                if file_match := DETAILS_FILE_RE.fullmatch(stripped):
                    candidate_file = file_match.group(1).strip()
                    if "/" in candidate_file or "." in candidate_file:
                        current_file = candidate_file
                continue
            if current_file is not None:
                dep_match = DETECTED_DEP_RE.match(line)
                if dep_match is not None:
                    package_key = dep_match.group("pkg").strip().lower()
                    if target := _cargo_release_target(current_file, line, dep_match):
                        exact_cargo[package_key] = target
                    current_version = dep_match.group("cur").strip().lstrip("=v")
                    update_version = (
                        dep_match.group("upd").strip().lstrip("=v")
                        if dep_match.group("upd") is not None
                        else ""
                    )
                    detected_by_package.setdefault(package_key, []).append(
                        {
                            "current": current_version,
                            "file": current_file,
                            "update": update_version,
                        }
                    )

    candidates: list[RenovateCandidate] = []
    for item_section, branch, title in raw_items:
        package_name = target_version = ""
        # Edited branch contents may differ from the title. Never infer a package.
        if item_section != "pr_edited_blocked":
            if crate := RUST_CRATE_UPDATE_RE.fullmatch(title):
                name, target = crate.groups()
                key = name.lower()
                if len(detected_by_package.get(key, [])) == 1 and exact_cargo.get(key) == target:
                    package_name, target_version = name, target
            elif update := TITLE_UPDATE_RE.fullmatch(title):
                package_name, target_version = update.group("pkg", "target")
        package_key = package_name.lower()
        entries = detected_by_package.get(package_key, [])
        matching_entries = _filter_entries_for_branch(branch, entries)
        files = tuple(sorted({entry["file"] for entry in matching_entries}))
        current_versions = sorted(
            {entry["current"] for entry in matching_entries if entry["current"]}
        )
        resolved_current = current_versions[0] if len(current_versions) == 1 else None
        possible_sources = (
            tuple(sorted({(r["file"], r["current"], r["update"]) for r in matching_entries}))
            if len(files) > 1 or len(current_versions) > 1
            else ()
        )
        candidates.append(
            RenovateCandidate(
                section=item_section,
                branch=branch,
                title=title,
                package=package_name,
                target_version=target_version,
                current_version=resolved_current,
                source_files=files,
                possible_sources=possible_sources,
            )
        )
    return candidates, detected_by_package


def _filter_entries_for_branch(branch: str, entries: list[dict[str, str]]) -> list[dict[str, str]]:
    if not entries:
        return []
    if "reviewed-molecular-source-workflow" in branch:
        scoped = [e for e in entries if e["file"] == ".github/workflows/molecular-source.yml"]
        return scoped or entries
    if "reviewed-v01-publication-workflow" in branch:
        scoped = [
            e for e in entries if e["file"] == ".github/workflows/publish-v01-public-metadata.yml"
        ]
        return scoped or entries
    if branch == "renovate/major-github-actions":
        excluded = {
            ".github/workflows/molecular-source.yml",
            ".github/workflows/publish-v01-public-metadata.yml",
        }
        scoped = [e for e in entries if e["file"] not in excluded]
        return scoped or entries
    return entries


def _load_repo_dependency_policy(reader: _TreeReader) -> dict[str, Any]:
    root_toml = _parse_toml(reader, "pyproject.toml")
    hf_toml = _parse_toml(reader, "tools/hf-release/pyproject.toml")
    renovate_obj = _parse_json_object(reader, "renovate.json")
    fair_req_text = reader.read_text("tools/assurance-fair/requirements.txt")
    verify_text = reader.read_text("scripts/verify.py")
    bootstrap_text = reader.read_text("scripts/bootstrap.py")
    rust_toml = _parse_toml(reader, "rust-toolchain.toml")
    workflows = _inspect_workflows(reader)

    tool_section = cast(dict[str, Any], root_toml.get("tool", {})) if root_toml is not None else {}
    ruff_target = str(cast(dict[str, Any], tool_section.get("ruff", {})).get("target-version", ""))
    pyright_version = str(
        cast(dict[str, Any], tool_section.get("pyright", {})).get("pythonVersion", "")
    )
    hf_requires_python = (
        str(cast(dict[str, Any], hf_toml.get("project", {})).get("requires-python", ""))
        if hf_toml is not None
        else ""
    )

    approval_workflows: dict[str, str] = {}
    approval_packages: dict[str, str] = {}
    requires_python_approval: str | None = None
    if renovate_obj is not None:
        rules = cast(list[dict[str, Any]], renovate_obj.get("packageRules", []))
        for rule in rules:
            if rule.get("dependencyDashboardApproval") is True:
                group_name = str(rule.get("groupName", "approval-gated-workflow"))
                if rule.get("matchDepTypes") == ["requires-python"]:
                    requires_python_approval = group_name
                for file_name in cast(list[str], rule.get("matchFileNames", [])):
                    approval_workflows[file_name] = group_name
                for package in cast(list[str], rule.get("matchPackageNames", [])):
                    approval_packages[package.lower()] = group_name

    verifier_uv: str | None = None
    if verify_text is not None:
        uv_match = re.search(r'"uv[ \t]+([0-9.]+)[ \t]*"', verify_text)
        if uv_match is not None:
            verifier_uv = uv_match.group(1)

    verifier_rust: str | None = None
    if bootstrap_text is not None:
        rust_match = re.search(r'^RUST[ \t]*=[ \t]*"([0-9.]+)"', bootstrap_text, re.M)
        if rust_match is not None:
            verifier_rust = rust_match.group(1)
    rust_channel = (
        str(cast(dict[str, Any], rust_toml.get("toolchain", {})).get("channel", ""))
        if rust_toml is not None
        else ""
    )

    fair_pins, fair_hash_count = _extract_fair_hash_pins(fair_req_text)
    hf_pins = _extract_hf_pins(hf_toml)

    return {
        "approval_workflows": dict(sorted(approval_workflows.items())),
        "approval_packages": dict(sorted(approval_packages.items())),
        "requires_python_approval": requires_python_approval,
        "codeql_bundle_pinned": workflows["codeql_bundle_pinned"],
        "codeql_workflows": workflows["codeql_workflows"],
        "fair_hash_count": fair_hash_count,
        "fair_hash_locked_pins": dict(sorted(fair_pins.items())),
        "hf_release_pins": dict(sorted(hf_pins.items())),
        "hf_requires_python": hf_requires_python or "unknown",
        "pyright_python_version": pyright_version or "unknown",
        "ruff_target_version": ruff_target or "unknown",
        "rust_toolchain_channel": rust_channel or "unknown",
        "verifier_rust_version": verifier_rust,
        "verifier_uv_version": verifier_uv,
    }


def _evaluate_candidate(candidate: RenovateCandidate, policy: dict[str, Any]) -> dict[str, Any]:
    package_lower = candidate.package.lower()
    approval_workflows = cast(dict[str, str], policy["approval_workflows"])
    fair_pins = cast(dict[str, str], policy["fair_hash_locked_pins"])
    hf_pins = cast(dict[str, str], policy["hf_release_pins"])
    codeql_workflows = cast(list[str], policy["codeql_workflows"])

    source_files = list(candidate.source_files)
    current_version = candidate.current_version
    if not source_files:
        if package_lower in fair_pins:
            source_files = ["tools/assurance-fair/requirements.txt"]
            current_version = current_version or fair_pins[package_lower]
        elif package_lower in hf_pins:
            source_files = ["tools/hf-release/pyproject.toml"]
            current_version = current_version or hf_pins[package_lower]
        elif package_lower == "rust" and policy["rust_toolchain_channel"] != "unknown":
            source_files = ["rust-toolchain.toml"]
            current_version = current_version or str(policy["rust_toolchain_channel"])

    # The repository uses literal files and directory/** rules. Specific file
    # rules follow the directory rules and keep their own review group.
    gated_matches: list[str] = []
    for path in source_files:
        if path in approval_workflows:
            gated_matches.append(path)
        else:
            gated_matches.extend(
                pattern
                for pattern in approval_workflows
                if pattern.endswith("/**") and path.startswith(pattern[:-2])
            )
    if not gated_matches:
        if (
            "reviewed-molecular-source-workflow" in candidate.branch
            and ".github/workflows/molecular-source.yml" in approval_workflows
        ):
            gated_matches.append(".github/workflows/molecular-source.yml")
        elif (
            "reviewed-v01-publication-workflow" in candidate.branch
            and ".github/workflows/publish-v01-public-metadata.yml" in approval_workflows
        ):
            gated_matches.append(".github/workflows/publish-v01-public-metadata.yml")

    gates = {approval_workflows[path] for path in gated_matches}
    approval_packages = cast(dict[str, str], policy["approval_packages"])
    if package_lower in approval_packages:
        gates.add(approval_packages[package_lower])
    # The dashboard names the PEP 621 interpreter constraint "python" too.
    requires_python = policy.get("requires_python_approval")
    if (
        package_lower == "python"
        and isinstance(requires_python, str)
        and any(Path(path).name == "pyproject.toml" for path in source_files)
    ):
        gates.add(requires_python)
    # The dashboard calls the setup-python input "python". Renovate selects
    # the corresponding release package separately from the installer action.
    if (
        package_lower == "python"
        and "actions/python-versions" in approval_packages
        and any(
            path.startswith((".github/workflows/", ".github/actions/"))
            and path.endswith((".yml", ".yaml"))
            for path in source_files
        )
    ):
        gates.add(approval_packages["actions/python-versions"])
    approval_triggers = [f"renovate_approval_gate:{group}" for group in sorted(gates)]

    versions = {source[1] for source in candidate.possible_sources} or {current_version or ""}
    current_tuples = [v for version in versions if (v := _parse_version_tuple(version)) is not None]
    target_tuple = _parse_version_tuple(candidate.target_version)
    # A possible breaking change still requires review. No single current
    # version can stand in for multiple unrelated dashboard observations.
    is_major_bump = target_tuple is not None and any(target_tuple[0] > v[0] for v in current_tuples)
    is_zero_x_breaking = (
        target_tuple is not None
        and target_tuple[0] == 0
        and any(v[0] == 0 and target_tuple[1] > v[1] for v in current_tuples)
    )
    version_label = current_version or "unresolved"
    triggers: list[str] = []
    python_floor_status = "not_applicable_non_python"

    if not package_lower:
        category = "unresolved_update"
        triggers.append("unresolved_update_title")
        disposition = "held_dashboard_review"
        rationale = "Review the full branch. The title does not identify a single update."
    elif any(Path(p).name in ("Cargo.toml", "Cargo.lock") for p in source_files):
        category = (
            "cargo_dependency"
            if all(Path(p).name in ("Cargo.toml", "Cargo.lock") for p in source_files)
            else "unresolved_update"
        )
        triggers.append("review_cargo_manifest_and_lock")
        triggers.extend(approval_triggers)
        disposition = "held_pinned_contract" if gates else "held_dashboard_review"
        rationale = "Check the Rust workspace and lockfile together before updating the crate."
    elif package_lower in OS_RUNNER_PACKAGES:
        category = "major_os_runner"
        triggers.append(f"runner_major_upgrade:{candidate.package}->{candidate.target_version}")
        if gates:
            triggers.extend(approval_triggers)
            disposition = "held_pinned_contract"
            rationale = (
                "Major OS runner bump targets workflow(s) gated by renovate.json "
                "dependencyDashboardApproval; hold until owner review and staged OS testing."
            )
        else:
            disposition = "staged_major_test_required"
            rationale = (
                "Major OS runner migration (ubuntu-24.04 to ubuntu-26.04) requires staged "
                "verification of native toolchains, apt packages, and strict CI gates."
            )
    # 2. Pinned CI action / workflow tool classification
    elif package_lower.startswith(CI_ACTION_PREFIXES) or " action " in candidate.title.lower():
        category = "pinned_ci_action"
        if gates:
            triggers.extend(approval_triggers)
            if package_lower == "astral-sh/uv" and policy["verifier_uv_version"] is not None:
                triggers.append(f"verifier_uv_pin:{policy['verifier_uv_version']}")
            disposition = "held_pinned_contract"
            rationale = "The action or its workflow requires owner approval in renovate.json."
        elif package_lower == "github/codeql-action" and (
            bool(policy["codeql_bundle_pinned"]) or bool(codeql_workflows)
        ):
            triggers.append("sha_pinned_security_action:github/codeql-action")
            if policy["codeql_bundle_pinned"]:
                triggers.append("coupled_codeql_bundle_sha256_pin")
            disposition = "held_pinned_contract"
            rationale = (
                "SHA-pinned CodeQL action is coupled to repository-assurance.yml pinned "
                "CodeQL bundle checksum and scorecard SARIF upload; hold for coordinated check."
            )
        elif is_major_bump:
            triggers.append("major_ci_action_upgrade")
            disposition = "staged_major_test_required"
            rationale = (
                "Major CI action upgrade requires SHA pin verification and staged workflow test."
            )
        else:
            triggers.append("minor_or_patch_ci_action")
            disposition = "safe_minor_candidate"
            rationale = (
                "Non-gated minor/patch CI action update eligible after SHA-pin verification."
            )
    # 3. Rust toolchain classification
    elif package_lower == "rust":
        category = "minor_patch_tool"
        verifier_rust = policy["verifier_rust_version"]
        triggers.extend(approval_triggers)
        if verifier_rust is not None and verifier_rust != candidate.target_version:
            triggers.append(f"verifier_rust_pin:{verifier_rust}")
            disposition = "held_pinned_contract"
            rationale = (
                f"scripts/bootstrap.py and scripts/verify.py enforce exact Rust {verifier_rust}; "
                "hold until coordinated toolchain, lockfile, and workflow contract update."
            )
        elif gates:
            disposition = "held_pinned_contract"
            rationale = "The pinned Rust toolchain requires owner approval in renovate.json."
        else:
            triggers.append("rust_minor_update")
            disposition = "safe_minor_candidate"
            rationale = "Rust toolchain minor update aligned with verifier contract."
    # 4. Python dependency classification
    else:
        in_fair_lock = package_lower in fair_pins
        in_hf_release = package_lower in hf_pins
        hf_floor = str(policy["hf_requires_python"])
        ruff_target = str(policy["ruff_target_version"])
        pyright_version = str(policy["pyright_python_version"])

        if package_lower in DEV_LINTER_PACKAGES and not is_major_bump:
            category = "minor_patch_tool"
        elif is_major_bump or is_zero_x_breaking:
            category = "major_python_dep"
        else:
            category = "minor_patch_tool"

        if in_fair_lock:
            triggers.append("hash_locked_howfairis_runtime:tools/assurance-fair/requirements.txt")
            python_floor_status = "isolated_fair_venv_py312_hash_locked"
            if category == "major_python_dep":
                triggers.append(
                    "breaking_semver_bump_in_hash_locked_runtime:"
                    f"{version_label}->{candidate.target_version}"
                )
                disposition = "held_pinned_contract"
                rationale = (
                    "Breaking upgrade inside hash-locked howfairis 0.14.2 runtime; hold "
                    "because upstream howfairis constrains transitive pins (see PR #263)."
                )
            else:
                triggers.append(
                    f"compatible_minor_patch_bump:{version_label}->{candidate.target_version}"
                )
                disposition = "safe_minor_candidate"
                rationale = (
                    "Minor/patch update within same major line; eligible candidate once "
                    "SHA-256 hashes are refreshed and fair-software.yml uv pip check passes."
                )
        elif in_hf_release:
            triggers.append(f"hf_release_python_floor:{hf_floor}")
            triggers.append(f"root_static_python_floor:{ruff_target}/{pyright_version}")
            if category == "major_python_dep":
                if package_lower in MAJOR_PY313_WATCH_PACKAGES:
                    python_floor_status = "verify_py311_vs_py313_floor_required"
                    triggers.append("major_python_dep_floor_check:>=3.11_vs_>=3.13")
                else:
                    python_floor_status = "verify_py311_floor_compatibility"
                disposition = "staged_major_test_required"
                rationale = (
                    f"Major Python dependency update ({version_label} -> "
                    f"{candidate.target_version}) against {hf_floor} floor; stage with "
                    "uv.lock regeneration, >=3.11/>=3.13 compatibility check, and verify.py."
                )
            else:
                python_floor_status = "compatible_with_py311_floor"
                triggers.append("non_breaking_hf_release_update")
                disposition = "safe_minor_candidate"
                rationale = (
                    f"Non-breaking update within {hf_floor} Python floor; safe candidate "
                    "subject to standard Strict CI, ruff, pyright, and unittest checks."
                )
        else:
            python_floor_status = "verify_py311_floor_compatibility"
            if category == "major_python_dep":
                triggers.append("major_python_dep_unmapped_file")
                disposition = "staged_major_test_required"
                rationale = "Major Python dependency update requires staged compatibility testing."
            else:
                triggers.append("minor_patch_python_dep")
                disposition = "safe_minor_candidate"
                rationale = "Minor/patch Python update eligible for standard CI verification."

        if gates:
            triggers.extend(approval_triggers)
            disposition = "held_pinned_contract"
            rationale = "This dependency update requires owner approval in renovate.json."

    if candidate.possible_sources:
        triggers.append("ambiguous_dashboard_sources")
        rationale = (
            "Several sources may apply. Approval triggers describe potential matches. "
            "Confirm the branch files and effective group before proceeding."
        )
        if disposition == "safe_minor_candidate":
            disposition = "held_dashboard_review"
    if disposition == "safe_minor_candidate" and (
        not source_files or not current_tuples or target_tuple is None
    ):
        triggers.append("missing_dashboard_evidence")
        disposition = "held_dashboard_review"
        rationale = "Verify the source and both versions before classifying this branch."
    if candidate.section in {"pending_status_checks", "pr_edited_blocked"}:
        triggers.append(f"dashboard_{candidate.section}")
        if disposition != "held_pinned_contract":
            disposition = "held_dashboard_review"
            rationale = "Review the pending checks or manual branch edits before proceeding."
    # A missing file match cannot release an item pending approval.
    if candidate.section == "pending_approval" and disposition != "held_pinned_contract":
        triggers.append("pending_dashboard_approval")
        disposition = "held_dashboard_review"
        rationale = "Renovate lists this branch as pending approval. Review before proceeding."

    return {
        "branch": candidate.branch,
        "category": category,
        "current_version": current_version,
        "disposition": disposition,
        "package": candidate.package or None,
        "policy_triggers": triggers,
        "python_floor_status": python_floor_status,
        "rationale": rationale,
        "section": candidate.section,
        "source_files": [] if candidate.possible_sources else source_files,
        "possible_sources": [
            {"file": file, "current": current, "update": update}
            for file, current, update in candidate.possible_sources
        ],
        "target_version": candidate.target_version or None,
        "title": candidate.title,
    }


def evaluate_renovate_triage(
    repo_root: Path,
    *,
    dashboard_markdown: str | None = None,
    source_revision: str | None = None,
    observed_date: str = DEFAULT_OBSERVED_DATE,
) -> dict[str, Any]:
    """Parse and evaluate Renovate Issue #18 updates against repository contracts."""
    reader = _TreeReader.open(repo_root, source_revision)
    checked_date = _validate_observed_date(observed_date)

    if dashboard_markdown is None:
        source_mode = "bundled_issue18_snapshot"
        raw_markdown = BUNDLED_ISSUE_18_DASHBOARD
    else:
        source_mode = "external_markdown_file"
        raw_markdown = dashboard_markdown

    policy = _load_repo_dependency_policy(reader)
    candidates, _ = parse_renovate_dashboard(raw_markdown)
    triaged = [_evaluate_candidate(candidate, policy) for candidate in candidates]

    triaged_packages = {str(item["package"]).lower() for item in triaged}
    fair_pins = cast(dict[str, str], policy["fair_hash_locked_pins"])
    serialized_policy = {
        key: value for key, value in policy.items() if key != "fair_hash_locked_pins"
    }
    serialized_policy["fair_hash_locked_pin_count"] = len(fair_pins)
    serialized_policy["fair_hash_locked_matched_pins"] = {
        pkg: ver for pkg, ver in fair_pins.items() if pkg in triaged_packages
    }

    category_counts = Counter(str(item["category"]) for item in triaged)
    disposition_counts = Counter(str(item["disposition"]) for item in triaged)
    section_counts = Counter(str(item["section"]) for item in triaged)

    return {
        "artifact": "renovate_issue18_dependency_triage",
        "audit_scope": reader.audit_scope,
        "dashboard": {
            "issue_number": ISSUE_18_NUMBER,
            "issue_url": ISSUE_18_URL,
            "markdown_sha256": _sha256_bytes(raw_markdown.encode("utf-8")),
            "observed_at_utc": ISSUE_18_OBSERVED_AT if dashboard_markdown is None else None,
            "source_mode": source_mode,
        },
        "observed_date": checked_date,
        "repository": REPOSITORY,
        "repository_policy": serialized_policy,
        "schema_version": SCHEMA_VERSION,
        "source_revision": reader.source_revision,
        "summary": {
            "by_category": {
                "major_os_runner": category_counts["major_os_runner"],
                "major_python_dep": category_counts["major_python_dep"],
                "cargo_dependency": category_counts["cargo_dependency"],
                "minor_patch_tool": category_counts["minor_patch_tool"],
                "pinned_ci_action": category_counts["pinned_ci_action"],
                "unresolved_update": category_counts["unresolved_update"],
            },
            "by_disposition": {
                "held_pinned_contract": disposition_counts["held_pinned_contract"],
                "held_dashboard_review": disposition_counts["held_dashboard_review"],
                "safe_minor_candidate": disposition_counts["safe_minor_candidate"],
                "staged_major_test_required": disposition_counts["staged_major_test_required"],
            },
            "by_section": {"awaiting_schedule": 0, "pending_approval": 0, **section_counts},
            "total_updates": len(triaged),
        },
        "updates": triaged,
    }


def _truncate_cell(value: str, max_len: int) -> str:
    if len(value) <= max_len:
        return value
    return value[: max_len - 3] + "..."


def render_readme(cii_report: dict[str, Any], triage_report: dict[str, Any]) -> str:
    """Render an MD013-compliant (<= 80 chars on every line) README for both artifacts."""
    cii_summary = cast(dict[str, int], cii_report["summary"])
    triage_summary = cast(dict[str, Any], triage_report["summary"])
    by_disposition = cast(dict[str, int], triage_summary["by_disposition"])
    by_category = cast(dict[str, int], triage_summary["by_category"])
    policy = cast(dict[str, Any], triage_report["repository_policy"])
    rev_short = str(cii_report["source_revision"])[:12]
    replay_notes: list[str] = []
    replay_args = [f"--observed-date {triage_report['observed_date']}"]
    if cii_report["audit_scope"] == "git_commit_tree":
        replay_args.append(f"--source-revision {cii_report['source_revision']}")
    else:
        replay_notes.extend(["Use the same working tree, including any local changes.", ""])
    dashboard = triage_report["dashboard"]
    if dashboard["source_mode"] == "external_markdown_file":
        replay_notes.extend(
            [
                "Save the original dashboard as `./dashboard.md` and verify its SHA-256.",
                f"`{dashboard['markdown_sha256']}`",
                "",
            ]
        )
        replay_args.append("--renovate-dashboard ./dashboard.md")
    replay_args.append("--out-dir /tmp/cii-renovate-check")
    continuation = " \\"
    replay_lines = [
        "  " + arg + (continuation if i + 1 < len(replay_args) else "")
        for i, arg in enumerate(replay_args)
    ]

    lines: list[str] = [
        "# OpenSSF CII Passing Readiness and Renovate Issue #18 Triage",
        "",
        f"Source revision: `{cii_report['source_revision']}` (`{rev_short}`).",
        f"Audit scope: `{cii_report['audit_scope']}`.",
        f"Observed date: `{cii_report['observed_date']}`.",
        "",
        "This bundle records read-only offline repository evidence for Tracks",
        "`A04.fair_research_software` and `A07.operational_maturity` under",
        "`WP-A04-CII-READINESS-01`. No external API state, hosted CI run, or",
        "account MFA control is fabricated or marked passed.",
        "",
        "## Artifacts",
        "",
        f"- [{CII_ARTIFACT_NAME}]({CII_ARTIFACT_NAME}):",
        "  OpenSSF Best Practices (CII) Passing-badge offline evidence matrix.",
        f"- [{TRIAGE_ARTIFACT_NAME}]({TRIAGE_ARTIFACT_NAME}):",
        "  deterministic Renovate Issue #18 dependency risk triage.",
        "",
        "## OpenSSF CII Passing Evidence Summary",
        "",
        f"- Total criteria evaluated: {cii_summary['total_criteria']}",
        f"- Evidenced locally: {cii_summary['evidenced_locally']}",
        f"- Gaps detected locally: {cii_summary['gap_detected']}",
        f"- Manual owner actions required: {cii_summary['manual_owner_action_required']}",
        "",
        "| Criterion | Status | Files |",
        "| --- | --- | --- |",
    ]
    for item in cast(list[dict[str, Any]], cii_report["criteria"]):
        paths_raw = cast(list[str], item["evidence_paths"])
        criterion_cell = _truncate_cell(str(item["criterion_id"]), 31)
        status_cell = _truncate_cell(str(item["status"]), 28)
        lines.append(f"| `{criterion_cell}` | `{status_cell}` | {len(paths_raw)} |")

    lines.extend(
        [
            "",
            "Evidence paths and SHA-256 digests are in",
            f"`{CII_ARTIFACT_NAME}`.",
            "",
            "## Renovate Issue #18 Dependency Risk Triage",
            "",
            f"- Total updates triaged: {triage_summary['total_updates']}",
            f"- Python floors checked: root `{policy['ruff_target_version']}` /",
            f"  `{policy['pyright_python_version']}`, hf-release",
            f"  `{policy['hf_requires_python']}`.",
            f"- Categories: `major_os_runner={by_category['major_os_runner']}`,",
            f"  `major_python_dep={by_category['major_python_dep']}`,",
            f"  `cargo_dependency={by_category['cargo_dependency']}`,",
            f"  `minor_patch_tool={by_category['minor_patch_tool']}`,",
            f"  `pinned_ci_action={by_category['pinned_ci_action']}`,",
            f"  `unresolved_update={by_category['unresolved_update']}`.",
            f"- Dispositions: `safe_minor_candidate={by_disposition['safe_minor_candidate']}`,",
            f"  `staged_major_test_required={by_disposition['staged_major_test_required']}`,",
            f"  `held_pinned_contract={by_disposition['held_pinned_contract']}`,",
            f"  `held_dashboard_review={by_disposition['held_dashboard_review']}`.",
            "",
            "Legend: Type (`os`=runner, `py`=Python major, `tool`=minor/patch,",
            "`ci`=action, `cargo`=Rust crate, `review`=unresolved update). Actions are",
            "`safe` for a minor candidate, `stage` for major testing and `hold` for review",
            "or a pinned contract.",
            "",
            "| Branch (`renovate/*`) | Change | Type | Action |",
            "| --- | --- | --- | --- |",
        ]
    )
    for update_item in cast(list[dict[str, Any]], triage_report["updates"]):
        branch_raw = str(update_item["branch"])
        branch_short = _truncate_cell(branch_raw.removeprefix("renovate/"), 38)
        cur_raw = str(update_item["current_version"] or "n/a").split("@", 1)[0]
        target = update_item["target_version"]
        change_label = _truncate_cell(f"{cur_raw}->{target}", 16) if target else "review branch"
        cat_code = CATEGORY_SHORT_CODES.get(str(update_item["category"]), "other")
        disp_code = DISPOSITION_SHORT_CODES.get(str(update_item["disposition"]), "hold")
        lines.append(f"| {branch_short} | {change_label} | {cat_code} | {disp_code} |")

    lines.extend(
        [
            "",
            "When several sources may apply, verify the branch files and effective",
            "group. Review triggers include possible matches across these sources.",
            "Full package names, source files, and policy triggers are in",
            f"`{TRIAGE_ARTIFACT_NAME}`.",
            "",
            "## Deterministic Reproduction",
            "",
            *replay_notes,
            "Run in a clean target directory. The command refuses existing files.",
            "",
            "```sh",
            "python3 scripts/cii_renovate_readiness.py" + continuation,
            *replay_lines,
            "```",
            "",
            "## Scope and Non-Goals",
            "",
            "- Offline audit only; does not claim an active bestpractices.dev badge.",
            "- External badge registration and GitHub account MFA stay explicit",
            "  `manual_owner_action_required` items.",
            "- Does not promote `A04` or `A07` in `conductor/dependencies.json`.",
        ]
    )
    return "\n".join(lines) + "\n"


def write_artifacts(
    out_dir: Path,
    cii_report: dict[str, Any],
    triage_report: dict[str, Any],
    readme_text: str,
) -> dict[str, str]:
    """Write the three deterministic artifacts while refusing any overwrite or symlink."""
    if out_dir.is_symlink():
        raise FileExistsError(f"Refusing symlink output directory: {out_dir}")
    payloads: dict[str, bytes] = {
        CII_ARTIFACT_NAME: (json.dumps(cii_report, indent=2, sort_keys=True) + "\n").encode(
            "utf-8"
        ),
        TRIAGE_ARTIFACT_NAME: (json.dumps(triage_report, indent=2, sort_keys=True) + "\n").encode(
            "utf-8"
        ),
        README_ARTIFACT_NAME: readme_text.encode("utf-8"),
    }
    existing = [
        name for name in payloads if (out_dir / name).exists() or (out_dir / name).is_symlink()
    ]
    if existing:
        joined = ", ".join(sorted(existing))
        raise FileExistsError(f"Refusing to overwrite existing artifact(s) in {out_dir}: {joined}")

    out_dir.mkdir(parents=True, exist_ok=True)
    digests: dict[str, str] = {}
    for name, raw in payloads.items():
        target = out_dir / name
        with target.open("xb") as handle:
            handle.write(raw)
        digests[name] = _sha256_bytes(raw)
    return digests


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Generate offline OpenSSF CII Passing readiness evidence and "
            "Renovate Issue #18 triage artifacts."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory to inspect read-only.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Destination directory for generated artifacts (refuses overwrites).",
    )
    parser.add_argument(
        "--renovate-dashboard",
        type=Path,
        default=None,
        help="Optional local Markdown file containing Renovate Issue #18 body.",
    )
    parser.add_argument(
        "--source-revision",
        default=None,
        help="Optional 40-char lowercase Git commit SHA to audit directly from Git.",
    )
    parser.add_argument(
        "--observed-date",
        default=DEFAULT_OBSERVED_DATE,
        help="Deterministic YYYY-MM-DD observation date (default: 2026-12-15).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    dashboard_text: str | None = None
    if args.renovate_dashboard is not None:
        dashboard_path: Path = args.renovate_dashboard
        if dashboard_path.is_symlink() or not dashboard_path.is_file():
            print(f"Error: Renovate dashboard file not found: {dashboard_path}", file=sys.stderr)
            return 2
        dashboard_text = dashboard_path.read_bytes().decode("utf-8")

    try:
        cii_report = audit_cii_readiness(
            args.repo_root,
            source_revision=args.source_revision,
            observed_date=args.observed_date,
        )
        triage_report = evaluate_renovate_triage(
            args.repo_root,
            dashboard_markdown=dashboard_text,
            source_revision=args.source_revision,
            observed_date=args.observed_date,
        )
        readme_text = render_readme(cii_report, triage_report)
        digests = write_artifacts(args.out_dir, cii_report, triage_report, readme_text)
    except (FileExistsError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "audit_scope": cii_report["audit_scope"],
                "digests": digests,
                "out_dir": str(args.out_dir),
                "source_revision": cii_report["source_revision"],
                "status": "generated",
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
