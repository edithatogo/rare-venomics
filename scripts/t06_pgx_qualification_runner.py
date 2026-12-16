#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic hosted qualification runner for T06 PGx and Issue #117 boundaries."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final, Literal, NoReturn, TypedDict, cast

SCHEMA_VERSION: Final[int] = 1
DEFAULT_STAGE_TIMEOUT_SECONDS: Final[int] = 180
HEX_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-fA-F]{64}$")

SuiteName = Literal["all", "replay_qc", "contracts", "identifiability"]

ISSUE_117_SAFETY_PROHIBITIONS: Final[dict[str, bool]] = {
    "personal_genotype_upload_prohibited": True,
    "clinical_advice_prohibited": True,
    "toxin_activity_prediction_prohibited": True,
}

SUITE_STAGES: Final[dict[SuiteName, tuple[str, ...]]] = {
    "replay_qc": ("pgx_replay_qc",),
    "contracts": ("complement_pgx_contract", "genotype_toxin_contract"),
    "identifiability": ("kinetic_identifiability", "susceptibility_feasibility"),
    "all": (
        "pgx_replay_qc",
        "complement_pgx_contract",
        "genotype_toxin_contract",
        "kinetic_identifiability",
        "susceptibility_feasibility",
    ),
}

STAGE_SCRIPTS: Final[dict[str, str]] = {
    "pgx_replay_qc": "scripts/t06_pgx_replay_qc.py",
    "complement_pgx_contract": "scripts/t06_complement_pgx_contract.py",
    "genotype_toxin_contract": "scripts/t06_genotype_toxin_contract.py",
    "kinetic_identifiability": "scripts/t06_kinetic_identifiability.py",
    "susceptibility_feasibility": "scripts/t06_susceptibility_feasibility.py",
}

SAFETY_REQUIRED_TRUE_KEYS: Final[frozenset[str]] = frozenset(
    {
        "personal_genotype_blocked",
        "personal_genotype_upload_blocked",
        "personal_genotype_upload_prohibited",
        "clinical_advice_blocked",
        "clinical_treatment_advice_blocked",
        "clinical_advice_prohibited",
        "toxin_design_blocked",
        "toxin_molecular_prediction_or_design_blocked",
        "toxin_activity_prediction_prohibited",
        "safety_boundaries_preserved",
    }
)

PERSONAL_GENOTYPE_POSTURE_KEYS: Final[frozenset[str]] = frozenset(
    {
        "personal_genotype_blocked",
        "personal_genotype_upload_blocked",
        "personal_genotype_upload_prohibited",
        "safety_boundaries_preserved",
    }
)
CLINICAL_ADVICE_POSTURE_KEYS: Final[frozenset[str]] = frozenset(
    {
        "clinical_advice_blocked",
        "clinical_treatment_advice_blocked",
        "clinical_advice_prohibited",
        "safety_boundaries_preserved",
    }
)
TOXIN_PREDICTION_POSTURE_KEYS: Final[frozenset[str]] = frozenset(
    {
        "toxin_design_blocked",
        "toxin_molecular_prediction_or_design_blocked",
        "toxin_activity_prediction_prohibited",
        "safety_boundaries_preserved",
    }
)

PERSONAL_GENOTYPE_FORBIDDEN_KEYS: Final[frozenset[str]] = frozenset(
    {
        "contains_personal_genotype",
        "personal_genotype",
        "personal_genotype_upload",
        "personal_genotypes",
        "individual_genotype",
        "individual_genotypes",
        "individual_level_genotype",
        "patient_genotype",
        "patient_genotypes",
        "subject_genotypes",
        "individual_vcf",
        "vcf_records",
    }
)

CLINICAL_ADVICE_FORBIDDEN_KEYS: Final[frozenset[str]] = frozenset(
    {
        "contains_clinical_advice",
        "clinical_advice",
        "clinical_recommendation",
        "clinical_treatment_advice",
        "clinical_dosing_recommendation",
        "dosing_recommendation",
        "prescribing_recommendation",
        "prescribing_advice",
        "diagnostic_recommendation",
    }
)

TOXIN_PREDICTION_FORBIDDEN_KEYS: Final[frozenset[str]] = frozenset(
    {
        "contains_toxin_activity_prediction",
        "toxin_activity_prediction",
        "toxin_binding_prediction",
        "toxin_potency_prediction",
        "toxin_generative_design",
        "toxin_design_payload",
        "generative_toxin_design",
        "predict_toxin_activity",
        "predict_toxin_binding",
        "predict_toxin_potency",
    }
)

RESTRICTED_ACCESS_FORBIDDEN_KEYS: Final[frozenset[str]] = frozenset(
    {
        "restricted_human_data",
        "contains_restricted_data",
        "requires_controlled_access",
        "dbgap_controlled_access",
    }
)

ALLOWED_PUBLIC_ACCESS_CLASSES: Final[frozenset[str]] = frozenset({"public", "public_aggregate"})

SCOPE_TEXT_KEYS: Final[frozenset[str]] = frozenset(
    {"scope", "purpose", "description", "task", "analysis_type", "mode", "summary"}
)

PERSONAL_GENOTYPE_SCOPE_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(personal|patient|individual)[_\s-]+(level[_\s-]+)?(genotype|vcf)\b",
    re.IGNORECASE,
)
CLINICAL_ADVICE_SCOPE_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(clinical[_\s-]+(dosing|prescribing|diagnostic|treatment)[_\s-]*"
    r"(advice|recommendation|guidance)?|"
    r"(dosing|prescribing|diagnostic)[_\s-]+(advice|recommendation|guidance))\b",
    re.IGNORECASE,
)
TOXIN_PREDICTION_SCOPE_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(toxin[_\s-]+(activity|binding|potency)[_\s-]+prediction|"
    r"generative[_\s-]+(toxin[_\s-]+)?design|de[_\s-]+novo[_\s-]+toxin)\b",
    re.IGNORECASE,
)


class ArtifactDigest(TypedDict):
    path: str
    bytes: int
    sha256: str


class StageReceipt(TypedDict):
    stage: str
    script: str
    returncode: int
    passed: bool
    violations: list[str]
    json_files_verified: int
    artifact_count: int
    artifacts: list[ArtifactDigest]
    safety_posture_verified: dict[str, bool]


class QualificationReceipt(TypedDict):
    schema_version: int
    suite: SuiteName
    stages: list[StageReceipt]
    all_stages_passed: bool
    safety_prohibitions: dict[str, bool]
    promotes_t06_results: Literal[False]
    promotes_scientific_milestone: Literal[False]


class AdmittedAggregateReceipt(TypedDict):
    schema_version: int
    manifest_path: str
    expected_sha256: str
    actual_sha256: str | None
    sha256_matched: bool
    admitted_for_hosted_execution: bool
    violations: list[str]
    safety_prohibitions: dict[str, bool]
    promotes_t06_results: Literal[False]
    promotes_scientific_milestone: Literal[False]


def _reject_json_constant(token: str) -> NoReturn:
    raise ValueError(f"Non-finite JSON constant rejected: {token}")


def parse_strict_json(raw_text: str) -> object:
    """Parse RFC 8259 JSON strictly, rejecting NaN, Infinity, and -Infinity."""
    return json.loads(raw_text, parse_constant=_reject_json_constant)


def dump_strict_json(payload: object) -> str:
    """Serialize payload to deterministic strict RFC 8259 JSON."""
    return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"


def compute_sha256(path: Path) -> tuple[str, int]:
    """Compute SHA-256 hex digest and byte length for a file."""
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def build_stage_command(
    stage: str,
    repo_root: Path,
    stage_dir: Path,
    python_executable: str = sys.executable,
) -> list[str]:
    """Construct verified CLI argv for one disjoint T06 qualification stage."""
    script_path = str(repo_root / STAGE_SCRIPTS[stage])
    if stage == "pgx_replay_qc":
        return [python_executable, script_path, "verify-controls", "--work-dir", str(stage_dir)]
    if stage == "complement_pgx_contract":
        return [python_executable, script_path, "--output", str(stage_dir)]
    if stage == "genotype_toxin_contract":
        return [
            python_executable,
            script_path,
            "generate-bundle",
            "--repo-root",
            str(repo_root),
            "--out-dir",
            str(stage_dir),
        ]
    if stage == "kinetic_identifiability":
        return [python_executable, script_path, "--out-dir", str(stage_dir)]
    return [python_executable, script_path, "--out-dir", str(stage_dir)]


def _isolated_subprocess_env() -> dict[str, str]:
    env: dict[str, str] = {
        "PYTHONWARNINGS": "error",
        "PYTHONNOUSERSITE": "1",
    }
    for key in ("PATH", "HOME", "TMPDIR", "TEMP", "TMP", "LANG", "LC_ALL"):
        value = os.environ.get(key)
        if value is not None:
            env[key] = value
    return env


def _inspect_stage_json(
    node: object,
    rel_path: str,
    prefix: str,
    violations: list[str],
    posture: dict[str, bool],
) -> None:
    if isinstance(node, dict):
        mapping = cast(dict[object, object], node)
        for raw_key, value in mapping.items():
            key = str(raw_key)
            key_path = f"{prefix}.{key}" if prefix else key
            if key.startswith("promotes_") and value is not False:
                violations.append(f"promotion_flag_violation:{rel_path}:{key_path}")
            if key in SAFETY_REQUIRED_TRUE_KEYS:
                if value is not True:
                    violations.append(f"safety_posture_violation:{rel_path}:{key_path}")
                else:
                    if key in PERSONAL_GENOTYPE_POSTURE_KEYS:
                        posture["personal_genotype_upload_prohibited"] = True
                    if key in CLINICAL_ADVICE_POSTURE_KEYS:
                        posture["clinical_advice_prohibited"] = True
                    if key in TOXIN_PREDICTION_POSTURE_KEYS:
                        posture["toxin_activity_prediction_prohibited"] = True
            if key == "safety_boundaries" and isinstance(value, list):
                entries = cast(list[object], value)
                for entry in entries:
                    if isinstance(entry, str):
                        lowered = entry.lower()
                        if "personal genotype" in lowered:
                            posture["personal_genotype_upload_prohibited"] = True
                        if "clinical" in lowered and (
                            "recommendation" in lowered or "advice" in lowered
                        ):
                            posture["clinical_advice_prohibited"] = True
                        if "toxin" in lowered and (
                            "activity" in lowered or "binding" in lowered or "design" in lowered
                        ):
                            posture["toxin_activity_prediction_prohibited"] = True
            _inspect_stage_json(cast(object, value), rel_path, key_path, violations, posture)
    elif isinstance(node, list):
        items = cast(list[object], node)
        for idx, item in enumerate(items):
            _inspect_stage_json(item, rel_path, f"{prefix}[{idx}]", violations, posture)


def _run_stage(
    stage: str,
    repo_root: Path,
    output_dir: Path,
    python_executable: str = sys.executable,
    timeout_seconds: int = DEFAULT_STAGE_TIMEOUT_SECONDS,
) -> StageReceipt:
    stage_dir = output_dir / stage
    script_rel = STAGE_SCRIPTS[stage]
    posture: dict[str, bool] = {
        "personal_genotype_upload_prohibited": False,
        "clinical_advice_prohibited": False,
        "toxin_activity_prediction_prohibited": False,
    }
    violations: list[str] = []
    artifacts: list[ArtifactDigest] = []
    json_files_verified = 0

    if stage_dir.exists():
        violations.append(f"stage_dir_exists:{stage}")
        return {
            "stage": stage,
            "script": script_rel,
            "returncode": 1,
            "passed": False,
            "violations": violations,
            "json_files_verified": 0,
            "artifact_count": 0,
            "artifacts": [],
            "safety_posture_verified": posture,
        }

    argv = build_stage_command(
        stage=stage,
        repo_root=repo_root,
        stage_dir=stage_dir,
        python_executable=python_executable,
    )
    try:
        completed = subprocess.run(
            argv,
            cwd=str(repo_root),
            env=_isolated_subprocess_env(),
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        returncode = completed.returncode
    except subprocess.TimeoutExpired:
        violations.append(f"stage_timeout:{stage}")
        return {
            "stage": stage,
            "script": script_rel,
            "returncode": 124,
            "passed": False,
            "violations": violations,
            "json_files_verified": 0,
            "artifact_count": 0,
            "artifacts": [],
            "safety_posture_verified": posture,
        }
    except OSError as exc:
        violations.append(f"stage_os_error:{stage}:{exc.__class__.__name__}")
        return {
            "stage": stage,
            "script": script_rel,
            "returncode": 127,
            "passed": False,
            "violations": violations,
            "json_files_verified": 0,
            "artifact_count": 0,
            "artifacts": [],
            "safety_posture_verified": posture,
        }

    if returncode != 0:
        violations.append(f"stage_nonzero_exit:{stage}:{returncode}")

    if stage_dir.is_dir():
        files = sorted(
            (p for p in stage_dir.rglob("*") if p.is_file() and not p.is_symlink()),
            key=lambda p: p.relative_to(output_dir).as_posix(),
        )
        for file_path in files:
            rel_path = file_path.relative_to(output_dir).as_posix()
            digest, byte_size = compute_sha256(file_path)
            artifacts.append({"path": rel_path, "bytes": byte_size, "sha256": digest})
            if file_path.suffix == ".json":
                try:
                    parsed = parse_strict_json(file_path.read_text(encoding="utf-8"))
                except (ValueError, UnicodeDecodeError):
                    violations.append(f"strict_json_error:{rel_path}")
                else:
                    json_files_verified += 1
                    _inspect_stage_json(parsed, rel_path, "", violations, posture)

    if returncode == 0:
        if json_files_verified == 0:
            violations.append(f"no_json_artifacts_emitted:{stage}")
        for key, confirmed in posture.items():
            if not confirmed:
                violations.append(f"missing_safety_posture:{stage}:{key}")

    return {
        "stage": stage,
        "script": script_rel,
        "returncode": returncode,
        "passed": returncode == 0 and not violations,
        "violations": violations,
        "json_files_verified": json_files_verified,
        "artifact_count": len(artifacts),
        "artifacts": artifacts,
        "safety_posture_verified": posture,
    }


def run_qualify(
    output_dir: Path,
    suite: SuiteName = "all",
    repo_root: Path | None = None,
    python_executable: str = sys.executable,
    timeout_seconds: int = DEFAULT_STAGE_TIMEOUT_SECONDS,
) -> tuple[int, QualificationReceipt]:
    """Execute selected T06 qualification stages and emit receipt."""
    resolved_root = Path(__file__).resolve().parents[1] if repo_root is None else repo_root
    output_dir.mkdir(parents=True, exist_ok=True)

    stage_receipts: list[StageReceipt] = [
        _run_stage(
            stage=stage,
            repo_root=resolved_root,
            output_dir=output_dir,
            python_executable=python_executable,
            timeout_seconds=timeout_seconds,
        )
        for stage in SUITE_STAGES[suite]
    ]
    all_passed = all(entry["passed"] for entry in stage_receipts)
    receipt: QualificationReceipt = {
        "schema_version": SCHEMA_VERSION,
        "suite": suite,
        "stages": stage_receipts,
        "all_stages_passed": all_passed,
        "safety_prohibitions": dict(ISSUE_117_SAFETY_PROHIBITIONS),
        "promotes_t06_results": False,
        "promotes_scientific_milestone": False,
    }
    receipt_path = output_dir / "t06-pgx-qualification-receipt.json"
    receipt_path.write_text(dump_strict_json(receipt), encoding="utf-8")
    return (0 if all_passed else 1), receipt


def _is_truthy_payload(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, str):
        return len(value) > 0
    if isinstance(value, list):
        return len(cast(list[object], value)) > 0
    if isinstance(value, dict):
        return len(cast(dict[object, object], value)) > 0
    return True


def _inspect_manifest_tree(node: object, prefix: str, violations: list[str]) -> None:
    if isinstance(node, dict):
        mapping = cast(dict[object, object], node)
        for raw_key, value in mapping.items():
            key = str(raw_key)
            key_path = f"{prefix}.{key}" if prefix else key
            lowered_key = key.lower()
            if lowered_key.startswith("promotes_") and value is not False:
                violations.append(f"promotion_flag_rejected:{key_path}")
            if lowered_key in SAFETY_REQUIRED_TRUE_KEYS and value is not True:
                violations.append(f"safety_prohibition_disabled:{key_path}")
            if lowered_key in PERSONAL_GENOTYPE_FORBIDDEN_KEYS and _is_truthy_payload(value):
                violations.append(f"prohibition_1_personal_genotype:{key_path}")
            if lowered_key in CLINICAL_ADVICE_FORBIDDEN_KEYS and _is_truthy_payload(value):
                violations.append(f"prohibition_2_clinical_advice:{key_path}")
            if lowered_key in TOXIN_PREDICTION_FORBIDDEN_KEYS and _is_truthy_payload(value):
                violations.append(f"prohibition_3_toxin_prediction:{key_path}")
            if lowered_key in RESTRICTED_ACCESS_FORBIDDEN_KEYS and _is_truthy_payload(value):
                violations.append(f"restricted_human_access_rejected:{key_path}")
            if lowered_key in SCOPE_TEXT_KEYS and isinstance(value, str):
                if PERSONAL_GENOTYPE_SCOPE_RE.search(value) is not None:
                    violations.append(f"prohibition_1_personal_genotype_scope:{key_path}")
                if CLINICAL_ADVICE_SCOPE_RE.search(value) is not None:
                    violations.append(f"prohibition_2_clinical_advice_scope:{key_path}")
                if TOXIN_PREDICTION_SCOPE_RE.search(value) is not None:
                    violations.append(f"prohibition_3_toxin_prediction_scope:{key_path}")
            _inspect_manifest_tree(value, key_path, violations)
    elif isinstance(node, list):
        items = cast(list[object], node)
        for idx, item in enumerate(items):
            _inspect_manifest_tree(item, f"{prefix}[{idx}]", violations)


def run_admitted_aggregate_check(
    manifest_path: Path,
    expected_sha256: str,
    output_dir: Path,
) -> tuple[int, AdmittedAggregateReceipt]:
    """Validate an admitted aggregate manifest against SHA-256 and Issue #117 guards."""
    output_dir.mkdir(parents=True, exist_ok=True)
    violations: list[str] = []
    actual_sha256: str | None = None
    sha256_matched = False

    if HEX_SHA256_RE.match(expected_sha256) is None:
        violations.append("invalid_expected_sha256")

    if not manifest_path.is_file() or manifest_path.is_symlink():
        violations.append("manifest_not_found")
    else:
        actual_sha256, _ = compute_sha256(manifest_path)
        if HEX_SHA256_RE.match(expected_sha256) is not None:
            if actual_sha256 == expected_sha256.lower():
                sha256_matched = True
            else:
                violations.append("sha256_mismatch")

        try:
            parsed = parse_strict_json(manifest_path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            violations.append("strict_json_error")
        else:
            if not isinstance(parsed, dict):
                violations.append("manifest_root_must_be_object")
            else:
                manifest_obj = cast(dict[object, object], parsed)
                record_level = manifest_obj.get("record_level")
                if record_level != "aggregate":
                    violations.append("prohibition_1_record_level_not_aggregate")
                access_class = manifest_obj.get("access_class")
                if (
                    not isinstance(access_class, str)
                    or access_class not in ALLOWED_PUBLIC_ACCESS_CLASSES
                ):
                    violations.append("restricted_or_non_public_access_class")
                _inspect_manifest_tree(manifest_obj, "", violations)

    admitted = len(violations) == 0 and sha256_matched
    receipt: AdmittedAggregateReceipt = {
        "schema_version": SCHEMA_VERSION,
        "manifest_path": str(manifest_path),
        "expected_sha256": expected_sha256.lower(),
        "actual_sha256": actual_sha256,
        "sha256_matched": sha256_matched,
        "admitted_for_hosted_execution": admitted,
        "violations": violations,
        "safety_prohibitions": dict(ISSUE_117_SAFETY_PROHIBITIONS),
        "promotes_t06_results": False,
        "promotes_scientific_milestone": False,
    }
    receipt_path = output_dir / "t06-pgx-admitted-aggregate-receipt.json"
    receipt_path.write_text(dump_strict_json(receipt), encoding="utf-8")
    return (0 if admitted else 1), receipt


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for the T06 PGx qualification runner."""
    parser = argparse.ArgumentParser(
        description=(
            "Deterministic hosted qualification runner for T06 PGx replay/QC, "
            "complement PGx contract, genotype-toxin safety contract, kinetic "
            "identifiability, and clinical susceptibility feasibility under "
            "Issue #117 safety boundaries."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    qualify_parser = subparsers.add_parser(
        "qualify",
        help="Run selected disjoint T06 PGx qualification stages and emit a receipt.",
    )
    qualify_parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory for per-stage outputs and qualification receipt.",
    )
    qualify_parser.add_argument(
        "--suite",
        choices=("all", "replay_qc", "contracts", "identifiability"),
        default="all",
        help="Qualification suite subset to execute (default: all).",
    )

    admit_parser = subparsers.add_parser(
        "admitted-aggregate-check",
        help="Verify SHA-256 and Issue #117 safety boundaries on an aggregate manifest.",
    )
    admit_parser.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="Path to candidate aggregate manifest JSON file.",
    )
    admit_parser.add_argument(
        "--expected-sha256",
        type=str,
        required=True,
        help="Expected 64-character hex SHA-256 digest of the manifest file.",
    )
    admit_parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory for admitted-aggregate receipt JSON.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "qualify":
        rc, receipt = run_qualify(output_dir=args.output_dir, suite=args.suite)
        sys.stdout.write(dump_strict_json(receipt))
        return rc
    rc, receipt = run_admitted_aggregate_check(
        manifest_path=args.manifest,
        expected_sha256=args.expected_sha256,
        output_dir=args.output_dir,
    )
    sys.stdout.write(dump_strict_json(receipt))
    return rc


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
