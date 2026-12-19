#!/usr/bin/env python3
"""Bounded diagnostic profiles; instrumented observations never enter timing gates."""

from __future__ import annotations

import cProfile
import csv
import hashlib
import json
import math
import os
import resource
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
    """Own-process counters; high-water RSS is lifetime, never a stage/tree peak."""
    usage = resource.getrusage(resource.RUSAGE_SELF)
    counters: dict[str, int | float | None] = {
        "user_cpu_seconds": usage.ru_utime,
        "system_cpu_seconds": usage.ru_stime,
        "lifetime_max_rss_kib_linux": usage.ru_maxrss,
        "major_faults": usage.ru_majflt,
        "minor_faults": usage.ru_minflt,
        "filesystem_input_operations": usage.ru_inblock,
        "filesystem_output_operations": usage.ru_oublock,
        "storage_read_bytes": None,
        "storage_write_bytes": None,
    }
    try:
        values = dict(
            line.split(": ", 1) for line in Path("/proc/self/io").read_text().splitlines()
        )
        counters["storage_read_bytes"] = int(values["read_bytes"])
        counters["storage_write_bytes"] = int(values["write_bytes"])
    except (OSError, ValueError, KeyError):
        pass
    return counters


def counter_delta(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key in before:
        first, last = before[key], after[key]
        result[key] = (
            last
            if key.startswith("lifetime_")
            else (None if first is None or last is None else last - first)
        )
    return result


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
            "schema_version": 1,
            "diagnostic_only": True,
            "performance_acceptance": False,
            "scientific_admission": False,
            "scope": "Python parent only; native and R children require separate profiles",
            "status": "completed" if kind is None else "failed",
            "exception_type": None if kind is None else kind.__name__,
            "elapsed_instrumented_seconds": elapsed,
            "own_process": counter_delta(self.before, after),
            "rss_scope": "Linux lifetime own-process high-water; not stage or process-tree peak",
            "io_scope": "own-process storage counters; cache hits are not physical storage reads",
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


def receive_dhat_profile(path: Path) -> dict[str, Any]:
    """Sum actual v2 heap events, including bytes at the common global peak."""
    limit = 16 * 1024 * 1024
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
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
    totals = dict.fromkeys(names, 0)
    points = cast(list[Any], data["pps"])
    for raw_point in points:
        if type(raw_point) is not dict:
            raise ValueError("invalid DHAT allocation counters")
        point = cast(dict[str, Any], raw_point)
        if any(
            type(point.get(key)) is not int or not 0 <= point[key] <= 2**64 - 1 for key in names
        ):
            raise ValueError("invalid DHAT allocation counters")
        if point["gb"] > point["tb"] or point["gbk"] > point["tbk"]:
            raise ValueError("DHAT peak exceeds cumulative allocation")
        for key in names:
            totals[key] += point[key]
    if (
        totals["tb"] == 0
        or totals["tbk"] == 0
        or any(value > 2**64 - 1 for value in totals.values())
    ):
        raise ValueError("empty or overflowing DHAT allocation totals")
    return {
        "diagnostic_only": True,
        "performance_acceptance": False,
        "scientific_admission": False,
        "profile_sha256": hashlib.sha256(raw).hexdigest(),
        "profile_bytes": len(raw),
        "program_points": len(points),
        "scope": "intercepted heap allocations; global peak sums gb, never per-point mb",
        "excluded": "RSS, stack, custom arenas, GPU memory and uninstrumented elapsed time",
        **{names[key]: value for key, value in totals.items()},
    }
