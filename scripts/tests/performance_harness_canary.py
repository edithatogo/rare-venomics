#!/usr/bin/env python3
"""One hosted A/A observation block for the R-qualified meth-qc summary fixture.

The inherited collector measures short-CLI wall time, including process launch.
This consumer does not measure CPU/RSS, assert independent runner replication,
rerun the native numerical oracle, or accept a speedup or scientific method.
Run only after native_summary_oracle.R has completed successfully.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import experiment_pipeline as research

ROOT = Path(__file__).resolve().parents[2]
PIN_PATH = "conductor/performance-harness.json"
CRATE = "tools/sesame-rs/crates/meth-qc"
FIXTURE = f"{CRATE}/tests/fixtures/hm450-summary-v1.tsv"
CONTRACT = "research/contracts/meth-qc-summary-v1.json"
NATIVE_DRIVER = f"{CRATE}/tests/native_summary_oracle.R"
NATIVE_CONSUMER = "scripts/native_cohort_qc.R"
WORKFLOW = ".github/workflows/native-methylaid-qc.yml"
MODULES = ("bounded_process", "paired_performance_budget", "performance_measurement")
MODULE_PATHS = {f"scripts/{name}.py" for name in MODULES}
VERIFIER_PATHS = {
    "scripts/research_evidence.py",
    "schemas/research-evidence-run.schema.json",
    "tooling/estate-evidence-requirements.txt",
}
RUNTIME_PATHS = MODULE_PATHS | VERIFIER_PATHS
METRICS = ("MU", "OP", "BS", "HC", "DP")
SUMMARY_FIELDS = (
    "assay_id",
    "metric",
    "value",
    "reference_threshold",
    "flagged",
    "detection_total",
    "detection_passing",
    "detection_missing",
)
COMPARISON_FIELDS = (
    "assay_id",
    "metric",
    "abs_error",
    "numeric_pass",
    "flag_pass",
    "threshold_pass",
    "count_pass",
)
PROTOCOL = {
    "kind": "meth_qc_summary_aa_canary_v1",
    "expected_pairs": 1,
    "repetitions": 3,
    "warmups": 1,
    "timeout_seconds": 2,
    "command_deadline_budget_seconds": 16,
    "output_limit_bytes": 65536,
    "max_spread_basis_points": 2000,
    "budget_basis_points": 500,
    "first_arm": "baseline",
    "env": {"LANG": "C", "LC_ALL": "C", "RUST_BACKTRACE": "0"},
}
SOURCE_PATHS = (
    PIN_PATH,
    "scripts/tests/performance_harness_canary.py",
    CONTRACT,
    FIXTURE,
    f"{CRATE}/src/lib.rs",
    f"{CRATE}/src/detection.rs",
    f"{CRATE}/src/normal.rs",
    f"{CRATE}/src/array.rs",
    f"{CRATE}/NOTICE.md",
    f"{CRATE}/examples/summary_fixture.rs",
    f"{CRATE}/Cargo.toml",
    f"{CRATE}/tests/native_summary_oracle.R",
    "scripts/native_cohort_qc.R",
    "tools/sesame-rs/Cargo.toml",
    "tools/sesame-rs/Cargo.lock",
    "rust-toolchain.toml",
    WORKFLOW,
    "scripts/experiment_pipeline.py",
    "scripts/model_eval.py",
    "scripts/named_artifact_receiving.py",
)
MAX_FILE = 1024 * 1024


# Reuse the established local research interface, including its strict reader.
canonical = research.canonical
digest = research.digest
write_json = research.write_json


def git_blob(raw: bytes) -> str:
    return hashlib.sha1(
        f"blob {len(raw)}\0".encode("ascii") + raw, usedforsecurity=False
    ).hexdigest()


def read_bytes(path: Path, limit: int = MAX_FILE) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing_or_linked_input")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("empty_or_oversized_input")
    return raw


def fingerprint(path: Path, limit: int = MAX_FILE) -> dict[str, Any]:
    """Stream executable hashes; do not retain another binary copy."""
    if not path.is_file():
        raise ValueError("missing_input")
    size = 0
    value = hashlib.sha256()
    with path.open("rb") as stream:
        while raw := stream.read(65536):
            size += len(raw)
            if size > limit:
                raise ValueError("oversized_input")
            value.update(raw)
    if not size:
        raise ValueError("empty_input")
    return {"size_bytes": size, "sha256": value.hexdigest()}


def validate_pin(pin: Any) -> dict[str, Any]:
    fields = {
        "schema_version",
        "repository",
        "revision",
        "admission",
        "receiving_run_url",
        "files",
        "protocol",
    }
    if (
        type(pin) is not dict
        or set(pin) != fields
        or type(pin["schema_version"]) is not int
        or pin["schema_version"] != 1
        or pin["repository"] != "edithatogo/repository-standards"
        or type(pin["revision"]) is not str
        or re.fullmatch(r"[0-9a-f]{40}", pin["revision"]) is None
        or not pin["revision"].strip("0")
        or pin["admission"] not in ("pending_receiving", "received")
        or canonical(pin["protocol"]) != canonical(PROTOCOL)
        or type(pin["files"]) is not list
        or len(pin["files"]) != 6
    ):
        raise ValueError("invalid_performance_pin")
    seen = set()
    for item in pin["files"]:
        if (
            type(item) is not dict
            or set(item) != {"path", "sha256", "size_bytes", "git_blob"}
            or type(item["path"]) is not str
            or item["path"] not in RUNTIME_PATHS
            or item["path"] in seen
            or type(item["size_bytes"]) is not int
            or not 0 < item["size_bytes"] <= MAX_FILE
            or type(item["sha256"]) is not str
            or re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) is None
            or not item["sha256"].strip("0")
            or type(item["git_blob"]) is not str
            or re.fullmatch(r"[0-9a-f]{40}", item["git_blob"]) is None
        ):
            raise ValueError("invalid_performance_pin")
        seen.add(item["path"])
    if pin["admission"] != "received":
        raise ValueError("producer_receiving_pending")
    if (
        type(pin["receiving_run_url"]) is not str
        or re.fullmatch(
            r"https://github\.com/edithatogo/repository-standards/actions/runs/[1-9][0-9]*",
            pin["receiving_run_url"],
        )
        is None
    ):
        raise ValueError("missing_producer_receiving_reference")
    return pin


def verified_bytes(raw: bytes, item: dict[str, Any]) -> bytes:
    blob = git_blob(raw)
    if len(raw) != item["size_bytes"] or digest(raw) != item["sha256"] or blob != item["git_blob"]:
        raise ValueError("producer_bytes_differ_from_pin")
    return raw


def receive_runtime(pin: dict[str, Any], destination: Path) -> None:
    """Receive the exact six-file runtime in its authoritative relative layout."""
    validate_pin(pin)
    destination.mkdir(parents=False, exist_ok=False)
    for item in pin["files"]:
        url = (
            f"https://raw.githubusercontent.com/{pin['repository']}/"
            f"{pin['revision']}/{item['path']}"
        )
        with urlopen(url, timeout=20) as response:
            raw = verified_bytes(response.read(item["size_bytes"] + 1), item)
        target = destination / item["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)


@contextmanager
def inherited_engine(pin: dict[str, Any], runner_temp: Path) -> Iterator[ModuleType]:
    """Verify the complete runtime before executing any collector module."""
    if any(name in sys.modules for name in MODULES):
        raise ValueError("ambient_performance_module_collision")
    with tempfile.TemporaryDirectory(prefix="rv-performance-", dir=runner_temp) as directory:
        destination = Path(directory) / "runtime"
        receive_runtime(pin, destination)
        with verified_engine(pin, destination) as engine:
            yield engine


@contextmanager
def verified_engine(pin: dict[str, Any], destination: Path) -> Iterator[ModuleType]:
    """Load one complete runtime and unload it even after an unsuccessful replay."""
    if any(name in sys.modules for name in MODULES):
        raise ValueError("ambient_performance_module_collision")
    for item in validate_pin(pin)["files"]:
        verified_bytes(read_bytes(destination / item["path"]), item)
    try:
        for name in MODULES:
            path = destination / "scripts" / f"{name}.py"
            item = next(row for row in pin["files"] if row["path"] == f"scripts/{name}.py")
            verified_bytes(read_bytes(path), item)
            spec = importlib.util.spec_from_file_location(name, path)
            if spec is None or spec.loader is None:
                raise ValueError("cannot_load_verified_engine")
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
        yield sys.modules["performance_measurement"]
    finally:
        for name in MODULES:
            sys.modules.pop(name, None)


def tsv(raw: bytes, fields: tuple[str, ...] | None = None) -> list[dict[str, str]]:
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")), delimiter="\t")
    if (
        not reader.fieldnames
        or len(reader.fieldnames) != len(set(reader.fieldnames))
        or fields is not None
        and tuple(reader.fieldnames) != fields
    ):
        raise ValueError("invalid_native_oracle_columns")
    rows = list(reader)
    if not rows or any(None in row or None in row.values() for row in rows):
        raise ValueError("incomplete_native_oracle_rows")
    return rows


def native_source_bindings(root: Path, contract: dict[str, Any]) -> dict[str, str]:
    """Reject changed native implementations even when fresh input hashes agree."""
    try:
        bindings = (
            (
                NATIVE_DRIVER,
                contract["qualification"]["native_driver"],
                contract["qualification"]["native_driver_git_blob"],
            ),
            (
                NATIVE_CONSUMER,
                contract["source_baseline"]["consumer"],
                contract["source_baseline"]["consumer_git_blob"],
            ),
        )
    except (KeyError, TypeError):
        raise ValueError("missing_native_source_contract") from None
    result = {}
    for path, declared, expected in bindings:
        if (
            declared != path
            or type(expected) is not str
            or re.fullmatch(r"[0-9a-f]{40}", expected) is None
            or not expected.strip("0")
            or git_blob(read_bytes(root / path)) != expected
        ):
            raise ValueError("native_source_differs_from_frozen_contract")
        result[path] = expected
    return result


def qualified_oracle(root: Path, oracle: Path) -> dict[str, Any]:
    """Bind complete native comparison evidence; do not duplicate its comparator."""
    fixture = read_bytes(root / FIXTURE)
    contract, _ = research.load(root / CONTRACT, max_bytes=MAX_FILE)
    native_sources = native_source_bindings(root, contract)
    fixture_rows = tsv(fixture)
    assays = [row["assay_id"] for row in fixture_rows]
    blob = git_blob(fixture)
    if (
        not all(assays)
        or len(set(assays)) != len(assays)
        or contract["contract_id"] != "meth-qc-summary-v1"
        or contract["export"]["fixture"] != FIXTURE
        or contract["export"]["fixture_cases"] != len(assays)
        or contract["export"]["fixture_git_blob"] != blob
        or contract["metrics"]["order"] != list(METRICS)
    ):
        raise ValueError("fixture_differs_from_frozen_contract")
    expected = [(assay, metric) for assay in assays for metric in METRICS]
    folder = oracle.parent
    files = {
        "rust_summary": oracle,
        **{
            name: folder / name
            for name in (
                "summary-receipt.tsv",
                "summary-comparison.tsv",
                "native-summary.tsv",
                "input-hashes.tsv",
                "session-info.txt",
            )
        },
    }
    payloads = {name: read_bytes(path) for name, path in files.items()}
    receipt_rows = tsv(payloads["summary-receipt.tsv"], ("key", "value"))
    receipt = {row["key"]: row["value"] for row in receipt_rows}
    expected_receipt = {
        "scope": "invented_HM450_native_intermediate_summary_only",
        "status": "passed",
        "native_detection_estimator_port": "false",
        "idat_adapter_qualified": "false",
        "scientific_admission": "false",
        "sample_admission": "false",
    }
    if len(receipt) != len(receipt_rows) or receipt != expected_receipt:
        raise ValueError("native_qualification_not_passed")
    for name in ("rust_summary", "native-summary.tsv", "summary-comparison.tsv"):
        fields = COMPARISON_FIELDS if name == "summary-comparison.tsv" else SUMMARY_FIELDS
        rows = tsv(payloads[name], fields)
        if [(row["assay_id"], row["metric"]) for row in rows] != expected:
            raise ValueError("incomplete_or_reordered_native_metric_family")
        if name == "summary-comparison.tsv" and any(
            row[field] != "TRUE"
            for row in rows
            for field in ("numeric_pass", "flag_pass", "threshold_pass", "count_pass")
        ):
            raise ValueError("native_comparison_failed")
    inputs = tsv(payloads["input-hashes.tsv"], ("file", "sha256"))
    identities = {(root / row["file"]).resolve(): row["sha256"] for row in inputs}
    required = {
        oracle.resolve(),
        (root / FIXTURE).resolve(),
        (root / "scripts/native_cohort_qc.R").resolve(),
    }
    if len(inputs) != len(identities) or set(identities) != required:
        raise ValueError("native_input_boundary_mismatch")
    if any(digest(read_bytes(path)) != expected_hash for path, expected_hash in identities.items()):
        raise ValueError("native_input_drift")
    return {
        "scope": receipt["scope"],
        "native_comparison_status": "passed_in_supplied_preceding_receipt",
        "native_comparison_rerun_by_collector": False,
        "byte_oracle": "independently_R_qualified_Rust_summary_stdout",
        "native_R_byte_identity_asserted": False,
        "native_source_blobs": native_sources,
        "assays": len(assays),
        "metric_rows": len(expected),
        "expected_stdout_sha256": digest(payloads["rust_summary"]),
        "fixture": fingerprint(root / FIXTURE),
        "contract": fingerprint(root / CONTRACT),
        "family_sha256": digest(canonical(expected)),
        "artifacts": {
            name: {"path": str(files[name]), "size_bytes": len(raw), "sha256": digest(raw)}
            for name, raw in payloads.items()
        },
    }


def source_snapshot(root: Path, binary: Path, oracle: Path) -> dict[str, Any]:
    result = {path: fingerprint(root / path) for path in SOURCE_PATHS}
    result["compiled_summary_fixture"] = fingerprint(binary, 64 * MAX_FILE)
    result["qualified_rust_stdout"] = fingerprint(oracle)
    return result


def artifact_reference(output: Path, name: str, role: str) -> dict[str, Any]:
    """Use the research reference API without asserting durable preservation."""
    result = research.reference(output, name, role)
    result["retention"] = "ephemeral"
    return result


def freeze_research_definition(root: Path, output: Path, revision: str) -> str:
    """Freeze the existing seven-field definition before collecting observations."""
    # The artifact helper intentionally rejects names beginning with ".".
    # This fixed repository source uses an external Git reference instead.
    workflow_path = root.absolute() / WORKFLOW
    if workflow_path.resolve(strict=True) != workflow_path:
        raise ValueError("linked_workflow_source")
    pipeline = {
        "role": "workflow-pipeline",
        "locator": f"https://github.com/edithatogo/rare-venomics/blob/{revision}/{WORKFLOW}",
        "revision": revision,
        "sha256": digest(read_bytes(workflow_path)),
        "retention": "external",
    }
    definition = {
        "repository": "edithatogo/rare-venomics",
        "source_revision": revision,
        "protocol": artifact_reference(output, "protocol.json", "measurement-protocol"),
        "inputs": [
            artifact_reference(output, "oracle-binding.json", "qualified-native-oracle"),
            artifact_reference(output, "source-closure.json", "source-binary-closure"),
        ],
        "pipeline": pipeline,
        "environment": artifact_reference(output, "environment.json", "runner-environment"),
        "parameters": artifact_reference(output, "parameters.json", "paired-parameters"),
    }
    write_json(output / "research-definition.json", definition)
    return "sha256:" + digest(canonical(definition))


def retain_research_run(output: Path, receipt: dict[str, Any]) -> None:
    """Retain the established envelope; scientific and preservation gates stay open."""
    definition, _ = research.load(output / "research-definition.json", max_bytes=MAX_FILE)
    attempt, _ = research.load(output / "attempt.json", max_bytes=MAX_FILE)
    run_id = "sha256:" + digest(canonical(definition))
    attempt_id = research.identifier(attempt["id"])
    completed = receipt["status"] == "completed_inconclusive"
    if completed and (receipt["run_id"] != run_id or receipt["attempt_id"] != attempt_id):
        raise ValueError("collector_research_identity_mismatch")
    evidence = [
        artifact_reference(output, name, role)
        for name, role in (
            ("research-definition.json", "frozen-definition"),
            ("attempt.json", "hosted-attempt"),
            ("producer-pin.json", "received-producer-pin"),
            ("oracle-binding.json", "native-oracle-binding"),
            ("plan.json", "measurement-plan"),
        )
        if (output / name).is_file()
    ]
    outputs = [
        artifact_reference(output, name, role)
        for name, role in (
            ("raw-receipt.json", "raw-observations"),
            ("evaluation.json", "advisory-evaluation"),
        )
        if (output / name).is_file()
    ]
    if not outputs:
        outputs = [
            {
                "role": "measurement-output",
                "retention": "held",
                "reason": "Collection failed before a measurement artifact was retained.",
            }
        ]
    limitations = [
        "One A/A runner block remains inconclusive; no performance acceptance.",
        "Native numerical qualification is a separate preceding R gate.",
        "Compiler observation does not attest the binary build or shared libraries.",
        "The authoritative central verifier executes as a separate isolated workflow step.",
        "Rendered diagrams remain held; the workflow is the immutable pipeline reference.",
        "CI artifacts have 14-day retention; durable preservation is not received.",
    ]
    if not completed:
        limitations.append(f"Collection did not complete: {receipt.get('reason', 'unknown')}")
    record = {
        "schema_version": 1,
        "experiment_id": "meth-qc-summary-aa-canary-v1",
        "record_mode": "prospective",
        "definition": definition,
        "run_id": run_id,
        "attempt": {
            "id": attempt_id,
            "observed_at": attempt["observed_at"],
            "execution_status": "passed" if completed else "failed",
            "scientific_status": "not_assessed",
            "publication_status": "not_published",
            "evidence": evidence,
            "outputs": outputs,
            "limitations": limitations,
        },
        "diagrams": {
            name: {
                "role": name,
                "retention": "held",
                "reason": "This bounded collector did not generate a rendered diagram.",
            }
            for name in ("bpmn", "mermaid", "erd")
        },
    }
    write_json(output / "research-run.json", record)


def collect(binary: Path, oracle: Path, output: Path) -> dict[str, Any]:
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.name != "posix":
        raise ValueError("requires_posix_GitHub_hosted_workflow")
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise ValueError("requires_standard_hosted_runner")
    runner_temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    identity = {
        key: os.environ[key]
        for key in (
            "GITHUB_REPOSITORY",
            "GITHUB_RUN_ID",
            "GITHUB_RUN_ATTEMPT",
            "GITHUB_JOB",
        )
    }
    if (
        identity["GITHUB_REPOSITORY"] != "edithatogo/rare-venomics"
        or any(
            re.fullmatch(r"[1-9][0-9]*", identity[key]) is None
            for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
        )
        or re.fullmatch(r"[A-Za-z0-9_-]{1,80}", identity["GITHUB_JOB"]) is None
    ):
        raise ValueError("invalid_hosted_attempt_identity")
    binary = binary.resolve(strict=True)
    oracle = oracle.resolve(strict=True)
    if not os.access(binary, os.X_OK):
        raise ValueError("summary_fixture_not_executable")
    pin_record, _ = research.load(ROOT / PIN_PATH, max_bytes=MAX_FILE)
    pin = validate_pin(pin_record)
    binding = qualified_oracle(ROOT, oracle)
    before = source_snapshot(ROOT, binary, oracle)
    write_json(output / "oracle-binding.json", binding)
    write_json(output / "producer-pin.json", pin)
    with inherited_engine(pin, runner_temp) as engine:
        transport = sys.modules["bounded_process"]
        environment = {
            name: os.environ[name]
            for name in (
                "PATH",
                "HOME",
                "RUSTUP_HOME",
                "CARGO_HOME",
                "RUSTUP_TOOLCHAIN",
            )
            if name in os.environ
        }
        environment["LC_ALL"] = "C"

        # Metadata subprocesses are outside the eight timed invocations.
        def observe(argv: list[str]) -> str:
            return (
                transport.run_bounded(argv, env=environment, cwd=str(ROOT), limit=16384, timeout=5)
                .decode("utf-8")
                .strip()
            )

        git = shutil.which("git")
        rustc = shutil.which("rustc")
        if not git or not rustc:
            raise ValueError("missing_source_or_compiler_identity_tool")
        revision = observe([git, "rev-parse", "--verify", "HEAD"])
        if re.fullmatch(r"[0-9a-f]{40}", revision) is None:
            raise ValueError("invalid_checked_out_revision")
        if observe([git, "status", "--porcelain", "--untracked-files=all", "--", *SOURCE_PATHS]):
            raise ValueError("source_closure_not_clean")
        compiler_text = observe([rustc, "--version", "--verbose"])
        sysroot = Path(observe([rustc, "--print", "sysroot"])).resolve(strict=True)
        compiler_binary = sysroot / "bin" / "rustc"
        compiler = {
            "version_verbose": compiler_text,
            "version_sha256": digest(compiler_text.encode("utf-8")),
            "binary": fingerprint(compiler_binary, 128 * MAX_FILE),
            "observation": "current_toolchain_after_build; not binary_build_attestation",
        }
        context = {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "processor": platform.processor() or None,
            "cpu_count": os.cpu_count(),
            "affinity": (
                sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None
            ),
            "python": sys.version,
            "runner": {
                key: os.environ.get(key)
                for key in (
                    "RUNNER_OS",
                    "RUNNER_ARCH",
                    "ImageOS",
                    "ImageVersion",
                )
            },
            "compiler": compiler,
            "shared_library_closure": "not_enumerated",
            "hardware_equivalence_verified": False,
        }
        closure = {
            "source_revision": revision,
            "files": before,
            "compiler": compiler,
            "producer": pin,
            "runtime_closure_scope": (
                "observed source/binary/lock/compiler; shared libraries unknown"
            ),
        }
        workload = {
            key: binding[key]
            for key in (
                "fixture",
                "contract",
                "family_sha256",
                "expected_stdout_sha256",
            )
        }
        protocol_sha = digest(canonical(PROTOCOL))
        context_sha = digest(canonical(context))
        closure_sha = digest(canonical(closure))
        workload_sha = digest(canonical(workload))
        arm = {
            "source_revision": revision,
            "runtime_closure_sha256": closure_sha,
            "argv": [str(binary)],
            "env": PROTOCOL["env"],
            "cwd": str(ROOT),
        }
        parameters = {
            "context_sha256": context_sha,
            "workload_sha256": workload_sha,
            "protocol_sha256": protocol_sha,
            "arm": arm,
        }
        attempt_id = f"github-{identity['GITHUB_RUN_ID']}-{identity['GITHUB_RUN_ATTEMPT']}"
        write_json(output / "environment.json", context)
        write_json(output / "source-closure.json", closure)
        write_json(output / "protocol.json", PROTOCOL)
        write_json(output / "parameters.json", parameters)
        write_json(
            output / "attempt.json",
            {
                "id": attempt_id,
                "observed_at": datetime.now(UTC).isoformat(),
                "hosted": identity,
                "artifact_retention": {
                    "kind": "ephemeral_GitHub_Actions_artifact",
                    "retention_days": 14,
                    "durable_preservation": "held",
                    "expiry_observed": False,
                },
            },
        )
        run_id = freeze_research_definition(ROOT, output, revision)
        spec = {
            "schema_version": 1,
            "run_id": run_id,
            "attempt_id": attempt_id,
            "block_id": digest(canonical(identity)),
            "context_sha256": context_sha,
            "workload_sha256": workload_sha,
            "protocol_sha256": protocol_sha,
            "expected_stdout_sha256": binding["expected_stdout_sha256"],
            **{
                key: PROTOCOL[key]
                for key in (
                    "repetitions",
                    "warmups",
                    "timeout_seconds",
                    "output_limit_bytes",
                    "max_spread_basis_points",
                    "first_arm",
                )
            },
            "arms": {"baseline": dict(arm), "candidate": dict(arm)},
        }
        write_json(output / "plan.json", spec)
        receipt = engine.measure_block(spec)
        write_json(output / "raw-receipt.json", receipt)
        evaluation = engine.evaluate_blocks(
            [(spec, receipt)],
            context_sha256=context_sha,
            budget_basis_points=PROTOCOL["budget_basis_points"],
            expected_pairs=PROTOCOL["expected_pairs"],
        )
        write_json(output / "evaluation.json", evaluation)
        after = source_snapshot(ROOT, binary, oracle)
        after_binding = qualified_oracle(ROOT, oracle)
        if before != after or binding != after_binding:
            raise ValueError("input_or_native_receipt_changed_during_collection")
        if compiler["binary"] != fingerprint(compiler_binary, 128 * MAX_FILE):
            raise ValueError("compiler_changed_during_collection")
        if receipt["collector_instrumentation_detected"]:
            raise ValueError("collector_instrumented")
        if any(row["status"] != "completed" for row in receipt["observations"]):
            raise ValueError("incomplete_or_wrong_output_canary")
        if evaluation["classification"] != "inconclusive":
            raise ValueError("invalid_single_block_inference")
        return {
            "schema_version": 1,
            "status": "completed_inconclusive",
            "scope": "one_hosted_AA_short_CLI_canary",
            "run_id": spec["run_id"],
            "attempt_id": spec["attempt_id"],
            "block_id": spec["block_id"],
            "classification": evaluation["classification"],
            "expected_pairs": 1,
            "attempted_blocks": 1,
            "independent_blocks_verified": False,
            "producer_bytes_verified": True,
            "producer_receiving_evidence": "reviewed pin reference; not re-attested by collector",
            "source_input_drift_detected": False,
            "collector_instrumentation_detected": False,
            "cpu_ns": None,
            "peak_rss_bytes": None,
            "memory_scope": "not_measured",
            "command_deadline_budget_seconds": 16,
            "command_budget_scope": (
                "eight invocations; excludes metadata/download/cleanup overhead"
            ),
            "byte_oracle": binding["byte_oracle"],
            "provenance_verified": False,
            "acceptance_authorized": False,
            "speedup_claim": False,
            "scientific_admission": False,
            "limitations": [
                "Same compiled single-process Rust fixture binary in both arms.",
                "One runner block; repeats and warmups are not independent pairs.",
                "Launch/capture overhead dominates this small deterministic workload.",
                "Spread failures remain visible; no retry or selective removal is performed.",
                "Native scalar/flag qualification remains a separate preceding R gate.",
                "No real-array, estimator, end-to-end pipeline or performance acceptance.",
                "Compiler observation does not attest the binary's build provenance.",
                "Shared libraries, CPU time, RSS and OOM cause remain unmeasured.",
            ],
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--oracle", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--prepare-runtime", type=Path)
    args = parser.parse_args()
    if args.prepare_runtime is not None:
        if any(value is not None for value in (args.binary, args.oracle, args.output)):
            parser.error("runtime preparation cannot also collect a measurement")
        pin, _ = research.load(ROOT / PIN_PATH, max_bytes=MAX_FILE)
        destination = args.prepare_runtime.absolute()
        temporary = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        if (
            os.environ.get("GITHUB_ACTIONS") != "true"
            or destination.exists()
            or destination.is_symlink()
            or not destination.parent.resolve(strict=True).is_relative_to(temporary)
        ):
            raise ValueError("runtime destination must be new in runner temporary storage")
        receive_runtime(validate_pin(pin), destination)
        return 0
    if any(value is None for value in (args.binary, args.oracle, args.output)):
        parser.error("collection requires binary, oracle and output")
    output = args.output.resolve()
    # Never overwrite another attempt or retry into an existing evidence directory.
    output.mkdir(parents=True, exist_ok=False)
    status = 0
    try:
        receipt = collect(args.binary, args.oracle, output)
    except (OSError, ValueError, KeyError, TypeError, UnicodeError) as error:
        receipt = {
            "schema_version": 1,
            "status": "held_or_failed",
            "reason": str(error),
            "speedup_claim": False,
            "provenance_verified": False,
            "acceptance_authorized": False,
            "scientific_admission": False,
        }
        status = 1
    try:
        if (output / "research-definition.json").is_file():
            retain_research_run(output, receipt)
            receipt["research_envelope"] = "research-run.json"
            receipt["research_envelope_validation"] = "pending_separate_central_verifier"
    except (OSError, ValueError, KeyError, TypeError, UnicodeError) as error:
        receipt = {
            "schema_version": 1,
            "status": "held_or_failed",
            "reason": f"research_envelope_retention_failed: {error}",
            "speedup_claim": False,
            "provenance_verified": False,
            "acceptance_authorized": False,
            "scientific_admission": False,
        }
        status = 1
    write_json(output / "receipt.json", receipt)
    artifacts = {
        path.name: fingerprint(path) for path in sorted(output.iterdir()) if path.is_file()
    }
    write_json(output / "artifact-hashes.json", artifacts)
    print(json.dumps({"status": receipt["status"], "output": str(output)}, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
