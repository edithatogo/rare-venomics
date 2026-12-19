#!/usr/bin/env python3
"""Bounded diagnostic profiles; instrumented observations never enter timing gates."""

from __future__ import annotations

import cProfile
import csv
import io
import json
import math
import os
import pstats
import resource
import time
import tracemalloc
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MAX_FUNCTIONS = 256
MAX_R_ROWS = 128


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
        values = dict(line.split(": ", 1) for line in Path("/proc/self/io").read_text().splitlines())
        counters["storage_read_bytes"] = int(values["read_bytes"])
        counters["storage_write_bytes"] = int(values["write_bytes"])
    except (OSError, ValueError, KeyError):
        pass
    return counters


def counter_delta(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    result = {}
    for key in before:
        first, last = before[key], after[key]
        result[key] = last if key.startswith("lifetime_") else (
            None if first is None or last is None else last - first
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
        memory = None
        if self.allocations:
            current, peak = tracemalloc.get_traced_memory()
            memory = {"current_bytes": current, "peak_bytes": peak, "trace_frames": 1}
            tracemalloc.stop()
        stats = pstats.Stats(self.profiler, stream=io.StringIO())
        rows = []
        for (filename, line, name), (primitive, calls, own, cumulative, _callers) in stats.stats.items():
            rows.append({
                "file": source_label(filename), "line": line, "function": name[:200],
                "primitive_calls": primitive, "calls": calls,
                "self_seconds": own, "cumulative_seconds": cumulative,
            })
        rows.sort(key=lambda row: (-row["cumulative_seconds"], row["file"], row["line"]))
        receipt = {
            "schema_version": 1, "diagnostic_only": True,
            "performance_acceptance": False, "scientific_admission": False,
            "scope": "Python parent only; native and R children require separate profiles",
            "status": "completed" if kind is None else "failed",
            "exception_type": None if kind is None else kind.__name__,
            "elapsed_instrumented_seconds": elapsed,
            "own_process": counter_delta(self.before, after),
            "rss_scope": "Linux lifetime own-process high-water; not stage or process-tree peak",
            "io_scope": "own-process storage counters; cache hits are not physical storage reads",
            "python_allocations": memory,
            "allocation_scope": "tracemalloc Python allocator only; native heap and copies unavailable",
            "functions_total": len(rows), "functions_retained": min(MAX_FUNCTIONS, len(rows)),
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
    if any(path.is_symlink() or not path.is_file() or path.stat().st_size > 65536
           for path in (metadata, functions)):
        raise ValueError("R profile missing, linked or oversized")
    try:
        with metadata.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream, delimiter="\t", strict=True)
            if reader.fieldnames != ["metric", "value"]:
                raise ValueError("invalid R profile metadata fields")
            rows = list(reader)
        required = {"sampling_seconds", "interval_seconds", "memory_profiling", "completed"}
        if len(rows) != 4 or any(
            set(row) != {"metric", "value"} or any(value is None for value in row.values())
            for row in rows
        ):
            raise ValueError("invalid R profile metadata")
        values = {row["metric"]: float(row["value"]) for row in rows}
        if (set(values) != required or any(not math.isfinite(value) for value in values.values())
                or values["sampling_seconds"] <= 0 or values["interval_seconds"] != 0.01
                or values["memory_profiling"] not in (0, 1) or values["completed"] != 1):
            raise ValueError("incomplete or invalid R profile")
        fields = ["function", "total_seconds", "self_seconds", "positive_memory_delta_mib"]
        with functions.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream, delimiter="\t", strict=True)
            if reader.fieldnames != fields:
                raise ValueError("invalid R function fields")
            result = []
            for row in reader:
                if (set(row) != set(fields) or any(value is None for value in row.values())
                        or len(result) >= MAX_R_ROWS or not row["function"]
                        or len(row["function"]) > 200
                        or any(ord(c) < 32 for c in row["function"])):
                    raise ValueError("invalid R function record")
                total, own = float(row["total_seconds"]), float(row["self_seconds"])
                if (not all(math.isfinite(v) and v >= 0 for v in (total, own))
                        or own > total + 1e-9 or total > values["sampling_seconds"] + 1e-9):
                    raise ValueError("invalid R function timing")
                memory_text = row["positive_memory_delta_mib"]
                memory = None if memory_text == "" else float(memory_text)
                if (values["memory_profiling"] == 1 and
                        (memory is None or not math.isfinite(memory) or memory < 0)):
                    raise ValueError("invalid R memory observation")
                if values["memory_profiling"] == 0 and memory is not None:
                    raise ValueError("unsupported R memory claimed")
                result.append({
                    "function": row["function"], "total_seconds": total, "self_seconds": own,
                    "positive_memory_delta_mib": memory,
                })
        if not result:
            raise ValueError("R profile contains no sampled functions")
    except (csv.Error, TypeError) as error:
        raise ValueError("malformed R profile") from error
    return {
        "diagnostic_only": True, "performance_acceptance": False, "metrics": values,
        "scope": "Rprof sampled R call stacks; native C internals and transient allocations omitted",
        "memory_scope": "sampled positive heap changes in MiB; not allocation ownership or process RSS",
        "functions": result,
    }
