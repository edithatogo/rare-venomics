"""Private selected40 QC: freeze once, execute two cohort groups, reuse verified bytes.

This adapter reuses the accepted native per-assay producer and validators. It
does not admit samples, change assay adjudication, or perform disease inference.
Public hosted jobs cannot invoke it. Completed caches are immutable private
directories; incomplete attempts are retained separately.
"""

from __future__ import annotations

import csv
import hashlib
import os
import platform
import shutil
import subprocess
import tempfile
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import cohort_native_qc as qc
from experiment_pipeline import canonical, load

Record = dict[str, Any]
COUNTS = {"GSE97362": 22, "GSE116300": 18}
FLAGS = {
    "scientific_admission": False,
    "sample_admission": False,
    "n1_frozen": False,
    "disease_effects_fitted": False,
}
RUNTIME_PROBE = """
packages <- c("sesame", "sesameData", "MethylAid", "minfi",
              "IlluminaHumanMethylation450kmanifest", "BiocManager")
for (package in packages) suppressPackageStartupMessages(
    library(package, character.only=TRUE))
print(sessionInfo())
""".strip()
ERRORS = (
    OSError,
    EOFError,
    ValueError,
    KeyError,
    csv.Error,
    zlib.error,
    subprocess.SubprocessError,
)


def private_path(root: Path, path: Path) -> Path:
    result = path.absolute()
    silver = root.resolve() / "data" / "silver"
    if result.resolve() != result or result == silver or not result.is_relative_to(silver):
        raise ValueError("orchestration state must be below private ignored data/silver")
    return result


def fingerprint(rscript: Path) -> str:
    """Version/BLAS/locale fingerprint; this is not new native method qualification."""
    result = subprocess.run(
        [str(rscript), "--vanilla", "-e", RUNTIME_PROBE],
        capture_output=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0 or not result.stdout.strip():
        raise ValueError("qualified native runtime fingerprint unavailable")
    return hashlib.sha256(result.stdout).hexdigest()


def source_paths(root: Path, manifest: Path, rscript: Path) -> dict[str, Path]:
    return {
        "manifest": manifest,
        "source_receipt": root / "research/qualification/t01-cohort-resolution-2026-12-08.json",
        "original_receipt": root / "research/qualification/initial-source-receipt.json",
        "native_qc": root / "scripts/native_cohort_qc.R",
        "binding": Path(qc.__file__),
        "archive_preflight": Path(qc.preflight.__file__),
        "orchestration": Path(__file__),
        "rscript": rscript,
    }


def check_sources(sources: dict[str, Path], pins: Record) -> None:
    if {name: qc.digest(path) for name, path in sources.items()} != pins:
        raise ValueError("frozen source or runtime bytes changed")


def check_channels(jobs: list[Record]) -> None:
    for job in jobs:
        for channel, key in (("Grn", "green_sha256"), ("Red", "red_sha256")):
            if qc.digest(Path(job["prefix"] + f"_{channel}.idat")) != job[key]:
                raise ValueError("frozen materialized channel bytes changed")


def copy_private(source: Path, target: Path, expected: str) -> None:
    if qc.digest(source) != expected:
        raise ValueError("retained source bytes changed")
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with source.open("rb") as src, os.fdopen(descriptor, "wb") as dest:
        shutil.copyfileobj(src, dest)
    if qc.digest(target) != expected or qc.digest(source) != expected:
        raise ValueError("retained bytes changed during copy")


def prepare(
    root: Path, manifest: Path, archives: Path, output: Path, rscript: str = "Rscript"
) -> Record:
    """Write the whole-selection receipt; return its independently carried hash.

    ``prepare_sha256`` is returned to the caller, never embedded in the receipt.
    The caller must retain it in its reviewed execution inventory for ``run``.
    """
    qc.execution_route()
    root, manifest, archives = root.resolve(), manifest.absolute(), archives.absolute()
    output = private_path(root, output)
    runtime = shutil.which(rscript)
    if runtime is None:
        raise ValueError("qualified native Rscript is unavailable")
    launcher = Path(runtime).resolve()
    sources = source_paths(root, manifest, launcher)
    pins = {name: qc.digest(path) for name, path in sources.items()}
    runtime_id = fingerprint(launcher)
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    result: Record = {
        "schema_version": 1,
        "scope": "private_selected40_preprocessing_freeze",
        "status": "failed",
        **FLAGS,
        "manifest": str(manifest),
        "archives": str(archives),
        "rscript": str(launcher),
        "source_sha256": pins,
        "runtime_fingerprint_sha256": runtime_id,
        "environment": {
            "python": platform.python_version(),
            "system": platform.system(),
            "machine": platform.machine(),
        },
        "assays": [],
    }
    try:
        qc.preflight.run(root, manifest, archives, output / "integrity")
        integrity_path = output / "integrity/receipt.local.json"
        integrity, _ = load(integrity_path)
        result["integrity_receipt_sha256"] = qc.digest(integrity_path)
        if integrity["status"] != "raw_integrity_passed":
            result["status"] = "duplicate_review_required"
        else:
            inputs = output / "inputs"
            inputs.mkdir(mode=0o700)
            source_manifest, _ = load(manifest)
            result["assays"] = qc.materialize(source_manifest, integrity, archives, inputs)
            check_sources(sources, pins)
            result["status"] = "prepared"
    except ERRORS as error:
        result["error_type"] = type(error).__name__
        result["reason"] = str(error)
    finally:
        qc.private_json(output / "prepare.local.json", result)
    return {**result, "prepare_sha256": qc.digest(output / "prepare.local.json")}


def read_prepared(
    root: Path, prepared: Path, *, expected_prepare_sha256: str
) -> tuple[Record, dict[str, Path]]:
    prepared = private_path(root, prepared)
    if qc.digest(prepared) != expected_prepare_sha256:
        raise ValueError("preparation differs from independently expected SHA-256")
    document, raw = load(prepared)
    if hashlib.sha256(raw).hexdigest() != expected_prepare_sha256:
        raise ValueError("preparation changed while reading the frozen receipt")
    freeze: Record = document
    if (
        freeze.get("schema_version") != 1
        or freeze.get("scope") != "private_selected40_preprocessing_freeze"
        or freeze.get("status") != "prepared"
        or any(freeze.get(name) is not False for name in FLAGS)
    ):
        raise ValueError("whole-selection preparation has not passed")
    sources = source_paths(root, Path(str(freeze["manifest"])), Path(str(freeze["rscript"])))
    check_sources(sources, freeze["source_sha256"])
    path = prepared.parent / "integrity/receipt.local.json"
    if qc.digest(path) != freeze["integrity_receipt_sha256"]:
        raise ValueError("whole-selection integrity receipt changed")
    integrity, _ = load(path)
    if (
        integrity.get("status") != "raw_integrity_passed"
        or integrity.get("manifest_sha256") != freeze["source_sha256"]["manifest"]
        or integrity.get("source_receipt_sha256") != freeze["source_sha256"]["source_receipt"]
        or integrity.get("original_receipt_sha256") != freeze["source_sha256"]["original_receipt"]
        or integrity.get("selected_assays") != 40
        or integrity.get("selected_channels_crc_checked") != 80
    ):
        raise ValueError("whole-selection integrity scope differs")
    originals: Record = integrity
    expected: list[Record] = []
    for index, assay in enumerate(originals["assays"], 1):
        key = f"qc-{index:04d}"
        expected.append(
            {**assay, "qc_key": key, "prefix": str(prepared.parent / "inputs" / key / "sample")}
        )
    if (
        len(expected) != 40
        or freeze["assays"] != expected
        or any(
            sum(job["series"] == series for job in expected) != count
            for series, count in COUNTS.items()
        )
    ):
        raise ValueError("frozen cohort selection or global QC order differs")
    for series, pin in originals["archives"].items():
        if qc.digest(Path(str(freeze["archives"])) / f"{series}_RAW.tar") != pin["sha256"]:
            raise ValueError("frozen raw archive bytes changed")
    check_channels(expected)
    if qc.digest(prepared) != expected_prepare_sha256:
        raise ValueError("preparation changed during whole-selection validation")
    return freeze, sources


def cache_identity(freeze: Record, series: str) -> str:
    # Paths and timestamps do not change the reusable source/runtime identity.
    definition = {
        "schema_version": 1,
        "series": series,
        "source_sha256": freeze["source_sha256"],
        "runtime_fingerprint_sha256": freeze["runtime_fingerprint_sha256"],
        "environment": freeze["environment"],
        "assays": [
            {name: value for name, value in job.items() if name != "prefix"}
            for job in freeze["assays"]
            if job["series"] == series
        ],
    }
    return hashlib.sha256(canonical(definition)).hexdigest()


def validate_cache(path: Path, identity: str, jobs: list[Record]) -> Record:
    for entry in (path, *path.rglob("*")):
        if entry.is_symlink() or (entry.stat().st_mode & 0o777) != (
            0o700 if entry.is_dir() else 0o600
        ):
            raise ValueError("cohort cache contains linked or nonprivate entries")
    receipt, _ = load(path / "receipt.local.json")
    result: Record = receipt
    if (
        type(result.get("schema_version")) is not int
        or result.get("schema_version") != 1
        or result.get("scope") != "private_cohort_qc_cache"
        or result.get("series") != jobs[0]["series"]
        or result.get("cache_id") != identity
        or result.get("status") != "qc_execution_completed_pending_adjudication"
        or any(result.get(name) is not False for name in FLAGS)
        or [item["qc_key"] for item in result["assays"]] != [job["qc_key"] for job in jobs]
    ):
        raise ValueError("existing cohort cache is incomplete or differs")
    expected = {"receipt.local.json"}
    for row in result["assays"]:
        key = row["qc_key"]
        actual = qc.native_outputs(path / key)
        if (
            row.get("status") != "native_qc_completed"
            or row.get("sample_admission") is not False
            or any(row.get(name) != value for name, value in actual.items())
            or row.get("retained_outputs") != qc.retained_outputs(path / key)
            or qc.digest(path / f"{key}.log") != row["log_sha256"]
        ):
            raise ValueError("retained cohort QC bytes or outcomes differ")
        expected.update((key, f"{key}.log"))
    if {entry.name for entry in path.iterdir()} != expected:
        raise ValueError("cohort cache inventory differs")
    return result


def execute_cohort(freeze: Record, sources: dict[str, Path], series: str, cache: Path) -> Record:
    jobs = [job for job in freeze["assays"] if job["series"] == series]
    identity = cache_identity(freeze, series)
    parent = cache / series
    if parent.resolve() != parent:
        raise ValueError("linked cohort cache parent is forbidden")
    parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    final = parent / identity
    if final.exists() or final.is_symlink():
        if final.resolve() != final:
            raise ValueError("linked cohort cache is forbidden")
        result = validate_cache(final, identity, jobs)
        return {**result, "cache_path": str(final), "reused": True}
    attempt = Path(tempfile.mkdtemp(prefix=f"{identity}.attempt-", dir=parent))
    result: Record = {
        "schema_version": 1,
        "scope": "private_cohort_qc_cache",
        "status": "failed",
        **FLAGS,
        "series": series,
        "cache_id": identity,
        "assays": [],
    }
    try:
        for job in jobs:
            key = job["qc_key"]
            target = attempt / key
            target.mkdir(mode=0o700)
            log = attempt / f"{key}.log"
            row: Record = {"qc_key": key, "status": "failed", "sample_admission": False}
            result["assays"].append(row)
            started = time.monotonic()
            try:
                check_sources(sources, freeze["source_sha256"])
                check_channels([job])
                command = [
                    str(sources["rscript"]),
                    "--vanilla",
                    str(sources["native_qc"]),
                    job["prefix"],
                    str(target),
                ]
                row["command"] = command
                descriptor = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                    completed = subprocess.run(
                        command, stdout=stream, stderr=subprocess.STDOUT, timeout=1800, check=False
                    )
                row["exit_code"] = completed.returncode
                if completed.returncode != 0:
                    raise ValueError("native cohort QC invocation failed")
                check_channels([job])
                row.update(qc.native_outputs(target), status="native_qc_completed")
            except ERRORS as error:
                row["error_type"] = type(error).__name__
                row["reason"] = str(error)
            finally:
                row["elapsed_seconds"] = time.monotonic() - started
                row["retained_outputs"] = qc.retained_outputs(target)
                if log.is_file():
                    row["log_sha256"] = qc.digest(log)
        check_sources(sources, freeze["source_sha256"])
        check_channels(jobs)
        if fingerprint(sources["rscript"]) != freeze["runtime_fingerprint_sha256"]:
            raise ValueError("frozen native runtime changed during cohort execution")
        if all(row["status"] == "native_qc_completed" for row in result["assays"]):
            result["status"] = "qc_execution_completed_pending_adjudication"
    finally:
        qc.private_json(attempt / "receipt.local.json", result)
    if result["status"] == "qc_execution_completed_pending_adjudication":
        validate_cache(attempt, identity, jobs)
        # A complete cache is visible only after every output has been received.
        # rename refuses an existing nonempty cache; no cache bytes are overwritten.
        attempt.rename(final)
        attempt = final
    return {**result, "cache_path": str(attempt), "reused": False}


def run(
    root: Path,
    prepared: Path,
    cache_root: Path,
    output: Path,
    *,
    expected_prepare_sha256: str,
) -> Record:
    """Run/reuse at most two cohorts and assemble the existing private QC layout."""
    qc.execution_route()
    root = root.resolve()
    prepared = private_path(root, prepared)
    cache_root, output = private_path(root, cache_root), private_path(root, output)
    freeze, sources = read_prepared(root, prepared, expected_prepare_sha256=expected_prepare_sha256)
    if freeze["environment"] != {
        "python": platform.python_version(),
        "system": platform.system(),
        "machine": platform.machine(),
    }:
        raise ValueError("frozen orchestration runtime environment changed")
    if fingerprint(sources["rscript"]) != freeze["runtime_fingerprint_sha256"]:
        raise ValueError("frozen native runtime environment changed")
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    result: Record = {
        "schema_version": 1,
        "scope": "private_selected_hm450_qc_execution",
        "status": "failed",
        **FLAGS,
        "source_sha256": freeze["source_sha256"],
        "rscript_path": freeze["rscript"],
        "prepare_sha256": expected_prepare_sha256,
        "integrity_receipt_sha256": freeze["integrity_receipt_sha256"],
        "cohorts": [],
        "assays": [],
    }
    started = time.monotonic()
    try:
        (output / "integrity").mkdir(mode=0o700)
        copy_private(
            prepared.parent / "integrity/receipt.local.json",
            output / "integrity/receipt.local.json",
            freeze["integrity_receipt_sha256"],
        )
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = {
                series: executor.submit(execute_cohort, freeze, sources, series, cache_root)
                for series in COUNTS
            }
            for series, future in futures.items():
                try:
                    cohort = future.result()
                    result["cohorts"].append(cohort)
                    source = Path(cohort["cache_path"])
                    for row in cohort["assays"]:
                        key = row["qc_key"]
                        target = output / key
                        target.mkdir(mode=0o700)
                        for name, pin in row["retained_outputs"].items():
                            if "sha256" in pin:
                                copy_private(source / key / name, target / name, pin["sha256"])
                        if "log_sha256" in row:
                            copy_private(
                                source / f"{key}.log", output / f"{key}.log", row["log_sha256"]
                            )
                        result["assays"].append(row)
                except ERRORS as error:
                    result["cohorts"].append(
                        {
                            "series": series,
                            "status": "failed",
                            "error_type": type(error).__name__,
                            "reason": str(error),
                        }
                    )
        rows: list[Record] = result["assays"]
        rows.sort(key=lambda row: row["qc_key"])
        read_prepared(root, prepared, expected_prepare_sha256=expected_prepare_sha256)
        if fingerprint(sources["rscript"]) != freeze["runtime_fingerprint_sha256"]:
            raise ValueError("frozen native runtime changed during execution")
        if (
            len(result["cohorts"]) == 2
            and len(result["assays"]) == 40
            and all(
                row["status"] == "qc_execution_completed_pending_adjudication"
                for row in result["cohorts"]
            )
        ):
            result["status"] = "qc_execution_completed_pending_adjudication"
    except ERRORS as error:
        result["error_type"] = type(error).__name__
        result["reason"] = str(error)
    finally:
        result["elapsed_seconds"] = time.monotonic() - started
        qc.private_json(output / "receipt.local.json", result)
    return result
