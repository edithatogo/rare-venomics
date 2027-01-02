#!/usr/bin/env python3
"""Compare the existing synthetic Silver commands and an isolated Nextflow run."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import re
import resource
import shutil
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import performance_profile as profile

TIMEOUT_SECONDS = 180
ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "tools/nextflow"
FIXTURES = ROOT / "research/qualification/silver-contracts-2026-12-19"
COMMANDS = {
    "methylation": FIXTURES / "qualify.py",
    "glycomics": FIXTURES / "qualify_glycomics.py",
}
# In order: first branch, second branch, whole-output comparison.
COMPLETED = ("COMPLETED", "0")
CACHED = ("CACHED", "0")
TRIALS = {
    "cold": (COMPLETED, COMPLETED, COMPLETED),
    "warm": (CACHED, CACHED, COMPLETED),
    "held": (CACHED, ("FAILED", "42"), None),
    "stale": (CACHED, ("FAILED", "43"), None),
    "mismatch": (CACHED, COMPLETED, ("FAILED", "44")),
    "restart": (CACHED, CACHED, COMPLETED),
}
TASKS = [("QUALIFY_TABLES", name) for name in COMMANDS] + [("RECONCILE", "-")]
Record = dict[str, Any]


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def runtime() -> Record:
    # setup.sh checks provider digests before the first execution.
    prefix = Path(os.environ["JAVA_HOME"]).parent
    version = subprocess.check_output(["nextflow", "-version"], text=True).strip()
    java = subprocess.check_output(["java", "-version"], text=True, stderr=subprocess.STDOUT)
    if (
        "version 26.10.9 build 15737" not in version
        or "Temurin-21.0.13.1+2" not in java
        or platform.python_version() != "3.15.2"
        or os.environ.get("NXF_OFFLINE") != "true"
    ):
        raise ValueError("Unexpected Nextflow execution environment")
    return {
        "nextflow": version,
        "java": java.strip(),
        "python": sys.version,
        "sha256": {
            name: digest((prefix / name).read_bytes()) for name in ("nextflow", "jre.tar.gz")
        },
    }


def identity() -> Record:
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    run_id = int(os.environ["GITHUB_RUN_ID"])
    attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or revision != os.environ["GITHUB_SHA"]
        or min(run_id, attempt) < 1
    ):
        raise ValueError("Expected exact Actions checkout, run and attempt")
    return {
        "schema_version": 1,
        "source_revision": revision,
        "run_id": run_id,
        "run_attempt": attempt,
        "scope": "synthetic_silver_only",
        "runtime": runtime(),
        "inputs": {
            str(path.relative_to(ROOT)): digest(path.read_bytes())
            for path in [
                *COMMANDS.values(),
                PROJECT / "setup.sh",
                PROJECT / "requirements.txt",
                PROJECT / "main.nf",
                PROJECT / "nextflow.config",
                Path(__file__).resolve(),
                ROOT / "scripts/performance_profile.py",
                ROOT / ".github/workflows/nextflow-qualification.yml",
                ROOT / "scripts/silver_feature_lake.py",
                ROOT / "scripts/dataset_backup_inventory.py",
                ROOT / "tools/hf-release/envenomation_archive.py",
                ROOT / "tools/hf-release/publisher.py",
                ROOT / "research/registries/silver-layer-schemas.json",
            ]
        },
    }


def child_usage() -> resource.struct_rusage | None:
    try:
        return resource.getrusage(resource.RUSAGE_CHILDREN)
    except OSError:
        return None


def measure(command: list[str], work: Path, output: Path | None = None) -> Record:
    """Observe one serial launch. Retain the attempt even if its counters are invalid."""
    parent = os.getpid()
    before = child_usage()
    start = time.monotonic_ns()
    try:
        child = subprocess.Popen(
            command,
            cwd=work,
            stdout=subprocess.PIPE if output else None,
            start_new_session=True,
        )
    except OSError as exc:
        return {
            "exit": None,
            "error_type": type(exc).__name__,
            "wall_ms": round((time.monotonic_ns() - start) / 1_000_000),
        }

    stdout = b""
    with child:
        try:
            stdout, _ = child.communicate(timeout=TIMEOUT_SECONDS)
            result: Record = {"exit": child.returncode}
        except (OSError, subprocess.TimeoutExpired, KeyboardInterrupt, SystemExit) as exc:
            # This launch has a fresh session. Do not leave the executor running.
            with suppress(ProcessLookupError):
                os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            result = {"exit": None, "error_type": type(exc).__name__}
    elapsed = time.monotonic_ns() - start
    after = child_usage()
    if (
        parent != os.getpid()
        or parent <= 0
        or child.pid <= 0
        or child.pid == parent
        or elapsed <= 0
        or sys.platform != "linux"
    ):
        return {**result, "measurement_error": "invalid_process_window"}

    result["wall_ms"] = round(elapsed / 1_000_000)
    try:
        waited = profile.waited_child_observation(before, after)
    except ValueError:
        return {**result, "measurement_error": "invalid_process_window"}
    if waited is None or before is None or after is None:
        return {**result, "measurement_error": "missing_child_counters"}
    result["process"] = {
        "driver_pid": parent,
        "child_pid": child.pid,
        "elapsed_ns": elapsed,
        "before": profile.child_snapshot(before),
        "after": profile.child_snapshot(after),
        "waited": waited,
    }
    result["child_cpu_ms"] = round(
        1000 * (waited["user_cpu_seconds"] + waited["system_cpu_seconds"])
    )
    result["child_high_water_kib_to_date"] = waited["children_lifetime_max_rss_kib_linux"]
    if output is not None and result["exit"] == 0:
        output.write_bytes(stdout)
    return result


def check_native(name: str, row: Record, revision: str) -> None:
    first = name == "methylation"
    tables: dict[str, Record] = row["tables"]
    expected = {
        "features": 2 if first else 4,
        "sample_metadata": 2,
        "feature_entity_map": 3 if first else 4,
    }
    if (
        not tables
        or tables.keys() != expected.keys()
        or any(
            type(tables[k]["rows"]) is not int
            or tables[k]["rows"] != count
            or not re.fullmatch("[0-9a-f]{64}", tables[k]["sha256"])
            for k, count in expected.items()
        )
    ):
        raise ValueError("Incomplete synthetic table identity or count")
    if (
        row["scope"] != f"synthetic_{name}_only"
        or type(row["joined_rows"]) is not int
        or row["joined_rows"] != (2 if first else 4)
        or row["scientific_admission"] is not False
        or row["remote_read_verified"] is not False
        or row["publication" if first else "publication_verified"] is not False
        or (not first and row["source_revision"] != revision)
        or (row["pyarrow"], row["duckdb"]) != ("26.0.1", "2.0.1")
    ):
        raise ValueError("Unexpected synthetic fixture result")


def check_trace(path: Path, trial: str, code: int) -> dict[str, str]:
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != [
            "process",
            "tag",
            "status",
            "exit",
            "hash",
            "duration",
            "realtime",
            "peak_rss",
        ]:
            raise ValueError("Unexpected trace columns")
        rows = list(reader)
        if any(len(row) != 8 or None in row.values() for row in rows):
            raise ValueError("Malformed trace row")
    observed = {(r["process"], r["tag"]): (r["status"], r["exit"]) for r in rows}
    expected = {task: state for task, state in zip(TASKS, TRIALS[trial], strict=True) if state}
    failed = any(state[0] == "FAILED" for state in expected.values())
    if len(rows) != len(expected) or observed != expected or code != int(failed):
        raise ValueError(f"Unexpected task or exit status in {trial}")
    for row in rows:
        if not re.fullmatch("[0-9a-f]{2}/[0-9a-f]{6}", row["hash"]) or any(
            not re.fullmatch("[0-9]+|-", row[field])
            for field in ("duration", "realtime", "peak_rss")
        ):
            raise ValueError(f"Invalid trace identity or metric in {trial}")
    return {row["tag"]: row["hash"] for row in rows if row["process"] == "QUALIFY_TABLES"}


def check_outputs(directory: Path, expected: dict[str, bytes] | None) -> None:
    if expected is None:
        if directory.is_symlink() or (directory.exists() and any(directory.iterdir())):
            raise ValueError("Failed trial emitted output")
        return
    verified = directory / "verified"
    if (
        directory.is_symlink()
        or verified.is_symlink()
        or set(directory.iterdir()) != {verified}
        or {p.name for p in verified.iterdir()} != set(expected)
    ):
        raise ValueError("Unexpected output family")
    for name, data in expected.items():
        path = verified / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != data:
            raise ValueError("Nextflow output differs from the direct command")


def check_serial_processes(record: Record) -> None:
    """Require one driver and adjacent waited-child snapshots within this short job."""
    children: set[int] = set()
    previous = None
    for attempt in (*record["native"].values(), *record["trials"].values()):
        window = attempt.get("process")
        # A recycled PID would also be ambiguous in this evidence.
        if (
            not window
            or window["driver_pid"] != os.getpid()
            or window["child_pid"] in children
            or (previous is not None and window["before"] != previous)
        ):
            attempt["measurement_error"] = "inconsistent_process_sequence"
            raise ValueError("Invalid serial process evidence")
        children.add(window["child_pid"])
        previous = window["after"]


def qualify(work: Path, out: Path, source: Record) -> None:
    """Keep all expected failures visible, even if a later assertion fails."""
    record: Record = {"status": "failed", "scientific_admission": False, "native": {}, "trials": {}}
    identity_data = (json.dumps(source, indent=2, sort_keys=True) + "\n").encode()
    record["identity_sha256"] = digest(identity_data)
    (out / "identity.json").write_bytes(identity_data)
    (work / "identity.json").write_bytes(identity_data)
    (out / "native").mkdir()
    reference: dict[str, bytes] = {}
    try:
        for name, script in COMMANDS.items():
            control = f"# request 1\n{digest(script.read_bytes())}  {script.name}\n"
            (work / f"{name}.sha256").write_text(control)
            receipt = out / "native" / f"{name}.json"
            attempt = measure([sys.executable, "-I", "-B", str(script)], work, receipt)
            record["native"][name] = attempt
            if attempt["exit"] != 0 or "measurement_error" in attempt:
                raise ValueError(f"Native {name} check failed")
            raw = receipt.read_bytes()
            check_native(name, json.loads(raw), source["source_revision"])
            reference[receipt.name] = raw
        checks = "".join(f"{digest(raw)}  {name}\n" for name, raw in reference.items()).encode()
        reference["checks.sha256"] = checks
        control_file = work / "glycomics.sha256"
        original = control_file.read_text()
        request = control_file.stat()
        successful: dict[str, str] = {}
        for trial in TRIALS:
            # A same-length control renewal changes one task despite equal mtimes.
            control = original
            comparison = checks
            if trial == "held":
                control = "HELD\n"
            elif trial == "stale":
                control = "0" * 64 + "  qualify_glycomics.py\n"
            elif trial in ("mismatch", "restart"):
                control = original.replace("# request 1", "# request 2")
                if trial == "mismatch":
                    comparison = b"0" * 64 + checks[64:]
            control_file.write_text(control)
            os.utime(control_file, ns=(request.st_atime_ns, request.st_mtime_ns))
            (work / "reference.sha256").write_bytes(comparison)
            trace = out / f"{trial}.tsv"
            destination = work / trial
            command = [
                "nextflow",
                "-C",
                str(PROJECT / "nextflow.config"),
                "run",
                str(PROJECT),
                "-offline",
                "-with-trace",
                str(trace),
                "-output-dir",
                str(destination),
            ]
            if trial != "cold":
                command.append("-resume")
            metrics = measure(command, work)
            record["trials"][trial] = {
                **metrics,
                "control_sha256": digest(control.encode()),
                "comparison_sha256": digest(comparison),
            }
            if metrics["exit"] is None or "measurement_error" in metrics:
                raise ValueError(f"Could not finish Nextflow trial {trial}")
            hashes = check_trace(trace, trial, metrics["exit"])
            # The trace prefix identifies a task within this job. Output acceptance
            # still requires complete bytes, even on a cache hit.
            for index, kind in enumerate(COMMANDS):
                state = TRIALS[trial][index]
                if (state == CACHED) != (hashes[kind] == successful.get(kind)):
                    raise ValueError(f"Unexpected cache identity for {kind} in {trial}")
                if state == COMPLETED:
                    successful[kind] = hashes[kind]
            check_outputs(destination, reference if metrics["exit"] == 0 else None)
            record["trials"][trial]["trace_sha256"] = digest(trace.read_bytes())
        check_serial_processes(record)
        shutil.copytree(work / "restart" / "verified", out / "verified")
        record["status"] = "verified"
    finally:
        (out / "report.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    work = Path.cwd()
    evidence = work / "evidence"
    evidence.mkdir()
    qualify(work, evidence, identity())
