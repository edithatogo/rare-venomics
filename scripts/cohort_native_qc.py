#!/usr/bin/env python3
"""Bind the received private HM450 selection to native assay-only QC calls."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import os
import shutil
import subprocess
import tarfile
import time
import zlib
from collections.abc import Iterator
from pathlib import Path, PurePosixPath
from typing import Any, TextIO, cast
from urllib.parse import urlsplit

import cohort_archive_preflight as preflight

ROOT = Path(__file__).resolve().parents[1]
Record = dict[str, Any]
NATIVE_FILES = {
    "denominator.txt",
    "sample-screen.tsv",
    "probe-qc.tsv.gz",
    "probe-exclusions.tsv",
    "references.tsv",
    "session-info.txt",
    "receipt.tsv",
}
SCREEN_THRESHOLDS = {"MU": 10.5, "OP": 11.75, "BS": 12.75, "HC": 13.25, "DP": 0.95}
DENOMINATOR = 408966
DENOMINATOR_SHA256 = "1d413041ee2bee0666b42ccb0a50c5180a305a4684f1327559796ec67e5f2366"
REFERENCE_SHA256 = {
    "HM450.address": "0c8ee2cb6305d5f4c9be1f3e31aeba432153d579cbf2349fba6e13dbe5c2fc71",
    "KYCG.HM450.Mask.20220123": "89e7956fdeaf251bddfd6b6b0d771e5546af0f0173b9d166ef345ca3daf9c8c5",
}
PROBE_COLUMNS = [
    "Probe_ID",
    "pOOBAH",
    "beta",
    "unmasked_beta",
    "M",
    "bead_or_missing_address",
    "processing_mask",
    "valid",
]
REASONS = [
    "bead_or_missing_address",
    "detection_missing",
    "detection_above_threshold",
    "processing_mask",
    "beta_missing_or_nonfinite",
    "beta_endpoint",
]


def digest(path: Path) -> str:
    if path.resolve() != path.absolute() or not path.is_file():
        raise ValueError("input or output must be a regular non-symlink file")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def private_json(path: Path, value: Record) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def retained_outputs(path: Path) -> Record:
    """Bind partial ordinary files after every attempt without following links."""
    result: Record = {}
    for entry in sorted(path.iterdir()):
        try:
            result[entry.name] = {"sha256": digest(entry), "bytes": entry.stat().st_size}
        except (OSError, ValueError) as error:
            result[entry.name] = {"unverified_entry": type(error).__name__}
    return result


def execution_route() -> None:
    """Enforce the public-job boundary; this does not approve a local route."""
    if os.environ.get("GITHUB_ACTIONS") == "true" and (
        os.environ.get("GITHUB_REF") != "refs/heads/main"
        or os.environ.get("RUNNER_ENVIRONMENT") != "self-hosted"
        or os.environ.get("GITHUB_EVENT_NAME") not in {"workflow_dispatch", "push"}
    ):
        raise ValueError("private cohort QC cannot run on a public hosted or PR job")


def materialize(manifest: Record, integrity: Record, archives: Path, output: Path) -> list[Record]:
    """Copy only preflight-bound channels to fixed private paths, never TAR paths."""
    selected = {
        (row["dataset_accession"], row["assay_accession"]): row
        for row in manifest["samples"]
        if row["status"] == "held_candidate"
    }
    jobs: list[Record] = []
    expected: dict[str, dict[str, tuple[Path, str]]] = {s: {} for s in preflight.SERIES}
    for index, entry in enumerate(integrity["assays"], 1):
        row = selected[(entry["series"], entry["assay"])]
        key = f"qc-{index:04d}"
        directory = output / key
        directory.mkdir(mode=0o700)
        prefix = directory / "sample"
        jobs.append(
            {
                "qc_key": key,
                "series": entry["series"],
                "assay": entry["assay"],
                "prefix": str(prefix),
                "green_sha256": entry["green_sha256"],
                "red_sha256": entry["red_sha256"],
            }
        )
        for url in cast(list[str], row["idat_urls"]):
            name = PurePosixPath(urlsplit(url).path).name
            channel = "Grn" if name.endswith("_Grn.idat.gz") else "Red"
            expected[entry["series"]][name] = (
                directory / f"sample_{channel}.idat",
                entry["green_sha256" if channel == "Grn" else "red_sha256"],
            )
    for series, wanted in expected.items():
        archive = archives / f"{series}_RAW.tar"
        if digest(archive) != integrity["archives"][series]["sha256"]:
            raise ValueError("archive changed after preflight")
        found: set[str] = set()
        with tarfile.open(archive, "r:") as tar:
            for member in tar:
                name = PurePosixPath(member.name).name
                if name not in wanted:
                    continue
                if not member.isfile() or name in found:
                    raise ValueError("selected member changed after preflight")
                source = tar.extractfile(member)
                if source is None:
                    raise ValueError("selected member is unreadable")
                path, expected_hash = wanted[name]
                descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                size = 0
                with (
                    source,
                    gzip.GzipFile(fileobj=source) as data,
                    os.fdopen(descriptor, "wb") as dest,
                ):
                    while chunk := data.read(1024 * 1024):
                        size += len(chunk)
                        if size > preflight.MAX_IDAT:
                            raise ValueError("selected IDAT exceeds preflight size bound")
                        dest.write(chunk)
                if digest(path) != expected_hash:
                    raise ValueError("materialized channel differs from preflight")
                found.add(name)
        if found != wanted.keys() or digest(archive) != integrity["archives"][series]["sha256"]:
            raise ValueError("selected inventory or archive changed during materialization")
    return jobs


def tsv_rows(stream: TextIO, header: list[str]) -> Iterator[list[str]]:
    rows = csv.reader(stream, delimiter="\t", strict=True)
    if next(rows, None) != header:
        raise ValueError("native table header differs")
    for row in rows:
        if len(row) != len(header):
            raise ValueError("native table row differs")
        yield row


def native_number(value: str) -> float | None:
    if value == "NA":
        return None
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("native numeric value is not finite or literal NA")
    return number


def native_boolean(value: str) -> bool:
    if value not in {"TRUE", "FALSE"}:
        raise ValueError("native boolean value differs")
    return value == "TRUE"


def probe_outputs(path: Path) -> tuple[int, int]:
    """Receive every serialized named row and the producer's existing invariants."""
    marginal = [0] * len(REASONS)
    exclusive = [0] * (len(REASONS) + 1)
    count = valid_count = 0
    previous = ""
    with (
        (path / "denominator.txt").open(encoding="utf-8", newline="") as denominator,
        gzip.open(path / "probe-qc.tsv.gz", "rt", encoding="utf-8", newline="") as probes,
    ):
        # Strict zip exhausts the gzip trailer/CRC and rejects either cardinality mismatch.
        for line, row in zip(denominator, tsv_rows(probes, PROBE_COLUMNS), strict=True):
            identity = line.removesuffix("\n")
            if not identity or identity <= previous or row[0] != identity:
                raise ValueError("native probe identity or order differs")
            previous = identity
            p, beta, underlying, m_value = [native_number(value) for value in row[1:5]]
            bead, mask, valid = [native_boolean(value) for value in row[5:]]
            if any(value is not None and not 0 <= value <= 1 for value in (p, beta, underlying)):
                raise ValueError("native p or beta domain differs")
            if (
                (bead and not mask)
                or (mask and beta is not None)
                or (not mask and beta != underlying)
            ):
                raise ValueError("native bead, processing mask or beta consistency differs")
            expected_valid = (
                beta is not None
                and 0 < beta < 1
                and p is not None
                and 0 <= p <= 0.05
                and not bead
                and not mask
            )
            bad = [
                bead,
                p is None,
                p is not None and p > 0.05,
                mask,
                underlying is None,
                underlying is not None and underlying in {0, 1},
            ]
            if valid != expected_valid or valid != (not any(bad)) or (m_value is not None) != valid:
                raise ValueError("native validity, M missingness or reasons differ")
            for index, flagged in enumerate(bad):
                marginal[index] += flagged
            exclusive[
                next((index for index, flagged in enumerate(bad) if flagged), len(REASONS))
            ] += 1
            valid_count += valid
            count += 1
    if count != DENOMINATOR:
        raise ValueError("native probe count differs")
    with (path / "probe-exclusions.tsv").open(encoding="utf-8", newline="") as stream:
        for index, (reason, row) in enumerate(
            zip(
                [*REASONS, "valid"],
                tsv_rows(stream, ["reason", "marginal", "exclusive"]),
                strict=True,
            )
        ):
            expected_marginal = marginal[index] if index < len(REASONS) else valid_count
            if row[0] != reason or [int(value) for value in row[1:]] != [
                expected_marginal,
                exclusive[index],
            ]:
                raise ValueError("native exclusion identity or counts differ")
    return valid_count, count - valid_count


def read_sample_screen(path: Path) -> list[Record]:
    """Receive the complete ordered native five-metric assay-only screen."""
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        if reader.fieldnames != ["metric", "value", "reference_threshold", "flagged"]:
            raise ValueError("native sample-screen header differs")
        screen = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in screen):
        raise ValueError("native sample-screen row differs")
    if [row["metric"] for row in screen] != list(SCREEN_THRESHOLDS):
        raise ValueError("native sample-screen identity differs")
    for row in screen:
        value = float(row["value"])
        threshold = SCREEN_THRESHOLDS[row["metric"]]
        if (
            not math.isfinite(value)
            or float(row["reference_threshold"]) != threshold
            or row["flagged"] != ("TRUE" if value <= threshold else "FALSE")
            or (row["metric"] == "DP" and not 0 <= value <= 1)
        ):
            raise ValueError("native sample-screen domain or rule differs")
    return screen


def native_outputs(path: Path) -> Record:
    if {p.name for p in path.iterdir()} != NATIVE_FILES:
        raise ValueError("native output inventory differs")
    hashes = {name: digest(path / name) for name in sorted(NATIVE_FILES)}
    if hashes["denominator.txt"] != DENOMINATOR_SHA256:
        raise ValueError("native fixed denominator identity differs")
    with (path / "references.tsv").open(encoding="utf-8", newline="") as stream:
        expected_references = [*REFERENCE_SHA256.items(), ("eligible_ids", DENOMINATOR_SHA256)]
        for expected_reference, row in zip(
            expected_references, tsv_rows(stream, ["reference", "sha256"]), strict=True
        ):
            if row != list(expected_reference):
                raise ValueError("native reference identity differs")
    if not (path / "session-info.txt").read_text(encoding="utf-8").strip():
        raise ValueError("native R session identity is empty")
    with (path / "receipt.tsv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t", strict=True)
        if reader.fieldnames != ["key", "value"]:
            raise ValueError("native receipt header differs")
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("native receipt row differs")
    values = {row["key"]: row["value"] for row in rows}
    expected = {
        "scope": "assay_only_qc_no_inference",
        "status": "native_qc_completed",
        "scientific_admission": "false",
        "sample_admission": "false",
        "n1_frozen": "false",
        "disease_effects_fitted": "false",
        "fixed_denominator": str(DENOMINATOR),
    }
    required = set(expected) | {"valid_measurements", "invalid_measurements", "flagged_metrics"}
    if (
        len(values) != len(rows)
        or values.keys() != required
        or any(values.get(k) != v for k, v in expected.items())
    ):
        raise ValueError("native receipt scope or acceptance differs")
    valid = int(values["valid_measurements"])
    invalid = int(values["invalid_measurements"])
    if valid < 0 or invalid < 0 or valid + invalid != DENOMINATOR:
        raise ValueError("native measurement counts differ")
    screen = read_sample_screen(path / "sample-screen.tsv")
    flags = sum(row["flagged"] == "TRUE" for row in screen)
    if int(values["flagged_metrics"]) != flags:
        raise ValueError("native flag count differs")
    if probe_outputs(path) != (valid, invalid):
        raise ValueError("native receipt and serialized measurement counts differ")
    if hashes != {name: digest(path / name) for name in sorted(NATIVE_FILES)}:
        raise ValueError("native outputs changed during validation")
    return {
        "output_sha256": hashes,
        "flagged_metrics": flags,
        "valid_measurements": valid,
        "invalid_measurements": invalid,
    }


def run(
    root: Path, manifest: Path, archives: Path, output: Path, rscript: str = "Rscript"
) -> Record:
    execution_route()
    runtime = shutil.which(rscript)
    if runtime is None:
        raise ValueError("qualified native Rscript is unavailable")
    root, output = root.resolve(), output.absolute()
    if output.resolve() != output or not output.is_relative_to(root / "data" / "silver"):
        raise ValueError("private output must be below ignored data/silver without symlinks")
    if output == root / "data" / "silver":
        raise ValueError("a new private run directory is required")
    native = root / "scripts" / "native_cohort_qc.R"
    source_paths = {
        "manifest": manifest,
        "source_receipt": root / "research/qualification/t01-cohort-resolution-2026-12-08.json",
        "original_receipt": root / "research/qualification/initial-source-receipt.json",
        "native_qc": native,
        "binding": Path(__file__),
        "archive_preflight": Path(preflight.__file__),
        "rscript": Path(runtime).resolve(),
    }
    pins = {name: digest(path) for name, path in source_paths.items()}
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    receipt: Record = {
        "schema_version": 1,
        "scope": "private_selected_hm450_qc_execution",
        "status": "failed",
        "scientific_admission": False,
        "sample_admission": False,
        "n1_frozen": False,
        "disease_effects_fitted": False,
        "source_sha256": pins,
        "rscript_path": str(Path(runtime).resolve()),
        "assays": [],
    }
    started = time.monotonic()
    try:
        preflight.run(root, manifest, archives, output / "integrity")
        integrity_path = output / "integrity" / "receipt.local.json"
        integrity = cast(Record, json.loads(integrity_path.read_text()))
        receipt["integrity_receipt_sha256"] = digest(integrity_path)
        if integrity["status"] != "raw_integrity_passed":
            receipt["status"] = "duplicate_review_required"
            return receipt
        if pins["manifest"] != integrity["manifest_sha256"]:
            raise ValueError("manifest changed during preflight")
        inputs = output / "inputs"
        inputs.mkdir(mode=0o700)
        jobs = materialize(
            cast(Record, json.loads(manifest.read_text())), integrity, archives, inputs
        )
        private_json(
            output / "selection.local.json", {"manifest_sha256": pins["manifest"], "assays": jobs}
        )
        for job in jobs:
            target = output / job["qc_key"]
            target.mkdir(mode=0o700)
            command = [runtime, "--vanilla", str(native), job["prefix"], str(target)]
            log = output / f"{job['qc_key']}.log"
            result: Record = {
                "qc_key": job["qc_key"],
                "command": command,
                "status": "failed",
                "sample_admission": False,
            }
            attempt_started = time.monotonic()
            try:
                if any(digest(path) != pins[name] for name, path in source_paths.items()):
                    raise ValueError("bound source changed before native execution")
                descriptor = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                    completed = subprocess.run(
                        command, stdout=stream, stderr=subprocess.STDOUT, timeout=1800, check=False
                    )
                result["exit_code"] = completed.returncode
                if completed.returncode != 0:
                    raise ValueError("native QC invocation failed")
                result.update(native_outputs(target), status="native_qc_completed")
            except (
                OSError,
                EOFError,
                ValueError,
                KeyError,
                csv.Error,
                zlib.error,
                subprocess.TimeoutExpired,
            ) as error:
                result["error_type"] = type(error).__name__
            except BaseException as error:
                result["error_type"] = type(error).__name__
                raise
            finally:
                result["elapsed_seconds"] = time.monotonic() - attempt_started
                result["retained_outputs"] = retained_outputs(target)
                if log.is_file():
                    result["log_sha256"] = digest(log)
                receipt["assays"].append(result)
        for job in jobs:
            for channel, key in (("Grn", "green_sha256"), ("Red", "red_sha256")):
                if digest(Path(job["prefix"] + f"_{channel}.idat")) != job[key]:
                    raise ValueError("materialized channel changed during native execution")
        for series, pin in integrity["archives"].items():
            if digest(archives / f"{series}_RAW.tar") != pin["sha256"]:
                raise ValueError("original archive changed during native execution")
        if any(digest(path) != pins[name] for name, path in source_paths.items()):
            raise ValueError("bound source changed during native execution")
        if all(row["status"] == "native_qc_completed" for row in receipt["assays"]):
            receipt["status"] = "qc_execution_completed_pending_adjudication"
    except (OSError, EOFError, ValueError, KeyError, tarfile.TarError) as error:
        receipt["error_type"] = type(error).__name__
    finally:
        receipt["elapsed_seconds"] = time.monotonic() - started
        private_json(output / "receipt.local.json", receipt)
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--archive-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rscript", default="Rscript")
    args = parser.parse_args()
    result = run(ROOT, args.manifest, args.archive_dir, args.out, args.rscript)
    raise SystemExit(0 if result["status"] == "qc_execution_completed_pending_adjudication" else 1)


if __name__ == "__main__":
    main()
