#!/usr/bin/env python3
"""Deterministic, fail-closed offline A03.universal_health repository preflight auditor."""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Final, NoReturn, cast

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-A03-UNIVERSAL-HEALTH-PREFLIGHT-01"
MILESTONE_ID: Final[str] = "A03.universal_health"
DEFAULT_AUDIT_DATE: Final[str] = "2026-12-15"
DEFAULT_MD013_LIMIT: Final[int] = 80

IMMUTABLE_RELEASE_PREFIX: Final[str] = "research/releases/"
IMMUTABLE_MARKDOWN_PATH: Final[str] = ".github/health-immutable-markdown.json"
WORKFLOW_PREFIX: Final[str] = ".github/workflows/"

EOF_NEWLINE_EXTENSIONS: Final[frozenset[str]] = frozenset(
    {".yml", ".yaml", ".md", ".json", ".py", ".rs", ".toml", ".txt", ".sh", ".cff"}
)
MARKDOWN_EXTENSIONS: Final[frozenset[str]] = frozenset({".md", ".markdown"})
WORKFLOW_EXTENSIONS: Final[frozenset[str]] = frozenset({".yml", ".yaml"})
BINARY_EXTENSIONS: Final[frozenset[str]] = frozenset(
    {
        ".gz",
        ".tar",
        ".zip",
        ".bz2",
        ".xz",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".pdf",
        ".wasm",
        ".pyc",
        ".so",
        ".dylib",
        ".bin",
        ".idat",
        ".parquet",
    }
)
GZIP_MAGIC: Final[bytes] = b"\x1f\x8b"

LINK_REF_DEF_RE: Final[re.Pattern[str]] = re.compile(
    r"^\s{0,3}\[([^\]]+)\]:\s*<?([^>\s]+)>?(?:\s+.*)?$"
)
ATX_HEADING_RE: Final[re.Pattern[str]] = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
FENCE_RE: Final[re.Pattern[str]] = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
INLINE_CODE_RE: Final[re.Pattern[str]] = re.compile(r"`[^`]*`")
MD_LINK_RE: Final[re.Pattern[str]] = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
MD_REF_LINK_RE: Final[re.Pattern[str]] = re.compile(r"\[([^\]]+)\]\[([^\]]*)\]")
URI_SCHEME_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
WHITESPACE_AFTER_LIMIT_RE: Final[re.Pattern[str]] = re.compile(r"\s\S")


@dataclass(frozen=True)
class HealthFinding:
    """Single deterministic repository health finding."""

    code: str
    severity: str
    category: str
    path: str
    line: int | None
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "category": self.category,
            "path": self.path,
            "line": self.line,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class RepoConfig:
    """Repository lint and exemption configuration loaded from actual repo files."""

    md013_limit: int
    immutable_markdown: dict[str, str]
    markdownlint_ignores: tuple[str, ...]
    gitattributes_non_text: tuple[str, ...]
    config_sources: tuple[str, ...]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _reject_json_constant(value: str) -> NoReturn:
    """Reject non-standard JSON numeric constants (NaN, Infinity, -Infinity)."""
    raise ValueError(f"Non-standard JSON constant: {value}")


def _detect_source_revision(repo_root: Path, explicit: str | None) -> str:
    if explicit is not None:
        return explicit
    if (repo_root / ".git").exists():
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    return "untracked-local"


def _list_repo_files(repo_root: Path) -> tuple[list[str], str]:
    """Return sorted repository-relative paths and enumeration method."""
    if (repo_root / ".git").exists():
        result = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            entries = sorted({item for item in result.stdout.split("\0") if item})
            return entries, "git_ls_files"
    discovered: list[str] = []
    for path in sorted(repo_root.rglob("*")):
        rel = path.relative_to(repo_root).as_posix()
        if rel == ".git" or rel.startswith(".git/"):
            continue
        if path.is_file() or path.is_symlink():
            discovered.append(rel)
    return sorted(discovered), "filesystem_walk"


def _parse_gitattributes_non_text(repo_root: Path) -> tuple[str, ...]:
    """Extract patterns marked `-text` or `binary` from `.gitattributes`."""
    path = repo_root / ".gitattributes"
    if not path.is_file() or path.is_symlink():
        return ()
    patterns: list[str] = []
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        attrs = set(parts[1:])
        if "-text" in attrs or "binary" in attrs:
            patterns.append(parts[0])
    return tuple(patterns)


def _load_immutable_markdown(repo_root: Path) -> dict[str, str]:
    """Load SHA-256-pinned immutable Markdown exemptions if declared."""
    declaration = repo_root / IMMUTABLE_MARKDOWN_PATH
    if not declaration.is_file() or declaration.is_symlink():
        return {}
    raw: object = json.loads(
        declaration.read_text(encoding="utf-8"),
        parse_constant=_reject_json_constant,
    )
    if not isinstance(raw, dict):
        raise ValueError(f"Expected JSON object in {IMMUTABLE_MARKDOWN_PATH}")
    files_obj: object = cast(dict[str, Any], raw).get("files", [])
    if not isinstance(files_obj, list):
        raise ValueError(f"Expected 'files' list in {IMMUTABLE_MARKDOWN_PATH}")
    exemptions: dict[str, str] = {}
    for item in cast(list[Any], files_obj):
        if isinstance(item, dict):
            entry = cast(dict[str, Any], item)
            rel_path = entry.get("path")
            digest = entry.get("sha256")
            if isinstance(rel_path, str) and isinstance(digest, str):
                exemptions[rel_path] = digest
    return exemptions


def _load_markdownlint_config(repo_root: Path) -> tuple[int, tuple[str, ...], list[str]]:
    """Inspect optional `.markdownlint*` config and ignore files."""
    limit = DEFAULT_MD013_LIMIT
    ignores: list[str] = []
    sources: list[str] = []

    cfg_path = repo_root / ".markdownlint.json"
    if cfg_path.is_file() and not cfg_path.is_symlink():
        sources.append(".markdownlint.json")
        parsed: object = json.loads(
            cfg_path.read_text(encoding="utf-8"),
            parse_constant=_reject_json_constant,
        )
        if isinstance(parsed, dict):
            md013 = cast(dict[str, Any], parsed).get("MD013")
            if isinstance(md013, dict):
                raw_limit = cast(dict[str, Any], md013).get("line_length")
                if isinstance(raw_limit, int) and not isinstance(raw_limit, bool) and raw_limit > 0:
                    limit = raw_limit

    ignore_path = repo_root / ".markdownlintignore"
    if ignore_path.is_file() and not ignore_path.is_symlink():
        sources.append(".markdownlintignore")
        for raw_line in ignore_path.read_text(encoding="utf-8", errors="replace").splitlines():
            stripped = raw_line.strip()
            if stripped and not stripped.startswith("#"):
                ignores.append(stripped)

    return limit, tuple(ignores), sources


def load_repo_config(repo_root: Path) -> RepoConfig:
    """Discover repository lint, attribute, and immutable-exemption configurations."""
    sources: list[str] = []
    if (repo_root / IMMUTABLE_MARKDOWN_PATH).is_file():
        sources.append(IMMUTABLE_MARKDOWN_PATH)
    if (repo_root / ".gitattributes").is_file():
        sources.append(".gitattributes")
    for optional_cfg in (".alint.yml", ".editorconfig", ".pre-commit-config.yaml"):
        if (repo_root / optional_cfg).is_file():
            sources.append(optional_cfg)

    md013_limit, md_ignores, md_sources = _load_markdownlint_config(repo_root)
    sources.extend(md_sources)
    return RepoConfig(
        md013_limit=md013_limit,
        immutable_markdown=_load_immutable_markdown(repo_root),
        markdownlint_ignores=md_ignores,
        gitattributes_non_text=_parse_gitattributes_non_text(repo_root),
        config_sources=tuple(sorted(set(sources))),
    )


def _matches_any_pattern(rel_path: str, patterns: tuple[str, ...]) -> bool:
    name = Path(rel_path).name
    for pattern in patterns:
        if "/" in pattern:
            if fnmatch.fnmatch(rel_path, pattern):
                return True
        elif fnmatch.fnmatch(name, pattern) or fnmatch.fnmatch(rel_path, pattern):
            return True
    return False


def _parse_json_reject_duplicates(text: str, rel_path: str) -> list[HealthFinding]:
    """Strictly parse JSON, rejecting non-standard constants and duplicate object keys."""
    duplicates: list[str] = []

    def _pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        seen: set[str] = set()
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in seen:
                duplicates.append(key)
            seen.add(key)
            result[key] = value
        return result

    try:
        json.loads(
            text,
            object_pairs_hook=_pairs_hook,
            parse_constant=_reject_json_constant,
        )
    except json.JSONDecodeError as exc:
        return [
            HealthFinding(
                code="json_syntax_error",
                severity="error",
                category="json",
                path=rel_path,
                line=exc.lineno,
                detail=f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}.",
            )
        ]
    except ValueError as exc:
        return [
            HealthFinding(
                code="json_syntax_error",
                severity="error",
                category="json",
                path=rel_path,
                line=None,
                detail=f"Invalid JSON: {exc}.",
            )
        ]

    findings: list[HealthFinding] = []
    for key in sorted(set(duplicates)):
        findings.append(
            HealthFinding(
                code="json_duplicate_key",
                severity="error",
                category="json",
                path=rel_path,
                line=None,
                detail=f"Duplicate JSON object key {key!r} detected.",
            )
        )
    return findings


def _extract_local_link_target(raw_destination: str) -> str | None:
    """Extract a local relative target path from a Markdown link destination."""
    dest = raw_destination.strip()
    if not dest:
        return None
    if dest.startswith("<") and ">" in dest:
        dest = dest[1 : dest.index(">")].strip()
    else:
        dest = dest.split()[0]
    target = dest.split("#", 1)[0].split("?", 1)[0].strip()
    if not target or URI_SCHEME_RE.match(target):
        return None
    return target


def _normalize_md_ref_label(label: str) -> str:
    """Normalize a Markdown reference link label per CommonMark matching rules."""
    return " ".join(label.strip().split()).casefold()


def _validate_local_markdown_target(
    raw_destination: str,
    rel_path: str,
    line_no: int,
    file_path: Path,
    repo_root_resolved: Path,
) -> HealthFinding | None:
    """Validate that a local relative Markdown link target stays inside the repo and exists."""
    target = _extract_local_link_target(raw_destination)
    if target is None:
        return None
    resolved = (file_path.parent / target).resolve()
    if not resolved.is_relative_to(repo_root_resolved):
        return HealthFinding(
            code="md_link_path_traversal",
            severity="error",
            category="markdown",
            path=rel_path,
            line=line_no,
            detail=f"Relative Markdown link {target!r} escapes repository root.",
        )
    if not resolved.exists():
        return HealthFinding(
            code="md_broken_local_link",
            severity="error",
            category="markdown",
            path=rel_path,
            line=line_no,
            detail=f"Broken local Markdown link target {target!r}.",
        )
    return None


def _check_markdown_file(
    rel_path: str,
    file_path: Path,
    repo_root_resolved: Path,
    raw: bytes,
    text: str,
    md013_limit: int,
) -> list[HealthFinding]:
    """Run MD013, MD022, MD047, and local relative link checks on a mutable Markdown file."""
    findings: list[HealthFinding] = []

    # MD047: single trailing newline on non-empty Markdown files.
    if len(raw) > 0:
        if not raw.endswith(b"\n"):
            line_count = max(1, len(text.splitlines()))
            findings.append(
                HealthFinding(
                    code="md047_single_trailing_newline",
                    severity="error",
                    category="markdown",
                    path=rel_path,
                    line=line_count,
                    detail="Markdown file does not end with a trailing newline (MD047).",
                )
            )
        elif raw.endswith(b"\n\n"):
            line_count = len(text.splitlines())
            findings.append(
                HealthFinding(
                    code="md047_single_trailing_newline",
                    severity="error",
                    category="markdown",
                    path=rel_path,
                    line=line_count,
                    detail="Markdown file ends with multiple trailing newlines (MD047).",
                )
            )

    lines = text.splitlines()
    in_fence = False
    fence_char = ""
    fence_len = 0
    ref_defs: dict[str, str] = {}
    ref_usages: list[tuple[int, str]] = []

    for idx, line in enumerate(lines):
        line_no = idx + 1
        fence_match = FENCE_RE.match(line)
        if fence_match is not None:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                continue
            if marker[0] == fence_char and len(marker) >= fence_len and line.strip() == marker:
                in_fence = False
                continue
        if in_fence:
            continue

        # MD022: ATX headings must be surrounded by blank lines.
        if ATX_HEADING_RE.match(line):
            if idx > 0 and lines[idx - 1].strip() != "":
                findings.append(
                    HealthFinding(
                        code="md022_heading_blank_lines",
                        severity="error",
                        category="markdown",
                        path=rel_path,
                        line=line_no,
                        detail="ATX heading lacks a preceding blank line (MD022).",
                    )
                )
            if idx + 1 < len(lines) and lines[idx + 1].strip() != "":
                findings.append(
                    HealthFinding(
                        code="md022_heading_blank_lines",
                        severity="error",
                        category="markdown",
                        path=rel_path,
                        line=line_no,
                        detail="ATX heading lacks a following blank line (MD022).",
                    )
                )

        ref_def_match = LINK_REF_DEF_RE.match(line)

        # MD013: line length outside fenced code blocks, tables, link refs, and bare URLs.
        stripped = line.strip()
        is_bare_url = (
            stripped.startswith(("http://", "https://", "<http://", "<https://"))
            and " " not in stripped
        )
        if (
            not line.lstrip().startswith("|")
            and ref_def_match is None
            and not is_bare_url
            and len(line) > md013_limit
            and WHITESPACE_AFTER_LIMIT_RE.search(line[md013_limit:]) is not None
        ):
            findings.append(
                HealthFinding(
                    code="md013_line_length",
                    severity="error",
                    category="markdown",
                    path=rel_path,
                    line=line_no,
                    detail=f"Line length {len(line)} exceeds MD013 limit {md013_limit}.",
                )
            )

        # Reference-style Markdown link definitions (validated directly).
        if ref_def_match is not None:
            norm_label = _normalize_md_ref_label(ref_def_match.group(1))
            raw_dest = ref_def_match.group(2)
            ref_defs.setdefault(norm_label, raw_dest)
            finding = _validate_local_markdown_target(
                raw_dest, rel_path, line_no, file_path, repo_root_resolved
            )
            if finding is not None:
                findings.append(finding)
            continue

        # Inline and reference-style Markdown links (outside inline code spans).
        scrubbed = INLINE_CODE_RE.sub("", line)
        for match in MD_LINK_RE.finditer(scrubbed):
            finding = _validate_local_markdown_target(
                match.group(1), rel_path, line_no, file_path, repo_root_resolved
            )
            if finding is not None:
                findings.append(finding)
        for ref_match in MD_REF_LINK_RE.finditer(scrubbed):
            ref_label = _normalize_md_ref_label(ref_match.group(2) or ref_match.group(1))
            ref_usages.append((line_no, ref_label))

    # Validate resolved reference-style Markdown link usages.
    for usage_line_no, ref_label in ref_usages:
        raw_dest = ref_defs.get(ref_label)
        if raw_dest is None:
            continue
        finding = _validate_local_markdown_target(
            raw_dest, rel_path, usage_line_no, file_path, repo_root_resolved
        )
        if finding is not None:
            findings.append(finding)

    return findings


def _audit_day(value: str) -> str:
    """Use only the recorded calendar day in the suggested replay command."""
    if date.fromisoformat(value).isoformat() != value:
        raise ValueError("Expected an audit date in YYYY-MM-DD format")
    return value


def audit_repository(
    repo_root: Path,
    *,
    audit_date: str = DEFAULT_AUDIT_DATE,
    source_revision: str | None = None,
) -> dict[str, Any]:
    """Run deterministic offline universal-health preflight audit against `repo_root`."""
    resolved_root = repo_root.resolve()
    if not resolved_root.is_dir():
        raise FileNotFoundError(f"Repository root does not exist: {repo_root}")

    config = load_repo_config(resolved_root)
    revision = _detect_source_revision(resolved_root, source_revision)
    rel_paths, enumeration_method = _list_repo_files(resolved_root)

    findings: list[HealthFinding] = []
    skipped_symlinks_or_gitlinks = 0
    skipped_immutable_releases = 0
    skipped_gitattributes_non_text: list[str] = []
    skipped_binary_or_gzip = 0
    skipped_immutable_markdown = 0
    mutable_text_files_scanned = 0
    json_files_scanned = 0
    markdown_files_scanned = 0
    workflow_files_scanned = 0

    for rel_path in rel_paths:
        file_path = resolved_root / rel_path
        if file_path.is_symlink() or not file_path.is_file():
            skipped_symlinks_or_gitlinks += 1
            continue
        if rel_path.startswith(IMMUTABLE_RELEASE_PREFIX):
            skipped_immutable_releases += 1
            continue
        if _matches_any_pattern(rel_path, config.gitattributes_non_text):
            skipped_gitattributes_non_text.append(rel_path)
            continue

        ext = file_path.suffix.lower()
        raw = file_path.read_bytes()
        if ext in BINARY_EXTENSIONS or raw.startswith(GZIP_MAGIC):
            skipped_binary_or_gzip += 1
            continue

        mutable_text_files_scanned += 1

        # 1. NUL byte check on mutable non-binary tracked files.
        if b"\x00" in raw:
            findings.append(
                HealthFinding(
                    code="nul_byte_detected",
                    severity="error",
                    category="encoding",
                    path=rel_path,
                    line=None,
                    detail="Mutable tracked text file contains NUL (0x00) byte(s).",
                )
            )
            continue

        # 2. Strict UTF-8 check.
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            findings.append(
                HealthFinding(
                    code="invalid_utf8",
                    severity="error",
                    category="encoding",
                    path=rel_path,
                    line=None,
                    detail=f"Invalid UTF-8 byte sequence at offset {exc.start}: {exc.reason}.",
                )
            )
            continue

        # 3. CRLF line endings check.
        if b"\r\n" in raw:
            crlf_count = raw.count(b"\r\n")
            first_crlf_line = raw[: raw.index(b"\r\n")].count(b"\n") + 1
            findings.append(
                HealthFinding(
                    code="crlf_line_ending",
                    severity="error",
                    category="line_endings",
                    path=rel_path,
                    line=first_crlf_line,
                    detail=(
                        f"File contains {crlf_count} CRLF line ending(s) "
                        f"(first at line {first_crlf_line})."
                    ),
                )
            )

        # 4. Missing trailing EOF newline check.
        if ext in EOF_NEWLINE_EXTENSIONS and len(raw) > 0 and not raw.endswith(b"\n"):
            line_count = max(1, len(text.splitlines()))
            findings.append(
                HealthFinding(
                    code="missing_eof_newline",
                    severity="error",
                    category="line_endings",
                    path=rel_path,
                    line=line_count,
                    detail="Non-empty text file is missing trailing EOF newline (\\n).",
                )
            )

        # 5. Workflow trailing whitespace check.
        if rel_path.startswith(WORKFLOW_PREFIX) and ext in WORKFLOW_EXTENSIONS:
            workflow_files_scanned += 1
            for line_no, raw_line in enumerate(text.splitlines(), 1):
                if raw_line.endswith((" ", "\t")):
                    findings.append(
                        HealthFinding(
                            code="workflow_trailing_whitespace",
                            severity="error",
                            category="workflows",
                            path=rel_path,
                            line=line_no,
                            detail="Workflow YAML line contains trailing whitespace.",
                        )
                    )

        # 6. Strict JSON parsing with duplicate-key rejection.
        if ext == ".json":
            json_files_scanned += 1
            findings.extend(_parse_json_reject_duplicates(text, rel_path))

        # 7. Markdown health checks on mutable Markdown files.
        if ext in MARKDOWN_EXTENSIONS:
            if _matches_any_pattern(rel_path, config.markdownlint_ignores):
                skipped_immutable_markdown += 1
                continue
            if rel_path in config.immutable_markdown:
                observed_sha = _sha256_bytes(raw)
                expected_sha = config.immutable_markdown[rel_path]
                if observed_sha == expected_sha:
                    skipped_immutable_markdown += 1
                    continue
                findings.append(
                    HealthFinding(
                        code="immutable_markdown_digest_mismatch",
                        severity="error",
                        category="markdown",
                        path=rel_path,
                        line=None,
                        detail=(
                            f"Immutable Markdown digest mismatch: expected "
                            f"{expected_sha[:12]}, observed {observed_sha[:12]}."
                        ),
                    )
                )
            markdown_files_scanned += 1
            findings.extend(
                _check_markdown_file(
                    rel_path,
                    file_path,
                    resolved_root,
                    raw,
                    text,
                    config.md013_limit,
                )
            )

    findings.sort(key=lambda item: (item.code, item.path, item.line or 0, item.detail))
    findings_by_code = dict(sorted(Counter(item.code for item in findings).items()))
    audit_status = "passed" if not findings else "findings_recorded"

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "audit_date": _audit_day(audit_date),
        "source_revision": revision,
        "enumeration_method": enumeration_method,
        "offline_only": True,
        "promotes_a03": False,
        "promotes_milestones": False,
        "audit_status": audit_status,
        "config_sources": list(config.config_sources),
        "md013_limit": config.md013_limit,
        "summary": {
            "total_tracked_entries": len(rel_paths),
            "mutable_text_files_scanned": mutable_text_files_scanned,
            "json_files_scanned": json_files_scanned,
            "markdown_files_scanned": markdown_files_scanned,
            "workflow_files_scanned": workflow_files_scanned,
            "skipped_symlinks_or_gitlinks": skipped_symlinks_or_gitlinks,
            "skipped_immutable_releases": skipped_immutable_releases,
            "skipped_gitattributes_non_text": len(skipped_gitattributes_non_text),
            "skipped_binary_or_gzip": skipped_binary_or_gzip,
            "skipped_immutable_markdown": skipped_immutable_markdown,
            "finding_count": len(findings),
            "findings_by_code": findings_by_code,
        },
        "gitattributes_non_text_exemptions": sorted(skipped_gitattributes_non_text),
        "findings": [item.to_dict() for item in findings],
        "limitations": [
            "Offline deterministic preflight only; hosted GitHub Actions CI remains separate.",
            "Does not promote A03.universal_health or any milestone in conductor/dependencies.json.",
            "Real mutable findings observed on main are preserved verbatim without relabeling.",
        ],
    }


def build_review_artifact(
    receipt: dict[str, Any], receipt_rel_path: str, receipt_sha256: str
) -> dict[str, Any]:
    """Construct the SHA-256-bound deterministic `review.json` artifact."""
    findings = cast(list[dict[str, Any]], receipt["findings"])
    summary = cast(dict[str, Any], receipt["summary"])
    disposition = (
        "no_mutable_health_findings"
        if not findings
        else "real_mutable_findings_recorded_without_relabeling"
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "review_date": receipt["audit_date"],
        "source_revision": receipt["source_revision"],
        "review_kind": ("Deterministic offline automated self-audit; no human approval inferred."),
        "independent_human_review": False,
        "promotes_a03": False,
        "promotes_milestones": False,
        "receipt_binding": {
            "path": receipt_rel_path,
            "sha256": receipt_sha256,
        },
        "disposition": disposition,
        "finding_count": summary["finding_count"],
        "findings_by_code": summary["findings_by_code"],
        "gitattributes_non_text_exemptions": receipt["gitattributes_non_text_exemptions"],
        "recorded_findings": findings,
        "limits": [
            "Offline static preflight only; live CI and repository-assurance gates remain separate.",
            "Recorded mutable findings are preserved verbatim without mutating existing main files.",
        ],
    }


def _format_grouped_findings_md(findings: list[dict[str, Any]]) -> list[str]:
    """Render recorded findings strictly within 80 characters per line."""
    if not findings:
        return ["No mutable repository health findings observed."]

    lines: list[str] = [
        "Real mutable findings observed on `main` are preserved verbatim in",
        "[receipt.json](receipt.json) and [review.json](review.json):",
        "",
    ]
    by_code_dir: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for item in findings:
        code = str(item["code"])
        path = str(item["path"])
        parent = Path(path).parent.as_posix()
        by_code_dir.setdefault((code, parent), []).append(item)

    for (code, parent), items in sorted(by_code_dir.items()):
        if len(items) == 1:
            path = str(items[0]["path"])
            line_no = items[0]["line"]
            loc = f"{path}:{line_no}" if line_no is not None else path
            if len(loc) + 4 <= DEFAULT_MD013_LIMIT:
                lines.append(f"- `{code}`:")
                lines.append(f"  `{loc}`")
                continue
        prefix = "." if parent == "." else f"{parent}/"
        lines.append(f"- `{code}` ({len(items)} file(s)):")
        if len(prefix) + 4 <= DEFAULT_MD013_LIMIT:
            lines.append(f"  `{prefix}`")
        elif len(items) == 1:
            fname = Path(str(items[0]["path"])).name
            note = f"  `{fname}` (see `receipt.json`)"
            lines.append(note if len(note) <= DEFAULT_MD013_LIMIT else "  See `receipt.json`.")
        else:
            lines.append("  See `receipt.json` for full paths.")
    return lines


def render_readme_markdown(receipt: dict[str, Any], out_dir_rel: str | None) -> str:
    """Render an MD013/MD022/MD047-compliant qualification README (<=80 chars/line)."""
    summary = cast(dict[str, Any], receipt["summary"])
    findings = cast(list[dict[str, Any]], receipt["findings"])
    exemptions = cast(list[str], receipt["gitattributes_non_text_exemptions"])
    revision = str(receipt["source_revision"])
    short_rev = revision[:8] if len(revision) >= 8 else revision
    findings_by_code = cast(dict[str, int], summary["findings_by_code"])

    lines: list[str] = [
        "# A03 Universal Health Offline Preflight Qualification",
        "",
        f"Work package: `{WORK_PACKAGE_ID}` (`{MILESTONE_ID}`).",
        f"Source revision: `{revision}` (`{short_rev}`).",
        f"Audit date: `{receipt['audit_date']}`.",
        "Promotion state: `promotes_a03: false`, `promotes_milestones: false`.",
        "",
        "## Artifacts",
        "",
        "- [receipt.json](receipt.json): full repository preflight audit.",
        "- [review.json](review.json): SHA-256 bound deterministic review.",
        "",
        "## Audit Summary",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Tracked entries inspected | {summary['total_tracked_entries']} |",
        f"| Mutable text files scanned | {summary['mutable_text_files_scanned']} |",
        f"| JSON files scanned | {summary['json_files_scanned']} |",
        f"| Mutable Markdown files scanned | {summary['markdown_files_scanned']} |",
        f"| Workflow YAML files scanned | {summary['workflow_files_scanned']} |",
        f"| Skipped immutable releases | {summary['skipped_immutable_releases']} |",
        f"| Skipped immutable Markdown | {summary['skipped_immutable_markdown']} |",
        f"| Skipped .gitattributes -text | {summary['skipped_gitattributes_non_text']} |",
        f"| Skipped binary or gzip | {summary['skipped_binary_or_gzip']} |",
        f"| Skipped symlinks or gitlinks | {summary['skipped_symlinks_or_gitlinks']} |",
        f"| Recorded findings | {summary['finding_count']} |",
        "",
        "## Findings by Code",
        "",
    ]
    if findings_by_code:
        lines.extend(["| Finding Code | Count |", "| --- | ---: |"])
        for code, count in sorted(findings_by_code.items()):
            lines.append(f"| `{code}` | {count} |")
    else:
        lines.append("None.")

    lines.extend(["", "## Recorded Findings", ""])
    lines.extend(_format_grouped_findings_md(findings))

    lines.extend(["", "## Repository Config Exemptions", ""])
    lines.extend(
        [
            "Exemptions are loaded directly from repository config files:",
            "",
            "- `research/releases/**`: immutable release subtree.",
            "- `.github/health-immutable-markdown.json`: SHA-256-verified",
            "  immutable Markdown files.",
            "- `.gitattributes` `-text` rules: binary patterns and frozen",
            "  provider artifacts.",
        ]
    )
    if exemptions:
        lines.append("")
        lines.append("Applied `.gitattributes` `-text` file exemptions:")
        lines.append("")
        for rel_path in exemptions:
            if len(rel_path) + 4 <= DEFAULT_MD013_LIMIT:
                lines.append(f"- `{rel_path}`")
            else:
                note = f"- `{Path(rel_path).name}` (see `receipt.json`)"
                lines.append(note if len(note) <= DEFAULT_MD013_LIMIT else "- See `receipt.json`.")

    audit_day = _audit_day(receipt["audit_date"])
    lines.extend(
        [
            "",
            "## Reproduction",
            "",
            "Run from a clean checkout of the recorded revision. Use a fresh output",
            "directory. Keep the same relative path for a repository-local review.",
            "",
        ]
    )
    # Keep a simple repository-relative example when it fits. External paths
    # belong to the invoking machine and need an explicit local destination.
    if (
        out_dir_rel
        and re.fullmatch(r"[A-Za-z0-9_./-]+", out_dir_rel)
        and not out_dir_rel.startswith(("/", "-"))
        and ".." not in Path(out_dir_rel).parts
        and len(f"  --out-dir {out_dir_rel} \\") <= DEFAULT_MD013_LIMIT
    ):
        destination = out_dir_rel
    else:
        lines.extend(["Set `AUDIT_OUT` to an absolute path and run from the repository root.", ""])
        destination = '"${AUDIT_OUT:?Set AUDIT_OUT to an absolute path}"'
    lines.extend(
        [
            "```sh",
            "python3 scripts/a03_universal_health_preflight.py audit-repo \\",
            "  --repo-root . \\",
            f"  --out-dir {destination} \\",
            f"  --audit-date {audit_day}",
            "```",
            "",
            "## Scope and Non-Goals",
            "",
            "- Offline deterministic preflight; modifies no existing files on `main`.",
            "- Does not promote `A03.universal_health` or any milestone.",
            "- Hosted CI and `repository-assurance.yml` gates remain separate.",
        ]
    )
    return "\n".join(lines) + "\n"


def _ensure_writable_targets(out_dir: Path, filenames: tuple[str, ...], overwrite: bool) -> None:
    if overwrite:
        return
    existing = [name for name in filenames if (out_dir / name).exists()]
    if existing:
        joined = ", ".join(existing)
        raise FileExistsError(
            f"Refusing to overwrite existing file(s) in {out_dir}: {joined}. "
            "Pass --overwrite to replace."
        )


def write_audit_artifacts(
    repo_root: Path,
    out_dir: Path,
    *,
    overwrite: bool = False,
    audit_date: str = DEFAULT_AUDIT_DATE,
    source_revision: str | None = None,
) -> dict[str, Any]:
    """Run repository audit and write `receipt.json`, `review.json`, and `README.md`."""
    _ensure_writable_targets(out_dir, ("receipt.json", "review.json", "README.md"), overwrite)
    receipt = audit_repository(
        repo_root,
        audit_date=audit_date,
        source_revision=source_revision,
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    receipt_bytes = (json.dumps(receipt, indent=2) + "\n").encode("utf-8")
    receipt_path = out_dir / "receipt.json"
    receipt_path.write_bytes(receipt_bytes)
    receipt_sha256 = _sha256_bytes(receipt_bytes)

    resolved_root = repo_root.resolve()
    resolved_out = out_dir.resolve()
    if resolved_out.is_relative_to(resolved_root):
        out_dir_rel = resolved_out.relative_to(resolved_root).as_posix()
        receipt_rel = f"{out_dir_rel}/receipt.json"
    else:
        out_dir_rel = None
        receipt_rel = "receipt.json"

    review = build_review_artifact(receipt, receipt_rel, receipt_sha256)
    review_path = out_dir / "review.json"
    review_path.write_text(json.dumps(review, indent=2) + "\n", encoding="utf-8")

    readme_text = render_readme_markdown(receipt, out_dir_rel)
    readme_path = out_dir / "README.md"
    readme_path.write_text(readme_text, encoding="utf-8")
    return receipt


def _write_clean_fixture_repo(root: Path) -> None:
    """Create a minimal clean synthetic repository fixture for positive/negative controls."""
    (root / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (root / "research" / "releases" / "2026-01-01").mkdir(parents=True, exist_ok=True)
    (root / "docs").mkdir(parents=True, exist_ok=True)

    (root / ".github" / "workflows" / "ci.yml").write_text(
        "name: CI\non: [push]\njobs:\n  check:\n    runs-on: ubuntu-24.04\n",
        encoding="utf-8",
    )
    (root / "docs" / "guide.md").write_text(
        "# Guide\n\nClean short prose.\n",
        encoding="utf-8",
    )
    (root / "README.md").write_text(
        "# Demo\n\n"
        "See [guide](docs/guide.md), [ref-guide][guide-doc],\n"
        "[guide-collapsed][], and [anchor](#demo).\n\n"
        "[guide-doc]: docs/guide.md\n"
        '[guide-collapsed]: <docs/guide.md#guide> "Guide"\n',
        encoding="utf-8",
    )
    (root / "config.json").write_text('{"alpha": 1, "beta": true}\n', encoding="utf-8")
    (root / "tool.py").write_text('"""Demo."""\n\nVALUE = 1\n', encoding="utf-8")
    # Immutable release with intentional CRLF and no EOF newline must be skipped.
    (root / "research" / "releases" / "2026-01-01" / "frozen.txt").write_bytes(
        b"frozen\r\nno-newline"
    )
    # Immutable Markdown exemption with matching SHA-256 must be skipped.
    exempt_bytes = (
        b"# Exempt\nThis line deliberately exceeds eighty characters with multiple words "
        b"beyond column eighty to test SHA-256 exemption.\n"
    )
    (root / "docs" / "frozen.md").write_bytes(exempt_bytes)
    exempt_manifest = {
        "schema_version": 1,
        "files": [{"path": "docs/frozen.md", "sha256": _sha256_bytes(exempt_bytes)}],
    }
    (root / IMMUTABLE_MARKDOWN_PATH).write_text(
        json.dumps(exempt_manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    # Frozen provider artifact exempted via .gitattributes -text.
    (root / ".gitattributes").write_text(
        "*.pdf -text\ndocs/provider-frozen.txt -text -diff\n",
        encoding="utf-8",
    )
    (root / "docs" / "provider-frozen.txt").write_bytes(b"provider\r\nno-eof")
    (root / "docs" / "sample.gz").write_bytes(GZIP_MAGIC + b"\x08\x00gzipdata")


def run_control_suite() -> dict[str, Any]:
    """Execute deterministic positive and negative controls in isolated temp directories."""
    results: list[dict[str, Any]] = []

    def _record(name: str, passed: bool, expected: str, observed: str) -> None:
        results.append(
            {
                "control": name,
                "passed": passed,
                "expected": expected,
                "observed": observed,
            }
        )

    with tempfile.TemporaryDirectory() as tmp_str:
        base = Path(tmp_str)

        # 1. Positive control: clean repository with immutable exemptions.
        clean_repo = base / "clean"
        _write_clean_fixture_repo(clean_repo)
        clean_receipt = audit_repository(clean_repo, source_revision="0" * 40)
        _record(
            "positive_clean_repo",
            clean_receipt["summary"]["finding_count"] == 0,
            "0 findings",
            f"{clean_receipt['summary']['finding_count']} findings",
        )

        # Negative controls mapped to expected finding code, target relative path, and raw bytes.
        cases: tuple[tuple[str, str, str, bytes], ...] = (
            (
                "negative_missing_eof_newline",
                "missing_eof_newline",
                ".github/workflows/ci.yml",
                b"name: CI\non: [push]",
            ),
            (
                "negative_crlf_line_ending",
                "crlf_line_ending",
                "tool.py",
                b"VALUE = 1\r\n",
            ),
            (
                "negative_nul_byte",
                "nul_byte_detected",
                "tool.py",
                b"VALUE = 1\x00\n",
            ),
            (
                "negative_invalid_utf8",
                "invalid_utf8",
                "notes.txt",
                b"bad\xff\xfe\n",
            ),
            (
                "negative_json_duplicate_key",
                "json_duplicate_key",
                "config.json",
                b'{"k": 1, "k": 2}\n',
            ),
            (
                "negative_json_syntax_error",
                "json_syntax_error",
                "config.json",
                b'{"k": }\n',
            ),
            (
                "negative_json_nan",
                "json_syntax_error",
                "config.json",
                b'{"val": NaN}\n',
            ),
            (
                "negative_json_infinity",
                "json_syntax_error",
                "config.json",
                b'{"val": Infinity}\n',
            ),
            (
                "negative_json_neg_infinity",
                "json_syntax_error",
                "config.json",
                b'{"val": -Infinity}\n',
            ),
            (
                "negative_md013_overflow",
                "md013_line_length",
                "README.md",
                ("# Demo\n\n" + ("word " * 20).strip() + "\n").encode("utf-8"),
            ),
            (
                "negative_md022_heading_spacing",
                "md022_heading_blank_lines",
                "README.md",
                b"# Demo\nNo blank line after heading.\n",
            ),
            (
                "negative_md047_multiple_newlines",
                "md047_single_trailing_newline",
                "README.md",
                b"# Demo\n\nBody.\n\n",
            ),
            (
                "negative_md_broken_local_link",
                "md_broken_local_link",
                "README.md",
                b"# Demo\n\nSee [missing](docs/nope.md).\n",
            ),
            (
                "negative_md_link_path_traversal",
                "md_link_path_traversal",
                "README.md",
                b"# Demo\n\nSee [escape](../../../etc/hosts).\n",
            ),
            (
                "negative_md_broken_ref_link",
                "md_broken_local_link",
                "README.md",
                b"# Demo\n\nSee [missing][ref].\n\n[ref]: docs/nope.md\n",
            ),
            (
                "negative_md_ref_link_path_traversal",
                "md_link_path_traversal",
                "README.md",
                b"# Demo\n\nSee [escape][].\n\n[escape]: ../../../etc/hosts\n",
            ),
            (
                "negative_workflow_trailing_whitespace",
                "workflow_trailing_whitespace",
                ".github/workflows/ci.yml",
                b"name: CI   \non: [push]\n",
            ),
            (
                "negative_immutable_markdown_tampered",
                "immutable_markdown_digest_mismatch",
                "docs/frozen.md",
                b"# Tampered\n\nEdited.\n",
            ),
        )

        for name, expected_code, rel_target, payload in cases:
            repo_dir = base / name
            _write_clean_fixture_repo(repo_dir)
            (repo_dir / rel_target).write_bytes(payload)
            rec = audit_repository(repo_dir, source_revision="0" * 40)
            codes = sorted(cast(dict[str, int], rec["summary"]["findings_by_code"]).keys())
            _record(
                name,
                expected_code in codes,
                f"code {expected_code}",
                f"codes {codes}",
            )

        # Overwrite refusal control.
        out_dir = base / "overwrite_check"
        write_audit_artifacts(clean_repo, out_dir, overwrite=False, source_revision="0" * 40)
        refused = False
        try:
            write_audit_artifacts(clean_repo, out_dir, overwrite=False, source_revision="0" * 40)
        except FileExistsError:
            refused = True
        _record(
            "negative_overwrite_refusal",
            refused,
            "FileExistsError without --overwrite",
            "FileExistsError raised" if refused else "unexpectedly overwrote",
        )

    all_passed = all(bool(item["passed"]) for item in results)
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "offline_only": True,
        "promotes_a03": False,
        "promotes_milestones": False,
        "all_controls_passed": all_passed,
        "control_count": len(results),
        "passed_count": sum(1 for item in results if item["passed"]),
        "controls": results,
    }


def write_control_artifacts(
    out_dir: Path,
    *,
    overwrite: bool = False,
    audit_date: str = DEFAULT_AUDIT_DATE,
) -> dict[str, Any]:
    """Execute control suite and write `controls_receipt.json` to `out_dir`."""
    _ensure_writable_targets(out_dir, ("controls_receipt.json",), overwrite)
    report = run_control_suite()
    report["audit_date"] = _audit_day(audit_date)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "controls_receipt.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit_parser = subparsers.add_parser(
        "audit-repo",
        help="Audit a repository checkout and write receipt.json, review.json, and README.md.",
    )
    audit_parser.add_argument("--repo-root", type=Path, required=True)
    audit_parser.add_argument("--out-dir", type=Path, required=True)
    audit_parser.add_argument("--overwrite", action="store_true")
    audit_parser.add_argument("--audit-date", default=DEFAULT_AUDIT_DATE)
    audit_parser.add_argument("--source-revision", default=None)

    controls_parser = subparsers.add_parser(
        "verify-controls",
        help="Run deterministic positive and negative controls and write controls_receipt.json.",
    )
    controls_parser.add_argument("--out-dir", type=Path, required=True)
    controls_parser.add_argument("--overwrite", action="store_true")
    controls_parser.add_argument("--audit-date", default=DEFAULT_AUDIT_DATE)

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        if args.command == "audit-repo":
            receipt = write_audit_artifacts(
                args.repo_root,
                args.out_dir,
                overwrite=bool(args.overwrite),
                audit_date=str(args.audit_date),
                source_revision=cast(str | None, args.source_revision),
            )
            return 0 if receipt["summary"]["finding_count"] == 0 else 1

        report = write_control_artifacts(
            args.out_dir,
            overwrite=bool(args.overwrite),
            audit_date=str(args.audit_date),
        )
        return 0 if report["all_controls_passed"] else 1
    except (FileExistsError, FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
