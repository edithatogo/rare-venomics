#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Hardened google-colab-cli heavy-compute dispatch contract for rare-venomics.

Enforces allowlisted public/synthetic workloads, account-entitled Colab runtime
profiles (matching account discovery run 48650524191), strict compute-unit and
timeout ceilings, data-rights/privacy manifest gates, deterministic remote
module bundling, and explicit fail-closed controls. Emits strict RFC 8259 JSON
plans with SHA-256 digests and performs no autonomous allocation or scientific
milestone promotion.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import re
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, NoReturn, cast

SCHEMA_VERSION: Final[int] = 1
RECORD_TYPE_PLAN: Final[str] = "colab_compute_dispatch_plan"
RECORD_TYPE_CONTROLS: Final[str] = "colab_compute_dispatch_controls"

COLAB_CLI_PACKAGE: Final[str] = "google-colab-cli"
COLAB_CLI_VERSION: Final[str] = "0.8.1"
COLAB_CLI_SPEC: Final[str] = f"{COLAB_CLI_PACKAGE}=={COLAB_CLI_VERSION}"
COLAB_CLI_AUTH_MODE: Final[str] = "adc"
DISCOVERY_RUN_ID: Final[int] = 48650524191
DEFAULT_LAUNCHER_FILENAME: Final[str] = "colab-launcher.py"

MAX_CU_LIMIT: Final[float] = 5.0
MIN_TIMEOUT_SECONDS: Final[int] = 60
MAX_TIMEOUT_SECONDS: Final[int] = 1800
CLEANUP_TIMEOUT_SECONDS: Final[int] = 120
REQUIRED_PARALLEL_RUNTIMES: Final[int] = 1

EXECUTION_PROFILES_REL_PATH: Final[str] = "research/experiments/execution-profiles.json"

INELIGIBLE_PROFILE_ALIASES: Final[frozenset[str]] = frozenset(
    {
        "cuda-h100",
        "h100",
        "gpu-h100",
    }
)

RESTRICTED_MARKERS: Final[tuple[str, ...]] = (
    "restricted",
    "clinical_narrative",
    "patient_text",
    "dbgap",
    "controlled_access",
    "private_export",
    "personal_genotype",
)

_NORMALIZE_SEP_RE: Final[re.Pattern[str]] = re.compile(r"[\s\-]+")
_SESSION_NAME_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True)
class WorkloadSpec:
    """Allowlisted public/synthetic compute workload definition."""

    workload_id: str
    description: str
    script_path: str
    bundled_module_paths: tuple[str, ...]
    command_argv: tuple[str, ...]
    data_scope: str
    public_only: bool = True
    allows_clinical_narratives: bool = False


@dataclass(frozen=True)
class ProfileSpec:
    """Allowlisted Colab runtime profile matched to discovery run 48650524191."""

    profile_id: str
    execution_profile_id: str
    cli_flags: tuple[str, ...]
    variant: str
    accelerator: str
    shape: str
    eligible: bool = True


ALLOWED_WORKLOADS: Final[dict[str, WorkloadSpec]] = {
    "t02-regional-resampling": WorkloadSpec(
        workload_id="t02-regional-resampling",
        description="Synthetic calibration and regional resampling harness (T02).",
        script_path="scripts/t02_dmr_pathway_harness.py",
        bundled_module_paths=("scripts/t02_dmr_pathway_harness.py",),
        command_argv=(
            "python3",
            "scripts/t02_dmr_pathway_harness.py",
            "--output",
            "artifacts/colab/t02-regional-resampling",
        ),
        data_scope="public_synthetic_only",
    ),
    "t03-t04-hierarchical-calibration": WorkloadSpec(
        workload_id="t03-t04-hierarchical-calibration",
        description="Cross-disease and hierarchical calibration harness (T03/T04).",
        script_path="scripts/t04_hierarchical_calibration.py",
        bundled_module_paths=(
            "scripts/t02_dmr_pathway_harness.py",
            "scripts/t04_hierarchical_calibration.py",
        ),
        command_argv=(
            "python3",
            "scripts/t04_hierarchical_calibration.py",
            "--out-dir",
            "artifacts/colab/t03-t04-hierarchical-calibration",
        ),
        data_scope="public_synthetic_only",
    ),
    "t05-cross-modal-baselines": WorkloadSpec(
        workload_id="t05-cross-modal-baselines",
        description="Cross-modal paired baseline harness (T05).",
        script_path="scripts/t05_cross_modal_baselines.py",
        bundled_module_paths=("scripts/t05_cross_modal_baselines.py",),
        command_argv=(
            "python3",
            "scripts/t05_cross_modal_baselines.py",
            "--out-dir",
            "artifacts/colab/t05-cross-modal-baselines",
        ),
        data_scope="public_synthetic_only",
    ),
    "t06-pgx-replay-qc": WorkloadSpec(
        workload_id="t06-pgx-replay-qc",
        description="PGx aggregate replay QC harness (T06).",
        script_path="scripts/t06_pgx_replay_qc.py",
        bundled_module_paths=("scripts/t06_pgx_replay_qc.py",),
        command_argv=(
            "python3",
            "scripts/t06_pgx_replay_qc.py",
            "verify-controls",
            "--work-dir",
            "artifacts/colab/t06-pgx-replay-qc",
        ),
        data_scope="public_aggregate_synthetic_only",
    ),
    "v01-model-smoke": WorkloadSpec(
        workload_id="v01-model-smoke",
        description="Benign public model-contract dry smoke test, no clinical narratives (V01).",
        script_path="scripts/v01_source_metadata_audit.py",
        bundled_module_paths=("scripts/v01_source_metadata_audit.py",),
        command_argv=(
            "python3",
            "scripts/v01_source_metadata_audit.py",
            "verify-controls",
            "--check",
        ),
        data_scope="public_synthetic_smoke_only",
    ),
}

ALLOWED_PROFILES: Final[dict[str, ProfileSpec]] = {
    "cpu-highmem": ProfileSpec(
        profile_id="cpu-highmem",
        execution_profile_id="cpu-highmem",
        cli_flags=("--high-mem",),
        variant="VARIANT_CPU",
        accelerator="NONE",
        shape="SHAPE_HIGHMEM",
    ),
    "cuda-t4": ProfileSpec(
        profile_id="cuda-t4",
        execution_profile_id="cuda",
        cli_flags=("--gpu", "T4"),
        variant="VARIANT_GPU",
        accelerator="T4",
        shape="SHAPE_STANDARD",
    ),
    "cuda-l4": ProfileSpec(
        profile_id="cuda-l4",
        execution_profile_id="cuda",
        cli_flags=("--gpu", "L4"),
        variant="VARIANT_GPU",
        accelerator="L4",
        shape="SHAPE_STANDARD",
    ),
    "cuda-a100": ProfileSpec(
        profile_id="cuda-a100",
        execution_profile_id="cuda",
        cli_flags=("--gpu", "A100"),
        variant="VARIANT_GPU",
        accelerator="A100",
        shape="SHAPE_STANDARD",
    ),
    "tpu-v5e1": ProfileSpec(
        profile_id="tpu-v5e1",
        execution_profile_id="tpu",
        cli_flags=("--tpu", "v5e1"),
        variant="VARIANT_TPU",
        accelerator="V5E1",
        shape="SHAPE_STANDARD",
    ),
}


def _reject_json_constant(value: str) -> NoReturn:
    """Reject NaN, Infinity, and -Infinity during strict RFC 8259 JSON parsing."""
    raise ValueError(f"Non-RFC-8259 JSON constant rejected: {value!r}")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate object keys during strict JSON parsing."""
    result: dict[str, Any] = {}
    for key, val in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON object key rejected: {key!r}")
        result[key] = val
    return result


def loads_strict_json(raw_text: str) -> Any:
    """Parse strict RFC 8259 JSON, rejecting non-finite numbers and duplicate keys."""
    return json.loads(
        raw_text,
        parse_constant=_reject_json_constant,
        object_pairs_hook=_reject_duplicate_keys,
    )


def dumps_strict_json(payload: Any, *, indent: int | None = 2) -> str:
    """Serialize payload as strict RFC 8259 JSON with allow_nan=False."""
    if indent is None:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return json.dumps(payload, indent=indent, sort_keys=True, allow_nan=False)


def compute_payload_sha256(payload: Mapping[str, Any]) -> str:
    """Compute SHA-256 hex digest of canonical plan payload excluding plan_sha256."""
    body = {k: v for k, v in payload.items() if k != "plan_sha256"}
    canonical = dumps_strict_json(body, indent=None).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _as_nonempty_str(value: object, label: str) -> str:
    """Validate that a runtime argument is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return value


def _as_finite_float(value: object, label: str) -> float:
    """Validate that a runtime argument is a non-boolean finite real number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{label} must be finite, got {value!r}")
    return result


def _as_strict_int(value: object, label: str) -> int:
    """Validate that a runtime argument is a non-boolean integer."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer")
    return value


def _as_strict_bool(value: object, label: str) -> bool:
    """Validate that a runtime argument is strictly a boolean."""
    if type(value) is not bool:
        raise ValueError(f"{label} must be a boolean")
    return value


def _normalize_marker_text(text: str) -> str:
    """Lowercase and normalize whitespace/hyphens to underscores for marker scans."""
    return _NORMALIZE_SEP_RE.sub("_", text.lower())


def _collect_strings(value: Any, path: str, collected: list[tuple[str, str]]) -> None:
    """Recursively collect (field_path, text) pairs from JSON keys and string values."""
    if isinstance(value, str):
        collected.append((path, value))
    elif isinstance(value, dict):
        mapping = cast(dict[object, object], value)
        for key, item in mapping.items():
            key_str = str(key)
            child_path = f"{path}.{key_str}" if path else key_str
            collected.append((f"{child_path}[key]", key_str))
            _collect_strings(item, child_path, collected)
    elif isinstance(value, list):
        seq = cast(list[object], value)
        for idx, item in enumerate(seq):
            _collect_strings(item, f"{path}[{idx}]", collected)


def _read_regular_utf8(path: Path, label: str) -> tuple[bytes, str]:
    """Read a regular non-symlink UTF-8 file, failing closed on invalid targets."""
    if path.is_symlink():
        raise ValueError(f"{label} must not be a symlink: {path}")
    if not path.is_file():
        raise ValueError(f"{label} does not exist or is not a regular file: {path}")
    raw_bytes = path.read_bytes()
    return raw_bytes, raw_bytes.decode("utf-8")


def validate_session_name(
    session_name: str | None,
    *,
    workload_id: str,
    profile_id: str,
) -> str:
    """Validate or construct an owned Colab session identifier."""
    candidate = f"rv-colab-{workload_id}-{profile_id}" if session_name is None else session_name
    cleaned = _as_nonempty_str(candidate, "Session name")
    if not _SESSION_NAME_RE.fullmatch(cleaned):
        raise ValueError(
            "Session name must match ^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$ "
            f"(no whitespace or leading '-'), got {cleaned!r}"
        )
    return cleaned


def validate_launcher_path(launcher_path: Path | str | None) -> str:
    """Validate that the Colab run target is a local Python (.py) file path."""
    if launcher_path is None:
        return DEFAULT_LAUNCHER_FILENAME
    raw_str = str(launcher_path) if isinstance(launcher_path, Path) else launcher_path
    cleaned = _as_nonempty_str(raw_str, "Launcher path")
    if cleaned.startswith("-") or not cleaned.endswith(".py"):
        raise ValueError(
            f"Launcher path must be a .py script path not starting with '-', got {cleaned!r}"
        )
    return cleaned


def validate_input_eligibility(manifest_path: Path | None) -> dict[str, Any]:
    """Validate optional input manifest against public-only and privacy gates."""
    if manifest_path is None:
        return {
            "manifest_provided": False,
            "manifest_name": None,
            "manifest_sha256": None,
            "public_eligible": True,
            "checked_string_count": 0,
            "restricted_markers_found": 0,
            "scope": "built_in_public_synthetic_only",
        }

    raw_bytes, raw_text = _read_regular_utf8(manifest_path, "Input manifest")
    manifest_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    parsed = loads_strict_json(raw_text)
    if not isinstance(parsed, dict):
        raise ValueError("Input manifest must be a JSON object")

    manifest = cast(dict[str, Any], parsed)
    if manifest.get("public_eligible") is not True:
        raise ValueError("Input manifest rejected: 'public_eligible' must be strictly boolean true")

    collected: list[tuple[str, str]] = []
    _collect_strings(manifest, "", collected)
    for field_path, text in collected:
        normalized = _normalize_marker_text(text)
        for marker in RESTRICTED_MARKERS:
            if marker in normalized:
                raise ValueError(
                    f"Input manifest rejected: restricted marker {marker!r} "
                    f"detected at {field_path}"
                )

    return {
        "manifest_provided": True,
        "manifest_name": manifest_path.name,
        "manifest_sha256": manifest_sha256,
        "public_eligible": True,
        "checked_string_count": len(collected),
        "restricted_markers_found": 0,
        "scope": "validated_public_manifest",
    }


def validate_workload(workload_id: str) -> WorkloadSpec:
    """Validate workload identifier against the finite public/synthetic allowlist."""
    cleaned = _as_nonempty_str(workload_id, "Workload identifier")
    if cleaned not in ALLOWED_WORKLOADS:
        raise ValueError(
            f"Unknown or unapproved workload {cleaned!r}; "
            f"allowed: {', '.join(sorted(ALLOWED_WORKLOADS))}"
        )
    return ALLOWED_WORKLOADS[cleaned]


def validate_profile(
    profile_id: str,
    *,
    extra_cli_flags: Sequence[str] = (),
) -> ProfileSpec:
    """Validate Colab runtime profile and optional CLI flags fail-closed."""
    cleaned = _as_nonempty_str(profile_id, "Profile identifier")

    lowered = cleaned.strip().lower()
    if lowered in INELIGIBLE_PROFILE_ALIASES:
        raise ValueError(
            f"Profile {cleaned!r} is ineligible per Colab account discovery run {DISCOVERY_RUN_ID}"
        )
    if cleaned not in ALLOWED_PROFILES:
        raise ValueError(
            f"Unknown or unapproved Colab profile {cleaned!r}; "
            f"allowed: {', '.join(sorted(ALLOWED_PROFILES))}"
        )

    spec = ALLOWED_PROFILES[cleaned]
    for flag in extra_cli_flags:
        if flag == "--high-mem":
            if spec.variant == "VARIANT_TPU":
                raise ValueError(
                    f"Flag '--high-mem' cannot be combined with TPU profile {cleaned!r}"
                )
            if spec.shape != "SHAPE_HIGHMEM":
                raise ValueError(
                    f"Flag '--high-mem' is not permitted for standard-shape profile {cleaned!r}"
                )
        else:
            raise ValueError(f"Unsupported extra Colab CLI flag: {flag!r}")
    return spec


def collect_bundled_modules(
    repo_root: Path,
    workload_spec: WorkloadSpec,
) -> list[tuple[str, bytes, str]]:
    """Read and SHA-256 hash every required local Python module for a workload."""
    bundled: list[tuple[str, bytes, str]] = []
    for rel_path in workload_spec.bundled_module_paths:
        raw_bytes, _ = _read_regular_utf8(repo_root / rel_path, f"Workload module {rel_path}")
        digest = hashlib.sha256(raw_bytes).hexdigest()
        bundled.append((rel_path, raw_bytes, digest))
    return bundled


def render_bootstrap_launcher(
    *,
    workload_spec: WorkloadSpec,
    profile_spec: ProfileSpec,
    session_name: str,
    bundled_sources: Sequence[tuple[str, bytes, str]],
) -> str:
    """Render a deterministic, SHA-256-verified self-contained Colab bootstrap script."""
    if not bundled_sources:
        raise ValueError("Bundled module list must not be empty")
    bundled_rel_paths = {rel for rel, _, _ in bundled_sources}
    if workload_spec.script_path not in bundled_rel_paths:
        raise ValueError(
            f"Target workload script {workload_spec.script_path!r} missing from bundled modules"
        )

    bundle_entries = [
        {
            "path": rel_path,
            "sha256": digest,
            "source_b64": base64.b64encode(raw_bytes).decode("ascii"),
        }
        for rel_path, raw_bytes, digest in bundled_sources
    ]
    target_args = list(workload_spec.command_argv[2:])

    return (
        "#!/usr/bin/env python3\n"
        "# SPDX-License-Identifier: Apache-2.0\n"
        '"""Self-contained SHA-256-verified Colab remote bootstrap launcher.\n'
        "\n"
        f"Workload: {workload_spec.workload_id}\n"
        f"Profile: {profile_spec.profile_id}\n"
        f"Session: {session_name}\n"
        '"""\n'
        "\n"
        "from __future__ import annotations\n"
        "\n"
        "import base64\n"
        "import hashlib\n"
        "import json\n"
        "import os\n"
        "import subprocess\n"
        "import sys\n"
        "import tempfile\n"
        "from pathlib import Path\n"
        "\n"
        f"WORKLOAD_ID = {json.dumps(workload_spec.workload_id)}\n"
        f"PROFILE_ID = {json.dumps(profile_spec.profile_id)}\n"
        f"SESSION_NAME = {json.dumps(session_name)}\n"
        f"TARGET_SCRIPT = {json.dumps(workload_spec.script_path)}\n"
        f"TARGET_ARGS = {dumps_strict_json(target_args, indent=None)}\n"
        f"BUNDLED_MODULES = {dumps_strict_json(bundle_entries, indent=2)}\n"
        "\n"
        "\n"
        "def unpack_and_verify(dest_root: Path) -> list[dict[str, str]]:\n"
        '    """Unpack bundled sources into dest_root and verify every SHA-256."""\n'
        "    resolved_root = dest_root.resolve()\n"
        "    verified: list[dict[str, str]] = []\n"
        "    for entry in BUNDLED_MODULES:\n"
        '        rel_path = Path(entry["path"])\n'
        '        if rel_path.is_absolute() or ".." in rel_path.parts:\n'
        '            raise RuntimeError(f"Unsafe bundled path rejected: {rel_path}")\n'
        "        target_path = (resolved_root / rel_path).resolve()\n"
        "        if not target_path.is_relative_to(resolved_root):\n"
        '            raise RuntimeError(f"Path escape rejected: {rel_path}")\n'
        '        raw_bytes = base64.b64decode(entry["source_b64"].encode("ascii"), validate=True)\n'
        "        target_path.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target_path.write_bytes(raw_bytes)\n"
        "        actual_sha256 = hashlib.sha256(target_path.read_bytes()).hexdigest()\n"
        '        mod_path = entry["path"]\n'
        '        expected_sha256 = entry["sha256"]\n'
        "        if actual_sha256 != expected_sha256:\n"
        "            raise RuntimeError(\n"
        '                f"SHA-256 mismatch for {mod_path}: "\n'
        '                f"expected {expected_sha256}, got {actual_sha256}"\n'
        "            )\n"
        '        verified.append({"path": mod_path, "sha256": actual_sha256})\n'
        "    return verified\n"
        "\n"
        "\n"
        "def main(argv: list[str] | None = None) -> int:\n"
        '    """Verify bundled modules and run the allowlisted script in an isolated directory."""\n'
        "    args = list(sys.argv[1:] if argv is None else argv)\n"
        '    with tempfile.TemporaryDirectory(prefix="rv-colab-bundle-") as tmp_dir:\n'
        "        tmp_root = Path(tmp_dir)\n"
        "        verified = unpack_and_verify(tmp_root)\n"
        '        if "--check-bundle" in args:\n'
        "            summary = {\n"
        '                "status": "bundle_verified",\n'
        '                "workload_id": WORKLOAD_ID,\n'
        '                "profile_id": PROFILE_ID,\n'
        '                "session_name": SESSION_NAME,\n'
        '                "target_script": TARGET_SCRIPT,\n'
        '                "verified_modules": verified,\n'
        "            }\n"
        "            print(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False))\n"
        "            return 0\n"
        "        child_env = dict(os.environ)\n"
        '        prepend_paths = [str(tmp_root / "scripts"), str(tmp_root)]\n'
        '        existing_pythonpath = child_env.get("PYTHONPATH", "")\n'
        "        if existing_pythonpath:\n"
        "            prepend_paths.append(existing_pythonpath)\n"
        '        child_env["PYTHONPATH"] = os.pathsep.join(prepend_paths)\n'
        "        completed = subprocess.run(\n"
        "            [sys.executable, str(tmp_root / TARGET_SCRIPT), *TARGET_ARGS],\n"
        "            cwd=str(tmp_root),\n"
        "            env=child_env,\n"
        "            check=False,\n"
        "        )\n"
        "        return int(completed.returncode)\n"
        "\n"
        "\n"
        'if __name__ == "__main__":\n'
        "    raise SystemExit(main())\n"
    )


def write_bootstrap_launcher(launcher_source: str, out_path: Path) -> Path:
    """Write a generated bootstrap launcher .py file without following symlinks."""
    validate_launcher_path(out_path)
    if out_path.is_symlink():
        raise ValueError(f"Launcher output path must not be a symlink: {out_path}")
    if out_path.is_dir():
        raise ValueError(f"Launcher output path must not be an existing directory: {out_path}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(launcher_source, encoding="utf-8")
    return out_path


def verify_execution_profiles_file(
    repo_root: Path,
    profile_spec: ProfileSpec,
    workload_spec: WorkloadSpec,
) -> tuple[dict[str, Any], list[tuple[str, bytes, str]]]:
    """Verify execution-profiles.json readability, policy flags, and bundled modules."""
    if not repo_root.is_dir():
        raise ValueError(f"Repository root does not exist or is not a directory: {repo_root}")

    profiles_path = repo_root / EXECUTION_PROFILES_REL_PATH
    raw_bytes, raw_text = _read_regular_utf8(profiles_path, "Execution profiles file")
    profiles_sha256 = hashlib.sha256(raw_bytes).hexdigest()

    parsed = loads_strict_json(raw_text)
    if not isinstance(parsed, dict):
        raise ValueError("execution-profiles.json must be a JSON object")
    doc = cast(dict[str, Any], parsed)
    if doc.get("automatic_fallback") is not False:
        raise ValueError("execution-profiles.json must enforce automatic_fallback=false")
    if doc.get("automatic_retry") is not False:
        raise ValueError("execution-profiles.json must enforce automatic_retry=false")

    raw_profiles = doc.get("profiles")
    if not isinstance(raw_profiles, list):
        raise ValueError("execution-profiles.json must contain a 'profiles' list")
    profile_ids: set[str] = set()
    for entry in cast(list[object], raw_profiles):
        if isinstance(entry, dict):
            entry_id = cast(dict[str, object], entry).get("id")
            if isinstance(entry_id, str):
                profile_ids.add(entry_id)
    if profile_spec.execution_profile_id not in profile_ids:
        raise ValueError(
            f"Mapped execution profile {profile_spec.execution_profile_id!r} "
            f"not found in {EXECUTION_PROFILES_REL_PATH}"
        )

    bundled_sources = collect_bundled_modules(repo_root, workload_spec)

    repo_context = {
        "repo_root_verified": True,
        "execution_profiles_path": EXECUTION_PROFILES_REL_PATH,
        "execution_profiles_verified": True,
        "execution_profiles_sha256": profiles_sha256,
        "workload_script_verified": True,
        "bundled_modules_verified": True,
    }
    return repo_context, bundled_sources


def build_dispatch_plan(
    *,
    workload: str,
    profile: str,
    max_cu_estimate: float = 5.0,
    timeout_seconds: int = 900,
    parallel_runtimes: int = 1,
    allow_fallback: bool = False,
    allow_retry: bool = False,
    extra_cli_flags: Sequence[str] = (),
    input_manifest: Path | None = None,
    repo_root: Path | None = None,
    session_name: str | None = None,
    launcher_path: Path | str | None = None,
    emit_launcher: Path | None = None,
) -> dict[str, Any]:
    """Validate all dispatch constraints and build a strict RFC 8259 dispatch plan."""
    workload_spec = validate_workload(workload)
    profile_spec = validate_profile(profile, extra_cli_flags=extra_cli_flags)
    resolved_session = validate_session_name(
        session_name,
        workload_id=workload_spec.workload_id,
        profile_id=profile_spec.profile_id,
    )

    if emit_launcher is not None and repo_root is None:
        raise ValueError("emit_launcher requires repo_root to bundle verified workload modules")
    resolved_launcher_str = validate_launcher_path(
        emit_launcher if emit_launcher is not None else launcher_path
    )

    cu_value = _as_finite_float(max_cu_estimate, "max_cu_estimate")
    if cu_value <= 0.0 or cu_value > MAX_CU_LIMIT:
        raise ValueError(
            f"max_cu_estimate must be finite and within (0, {MAX_CU_LIMIT}], got {max_cu_estimate!r}"
        )

    timeout_val = _as_strict_int(timeout_seconds, "timeout_seconds")
    if timeout_val < MIN_TIMEOUT_SECONDS or timeout_val > MAX_TIMEOUT_SECONDS:
        raise ValueError(
            f"timeout_seconds must be within [{MIN_TIMEOUT_SECONDS}, {MAX_TIMEOUT_SECONDS}], "
            f"got {timeout_seconds!r}"
        )

    parallel_val = _as_strict_int(parallel_runtimes, "parallel_runtimes")
    if parallel_val != REQUIRED_PARALLEL_RUNTIMES:
        raise ValueError(
            f"parallel_runtimes must be strictly {REQUIRED_PARALLEL_RUNTIMES}, "
            f"got {parallel_runtimes!r}"
        )

    if _as_strict_bool(allow_fallback, "allow_fallback"):
        raise ValueError("allow_fallback=True is forbidden; automatic fallback is disabled")
    if _as_strict_bool(allow_retry, "allow_retry"):
        raise ValueError("allow_retry=True is forbidden; automatic retry is disabled")

    input_eligibility = validate_input_eligibility(input_manifest)

    bundled_modules: list[dict[str, str]] = []
    launcher_sha256: str | None = None
    if repo_root is not None:
        repo_context, bundled_sources = verify_execution_profiles_file(
            repo_root,
            profile_spec,
            workload_spec,
        )
        launcher_source = render_bootstrap_launcher(
            workload_spec=workload_spec,
            profile_spec=profile_spec,
            session_name=resolved_session,
            bundled_sources=bundled_sources,
        )
        launcher_sha256 = hashlib.sha256(launcher_source.encode("utf-8")).hexdigest()
        bundled_modules = [
            {"path": rel_path, "sha256": digest} for rel_path, _, digest in bundled_sources
        ]
        if emit_launcher is not None:
            write_bootstrap_launcher(launcher_source, emit_launcher)
    else:
        repo_context = {
            "repo_root_verified": False,
            "execution_profiles_path": EXECUTION_PROFILES_REL_PATH,
            "execution_profiles_verified": False,
            "execution_profiles_sha256": None,
            "workload_script_verified": False,
            "bundled_modules_verified": False,
        }

    invocation_argv = [
        "colab",
        "--auth",
        COLAB_CLI_AUTH_MODE,
        "run",
        "--session",
        resolved_session,
        *profile_spec.cli_flags,
        "--timeout",
        str(timeout_val),
        resolved_launcher_str,
    ]
    cleanup_argv = [
        "colab",
        "--auth",
        COLAB_CLI_AUTH_MODE,
        "stop",
        "--session",
        resolved_session,
    ]

    plan: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "record_type": RECORD_TYPE_PLAN,
        "cli_package": COLAB_CLI_SPEC,
        "cli_version": COLAB_CLI_VERSION,
        "cli_auth_mode": COLAB_CLI_AUTH_MODE,
        "discovery_run_id": DISCOVERY_RUN_ID,
        "session_name": resolved_session,
        "launcher_path": resolved_launcher_str,
        "launcher_sha256": launcher_sha256,
        "bundled_modules": bundled_modules,
        "workload": {
            "id": workload_spec.workload_id,
            "description": workload_spec.description,
            "script_path": workload_spec.script_path,
            "bundled_module_paths": list(workload_spec.bundled_module_paths),
            "data_scope": workload_spec.data_scope,
            "public_only": workload_spec.public_only,
            "allows_clinical_narratives": workload_spec.allows_clinical_narratives,
            "command_argv": list(workload_spec.command_argv),
        },
        "profile": {
            "id": profile_spec.profile_id,
            "execution_profile_id": profile_spec.execution_profile_id,
            "cli_flags": list(profile_spec.cli_flags),
            "variant": profile_spec.variant,
            "accelerator": profile_spec.accelerator,
            "shape": profile_spec.shape,
            "eligible": profile_spec.eligible,
        },
        "limits": {
            "max_cu_estimate": cu_value,
            "timeout_seconds": timeout_val,
            "cleanup_timeout_seconds": CLEANUP_TIMEOUT_SECONDS,
            "parallel_runtimes": REQUIRED_PARALLEL_RUNTIMES,
            "provider_enforced_cu_cap": False,
        },
        "invocation_argv": invocation_argv,
        "cleanup_argv": cleanup_argv,
        "provider_enforced_cu_cap": False,
        "parallel_runtimes": REQUIRED_PARALLEL_RUNTIMES,
        "automatic_fallback": False,
        "automatic_retry": False,
        "promotes_scientific_milestone": False,
        "input_eligibility": input_eligibility,
        "repo_context": repo_context,
    }
    plan["plan_sha256"] = compute_payload_sha256(plan)
    return plan


def write_dispatch_plan(plan: Mapping[str, Any], out_path: Path) -> Path:
    """Write a strict RFC 8259 dispatch plan JSON file without following symlinks."""
    if out_path.is_symlink():
        raise ValueError(f"Output path must not be a symlink: {out_path}")
    if out_path.is_dir():
        raise ValueError(f"Output path must not be an existing directory: {out_path}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(dumps_strict_json(plan, indent=2) + "\n", encoding="utf-8")
    return out_path


def run_verify_controls(*, repo_root: Path | None = None) -> dict[str, Any]:
    """Execute built-in positive and negative controls for the dispatch contract."""
    controls: list[dict[str, Any]] = []

    def _record_positive(name: str, plan: Mapping[str, Any]) -> None:
        digest_ok = plan["plan_sha256"] == compute_payload_sha256(plan)
        inv = cast(list[str], plan["invocation_argv"])
        cln = cast(list[str], plan["cleanup_argv"])
        session = cast(str, plan["session_name"])
        cli_ok = (
            inv[:6] == ["colab", "--auth", "adc", "run", "--session", session]
            and inv[-1].endswith(".py")
            and "python3" not in inv
            and cln == ["colab", "--auth", "adc", "stop", "--session", session]
        )
        bundle_ok = True
        if repo_root is not None:
            bundle_ok = (
                isinstance(plan["launcher_sha256"], str)
                and len(cast(list[object], plan["bundled_modules"])) >= 1
            )
        controls.append(
            {
                "name": name,
                "kind": "positive",
                "passed": digest_ok
                and cli_ok
                and bundle_ok
                and plan["provider_enforced_cu_cap"] is False
                and plan["parallel_runtimes"] == 1
                and plan["automatic_fallback"] is False
                and plan["automatic_retry"] is False
                and plan["promotes_scientific_milestone"] is False,
                "plan_sha256": plan["plan_sha256"],
            }
        )

    def _record_negative(name: str, kwargs: dict[str, Any], expected_substring: str) -> None:
        try:
            build_dispatch_plan(**kwargs)
        except ValueError as exc:
            matched = expected_substring.lower() in str(exc).lower()
            controls.append(
                {
                    "name": name,
                    "kind": "negative",
                    "passed": matched,
                    "error": str(exc),
                }
            )
            return
        controls.append(
            {
                "name": name,
                "kind": "negative",
                "passed": False,
                "error": "unexpectedly_succeeded",
            }
        )

    with tempfile.TemporaryDirectory(prefix="colab-dispatch-controls-") as tmp_dir:
        tmp_path = Path(tmp_dir)
        valid_manifest = tmp_path / "public-manifest.json"
        valid_manifest.write_text(
            dumps_strict_json(
                {
                    "public_eligible": True,
                    "dataset": "synthetic-regional-calibration",
                    "tags": ["public", "synthetic"],
                }
            )
            + "\n",
            encoding="utf-8",
        )
        restricted_manifest = tmp_path / "restricted-clinical.json"
        restricted_manifest.write_text(
            dumps_strict_json(
                {
                    "public_eligible": True,
                    "dataset": "cohort-export",
                    "notes": "Contains clinical_narrative records",
                }
            )
            + "\n",
            encoding="utf-8",
        )

        _record_positive(
            "positive_cpu_highmem",
            build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                max_cu_estimate=2.5,
                timeout_seconds=900,
                input_manifest=valid_manifest,
                repo_root=repo_root,
            ),
        )
        _record_positive(
            "positive_tpu_v5e1",
            build_dispatch_plan(
                workload="t05-cross-modal-baselines",
                profile="tpu-v5e1",
                max_cu_estimate=5.0,
                timeout_seconds=1200,
                repo_root=repo_root,
            ),
        )

        _record_negative(
            "negative_ineligible_h100",
            {"workload": "t02-regional-resampling", "profile": "cuda-h100"},
            "ineligible",
        )
        _record_negative(
            "negative_tpu_with_high_mem",
            {
                "workload": "t05-cross-modal-baselines",
                "profile": "tpu-v5e1",
                "extra_cli_flags": ("--high-mem",),
            },
            "tpu",
        )
        _record_negative(
            "negative_restricted_clinical_manifest",
            {
                "workload": "v01-model-smoke",
                "profile": "cpu-highmem",
                "input_manifest": restricted_manifest,
            },
            "clinical_narrative",
        )
        _record_negative(
            "negative_max_cu_exceeds_limit",
            {
                "workload": "t02-regional-resampling",
                "profile": "cpu-highmem",
                "max_cu_estimate": 5.5,
            },
            "max_cu_estimate",
        )
        _record_negative(
            "negative_timeout_exceeds_limit",
            {
                "workload": "t02-regional-resampling",
                "profile": "cpu-highmem",
                "timeout_seconds": 1801,
            },
            "timeout_seconds",
        )
        _record_negative(
            "negative_unknown_workload",
            {
                "workload": "unknown-unapproved-job",
                "profile": "cpu-highmem",
            },
            "unknown or unapproved workload",
        )
        _record_negative(
            "negative_invalid_session_name",
            {
                "workload": "t02-regional-resampling",
                "profile": "cpu-highmem",
                "session_name": "--flag-injection",
            },
            "session name",
        )

    passed_count = sum(1 for item in controls if item["passed"])
    return {
        "schema_version": SCHEMA_VERSION,
        "record_type": RECORD_TYPE_CONTROLS,
        "cli_package": COLAB_CLI_SPEC,
        "discovery_run_id": DISCOVERY_RUN_ID,
        "all_passed": passed_count == len(controls),
        "passed_count": passed_count,
        "total_count": len(controls),
        "promotes_scientific_milestone": False,
        "controls": controls,
    }


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser for colab_compute_dispatch."""
    parser = argparse.ArgumentParser(
        prog="colab_compute_dispatch.py",
        description=(
            "Hardened google-colab-cli heavy-compute dispatch planner and "
            "built-in control verifier."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan_parser = subparsers.add_parser(
        "plan",
        help="Validate constraints and emit a strict RFC 8259 JSON dispatch plan.",
    )
    plan_parser.add_argument("--workload", required=True, help="Allowlisted public workload ID.")
    plan_parser.add_argument("--profile", required=True, help="Allowlisted Colab runtime profile.")
    plan_parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Destination path for strict JSON dispatch plan.",
    )
    plan_parser.add_argument(
        "--max-cu",
        type=float,
        default=MAX_CU_LIMIT,
        help="Maximum compute-unit estimate in (0, 5.0].",
    )
    plan_parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=900,
        help="Bounded execution timeout in [60, 1800] seconds.",
    )
    plan_parser.add_argument(
        "--parallel-runtimes",
        type=int,
        default=REQUIRED_PARALLEL_RUNTIMES,
        help="Must remain 1; any other value fails closed.",
    )
    plan_parser.add_argument(
        "--allow-fallback",
        action="store_true",
        help="Explicitly rejected; automatic fallback is forbidden.",
    )
    plan_parser.add_argument(
        "--allow-retry",
        action="store_true",
        help="Explicitly rejected; automatic retry is forbidden.",
    )
    plan_parser.add_argument(
        "--high-mem",
        action="store_true",
        help="Request high-memory flag (rejected for TPU and standard-shape GPU profiles).",
    )
    plan_parser.add_argument(
        "--input-manifest",
        type=Path,
        default=None,
        help="Optional JSON input manifest for data-rights/privacy screening.",
    )
    plan_parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Optional repository root to verify execution-profiles.json and bundle modules.",
    )
    plan_parser.add_argument(
        "--session-name",
        type=str,
        default=None,
        help="Explicit owned Colab session name (defaults to rv-colab-<workload>-<profile>).",
    )
    plan_parser.add_argument(
        "--emit-launcher",
        type=Path,
        default=None,
        help="Destination path for the bundled remote bootstrap launcher (.py).",
    )

    controls_parser = subparsers.add_parser(
        "verify-controls",
        help="Run built-in positive and negative controls and exit 0 iff all pass.",
    )
    controls_parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Optional repository root passed to positive control plans.",
    )
    controls_parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional destination path to write the control report JSON.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning 0 on success and non-zero on rejection."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        if args.command == "plan":
            extra_flags: tuple[str, ...] = ("--high-mem",) if args.high_mem else ()
            target_launcher: Path | None
            if args.emit_launcher is not None:
                target_launcher = args.emit_launcher
            elif args.repo_root is not None:
                target_launcher = args.out.parent / DEFAULT_LAUNCHER_FILENAME
            else:
                target_launcher = None

            plan = build_dispatch_plan(
                workload=args.workload,
                profile=args.profile,
                max_cu_estimate=args.max_cu,
                timeout_seconds=args.timeout_seconds,
                parallel_runtimes=args.parallel_runtimes,
                allow_fallback=args.allow_fallback,
                allow_retry=args.allow_retry,
                extra_cli_flags=extra_flags,
                input_manifest=args.input_manifest,
                repo_root=args.repo_root,
                session_name=args.session_name,
                emit_launcher=target_launcher,
            )
            write_dispatch_plan(plan, args.out)
            print(dumps_strict_json(plan, indent=2))
            return 0

        report = run_verify_controls(repo_root=args.repo_root)
        if args.out is not None:
            write_dispatch_plan(report, args.out)
        print(dumps_strict_json(report, indent=2))
        return 0 if report["all_passed"] else 1
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        err_payload = {
            "status": "rejected",
            "error": str(exc),
        }
        print(dumps_strict_json(err_payload, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
