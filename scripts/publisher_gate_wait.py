#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound read-only recovery of the original Strict CI prerequisite on the hosted Linux job."""

import argparse
import json
import re
import signal
import subprocess
import time
from pathlib import Path
from types import FrameType
from typing import Any

import publisher_strict_gate as gate


def transient_read(
    error: subprocess.CalledProcessError | subprocess.TimeoutExpired, source: str
) -> str | None:
    """Recognise the two remote queries. Never expose a client diagnostic."""
    if error.cmd == ["git", "ls-remote", "--exit-code", "origin", "refs/heads/main"]:
        label = "remote main"
        code = 128
        pattern = (
            r"(?:remote: (?:Bad Gateway|Internal Server Error|Service Unavailable|Gateway Timeout)\r?\n)?"
            r"fatal: unable to access '[^'\r\n]+': The requested URL returned error: (?:500|502|503|504)"
        )
    elif error.cmd == [
        "gh",
        "api",
        f"repos/{gate.REPOSITORY}/actions/workflows/ci.yml/runs?head_sha={source}&event=push&per_page=20",
    ]:
        label = "Strict CI"
        code = 1
        pattern = r"(?:gh: [^\r\n]*\(HTTP (?:500|502|503|504)\)|(?:gh: )?HTTP (?:500|502|503|504): [^\r\n]*)"
    else:
        return None
    if isinstance(error, subprocess.TimeoutExpired):
        return label
    message = (error.stderr or "").strip()
    if (
        error.returncode == code
        and len(re.findall(r"\b[1-5]\d{2}\b", message)) == 1
        and re.fullmatch(pattern, message)
    ):
        return label
    return None


def expired(_number: int = 0, _frame: FrameType | None = None) -> None:
    raise gate.GateError("Strict CI wait timed out")


def prerequisite(source: str) -> dict[str, Any]:
    """Recheck the entire gate after an interrupted read under one original deadline."""
    started = time.monotonic()
    deadline = started + gate.WAIT_SECONDS
    delays = iter((2, 5))
    while True:
        if time.monotonic() >= deadline:
            expired()
        try:
            receipt = gate.wait_for_strict(source)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            label = transient_read(error, source)
            delay = next(delays, None)
            if not label or delay is None:
                raise
            if time.monotonic() + delay >= deadline:
                expired()
            print(f"Temporary {label} read failure. Rechecking prerequisite in {delay}s.")
            time.sleep(delay)
            continue
        finished = time.monotonic()
        if finished >= deadline:
            expired()
        # Keep the successful gate's poll count and report total wall time, including retries.
        return {**receipt, "elapsed_seconds": round(finished - started, 3)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args(argv)
    receipt: dict[str, Any] = {
        "schema_version": 1,
        "status": "failed",
        "source_revision": args.source_revision
        if re.fullmatch(r"[0-9a-f]{40}", args.source_revision)
        else None,
        "scientific_admission": False,
    }
    # An original gate call can wait on pending CI. Bound all calls together on this Linux job.
    prior = signal.signal(signal.SIGALRM, expired)
    try:
        signal.alarm(gate.WAIT_SECONDS)
        try:
            result = prerequisite(args.source_revision)
        finally:
            signal.alarm(0)
        receipt = result
        print("Exact current-main Strict CI completed successfully.")
        return 0
    except (gate.GateError, OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        receipt["failure_type"] = type(exc).__name__
        if isinstance(exc, gate.GateError):
            receipt["reason"] = str(exc)
        print("Publisher prerequisite failed. No publication is authorised.")
        return 1
    finally:
        signal.signal(signal.SIGALRM, prior)
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
