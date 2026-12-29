#!/usr/bin/env python3
"""Replay a fixed public technical family. Retain aggregate evidence only.

The caller supplies the qualified serial R runtime, unchanged original R
sources, clean pinned SeSAMe/YAME checkout, corrected C adapter and Rust release
exporter. All raw and per-probe files remain in a runner-temporary directory.
This is a numerical qualification attempt, not scientific or rollout admission.
"""

from __future__ import annotations

import argparse
import csv
import errno
import hashlib
import json
import os
import resource
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any, BinaryIO

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import acquisition_batch as acquisition  # noqa: E402
import epic_reference as epic  # noqa: E402
import performance_profile as profiling  # noqa: E402
import qualify_technical_arrays as receiver  # noqa: E402
from qualify_limma import digest, read_object, require  # noqa: E402
from qualify_preprocessing import Q_TRACKS, check_source, checked_file  # noqa: E402

Record = dict[str, Any]
WALL_SECONDS = 24 * 60
COMMAND_SECONDS = 900
DOWNLOAD_SECONDS = 120
DOWNLOAD_ATTEMPTS = 3
DOWNLOAD_RETRY_DELAYS = (1, 2)
DOWNLOAD_MAX_BYTES = 20_000_000
IDENTITY_CHUNK_BYTES = 64 * 1024
PARENT_MEMORY = 512 * 1024 * 1024
CHILD_MEMORY = 3584 * 1024 * 1024
R_DRIVER = ROOT / "scripts/tests/technical_array_reference.R"
R_DRIVER_SHA256 = "0a6ba8e20ca8998e1717f30fac21e4ed362ba23dfdd9da7944fa6f2cced1af80"
STAGES = ("raw", "Q", "QC", "QCD", "QCDP", "QCDPB")


HM450_REFERENCE = ROOT / "research/qualification/t07-reference-2026-11-23/reference-evidence.json"
HM450_RAW = ROOT / "research/contracts/sesame-hm450-raw-q-v1.json"
HM450_STAGES = ROOT / "research/contracts/sesame-hm450-stages-v1.json"
HM450_SHA256 = "b09ca98e2a85a89a701cd600bb85c3799fd99e6f67dfc5126144683092375a99"


def technical_family(contract: Record, *, hm450: bool) -> tuple[Record, Record, Record]:
    """Bind the extra technical pair without extending the frozen EPIC family."""
    if not hm450:
        return (
            contract["platforms"],
            epic.load_contract(epic.CONTRACT)["platforms"],
            read_object(receiver.EVIDENCE / "platform-fixture-source-audit.json"),
        )
    require(digest(HM450_STAGES) == HM450_SHA256, "HM450 stage contract drift")
    supplement: Record = read_object(HM450_STAGES)
    require(digest(HM450_RAW) == supplement["raw_q_sha256"], "HM450 raw/Q source drift")
    require(
        digest(HM450_REFERENCE) == supplement["reference_evidence_sha256"],
        "HM450 earlier reference drift",
    )
    raw: Record = read_object(HM450_RAW)
    mask = supplement["mask"]
    require(
        raw["source_revision"] == contract["source_revision"]
        and raw["yame_revision"] == contract["yame_revision"]
        and raw["reference"]["r_source_revision"] == contract["r_source_revision"]
        and raw["annotation_revision"] == epic.REVISION
        and raw["ordered_probe_ids_sha256"] == mask["ordered_full_ids_sha256"]
        and raw["probe_count"] == mask["rows"] == 486427
        and raw["q_tracks"] == Q_TRACKS
        and raw["minimum_beads"] == 0,
        "HM450 reference differs from reviewed scope",
    )
    assets = {}
    for kind, suffix in epic.ASSETS.items():
        filename = f"HM450.{suffix}"
        path = f"HM450/{filename}"
        pin = raw["inputs"]["assets/" + path]
        require(pin["url"] == epic.BASE_URL + path, "HM450 annotation origin differs")
        assets[kind] = {
            **pin,
            "path": path,
            "git_blob": supplement["annotation_blob_ids"][filename],
        }
    objects = {}
    selection = []
    for channel in ("Grn", "Red"):
        name = f"{raw['sample']}_{channel}.idat"
        pin = raw["inputs"]["idats/HM450/" + name]
        objects[name] = pin
        selection.append(
            {
                "platform": "HM450",
                "name": name,
                "url": pin["url"],
                "channel": channel,
                "source_listed_bytes": pin["bytes"],
            }
        )
    spec = {
        "barcode": raw["sample"].split("_", 1)[0],
        "rows": mask["rows"],
        "raw_objects": objects,
        "assets": {**assets, "quality": mask["quality"]},
    }
    audit = {
        "selection": selection,
        "stage_mask_track_inputs": [mask],
        "raw_rehosting_authorised": supplement["raw_rehosting_authorised"],
    }
    return {"HM450": spec}, {"HM450": assets}, audit


def hm450_history(summary: list[dict[str, str]]) -> bool:
    """Check the independent, unthresholded raw/Q and final beta counts."""
    prior: Record = read_object(HM450_REFERENCE)
    raw = prior["raw_q"]
    counts = raw["missing"]
    anchors = {
        "raw": {
            "methylated_na": counts["M_signal"],
            "unmethylated_na": counts["U_signal"],
            "beta_na": counts["raw_beta"],
        },
        "Q": {"masked": raw["q_masked"], "beta_na": counts["q_beta"]},
        "QCDPB": {"beta_na": prior["qcdpb_internal"]["reference_missing"]},
    }
    return [row.get("stage") for row in summary] == list(STAGES) and all(
        row.get("probes") == str(raw["rows"])
        and all(row.get(k) == str(v) for k, v in anchors.get(row["stage"], {}).items())
        for row in summary
    )


def wall_expired(_signum: int, _frame: object) -> None:
    raise TimeoutError("technical replay wall budget exhausted")


def child_limits() -> None:
    resource.setrlimit(resource.RLIMIT_AS, (CHILD_MEMORY, CHILD_MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (COMMAND_SECONDS, COMMAND_SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


@contextmanager
def command_log(row: Record, key: str, path: Path) -> Iterator[BinaryIO]:
    """Stream the created file descriptor, even if its path was replaced."""
    with path.open("x+b") as stream:
        try:
            yield stream
        finally:
            try:
                stream.seek(0)
                size = os.fstat(stream.fileno()).st_size
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
                require(size == os.fstat(stream.fileno()).st_size, "command log size changed")
                row[key] = {"bytes": size, "sha256": checksum}
            except (OSError, MemoryError, ValueError) as error:
                row.setdefault("output_accounting_errors", {})[key] = type(error).__name__


def child_snapshot(usage: resource.struct_rusage) -> Record:
    """Validate the distinct units in a serial RUSAGE_CHILDREN snapshot."""
    times = {"user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime}
    counts = {
        "filesystem_input_operations": usage.ru_inblock,
        "filesystem_output_operations": usage.ru_oublock,
        "lifetime_max_rss_kib_linux": usage.ru_maxrss,
    }
    if any(type(v) is not float for v in times.values()) or any(
        type(v) is not int or v >= 2**64 for v in counts.values()
    ):
        raise ValueError("invalid waited-child resource type")
    return {**times, **counts}


def run_command(
    argv: list[str],
    work: Path,
    stdout: Path,
    evidence: list[Record],
    role: str,
    deadline: float,
    profile_environment: dict[str, str] | None = None,
    *,
    instrumented: bool = False,
) -> None:
    """Run one bounded producer; capture logs privately and retain only hashes."""
    remaining = deadline - time.monotonic()
    require(remaining > 0, "technical replay wall budget exhausted")
    timeout = min(COMMAND_SECONDS, remaining)
    stderr = stdout.with_suffix(stdout.suffix + ".stderr")
    row: Record = {
        "role": role,
        "command_index": len(evidence),
        "parent_pid": os.getpid(),
        "child_pid": None,
        "resource_observation": None,
        "executable_sha256": digest(Path(argv[0])),
        "timeout_seconds": timeout,
        "status": "failed",
        "returncode": None,
    }
    evidence.append(row)
    environment = {
        **os.environ,
        "LC_ALL": "C",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "RAYON_NUM_THREADS": "1",
        "YAME_DATA_HOME": str(work / "no-network-assets"),
    }
    if profile_environment is not None:
        environment.update(profile_environment)
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    ended = None
    process: subprocess.Popen[bytes] | None = None
    try:
        with (
            command_log(row, "stdout", stdout) as out,
            command_log(row, "stderr", stderr) as err,
        ):
            process = subprocess.Popen(
                argv,
                cwd=work,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                env=environment,
                start_new_session=True,
                preexec_fn=child_limits,
            )
            try:
                row["child_pid"] = process.pid
                code = process.wait(timeout=timeout)
            except BaseException:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                raise
            finally:
                ended = time.monotonic()
        require(code == 0, f"producer failed: {role}")
    except (subprocess.TimeoutExpired, TimeoutError):
        row["status"] = "timeout"
        raise
    finally:
        if ended is None:
            ended = time.monotonic()
        row["elapsed_seconds"] = round(ended - started, 6)
        if process is not None and process.returncode is not None:
            row["returncode"] = process.returncode
            try:
                after_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
                delta = profiling.counter_delta(
                    child_snapshot(before_usage), child_snapshot(after_usage)
                )
                row["resource_observation"] = {
                    "children_lifetime_max_rss_kib_linux": delta.pop("lifetime_max_rss_kib_linux"),
                    **delta,
                    "scope": "Serial waited-child counters. RSS is a lifetime high-water mark in KiB.",
                    "instrumented": instrumented or profile_environment is not None,
                    "performance_acceptance": False,
                }
            except (OSError, ValueError) as accounting_error:
                row["accounting_error_type"] = type(accounting_error).__name__
    # Existing exceptions (including timeout and a nonzero exit) take precedence.
    require(row["resource_observation"] is not None, "child accounting failed")
    require("output_accounting_errors" not in row, "output accounting failed")
    row["status"] = "passed"


def source_bindings(args: argparse.Namespace, contract: Record) -> dict[str, str]:
    check_source(args.native_source, contract)
    manifest = read_object(ROOT / contract["r_source_manifest"])
    require(manifest["source_revision"] == contract["r_source_revision"], "R source drift")
    require(len(manifest["sources"]) == 10, "complete original R source set required")
    result = {
        "R_driver": digest(R_DRIVER),
        "receiver": digest(Path(receiver.__file__)),
        "helper": digest(Path(__file__)),
        "rscript": digest(args.rscript),
        "c_adapter": digest(args.c_adapter),
        "rust_adapter": digest(args.rust_adapter),
        "yame": digest(args.native_source / "YAME/yame"),
    }
    require(result["R_driver"] == R_DRIVER_SHA256, "original R adapter changed")
    for pin in manifest["sources"]:
        result["R/" + pin["name"]] = checked_file(args.r_source / pin["name"], pin)
    library = Path(os.environ["R_LIBS_USER"]).resolve(strict=True)
    runtime = args.rscript.parent.parent / "lib/R/lib/libR.so"
    for name, path in (
        ("libR", runtime),
        ("serial_preprocessCore", library / "preprocessCore/libs/preprocessCore.so"),
    ):
        require(path.is_file(), f"missing runtime library: {name}")
        result[name] = digest(path)
    return result


def retryable_transport_error(error: OSError | ValueError) -> bool:
    """Retry only transient transport failures, never changed response identities."""
    if isinstance(error, urllib.error.HTTPError):
        return error.code in {408, 429, 500, 502, 503, 504}
    reason = error.reason if isinstance(error, urllib.error.URLError) else error
    return isinstance(reason, (TimeoutError, ConnectionError)) or (
        isinstance(reason, OSError)
        and reason.errno
        in {
            errno.ECONNREFUSED,
            errno.ECONNRESET,
            errno.ETIMEDOUT,
            errno.EHOSTUNREACH,
            errno.ENETUNREACH,
            socket.EAI_AGAIN,
        }
    )


def transfer_error_record(error: OSError | ValueError) -> Record:
    """Retain bounded classifications, never response bodies or arbitrary error text."""
    reason = error.reason if isinstance(error, urllib.error.URLError) else error
    return {
        "error_type": type(error).__name__,
        "reason_type": type(reason).__name__,
        "errno": reason.errno if isinstance(reason, OSError) else None,
        "http_status": error.code if isinstance(error, urllib.error.HTTPError) else None,
    }


def download_parent(target: Path, stack: ExitStack) -> tuple[int, str]:
    """Anchor every directory component without following any symlink."""
    parts = target.absolute().parts
    require(1 < len(parts) <= 64 and ".." not in parts, "unsafe input ancestry")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(parts[0], flags)
    stack.callback(os.close, directory)
    for part in parts[1:-1]:
        directory = os.open(part, flags, dir_fd=directory)
        stack.callback(os.close, directory)
    return directory, parts[-1]


def record_downloaded_identity(target: Path, record: Record, maximum_bytes: int) -> bool:
    """Hash only a bounded regular file opened through symlink-free descriptors."""
    record["identity_status"] = "unavailable"
    record.pop("observed_sha256", None)
    try:
        require(
            type(maximum_bytes) is int and 0 < maximum_bytes <= DOWNLOAD_MAX_BYTES,
            "invalid identity capture bound",
        )
        with ExitStack() as stack:
            directory, name = download_parent(target, stack)
            descriptor = os.open(
                name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory
            )
            stack.callback(os.close, descriptor)
            before = os.fstat(descriptor)
            require(stat.S_ISREG(before.st_mode), "nonregular identity target")
            require(before.st_nlink == 1, "identity target is not a dedicated file")
            record["observed_bytes"] = before.st_size
            require(before.st_size <= maximum_bytes, "identity target exceeds byte bound")
            checksum = hashlib.sha256()
            total = 0
            while chunk := os.read(
                descriptor, min(IDENTITY_CHUNK_BYTES, maximum_bytes - total + 1)
            ):
                total += len(chunk)
                require(total <= maximum_bytes, "identity stream exceeds byte bound")
                checksum.update(chunk)
            after = os.fstat(descriptor)
            require(
                total == before.st_size == after.st_size
                and before.st_mtime_ns == after.st_mtime_ns
                and before.st_ctime_ns == after.st_ctime_ns,
                "identity target changed during capture",
            )
            observed = checksum.hexdigest()
        record["observed_sha256"] = observed
        record["identity_status"] = "available"
        return True
    except TimeoutError:
        # Preserve the enclosing replay timer's interruption.
        raise
    except Exception as error:
        record["identity_error_type"] = type(error).__name__
        record["identity_errno"] = error.errno if isinstance(error, OSError) else None
        return False


def remove_download_partial(target: Path, record: Record) -> bool:
    """Remove the final entry without following either it or linked ancestors."""
    try:
        with ExitStack() as stack:
            directory, name = download_parent(target, stack)
            os.unlink(name, dir_fd=directory)
        record["cleanup_status"] = "removed"
        return True
    except FileNotFoundError:
        record["cleanup_status"] = "absent"
        return True
    except TimeoutError:
        raise
    except Exception as error:
        record["cleanup_status"] = "failed"
        record["cleanup_error_type"] = type(error).__name__
        record["cleanup_errno"] = error.errno if isinstance(error, OSError) else None
        return False


def close_transport_response(error: OSError | ValueError | None, record: Record) -> None:
    if isinstance(error, urllib.error.HTTPError):
        try:
            error.close()
            record["response_close_status"] = "closed"
        except TimeoutError:
            raise
        except Exception as close_error:
            record["response_close_status"] = "failed"
            record["response_close_error_type"] = type(close_error).__name__


def download_with_receipt(
    source: acquisition.Source,
    target: Path,
    batch: acquisition.Batch,
    pin: Record,
    evidence: list[Record],
    deadline: float,
) -> None:
    """Share a retry/acceptance budget; the outer replay timer interrupts blocking I/O."""
    require(not target.exists(), "raw input target must be new")
    require(
        source.expected_bytes == pin["bytes"] and source.expected_sha256 == pin["sha256"],
        "download source and immutable pin differ",
    )
    started = time.monotonic()
    transfer_deadline = min(deadline, started + batch.limits["timeout_seconds"])
    attempts: list[Record] = []
    reference = batch.adapter == "pinned-original-source"
    row: Record = {
        "kind": "reference" if reference else "raw",
        "name": source.name,
        "source_url": source.url,
        "expected_bytes": pin["bytes"],
        "expected_sha256": pin["sha256"],
        "status": "failed",
        "attempts": attempts,
        "mirror_used": reference and source.url != pin["url"],
    }
    evidence.append(row)
    try:
        for index in range(DOWNLOAD_ATTEMPTS):
            remaining = transfer_deadline - time.monotonic()
            if remaining < 1:
                row["failure_reason"] = "download_budget_exhausted"
                raise TimeoutError("technical input download budget exhausted")
            timeout = min(DOWNLOAD_SECONDS, int(remaining))
            bounded = replace(
                batch,
                sources=(source,),
                limits={**batch.limits, "timeout_seconds": timeout, "retries": 0},
            )
            attempt: Record = {
                "number": index + 1,
                "timeout_seconds": timeout,
                "status": "failed",
            }
            attempts.append(attempt)
            attempt_started = time.monotonic()
            failure: OSError | ValueError | None = None
            capture_attempted = False
            cleanup_ok = True
            try:
                acquisition.download(source, target, bounded)
                capture_attempted = True
                require(
                    record_downloaded_identity(target, attempt, pin["bytes"]),
                    "download identity capture unavailable",
                )
                require(
                    attempt["observed_bytes"] == pin["bytes"]
                    and attempt["observed_sha256"] == pin["sha256"],
                    "download identity differs from immutable pin",
                )
                require(time.monotonic() < transfer_deadline, "download deadline exceeded")
                attempt["status"] = "passed"
            except Exception as error:
                # The common downloader closes HTTP errors before returning.
                # A failure during close chains the original HTTP status.
                prior = error.__context__
                if isinstance(prior, urllib.error.HTTPError) and not isinstance(
                    error, urllib.error.HTTPError
                ):
                    failure = prior
                    attempt.update(
                        response_close_status="failed",
                        response_close_error_type=type(error).__name__,
                    )
                elif isinstance(error, (OSError, ValueError)):
                    failure = error
                else:
                    raise
                attempt.update(transfer_error_record(failure))
                attempt["retryable"] = retryable_transport_error(failure)
                if (
                    reference
                    and isinstance(failure, urllib.error.HTTPError)
                    and (failure.headers or {}).get("Retry-After") is not None
                ):
                    attempt.update(retryable=False, retry_stopped="provider_retry_after")
            finally:
                attempt["elapsed_seconds"] = round(time.monotonic() - attempt_started, 6)
                try:
                    if not capture_attempted:
                        record_downloaded_identity(target, attempt, pin["bytes"])
                finally:
                    try:
                        if attempt.get("response_close_status") != "failed":
                            close_transport_response(failure, attempt)
                    finally:
                        if attempt["status"] != "passed":
                            cleanup_ok = remove_download_partial(target, attempt)
            if failure is None:
                row["status"] = "passed"
                return
            if not cleanup_ok:
                attempt["retry_stopped"] = "partial_cleanup_failed"
                raise failure
            if attempt.get("response_close_status") == "failed":
                attempt["retry_stopped"] = "response_close_failed"
                raise failure
            if not attempt["retryable"] or index + 1 == DOWNLOAD_ATTEMPTS:
                raise failure
            delay = DOWNLOAD_RETRY_DELAYS[index]
            if time.monotonic() + delay + 1 >= transfer_deadline:
                row["failure_reason"] = "download_budget_exhausted"
                raise failure
            attempt["retry_delay_seconds"] = delay
            time.sleep(delay)
    finally:
        row["elapsed_seconds"] = round(time.monotonic() - started, 6)


R_SOURCES = ROOT / "research/qualification/t07-reference-2026-11-23/reference-sources.json"
R_INTAKE = (
    ROOT
    / "research/qualification/rare-disease-foundations-2026-12-14/technical-array-comparison/r-source-intake.json"
)
R_SOURCES_SHA256 = "e32fd18e262f821380a681b0a078dce1d0ac3394555e937706b9178b27cb903b"
R_INTAKE_SHA256 = "f6cf231bd3ed7ab0e4195c6bbdb2889e8f733ce8a792991f7aafdb1ad00ca8b1"


def pinned_r_sources() -> list[Record]:
    """Load the fixed ten R scripts and the serial preprocessCore archive."""
    require(
        digest(R_SOURCES) == R_SOURCES_SHA256 and digest(R_INTAKE) == R_INTAKE_SHA256,
        "R source inventory differs",
    )
    original: Record = read_object(R_SOURCES)
    intake: Record = read_object(R_INTAKE)
    files: list[Record] = intake["files"]
    require(
        intake["source_revision"]
        == original["source_revision"]
        == "8b1fcfaed89b28e0def8b031a81611a0a770053c"
        and files[:10] == original["sources"]
        and len(files) == len({v["name"] for v in files}) == 11
        and all(Path(v["name"]).name == v["name"] for v in files),
        "expected eleven R sources",
    )
    return files


def check_r_sources(root: Path, receipt: Path) -> None:
    """Check the complete inventory against its pins before checking local files."""
    pins = pinned_r_sources()
    require(
        read_object(receipt) == {pin["name"]: pin["sha256"] for pin in pins},
        "incomplete R source receipt",
    )
    for pin in pins:
        checked_file(root / pin["name"], pin)


def receive_r_sources(root: Path, evidence: Path) -> None:
    """Run in a separate setup process. Retain attempts even if an input fails."""
    sources = evidence / "source-hashes.json"
    journal = evidence / "source-transfers.json"
    require(
        not any(p.exists() or p.is_symlink() for p in (sources, journal)),
        "occupied R source evidence",
    )
    transfers: list[Record] = []
    received: dict[str, str] = {}
    for pin in pinned_r_sources():
        name = pin["name"]
        url = pin["url"]
        if name == "preprocessCore_1.72.0.tar.gz":
            # The original endpoint redirects. Use the same reviewed bytes directly.
            url = "https://ftp.gwdg.de/pub/misc/bioconductor/packages/3.22/bioc/src/contrib/preprocessCore_1.72.0.tar.gz"
        source = acquisition.Source("sesame-reference", name, url, pin["bytes"], pin["sha256"])
        batch = acquisition.Batch(
            "sesame-repair",
            "pinned-original-source",
            str(R_INTAKE.relative_to(ROOT)),
            R_SOURCES_SHA256,
            R_INTAKE_SHA256,
            (source,),
            {"max_object_bytes": 150000, "timeout_seconds": DOWNLOAD_SECONDS, "retries": 0},
        )
        target = root / name
        previous = signal.signal(signal.SIGALRM, wall_expired)
        try:
            signal.alarm(DOWNLOAD_SECONDS)
            download_with_receipt(
                source, target, batch, pin, transfers, time.monotonic() + DOWNLOAD_SECONDS
            )
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
            journal.write_text(json.dumps(transfers, indent=2) + "\n")
        received[name] = checked_file(target, pin)
    with sources.open("x") as handle:
        handle.write(json.dumps(received, indent=2) + "\n")


def download_inputs(
    name: str,
    spec: Record,
    audit: Record,
    platform_pin: Record,
    work: Path,
    evidence: list[Record],
    deadline: float,
) -> tuple[dict[str, Path], dict[str, Record]]:
    paths: dict[str, Path] = {}
    pins: dict[str, Record] = {}
    selected = [item for item in audit["selection"] if item["platform"] == name]
    require(len(selected) == 2, "exact frozen paired source selection required")
    hm450 = name == "HM450"
    batch = acquisition.Batch(
        batch_id="frozen-hm450-technical-replay" if hm450 else "frozen-gm12878-technical-replay",
        adapter="public-idat",
        ledger=HM450_RAW.name if hm450 else "platform-fixture-source-audit.json",
        batch_sha256=HM450_SHA256 if hm450 else receiver.CONTRACT_SHA256,
        ledger_sha256=contract_audit_hash(audit, hm450=hm450),
        sources=(),
        limits={
            "max_object_bytes": DOWNLOAD_MAX_BYTES,
            "timeout_seconds": DOWNLOAD_SECONDS,
            "retries": 0,
        },
    )
    for item in selected:
        pin = spec["raw_objects"][item["name"]]
        require(pin["bytes"] == item["source_listed_bytes"], "source size selection drift")
        target = work / item["name"]
        source = acquisition.Source(
            accession=name,
            name=item["name"],
            url=item["url"],
            expected_bytes=pin["bytes"],
            expected_sha256=pin["sha256"],
        )
        download_with_receipt(source, target, batch, pin, evidence, deadline)
        paths[item["channel"]] = target
        pins[item["channel"]] = pin
        target.chmod(0o400)
    require(set(paths) == {"Grn", "Red"}, "paired source channels differ")
    for kind, suffix in epic.ASSETS.items():
        pin = platform_pin[kind]
        frozen = spec["assets"][kind]
        require(
            pin["bytes"] == frozen["bytes"] and pin["sha256"] == frozen["sha256"],
            "annotation contract mismatch",
        )
        target = work / f"{name}.{suffix}"
        observation: Record = {
            "kind": "annotation",
            "name": target.name,
            "source_url": epic.BASE_URL + pin["path"],
            "expected_bytes": pin["bytes"],
            "expected_sha256": pin["sha256"],
            "expected_git_blob": pin["git_blob"],
            "status": "failed",
        }
        evidence.append(observation)
        asset_started = time.monotonic()
        try:
            require(asset_started < deadline, "technical replay wall budget exhausted")
            epic.fetch_asset(pin, target)
            observation["status"] = "passed"
        except (OSError, ValueError) as error:
            observation.update(transfer_error_record(error))
            close_transport_response(error, observation)
            raise
        finally:
            observation["elapsed_seconds"] = round(time.monotonic() - asset_started, 6)
            try:
                record_downloaded_identity(target, observation, pin["bytes"])
            finally:
                if observation["status"] != "passed":
                    remove_download_partial(target, observation)
        target.chmod(0o400)
        paths[kind] = target
        pins[kind] = pin
    return paths, pins


def contract_audit_hash(audit: Record, *, hm450: bool) -> str:
    # The family selector has verified the corresponding source audit.
    require(audit["raw_rehosting_authorised"] is False, "unexpected source-use scope")
    return digest(HM450_RAW if hm450 else receiver.EVIDENCE / "platform-fixture-source-audit.json")


def decode_masks(
    name: str,
    paths: dict[str, Path],
    pins: Record,
    spec: Record,
    audit: Record,
    native: Path,
    ids: list[str],
    work: Path,
    commands: list[Record],
    deadline: float,
) -> Record:
    lineage = epic.mask_lineage(work, name, pins)
    tracks = lineage["tracks"]
    original = next(item for item in audit["stage_mask_track_inputs"] if item["platform"] == name)
    require(original["header"] == ["Probe_ID", *tracks], "native mask track order drift")
    decoded = work / "yame-tracks.tsv"
    run_command(
        [
            str(native / "YAME/yame"),
            "unpack",
            "-C",
            "-c",
            "-s",
            "65536",
            str(paths["mask"]),
            *tracks,
        ],
        work,
        decoded,
        commands,
        "YAME all-mask decode",
        deadline,
    )
    full = work / "mask-tracks.tsv"
    quality = work / "Q.tsv"
    selected = [tracks.index(track) for track in Q_TRACKS]
    set_rows = 0
    row_count = 0
    with full.open("xb") as all_out, quality.open("xb") as q_out:
        all_out.write(("\t".join(["Probe_ID", *tracks]) + "\n").encode("ascii"))
        q_out.write(b"Probe_ID\tQ\n")
        iterator = epic.table_rows(decoded, tracks, len(ids), compressed=False)
        for index, bits in enumerate(iterator):
            require(index < len(ids), "surplus decoded mask row")
            require(all(bit in {"0", "1"} for bit in bits), "nonbinary decoded mask")
            quality_bit = int(any(bits[i] == "1" for i in selected))
            all_out.write(("\t".join([ids[index], *bits]) + "\n").encode("ascii"))
            q_out.write(f"{ids[index]}\t{quality_bit}\n".encode("ascii"))
            set_rows += quality_bit
            row_count += 1
    require(row_count == len(ids) == original["rows"], "incomplete decoded mask family")
    require(
        full.stat().st_size == original["decoded_bytes"]
        and digest(full) == original["decoded_sha256"],
        "decoded named mask differs from frozen source audit",
    )
    checked_file(quality, spec["assets"]["quality"])
    ordered_hash = hashlib.sha256()
    for identity in ids:
        ordered_hash.update((identity + "\n").encode("ascii"))
    require(
        ordered_hash.hexdigest() == original["ordered_full_ids_sha256"]
        and set_rows == original["native_Q_union_set_rows"],
        "full mask identity or Q count differs",
    )
    paths.update(all_tracks=full, quality=quality)
    full.chmod(0o400)
    quality.chmod(0o400)
    return {
        "rows": row_count,
        "track_count": len(tracks),
        "ordered_ids_sha256": ordered_hash.hexdigest(),
        "Q_set_rows": set_rows,
        "Q_sha256": digest(quality),
        "all_tracks_decoded_sha256": digest(full),
        "all_tracks_decoded_bytes": full.stat().st_size,
        "historical_gzip_recreated": False,
        "decoded_content_matches_frozen_audit": True,
    }


def named_set(path: Path, allowed: set[str]) -> set[str]:
    require(path.stat().st_size <= epic.MAX_TSV_BYTES, "native ID list exceeds bound")
    result: set[str] = set()
    with path.open("rb") as stream:
        while raw := stream.readline(513):
            require(len(raw) <= 512 and raw.endswith(b"\n"), "invalid native ID line")
            value = raw[:-1].decode("ascii")
            require(value in allowed and value not in result, "unknown or duplicate native ID")
            result.add(value)
    return result


def background_input(r_output: Path, ids: list[str], path: Path) -> Record:
    allowed = set(ids)
    excluded = named_set(r_output / "background-mask-ids.txt", allowed)
    negative = named_set(r_output / "negative-row-ids.txt", allowed)
    require(bool(excluded), "native background exclusion set is empty")
    with path.open("xb") as stream:
        stream.write(b"Probe_ID\tbackground_excluded\tnegative_control\n")
        for identity in ids:
            row = f"{identity}\t{int(identity in excluded)}\t{int(identity in negative)}\n"
            stream.write(row.encode("ascii"))
    path.chmod(0o400)
    return {
        "rows": len(ids),
        "background_excluded_rows": len(excluded),
        "negative_control_rows": len(negative),
        "sha256": digest(path),
        "native_background_ids_sha256": digest(r_output / "background-mask-ids.txt"),
        "native_negative_ids_sha256": digest(r_output / "negative-row-ids.txt"),
    }


def aggregate_table(path: Path) -> list[dict[str, str]]:
    """Receive only known per-stage counts/booleans, never arbitrary producer text."""
    require(path.is_file() and path.stat().st_size <= 65536, "aggregate table exceeds bound")
    with path.open(encoding="ascii", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    require(len(rows) == len(STAGES), "aggregate stage family differs")
    require([row.get("stage") for row in rows] == list(STAGES), "aggregate stage order differs")
    for row in rows:
        require(1 < len(row) <= 32, "aggregate width differs")
        for key, value in row.items():
            require(key is not None and value is not None, "malformed aggregate row")
            require(
                key == "stage" or value in {"TRUE", "FALSE"} or value.isdecimal(),
                "aggregate field is not a count or boolean",
            )
    return rows


RUST_STAGES = (
    "read_ordering",
    "parse_manifest",
    "read_quality_mask",
    "read_background",
    "read_channels",
    "decode_channels",
    "parse_idats",
    "validate_pair",
    "extract_signals",
    "prepare_assay",
    "metadata",
    "export_raw",
    "quality_mask",
    "export_Q",
    "infer_channel",
    "export_QC",
    "dye_bias",
    "export_QCD",
    "detection",
    "export_QCDP",
    "background",
    "export_QCDPB",
)


def receive_rust_profile(path: Path, command: Record, platform: str, rows: int) -> Record:
    """Derive adjacent wall intervals only from the successful adapter's stdout."""
    elapsed = command["elapsed_seconds"]
    require(
        command["role"] == "Rust repaired full stages"
        and command["status"] == "passed"
        and type(command["returncode"]) is int
        and command["returncode"] == 0
        and command["resource_observation"]["instrumented"] is True
        and type(elapsed) is float
        and 0 < elapsed <= COMMAND_SECONDS,
        "invalid profiled Rust invocation",
    )
    require(not path.is_symlink() and path.is_file(), "invalid Rust profile log")
    with path.open("rb") as stream:
        raw = stream.read(2049)
    fingerprint = hashlib.sha256(raw).hexdigest()
    require(
        len(raw) <= 2048 and command["stdout"] == {"bytes": len(raw), "sha256": fingerprint},
        "Rust profile log differs",
    )
    lines = raw.split(b"\n")
    require(
        len(lines) == len(RUST_STAGES) + 2
        and lines[0] == b"platform\trows\tstage\telapsed_ns"
        and lines[-1] == b"",
        "incomplete Rust stage profile",
    )
    prior = 0
    spans: list[Record] = []
    for name, line in zip(RUST_STAGES, lines[1:-1], strict=True):
        prefix = f"{platform}\t{rows}\t{name}\t".encode("ascii")
        require(line.startswith(prefix), "invalid Rust stage identity")
        value = line[len(prefix) :]
        require(
            len(value) <= 12 and value.isdigit() and (value == b"0" or value[:1] != b"0"),
            "invalid Rust stage clock",
        )
        end = int(value)
        require(end >= prior, "Rust stage clock decreased")
        spans.append({"stage": name, "elapsed_ns": end, "duration_ns": end - prior})
        prior = end
    # The parent rounds the waited child time to six decimal places.
    require(0 < prior <= round(elapsed * 1e9) + 1000, "invalid Rust stage total")
    return {
        "stages": spans,
        "elapsed_ns": prior,
        "stdout_sha256": fingerprint,
        "performance_acceptance": False,
    }


def replay_platform(
    name: str,
    spec: Record,
    args: argparse.Namespace,
    contract: Record,
    annotation: Record,
    audit: Record,
    work: Path,
    result: Record,
    deadline: float,
) -> None:
    commands: list[Record] = []
    acquisitions: list[Record] = []
    result.update(status="running", commands=commands, stages={}, acquisitions=acquisitions)
    paths, pins = download_inputs(name, spec, audit, annotation, work, acquisitions, deadline)
    result["input_sha256"] = {key: checked_file(paths[key], pin) for key, pin in pins.items()}
    ids = receiver.ordered_ids(paths["ordering"], spec["rows"], 4096)
    result["masks"] = decode_masks(
        name, paths, annotation, spec, audit, args.native_source, ids, work, commands, deadline
    )
    input_hashes = {key: digest(path) for key, path in paths.items()}
    roots = {engine: work / engine for engine in receiver.ENGINES}
    run_command(
        [
            str(args.rscript),
            "--vanilla",
            str(ROOT / "scripts/tests/performance_reference_profile.R")
            if args.profiles
            else str(R_DRIVER),
            name,
            str(paths["Grn"]),
            str(paths["Red"]),
            str(paths["ordering"]),
            str(paths["all_tracks"]),
            str(args.r_source),
            str(roots["R"]),
        ],
        work,
        work / "r.stdout",
        commands,
        "R original full stages",
        deadline,
        {
            "PERFORMANCE_R_DRIVER": str(R_DRIVER),
            "PERFORMANCE_R_OUTPUT": str(work / "r-profile"),
        }
        if args.profiles
        else None,
    )
    if args.profiles:
        result["r_profile"] = profiling.receive_r_profile(work / "r-profile")
    background = work / "background.tsv"
    result["background"] = background_input(roots["R"], ids, background)
    run_command(
        [
            str(args.c_adapter),
            name,
            str(paths["ordering"]),
            str(paths["mask"]),
            str(paths["Grn"]),
            str(paths["Red"]),
            str(roots["C"]),
            "paired-address-order-v1",
        ],
        work,
        work / "c.stdout",
        commands,
        "C paired-address repair full stages",
        deadline,
    )
    time_rust = args.profiles and name in ("EPIC", "EPICv2")
    run_command(
        [
            str(args.rust_adapter),
            name,
            str(paths["ordering"]),
            str(paths["quality"]),
            str(background),
            str(paths["Grn"]),
            str(paths["Red"]),
            spec["barcode"],
            str(roots["Rust"]),
            *(["--stage-times"] if time_rust else []),
        ],
        work,
        work / "rust.stdout",
        commands,
        "Rust repaired full stages",
        deadline,
        instrumented=time_rust,
    )
    if time_rust:
        result["rust_profile"] = receive_rust_profile(
            work / "rust.stdout", commands[-1], name, spec["rows"]
        )
    stage_paths = [root / (stage + ".tsv") for root in roots.values() for stage in STAGES]
    require(
        sum(path.stat().st_size for path in stage_paths)
        <= contract["limits"]["max_stage_output_total_bytes"],
        "complete stage outputs exceed frozen bound",
    )
    for stage in STAGES:
        stage_started = time.monotonic()
        stage_before = profiling.process_snapshot()
        result["stages"][stage] = receiver.compare_stage(
            {engine: root / (stage + ".tsv") for engine, root in roots.items()},
            ids,
            stage in contract["comparison"]["exact_stages"],
            contract["comparison"],
            contract["limits"],
        )
        result.setdefault("comparison_resources", {})[stage] = {
            "wall_seconds": time.monotonic() - stage_started,
            **profiling.process_window(stage_before, profiling.process_snapshot()),
            "scope": "Python comparison window. Lifetime RSS cannot identify a stage peak.",
            "diagnostic_only": True,
        }
        print(f"Received complete {name}/{stage}: {len(ids)} rows", flush=True)
    require(
        {key: digest(path) for key, path in paths.items()} == input_hashes,
        "read-only technical inputs changed",
    )
    require(digest(background) == result["background"]["sha256"], "background input changed")
    result["r_stage_summary"] = aggregate_table(roots["R"] / "stage-summary.tsv")
    result["r_pool_lineage"] = aggregate_table(roots["R"] / "pool-lineage.tsv")
    result["c_stage_status"] = aggregate_table(roots["C"] / "native-status.tsv")
    primary = all(
        pair["parity_passed"]
        for stage in result["stages"].values()
        for pair in stage["pairs"].values()
    )
    r_rust = all(
        pair["parity_passed"]
        for stage in result["stages"].values()
        for pair in stage["supplementary_pairs"].values()
    )
    result.update(
        status="passed" if primary and r_rust else "held",
        full_families_validated=True,
        all_primary_parity_passed=primary,
        r_vs_rust_parity_passed=r_rust,
        scientific_admission=False,
    )


def finish_receipt(
    output: Path,
    receipt: Record,
    started: float,
    profile: profiling.PythonProfile | None,
    failure: type[BaseException] | None,
) -> None:
    """Preserve the aggregate outcome even when diagnostics cannot finish."""
    if profile is not None:
        receipt["replay_status"] = receipt["status"]
        try:
            profile.__exit__(failure, None, None)
            receipt["python_profile_sha256"] = digest(output / "python-profile.json")
        except Exception as error:
            receipt["profile_error_type"] = type(error).__name__
            if receipt["status"] == "passed":
                receipt["status"] = "failed"
    receipt["elapsed_seconds"] = round(time.monotonic() - started, 6)
    with (output / "receipt.json").open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("rscript", "r-source", "native-source", "c-adapter", "rust-adapter"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--profiles",
        action="store_true",
        help="diagnostic Python and R profiles plus EPIC and EPICv2 Rust stage times",
    )
    parser.add_argument(
        "--hm450", action="store_true", help="only the separately pinned HM450 fixture"
    )
    args = parser.parse_args(argv)
    require(
        sys.platform == "linux" and os.getenv("GITHUB_ACTIONS") == "true",
        "technical replay requires the approved Linux GitHub-hosted job",
    )
    output = args.output.absolute()
    require(
        output.resolve().is_relative_to(ROOT / "artifacts")
        and not any(path.is_symlink() for path in [output, *output.parents]),
        "unsafe aggregate output directory",
    )
    require(not output.exists(), "aggregate output directory must be new")
    output.mkdir(parents=True, mode=0o700)
    receipt: Record = {
        "schema_version": 1,
        "scope": "one_unrelated_public_HM450_technical_pair"
        if args.hm450
        else "two_frozen_public_GM12878_technical_arrays_only",
        "resource_schema_version": 2,
        "process_id": os.getpid(),
        "status": "failed",
        "scientific_admission": False,
        "production_admission": False,
        "raw_rehosting": False,
        "per_probe_values_retained": False,
        "parity_accepted": False,
        "contract_sha256": receiver.CONTRACT_SHA256,
        "supplementary_contract_sha256": receiver.SUPPLEMENT_SHA256,
        "github_run_id": os.getenv("GITHUB_RUN_ID"),
        "github_run_attempt": os.getenv("GITHUB_RUN_ATTEMPT"),
        "source_revision": os.getenv("GITHUB_SHA"),
        "limits": {
            "wall_seconds": WALL_SECONDS,
            "command_seconds": COMMAND_SECONDS,
            "raw_download_attempts": DOWNLOAD_ATTEMPTS,
            "raw_download_seconds": DOWNLOAD_SECONDS,
            "raw_download_budget_scope": (
                "shared retry/acceptance budget; "
                "blocking I/O is interrupted by the outer replay timer"
            ),
            "raw_download_retry_delays_seconds": list(DOWNLOAD_RETRY_DELAYS),
            "cpu_affinity_maximum": 2,
            "parent_address_space_bytes": PARENT_MEMORY,
            "child_address_space_bytes": CHILD_MEMORY,
            "memory_scope": "per-process address-space caps; no process-tree RSS claim",
            "subprocess_cleanup": "On interruption signal the process group and reap the direct child.",
        },
        "platforms": {},
    }
    active_profile = None
    failure = None
    started = time.monotonic()
    deadline = started + WALL_SECONDS
    original_handler = signal.signal(signal.SIGALRM, wall_expired)
    signal.setitimer(signal.ITIMER_REAL, WALL_SECONDS)
    try:
        profile = profiling.PythonProfile(output / "python-profile.json") if args.profiles else None
        if profile is not None:
            receipt["profile_source_sha256"] = {
                path: digest(ROOT / path)
                for path in (
                    "scripts/performance_profile.py",
                    "scripts/tests/performance_reference_profile.R",
                    "research/contracts/performance-workloads-v1.json",
                )
            }
            profile.__enter__()
            active_profile = profile
        require(bool(os.getenv("R_LIBS_USER")), "serial R_LIBS_USER is required")
        for name in ("rscript", "r_source", "native_source", "c_adapter", "rust_adapter"):
            setattr(args, name, getattr(args, name).resolve(strict=True))
        for path in (args.rscript, args.c_adapter, args.rust_adapter):
            require(path.is_file() and os.access(path, os.X_OK), "missing producer executable")
        affinity = sorted(os.sched_getaffinity(0))[:2]
        require(bool(affinity), "no eligible CPU affinity")
        os.sched_setaffinity(0, affinity)
        resource.setrlimit(resource.RLIMIT_AS, (PARENT_MEMORY, CHILD_MEMORY))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        contract = receiver.load_contract()
        require(tuple(contract["stages"]) == STAGES, "frozen stage family differs")
        require(tuple(contract["platforms"]) == ("EPIC", "EPICv2"), "platform family differs")
        require(
            contract["comparison"]["absolute_tolerance"] == 1e-12
            and contract["comparison"]["relative_tolerance"] == 1e-12,
            "frozen numerical tolerance differs",
        )
        if args.hm450:
            receipt["hm450_stage_contract_sha256"] = HM450_SHA256
            receipt["hm450_raw_q_sha256"] = digest(HM450_RAW)
        platforms, annotation, audit = technical_family(contract, hm450=args.hm450)
        before = source_bindings(args, contract)
        receipt["source_sha256"] = before
        temporary_root = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        require(not temporary_root.is_relative_to(output), "scratch overlaps uploaded output")
        for name, spec in platforms.items():
            result: Record = {"status": "failed", "full_families_validated": False}
            receipt["platforms"][name] = result
            if time.monotonic() >= deadline:
                result.update(status="held", reason="whole_replay_deadline")
                continue
            try:
                with tempfile.TemporaryDirectory(
                    prefix=f"technical-repair-{name}-", dir=temporary_root
                ) as temporary:
                    replay_platform(
                        name,
                        spec,
                        args,
                        contract,
                        annotation[name],
                        audit,
                        Path(temporary),
                        result,
                        deadline,
                    )
            except (
                OSError,
                ValueError,
                EOFError,
                MemoryError,
                subprocess.SubprocessError,
            ) as error:
                result.update(status="failed", error_type=type(error).__name__, error=str(error))
        if args.hm450:
            result = receipt["platforms"]["HM450"]
            if result["full_families_validated"]:
                result["historical_counts_matched"] = hm450_history(result["r_stage_summary"])
                if result["status"] == "passed" and not result["historical_counts_matched"]:
                    result["status"] = "held"
                    result["reason"] = "HM450_independent_reference_counts_differ"
        require(receiver.load_contract() == contract, "frozen contracts changed")
        require(
            technical_family(contract, hm450=args.hm450) == (platforms, annotation, audit),
            "technical family changed",
        )
        require(source_bindings(args, contract) == before, "source or runtime changed")
        results = list(receipt["platforms"].values())
        receipt["full_families_validated"] = all(x["full_families_validated"] for x in results)
        receipt["status"] = (
            "failed"
            if any(x["status"] == "failed" for x in results)
            else "held"
            if any(x["status"] == "held" for x in results)
            else "passed"
        )
        receipt["numerical_comparison_passed"] = receipt["status"] == "passed"
    except (OSError, ValueError, EOFError, MemoryError, subprocess.SubprocessError) as error:
        failure = type(error)
        receipt.update(status="failed", error_type=failure.__name__, error=str(error))
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, original_handler)
        finish_receipt(output, receipt, started, active_profile, failure or sys.exc_info()[0])
    print(f"Technical replay {receipt['status']}; aggregate receipt: {output}")
    return 0 if receipt["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
