"""Run bounded native-reader diagnostics on the invented SRS-01 corpus only."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import resource
import subprocess
import time
from collections import Counter
from functools import partial
from pathlib import Path

from idat_conformance_cases import Case, Row, cases, write_corpus


def parse_rows(data: bytes) -> tuple[Row, ...]:
    rows = []
    for line in data.splitlines():
        fields = line.split(b"\t")
        if len(fields) != 4 or any(not field.isdigit() for field in fields):
            raise ValueError("non-integer or malformed row")
        address, mean, sd, beads = map(int, fields)
        if address > 2**32 - 1 or mean > 65535 or sd > 65535 or beads > 255:
            raise ValueError("out-of-range integer field")
        rows.append((address, mean, sd, beads))
    if not rows:
        raise ValueError("empty numeric result")
    return tuple(rows)


def classify(case: Case, code: int, stdout: bytes) -> tuple[str, tuple[Row, ...] | None]:
    if code < 0:
        return "signal", None
    if code == 1 and not stdout:
        return ("rejected" if case.disposition == "reject" else "unexpected_reject"), None
    if code == 65:
        return "incomplete_output", None
    if code:
        return "adapter_error", None
    try:
        rows = parse_rows(stdout)
    except ValueError:
        return "invalid_output", None
    if case.disposition == "reject":
        return "unexpected_accept", rows
    return ("numeric_match" if rows == case.rows else "numeric_mismatch"), rows


def selected(engine: str, case: Case) -> bool:
    if engine == "c":
        return True
    if engine == "r":
        return case.disposition == "accept_numeric"
    if engine == "cyanea":
        return not case.name.endswith(".gz") and case.disposition == "accept_numeric"
    raise ValueError("unsupported engine")


def limits(*, sanitizers: bool = False) -> None:
    memory = 4 * 1024**3
    output = 1024**2
    # ASan reserves a large virtual shadow region. Its hard RSS limit below
    # bounds physical memory instead; ordinary readers keep the original cap.
    if not sanitizers:
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_FSIZE, (output, output))
    resource.setrlimit(resource.RLIMIT_CPU, (40, 40))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def observe(
    case: Case,
    path: Path,
    command: list[str],
    output: Path,
    *,
    timeout: float,
    sanitizers: bool = False,
) -> dict:
    if sanitizers and platform.system() != "Linux":
        raise ValueError("sanitizer qualification requires the Linux reference runner")
    if path.read_bytes() != case.payload:
        raise ValueError("input differs from invented fixture")
    output.mkdir(parents=True, exist_ok=False)
    out, err = output / "stdout.tsv", output / "stderr.txt"
    started = time.monotonic()
    code = None
    rows = None
    with out.open("wb") as stdout, err.open("wb") as stderr:
        try:
            process = subprocess.run(
                [*command, str(path.resolve())],
                stdout=stdout,
                stderr=stderr,
                timeout=timeout,
                preexec_fn=partial(limits, sanitizers=True) if sanitizers else limits,
                env={
                    **os.environ,
                    "ASAN_OPTIONS": "halt_on_error=1:abort_on_error=0:exitcode=86:detect_leaks=0:hard_rss_limit_mb=4096",
                    "UBSAN_OPTIONS": "halt_on_error=1:exitcode=87:print_stacktrace=1",
                }
                if sanitizers
                else None,
                check=False,
            )
            code = process.returncode
            status, rows = classify(case, code, out.read_bytes())
        except subprocess.TimeoutExpired:
            status = "timeout"
        except OSError:
            status = "launch_error"
    # An ASan startup failure or finding may exit 1 with no stdout. It must
    # never be mistaken for an ordinary parser rejection on malformed input.
    if re.search(
        rb"AddressSanitizer|LeakSanitizer|UndefinedBehaviorSanitizer|runtime error:|Sanitizer CHECK failed",
        err.read_bytes(),
    ):
        status, rows = "sanitizer_failure", None
    return {
        "name": case.name,
        "expected": case.disposition,
        "status": status,
        "exit_code": code,
        "rows": rows,
        "elapsed_seconds": time.monotonic() - started,
        "input_sha256": hashlib.sha256(case.payload).hexdigest(),
        "stdout_sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
        "stderr_sha256": hashlib.sha256(err.read_bytes()).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("c", "r", "cyanea"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sanitizers", action="store_true")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.sanitizers and (args.engine != "c" or platform.system() != "Linux"):
        parser.error("--sanitizers requires the C engine on Linux")
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("adapter command required")
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    corpus = root / "corpus"
    write_corpus(corpus)
    results = []
    for case in cases():
        if selected(args.engine, case):
            results.append(
                observe(
                    case,
                    corpus / case.name,
                    command,
                    root / "cases" / case.name,
                    timeout=45,
                    sanitizers=args.sanitizers,
                )
            )
        else:
            results.append(
                {"name": case.name, "expected": case.disposition, "status": "not_run_scope"}
            )
    summary = Counter(item["status"] for item in results)
    failed = sum(
        summary[k]
        for k in ("launch_error", "timeout", "signal", "adapter_error", "sanitizer_failure")
    )
    completed = failed == 0 and sum(summary.values()) == len(cases())
    manifest_bytes = (corpus / "manifest.json").read_bytes()
    receipt = {
        "schema_version": 1,
        "diagnostic_completed": completed,
        "engine": args.engine,
        "python": platform.python_version(),
        "command": command,
        "sanitizers": ["address", "undefined"] if args.sanitizers else [],
        "memory_limit": {
            "bytes": 4 * 1024**3,
            "mechanism": "asan_hard_rss_limit" if args.sanitizers else "rlimit_as",
        },
        "corpus_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "summary": dict(summary),
        "results": results,
        "scope": "numeric reader diagnostic only; pair, metadata, real arrays not qualified",
        "reader_qualified": False,
        "scientific_admission": False,
    }
    (root / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(dict(summary), sort_keys=True))
    # A native discrepancy is an observed result, not a successful method gate.
    return int(not completed)


if __name__ == "__main__":
    raise SystemExit(main())
