#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic CLI runner and admitted-bundle gate for T03 and T04 qualification suites."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, NoReturn, TypedDict, cast

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-T03-T04-HOSTED-QUALIFICATION-01"
QUALIFICATION_RECEIPT_NAME: Final[str] = "t03-t04-qualification-receipt.json"
ADMITTED_BUNDLE_RECEIPT_NAME: Final[str] = "t03-t04-admitted-bundle-receipt.json"
DEFAULT_STAGE_TIMEOUT_S: Final[float] = 120.0

HEX_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-fA-F]{64}$")
PUBLIC_DATA_RIGHTS: Final[frozenset[str]] = frozenset(
    {"public", "public_only", "public-only", "open_public", "open-public"}
)
FORBIDDEN_RIGHTS_TOKENS: Final[tuple[str, ...]] = (
    "restricted",
    "controlled",
    "clinical",
    "private",
    "dbgap",
    "ega",
    "phi",
    "pii",
    "confidential",
    "internal",
)
RIGHTS_CLASSIFICATION_FIELDS: Final[tuple[str, ...]] = (
    "access_tier",
    "data_classification",
    "classification",
)
FORBIDDEN_BOOL_FIELDS: Final[tuple[str, ...]] = (
    "contains_clinical_data",
    "contains_restricted_data",
    "real_clinical_data",
    "private_data",
    "controlled_access",
)

SuiteChoice = Literal["all", "t03", "t04"]
TrackName = Literal["t03", "t04"]
OutputMode = Literal["out_dir", "output_file", "output_json_check"]
StageStatus = Literal["passed", "failed", "error"]


@dataclass(frozen=True)
class StageSpec:
    """Declarative specification for a single T03 or T04 qualification stage."""

    name: str
    track: TrackName
    script_relpath: str
    output_mode: OutputMode


STAGE_SPECS: Final[tuple[StageSpec, ...]] = (
    StageSpec(
        name="t03_cross_disease_inference",
        track="t03",
        script_relpath="scripts/t03_cross_disease_inference.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t03_provenance_adapter",
        track="t03",
        script_relpath="scripts/t03_provenance_adapter.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t03_shared_control_contrasts",
        track="t03",
        script_relpath="scripts/t03_shared_control_contrasts.py",
        output_mode="output_file",
    ),
    StageSpec(
        name="t04_hierarchical_calibration",
        track="t04",
        script_relpath="scripts/t04_hierarchical_calibration.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t04_incremental_refit_sensitivity",
        track="t04",
        script_relpath="scripts/t04_incremental_refit_sensitivity.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t04_negative_transfer_guard",
        track="t04",
        script_relpath="scripts/t04_negative_transfer_guard.py",
        output_mode="output_file",
    ),
    StageSpec(
        name="t04_sbc_gradient_audit",
        track="t04",
        script_relpath="scripts/t04_sbc_gradient_audit.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t04_derivative_hmc_audit",
        track="t04",
        script_relpath="scripts/t04_derivative_hmc_audit.py",
        output_mode="output_json_check",
    ),
)


class ArtifactDigest(TypedDict):
    """SHA-256 digest and size metadata for an emitted stage artifact."""

    path: str
    sha256: str
    bytes: int


class StageReceipt(TypedDict):
    """Execution and verification summary for one qualification stage."""

    stage: str
    track: TrackName
    script: str
    status: StageStatus
    exit_code: int | None
    runtime_s: float
    artifacts: list[ArtifactDigest]
    json_artifacts_verified: int
    promotion_flags_checked: int
    violations: list[str]
    error: str | None


class QualificationReceipt(TypedDict):
    """Top-level receipt emitted by the qualify subcommand."""

    schema_version: int
    work_package_id: str
    mode: Literal["qualify"]
    suite: SuiteChoice
    stage_count: int
    passed_stage_count: int
    failed_stage_count: int
    all_stages_passed: bool
    strict_json_verified: bool
    promotes_t03_results: Literal[False]
    promotes_t04_results: Literal[False]
    promotes_scientific_milestone: Literal[False]
    stages: list[StageReceipt]


class SharedControlPair(TypedDict):
    """Detected overlap of control sample IDs between distinct disease cohorts."""

    cohort_a: str
    disease_a: str
    cohort_b: str
    disease_b: str
    overlapping_control_ids: list[str]
    overlap_count: int
    guarded: bool


class AdmittedBundleReceipt(TypedDict):
    """Top-level receipt emitted by the admitted-bundle-check subcommand."""

    schema_version: int
    work_package_id: str
    mode: Literal["admitted-bundle-check"]
    manifest_path: str
    expected_sha256: str
    actual_sha256: str | None
    sha256_matched: bool
    strict_json_verified: bool
    protocol_hash: str | None
    data_rights: str | None
    cohort_count: int
    admitted_for_execution: bool
    violations: list[str]
    shared_control_pairs: list[SharedControlPair]
    promotes_t03_results: Literal[False]
    promotes_t04_results: Literal[False]
    promotes_scientific_milestone: Literal[False]


def _reject_json_constant(token: str) -> NoReturn:
    raise ValueError(f"Non-standard RFC 8259 JSON numeric token rejected: {token}")


def loads_strict_json(raw_text: str) -> object:
    """Parse strict RFC 8259 JSON, rejecting NaN, Infinity, and -Infinity."""
    return cast(object, json.loads(raw_text, parse_constant=_reject_json_constant))


def dumps_strict_json(payload: object) -> str:
    """Serialize payload as strict RFC 8259 JSON without non-finite floats."""
    return json.dumps(payload, indent=2, allow_nan=False) + "\n"


def sha256_bytes(data: bytes) -> str:
    """Return lowercase hexadecimal SHA-256 digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def is_valid_sha256_hex(value: str) -> bool:
    """Return True iff value is a 64-character hexadecimal SHA-256 digest."""
    return HEX_SHA256_RE.fullmatch(value) is not None


def find_promotion_violations(
    payload: object,
    *,
    prefix: str = "",
) -> tuple[int, list[str]]:
    """Recursively verify every promotion key in a JSON payload is strictly False."""
    checked = 0
    violations: list[str] = []
    if isinstance(payload, Mapping):
        mapping_val = cast(Mapping[object, object], payload)
        for raw_key, item in mapping_val.items():
            key = str(raw_key)
            key_path = f"{prefix}.{key}" if prefix else key
            key_lower = key.lower()
            if "promote" in key_lower or "promotion" in key_lower:
                checked += 1
                if item is not False:
                    violations.append(f"promotion_flag_violation:{key_path}={item!r}")
            sub_checked, sub_violations = find_promotion_violations(item, prefix=key_path)
            checked += sub_checked
            violations.extend(sub_violations)
    elif isinstance(payload, list):
        seq_val = cast(Sequence[object], payload)
        for index, item in enumerate(seq_val):
            item_path = f"{prefix}[{index}]"
            sub_checked, sub_violations = find_promotion_violations(item, prefix=item_path)
            checked += sub_checked
            violations.extend(sub_violations)
    return checked, violations


def select_stages(
    suite: SuiteChoice,
    specs: Sequence[StageSpec] = STAGE_SPECS,
) -> tuple[StageSpec, ...]:
    """Return ordered stage specifications for the requested suite."""
    if suite == "all":
        return tuple(specs)
    return tuple(spec for spec in specs if spec.track == suite)


def build_stage_command(
    spec: StageSpec,
    script_path: Path,
    stage_dir: Path,
    *,
    python_executable: str = sys.executable,
) -> list[str]:
    """Construct the deterministic CLI command for a T03 or T04 stage."""
    if spec.output_mode == "out_dir":
        return [python_executable, str(script_path), "--out-dir", str(stage_dir)]
    receipt_path = stage_dir / "receipt.json"
    if spec.output_mode == "output_file":
        return [python_executable, str(script_path), "--output", str(receipt_path)]
    return [python_executable, str(script_path), "--output-json", str(receipt_path), "--check"]


def _prepare_output_dir(output_dir: Path) -> None:
    if output_dir.is_symlink():
        raise ValueError(f"Output directory must not be a symlink: {output_dir}")
    if output_dir.exists() and not output_dir.is_dir():
        raise ValueError(f"Output path exists and is not a directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)


def _stage_environment(repo_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONWARNINGS"] = "error"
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
    *,
    repo_root: Path,
    timeout_s: float = DEFAULT_STAGE_TIMEOUT_S,
    python_executable: str = sys.executable,
) -> StageReceipt:
    """Execute one qualification stage and validate its strict JSON and non-promotion flags."""
    stage_dir = output_dir / spec.name
    script_path = repo_root / spec.script_relpath
    violations: list[str] = []
    artifacts: list[ArtifactDigest] = []
    json_verified = 0
    promotion_checked = 0
    exit_code: int | None = None
    error_message: str | None = None

    if stage_dir.exists() or stage_dir.is_symlink():
        return StageReceipt(
            stage=spec.name,
            track=spec.track,
            script=spec.script_relpath,
            status="error",
            exit_code=None,
            runtime_s=0.0,
            artifacts=[],
            json_artifacts_verified=0,
            promotion_flags_checked=0,
            violations=[f"stage_dir_exists:{stage_dir}"],
            error=f"Refusing to overwrite existing stage directory: {stage_dir}",
        )

    if not script_path.is_file():
        return StageReceipt(
            stage=spec.name,
            track=spec.track,
            script=spec.script_relpath,
            status="error",
            exit_code=None,
            runtime_s=0.0,
            artifacts=[],
            json_artifacts_verified=0,
            promotion_flags_checked=0,
            violations=[f"missing_stage_script:{spec.script_relpath}"],
            error=f"Stage script not found: {script_path}",
        )

    if spec.output_mode != "out_dir":
        stage_dir.mkdir(parents=True, exist_ok=False)

    cmd = build_stage_command(
        spec,
        script_path,
        stage_dir,
        python_executable=python_executable,
    )
    started = time.monotonic()
    try:
        completed = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            cwd=str(repo_root),
            env=_stage_environment(repo_root),
        )
        exit_code = int(completed.returncode)
    except (subprocess.TimeoutExpired, OSError) as exc:
        error_message = f"{type(exc).__name__}: {exc}"
        violations.append(f"stage_execution_error:{type(exc).__name__}")
    runtime_s = round(time.monotonic() - started, 6)

    if exit_code is not None and exit_code != 0:
        violations.append(f"nonzero_exit_code:{exit_code}")

    json_errors = 0
    if stage_dir.is_dir():
        for entry in sorted(stage_dir.rglob("*")):
            rel_path = entry.relative_to(output_dir).as_posix()
            if entry.is_symlink():
                violations.append(f"symlink_artifact:{rel_path}")
                continue
            if not entry.is_file():
                continue
            raw_bytes = entry.read_bytes()
            artifacts.append(
                ArtifactDigest(
                    path=rel_path,
                    sha256=sha256_bytes(raw_bytes),
                    bytes=len(raw_bytes),
                )
            )
            if entry.suffix.lower() == ".json":
                try:
                    parsed = loads_strict_json(raw_bytes.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                    json_errors += 1
                    violations.append(f"strict_json_error:{rel_path}:{exc}")
                    continue
                json_verified += 1
                checked_count, promo_violations = find_promotion_violations(parsed)
                promotion_checked += checked_count
                for violation in promo_violations:
                    violations.append(f"{rel_path}:{violation}")
                if isinstance(parsed, dict):
                    parsed_dict = cast(dict[str, object], parsed)
                    if "all_checks_passed" in parsed_dict and (
                        parsed_dict["all_checks_passed"] is not True
                    ):
                        violations.append(f"stage_checks_failed:{rel_path}")

    if exit_code == 0 and json_verified == 0 and json_errors == 0:
        violations.append("no_json_artifacts_emitted")

    status: StageStatus
    if error_message is not None:
        status = "error"
    elif violations:
        status = "failed"
    else:
        status = "passed"

    return StageReceipt(
        stage=spec.name,
        track=spec.track,
        script=spec.script_relpath,
        status=status,
        exit_code=exit_code,
        runtime_s=runtime_s,
        artifacts=artifacts,
        json_artifacts_verified=json_verified,
        promotion_flags_checked=promotion_checked,
        violations=violations,
        error=error_message,
    )


def run_qualify(
    output_dir: Path,
    suite: SuiteChoice = "all",
    *,
    repo_root: Path | None = None,
    stage_specs: Sequence[StageSpec] = STAGE_SPECS,
    timeout_s: float = DEFAULT_STAGE_TIMEOUT_S,
    python_executable: str = sys.executable,
) -> tuple[int, QualificationReceipt]:
    """Run selected T03/T04 qualification harnesses and emit a strict JSON receipt."""
    resolved_root = (
        repo_root.resolve() if repo_root is not None else Path(__file__).resolve().parents[1]
    )
    _prepare_output_dir(output_dir)
    receipt_path = output_dir / QUALIFICATION_RECEIPT_NAME
    if receipt_path.exists() or receipt_path.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing receipt: {receipt_path}")

    selected = select_stages(suite, stage_specs)
    stage_receipts = [
        run_stage(
            spec,
            output_dir,
            repo_root=resolved_root,
            timeout_s=timeout_s,
            python_executable=python_executable,
        )
        for spec in selected
    ]

    passed_count = sum(1 for item in stage_receipts if item["status"] == "passed")
    failed_count = len(stage_receipts) - passed_count
    strict_json_ok = all(
        not any(v.startswith("strict_json_error:") for v in item["violations"])
        for item in stage_receipts
    )
    all_passed = len(stage_receipts) > 0 and failed_count == 0

    receipt = QualificationReceipt(
        schema_version=SCHEMA_VERSION,
        work_package_id=WORK_PACKAGE_ID,
        mode="qualify",
        suite=suite,
        stage_count=len(stage_receipts),
        passed_stage_count=passed_count,
        failed_stage_count=failed_count,
        all_stages_passed=all_passed,
        strict_json_verified=strict_json_ok,
        promotes_t03_results=False,
        promotes_t04_results=False,
        promotes_scientific_milestone=False,
        stages=stage_receipts,
    )
    receipt_path.write_text(dumps_strict_json(receipt), encoding="utf-8")
    return (0 if all_passed else 1), receipt


def _check_public_rights_value(value: object, field_name: str, violations: list[str]) -> str | None:
    if not isinstance(value, str) or not value.strip():
        violations.append(f"invalid_data_rights:{field_name}:must_be_non_empty_string")
        return None
    normalized = value.strip().lower()
    if any(token in normalized for token in FORBIDDEN_RIGHTS_TOKENS):
        violations.append(f"restricted_data_rights:{field_name}:{normalized}")
        return normalized
    if normalized not in PUBLIC_DATA_RIGHTS:
        violations.append(f"non_public_data_rights:{field_name}:{normalized}")
        return normalized
    return normalized


def _check_optional_rights_fields(
    record: Mapping[str, object],
    prefix: str,
    violations: list[str],
) -> None:
    for field_name in RIGHTS_CLASSIFICATION_FIELDS:
        if field_name in record:
            _check_public_rights_value(record[field_name], f"{prefix}{field_name}", violations)
    for bool_field in FORBIDDEN_BOOL_FIELDS:
        if bool_field in record and record[bool_field] is True:
            violations.append(f"forbidden_data_flag:{prefix}{bool_field}=True")


def _extract_control_sample_ids(
    cohort: Mapping[str, object],
    cohort_label: str,
    violations: list[str],
) -> set[str]:
    if "control_sample_ids" not in cohort:
        return set()
    raw_controls = cohort["control_sample_ids"]
    if not isinstance(raw_controls, list):
        violations.append(f"invalid_control_sample_ids:{cohort_label}:must_be_list")
        return set()
    controls: set[str] = set()
    for idx, sample_id in enumerate(cast(Sequence[object], raw_controls)):
        if not isinstance(sample_id, str) or not sample_id.strip():
            violations.append(
                f"invalid_control_sample_id:{cohort_label}[{idx}]:must_be_non_empty_string"
            )
            continue
        controls.add(sample_id.strip())
    return controls


def run_admitted_bundle_check(
    manifest_path: Path,
    expected_sha256: str,
    output_dir: Path,
) -> tuple[int, AdmittedBundleReceipt]:
    """Validate an admitted T03/T04 public cohort manifest and emit a strict JSON receipt."""
    _prepare_output_dir(output_dir)
    receipt_path = output_dir / ADMITTED_BUNDLE_RECEIPT_NAME
    if receipt_path.exists() or receipt_path.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing receipt: {receipt_path}")

    violations: list[str] = []
    shared_control_pairs: list[SharedControlPair] = []
    actual_sha256: str | None = None
    sha256_matched = False
    strict_json_verified = False
    protocol_hash: str | None = None
    data_rights: str | None = None
    cohort_count = 0

    expected_clean = expected_sha256.strip()
    expected_valid = is_valid_sha256_hex(expected_clean)
    if not expected_valid:
        violations.append("invalid_expected_sha256:must_be_64_hex_chars")

    raw_bytes: bytes | None = None
    if manifest_path.is_symlink() or not manifest_path.is_file():
        violations.append(f"manifest_missing_or_unreadable:{manifest_path}")
    else:
        raw_bytes = manifest_path.read_bytes()
        actual_sha256 = sha256_bytes(raw_bytes)
        if expected_valid:
            if actual_sha256 == expected_clean.lower():
                sha256_matched = True
            else:
                violations.append(
                    f"sha256_mismatch:expected={expected_clean.lower()}:actual={actual_sha256}"
                )

    parsed_manifest: dict[str, object] | None = None
    if raw_bytes is not None:
        try:
            parsed_obj = loads_strict_json(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            violations.append(f"strict_json_error:{exc}")
        else:
            strict_json_verified = True
            if not isinstance(parsed_obj, dict):
                violations.append("manifest_root_not_object")
            else:
                parsed_manifest = cast(dict[str, object], parsed_obj)

    if parsed_manifest is not None:
        _, promo_violations = find_promotion_violations(parsed_manifest)
        violations.extend(promo_violations)

        raw_protocol_hash = parsed_manifest.get("protocol_hash")
        if (
            not isinstance(raw_protocol_hash, str)
            or not raw_protocol_hash.strip()
            or any(ch.isspace() for ch in raw_protocol_hash.strip())
        ):
            violations.append("missing_or_invalid_protocol_hash")
        else:
            protocol_hash = raw_protocol_hash.strip()

        data_rights = _check_public_rights_value(
            parsed_manifest.get("data_rights"),
            "data_rights",
            violations,
        )
        _check_optional_rights_fields(parsed_manifest, "", violations)

        guard_flag = parsed_manifest.get("shared_control_guard") is True
        raw_guard_method = parsed_manifest.get("shared_control_guard_method")
        shared_controls_guarded = (
            guard_flag and isinstance(raw_guard_method, str) and bool(raw_guard_method.strip())
        )

        raw_cohorts = parsed_manifest.get("cohorts")
        if not isinstance(raw_cohorts, list) or len(cast(Sequence[object], raw_cohorts)) == 0:
            violations.append("missing_or_empty_cohorts")
        else:
            cohorts_seq = cast(Sequence[object], raw_cohorts)
            cohort_count = len(cohorts_seq)
            seen_cohort_ids: set[str] = set()
            parsed_cohorts: list[tuple[str, str, set[str]]] = []

            for idx, item in enumerate(cohorts_seq):
                if not isinstance(item, dict):
                    violations.append(f"cohort_not_object:cohorts[{idx}]")
                    continue
                cohort = cast(dict[str, object], item)
                raw_cid = cohort.get("cohort_id")
                if not isinstance(raw_cid, str) or not raw_cid.strip():
                    violations.append(f"missing_cohort_id:cohorts[{idx}]")
                    cohort_id = f"cohorts[{idx}]"
                else:
                    cohort_id = raw_cid.strip()
                    if cohort_id in seen_cohort_ids:
                        violations.append(f"duplicate_cohort_id:{cohort_id}")
                    seen_cohort_ids.add(cohort_id)

                for meta_field in ("platform", "tissue"):
                    raw_meta = cohort.get(meta_field)
                    if not isinstance(raw_meta, str) or not raw_meta.strip():
                        violations.append(f"missing_cohort_{meta_field}:{cohort_id}")

                if "disease" in cohort:
                    raw_disease = cohort["disease"]
                    if not isinstance(raw_disease, str) or not raw_disease.strip():
                        violations.append(f"invalid_cohort_disease:{cohort_id}")
                        disease = cohort_id
                    else:
                        disease = raw_disease.strip()
                else:
                    disease = cohort_id

                if "data_rights" in cohort:
                    _check_public_rights_value(
                        cohort["data_rights"],
                        f"cohorts[{idx}].data_rights",
                        violations,
                    )
                _check_optional_rights_fields(cohort, f"cohorts[{idx}].", violations)

                controls = _extract_control_sample_ids(cohort, cohort_id, violations)
                parsed_cohorts.append((cohort_id, disease, controls))

            for idx_a in range(len(parsed_cohorts)):
                cohort_a, disease_a, controls_a = parsed_cohorts[idx_a]
                for idx_b in range(idx_a + 1, len(parsed_cohorts)):
                    cohort_b, disease_b, controls_b = parsed_cohorts[idx_b]
                    if disease_a == disease_b:
                        continue
                    overlap = sorted(controls_a & controls_b)
                    if overlap:
                        shared_control_pairs.append(
                            SharedControlPair(
                                cohort_a=cohort_a,
                                disease_a=disease_a,
                                cohort_b=cohort_b,
                                disease_b=disease_b,
                                overlapping_control_ids=overlap,
                                overlap_count=len(overlap),
                                guarded=shared_controls_guarded,
                            )
                        )
                        if not shared_controls_guarded:
                            violations.append(
                                f"unguarded_shared_controls:{cohort_a}<->{cohort_b}:{len(overlap)}"
                            )

    admitted = len(violations) == 0
    receipt = AdmittedBundleReceipt(
        schema_version=SCHEMA_VERSION,
        work_package_id=WORK_PACKAGE_ID,
        mode="admitted-bundle-check",
        manifest_path=str(manifest_path),
        expected_sha256=expected_clean,
        actual_sha256=actual_sha256,
        sha256_matched=sha256_matched,
        strict_json_verified=strict_json_verified,
        protocol_hash=protocol_hash,
        data_rights=data_rights,
        cohort_count=cohort_count,
        admitted_for_execution=admitted,
        violations=violations,
        shared_control_pairs=shared_control_pairs,
        promotes_t03_results=False,
        promotes_t04_results=False,
        promotes_scientific_milestone=False,
    )
    receipt_path.write_text(dumps_strict_json(receipt), encoding="utf-8")
    return (0 if admitted else 1), receipt


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for the T03-T04 qualification runner."""
    parser = argparse.ArgumentParser(
        description=(
            "Hosted qualification runner and admitted-bundle verifier for T03 "
            "(cross-disease inference, provenance adapter, shared-control contrasts) "
            "and T04 (hierarchical calibration, incremental refit sensitivity, "
            "negative-transfer guard, SBC gradient audit, derivative/HMC audit)."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    qualify_parser = subparsers.add_parser(
        "qualify",
        help="Run deterministic T03 and/or T04 offline qualification harnesses.",
    )
    qualify_parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory for per-stage outputs and qualification receipt.",
    )
    qualify_parser.add_argument(
        "--suite",
        choices=("all", "t03", "t04"),
        default="all",
        help="Qualification suite selection (default: all).",
    )

    bundle_parser = subparsers.add_parser(
        "admitted-bundle-check",
        help="Verify SHA-256, public-only data rights, metadata, and shared-control guards.",
    )
    bundle_parser.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="Path to candidate admitted cohort bundle manifest JSON.",
    )
    bundle_parser.add_argument(
        "--expected-sha256",
        type=str,
        required=True,
        help="Expected 64-character hexadecimal SHA-256 digest of the manifest file.",
    )
    bundle_parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory for the admitted-bundle verification receipt.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning zero on qualification/admission pass, non-zero otherwise."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    command = cast(str, args.command)
    if command == "qualify":
        suite = cast(SuiteChoice, args.suite)
        exit_code, qualify_receipt = run_qualify(
            output_dir=cast(Path, args.output_dir),
            suite=suite,
        )
        print(dumps_strict_json(qualify_receipt), end="")
        return exit_code

    exit_code, bundle_receipt = run_admitted_bundle_check(
        manifest_path=cast(Path, args.manifest),
        expected_sha256=cast(str, args.expected_sha256),
        output_dir=cast(Path, args.output_dir),
    )
    print(dumps_strict_json(bundle_receipt), end="")
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
