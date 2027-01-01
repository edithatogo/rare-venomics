#!/usr/bin/env python3
"""Bounded diagnostic profiles; instrumented observations never enter timing gates."""

from __future__ import annotations

import cProfile
import csv
import hashlib
import json
import math
import os
import re
import resource
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any, TypedDict, cast

ROOT = Path(__file__).resolve().parents[1]
MAX_FUNCTIONS = 256
MAX_R_ROWS = 128


class PythonFunctionObservation(TypedDict):
    """One public cProfile entry without caller arguments or object values."""

    file: str
    line: int
    function: str
    primitive_calls: int
    calls: int
    self_seconds: float
    cumulative_seconds: float


class RFunctionObservation(TypedDict):
    """One validated aggregate row emitted by the native R profiler."""

    function: str
    total_seconds: float
    self_seconds: float
    positive_memory_delta_mib: float | None


def process_snapshot() -> dict[str, int | float | None]:
    """Sample self usage and the separate Linux process I/O counters."""
    usage = resource.getrusage(resource.RUSAGE_SELF)
    counters: dict[str, int | float | None] = {
        "process_id": os.getpid(),
        "user_cpu_seconds": usage.ru_utime,
        "system_cpu_seconds": usage.ru_stime,
        "lifetime_max_rss_kib_linux": usage.ru_maxrss if sys.platform == "linux" else None,
        "major_faults": usage.ru_majflt,
        "minor_faults": usage.ru_minflt,
        "filesystem_input_operations": usage.ru_inblock,
        "filesystem_output_operations": usage.ru_oublock,
        "storage_read_bytes": None,
        "storage_write_bytes": None,
    }
    if sys.platform == "linux":
        try:
            lines = Path("/proc/self/io").read_text().splitlines()
            values = dict(line.split(": ", 1) for line in lines)
            reads, writes = values["read_bytes"], values["write_bytes"]
            if len(lines) == len(values) and all(
                re.fullmatch(r"[0-9]{1,20}", v) and int(v) < 2**64 for v in (reads, writes)
            ):
                counters.update(storage_read_bytes=int(reads), storage_write_bytes=int(writes))
        except (OSError, ValueError, KeyError):
            pass
    return counters


def counter_delta(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Difference compatible counters, retaining lifetime peaks and unknowns."""
    if before.keys() != after.keys():
        raise ValueError("resource counters changed during observation")
    result: dict[str, Any] = {}
    for key, first in before.items():
        last = after[key]
        for value in (first, last):
            if value is not None and (
                type(value) not in (int, float)
                or type(value) is float
                and not math.isfinite(value)
                or value < 0
            ):
                raise ValueError("invalid resource counter")
        if first is None or last is None:
            result[key] = None
        elif last < first:
            raise ValueError("resource counter decreased")
        else:
            result[key] = last if key.startswith("lifetime_") else last - first
    return result


def child_snapshot(usage: resource.struct_rusage) -> dict[str, Any]:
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


def waited_child_observation(
    before_usage: resource.struct_rusage | None,
    after_usage: resource.struct_rusage | None,
    *,
    instrumented: bool = False,
) -> dict[str, Any] | None:
    """Describe supplied serial waited-child counters without owning a process."""
    if type(instrumented) is not bool:
        raise ValueError("invalid waited-child instrumentation flag")
    if before_usage is None or after_usage is None:
        return None
    delta = counter_delta(child_snapshot(before_usage), child_snapshot(after_usage))
    return {
        "children_lifetime_max_rss_kib_linux": delta.pop("lifetime_max_rss_kib_linux"),
        **delta,
        "scope": "Serial waited-child counters. RSS is a lifetime high-water mark in KiB.",
        "instrumented": instrumented,
        "performance_acceptance": False,
    }


def process_window(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """A Linux /proc/PID/io total includes waited-for children."""
    pid = before.get("process_id")
    if (
        type(pid) is not int
        or pid <= 0
        or type(after.get("process_id")) is not int
        or pid != after["process_id"]
    ):
        raise ValueError("resource observations require the same process")
    cpu = {"user_cpu_seconds", "system_cpu_seconds"}
    optional = {"lifetime_max_rss_kib_linux", "storage_read_bytes", "storage_write_bytes"}
    counts = {
        "major_faults",
        "minor_faults",
        "filesystem_input_operations",
        "filesystem_output_operations",
    }
    for sample in (before, after):
        if sample.keys() != cpu | optional | counts | {"process_id"}:
            raise ValueError("unexpected resource fields")
        for key in counts | optional:
            value = sample[key]
            if value is None and key in optional:
                continue
            if type(value) is not int or value >= 2**64:
                raise ValueError("expected an integer counter")
        if any(type(sample[key]) is not float for key in cpu):
            raise ValueError("expected CPU seconds")
    delta = counter_delta(before, after)
    delta.pop("process_id")
    io = {key: delta.pop("storage_" + key) for key in ("read_bytes", "write_bytes")}
    return {
        "process_id": pid,
        "own_process": delta,
        "rss_scope": "Linux RUSAGE_SELF lifetime high-water in KiB",
        "storage_io": io,
        "io_scope": "Linux /proc/self/io includes waited-for children. Cache hits may require no storage read.",
    }


def source_label(filename: str) -> str:
    path = Path(filename)
    if path.is_absolute():
        try:
            return path.relative_to(ROOT).as_posix()
        except ValueError:
            return path.name
    return filename[:200]


class PythonProfile:
    """cProfile with optional bounded-case tracemalloc and explicit process scope."""

    def __init__(self, output: Path, *, allocations: bool = False) -> None:
        self.output = output
        self.allocations = allocations
        self.profiler = cProfile.Profile()
        self.started = False

    def __enter__(self) -> PythonProfile:
        if self.started or (self.allocations and tracemalloc.is_tracing()):
            raise ValueError("profile already active")
        if self.output.exists() or self.output.is_symlink():
            raise ValueError("profile output must be new")
        self.started = True
        self.before = process_snapshot()
        self.wall = time.monotonic()
        if self.allocations:
            tracemalloc.start(1)
        self.profiler.enable()
        return self

    def __exit__(self, kind: Any, value: Any, traceback: Any) -> bool:
        self.profiler.disable()
        elapsed = time.monotonic() - self.wall
        after = process_snapshot()
        memory: dict[str, int] | None = None
        if self.allocations:
            current, peak = tracemalloc.get_traced_memory()
            memory = {"current_bytes": current, "peak_bytes": peak, "trace_frames": 1}
            tracemalloc.stop()
        rows: list[PythonFunctionObservation] = []
        for entry in self.profiler.getstats():
            code = entry.code
            if isinstance(code, str):
                filename, line, name = "~", 0, code
            else:
                filename, line, name = code.co_filename, code.co_firstlineno, code.co_name
            rows.append(
                {
                    "file": source_label(filename),
                    "line": line,
                    "function": name[:200],
                    "primitive_calls": entry.callcount - entry.reccallcount,
                    "calls": entry.callcount,
                    "self_seconds": float(entry.inlinetime),
                    "cumulative_seconds": float(entry.totaltime),
                }
            )
        rows.sort(key=lambda row: (-row["cumulative_seconds"], row["file"], row["line"]))
        receipt: dict[str, Any] = {
            "schema_version": 2,
            "diagnostic_only": True,
            "performance_acceptance": False,
            "scientific_admission": False,
            "scope": "Python profiler and parent process counters with separate Linux storage I/O",
            "github_run_id": os.getenv("GITHUB_RUN_ID"),
            "github_run_attempt": os.getenv("GITHUB_RUN_ATTEMPT"),
            "status": "completed" if kind is None else "failed",
            "exception_type": None if kind is None else kind.__name__,
            "elapsed_instrumented_seconds": elapsed,
            **process_window(self.before, after),
            "python_allocations": memory,
            "allocation_scope": "tracemalloc Python allocator only; native heap and copies unavailable",
            "functions_total": len(rows),
            "functions_retained": min(MAX_FUNCTIONS, len(rows)),
            "functions": rows[:MAX_FUNCTIONS],
            "source_revision": os.getenv("GITHUB_SHA"),
        }
        with self.output.open("x", encoding="utf-8") as stream:
            json.dump(receipt, stream, indent=2, allow_nan=False)
            stream.write("\n")
        return False


def receive_r_profile(directory: Path) -> dict[str, Any]:
    """Receive bounded function/metric summaries, never arrays or caller arguments."""
    metadata = directory / "profile-metadata.tsv"
    functions = directory / "profile-functions.tsv"
    if any(
        path.is_symlink() or not path.is_file() or path.stat().st_size > 65536
        for path in (metadata, functions)
    ):
        raise ValueError("R profile missing, linked or oversized")
    try:
        with metadata.open(encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream, delimiter="\t", strict=True)
            if next(reader, None) != ["metric", "value"]:
                raise ValueError("invalid R profile metadata fields")
            rows = list(reader)
        required = {"sampling_seconds", "interval_seconds", "memory_profiling", "completed"}
        if len(rows) != 4 or any(len(row) != 2 for row in rows):
            raise ValueError("invalid R profile metadata")
        values: dict[str, float] = {row[0]: float(row[1]) for row in rows}
        if (
            set(values) != required
            or any(not math.isfinite(value) for value in values.values())
            or values["sampling_seconds"] <= 0
            or values["interval_seconds"] != 0.01
            or values["memory_profiling"] not in (0, 1)
            or values["completed"] != 1
        ):
            raise ValueError("incomplete or invalid R profile")
        fields = ["function", "total_seconds", "self_seconds", "positive_memory_delta_mib"]
        result: list[RFunctionObservation] = []
        with functions.open(encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream, delimiter="\t", strict=True)
            if next(reader, None) != fields:
                raise ValueError("invalid R function fields")
            for row in reader:
                if (
                    len(row) != len(fields)
                    or len(result) >= MAX_R_ROWS
                    or not row[0]
                    or len(row[0]) > 200
                    or any(ord(c) < 32 for c in row[0])
                ):
                    raise ValueError("invalid R function record")
                name, total_text, own_text, memory_text = row
                total, own = float(total_text), float(own_text)
                if (
                    not all(math.isfinite(v) and v >= 0 for v in (total, own))
                    or own > total + 1e-9
                    or total > values["sampling_seconds"] + 1e-9
                ):
                    raise ValueError("invalid R function timing")
                memory = None if memory_text == "" else float(memory_text)
                if values["memory_profiling"] == 1 and (
                    memory is None or not math.isfinite(memory) or memory < 0
                ):
                    raise ValueError("invalid R memory observation")
                if values["memory_profiling"] == 0 and memory is not None:
                    raise ValueError("unsupported R memory claimed")
                result.append(
                    {
                        "function": name,
                        "total_seconds": total,
                        "self_seconds": own,
                        "positive_memory_delta_mib": memory,
                    }
                )
        if not result:
            raise ValueError("R profile contains no sampled functions")
    except csv.Error as error:
        raise ValueError("malformed R profile") from error
    return {
        "diagnostic_only": True,
        "performance_acceptance": False,
        "metrics": values,
        "scope": "Rprof sampled R call stacks; native C internals and transient allocations omitted",
        "memory_scope": "sampled positive heap changes in MiB; not allocation ownership or process RSS",
        "functions": result,
    }


def receive_dhat_profile(
    path: Path, *, detection: tuple[str, Path] | None = None
) -> dict[str, Any]:
    """Sum actual v2 heap events, including bytes at the common global peak."""
    limit = 16 * 1024 * 1024
    if (
        path.is_symlink()
        or not path.is_file()
        or path.stat().st_nlink != 1
        or path.stat().st_size > limit
    ):
        raise ValueError("DHAT profile missing, linked or oversized")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("DHAT profile grew beyond its bound")

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate DHAT field")
            result[key] = value
        return result

    decoded: object = json.loads(raw, object_pairs_hook=unique_object)
    if type(decoded) is not dict:
        raise ValueError("invalid DHAT v2 heap profile")
    data = cast(dict[str, Any], decoded)
    if (
        type(data.get("dhatFileVersion")) is not int
        or data["dhatFileVersion"] != 2
        or data.get("mode") != "heap"
        or data.get("tu") != "instrs"
        or type(data.get("pps")) is not list
        or not 0 < len(data["pps"]) <= 65536
        or any(type(data.get(key)) is not int or data[key] < 0 for key in ("tg", "te"))
        or data["tg"] > data["te"]
    ):
        raise ValueError("invalid DHAT v2 heap profile")
    names = {
        "tb": "allocated_bytes",
        "tbk": "allocated_blocks",
        "gb": "global_peak_bytes",
        "gbk": "global_peak_blocks",
    }
    counters = (*names, "eb", "ebk", "rb", "wb") if detection is not None else tuple(names)
    totals = dict.fromkeys(counters, 0)
    points = cast(list[Any], data["pps"])
    for raw_point in points:
        if type(raw_point) is not dict:
            raise ValueError("invalid DHAT allocation counters")
        point = cast(dict[str, Any], raw_point)
        if any(
            type(point.get(key)) is not int or not 0 <= point[key] <= 2**64 - 1 for key in counters
        ):
            raise ValueError("invalid DHAT allocation counters")
        if point["gb"] > point["tb"] or point["gbk"] > point["tbk"]:
            raise ValueError("DHAT peak exceeds cumulative allocation")
        if detection is not None and (
            point["eb"] > point["tb"]
            or point["ebk"] > point["tbk"]
            or any(point[k] and not point[k + "k"] for k in ("tb", "gb", "eb"))
        ):
            raise ValueError("inconsistent detection heap counters")
        for key in counters:
            totals[key] += point[key]
    if (
        totals["tb"] == 0
        or totals["tbk"] == 0
        or any(value > 2**64 - 1 for value in totals.values())
    ):
        raise ValueError("empty or overflowing DHAT allocation totals")
    if detection is not None:
        _check_detection_log(data, totals, *detection)
    return {
        "diagnostic_only": True,
        "performance_acceptance": False,
        "scientific_admission": False,
        "profile_sha256": hashlib.sha256(raw).hexdigest(),
        "profile_bytes": len(raw),
        "program_points": len(points),
        "scope": "intercepted heap allocations; global peak sums gb, never per-point mb",
        "excluded": "RSS, stack, custom arenas, GPU memory and uninstrumented elapsed time",
        **{name: totals[key] for key, name in names.items()},
    }


# The two received synthetic runs agree on all six distinct files. These hashes
# bind a measurement workload, not a scientific or independently derived oracle.
_DETECTION_ORACLE = {
    10000: (
        "d2abc44ca99b9b05e5e4e8bed93edaeb700a657a1638883ebdc9d02fce4e318c",
        "afa377a31114be65ae5e714e5b70dca569877f4acc76b888b566574cdb8e0e5e",
    ),
    100000: (
        "260265bba061f43879b7bfea209f8b42dfcfdbd8b520f6618489c0da5f32bbac",
        "3b163d64d2632f978bdda7005cd8152d917cff5cba224dc2a85a4cb54afb4b7b",
    ),
}
_NEGATIVES = "824bd3802900819798be91ce97b8b72c560e3dd633d1f7f3f2975f85978c28d7"
_BACKGROUND = "a95cd93db78c78402dd834bea9cee4df4b6961ce62969d0cdf67b67d49475f14"
_DETECTION_PROTOCOL = "1ecec58d6da086f12d5c8551c3a1b530191134083fd10afbde61898cebd93743"
_DETECTION_LOCK = "db522ec7826eb6fdd883537b232bb4abfb274e0f571e706addb5a05be00b08fa"


def _detection_member(path: Path, expected: str) -> dict[str, str | int]:
    """Check a single regular file, limiting the read even if its size changes."""
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("missing or aliased detection file")
    limit = 16 * 1024**2
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("incorrect detection workload")
    return {"bytes": len(data), "sha256": expected}


def receive_detection_workload(work: Path, workspace: Path) -> dict[str, Any]:
    """Recheck the files left by both arms and profilers after the timed interval."""
    workspace = workspace.resolve()
    for source in (workspace, workspace / "performance-baseline-source"):
        lock = source / "tools/sesame-rs/Cargo.lock"
        if lock.resolve() != lock:
            raise ValueError("linked detection lock path")
        _detection_member(lock, _DETECTION_LOCK)
    inputs = {"negatives.tsv": _NEGATIVES}
    exports: dict[str, str] = {}
    anchors: set[str] = set()
    for count, (signals, detection) in _DETECTION_ORACLE.items():
        inputs[f"signals-{count}.tsv"] = signals
        anchors.add(f"baseline-{count}-0")
        for arm in ("baseline", "candidate"):
            for repetition in range(4):
                exports[f"{arm}-{count}-{repetition}"] = detection
        exports[f"profile-{count}"] = detection
    exports["heap-base"] = exports["heap-next"] = _DETECTION_ORACLE[100000][1]

    if (
        work.is_symlink()
        or not work.is_dir()
        or {p.name for p in work.iterdir()} != inputs.keys() | exports.keys()
    ):
        raise ValueError("unexpected detection inputs or runs")
    files = {name: _detection_member(work / name, pin) for name, pin in inputs.items()}
    comparisons = 0
    for name, detection in exports.items():
        folder = work / name
        pair = {"detection.tsv": detection, "background.tsv": _BACKGROUND}
        if (
            folder.is_symlink()
            or not folder.is_dir()
            or {p.name for p in folder.iterdir()} != pair.keys()
        ):
            raise ValueError("unexpected detection outputs")
        for filename, pin in pair.items():
            files[f"{name}/{filename}"] = _detection_member(folder / filename, pin)
            if name not in anchors:
                comparisons += 1
    return {
        "cargo_lock_sha256": _DETECTION_LOCK,
        "files": files,
        "exact_output_comparisons": comparisons,
    }


def _detection_text(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("missing or linked diagnostic")
    with path.open("rb") as stream:
        raw = stream.read(16385)
    if not 0 < len(raw) <= 16384:
        raise ValueError("empty or oversized diagnostic")
    return raw


def receive_detection_stages(path: Path) -> dict[str, int]:
    """Check cumulative offsets for the separate 10,000-locus CLI diagnostic."""
    lines = _detection_text(path).decode("ascii").split("\n")
    header = "assays\tloci\tcontrols\tstage\telapsed_ns"
    if len(lines) != 6 or lines[0] != header or lines[-1]:
        raise ValueError("incomplete detection stages")
    stages = ("parse_signals", "join_controls", "detect", "export")
    offsets: dict[str, int] = {}
    previous = 0
    for name, line in zip(stages, lines[1:-1], strict=True):
        row = re.fullmatch(rf"1\t10000\t64\t{name}\t(0|[1-9][0-9]{{0,10}})", line)
        if not row:
            raise ValueError("unexpected detection stage")
        ns = int(row[1])
        # Both commands have an independent 60-second timeout.
        if ns < previous or ns > 60_000_000_000:
            raise ValueError("invalid detection offset")
        offsets[name] = previous = ns
    return offsets


def _check_detection_log(
    data: dict[str, Any], totals: dict[str, int], command: str, path: Path
) -> None:
    """Match all six DHAT lines. Different jobs can reuse a PID and the same peak."""
    pid = data.get("pid")
    if data.get("cmd") != command or type(pid) is not int or pid <= 0:
        raise ValueError("wrong detection heap command or process")
    if not totals["gb"] or not totals["gbk"] or totals["eb"] > totals["gb"]:
        raise ValueError("inconsistent global heap peak")
    lines = _detection_text(path).decode("ascii").split("\n")
    prefix = f"=={pid}== "
    if lines.pop() or any(not line.startswith(prefix) for line in lines):
        raise ValueError("incomplete or unmatched detection heap process")
    expected = {
        "Command": command,
        "Total": f"{totals['tb']:,} bytes in {totals['tbk']:,} blocks",
        "At t-gmax": f"{totals['gb']:,} bytes in {totals['gbk']:,} blocks",
        "At t-end": f"{totals['eb']:,} bytes in {totals['ebk']:,} blocks",
        "Reads": f"{totals['rb']:,} bytes",
        "Writes": f"{totals['wb']:,} bytes",
    }
    fields = [line[len(prefix) :].partition(":") for line in lines]
    for label, value in expected.items():
        if [v.strip() for k, _, v in fields if k.strip() == label] != [value]:
            raise ValueError(f"missing, duplicate or inconsistent DHAT {label}")


def receive_detection_heaps(directory: Path, runner_temp: Path) -> dict[str, dict[str, Any]]:
    """Check the pair within one job. The archive digest identifies the job on replay."""
    if not runner_temp.is_absolute() or directory.is_symlink() or not directory.is_dir():
        raise ValueError("invalid diagnostic path")
    profiles: dict[str, dict[str, Any]] = {}
    work = runner_temp / "detection-profile"
    for arm, binary, output in (
        ("baseline", "baseline", "heap-base"),
        ("candidate", "proposed", "heap-next"),
    ):
        command = (
            f"{runner_temp}/detection-binaries/{binary} detect "
            f"{work}/signals-100000.tsv {work}/negatives.tsv {work}/{output}"
        )
        profiles[arm] = receive_dhat_profile(
            directory / f"detection-100000-{arm}-dhat.json",
            detection=(command, directory / f"detection-{arm}-heap.log"),
        )
    return profiles


# GNU time -v, C locale on the Linux qualification runner. Check the complete
# record before selecting elapsed time and RSS, including zero display values.
_TIME_COUNTERS = (
    "Average shared text size (kbytes)",
    "Average unshared data size (kbytes)",
    "Average stack size (kbytes)",
    "Average total size (kbytes)",
    "Maximum resident set size (kbytes)",
    "Average resident set size (kbytes)",
    "Major (requiring I/O) page faults",
    "Minor (reclaiming a frame) page faults",
    "Voluntary context switches",
    "Involuntary context switches",
    "Swaps",
    "File system inputs",
    "File system outputs",
    "Socket messages sent",
    "Socket messages received",
    "Signals delivered",
    "Page size (bytes)",
)


def _time_fields(raw: bytes, command: str) -> dict[str, int | bool]:
    """GNU time -v on a timeout wrapper and its child, never a kernel clock."""
    cpu = ("User time (seconds)", "System time (seconds)")
    share = "Percent of CPU this job got"
    elapsed = "Elapsed (wall clock) time (h:mm:ss or m:ss)"
    labels = ("Command being timed", *cpu, share, elapsed, *_TIME_COUNTERS, "Exit status")
    fields: dict[str, str] = {}
    lines = raw.decode("ascii").split("\n")
    if lines.pop() or len(lines) != len(labels):
        raise ValueError("incomplete or extra timing fields")
    for label, line in zip(labels, lines, strict=True):
        key, _, value = line.partition(": ")
        if key != f"\t{label}" or not value:
            raise ValueError("unexpected or malformed timing field")
        fields[label] = value
    if fields["Command being timed"] != f'"{command}"' or fields["Exit status"] != "0":
        raise ValueError("wrong command or failed measurement")
    if (
        any(not re.fullmatch(r"[0-9]{1,12}\.[0-9]{2}", fields[key]) for key in cpu)
        or not re.fullmatch(r"(?:[0-9]{1,12}|\?)%", fields[share])
        or any(
            not re.fullmatch("[0-9]{1,20}", fields[key]) or int(fields[key]) >= 2**64
            for key in _TIME_COUNTERS
        )
        or int(fields["Page size (bytes)"]) == 0
    ):
        raise ValueError("invalid CPU or resource counter")
    wall = re.fullmatch(r"([0-9]{1,2}):([0-5][0-9])\.([0-9]{2})", fields[elapsed])
    peak = fields["Maximum resident set size (kbytes)"]
    if not wall or not re.fullmatch("[1-9][0-9]{0,11}", peak):
        raise ValueError("missing or invalid wall time or RSS")
    minutes, seconds, fraction = map(int, wall.groups())
    centiseconds = (60 * minutes + seconds) * 100 + fraction
    # GNU time 1.9 (src/time.c, %P) divides integer milliseconds and drops
    # the remainder. The printed wall time loses 0..9 ms. User and system
    # each lose 0..9 ms. A displayed zero may use a microsecond fallback.
    if centiseconds:
        cpu_ms = 10 * sum(int(fields[key].replace(".", "")) for key in cpu)
        wall_ms = 10 * centiseconds
        if fields[share] == "?%" or int(fields[share][:-1]) not in {
            used * 100 // elapsed_ms
            for used in range(cpu_ms, cpu_ms + 19)
            for elapsed_ms in range(wall_ms, wall_ms + 10)
        }:
            raise ValueError("CPU share inconsistent with displayed times")
    return {
        "wall_centiseconds": centiseconds,
        "below_display_resolution": centiseconds == 0,
        "peak_rss_kib": int(peak),
    }


def receive_detection_resources(directory: Path, runner_temp: Path) -> dict[str, Any]:
    """Reconcile the complete GNU time family for one synthetic detection job."""
    if not runner_temp.is_absolute() or directory.is_symlink() or not directory.is_dir():
        raise ValueError("invalid diagnostic path")
    if (
        hashlib.sha256(
            _detection_text(directory / "detection-comparison-protocol.json")
        ).hexdigest()
        != _DETECTION_PROTOCOL
    ):
        raise ValueError("unexpected detection protocol")
    work = runner_temp / "detection-profile"
    programs = runner_temp / "detection-binaries"
    rows: list[dict[str, Any]] = []
    expected: set[str] = set()
    for count, (signals, detection) in _DETECTION_ORACLE.items():
        hashes = _detection_text(directory / f"detection-{count}-sha256.txt")
        if (
            hashes
            != (
                f"{signals}  {work}/signals-{count}.tsv\n"
                f"{_NEGATIVES}  {work}/negatives.tsv\n"
                f"{detection}  {work}/baseline-{count}-0/detection.tsv\n"
                f"{_BACKGROUND}  {work}/baseline-{count}-0/background.tsv\n"
            ).encode()
        ):
            raise ValueError("changed synthetic inputs or reference export")
        for repetition in range(4):
            arms = ("baseline", "candidate")
            for arm in arms if repetition % 2 == 0 else arms[::-1]:
                name = f"detection-{count}-{repetition}-{arm}-resource.txt"
                expected.add(name)
                raw = _detection_text(directory / name)
                binary = "baseline" if arm == "baseline" else "proposed"
                command = (
                    f"timeout --signal=TERM --kill-after=10s 60s {programs}/{binary} detect "
                    f"{work}/signals-{count}.tsv {work}/negatives.tsv "
                    f"{work}/{arm}-{count}-{repetition}"
                )
                rows.append(
                    {
                        "loci": count,
                        "arm": arm,
                        "iteration": repetition,
                        "warmup": repetition == 0,
                        "log_sha256": hashlib.sha256(raw).hexdigest(),
                        **_time_fields(raw, command),
                    }
                )
    if {p.name for p in directory.glob("detection-*-resource.txt")} != expected:
        raise ValueError("extra timing record")
    # All 16 commands, including warmups, run serially in one ten-minute step.
    if sum(row["wall_centiseconds"] for row in rows) > 60000:
        raise ValueError("elapsed time exceeds comparison step limit")
    return {
        "schema_version": 1,
        "scope": "One job, GNU time -v around timeout and the detection executable, including startup and file I/O. RSS is not simultaneous process-tree peak.",
        "ordering": "Planned alternating arm order, not observed timestamps.",
        "protocol_sha256": _DETECTION_PROTOCOL,
        "records": rows,
        "timing_inference": False,
        "speedup_claim": False,
        "performance_acceptance": False,
        "scientific_admission": False,
    }
