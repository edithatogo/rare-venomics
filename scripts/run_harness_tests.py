#!/usr/bin/env python3
"""Run harness tests with two frozen legacy modules in separate processes."""

from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
import unittest
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISOLATED_MODULES = (
    "test_t06_toxicology_reference_audit",
    "test_v02_molecular_reference",
)


class SharedTestLoader(unittest.TestLoader):
    def _match_path(self, path: str, full_path: str, pattern: str) -> bool:
        # unittest provides this hook to choose files before importing them.
        isolated = (ROOT / "scripts/tests" / f"{name}.py" for name in ISOLATED_MODULES)
        return Path(full_path) not in isolated and fnmatch(path, pattern)


def run_group(group: str) -> int:
    directory = ROOT / "scripts/tests"
    if group == "shared":
        suite = SharedTestLoader().discover(str(directory))
    elif (directory / f"{group}.py").is_file():
        # Select only this module, including its load_tests hook, without
        # recursively rediscovering same-named files in nested packages.
        sys.path.insert(0, str(directory))
        suite = unittest.TestLoader().loadTestsFromName(group)
    else:
        suite = unittest.TestSuite()
    if not suite.countTestCases():
        print(f"No tests discovered for harness group {group}", file=sys.stderr)
        return 1
    return int(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--group", choices=("shared", *ISOLATED_MODULES), help="internal child entry"
    )
    args = parser.parse_args(argv)
    if args.group is not None:
        return run_group(args.group)

    failed = False
    for group in ("shared", *ISOLATED_MODULES):
        command = [
            sys.executable,
            "-m",
            "coverage",
            "run",
            "--append",
            str(ROOT / "scripts/run_harness_tests.py"),
            "--group",
            group,
        ]
        print(f"Harness group {group}: {shlex.join(command)}", flush=True)
        try:
            code = subprocess.run(command, cwd=ROOT, check=False).returncode
        except OSError as exc:
            print(f"Harness group {group} could not start: {exc!r}", file=sys.stderr)
            code = 127
        print(f"{group}: {'FAILED' if code else 'passed'} ({code})", flush=True)
        failed = failed or code != 0
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
