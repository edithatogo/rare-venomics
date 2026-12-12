"""Bounded fault-seeding qualification, in child memory only; production bytes stay intact."""

import argparse
import hashlib
import io
import json
import platform
import subprocess
import sys
import time
import types
import unittest
from datetime import UTC, datetime
from pathlib import Path

import test_assurance_invariants as properties

ROOT = Path(__file__).resolve().parents[2]
TARGETS = {
    "PUBLISHER": "tools/hf-release/publisher.py",
    "ARCHIVE": "scripts/cohort_archive_preflight.py",
    "TRANSFER": "scripts/cohort_transfer.py",
}
MUTATIONS = (
    (
        "path-reserved-component",
        "PUBLISHER",
        'or any(p in (".", "..", ".git") for p in path.parts)',
        "or False",
    ),
    ("manifest-duplicate-destination", "PUBLISHER", "if destination in seen:", "if False:"),
    ("manifest-duplicate-json-key", "PUBLISHER", "if key in result:", "if False:"),
    ("transport-content-hash", "PUBLISHER", 'or digest.hexdigest() != obj["sha256"]:', "or False:"),
    ("archive-expansion-bound", "ARCHIVE", "if size > MAX_IDAT:", "if False:"),
    (
        "archive-duplicate-selection",
        "ARCHIVE",
        "if not member.isfile() or name.name in found:",
        "if not member.isfile():",
    ),
    (
        "duplicate-pair-threshold",
        "ARCHIVE",
        "sum(n > 1 for n in Counter(pairs).values())",
        "sum(n > 2 for n in Counter(pairs).values())",
    ),
    (
        "bh-complete-family",
        "TRANSFER",
        "probabilities[index] * len(result) / rank",
        "probabilities[index] / rank",
    ),
    (
        "direction-zero-denominator",
        "TRANSFER",
        '"direction_denominator": same + opposite,',
        '"direction_denominator": same + opposite + zero,',
    ),
    (
        "bh-inclusive-threshold",
        "TRANSFER",
        "        if adjusted[probe] <= 0.05:\n",
        "        if adjusted[probe] < 0.05:\n",
    ),
    (
        "recovery-no-overwrite",
        "PUBLISHER",
        "if no_overwrite and api.get_paths_info(",
        "if False and api.get_paths_info(",
    ),
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_suite():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(properties.AssuranceProperties)
    output = io.StringIO()
    result = unittest.TextTestRunner(stream=output, verbosity=0).run(suite)
    return {
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "failed_tests": [test.id() for test, _ in result.failures],
        "error_tests": [test.id() for test, _ in result.errors],
    }


def classify(result):
    if (
        type(result) is not dict
        or any(
            type(result.get(key)) is not int or result[key] < 0
            for key in ("tests_run", "failures", "errors", "skipped")
        )
        or result["tests_run"] != 10
        or result["skipped"]
        or result["errors"]
    ):
        return "error"
    return "killed" if result["failures"] else "survived"


def run_child(identifier):
    if identifier == "baseline":
        return run_suite()
    selected = [mutation for mutation in MUTATIONS if mutation[0] == identifier]
    if len(selected) != 1:
        raise ValueError("unknown mutation")
    _, target, before, after = selected[0]
    path = ROOT / TARGETS[target]
    original = path.read_text(encoding="utf-8")
    if original.count(before) != 1:
        raise ValueError("mutation no longer identifies exactly one source expression")
    mutated = original.replace(before, after, 1)
    name = "assurance_isolated_mutant"
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    previous = getattr(properties, target)
    try:
        exec(compile(mutated, str(path), "exec"), module.__dict__)
        setattr(properties, target, module)
        result = run_suite()
    finally:
        setattr(properties, target, previous)
        del sys.modules[name]
    return {
        **result,
        "original_sha256": hashlib.sha256(original.encode()).hexdigest(),
        "mutated_sha256": hashlib.sha256(mutated.encode()).hexdigest(),
    }


def execute_child(identifier):
    command = [sys.executable, str(Path(__file__).resolve()), "--child", identifier]
    started = time.monotonic()
    try:
        process = subprocess.run(command, capture_output=True, timeout=30, check=False)
        if process.returncode != 0 or len(process.stdout) > 65536 or len(process.stderr) > 65536:
            result = {"status": "error", "reason": "child_process_failed_or_output_limit"}
        else:
            result = json.loads(process.stdout)
            result["status"] = classify(result)
    except subprocess.TimeoutExpired:
        result = {"status": "error", "reason": "child_timeout"}
    except (OSError, ValueError, TypeError):
        result = {"status": "error", "reason": "child_result_invalid"}
    return {**result, "id": identifier, "elapsed_seconds": round(time.monotonic() - started, 6)}


def qualify():
    paths = [
        *TARGETS.values(),
        "scripts/tests/test_assurance_invariants.py",
        "scripts/tests/qualify_assurance_mutations.py",
    ]
    before = {path: digest(ROOT / path) for path in paths}
    baseline = execute_child("baseline")
    mutations = []
    if baseline["status"] == "survived":
        mutations = [execute_child(mutation[0]) for mutation in MUTATIONS]
    after = {path: digest(ROOT / path) for path in paths}
    counts = {
        status: sum(row["status"] == status for row in mutations)
        for status in ("killed", "survived", "error")
    }
    passed = (
        baseline["status"] == "survived"
        and len(mutations) == len(MUTATIONS)
        and counts["killed"] == len(MUTATIONS)
        and before == after
    )
    return {
        "schema_version": 1,
        "observed_at": datetime.now(UTC).isoformat(),
        "status": "passed" if passed else "failed",
        "python": platform.python_version(),
        "scope": "invented_offline_properties_and_selected_in_memory_faults",
        "seed": properties.SEED,
        "examples_per_property": properties.EXAMPLES,
        "baseline": baseline,
        "mutations": mutations,
        "counts": counts,
        "source_sha256_before": before,
        "source_sha256_after": after,
        "production_bytes_unchanged": before == after,
        "limitations": [
            "Not exhaustive mutation coverage or a numerical-reference acceptance.",
            "No actual provider outage, publication or recovery was induced.",
            "No private scientific data or third-party source was executed.",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--child", choices=["baseline", *(m[0] for m in MUTATIONS)])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.child:
        print(json.dumps(run_child(args.child)))
        return 0
    if args.out is None:
        parser.error("--out is required outside child mode")
    result = qualify()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "counts": result["counts"]}))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
