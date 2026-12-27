#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Hosted qualification and manifest-gate runner for T05, V01, and V02 suites."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, TypedDict, cast

from qualification_manifest import (
    MISSING_DECISION,
    NonStandardNumber,
    loads_strict_json,
    read_manifest,
)

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-T05-V01-V02-HOSTED-QUALIFICATION-01"
QUALIFICATION_RECEIPT_FILENAME: Final[str] = "t05-v01-v02-qualification-receipt.json"
MANIFEST_RECEIPT_FILENAME: Final[str] = "t05-v01-v02-manifest-receipt.json"
DEFAULT_TIMEOUT_SECONDS: Final[int] = 120

SuiteName = Literal["all", "t05", "v01_v02"]
StageSuite = Literal["t05", "v01_v02"]
TrackName = Literal["t05", "v01", "v02", "v01_v02"]
CliStyle = Literal[
    "out_dir",
    "output_json_md_check",
    "output_and_readme",
    "v01_source_metadata_qualify",
]

ALLOWED_MANIFEST_TRACKS: Final[frozenset[str]] = frozenset({"t05", "v01", "v02"})
HEX_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-fA-F]{64}$")
ELIGIBLE_OPEN_SPDX_LICENSES: Final[frozenset[str]] = frozenset(
    {
        "CC0-1.0",
        "CC-BY-4.0",
        "CC-BY-3.0",
        "CC-BY-SA-4.0",
        "Apache-2.0",
        "MIT",
        "BSD-3-Clause",
        "BSD-2-Clause",
        "ISC",
        "OGL-UK-3.0",
        "Unlicense",
        "0BSD",
    }
)
HARD_REJECTED_LICENSES: Final[frozenset[str]] = frozenset(
    {
        "proprietary",
        "restricted",
        "confidential",
        "internal",
        "private",
        "unknown",
        "unspecified",
        "none",
        "noassertion",
        "all-rights-reserved",
        "all rights reserved",
    }
)
HARD_REJECTED_LICENSE_SUBSTRINGS: Final[tuple[str, ...]] = (
    "nonredistributable",
    "non-redistributable",
    "non_redistributable",
    "proprietary",
    "restricted",
    "noassertion",
)
TOP_LEVEL_PASS_FLAGS: Final[tuple[str, ...]] = (
    "all_checks_passed",
    "passed",
    "all_controls_passed",
    "all_scenarios_passed",
    "all_leakage_guards_passed",
    "audit_passed",
)
PRIMARY_STAGE_PASS_FLAGS: Final[frozenset[str]] = frozenset({"all_checks_passed", "passed"})
NESTED_CONTROL_SECTIONS: Final[tuple[str, ...]] = ("repo_audit", "verification_controls")
REQUIRED_FALSE_RIGHTS_FLAGS: Final[tuple[str, ...]] = (
    "contains_private_clinical_narratives",
    "contains_patient_level_records",
    "contains_restricted_human_data",
)
PROHIBITED_BOOLEAN_FLAGS: Final[tuple[str, ...]] = (
    "contains_private_clinical_narratives",
    "contains_patient_level_records",
    "contains_restricted_human_data",
    "contains_phi",
    "contains_pii",
    "real_clinical_data",
)
PROHIBITED_TEXT_MARKERS: Final[tuple[str, ...]] = (
    "private_clinical_narrative",
    "private clinical narrative",
    "patient_level_record",
    "patient-level record",
    "restricted_human_data",
    "restricted human data",
    "dbgap_controlled",
    "ega_controlled",
    "protected_health_information",
)


@dataclass(frozen=True)
class StageSpec:
    """Declarative specification for one deterministic qualification stage."""

    stage_id: str
    suite: StageSuite
    track: TrackName
    script_rel_path: str
    cli_style: CliStyle


STAGE_SPECS: Final[tuple[StageSpec, ...]] = (
    StageSpec(
        stage_id="t05_cross_modal_baselines",
        suite="t05",
        track="t05",
        script_rel_path="scripts/t05_cross_modal_baselines.py",
        cli_style="out_dir",
    ),
    StageSpec(
        stage_id="t05_regulatory_structure_eval",
        suite="t05",
        track="t05",
        script_rel_path="scripts/t05_regulatory_structure_eval.py",
        cli_style="out_dir",
    ),
    StageSpec(
        stage_id="t05_e6_escalation_gate",
        suite="t05",
        track="t05",
        script_rel_path="scripts/t05_e6_escalation_gate.py",
        cli_style="out_dir",
    ),
    StageSpec(
        stage_id="t05_n2_incremental_info",
        suite="t05",
        track="t05",
        script_rel_path="scripts/t05_n2_incremental_info.py",
        cli_style="output_json_md_check",
    ),
    StageSpec(
        stage_id="v01_extraction_successor_gate",
        suite="v01_v02",
        track="v01",
        script_rel_path="scripts/v01_extraction_successor_gate.py",
        cli_style="out_dir",
    ),
    StageSpec(
        stage_id="v01_therapeutic_evidence_synthesis",
        suite="v01_v02",
        track="v01",
        script_rel_path="scripts/v01_therapeutic_evidence_synthesis.py",
        cli_style="out_dir",
    ),
    StageSpec(
        stage_id="v01_v02_concordance_audit",
        suite="v01_v02",
        track="v01_v02",
        script_rel_path="scripts/v01_v02_concordance_audit.py",
        cli_style="output_and_readme",
    ),
    StageSpec(
        stage_id="v01_source_metadata_audit",
        suite="v01_v02",
        track="v01",
        script_rel_path="scripts/v01_source_metadata_audit.py",
        cli_style="v01_source_metadata_qualify",
    ),
    StageSpec(
        stage_id="v02_irukandji_feasibility",
        suite="v01_v02",
        track="v02",
        script_rel_path="scripts/v02_irukandji_feasibility.py",
        cli_style="out_dir",
    ),
)


class ArtifactDigest(TypedDict):
    path: str
    bytes: int
    sha256: str


class StageResult(TypedDict):
    stage_id: str
    suite: StageSuite
    track: TrackName
    script: str
    command: list[str]
    output_dir: str
    passed: bool
    returncode: int | None
    error: str | None
    json_files_verified: int
    strict_json_passed: bool
    stage_checks_passed: bool
    promotion_violations: list[str]
    artifacts: list[ArtifactDigest]


class QualificationReceipt(TypedDict):
    schema_version: int
    work_package_id: str
    mode: Literal["qualify"]
    suite: SuiteName
    stage_count: int
    passed_stage_count: int
    failed_stage_count: int
    all_stages_passed: bool
    strict_json_verified: bool
    non_promotion_verified: bool
    promotes_t05_results: Literal[False]
    promotes_v01_results: Literal[False]
    promotes_v02_results: Literal[False]
    promotes_scientific_milestone: Literal[False]
    stages: list[StageResult]


class ManifestReceipt(TypedDict):
    scientific_admission: Literal[False]
    schema_version: int
    work_package_id: str
    mode: Literal["check-manifest"]
    expected_sha256: str | None
    actual_sha256: str | None
    sha256_verified: bool
    strict_json_verified: bool
    tracks: list[str]
    admitted_for_hosted_execution: bool
    violations: list[str]
    promotes_t05_results: Literal[False]
    promotes_v01_results: Literal[False]
    promotes_v02_results: Literal[False]
    promotes_scientific_milestone: Literal[False]


def dumps_strict_json(payload: object, *, indent: int | None = 2) -> str:
    """Serialize payload as strict RFC 8259 JSON with allow_nan=False."""
    return json.dumps(payload, indent=indent, allow_nan=False, sort_keys=False)


def _write_strict_json_file(path: Path, payload: object) -> None:
    serialized = dumps_strict_json(payload, indent=2) + "\n"
    loads_strict_json(serialized)
    path.write_text(serialized, encoding="utf-8")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _prepare_output_dir(output_dir: Path) -> Path:
    if output_dir.is_symlink():
        raise ValueError(f"Refusing to write to symlink output directory: {output_dir}")
    resolved = output_dir.resolve()
    if resolved.exists() and not resolved.is_dir():
        raise ValueError(f"Output path exists and is not a directory: {resolved}")
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def select_stages(
    suite: SuiteName,
    *,
    stage_specs: Sequence[StageSpec] = STAGE_SPECS,
) -> tuple[StageSpec, ...]:
    """Return ordered qualification stages matching the requested suite."""
    if suite == "all":
        return tuple(stage_specs)
    return tuple(spec for spec in stage_specs if spec.suite == suite)


def build_stage_command(
    spec: StageSpec,
    stage_dir: Path,
    repo_root: Path,
    *,
    python_executable: str = sys.executable,
) -> tuple[list[str], bool]:
    """Build exact CLI command for a stage and whether stage_dir must be pre-created."""
    resolved_stage_dir = stage_dir.resolve()
    resolved_repo_root = repo_root.resolve()
    script_path = resolved_repo_root / spec.script_rel_path
    if spec.cli_style == "out_dir":
        return [python_executable, str(script_path), "--out-dir", str(resolved_stage_dir)], False
    if spec.cli_style == "output_json_md_check":
        return (
            [
                python_executable,
                str(script_path),
                "--output-json",
                str(resolved_stage_dir / "receipt.json"),
                "--output-md",
                str(resolved_stage_dir / "README.md"),
                "--check",
            ],
            True,
        )
    if spec.cli_style == "output_and_readme":
        return (
            [
                python_executable,
                str(script_path),
                "--output",
                str(resolved_stage_dir / "receipt.json"),
                "--readme-output",
                str(resolved_stage_dir / "README.md"),
            ],
            True,
        )
    return (
        [
            python_executable,
            str(script_path),
            "qualify",
            "--repo-root",
            str(resolved_repo_root),
            "--output-json",
            str(resolved_stage_dir / "receipt.json"),
            "--output-md",
            str(resolved_stage_dir / "README.md"),
            "--check",
        ],
        True,
    )


def find_promotion_flag_violations(payload: object, *, prefix: str = "") -> list[str]:
    """Return paths of any boolean promotes_* field whose value is not False."""
    violations: list[str] = []
    if isinstance(payload, dict):
        raw_dict = cast(dict[object, object], payload)
        for key_obj, value in raw_dict.items():
            key = str(key_obj)
            path = f"{prefix}.{key}" if prefix else key
            if key.startswith("promotes_") and isinstance(value, bool) and value is not False:
                violations.append(f"{path}=true")
            violations.extend(find_promotion_flag_violations(value, prefix=path))
    elif isinstance(payload, list):
        raw_list = cast(list[object], payload)
        for idx, item in enumerate(raw_list):
            violations.extend(find_promotion_flag_violations(item, prefix=f"{prefix}[{idx}]"))
    return violations


def find_stage_check_failures(payload: object, *, rel_path: str) -> tuple[bool, list[str]]:
    """Inspect a stage JSON artifact for affirmative pass signals and failed control flags."""
    if not isinstance(payload, dict):
        return False, []

    raw_dict = cast(dict[object, object], payload)
    pass_signal_seen = False
    failures: list[str] = []

    for flag in TOP_LEVEL_PASS_FLAGS:
        if flag in raw_dict:
            val = raw_dict[flag]
            if val is True:
                if flag in PRIMARY_STAGE_PASS_FLAGS:
                    pass_signal_seen = True
            else:
                failures.append(f"{rel_path}:{flag}={val!r}")

    checks_obj = raw_dict.get("checks")
    if isinstance(checks_obj, dict):
        checks_dict = cast(dict[object, object], checks_obj)
        for check_key, check_val in checks_dict.items():
            if isinstance(check_val, bool) and check_val is False:
                failures.append(f"{rel_path}:checks.{check_key}=false")

    for section in NESTED_CONTROL_SECTIONS:
        sec_obj = raw_dict.get(section)
        if isinstance(sec_obj, dict):
            sec_dict = cast(dict[object, object], sec_obj)
            for flag in TOP_LEVEL_PASS_FLAGS:
                if flag in sec_dict and sec_dict[flag] is not True:
                    failures.append(f"{rel_path}:{section}.{flag}={sec_dict[flag]!r}")

    return pass_signal_seen, failures


def inspect_stage_artifacts(
    stage_dir: Path,
    output_dir: Path,
) -> tuple[list[ArtifactDigest], int, list[str], list[str], list[str]]:
    """Validate strict RFC 8259 JSON, stage pass flags, non-promotion flags, and digests."""
    if not stage_dir.is_dir():
        return [], 0, [f"Stage output directory missing: {stage_dir.name}"], [], []

    artifacts: list[ArtifactDigest] = []
    json_files_verified = 0
    json_errors: list[str] = []
    promotion_violations: list[str] = []
    stage_check_failures: list[str] = []
    stage_pass_signal_seen = False

    for path in sorted(stage_dir.rglob("*")):
        rel = path.relative_to(output_dir).as_posix()
        if path.is_symlink():
            json_errors.append(f"Symlink artifact rejected: {rel}")
            continue
        if not path.is_file():
            continue
        raw_bytes = path.read_bytes()
        artifacts.append(
            {
                "path": rel,
                "bytes": len(raw_bytes),
                "sha256": _sha256_bytes(raw_bytes),
            }
        )
        if path.suffix == ".json":
            try:
                parsed = loads_strict_json(raw_bytes.decode("utf-8"))
            except (UnicodeDecodeError, ValueError) as exc:
                json_errors.append(f"{rel}: {exc}")
                continue
            json_files_verified += 1
            for violation in find_promotion_flag_violations(parsed):
                promotion_violations.append(f"{rel}:{violation}")
            passed_signal, check_failures = find_stage_check_failures(parsed, rel_path=rel)
            if passed_signal:
                stage_pass_signal_seen = True
            stage_check_failures.extend(check_failures)

    if json_files_verified == 0 and not json_errors:
        json_errors.append(f"Stage emitted zero JSON artifacts in {stage_dir.name}")
    elif json_files_verified > 0 and not stage_pass_signal_seen and not stage_check_failures:
        stage_check_failures.append(
            f"Stage emitted no affirmative qualification pass flag in {stage_dir.name}"
        )
    return (
        artifacts,
        json_files_verified,
        json_errors,
        promotion_violations,
        stage_check_failures,
    )


def _build_stage_env(repo_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONWARNINGS"] = "error"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    scripts_dir = str(repo_root / "scripts")
    existing_pythonpath = env.get("PYTHONPATH", "")
    if existing_pythonpath:
        env["PYTHONPATH"] = f"{scripts_dir}{os.pathsep}{existing_pythonpath}"
    else:
        env["PYTHONPATH"] = scripts_dir
    return env


def run_stage(
    spec: StageSpec,
    output_dir: Path,
    repo_root: Path,
    *,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    python_executable: str = sys.executable,
) -> StageResult:
    """Execute one qualification stage in an isolated subprocess and validate outputs."""
    resolved_output_dir = output_dir.resolve()
    resolved_repo_root = repo_root.resolve()
    stage_dir = resolved_output_dir / spec.stage_id
    command, precreate_dir = build_stage_command(
        spec,
        stage_dir,
        resolved_repo_root,
        python_executable=python_executable,
    )
    script_path = resolved_repo_root / spec.script_rel_path
    if not script_path.is_file():
        return {
            "stage_id": spec.stage_id,
            "suite": spec.suite,
            "track": spec.track,
            "script": spec.script_rel_path,
            "command": command,
            "output_dir": spec.stage_id,
            "passed": False,
            "returncode": None,
            "error": f"Qualification script not found: {spec.script_rel_path}",
            "json_files_verified": 0,
            "strict_json_passed": False,
            "stage_checks_passed": False,
            "promotion_violations": [],
            "artifacts": [],
        }

    if stage_dir.exists() or stage_dir.is_symlink():
        return {
            "stage_id": spec.stage_id,
            "suite": spec.suite,
            "track": spec.track,
            "script": spec.script_rel_path,
            "command": command,
            "output_dir": spec.stage_id,
            "passed": False,
            "returncode": None,
            "error": f"Refusing to overwrite existing stage directory: {spec.stage_id}",
            "json_files_verified": 0,
            "strict_json_passed": False,
            "stage_checks_passed": False,
            "promotion_violations": [],
            "artifacts": [],
        }

    if precreate_dir:
        stage_dir.mkdir(parents=True, exist_ok=False)

    stage_env = _build_stage_env(resolved_repo_root)
    try:
        completed = subprocess.run(
            command,
            cwd=resolved_repo_root,
            env=stage_env,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "stage_id": spec.stage_id,
            "suite": spec.suite,
            "track": spec.track,
            "script": spec.script_rel_path,
            "command": command,
            "output_dir": spec.stage_id,
            "passed": False,
            "returncode": None,
            "error": f"Stage timed out after {timeout_seconds}s",
            "json_files_verified": 0,
            "strict_json_passed": False,
            "stage_checks_passed": False,
            "promotion_violations": [],
            "artifacts": [],
        }
    except OSError as exc:
        return {
            "stage_id": spec.stage_id,
            "suite": spec.suite,
            "track": spec.track,
            "script": spec.script_rel_path,
            "command": command,
            "output_dir": spec.stage_id,
            "passed": False,
            "returncode": None,
            "error": f"Failed to execute stage subprocess: {exc}",
            "json_files_verified": 0,
            "strict_json_passed": False,
            "stage_checks_passed": False,
            "promotion_violations": [],
            "artifacts": [],
        }

    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip() or "non-zero exit status"
        return {
            "stage_id": spec.stage_id,
            "suite": spec.suite,
            "track": spec.track,
            "script": spec.script_rel_path,
            "command": command,
            "output_dir": spec.stage_id,
            "passed": False,
            "returncode": completed.returncode,
            "error": f"Stage exited with code {completed.returncode}: {detail[:400]}",
            "json_files_verified": 0,
            "strict_json_passed": False,
            "stage_checks_passed": False,
            "promotion_violations": [],
            "artifacts": [],
        }

    artifacts, json_count, json_errors, promo_violations, check_failures = inspect_stage_artifacts(
        stage_dir, resolved_output_dir
    )
    strict_json_passed = len(json_errors) == 0 and json_count > 0
    stage_checks_passed = strict_json_passed and len(check_failures) == 0
    errors: list[str] = []
    if json_errors:
        errors.append("; ".join(json_errors))
    if check_failures:
        errors.append("Stage qualification check failure(s): " + ", ".join(check_failures))
    if promo_violations:
        errors.append("Promotion flag violation(s): " + ", ".join(promo_violations))
    passed = stage_checks_passed and len(promo_violations) == 0

    return {
        "stage_id": spec.stage_id,
        "suite": spec.suite,
        "track": spec.track,
        "script": spec.script_rel_path,
        "command": command,
        "output_dir": spec.stage_id,
        "passed": passed,
        "returncode": completed.returncode,
        "error": "; ".join(errors) if errors else None,
        "json_files_verified": json_count,
        "strict_json_passed": strict_json_passed,
        "stage_checks_passed": stage_checks_passed,
        "promotion_violations": promo_violations,
        "artifacts": artifacts,
    }


def run_qualify(
    output_dir: Path,
    *,
    suite: SuiteName = "all",
    repo_root: Path | None = None,
    stage_specs: Sequence[StageSpec] = STAGE_SPECS,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    python_executable: str = sys.executable,
) -> QualificationReceipt:
    """Run selected T05 and/or V01/V02 qualification stages and emit receipt JSON."""
    resolved_output_dir = _prepare_output_dir(output_dir)
    receipt_path = resolved_output_dir / QUALIFICATION_RECEIPT_FILENAME
    if receipt_path.exists() or receipt_path.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing receipt: {receipt_path}")

    resolved_root = (
        repo_root.resolve() if repo_root is not None else Path(__file__).resolve().parents[1]
    )
    selected = select_stages(suite, stage_specs=stage_specs)
    stage_results = [
        run_stage(
            spec,
            resolved_output_dir,
            resolved_root,
            timeout_seconds=timeout_seconds,
            python_executable=python_executable,
        )
        for spec in selected
    ]

    passed_count = sum(1 for item in stage_results if item["passed"])
    failed_count = len(stage_results) - passed_count
    all_passed = failed_count == 0 and len(stage_results) > 0
    strict_json_ok = all(item["strict_json_passed"] for item in stage_results)
    non_promotion_ok = all(len(item["promotion_violations"]) == 0 for item in stage_results)

    receipt: QualificationReceipt = {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "mode": "qualify",
        "suite": suite,
        "stage_count": len(stage_results),
        "passed_stage_count": passed_count,
        "failed_stage_count": failed_count,
        "all_stages_passed": all_passed,
        "strict_json_verified": strict_json_ok,
        "non_promotion_verified": non_promotion_ok,
        "promotes_t05_results": False,
        "promotes_v01_results": False,
        "promotes_v02_results": False,
        "promotes_scientific_milestone": False,
        "stages": stage_results,
    }
    _write_strict_json_file(receipt_path, receipt)
    return receipt


def _is_non_empty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_valid_source_rights_decision(decision: object) -> bool:
    if not isinstance(decision, dict):
        return False
    decision_dict = cast(dict[object, object], decision)
    return (
        not set(decision_dict)
        - {"status", "redistributable", "review_ref", "reviewer", "reviewed_at"}
        and all(
            _is_non_empty_str(decision_dict.get(k))
            for k in ("reviewer", "reviewed_at")
            if k in decision_dict
        )
        and decision_dict.get("status") == "admitted_public"
        and decision_dict.get("redistributable") is True
        and _is_non_empty_str(decision_dict.get("review_ref"))
    )


def _validate_license_eligibility(
    license_value: object,
    decision_value: object,
    *,
    field_label: str,
) -> str | None:
    """Require an allowlisted open SPDX license or an explicit reviewed source-rights decision."""
    if not isinstance(license_value, str) or not license_value.strip():
        return f"{field_label} must be an eligible open SPDX license string"

    cleaned = license_value.strip()
    lowered = cleaned.lower()
    if lowered in HARD_REJECTED_LICENSES or any(
        token in lowered for token in HARD_REJECTED_LICENSE_SUBSTRINGS
    ):
        return f"{field_label} declares disallowed or unresolved license"

    if decision_value is not MISSING_DECISION and not _is_valid_source_rights_decision(
        decision_value
    ):
        return f"{field_label} has invalid source_rights_decision"
    if cleaned in ELIGIBLE_OPEN_SPDX_LICENSES:
        return None

    if _is_valid_source_rights_decision(decision_value):
        return None

    return (
        f"{field_label} license is not in the eligible open SPDX allowlist "
        "and lacks a verified source_rights_decision "
        "(status='admitted_public', redistributable=true, review_ref)"
    )


def _is_valid_provenance(value: object) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, dict):
        raw_dict = cast(dict[object, object], value)
        source_keys = {
            "source",
            "source_id",
            "url",
            "doi",
            "accession",
            "repository",
            "portal",
            "provider",
            "citation",
            "manifest",
            "reference",
            "release",
        }
        keys = set(raw_dict)
        return (
            bool(keys & source_keys)
            and keys <= source_keys | {"curated_by", "record_class"}
            and all(_is_non_empty_str(item) for item in raw_dict.values())
        )
    return False


def _scan_manifest_rights_and_markers(payload: object, *, prefix: str = "") -> list[str]:
    violations: list[str] = []
    if isinstance(payload, dict):
        raw_dict = cast(dict[object, object], payload)
        for key_obj, value in raw_dict.items():
            key = str(key_obj)
            path = f"{prefix}.{key}" if prefix else key
            if key in PROHIBITED_BOOLEAN_FLAGS and value is not False:
                violations.append(f"Prohibited private/restricted data flag: {key}")
            violations.extend(_scan_manifest_rights_and_markers(value, prefix=path))
    elif isinstance(payload, list):
        raw_list = cast(list[object], payload)
        for idx, item in enumerate(raw_list):
            violations.extend(_scan_manifest_rights_and_markers(item, prefix=f"{prefix}[{idx}]"))
    elif isinstance(payload, str):
        lowered = payload.lower()
        for marker in PROHIBITED_TEXT_MARKERS:
            if marker in lowered:
                violations.append(f"Prohibited private/restricted data marker '{marker}'")
    return violations


def _validate_manifest_tracks(manifest: dict[str, object]) -> tuple[list[str], list[str]]:
    violations: list[str] = []
    raw_tracks = manifest.get("tracks")
    raw_track = manifest.get("track")

    candidate_items: list[object]
    if "tracks" in manifest and "track" in manifest:
        return [], ["Manifest cannot declare both track and tracks"]
    if raw_tracks is not None:
        if not isinstance(raw_tracks, list) or not raw_tracks:
            return [], ["tracks must be a non-empty JSON array of track identifiers"]
        candidate_items = cast(list[object], raw_tracks)
    elif raw_track is not None:
        candidate_items = [raw_track]
    else:
        return [], ["Manifest must declare track or tracks within {t05, v01, v02}"]

    verified_tracks: list[str] = []
    for idx, item in enumerate(candidate_items):
        if not isinstance(item, str) or item not in ALLOWED_MANIFEST_TRACKS:
            violations.append(
                f"Invalid track scope at index {idx} (allowed: {sorted(ALLOWED_MANIFEST_TRACKS)})"
            )
            continue
        if item not in verified_tracks:
            verified_tracks.append(item)

    return verified_tracks, violations


def _validate_manifest_payload(manifest: dict[str, object]) -> tuple[list[str], list[str]]:
    violations: list[str] = []

    tracks, track_violations = _validate_manifest_tracks(manifest)
    violations.extend(track_violations)

    version = manifest.get("schema_version")
    if type(version) is not int or version != SCHEMA_VERSION:
        violations.append("Invalid manifest schema_version")
    if not _is_non_empty_str(manifest.get("manifest_id")):
        violations.append("Missing manifest_id")
    if manifest.keys() - {
        "schema_version",
        "manifest_id",
        "access_tier",
        "public_only",
        "license",
        "source_rights_decision",
        "provenance",
        "sources",
        "track",
        "tracks",
        "notes",
        "promotes_t05_results",
        "promotes_v01_results",
        "promotes_v02_results",
        "promotes_scientific_milestone",
        *PROHIBITED_BOOLEAN_FLAGS,
    }:
        violations.append("Unexpected manifest fields")
    if "notes" in manifest and not _is_non_empty_str(manifest["notes"]):
        violations.append("Invalid notes")
    if manifest.get("access_tier") != "public":
        violations.append("access_tier must be 'public' for hosted execution")
    if manifest.get("public_only") is not True:
        violations.append("public_only must be explicitly true for hosted execution")

    for flag in REQUIRED_FALSE_RIGHTS_FLAGS:
        if manifest.get(flag) is not False:
            violations.append(f"{flag} must be explicitly false for hosted execution")

    top_license_err = _validate_license_eligibility(
        manifest.get("license"),
        manifest.get("source_rights_decision", MISSING_DECISION),
        field_label="Top-level license",
    )
    if top_license_err is not None:
        violations.append(top_license_err)
    if not _is_valid_provenance(manifest.get("provenance")):
        violations.append("Top-level provenance must be a non-empty string or object")

    raw_sources = manifest.get("sources")
    if not isinstance(raw_sources, list) or not raw_sources:
        violations.append("sources must be a non-empty JSON array")
    else:
        seen: set[str] = set()
        scoped = 0
        covered: set[str] = set()
        sources_list = cast(list[object], raw_sources)
        for idx, entry in enumerate(sources_list):
            if not isinstance(entry, dict):
                violations.append(f"sources[{idx}] must be a JSON object")
                continue
            source_obj = cast(dict[str, object], entry)
            if source_obj.keys() - {
                "source_id",
                "provenance",
                "access_tier",
                "source_rights_decision",
                "license",
                "track",
                "tracks",
                "notes",
                *PROHIBITED_BOOLEAN_FLAGS,
            }:
                violations.append(f"Unexpected fields in sources[{idx}]")
            if "notes" in source_obj and not _is_non_empty_str(source_obj["notes"]):
                violations.append(f"Invalid notes in sources[{idx}]")
            identifier = source_obj.get("source_id")
            if not isinstance(identifier, str) or not identifier.strip():
                violations.append(f"sources[{idx}].source_id must be a non-empty string")
            elif identifier.strip() in seen:
                violations.append(f"Duplicate sources[{idx}].source_id")
            else:
                seen.add(identifier.strip())
            if "track" in source_obj or "tracks" in source_obj:
                scoped += 1
                source_tracks, errors = _validate_manifest_tracks(source_obj)
                covered.update(source_tracks)
                if errors or not set(source_tracks).issubset(tracks):
                    violations.append(f"Invalid sources[{idx}] track scope")
            source_license_err = _validate_license_eligibility(
                source_obj.get("license"),
                source_obj.get("source_rights_decision", MISSING_DECISION),
                field_label=f"sources[{idx}].license",
            )
            if source_license_err is not None:
                violations.append(source_license_err)
            if not _is_valid_provenance(source_obj.get("provenance")):
                violations.append(f"sources[{idx}].provenance must be a non-empty string or object")
            source_tier = source_obj.get("access_tier")
            if "access_tier" in source_obj and source_tier != "public":
                violations.append(f"sources[{idx}].access_tier must be 'public'")

        # An unscoped legacy list describes the manifest as a whole. Partial
        # scoping must not be used to infer coverage of the remaining tracks.
        if scoped and (scoped != len(sources_list) or covered != set(tracks)):
            violations.append("Explicit source tracks must cover exactly the manifest tracks")
    violations.extend(_scan_manifest_rights_and_markers(manifest))
    if any(
        v is not False for key, v in manifest.items() if key.startswith("promotes_")
    ) or find_promotion_flag_violations(manifest):
        violations.append("Manifest promotion flag violation")

    return tracks, violations


def run_check_manifest(
    manifest_path: Path,
    expected_sha256: str,
    output_dir: Path,
) -> ManifestReceipt:
    """Verify manifest digest, strict JSON, public-only rights, license/provenance, and tracks."""
    resolved_output_dir = _prepare_output_dir(output_dir)
    receipt_path = resolved_output_dir / MANIFEST_RECEIPT_FILENAME
    if receipt_path.exists() or receipt_path.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing receipt: {receipt_path}")

    violations: list[str] = []
    actual_sha256: str | None = None
    sha256_verified = False
    strict_json_verified = False
    verified_tracks: list[str] = []

    expected_hex_valid = HEX_SHA256_RE.fullmatch(expected_sha256) is not None
    if not expected_hex_valid:
        violations.append("expected_sha256 must be a 64-character hexadecimal SHA-256 string")

    raw_bytes = read_manifest(manifest_path)
    if raw_bytes is None:
        violations.append("Manifest file not found or not a regular file")
    else:
        actual_sha256 = _sha256_bytes(raw_bytes)
        if expected_hex_valid:
            if actual_sha256 == expected_sha256.lower():
                sha256_verified = True
            else:
                violations.append(
                    f"Manifest SHA-256 mismatch: expected {expected_sha256.lower()}, "
                    f"got {actual_sha256}"
                )

        try:
            parsed = loads_strict_json(raw_bytes.decode("utf-8"))
        except NonStandardNumber as exc:
            violations.append(f"Strict RFC 8259 JSON validation failed: {exc}")
        except ValueError:
            violations.append("Strict RFC 8259 JSON validation failed: invalid document")
        else:
            strict_json_verified = True
            if not isinstance(parsed, dict):
                violations.append("Manifest JSON root must be an object")
            else:
                manifest_obj = {str(k): v for k, v in cast(dict[object, object], parsed).items()}
                verified_tracks, payload_violations = _validate_manifest_payload(manifest_obj)
                violations.extend(payload_violations)

    receipt: ManifestReceipt = {
        "schema_version": 2,
        "scientific_admission": False,
        "work_package_id": "WP-T05-V01-V02-HOSTED-QUAL-01",
        "mode": "check-manifest",
        "expected_sha256": expected_sha256.lower() if expected_hex_valid else None,
        "actual_sha256": actual_sha256,
        "sha256_verified": sha256_verified,
        "strict_json_verified": strict_json_verified,
        "tracks": verified_tracks,
        "admitted_for_hosted_execution": len(violations) == 0,
        "violations": violations,
        "promotes_t05_results": False,
        "promotes_v01_results": False,
        "promotes_v02_results": False,
        "promotes_scientific_milestone": False,
    }
    _write_strict_json_file(receipt_path, receipt)
    return receipt


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for qualify and check-manifest subcommands."""
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    qualify_parser = subparsers.add_parser(
        "qualify",
        help="Execute T05 and/or V01/V02 qualification scripts and emit receipt JSON",
    )
    qualify_parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Directory for stage subdirectories and qualification receipt JSON",
    )
    qualify_parser.add_argument(
        "--suite",
        choices=("all", "t05", "v01_v02"),
        default="all",
        help="Qualification suite to run (default: all)",
    )
    qualify_parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Optional repository root override",
    )
    qualify_parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="Per-stage subprocess timeout in seconds (default: 120)",
    )

    manifest_parser = subparsers.add_parser(
        "check-manifest",
        help="Verify public-only manifest digest, strict JSON, provenance, and track scope",
    )
    manifest_parser.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="Path to candidate public input manifest JSON",
    )
    manifest_parser.add_argument(
        "--expected-sha256",
        type=str,
        required=True,
        help="Expected 64-character SHA-256 hex digest of the manifest file",
    )
    manifest_parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Directory where manifest receipt JSON will be written",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning 0 on qualification/admission pass and 1 on failure."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "qualify":
            if args.timeout_seconds <= 0:
                print("timeout-seconds must be a positive integer", file=sys.stderr)
                return 1
            receipt = run_qualify(
                args.output_dir,
                suite=cast(SuiteName, args.suite),
                repo_root=args.repo_root,
                timeout_seconds=args.timeout_seconds,
            )
            print(
                dumps_strict_json(
                    {
                        "mode": receipt["mode"],
                        "suite": receipt["suite"],
                        "stage_count": receipt["stage_count"],
                        "passed_stage_count": receipt["passed_stage_count"],
                        "all_stages_passed": receipt["all_stages_passed"],
                        "promotes_scientific_milestone": receipt["promotes_scientific_milestone"],
                    },
                    indent=None,
                )
            )
            return 0 if receipt["all_stages_passed"] else 1

        manifest_receipt = run_check_manifest(
            args.manifest,
            args.expected_sha256,
            args.output_dir,
        )
        print(
            dumps_strict_json(
                {
                    "mode": manifest_receipt["mode"],
                    "admitted_for_hosted_execution": manifest_receipt[
                        "admitted_for_hosted_execution"
                    ],
                    "violation_count": len(manifest_receipt["violations"]),
                    "promotes_scientific_milestone": manifest_receipt[
                        "promotes_scientific_milestone"
                    ],
                },
                indent=None,
            )
        )
        return 0 if manifest_receipt["admitted_for_hosted_execution"] else 1
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"t05_v01_v02_qualification_runner error: {type(exc).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
