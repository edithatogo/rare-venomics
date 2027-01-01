#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline FAIR research software metadata and release-manifest assurance audit."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from historical_release_source import frozen_source

WORK_PACKAGE_ID = "WP-A04-A06-FAIR-RELEASE-01"
MILESTONES: tuple[str, str] = ("A04.fair_research_software", "A06.release_assurance")
EXPECTED_LICENSE = "Apache-2.0"
METH_QC_MEMBER = "crates/meth-qc"
METH_QC_LICENSE = "GPL-2.0-or-later"
METH_ENRICHMENT_MEMBER = "crates/meth-enrichment"
METH_ENRICHMENT_LICENSE = "GPL-2.0-only"
# Reviewed complete texts: changes require a new explicit licence disposition.
METH_QC_LICENSE_SHA256 = "aaf135472f81c5b4a0dca9367e5bb5e9750032b5bebe5442b36e4c0a47430df3"
METH_QC_NOTICE_SHA256 = "26d13c96627a56f5e2962dbef8d8126e209c31a081f42c79b1ef55897c7547ca"
GPL3_LICENSE_SHA256 = "fb981668c18a279e285fc4d83fba1e836cc84dd4daa73c9697d3cfd2d8aca6e0"
METH_ENRICHMENT_LICENSE_SHA256 = "aaf135472f81c5b4a0dca9367e5bb5e9750032b5bebe5442b36e4c0a47430df3"
METH_ENRICHMENT_NOTICE_SHA256 = "ebb6a44b1ad9e9dbd10560ecdd7471f852aa5da524c76aead6c33125b1a7587f"
EXPECTED_REPOSITORY_URL = "https://github.com/edithatogo/rare-venomics"
EXPECTED_TITLE = "Rare Venomics"
PUBLICATION_PATH = "research/qualification/software-release-2026-12-16/publication.json"
# The published archive and a later preview share a version. Pin the reviewed receipt bytes.
REVIEWED_PUBLICATION_SHA256 = "6550bcc3fda2e24647bee29be8de63b072e9307e20de4052adfc69062b780821"
SPDX_SCAN_LINE_LIMIT = 15

GIT_SHA_RE = re.compile(r"[0-9a-f]{40}")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DOI_RE = re.compile(r"(?<![0-9A-Za-z])10\.\d{4,9}/[A-Za-z0-9._;()/-]+")
RELEASE_TAG_RE = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?")
SPDX_HEADER_RE = re.compile(r"SPDX-License-Identifier:[ \t]*([A-Za-z0-9.+()-]+)")
SPDX_URL_RE = re.compile(r"^https?://spdx\.org/licenses/([A-Za-z0-9.+-]+?)(?:\.html|\.json)?$")
CFF_KV_RE = re.compile(r"^([A-Za-z0-9_-]+):[ \t]*(.*)$")
INTERNAL_REPOS: tuple[str, ...] = (
    "edithatogo/rare-venomics",
    "edithatogo/rare-omics-atlas",
)


@dataclass(frozen=True)
class AuditFinding:
    """Single deterministic finding detected during the FAIR and release audit."""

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


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().rstrip("/")
    return cleaned if cleaned else None


def _normalize_license(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    match = SPDX_URL_RE.fullmatch(cleaned)
    if match is not None:
        return match.group(1)
    return cleaned


def _parse_cff_scalars(text: str) -> dict[str, str]:
    """Parse top-level scalar key-value pairs from a CITATION.cff document."""
    scalars: dict[str, str] = {}
    for line in text.splitlines():
        if not line or line[0] in (" ", "\t", "#"):
            continue
        match = CFF_KV_RE.match(line)
        if match is None:
            continue
        key = match.group(1)
        raw_val = match.group(2).strip()
        if len(raw_val) >= 2 and raw_val[0] == raw_val[-1] and raw_val[0] in ("'", '"'):
            raw_val = raw_val[1:-1]
        scalars[key] = raw_val
    return scalars


def _find_dois(text: str) -> list[str]:
    return sorted(set(DOI_RE.findall(text)))


def _as_dict(value: object) -> dict[str, Any] | None:
    if isinstance(value, dict):
        return cast(dict[str, Any], value)
    return None


def _as_str(value: object) -> str | None:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    return None


def _normalize_doi(value: object) -> str | None:
    """Accept a complete DOI or its exact HTTPS resolver form, never a substring."""
    if not isinstance(value, str):
        return None
    doi = value.removeprefix("https://doi.org/")
    return doi if DOI_RE.fullmatch(doi) is not None else None


def _published_timestamp(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value).utcoffset() is not None
    except ValueError:
        return False


def _audit_publication_receipt(repo_root: Path) -> dict[str, Any]:
    """Check retained publication identities offline; do not infer a live deposit."""
    path = repo_root / PUBLICATION_PATH
    result: dict[str, Any] = {"path": PUBLICATION_PATH, "exists": path.is_file(), "verified": False}
    if not result["exists"]:
        return result
    try:
        raw = path.read_bytes()
        parsed: object = json.loads(raw)
    except (OSError, UnicodeError, json.JSONDecodeError):
        result["error"] = "publication receipt is unreadable or invalid JSON"
        return result
    result["sha256"] = hashlib.sha256(raw).hexdigest()
    data = _as_dict(parsed)
    if data is None:
        result["error"] = "publication receipt must be a JSON object"
        return result

    source = _as_dict(data.get("source")) or {}
    github = _as_dict(data.get("github_release")) or {}
    zenodo = _as_dict(data.get("zenodo")) or {}
    archive = _as_dict(data.get("archive")) or {}
    build = _as_dict(archive.get("extracted_build")) or {}
    deposited = _as_dict(zenodo.get("file")) or {}
    commit, tree, tag = source.get("commit"), source.get("tree"), source.get("tag")
    record_id = zenodo.get("record_id")
    doi = _normalize_doi(zenodo.get("version_doi"))
    archive_sha, archive_bytes = archive.get("github_zip_sha256"), archive.get("github_zip_bytes")
    repository = "edithatogo/rare-venomics"
    archive_key = f"{repository}-{tag}.zip"
    checks = {
        "reviewed_receipt": result["sha256"] == REVIEWED_PUBLICATION_SHA256,
        "schema_and_repository": type(data.get("schema_version")) is int
        and data["schema_version"] == 1
        and data.get("repository") == repository,
        "source_identity": isinstance(commit, str)
        and GIT_SHA_RE.fullmatch(commit) is not None
        and isinstance(tree, str)
        and GIT_SHA_RE.fullmatch(tree) is not None
        and isinstance(tag, str)
        and RELEASE_TAG_RE.fullmatch(tag) is not None
        and source.get("tag_target_verified") is True
        and source.get("tag_ref_url")
        == f"https://api.github.com/repos/{repository}/git/ref/tags/{tag}"
        and build.get("source_revision") == commit,
        "github_publication": type(github.get("id")) is int
        and github["id"] > 0
        and github.get("draft") is False
        and _published_timestamp(github.get("published_at"))
        and github.get("target_commitish") == commit
        and github.get("url") == f"{EXPECTED_REPOSITORY_URL}/releases/tag/{tag}",
        "zenodo_publication": type(record_id) is int
        and record_id > 0
        and doi == f"10.5281/zenodo.{record_id}"
        and zenodo.get("status") == "published"
        and zenodo.get("state") == "done"
        and zenodo.get("version") == tag
        and zenodo.get("url") == f"https://zenodo.org/records/{record_id}"
        and zenodo.get("api_url") == f"https://zenodo.org/api/records/{record_id}",
        "archive_identity": isinstance(archive_sha, str)
        and SHA256_RE.fullmatch(archive_sha) is not None
        and type(archive_bytes) is int
        and archive_bytes > 0
        and type(deposited.get("bytes")) is int
        and deposited["bytes"] == archive_bytes
        and deposited.get("independent_sha256") == archive_sha
        and deposited.get("exact_github_release_zip") is True
        and deposited.get("key") == archive_key
        and deposited.get("url")
        == f"https://zenodo.org/api/records/{record_id}/files/{archive_key}/content",
    }
    result["checks"] = checks
    if all(checks.values()):
        result.update(verified=True, doi=doi, version=cast(str, tag)[1:], source_revision=commit)
    return result


def _audit_metadata_dois(
    rel: str,
    dois: list[str],
    explicit: list[object],
    version: object,
    repository_matches: bool,
    publication: dict[str, Any],
    findings: list[AuditFinding],
) -> None:
    if not dois and not explicit and not publication["exists"]:
        return  # Unpublished metadata may omit a DOI and a publication receipt.
    if (
        publication["verified"]
        and repository_matches
        and version == publication["version"]
        and explicit
        and all(_normalize_doi(value) == publication["doi"] for value in [*dois, *explicit])
    ):
        return
    findings.append(
        AuditFinding(
            "fabricated_or_unverified_doi",
            "metadata",
            rel,
            "DOI, version and repository must match a valid published release receipt at "
            f"{PUBLICATION_PATH}",
        )
    )


def _audit_citation_cff(
    repo_root: Path, findings: list[AuditFinding], publication: dict[str, Any]
) -> dict[str, Any]:
    rel = "CITATION.cff"
    path = repo_root / rel
    if not path.is_file():
        findings.append(AuditFinding("missing_metadata_file", "metadata", rel, "file not found"))
        return {"exists": False}

    text = path.read_text(encoding="utf-8")
    scalars = _parse_cff_scalars(text)
    license_id = _normalize_license(scalars.get("license"))
    repo_code = _normalize_url(scalars.get("repository-code"))
    url = _normalize_url(scalars.get("url"))
    title = _as_str(scalars.get("title"))
    dois = _find_dois(text)
    explicit_doi = _as_str(scalars.get("doi"))
    if explicit_doi is not None and explicit_doi not in dois:
        dois = sorted({*dois, explicit_doi})

    if license_id != EXPECTED_LICENSE:
        findings.append(
            AuditFinding(
                "license_mismatch",
                "metadata",
                rel,
                f"expected {EXPECTED_LICENSE}, got {license_id!r}",
            )
        )
    if repo_code != EXPECTED_REPOSITORY_URL or url != EXPECTED_REPOSITORY_URL:
        findings.append(
            AuditFinding(
                "repository_url_mismatch",
                "metadata",
                rel,
                f"repository-code={repo_code!r}, url={url!r}",
            )
        )
    if title != EXPECTED_TITLE:
        findings.append(
            AuditFinding(
                "title_name_mismatch",
                "metadata",
                rel,
                f"expected title {EXPECTED_TITLE!r}, got {title!r}",
            )
        )
    _audit_metadata_dois(
        rel,
        dois,
        [scalars["doi"]] if "doi" in scalars else [],
        scalars.get("version"),
        repo_code == url == EXPECTED_REPOSITORY_URL,
        publication,
        findings,
    )

    return {
        "exists": True,
        "sha256": _sha256_file(path),
        "cff_version": _as_str(scalars.get("cff-version")),
        "version": _as_str(scalars.get("version")),
        "title": title,
        "license": license_id,
        "repository_code": repo_code,
        "url": url,
        "dois_detected": dois,
    }


def _audit_codemeta(
    repo_root: Path, findings: list[AuditFinding], publication: dict[str, Any]
) -> dict[str, Any]:
    rel = "codemeta.json"
    path = repo_root / rel
    if not path.is_file():
        findings.append(AuditFinding("missing_metadata_file", "metadata", rel, "file not found"))
        return {"exists": False}

    text = path.read_text(encoding="utf-8")
    try:
        parsed: object = json.loads(text)
    except json.JSONDecodeError as exc:
        findings.append(
            AuditFinding("invalid_metadata_file", "metadata", rel, f"invalid JSON: {exc.msg}")
        )
        return {"exists": True, "valid_json": False}

    data = _as_dict(parsed)
    if data is None:
        findings.append(
            AuditFinding("invalid_metadata_file", "metadata", rel, "root must be a JSON object")
        )
        return {"exists": True, "valid_json": False}

    raw_license = _as_str(data.get("license"))
    license_id = _normalize_license(raw_license)
    code_repo = _normalize_url(_as_str(data.get("codeRepository")))
    url = _normalize_url(_as_str(data.get("url")))
    name = _as_str(data.get("name"))
    dois = _find_dois(text)
    for key in ("doi", "identifier"):
        val = _as_str(data.get(key))
        if val is not None and val not in dois:
            dois = sorted({*dois, val})

    if license_id != EXPECTED_LICENSE:
        findings.append(
            AuditFinding(
                "license_mismatch",
                "metadata",
                rel,
                f"expected {EXPECTED_LICENSE}, got {license_id!r}",
            )
        )
    if code_repo != EXPECTED_REPOSITORY_URL or url != EXPECTED_REPOSITORY_URL:
        findings.append(
            AuditFinding(
                "repository_url_mismatch",
                "metadata",
                rel,
                f"codeRepository={code_repo!r}, url={url!r}",
            )
        )
    if name != EXPECTED_TITLE:
        findings.append(
            AuditFinding(
                "title_name_mismatch",
                "metadata",
                rel,
                f"expected name {EXPECTED_TITLE!r}, got {name!r}",
            )
        )
    _audit_metadata_dois(
        rel,
        dois,
        [data[key] for key in ("doi", "identifier") if key in data],
        data.get("softwareVersion"),
        code_repo == url == EXPECTED_REPOSITORY_URL,
        publication,
        findings,
    )

    return {
        "exists": True,
        "valid_json": True,
        "sha256": _sha256_file(path),
        "name": name,
        "version": _as_str(data.get("softwareVersion")),
        "license_raw": raw_license,
        "license": license_id,
        "code_repository": code_repo,
        "url": url,
        "dois_detected": dois,
    }


def _load_toml(
    repo_root: Path, rel: str, findings: list[AuditFinding]
) -> tuple[dict[str, Any] | None, str | None]:
    path = repo_root / rel
    if not path.is_file():
        findings.append(AuditFinding("missing_metadata_file", "metadata", rel, "file not found"))
        return None, None
    try:
        parsed = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        findings.append(
            AuditFinding("invalid_metadata_file", "metadata", rel, f"invalid TOML: {exc}")
        )
        return None, None
    return parsed, _sha256_file(path)


def _audit_hf_pyproject(repo_root: Path, findings: list[AuditFinding]) -> dict[str, Any]:
    rel = "tools/hf-release/pyproject.toml"
    data, digest = _load_toml(repo_root, rel, findings)
    if data is None:
        return {"exists": (repo_root / rel).is_file()}

    project = _as_dict(data.get("project")) or {}
    name = _as_str(project.get("name"))
    raw_lic = project.get("license")
    lic_dict = _as_dict(raw_lic)
    license_id = _normalize_license(
        _as_str(lic_dict.get("text")) if lic_dict is not None else _as_str(raw_lic)
    )
    version = _as_str(project.get("version"))

    if license_id != EXPECTED_LICENSE:
        findings.append(
            AuditFinding(
                "license_mismatch",
                "metadata",
                rel,
                f"expected {EXPECTED_LICENSE}, got {license_id!r}",
            )
        )
    if name is None:
        findings.append(
            AuditFinding("title_name_mismatch", "metadata", rel, "missing project.name")
        )

    return {
        "exists": True,
        "sha256": digest,
        "name": name,
        "version": version,
        "license": license_id,
    }


def _audit_catalogue_cargo(repo_root: Path, findings: list[AuditFinding]) -> dict[str, Any]:
    rel = "tools/catalogue/Cargo.toml"
    data, digest = _load_toml(repo_root, rel, findings)
    if data is None:
        return {"exists": (repo_root / rel).is_file()}

    package = _as_dict(data.get("package")) or {}
    name = _as_str(package.get("name"))
    license_id = _normalize_license(_as_str(package.get("license")))
    version = _as_str(package.get("version"))
    publish = package.get("publish")

    if license_id != EXPECTED_LICENSE:
        findings.append(
            AuditFinding(
                "license_mismatch",
                "metadata",
                rel,
                f"expected {EXPECTED_LICENSE}, got {license_id!r}",
            )
        )
    if name is None:
        findings.append(
            AuditFinding("title_name_mismatch", "metadata", rel, "missing package.name")
        )

    return {
        "exists": True,
        "sha256": digest,
        "name": name,
        "version": version,
        "license": license_id,
        "publish": publish,
    }


def _audit_reviewed_method_disposition(
    repo_root: Path,
    member: str,
    manifest: dict[str, Any],
    workspace: dict[str, Any],
    findings: list[AuditFinding],
    *,
    expected_member: str,
) -> dict[str, Any]:
    """Check only the two named reviewed boundaries, never a generic GPL exception."""
    expected_features: dict[str, list[str]]
    expected_dependencies: dict[str, dict[str, bool]]
    if expected_member == METH_QC_MEMBER:
        name, license_id = "meth-qc", METH_QC_LICENSE
        disposition_name = "meth-qc-feature-qualified-gpl-v2"
        documents_expected = (
            (f"tools/sesame-rs/{METH_QC_MEMBER}/LICENSE", METH_QC_LICENSE_SHA256),
            (f"tools/sesame-rs/{METH_QC_MEMBER}/NOTICE.md", METH_QC_NOTICE_SHA256),
            (
                f"tools/sesame-rs/{METH_QC_MEMBER}/LICENSE-GPL-3.0-or-later",
                GPL3_LICENSE_SHA256,
            ),
            ("LICENSES/GPL-2.0-or-later.txt", METH_QC_LICENSE_SHA256),
            ("LICENSES/GPL-3.0-or-later.txt", GPL3_LICENSE_SHA256),
        )
        expected_features = {"default": [], "idat": ["dep:meth-io", "dep:meth-types"]}
        expected_dependencies = {
            "meth-io": {"workspace": True, "optional": True},
            "meth-types": {"workspace": True, "optional": True},
        }
        feature_licenses = {
            "default": METH_QC_LICENSE,
            "no-default-features": METH_QC_LICENSE,
            "idat_combined_binary": "GPL-3.0-or-later",
        }
    elif expected_member == METH_ENRICHMENT_MEMBER:
        name, license_id = "meth-enrichment", METH_ENRICHMENT_LICENSE
        disposition_name = "meth-enrichment-gpl-2.0-only-stdlib-v1"
        documents_expected = (
            (
                f"tools/sesame-rs/{METH_ENRICHMENT_MEMBER}/LICENSE",
                METH_ENRICHMENT_LICENSE_SHA256,
            ),
            (
                f"tools/sesame-rs/{METH_ENRICHMENT_MEMBER}/NOTICE.md",
                METH_ENRICHMENT_NOTICE_SHA256,
            ),
            ("LICENSES/GPL-2.0-only.txt", METH_ENRICHMENT_LICENSE_SHA256),
        )
        expected_features = {"default": []}
        expected_dependencies = {}
        feature_licenses = {
            "default": METH_ENRICHMENT_LICENSE,
            "no-default-features": METH_ENRICHMENT_LICENSE,
        }
    else:
        raise ValueError("no reviewed method licence disposition for this member")

    package = _as_dict(manifest.get("package")) or {}
    member_rel = f"tools/sesame-rs/{member}/Cargo.toml"
    expected_rel = f"tools/sesame-rs/{expected_member}/Cargo.toml"
    root = repo_root.resolve()
    checks = {
        "exact_member_path": member == expected_member,
        "canonical_manifest_path": (repo_root / member_rel).resolve() == root / expected_rel,
        "exact_package_name": package.get("name") == name,
        "explicit_license": package.get("license") == license_id,
        "no_license_file_override": "license-file" not in package,
        "not_publishable": package.get("publish") is False,
        "exact_reviewed_features": manifest.get("features") == expected_features,
        "exact_reviewed_dependencies": manifest.get("dependencies", {}) == expected_dependencies,
        "no_unreviewed_dependency_tables": all(
            manifest.get(key, {}) == {}
            for key in ("dev-dependencies", "build-dependencies", "target")
        ),
        "no_unreviewed_link_or_build": package.get("build", False) is False
        and package.get("links") is None
        and not (root / f"tools/sesame-rs/{expected_member}/build.rs").exists(),
    }
    if expected_member == METH_QC_MEMBER:
        workspace_dependencies = _as_dict(workspace.get("dependencies")) or {}
        dependencies = _as_dict(manifest.get("dependencies")) or {}
        checks["optional_dependency_flags_are_boolean"] = all(
            isinstance(dependencies.get(dependency), dict)
            and dependencies[dependency].get("workspace") is True
            and dependencies[dependency].get("optional") is True
            for dependency in ("meth-io", "meth-types")
        )
        checks["idat_dependencies_are_workspace_members"] = all(
            f"crates/{dependency}" in workspace.get("members", [])
            for dependency in ("meth-io", "meth-types")
        )
        checks["exact_optional_idat_workspace_paths"] = all(
            workspace_dependencies.get(dependency)
            == {"path": f"crates/{dependency}", "default-features": False}
            and isinstance(workspace_dependencies.get(dependency), dict)
            and workspace_dependencies[dependency].get("default-features") is False
            for dependency in ("meth-io", "meth-types")
        )
    for check, passed in checks.items():
        if not passed:
            findings.append(
                AuditFinding(
                    "license_mismatch",
                    "metadata",
                    member_rel,
                    f"{name} licence disposition failed: {check}",
                )
            )

    documents: list[dict[str, Any]] = []
    for rel, expected_sha256 in documents_expected:
        path = repo_root / rel
        regular_file = path.is_file() and path.resolve() == root / rel
        digest = _sha256_file(path) if regular_file else None
        verified = digest == expected_sha256
        documents.append(
            {
                "path": rel,
                "regular_file": regular_file,
                "sha256": digest,
                "expected_sha256": expected_sha256,
                "matches_reviewed_text": verified,
            }
        )
        if not verified:
            findings.append(
                AuditFinding(
                    "license_mismatch",
                    "metadata",
                    rel,
                    f"{name} requires the complete reviewed licence or provenance notice",
                )
            )
    return {
        "name": disposition_name,
        "checks": checks,
        "documents": documents,
        "feature_licenses": feature_licenses,
        "gpl_v2_only_idat_combination_permitted": False,
        "verified": all(checks.values())
        and all(document["matches_reviewed_text"] for document in documents),
    }


def _audit_sesame_cargo(repo_root: Path, findings: list[AuditFinding]) -> dict[str, Any]:
    rel = "tools/sesame-rs/Cargo.toml"
    data, digest = _load_toml(repo_root, rel, findings)
    if data is None:
        return {"exists": (repo_root / rel).is_file()}

    workspace = _as_dict(data.get("workspace")) or {}
    ws_pkg = _as_dict(workspace.get("package")) or {}
    license_id = _normalize_license(_as_str(ws_pkg.get("license")))
    version = _as_str(ws_pkg.get("version"))
    publish = ws_pkg.get("publish")
    raw_members = workspace.get("members")
    members = (
        [item for item in cast(list[object], raw_members) if isinstance(item, str)]
        if isinstance(raw_members, list)
        else []
    )

    if license_id != EXPECTED_LICENSE:
        findings.append(
            AuditFinding(
                "license_mismatch",
                "metadata",
                rel,
                f"expected {EXPECTED_LICENSE}, got {license_id!r}",
            )
        )
    if not members:
        findings.append(
            AuditFinding("title_name_mismatch", "metadata", rel, "missing workspace.members")
        )

    if isinstance(raw_members, list) and (
        len(members) != len(cast(list[object], raw_members)) or len(members) != len(set(members))
    ):
        findings.append(
            AuditFinding(
                "license_mismatch",
                "metadata",
                rel,
                "workspace member identities must be unique literal strings",
            )
        )

    member_records: list[dict[str, Any]] = []
    for member in sorted(members):
        member_rel = f"tools/sesame-rs/{member}/Cargo.toml"
        m_data, m_digest = _load_toml(repo_root, member_rel, findings)
        if m_data is None:
            member_records.append({"member": member, "exists": (repo_root / member_rel).is_file()})
            continue
        m_pkg = _as_dict(m_data.get("package")) or {}
        m_name = _as_str(m_pkg.get("name"))
        m_lic_raw = m_pkg.get("license")
        m_lic_dict = _as_dict(m_lic_raw)
        if m_lic_dict is not None and m_lic_dict.get("workspace") is True:
            resolved_lic = license_id
            inherited = True
        else:
            resolved_lic = _normalize_license(_as_str(m_lic_raw))
            inherited = False
        disposition = None
        if member == METH_QC_MEMBER or m_name == "meth-qc":
            disposition = _audit_reviewed_method_disposition(
                repo_root, member, m_data, workspace, findings, expected_member=METH_QC_MEMBER
            )
        elif member == METH_ENRICHMENT_MEMBER or m_name == "meth-enrichment":
            disposition = _audit_reviewed_method_disposition(
                repo_root,
                member,
                m_data,
                workspace,
                findings,
                expected_member=METH_ENRICHMENT_MEMBER,
            )
        if (
            member not in (METH_QC_MEMBER, METH_ENRICHMENT_MEMBER)
            and resolved_lic != EXPECTED_LICENSE
        ):
            findings.append(
                AuditFinding(
                    "license_mismatch",
                    "metadata",
                    member_rel,
                    f"expected {EXPECTED_LICENSE}, got {resolved_lic!r}",
                )
            )
        member_records.append(
            {
                "member": member,
                "exists": True,
                "sha256": m_digest,
                "name": m_name,
                "license": resolved_lic,
                "license_inherited_from_workspace": inherited,
                "license_disposition": disposition,
            }
        )

    return {
        "exists": True,
        "sha256": digest,
        "version": version,
        "license": license_id,
        "publish": publish,
        "members": member_records,
    }


def _audit_rights_boundary(repo_root: Path, findings: list[AuditFinding]) -> dict[str, Any]:
    readme_path = repo_root / "README.md"
    dataset_rights_path = repo_root / "research" / "dataset-rights.md"
    software_release_path = repo_root / "research" / "software-release.md"

    readme_exists = readme_path.is_file()
    readme_lower = readme_path.read_text(encoding="utf-8").lower() if readme_exists else ""
    mentions_apache = "apache-2.0" in readme_lower or "apache license" in readme_lower
    mentions_separation = "does not relicense" in readme_lower or "separate rights" in readme_lower
    dataset_rights_exists = dataset_rights_path.is_file()
    software_release_exists = software_release_path.is_file()

    boundary_ok = (
        readme_exists and mentions_apache and mentions_separation and dataset_rights_exists
    )
    if not boundary_ok:
        findings.append(
            AuditFinding(
                "missing_rights_boundary",
                "metadata",
                "README.md",
                "code-vs-dataset rights boundary statement or research/dataset-rights.md missing",
            )
        )

    return {
        "rights_boundary_documented": boundary_ok,
        "readme_exists": readme_exists,
        "readme_mentions_code_license": mentions_apache,
        "readme_separates_dataset_rights": mentions_separation,
        "dataset_rights_doc_exists": dataset_rights_exists,
        "software_release_doc_exists": software_release_exists,
    }


def audit_metadata_consistency(repo_root: Path, findings: list[AuditFinding]) -> dict[str, Any]:
    """Cross-check software metadata consistency, DOI non-fabrication, and rights boundary."""
    publication = _audit_publication_receipt(repo_root)
    citation = _audit_citation_cff(repo_root, findings, publication)
    codemeta = _audit_codemeta(repo_root, findings, publication)
    hf_pyproject = _audit_hf_pyproject(repo_root, findings)
    catalogue_cargo = _audit_catalogue_cargo(repo_root, findings)
    sesame_cargo = _audit_sesame_cargo(repo_root, findings)
    rights_boundary = _audit_rights_boundary(repo_root, findings)

    metadata_findings = [item for item in findings if item.scope == "metadata"]
    return {
        "expected_license": EXPECTED_LICENSE,
        "expected_repository_url": EXPECTED_REPOSITORY_URL,
        "expected_title": EXPECTED_TITLE,
        "doi_non_fabrication_passed": not any(
            item.code == "fabricated_or_unverified_doi" for item in metadata_findings
        ),
        "all_licenses_consistent": not any(
            item.code in ("license_mismatch", "missing_metadata_file", "invalid_metadata_file")
            for item in metadata_findings
        ),
        "citation_cff": citation,
        "codemeta_json": codemeta,
        "publication_receipt": publication,
        "hf_release_pyproject": hf_pyproject,
        "catalogue_cargo": catalogue_cargo,
        "sesame_rs_cargo": sesame_cargo,
        "rights_boundary": rights_boundary,
    }


def _scan_spdx_headers(files: list[Path]) -> dict[str, Any]:
    with_header = 0
    ids: Counter[str] = Counter()
    for path in files:
        head_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[
            :SPDX_SCAN_LINE_LIMIT
        ]
        found_in_file: str | None = None
        for line in head_lines:
            match = SPDX_HEADER_RE.search(line)
            if match is not None:
                found_in_file = match.group(1)
                break
        if found_in_file is not None:
            with_header += 1
            ids[found_in_file] += 1
    total = len(files)
    without_header = total - with_header
    ratio = round(with_header / total, 6) if total > 0 else 0.0
    return {
        "total": total,
        "with_spdx_header": with_header,
        "without_spdx_header": without_header,
        "coverage_ratio": ratio,
        "spdx_identifiers": dict(sorted(ids.items())),
    }


def audit_spdx_and_licenses(repo_root: Path, findings: list[AuditFinding]) -> dict[str, Any]:
    """Audit root license files and report honest SPDX header coverage without fabrication."""
    license_path = repo_root / "LICENSE"
    license_exists = license_path.is_file()
    license_is_apache2 = False
    license_sha256: str | None = None
    license_size: int | None = None
    if license_exists:
        raw = license_path.read_bytes()
        license_size = len(raw)
        license_sha256 = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8", errors="replace")
        license_is_apache2 = "Apache License" in text and "Version 2.0" in text
    if not license_exists or not license_is_apache2:
        findings.append(
            AuditFinding(
                "missing_or_invalid_license_file",
                "licensing",
                "LICENSE",
                "root LICENSE file is missing or does not contain Apache License Version 2.0",
            )
        )

    notice_path = repo_root / "NOTICE"
    notice_exists = notice_path.is_file()
    notice_info: dict[str, Any] = {"exists": notice_exists}
    if notice_exists:
        notice_info["size_bytes"] = notice_path.stat().st_size
        notice_info["sha256"] = _sha256_file(notice_path)

    licenses_dir = repo_root / "LICENSES"
    licenses_dir_exists = licenses_dir.is_dir()
    licenses_dir_files = (
        sorted(p.name for p in licenses_dir.iterdir() if p.is_file()) if licenses_dir_exists else []
    )

    scripts_dir = repo_root / "scripts"
    py_files = (
        sorted(p for p in scripts_dir.glob("*.py") if p.is_file()) if scripts_dir.is_dir() else []
    )
    tools_dir = repo_root / "tools"
    rs_files = (
        sorted(p for p in tools_dir.rglob("*.rs") if p.is_file()) if tools_dir.is_dir() else []
    )

    py_cov = _scan_spdx_headers(py_files)
    rs_cov = _scan_spdx_headers(rs_files)
    total_scanned = int(py_cov["total"]) + int(rs_cov["total"])
    total_with_header = int(py_cov["with_spdx_header"]) + int(rs_cov["with_spdx_header"])
    full_coverage = total_scanned > 0 and total_with_header == total_scanned

    return {
        "root_license": {
            "exists": license_exists,
            "is_apache_2_0": license_is_apache2,
            "size_bytes": license_size,
            "sha256": license_sha256,
        },
        "root_notice": notice_info,
        "licenses_directory": {
            "exists": licenses_dir_exists,
            "files": licenses_dir_files,
        },
        "scripts_py": py_cov,
        "tools_rs": rs_cov,
        "full_spdx_header_coverage": full_coverage,
        "spdx_compliance_fabricated": False,
    }


def _resolve_local_path(
    repo_root_resolved: Path, manifest_dir: Path, raw_path: str
) -> tuple[Path | None, bool]:
    if Path(raw_path).is_absolute():
        return None, True
    for base in (repo_root_resolved, manifest_dir):
        candidate = (base / raw_path).resolve()
        if not candidate.is_relative_to(repo_root_resolved):
            return None, True
        if candidate.is_file():
            return candidate, False
    return None, False


def _verify_local_object(
    rel_manifest: str,
    local_file: Path,
    repo_root_resolved: Path,
    obj: dict[str, Any],
    findings: list[AuditFinding],
) -> bool:
    raw = local_file.read_bytes()
    actual_size = len(raw)
    actual_sha = hashlib.sha256(raw).hexdigest()
    local_rel = local_file.relative_to(repo_root_resolved).as_posix()

    exp_size = obj.get("size_bytes")
    size_ok = True
    if exp_size is None:
        size_ok = False
        findings.append(
            AuditFinding(
                "missing_release_file_size",
                "releases",
                rel_manifest,
                f"{local_rel}: missing or null size_bytes (observed {actual_size})",
            )
        )
    elif type(exp_size) is not int or exp_size < 0 or exp_size != actual_size:
        size_ok = False
        findings.append(
            AuditFinding(
                "release_file_size_mismatch",
                "releases",
                rel_manifest,
                f"{local_rel}: expected size_bytes={exp_size!r}, observed {actual_size}",
            )
        )

    exp_sha = obj.get("sha256")
    sha_ok = True
    if exp_sha is None:
        sha_ok = False
        findings.append(
            AuditFinding(
                "missing_release_file_sha256",
                "releases",
                rel_manifest,
                f"{local_rel}: missing or null sha256 (observed {actual_sha})",
            )
        )
    elif (
        not isinstance(exp_sha, str)
        or SHA256_RE.fullmatch(exp_sha) is None
        or exp_sha != actual_sha
    ):
        sha_ok = False
        findings.append(
            AuditFinding(
                "release_file_sha256_mismatch",
                "releases",
                rel_manifest,
                f"{local_rel}: expected sha256={exp_sha!r}, observed {actual_sha}",
            )
        )

    return size_ok and sha_ok


def audit_release_manifests(repo_root: Path, findings: list[AuditFinding]) -> dict[str, Any]:
    """Read-only verify all manifest JSON files under research/releases/**."""
    releases_dir = repo_root / "research" / "releases"
    repo_root_resolved = repo_root.resolve()
    if not releases_dir.is_dir():
        return {
            "releases_dir_exists": False,
            "manifests_checked": 0,
            "manifests_valid_json": 0,
            "manifests_invalid": 0,
            "total_entries": 0,
            "verified_local_entries": 0,
            "verified_historical_entries": 0,
            "local_integrity_mismatches": 0,
            "missing_local_references": 0,
            "external_or_remote_entries": 0,
            "external_breakdown": {
                "external_remote": 0,
                "external_retained_artifact": 0,
                "external_upstream_file": 0,
            },
            "manifests": [],
        }

    manifest_paths = sorted(p for p in releases_dir.rglob("*manifest*.json") if p.is_file())
    manifests_valid = 0
    manifests_invalid = 0
    total_entries = 0
    verified_local = 0
    verified_historical = 0
    local_mismatches = 0
    missing_local = 0
    ext_counts: Counter[str] = Counter()
    manifest_summaries: list[dict[str, Any]] = []

    for manifest_path in manifest_paths:
        rel_manifest = manifest_path.relative_to(repo_root).as_posix()
        manifest_sha = _sha256_file(manifest_path)
        try:
            parsed: object = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            manifests_invalid += 1
            findings.append(
                AuditFinding(
                    "invalid_release_manifest",
                    "releases",
                    rel_manifest,
                    f"invalid JSON: {exc.msg}",
                )
            )
            manifest_summaries.append(
                {"path": rel_manifest, "manifest_sha256": manifest_sha, "valid_json": False}
            )
            continue

        data = _as_dict(parsed)
        if data is None or not isinstance(data.get("objects"), list):
            manifests_invalid += 1
            findings.append(
                AuditFinding(
                    "invalid_release_manifest",
                    "releases",
                    rel_manifest,
                    "manifest must be a JSON object containing an objects list",
                )
            )
            manifest_summaries.append(
                {"path": rel_manifest, "manifest_sha256": manifest_sha, "valid_json": False}
            )
            continue

        manifests_valid += 1
        objects = cast(list[object], data["objects"])
        has_source_artifact = "source_artifact" in data or "source_artifacts" in data
        source_repo = _as_str(data.get("source_repository")) or ""
        is_external_source_repo = bool(source_repo) and not any(
            marker in source_repo for marker in INTERNAL_REPOS
        )

        m_verified = 0
        m_historical = 0
        m_mismatch = 0
        m_missing = 0
        m_external = 0

        for idx, raw_obj in enumerate(objects):
            total_entries += 1
            obj = _as_dict(raw_obj)
            if obj is None:
                m_mismatch += 1
                local_mismatches += 1
                findings.append(
                    AuditFinding(
                        "invalid_manifest_object",
                        "releases",
                        rel_manifest,
                        f"objects[{idx}] is not a JSON object",
                    )
                )
                continue

            try:
                historical = frozen_source(
                    repo_root_resolved, rel_manifest, manifest_sha, _as_str(obj.get("source_path"))
                )
            except ValueError as exc:
                m_mismatch += 1
                local_mismatches += 1
                findings.append(
                    AuditFinding(
                        "historical_release_source_invalid", "releases", rel_manifest, str(exc)
                    )
                )
                continue
            if historical is not None:
                m_verified += 1
                verified_local += 1
                m_historical += 1
                verified_historical += 1
                continue

            local_file: Path | None = None
            escaped = False
            for key in ("source_path", "source_file", "local_path"):
                candidate_str = _as_str(obj.get(key))
                if candidate_str is None:
                    continue
                found, did_escape = _resolve_local_path(
                    repo_root_resolved, manifest_path.parent.resolve(), candidate_str
                )
                if did_escape:
                    escaped = True
                    findings.append(
                        AuditFinding(
                            "unsafe_manifest_path",
                            "releases",
                            rel_manifest,
                            f"objects[{idx}].{key}={candidate_str!r} escapes repository root",
                        )
                    )
                    break
                if found is not None:
                    local_file = found
                    break

            if escaped:
                m_mismatch += 1
                local_mismatches += 1
                continue

            if local_file is not None:
                if _verify_local_object(
                    rel_manifest, local_file, repo_root_resolved, obj, findings
                ):
                    m_verified += 1
                    verified_local += 1
                else:
                    m_mismatch += 1
                    local_mismatches += 1
                continue

            kind = _as_str(obj.get("kind")) or ""
            if (
                _as_str(obj.get("source_url")) is not None
                or _as_str(obj.get("cache_path")) is not None
            ):
                m_external += 1
                ext_counts["external_remote"] += 1
            elif kind == "retained_artifact" and has_source_artifact:
                m_external += 1
                ext_counts["external_retained_artifact"] += 1
            elif _as_str(obj.get("source_file")) is not None and is_external_source_repo:
                m_external += 1
                ext_counts["external_upstream_file"] += 1
            else:
                m_missing += 1
                missing_local += 1
                ref = (
                    _as_str(obj.get("source_path"))
                    or _as_str(obj.get("source_file"))
                    or _as_str(obj.get("local_path"))
                    or f"objects[{idx}]"
                )
                findings.append(
                    AuditFinding(
                        "missing_release_file",
                        "releases",
                        rel_manifest,
                        f"referenced local file not found: {ref}",
                    )
                )

        manifest_summaries.append(
            {
                "path": rel_manifest,
                "release_id": _as_str(data.get("release_id")),
                "manifest_sha256": manifest_sha,
                "valid_json": True,
                "object_count": len(objects),
                "verified_local": m_verified,
                "verified_historical": m_historical,
                "external_or_remote": m_external,
                "local_integrity_mismatches": m_mismatch,
                "missing_local_references": m_missing,
            }
        )

    external_total = sum(ext_counts.values())
    return {
        "releases_dir_exists": True,
        "manifests_checked": len(manifest_paths),
        "manifests_valid_json": manifests_valid,
        "manifests_invalid": manifests_invalid,
        "total_entries": total_entries,
        "verified_local_entries": verified_local,
        "verified_historical_entries": verified_historical,
        "local_integrity_mismatches": local_mismatches,
        "missing_local_references": missing_local,
        "external_or_remote_entries": external_total,
        "external_breakdown": {
            "external_remote": ext_counts["external_remote"],
            "external_retained_artifact": ext_counts["external_retained_artifact"],
            "external_upstream_file": ext_counts["external_upstream_file"],
        },
        "manifests": manifest_summaries,
    }


def run_audit(repo_root: Path, *, source_revision: str = "unspecified") -> dict[str, Any]:
    """Execute the complete read-only FAIR software and release-manifest audit."""
    findings: list[AuditFinding] = []
    metadata_section = audit_metadata_consistency(repo_root, findings)
    spdx_section = audit_spdx_and_licenses(repo_root, findings)
    releases_section = audit_release_manifests(repo_root, findings)

    return {
        "schema_version": 1,
        "work_package": WORK_PACKAGE_ID,
        "milestones": list(MILESTONES),
        "source_revision": source_revision,
        "promotes_a04": False,
        "promotes_a06": False,
        "admits_real_cohorts": False,
        "all_checks_passed": len(findings) == 0,
        "metadata_consistency": metadata_section,
        "spdx_and_licenses": spdx_section,
        "release_manifests": releases_section,
        "findings": [item.to_dict() for item in findings],
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only FAIR research software metadata and release-manifest audit."
    )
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
        help="Optional output path for deterministic receipt JSON.",
    )
    parser.add_argument(
        "--source-revision",
        type=str,
        default="unspecified",
        help="Exact Git source revision recorded in the receipt.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting an existing --output file.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit with status 1 when any audit finding is reported.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    receipt = run_audit(args.repo_root, source_revision=args.source_revision)
    rendered = json.dumps(receipt, indent=2) + "\n"
    if args.output is not None:
        if args.output.exists() and not args.force:
            raise FileExistsError(f"Refusing to overwrite existing output: {args.output}")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    if args.check and not receipt["all_checks_passed"]:
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
