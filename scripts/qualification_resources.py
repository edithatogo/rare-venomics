"""Sample aggregate Linux counters during the original T07 hosted job steps."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, NamedTuple, cast

INTERVAL = 2
PERIOD_NS = INTERVAL * 10**9
PREFIX = "T07_RESOURCE_V1 "


class Sample(NamedTuple):
    """One sequential read of runner counters, timestamped at completion."""

    at: int
    busy: tuple[int, ...]
    memory: int
    occupied: int
    devices: tuple[str, ...]
    read: tuple[int, ...]
    written: tuple[int, ...]
    shared_storage: bool


def natural(value: str) -> int:
    if not re.fullmatch(r"[0-9]{1,20}", value):
        raise ValueError("invalid Linux counter")
    return int(value)


def root_storage() -> bool:
    """Whether the named workload locations share the observed filesystem."""
    try:
        device = Path("/").stat().st_dev
        locations = (
            Path.cwd(),
            Path.home(),
            Path("/tmp"),
            Path(os.environ["RUNNER_TEMP"]),
            Path(os.environ["RUNNER_TOOL_CACHE"]),
            Path("/var/lib/docker"),
        )
        return all(path.stat().st_dev == device for path in locations)
    except (OSError, KeyError):
        return False


def read_host(proc: Path = Path("/proc"), block: Path = Path("/sys/block")) -> Sample:
    """Measure the whole hosted VM. Avoid process names, arguments and file paths."""
    cpu = (proc / "stat").read_text().splitlines()[0].split()
    if len(cpu) < 8 or cpu[0] != "cpu":
        raise ValueError("missing aggregate CPU counters")
    busy = tuple(natural(cpu[i]) for i in (1, 2, 3, 6, 7))
    memory: dict[str, int] = {}
    for row in (proc / "meminfo").read_text().splitlines():
        fields = row.split()
        if fields[0] in ("MemTotal:", "MemAvailable:"):
            if len(fields) != 3 or fields[2] != "kB" or fields[0] in memory:
                raise ValueError("invalid memory counter")
            memory[fields[0]] = natural(fields[1]) * 1024
    if len(memory) != 2 or memory["MemTotal:"] < memory["MemAvailable:"]:
        raise ValueError("missing or inconsistent memory counters")
    disks: dict[str, tuple[int, int]] = {}
    for row in (proc / "diskstats").read_text().splitlines():
        fields = row.split()
        if len(fields) >= 3 and (block / fields[2] / "device").is_dir():
            key = f"{natural(fields[0])}:{natural(fields[1])}"
            if key in disks or len(fields) < 10:
                raise ValueError("invalid whole-device counters")
            disks[key] = natural(fields[5]), natural(fields[9])
    if not disks:
        raise ValueError("missing block device counters")
    devices = tuple(sorted(disks))
    read = tuple(disks[d][0] for d in devices)
    written = tuple(disks[d][1] for d in devices)
    storage = os.statvfs("/")
    occupied = (storage.f_blocks - storage.f_bfree) * storage.f_frsize
    return Sample(
        time.monotonic_ns(),
        busy,
        memory["MemTotal:"] - memory["MemAvailable:"],
        occupied,
        devices,
        read,
        written,
        root_storage(),
    )


def summarize(samples: list[Sample]) -> dict[str, int | bool]:
    """Keep sample gaps and high-water observations distinct from exact peaks."""
    if len(samples) < 2:
        raise ValueError("incomplete interval")
    first, last = samples[0], samples[-1]
    gaps: list[int] = []
    for before, after in zip(samples[:-1], samples[1:], strict=True):
        if (
            after.at <= before.at
            or before.devices != after.devices
            or any(
                y < x
                for x, y in zip(
                    before.busy + before.read + before.written,
                    after.busy + after.read + after.written,
                    strict=True,
                )
            )
        ):
            raise ValueError("counter scope changed or counter went backwards")
        gaps.append(after.at - before.at)
    if any(gap < PERIOD_NS for gap in gaps[:-1]):
        raise ValueError("short scheduled sample interval")
    return {
        "samples": len(samples),
        "target_period_s": INTERVAL,
        "largest_gap_ns": max(gaps),
        "gap_detected": max(gaps) > 2 * PERIOD_NS,
        "interval_ns": last.at - first.at,
        "ticks_per_second": os.sysconf("SC_CLK_TCK"),
        "busy_ticks": sum(last.busy) - sum(first.busy),
        "read_bytes": (sum(last.read) - sum(first.read)) * 512,
        "written_bytes": (sum(last.written) - sum(first.written)) * 512,
        "device_count": len(last.devices),
        "root_storage_verified": all(s.shared_storage for s in samples),
        "memory_used_max_bytes": max(x.memory for x in samples),
        "occupied_growth_max_bytes": max(x.occupied for x in samples) - first.occupied,
    }


def matrix_member(job: str) -> str:
    """Distinguish simultaneous members of the two named job matrices."""
    if job == "known-truth-batches":
        batch = os.environ.get("BATCH_INDEX", "")
        if not re.fullmatch(r"[0-7]", batch):
            raise ValueError("invalid qualification batch")
        return batch
    if job == "rust-portability":
        arch = os.environ.get("RUNNER_ARCH")
        version = os.environ.get("QUALIFICATION_RUST", "")
        if arch not in ("X64", "ARM64") or not re.fullmatch(
            r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}", version
        ):
            raise ValueError("invalid portability matrix")
        return f"{arch}-{version}"
    return "single"


def unique_fields(fields: list[tuple[str, object]]) -> dict[str, object]:
    values = dict(fields)
    if len(values) != len(fields):
        raise ValueError("duplicate receipt field")
    return values


def identity() -> dict[str, str]:
    """Bind to the hosted checkout and invocation. No environment dump."""
    source = os.environ["GITHUB_SHA"]
    job = os.environ["GITHUB_JOB"]
    run = os.environ["GITHUB_RUN_ID"]
    attempt = os.environ["GITHUB_RUN_ATTEMPT"]
    if (
        os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
        or os.environ.get("RUNNER_OS") != "Linux"
        or not re.fullmatch("[a-z][a-z0-9-]{1,63}", job)
        or not re.fullmatch("[a-f0-9]{40}", source)
        or not re.fullmatch("[1-9][0-9]{0,19}", run)
        or not re.fullmatch("[1-9][0-9]{0,19}", attempt)
    ):
        raise ValueError("expected a hosted Linux job")
    return {
        "checkout": source,
        "job": job,
        "matrix": matrix_member(job),
        "run": run,
        "attempt": attempt,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }


def write(path: Path, row: dict[str, object]) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(row, sort_keys=True, allow_nan=False))
    temp.replace(path)


def observe(folder: Path, binding: dict[str, str]) -> None:
    """Bracket the original steps with fresh samples, including the last upload."""
    folder.mkdir(mode=0o700)
    begin = time.time_ns()
    samples = [read_host()]
    write(folder / "ready", dict(binding))
    while not (folder / "finish").exists():
        time.sleep(INTERVAL)
        samples.append(read_host())
        if len(samples) > 1400:
            raise ValueError("sample limit exceeded")
    samples.append(read_host())
    write(
        folder / "result",
        {
            "identity": binding,
            "start_utc_ns": begin,
            "end_utc_ns": time.time_ns(),
            "counters": summarize(samples),
            "scope": "hosted_vm_after_checkout",
            "performance_qualified": False,
        },
    )


def wait_for(path: Path) -> str:
    for _ in range(100):
        if path.is_file():
            if path.stat().st_size > 2048:
                raise ValueError("oversized receipt")
            return path.read_text()
        time.sleep(0.1)
    raise ValueError("no hosted sampler response")


def possible_interval(samples: int, elapsed: int, largest_gap: int) -> bool:
    """Check whether a sequence of scheduled reads and one final read could fit."""
    if not 2 <= samples <= 1401 or not 0 < largest_gap <= elapsed:
        return False
    if samples == 2:
        return elapsed == largest_gap
    # All but the final gap include a full wait. The minimum puts the largest
    # gap among those waits and leaves one nanosecond for the unslept read.
    minimum = largest_gap + (samples - 3) * PERIOD_NS + 1
    return largest_gap >= PERIOD_NS and minimum <= elapsed <= (samples - 1) * largest_gap


def checked(content: str, binding: dict[str, str]) -> str:
    """Allow only numeric observations and the current, verified public identity."""
    raw: object = json.loads(content, object_pairs_hook=unique_fields)
    if not isinstance(raw, dict):
        raise ValueError("expected an observation record")
    data = cast(dict[str, Any], raw)
    if data.get("identity") != binding:
        raise ValueError("wrong receipt identity")
    keys = {"identity", "start_utc_ns", "end_utc_ns", "counters", "scope", "performance_qualified"}
    if (
        set(data) != keys
        or data["scope"] != "hosted_vm_after_checkout"
        or data["performance_qualified"] is not False
    ):
        raise ValueError("unexpected observation scope")
    if (
        type(data["start_utc_ns"]) is not int
        or type(data["end_utc_ns"]) is not int
        or not 0 < data["start_utc_ns"] < data["end_utc_ns"]
    ):
        raise ValueError("invalid wall-clock interval")
    numbers = {
        "samples",
        "target_period_s",
        "largest_gap_ns",
        "interval_ns",
        "ticks_per_second",
        "busy_ticks",
        "read_bytes",
        "written_bytes",
        "device_count",
        "memory_used_max_bytes",
        "occupied_growth_max_bytes",
    }
    if not isinstance(data["counters"], dict):
        raise ValueError("expected a counter record")
    counters = cast(dict[str, Any], data["counters"])
    if (
        set(counters) != numbers | {"gap_detected", "root_storage_verified"}
        or type(counters["root_storage_verified"]) is not bool
        or any(type(counters[k]) is not int or not 0 <= counters[k] < 2**64 for k in numbers)
        or counters["device_count"] < 1
        or counters["target_period_s"] != INTERVAL
        or counters["ticks_per_second"] < 1
        or not possible_interval(
            counters["samples"], counters["interval_ns"], counters["largest_gap_ns"]
        )
        or counters["memory_used_max_bytes"] % 1024
        or counters["read_bytes"] % 512
        or counters["written_bytes"] % 512
        or counters["gap_detected"] is not (counters["largest_gap_ns"] > 2 * PERIOD_NS)
    ):
        raise ValueError("invalid hosted counters")
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def main(mode: str) -> None:
    binding = identity()
    folder = Path(os.environ["RUNNER_TEMP"]) / "t07-usage"
    if mode == "sample":
        observe(folder, binding)
        return
    if (
        mode not in ("ready", "finish")
        or json.loads(wait_for(folder / "ready"), object_pairs_hook=unique_fields) != binding
    ):
        raise ValueError("wrong operation or sampler identity")
    if mode == "finish":
        (folder / "finish").touch(exist_ok=False)
        content = wait_for(folder / "result")
        print(PREFIX + checked(content, binding))


if __name__ == "__main__":
    main(sys.argv[1])
