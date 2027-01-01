#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Hosted deterministic parser-fuzzing and statistical-mutation runner for A05.

Orchestrates offline repository parser fuzz targets and the A05 statistical
mutation audit in isolated subprocesses using Python 3.11+ standard library
only. Emits strict RFC 8259 JSON receipts with SHA-256 digests and enforces
explicit non-promotion boundaries (``promotes_a05: false``,
``promotes_scientific_milestone: false``).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import random
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, NoReturn, TypedDict, cast

import a05_statistical_mutation_audit as audit

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-A05-HOSTED-VERIFICATION-01"
MILESTONE_ID: Final[str] = "A05.advanced_verification"
RECEIPT_FILENAME: Final[str] = "a05-hosted-verification-receipt.json"
DEFAULT_SEED: Final[int] = 20261216
DEFAULT_ITERATIONS: Final[int] = 250
MIN_ITERATIONS: Final[int] = 1
MAX_ITERATIONS: Final[int] = 10_000
DEFAULT_STAGE_TIMEOUT_S: Final[float] = 120.0

SuiteChoice = Literal["all", "mutation", "fuzz"]
StageStatus = Literal["passed", "failed", "error"]
MutationMode = Literal["verify-controls", "run"]


@dataclass(frozen=True)
class MutationStepSpec:
    """Declarative specification for one isolated mutation verification step."""

    name: str
    script_relpath: str
    mode: MutationMode
    output_filename: str
    required_true_flags: tuple[str, ...]
    require_kill_rate_one: bool = False


@dataclass(frozen=True)
class FuzzTargetSpec:
    """Declarative specification for one discovered parser fuzz target."""

    name: str
    script_relpath: str


DEFAULT_MUTATION_STEPS: Final[tuple[MutationStepSpec, ...]] = (
    MutationStepSpec(
        name="a05_verify_controls",
        script_relpath="scripts/a05_statistical_mutation_audit.py",
        mode="verify-controls",
        output_filename="a05-verify-controls.json",
        required_true_flags=("all_controls_passed",),
        require_kill_rate_one=False,
    ),
    MutationStepSpec(
        name="a05_statistical_mutation_suite",
        script_relpath="scripts/a05_statistical_mutation_audit.py",
        mode="run",
        output_filename="a05-mutation-suite.json",
        required_true_flags=("all_killed", "all_bytes_unchanged"),
        require_kill_rate_one=True,
    ),
)

CONTROL_STEP, STATISTICAL_STEP = DEFAULT_MUTATION_STEPS
CORPUS_BY_TARGET: Final = {
    "fuzz/fuzz_intake_and_manifest_parsers.py": True,
    "fuzz/fuzz_qualification_parsers.py": False,
}

EDGE_CASE_PAYLOADS: Final[tuple[tuple[str, bytes], ...]] = (
    ("empty", b""),
    ("null_bytes", b"\x00\x00\x00\x00"),
    ("truncated_header", b'{"cpg_effects":[{"probe_id":'),
    ("invalid_utf8", b"\xff\xfe\xfd\x80\x81"),
    (
        "nan_inf_json_dict",
        b'{"ar1_rho":NaN,"bh_alpha":Infinity,"min_probes_per_bin":-Infinity}',
    ),
    ("nan_inf_json_list", b"[NaN, Infinity, -Infinity, 1e309, -1e309]"),
    ("deep_nesting_list", (b"[" * 48) + b"1" + (b"]" * 48)),
    ("deep_nesting_dict", (b'{"a":' * 48) + b"1" + (b"}" * 48)),
    ("oversized_length", b"{" + (b" " * 20_000) + b"}"),
    (
        "adversarial_delimiters",
        b'{"csv_text":"a,b\n"unterminated\x00;|\t\r\n",'
        b'"r_code":"x <- c("a",","readme_text":"###\x00"}',
    ),
)

_STRUCTURED_SEEDS: Final[tuple[bytes, ...]] = (
    b'{"ar1_rho":0.5,"min_probes_per_bin":3,"bin_max_gap_bp":1000,"bh_alpha":0.05}',
    b'{"matrix":[[2.0,0.5],[0.5,1.5]],"rhs":[1.0,-1.0]}',
    b'{"cpg_effects":[{"probe_id":"cg1","chrom":"chr1","pos":100,"pval":0.01,"masked":false}]}',
    (
        b'{"effect_rows":[{"study_id":"S1","disease":"Kabuki","region_id":"R1",'
        b'"effect":0.5,"se":0.15,"n_cases":10,"n_controls":10,'
        b'"ontology_group":"chromatin","outcome_edge_excluded":true}]}'
    ),
    b"[0.001, 0.05, null, 0.99]",
)

_EXTREME_NUMBERS: Final[tuple[str, ...]] = (
    "NaN",
    "Infinity",
    "-Infinity",
    "1e309",
    "-1e309",
    "9" * 400,
    "-0.0",
    "1e-308",
)


class ArtifactDigest(TypedDict):
    """SHA-256 digest and size metadata for an emitted artifact."""

    path: str
    sha256: str
    bytes: int


class MutationStepReceipt(TypedDict):
    """Execution and verification summary for one mutation audit step."""

    step: str
    script: str
    mode: MutationMode
    status: StageStatus
    exit_code: int | None
    runtime_s: float
    artifact: ArtifactDigest | None
    checked_guard_flags: int
    controls_passed: bool | None
    total_mutants: int | None
    killed_mutants: int | None
    kill_rate: float | None
    violations: list[str]
    error: str | None


class MutationSummary(TypedDict):
    """Aggregated summary for the mutation verification stage."""

    executed: bool
    passed: bool
    step_count: int
    passed_step_count: int
    failed_step_count: int
    controls_passed: bool | None
    total_mutants: int
    killed_mutants: int
    kill_rate: float | None
    runtime_s: float
    steps: list[MutationStepReceipt]
    artifacts: list[ArtifactDigest]
    violations: list[str]


class FuzzCrashRecord(TypedDict):
    """Deterministic diagnostic record for an unhandled fuzz crash or leakage."""

    input_index: int
    category: str
    input_sha256: str
    exception_type: str
    exception_message: str


class FuzzWorkerReport(TypedDict):
    """Strict JSON report emitted by the isolated fuzz worker subprocess."""

    schema_version: int
    target: str
    entrypoint: str | None
    seed: int
    iterations: int
    edge_case_inputs: int
    total_inputs: int
    inputs_executed: int
    crash_count: int
    non_finite_leakage_count: int
    corpus_executed: bool
    runtime_s: float
    all_checks_passed: bool
    crashes: list[FuzzCrashRecord]
    error: str | None
    promotes_a05: Literal[False]
    promotes_scientific_milestone: Literal[False]


class FuzzTargetReceipt(TypedDict):
    """Verification receipt for one fuzz target in the parent stage."""

    target: str
    script: str
    entrypoint: str | None
    status: StageStatus
    exit_code: int | None
    runtime_s: float
    inputs_executed: int
    crash_count: int
    non_finite_leakage_count: int
    artifact: ArtifactDigest | None
    checked_guard_flags: int
    violations: list[str]
    error: str | None


class FuzzSummary(TypedDict):
    """Aggregated summary for the deterministic parser-fuzzing stage."""

    executed: bool
    passed: bool
    target_count: int
    passed_target_count: int
    failed_target_count: int
    total_inputs_executed: int
    total_crashes: int
    total_non_finite_leakages: int
    runtime_s: float
    targets: list[FuzzTargetReceipt]
    artifacts: list[ArtifactDigest]
    violations: list[str]


class HostedVerificationReceipt(TypedDict):
    """Top-level receipt emitted by the qualify subcommand."""

    schema_version: int
    work_package_id: str
    milestone: str
    mode: Literal["qualify"]
    suite: SuiteChoice
    seed: int
    iterations: int
    all_stages_passed: bool
    strict_json_verified: bool
    promotes_a05: Literal[False]
    promotes_scientific_milestone: Literal[False]
    mutation_summary: MutationSummary
    fuzz_summary: FuzzSummary
    artifact_digests: list[ArtifactDigest]


def _reject_json_constant(token: str) -> NoReturn:
    raise ValueError(f"Non-standard RFC 8259 JSON numeric token rejected: {token}")


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return result


def loads_strict_json(raw_text: str) -> object:
    """Require unique fields and finite numbers, including exponent overflow."""
    result: object = json.loads(
        raw_text, parse_constant=_reject_json_constant, object_pairs_hook=_unique_fields
    )
    dumps_strict_json(result)
    return result


def dumps_strict_json(payload: object) -> str:
    """Serialize payload as strict RFC 8259 JSON without non-finite floats."""
    return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"


def sha256_bytes(data: bytes) -> str:
    """Return lowercase hexadecimal SHA-256 digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def validate_bounds(seed: int, iterations: int) -> None:
    """Validate deterministic seed >= 0 and bounded 1 <= iterations <= 10000."""
    if isinstance(seed, bool) or seed < 0:
        raise ValueError(f"seed must be an integer >= 0; got {seed!r}")
    if isinstance(iterations, bool) or not (MIN_ITERATIONS <= iterations <= MAX_ITERATIONS):
        raise ValueError(
            f"iterations must be between {MIN_ITERATIONS} and {MAX_ITERATIONS}; got {iterations!r}"
        )


def _prepare_output_dir(output_dir: Path) -> Path:
    """Reject symlinks before resolving output_dir relative to the caller CWD."""
    if output_dir.is_symlink():
        raise ValueError(f"Output directory must not be a symlink: {output_dir}")
    resolved = output_dir.resolve()
    if resolved.exists() and not resolved.is_dir():
        raise ValueError(f"Output path exists and is not a directory: {resolved}")
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _stage_environment(repo_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONWARNINGS"] = "error"
    scripts_dir = str(repo_root / "scripts")
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{scripts_dir}{os.pathsep}{existing}" if existing else scripts_dir
    return env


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
            sub_checked, sub_violations = find_promotion_violations(
                item, prefix=f"{prefix}[{index}]"
            )
            checked += sub_checked
            violations.extend(sub_violations)
    return checked, violations


def _is_rate(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1


def _validate_authoritative_flags(
    parsed: Mapping[str, object],
    *,
    required_true_flags: Sequence[str],
    require_kill_rate_one: bool,
) -> list[str]:
    """Validate required and reported authoritative pass and kill-rate flags."""
    violations: list[str] = []
    checked_flags: set[str] = set()
    for flag in required_true_flags:
        checked_flags.add(flag)
        if parsed.get(flag) is not True:
            violations.append(f"authoritative_flag_failed:{flag}")

    for optional_flag in (
        "all_controls_passed",
        "all_checks_passed",
        "all_killed",
        "all_bytes_unchanged",
    ):
        if optional_flag in parsed and optional_flag not in checked_flags:
            if parsed[optional_flag] is not True:
                violations.append(f"authoritative_flag_failed:{optional_flag}")

    if "status" in parsed and parsed["status"] != "passed":
        violations.append(f"authoritative_status_failed:{parsed['status']!r}")

    if require_kill_rate_one or "kill_rate" in parsed:
        raw_rate = parsed.get("kill_rate")
        if not _is_rate(raw_rate) or not math.isclose(
            float(cast(int | float, raw_rate)), 1.0, rel_tol=0.0, abs_tol=1e-9
        ):
            violations.append(f"authoritative_kill_rate_failed:{raw_rate!r}")

    return violations


def _load_and_verify_json_artifact(
    artifact_path: Path,
    resolved_output_dir: Path,
) -> tuple[ArtifactDigest | None, dict[str, object] | None, int, list[str]]:
    """Hash, strict-parse, and non-promotion-check an emitted JSON artifact."""
    rel_path = artifact_path.relative_to(resolved_output_dir).as_posix()
    if artifact_path.is_symlink():
        return None, None, 0, [f"symlink_artifact:{rel_path}"]
    if not artifact_path.is_file():
        return None, None, 0, [f"missing_artifact:{rel_path}"]

    raw_bytes = artifact_path.read_bytes()
    digest = ArtifactDigest(
        path=rel_path,
        sha256=sha256_bytes(raw_bytes),
        bytes=len(raw_bytes),
    )
    try:
        parsed_obj = loads_strict_json(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        return digest, None, 0, [f"strict_json_error:{rel_path}:{exc}"]

    if not isinstance(parsed_obj, dict):
        return digest, None, 0, [f"strict_json_error:{rel_path}:root_not_object"]

    parsed_dict = cast(dict[str, object], parsed_obj)
    checked_flags, promo_violations = find_promotion_violations(parsed_dict)
    prefixed = [f"{rel_path}:{item}" for item in promo_violations]
    return digest, parsed_dict, checked_flags, prefixed


def _matches(record: object, **fields: object) -> bool:
    """Compare required fields without accepting a boolean in place of a count."""
    if not isinstance(record, dict):
        return False
    observed = cast(dict[str, object], record)
    return all(
        key in observed and type(observed[key]) is type(value) and observed[key] == value
        for key, value in fields.items()
    )


def _checkout_revision(repo_root: Path) -> str:
    """Record the checkout base. Per-file digests identify the actual tested inputs."""
    if not (repo_root / ".git").exists():
        raise ValueError("Missing Git checkout")
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "HEAD^{commit}"],
        cwd=repo_root,
        env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        text=True,
        timeout=10,
        stderr=subprocess.PIPE,
    ).strip()
    if not audit.COMMIT_SHA_RE.fullmatch(revision):
        raise ValueError("Invalid Git revision")
    return revision


def _control_results_match(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    controls = cast(dict[str, object], value)
    return (
        _matches(
            controls.get("invalid_anchor_counts_rejected"),
            passed=True,
            ambiguous_anchor_count=2,
            missing_anchor_count=0,
            errored=2,
            all_killed=False,
        )
        and _matches(
            controls.get("strict_overwrite_refusal"),
            passed=True,
            bytes_preserved_on_refusal=True,
            refused_without_flag=True,
            succeeded_with_overwrite_flag=True,
        )
        and _matches(
            controls.get("surviving_mutant_flagged"),
            passed=True,
            survived=1,
            exit_code=1,
            all_killed=False,
        )
    )


def _statistical_results_match(
    record: Mapping[str, object], repo_root: Path, revision: str
) -> bool:
    """Bind the summary to each registered fault, expected source and in-memory change."""
    specs = audit.MUTANT_BY_ID
    rows = record.get("mutants")
    if not isinstance(rows, list) or len(cast(list[object], rows)) != len(specs):
        return False
    modules = sorted({s.target_path for s in specs.values()})
    sources = {p: (repo_root / p).read_bytes() for p in modules}
    pins = {p: sha256_bytes(data) for p, data in sources.items()}
    if not _matches(
        record,
        status="passed",
        source_revision=revision,
        execution_mode="isolated_subprocess_in_memory",
        total_mutants=len(specs),
        killed=len(specs),
        survived=0,
        errored=0,
        kill_rate=1.0,
        target_modules=modules,
        source_sha256_before=pins,
        source_sha256_after=pins,
    ) or not _matches(
        record.get("honesty_boundary"),
        in_memory_only=True,
        promotes_a05=False,
        promotes_milestones=False,
        admits_real_cohorts=False,
    ):
        return False
    remaining = dict(specs)
    for raw in cast(list[object], rows):
        if not isinstance(raw, dict):
            return False
        row = cast(dict[str, object], raw)
        key = row.get("mutant_id")
        if not isinstance(key, str) or key not in remaining:
            return False
        spec = remaining.pop(key)
        path = spec.target_path
        source = sources[path].decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        changed, _ = audit.apply_in_memory_mutation(
            source, spec.before, spec.after, mutant_id=key, target_path=path
        )
        if not _matches(
            row,
            status="killed",
            target_path=path,
            invariant_category=spec.invariant_category,
            baseline_detail="passed",
            anchor_match_count=1,
            baseline_passed=True,
            bytes_unchanged=True,
            mutant_killed=True,
            target_sha256_before=pins[path],
            target_sha256_after=pins[path],
            mutated_sha256=sha256_bytes(changed.encode()),
        ):
            return False
    return True


def _build_mutation_command(
    spec: MutationStepSpec,
    script_path: Path,
    repo_root: Path,
    artifact_path: Path,
    *,
    python_executable: str,
) -> list[str]:
    if spec.mode == "verify-controls":
        return [
            python_executable,
            str(script_path),
            "verify-controls",
            "--output",
            str(artifact_path),
        ]
    return [
        python_executable,
        str(script_path),
        "run",
        "--repo-root",
        str(repo_root),
        "--output",
        str(artifact_path),
    ]


def run_mutation_stage(
    resolved_output_dir: Path,
    *,
    repo_root: Path,
    steps: Sequence[MutationStepSpec] = DEFAULT_MUTATION_STEPS,
    timeout_s: float = DEFAULT_STAGE_TIMEOUT_S,
    python_executable: str = sys.executable,
) -> MutationSummary:
    """Execute mutation verification steps in isolated subprocesses and validate receipts."""
    stage_dir = resolved_output_dir / "mutation"
    if stage_dir.exists() or stage_dir.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing stage directory: {stage_dir}")
    stage_dir.mkdir(parents=True, exist_ok=False)

    stage_start = time.monotonic()
    step_receipts: list[MutationStepReceipt] = []
    artifacts: list[ArtifactDigest] = []
    stage_violations: list[str] = []
    controls_passed: bool | None = None
    total_mutants = 0
    killed_mutants = 0
    kill_rate: float | None = None

    for spec in steps:
        script_path = repo_root / spec.script_relpath
        artifact_path = stage_dir / spec.output_filename
        violations: list[str] = []
        error_message: str | None = None
        exit_code: int | None = None

        if script_path.is_symlink() or not script_path.is_file():
            step_receipts.append(
                MutationStepReceipt(
                    step=spec.name,
                    script=spec.script_relpath,
                    mode=spec.mode,
                    status="error",
                    exit_code=None,
                    runtime_s=0.0,
                    artifact=None,
                    checked_guard_flags=0,
                    controls_passed=None,
                    total_mutants=None,
                    killed_mutants=None,
                    kill_rate=None,
                    violations=[f"missing_mutation_script:{spec.script_relpath}"],
                    error=f"Mutation script missing or symlinked: {script_path}",
                )
            )
            stage_violations.append(f"{spec.name}:missing_mutation_script")
            continue

        cmd = _build_mutation_command(
            spec,
            script_path,
            repo_root,
            artifact_path,
            python_executable=python_executable,
        )
        revision = ""
        started = time.monotonic()
        try:
            if spec == STATISTICAL_STEP:
                revision = _checkout_revision(repo_root)
                cmd.extend(["--source-revision", revision])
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
        except (subprocess.SubprocessError, OSError, ValueError) as exc:
            if spec == STATISTICAL_STEP and not revision:
                violations.append("unverified_source_revision")
            error_message = f"{type(exc).__name__}: {exc}"
            violations.append(f"step_execution_error:{type(exc).__name__}")
        runtime_s = round(time.monotonic() - started, 6)

        if exit_code is not None and exit_code != 0:
            violations.append(f"nonzero_exit_code:{exit_code}")

        artifact: ArtifactDigest | None = None
        checked_flags = 0
        step_controls: bool | None = None
        step_total: int | None = None
        step_killed: int | None = None
        step_rate: float | None = None

        if error_message is None:
            artifact, parsed, checked_flags, artifact_violations = _load_and_verify_json_artifact(
                artifact_path, resolved_output_dir
            )
            violations.extend(artifact_violations)
            if artifact is not None:
                artifacts.append(artifact)
            if parsed is not None:
                violations.extend(
                    _validate_authoritative_flags(
                        parsed,
                        required_true_flags=spec.required_true_flags,
                        require_kill_rate_one=spec.require_kill_rate_one,
                    )
                )
                if spec in DEFAULT_MUTATION_STEPS:
                    if not _matches(
                        parsed,
                        schema_version=audit.SCHEMA_VERSION,
                        work_package=audit.WORK_PACKAGE_ID,
                        milestone=MILESTONE_ID,
                        promotes_a05=False,
                        promotes_milestones=False,
                        admits_real_cohorts=False,
                    ):
                        violations.append("invalid_mutation_identity_or_scope")
                    if spec == CONTROL_STEP:
                        if parsed.keys() & {
                            "total_mutants",
                            "killed",
                            "survived",
                            "errored",
                            "kill_rate",
                            "mutants",
                        }:
                            violations.append("unexpected_statistical_totals")
                        if not _control_results_match(parsed.get("controls")):
                            violations.append("inconsistent_mutation_controls")
                    else:
                        if parsed.keys() & {"controls", "all_controls_passed"}:
                            violations.append("unexpected_control_results")
                        try:
                            matches = _statistical_results_match(parsed, repo_root, revision)
                        except (OSError, ValueError, audit.AnchorMatchError):
                            matches = False
                        if not matches:
                            violations.append("inconsistent_statistical_results")
                if spec != STATISTICAL_STEP and isinstance(parsed.get("all_controls_passed"), bool):
                    step_controls = cast(bool, parsed["all_controls_passed"])
                    controls_passed = step_controls
                if spec != CONTROL_STEP:
                    raw_total = parsed.get("total_mutants")
                    raw_killed = parsed.get("killed")
                    raw_rate = parsed.get("kill_rate")
                    if isinstance(raw_total, int) and not isinstance(raw_total, bool):
                        step_total = raw_total
                        total_mutants += raw_total
                    if isinstance(raw_killed, int) and not isinstance(raw_killed, bool):
                        step_killed = raw_killed
                        killed_mutants += raw_killed
                    if _is_rate(raw_rate):
                        step_rate = float(cast(int | float, raw_rate))
                        kill_rate = step_rate

        status: StageStatus
        if error_message is not None:
            status = "error"
        elif violations:
            status = "failed"
        else:
            status = "passed"

        if violations:
            stage_violations.extend(f"{spec.name}:{item}" for item in violations)

        step_receipts.append(
            MutationStepReceipt(
                step=spec.name,
                script=spec.script_relpath,
                mode=spec.mode,
                status=status,
                exit_code=exit_code,
                runtime_s=runtime_s,
                artifact=artifact,
                checked_guard_flags=checked_flags,
                controls_passed=step_controls,
                total_mutants=step_total,
                killed_mutants=step_killed,
                kill_rate=step_rate,
                violations=violations,
                error=error_message,
            )
        )

    passed_count = sum(1 for item in step_receipts if item["status"] == "passed")
    failed_count = len(step_receipts) - passed_count
    if not step_receipts:
        stage_violations.append("no_mutation_steps_configured")

    return MutationSummary(
        executed=True,
        passed=len(step_receipts) > 0 and failed_count == 0,
        step_count=len(step_receipts),
        passed_step_count=passed_count,
        failed_step_count=failed_count,
        controls_passed=controls_passed,
        total_mutants=total_mutants,
        killed_mutants=killed_mutants,
        kill_rate=kill_rate,
        runtime_s=round(time.monotonic() - stage_start, 6),
        steps=step_receipts,
        artifacts=artifacts,
        violations=stage_violations,
    )


def discover_fuzz_targets(repo_root: Path) -> tuple[FuzzTargetSpec, ...]:
    """Discover all repository parser fuzz harnesses under fuzz/fuzz_*.py."""
    fuzz_dir = repo_root / "fuzz"
    if not fuzz_dir.is_dir() or fuzz_dir.is_symlink():
        return ()
    targets: list[FuzzTargetSpec] = []
    for entry in sorted(fuzz_dir.glob("fuzz_*.py")):
        if entry.is_file() or entry.is_symlink():
            rel = entry.relative_to(repo_root).as_posix()
            targets.append(FuzzTargetSpec(name=entry.stem, script_relpath=rel))
    return tuple(targets)


def generate_fuzz_payloads(seed: int, iterations: int) -> list[tuple[str, bytes]]:
    """Build deterministic edge-case and PRNG-mutated byte payloads for fuzz targets."""
    validate_bounds(seed, iterations)
    payloads: list[tuple[str, bytes]] = list(EDGE_CASE_PAYLOADS)
    rng = random.Random(seed)
    for idx in range(iterations):
        mode = idx % 5
        if mode == 0:
            blob = bytes(rng.getrandbits(8) for _ in range(rng.randint(1, 128)))
            payloads.append(("prng_raw_bytes", blob))
        elif mode == 1:
            structured_round = idx // 5
            base = bytearray(_STRUCTURED_SEEDS[structured_round % len(_STRUCTURED_SEEDS)])
            pos = rng.randrange(len(base))
            base[pos] = rng.randrange(0, 128)
            if structured_round % 2 == 1 and len(base) > 4:
                cut = rng.randint(1, len(base) - 1)
                blob = bytes(base[:cut])
            else:
                blob = bytes(base)
            payloads.append(("prng_mutated_json", blob))
        elif mode == 2:
            extreme = rng.choice(_EXTREME_NUMBERS)
            blob = (
                '{"effect_rows":[{"study_id":"S1","disease":"D1","region_id":"R1",'
                f'"effect":{extreme},"se":0.1,"n_cases":5,"n_controls":5,'
                '"ontology_group":"G1","outcome_edge_excluded":true}],'
                f'"ar1_rho":{extreme},"rhs":[{extreme}]}}'
            ).encode()
            payloads.append(("prng_extreme_number", blob))
        elif mode == 3:
            depth = rng.randint(1, 40)
            blob = (b"[" * depth) + b"1" + (b"]" * depth)
            payloads.append(("prng_deep_nesting", blob))
        else:
            sep = rng.choice([b"\x00", b"\xff\xfe", b",", b";", b"|", b"\r\n", b'"'])
            prefix = rng.choice([b'{"csv_text":"', b'{"r_code":"', b'{"readme_text":"', b""])
            suffix = b'"}' if prefix else b""
            blob = prefix + sep.join(b"tok" for _ in range(rng.randint(1, 8))) + suffix
            payloads.append(("prng_adversarial_delimiter", blob))
    return payloads


def _load_fuzz_entrypoint(
    target_path: Path,
) -> tuple[str, Callable[[bytes], object], Callable[..., object] | None]:
    """Load fuzz target module and resolve fuzz_one_input or TestOneInput entrypoint."""
    spec = importlib.util.spec_from_file_location(f"_a05_fuzz_{target_path.stem}", target_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load fuzz module spec from {target_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    entrypoint_name: str | None = None
    entrypoint_fn: Callable[[bytes], object] | None = None
    for candidate in ("fuzz_one_input", "TestOneInput"):
        attr = getattr(module, candidate, None)
        if callable(attr):
            entrypoint_name = candidate
            entrypoint_fn = cast(Callable[[bytes], object], attr)
            break

    if entrypoint_name is None or entrypoint_fn is None:
        raise RuntimeError(
            f"Fuzz target {target_path.name} defines neither fuzz_one_input nor TestOneInput"
        )

    raw_corpus = getattr(module, "run_deterministic_corpus", None)
    corpus_fn: Callable[..., object] | None = raw_corpus if callable(raw_corpus) else None
    return entrypoint_name, entrypoint_fn, corpus_fn


def run_fuzz_worker(
    target_path: Path,
    *,
    seed: int,
    iterations: int,
    output_path: Path,
) -> tuple[int, FuzzWorkerReport]:
    """Execute bounded deterministic fuzzing against one target and emit a strict JSON report."""
    validate_bounds(seed, iterations)
    if output_path.is_symlink():
        raise ValueError(f"Worker output path must not be a symlink: {output_path}")
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite worker output: {output_path}")

    started = time.monotonic()
    crashes: list[FuzzCrashRecord] = []
    non_finite_count = 0
    inputs_executed = 0
    corpus_executed = False
    entrypoint_name: str | None = None
    error_message: str | None = None

    payloads = generate_fuzz_payloads(seed, iterations)
    if target_path.is_symlink() or not target_path.is_file():
        error_message = f"Fuzz target missing or symlinked: {target_path}"
    else:
        try:
            entrypoint_name, entrypoint_fn, corpus_fn = _load_fuzz_entrypoint(target_path)
        except Exception as exc:
            error_message = f"{type(exc).__name__}: {exc}"
        else:
            for idx, (category, blob) in enumerate(payloads):
                inputs_executed += 1
                try:
                    result = entrypoint_fn(blob)
                except Exception as exc:
                    crashes.append(
                        FuzzCrashRecord(
                            input_index=idx,
                            category=category,
                            input_sha256=sha256_bytes(blob),
                            exception_type=type(exc).__name__,
                            exception_message=str(exc),
                        )
                    )
                    break
                if result is not None:
                    try:
                        dumps_strict_json(result)
                    except (ValueError, TypeError) as exc:
                        non_finite_count += 1
                        crashes.append(
                            FuzzCrashRecord(
                                input_index=idx,
                                category=f"{category}:non_finite_return",
                                input_sha256=sha256_bytes(blob),
                                exception_type=type(exc).__name__,
                                exception_message=str(exc),
                            )
                        )
                        break

            if not crashes and non_finite_count == 0 and corpus_fn is not None:
                corpus_executed = True
                try:
                    corpus_result = corpus_fn(n_mutations=min(iterations, 400), seed=seed)
                    dumps_strict_json(corpus_result)
                except Exception as exc:
                    crashes.append(
                        FuzzCrashRecord(
                            input_index=-1,
                            category="target_deterministic_corpus",
                            input_sha256=sha256_bytes(f"{seed}:{iterations}".encode()),
                            exception_type=type(exc).__name__,
                            exception_message=str(exc),
                        )
                    )

    crash_count = len(crashes) - non_finite_count
    all_passed = error_message is None and crash_count == 0 and non_finite_count == 0
    report = FuzzWorkerReport(
        schema_version=SCHEMA_VERSION,
        target=target_path.name,
        entrypoint=entrypoint_name,
        seed=seed,
        iterations=iterations,
        edge_case_inputs=len(EDGE_CASE_PAYLOADS),
        total_inputs=len(payloads),
        inputs_executed=inputs_executed,
        crash_count=crash_count,
        non_finite_leakage_count=non_finite_count,
        corpus_executed=corpus_executed,
        runtime_s=round(time.monotonic() - started, 6),
        all_checks_passed=all_passed,
        crashes=crashes,
        error=error_message,
        promotes_a05=False,
        promotes_scientific_milestone=False,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(dumps_strict_json(report), encoding="utf-8")
    return (0 if all_passed else 1), report


def run_fuzz_stage(
    resolved_output_dir: Path,
    *,
    repo_root: Path,
    seed: int,
    iterations: int,
    targets: Sequence[FuzzTargetSpec] | None = None,
    timeout_s: float = DEFAULT_STAGE_TIMEOUT_S,
    python_executable: str = sys.executable,
) -> FuzzSummary:
    """Run deterministic bounded fuzzing across all discovered parser fuzz targets."""
    stage_dir = resolved_output_dir / "fuzz"
    if stage_dir.exists() or stage_dir.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing stage directory: {stage_dir}")
    stage_dir.mkdir(parents=True, exist_ok=False)

    stage_start = time.monotonic()
    discovered = discover_fuzz_targets(repo_root) if targets is None else tuple(targets)
    if not discovered:
        return FuzzSummary(
            executed=True,
            passed=False,
            target_count=0,
            passed_target_count=0,
            failed_target_count=0,
            total_inputs_executed=0,
            total_crashes=0,
            total_non_finite_leakages=0,
            runtime_s=round(time.monotonic() - stage_start, 6),
            targets=[],
            artifacts=[],
            violations=["no_fuzz_targets_discovered"],
        )

    runner_script = Path(__file__).resolve()
    target_receipts: list[FuzzTargetReceipt] = []
    artifacts: list[ArtifactDigest] = []
    stage_violations: list[str] = []
    total_inputs = 0
    total_crashes = 0
    total_non_finite = 0

    for spec in discovered:
        target_path = repo_root / spec.script_relpath
        artifact_path = stage_dir / f"{spec.name}.json"
        violations: list[str] = []
        error_message: str | None = None
        exit_code: int | None = None
        entrypoint: str | None = None
        inputs_executed = 0
        crash_count = 0
        non_finite_count = 0

        cmd = [
            python_executable,
            str(runner_script),
            "_fuzz-worker",
            "--target",
            str(target_path),
            "--seed",
            str(seed),
            "--iterations",
            str(iterations),
            "--output",
            str(artifact_path),
        ]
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
            violations.append(f"target_execution_error:{type(exc).__name__}")
        runtime_s = round(time.monotonic() - started, 6)

        if exit_code is not None and exit_code != 0:
            violations.append(f"nonzero_exit_code:{exit_code}")

        artifact: ArtifactDigest | None = None
        checked_flags = 0
        if error_message is None:
            artifact, parsed, checked_flags, artifact_violations = _load_and_verify_json_artifact(
                artifact_path, resolved_output_dir
            )
            violations.extend(artifact_violations)
            if artifact is not None:
                artifacts.append(artifact)
            if parsed is not None:
                violations.extend(
                    _validate_authoritative_flags(
                        parsed,
                        required_true_flags=("all_checks_passed",),
                        require_kill_rate_one=False,
                    )
                )
                expected = iterations + len(EDGE_CASE_PAYLOADS)
                if not _matches(
                    parsed,
                    schema_version=SCHEMA_VERSION,
                    target=target_path.name,
                    seed=seed,
                    iterations=iterations,
                    edge_case_inputs=len(EDGE_CASE_PAYLOADS),
                    total_inputs=expected,
                    inputs_executed=expected,
                    crash_count=0,
                    crashes=[],
                    non_finite_leakage_count=0,
                    error=None,
                    promotes_a05=False,
                    promotes_scientific_milestone=False,
                ):
                    violations.append("inconsistent_input_accounting")
                if spec.script_relpath in CORPUS_BY_TARGET:
                    if not _matches(
                        parsed,
                        entrypoint="fuzz_one_input",
                        corpus_executed=CORPUS_BY_TARGET[spec.script_relpath],
                    ):
                        violations.append("inconsistent_worker_identity_or_corpus")
                elif parsed.get("entrypoint") not in ("fuzz_one_input", "TestOneInput"):
                    violations.append("invalid_worker_entrypoint")
                raw_entry = parsed.get("entrypoint")
                if isinstance(raw_entry, str):
                    entrypoint = raw_entry
                raw_inputs = parsed.get("inputs_executed")
                if isinstance(raw_inputs, int) and not isinstance(raw_inputs, bool):
                    inputs_executed = raw_inputs
                    total_inputs += raw_inputs
                raw_crashes = parsed.get("crash_count")
                if isinstance(raw_crashes, int) and not isinstance(raw_crashes, bool):
                    crash_count = raw_crashes
                    total_crashes += raw_crashes
                raw_nf = parsed.get("non_finite_leakage_count")
                if isinstance(raw_nf, int) and not isinstance(raw_nf, bool):
                    non_finite_count = raw_nf
                    total_non_finite += raw_nf
                if crash_count > 0:
                    violations.append(f"unhandled_fuzz_crashes:{crash_count}")
                if non_finite_count > 0:
                    violations.append(f"non_finite_json_leakage:{non_finite_count}")
                if inputs_executed <= 0:
                    violations.append("no_fuzz_inputs_executed")

        status: StageStatus
        if error_message is not None:
            status = "error"
        elif violations:
            status = "failed"
        else:
            status = "passed"

        if violations:
            stage_violations.extend(f"{spec.name}:{item}" for item in violations)

        target_receipts.append(
            FuzzTargetReceipt(
                target=spec.name,
                script=spec.script_relpath,
                entrypoint=entrypoint,
                status=status,
                exit_code=exit_code,
                runtime_s=runtime_s,
                inputs_executed=inputs_executed,
                crash_count=crash_count,
                non_finite_leakage_count=non_finite_count,
                artifact=artifact,
                checked_guard_flags=checked_flags,
                violations=violations,
                error=error_message,
            )
        )

    passed_count = sum(1 for item in target_receipts if item["status"] == "passed")
    failed_count = len(target_receipts) - passed_count
    return FuzzSummary(
        executed=True,
        passed=failed_count == 0,
        target_count=len(target_receipts),
        passed_target_count=passed_count,
        failed_target_count=failed_count,
        total_inputs_executed=total_inputs,
        total_crashes=total_crashes,
        total_non_finite_leakages=total_non_finite,
        runtime_s=round(time.monotonic() - stage_start, 6),
        targets=target_receipts,
        artifacts=artifacts,
        violations=stage_violations,
    )


def _skipped_mutation_summary() -> MutationSummary:
    return MutationSummary(
        executed=False,
        passed=True,
        step_count=0,
        passed_step_count=0,
        failed_step_count=0,
        controls_passed=None,
        total_mutants=0,
        killed_mutants=0,
        kill_rate=None,
        runtime_s=0.0,
        steps=[],
        artifacts=[],
        violations=[],
    )


def _skipped_fuzz_summary() -> FuzzSummary:
    return FuzzSummary(
        executed=False,
        passed=True,
        target_count=0,
        passed_target_count=0,
        failed_target_count=0,
        total_inputs_executed=0,
        total_crashes=0,
        total_non_finite_leakages=0,
        runtime_s=0.0,
        targets=[],
        artifacts=[],
        violations=[],
    )


def run_qualify(
    output_dir: Path,
    *,
    suite: SuiteChoice = "all",
    seed: int = DEFAULT_SEED,
    iterations: int = DEFAULT_ITERATIONS,
    repo_root: Path | None = None,
    mutation_steps: Sequence[MutationStepSpec] = DEFAULT_MUTATION_STEPS,
    fuzz_targets: Sequence[FuzzTargetSpec] | None = None,
    timeout_s: float = DEFAULT_STAGE_TIMEOUT_S,
    python_executable: str = sys.executable,
) -> tuple[int, HostedVerificationReceipt]:
    """Run selected A05 mutation and/or fuzz stages and emit a strict JSON receipt."""
    validate_bounds(seed, iterations)
    resolved_output_dir = _prepare_output_dir(output_dir)
    resolved_root = (
        repo_root.resolve() if repo_root is not None else Path(__file__).resolve().parents[1]
    )
    receipt_path = resolved_output_dir / RECEIPT_FILENAME
    if receipt_path.exists() or receipt_path.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing receipt: {receipt_path}")

    mutation_summary = (
        run_mutation_stage(
            resolved_output_dir,
            repo_root=resolved_root,
            steps=mutation_steps,
            timeout_s=timeout_s,
            python_executable=python_executable,
        )
        if suite in ("all", "mutation")
        else _skipped_mutation_summary()
    )
    fuzz_summary = (
        run_fuzz_stage(
            resolved_output_dir,
            repo_root=resolved_root,
            seed=seed,
            iterations=iterations,
            targets=fuzz_targets,
            timeout_s=timeout_s,
            python_executable=python_executable,
        )
        if suite in ("all", "fuzz")
        else _skipped_fuzz_summary()
    )

    all_violations = [*mutation_summary["violations"], *fuzz_summary["violations"]]
    strict_json_ok = not any("strict_json_error:" in item for item in all_violations)
    all_passed = mutation_summary["passed"] and fuzz_summary["passed"]
    artifact_digests = sorted(
        [*mutation_summary["artifacts"], *fuzz_summary["artifacts"]],
        key=lambda item: item["path"],
    )

    receipt = HostedVerificationReceipt(
        schema_version=SCHEMA_VERSION,
        work_package_id=WORK_PACKAGE_ID,
        milestone=MILESTONE_ID,
        mode="qualify",
        suite=suite,
        seed=seed,
        iterations=iterations,
        all_stages_passed=all_passed,
        strict_json_verified=strict_json_ok,
        promotes_a05=False,
        promotes_scientific_milestone=False,
        mutation_summary=mutation_summary,
        fuzz_summary=fuzz_summary,
        artifact_digests=artifact_digests,
    )
    receipt_path.write_text(dumps_strict_json(receipt), encoding="utf-8")
    return (0 if all_passed else 1), receipt


def build_parser() -> argparse.ArgumentParser:
    """Build CLI parser for A05 hosted fuzz and mutation verification."""
    parser = argparse.ArgumentParser(
        description=(
            "Hosted deterministic parser-fuzzing and statistical-mutation "
            "verification runner for A05.advanced_verification."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    qualify_p = subparsers.add_parser(
        "qualify",
        help="Run A05 statistical mutation audit and/or bounded deterministic parser fuzzing.",
    )
    qualify_p.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory for stage artifacts and verification receipt.",
    )
    qualify_p.add_argument(
        "--suite",
        choices=("all", "mutation", "fuzz"),
        default="all",
        help="Verification suite to execute (default: all).",
    )
    qualify_p.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"Deterministic PRNG seed >= 0 (default: {DEFAULT_SEED}).",
    )
    qualify_p.add_argument(
        "--iterations",
        type=int,
        default=DEFAULT_ITERATIONS,
        help=(
            f"Bounded PRNG fuzz iterations per target in "
            f"[{MIN_ITERATIONS}, {MAX_ITERATIONS}] (default: {DEFAULT_ITERATIONS})."
        ),
    )

    worker_p = subparsers.add_parser(
        "_fuzz-worker",
        help="Internal isolated subprocess worker for a single parser fuzz target.",
    )
    worker_p.add_argument("--target", type=Path, required=True)
    worker_p.add_argument("--seed", type=int, required=True)
    worker_p.add_argument("--iterations", type=int, required=True)
    worker_p.add_argument("--output", type=Path, required=True)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning 0 on verified pass and non-zero otherwise."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    command = cast(str, args.command)
    try:
        if command == "qualify":
            exit_code, receipt = run_qualify(
                output_dir=cast(Path, args.output_dir),
                suite=cast(SuiteChoice, args.suite),
                seed=int(args.seed),
                iterations=int(args.iterations),
            )
            print(dumps_strict_json(receipt), end="")
            return exit_code

        exit_code, report = run_fuzz_worker(
            target_path=cast(Path, args.target),
            seed=int(args.seed),
            iterations=int(args.iterations),
            output_path=cast(Path, args.output),
        )
        print(dumps_strict_json(report), end="")
        return exit_code
    except (ValueError, FileExistsError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
