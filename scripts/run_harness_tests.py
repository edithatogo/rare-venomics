#!/usr/bin/env python3
"""Run harness tests with two frozen legacy modules in separate processes."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from bisect import bisect_right
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatch
from pathlib import Path

from coverage import CoverageData

ROOT = Path(__file__).resolve().parents[1]
ISOLATED_MODULES = (
    "test_t06_toxicology_reference_audit",
    "test_v02_molecular_reference",
)
SHARDS = ("shared-a", "shared-f", "shared-m", "shared-r")
PUBLISHER_GROUPS = tuple(f"publisher-{i}" for i in range(len(SHARDS)))
# Reserve time for coverage collection inside the verifier's 1,200-second limit.
WORKER_BUDGET = 1170


def shard(name: str) -> str:
    return SHARDS[bisect_right(("test_f", "test_m", "test_r"), name)]


def shared_groups() -> tuple[str, ...]:
    directory = ROOT / "scripts/tests"
    # Package load_tests hooks run before _match_path. Discover packages only once.
    if any(directory.glob("*/__init__.py")):
        return ("shared",)
    present = {
        shard(path.name)
        for path in directory.glob("test*.py")
        if path.is_file() and path.stem not in ISOLATED_MODULES
    }
    return SHARDS if len(present) == len(SHARDS) else ("shared",)


class SharedTestLoader(unittest.TestLoader):
    def __init__(self, group: str) -> None:
        super().__init__()
        self.group = group

    def _match_path(self, path: str, full_path: str, pattern: str) -> bool:
        # unittest provides this hook to choose files before importing them.
        isolated = (ROOT / "scripts/tests" / f"{name}.py" for name in ISOLATED_MODULES)
        return (
            Path(full_path) not in isolated
            and fnmatch(path, pattern)
            and (self.group == "shared" or self.group == shard(path))
        )


def cases(suite: unittest.TestSuite) -> Iterator[unittest.TestCase]:
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test


def run_group(group: str, receipt: Path | None = None) -> int:
    directory = ROOT / "scripts/tests"
    inventory: list[str] = []
    if group in PUBLISHER_GROUPS:
        # One large module dominates this suite. Keep the same discovery
        # order in every process and divide the cases within that module.
        discovered = unittest.TestLoader().discover(str(ROOT / "tools/hf-release/tests"))
        tests = list(cases(discovered))
        inventory = [case.id() for case in tests]
        index = PUBLISHER_GROUPS.index(group)
        suite = unittest.TestSuite(tests[index :: len(PUBLISHER_GROUPS)])
    elif group == "shared" or group in SHARDS:
        suite = SharedTestLoader(group).discover(str(directory))
    elif (directory / f"{group}.py").is_file():
        # Select only this module, including its load_tests hook, without
        # recursively rediscovering same-named files in nested packages.
        sys.path.insert(0, str(directory))
        suite = unittest.TestLoader().loadTestsFromName(group)
    else:
        suite = unittest.TestSuite()
    expected = suite.countTestCases()
    if not expected:
        print(f"No tests discovered for harness group {group}", file=sys.stderr)
        return 1
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or result.testsRun != expected:
        print(f"{group} ran {result.testsRun} of {expected} tests", file=sys.stderr)
        return 1
    if receipt is not None:
        with receipt.open("x", encoding="utf-8") as stream:
            json.dump(inventory or expected, stream)
    return 0


def run_worker(group: str, directory: Path, deadline: float) -> int:
    command = [
        sys.executable,
        "-m",
        "coverage",
        "run",
        str(ROOT / "scripts/run_harness_tests.py"),
        "--group",
        group,
        "--receipt",
        str(directory / f"{group}.json"),
    ]
    print(f"Harness group {group}: {shlex.join(command)}", flush=True)
    try:
        with (
            (directory / f"{group}.out").open("wb") as out,
            (directory / f"{group}.err").open("wb") as err,
        ):
            return subprocess.run(
                command,
                cwd=ROOT,
                check=False,
                stdout=out,
                stderr=err,
                env={**os.environ, "COVERAGE_FILE": str(directory / group)},
                timeout=max(0, deadline - time.monotonic()),
            ).returncode
    except subprocess.TimeoutExpired:
        print(f"Harness group {group} timed out", file=sys.stderr)
        return 124
    except OSError as exc:
        print(f"Harness group {group} could not start: {exc!r}", file=sys.stderr)
        return 127


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--group",
        choices=("shared", *SHARDS, *ISOLATED_MODULES, *PUBLISHER_GROUPS),
        help="internal child entry",
    )
    parser.add_argument("--publisher", action="store_true", help="Run the offline publisher tests")
    parser.add_argument("--receipt", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.group is not None:
        return run_group(args.group, args.receipt)

    groups = PUBLISHER_GROUPS if args.publisher else (*shared_groups(), *ISOLATED_MODULES)
    deadline = time.monotonic() + WORKER_BUDGET
    failed = False
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        with ThreadPoolExecutor(max_workers=len(SHARDS)) as pool:
            workers = {
                group: pool.submit(run_worker, group, directory, deadline) for group in groups
            }
        # Preserve every group's diagnostics even if a coverage file is corrupt.
        for group in groups:
            for suffix, stream in (("out", sys.stdout), ("err", sys.stderr)):
                log = directory / f"{group}.{suffix}"
                if log.exists():
                    with log.open(encoding="utf-8", errors="backslashreplace") as source:
                        shutil.copyfileobj(source, stream)
        combined = CoverageData(basename=os.environ.get("COVERAGE_FILE"))
        combined.read()
        for group, worker in workers.items():
            code = worker.result()
            part = CoverageData(basename=directory / group)
            part.read()
            if part.lines(str(ROOT / "scripts/run_harness_tests.py")):
                combined.update(part)
            elif not code:
                print(f"No coverage for harness group {group}", file=sys.stderr)
                code = 1
            if not code and not (directory / f"{group}.json").is_file():
                print(f"No completion receipt for harness group {group}", file=sys.stderr)
                code = 1
            print(f"{group}: {'FAILED' if code else 'passed'} ({code})", flush=True)
            failed = failed or code != 0
        combined.write()
        if args.publisher and not failed:
            inventories = {(directory / f"{group}.json").read_bytes() for group in groups}
            if len(inventories) != 1:
                print("Publisher test discovery differed across workers", file=sys.stderr)
                failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
