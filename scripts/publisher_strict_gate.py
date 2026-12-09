"""Wait read-only for successful Strict CI on the exact current publication source."""

import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, cast

REPOSITORY = "edithatogo/rare-venomics"
REPOSITORY_ID = 1467227964
WORKFLOW_ID = 426826710
WORKFLOW_PATH = ".github/workflows/ci.yml"
PUBLISHER_REF = f"{REPOSITORY}/.github/workflows/publish-hf.yml@refs/heads/main"
WAIT_SECONDS = 2700
POLL_SECONDS = 20


class GateError(ValueError):
    """A failed or indeterminate prerequisite must not authorise publication."""


def require_context(source_revision: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", source_revision):
        raise GateError("invalid source revision")
    expected = {
        "GITHUB_REPOSITORY": REPOSITORY,
        "GITHUB_REPOSITORY_ID": str(REPOSITORY_ID),
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": source_revision,
        "GITHUB_WORKFLOW_REF": PUBLISHER_REF,
    }
    if any(os.environ.get(name) != value for name, value in expected.items()):
        raise GateError("publisher context differs")
    if os.environ.get("GITHUB_EVENT_NAME") not in {"push", "schedule", "workflow_dispatch"}:
        raise GateError("publisher event differs")


def successful_run(payload: object, source_revision: str) -> dict[str, Any] | None:
    """Validate the complete bounded query, then inspect its newest run."""
    if not isinstance(payload, dict):
        raise GateError("invalid Strict CI response")
    document = cast(dict[str, Any], payload)
    raw_runs = document.get("workflow_runs")
    if not isinstance(raw_runs, list):
        raise GateError("invalid Strict CI response")
    entries = cast(list[Any], raw_runs)
    if type(document.get("total_count")) is not int or document["total_count"] != len(entries):
        raise GateError("incomplete Strict CI response")
    seen: set[int] = set()
    runs: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise GateError("invalid Strict CI run")
        run = cast(dict[str, Any], entry)
        expected = {
            "workflow_id": WORKFLOW_ID,
            "name": "Strict CI",
            "path": WORKFLOW_PATH,
            "event": "push",
            "head_branch": "main",
            "head_sha": source_revision,
        }
        if any(
            type(run.get(name)) is not type(value) or run[name] != value
            for name, value in expected.items()
        ):
            raise GateError("Strict CI identity differs")
        for name in ("repository", "head_repository"):
            raw_repository = run.get(name)
            if not isinstance(raw_repository, dict):
                raise GateError("Strict CI repository differs")
            repository = cast(dict[str, Any], raw_repository)
            if (
                type(repository.get("id")) is not int
                or repository["id"] != REPOSITORY_ID
                or repository.get("full_name") != REPOSITORY
            ):
                raise GateError("Strict CI repository differs")
        if type(run.get("id")) is not int or run["id"] <= 0 or run["id"] in seen:
            raise GateError("invalid or duplicate Strict CI run identity")
        if type(run.get("run_attempt")) is not int or run["run_attempt"] <= 0:
            raise GateError("invalid Strict CI attempt")
        seen.add(run["id"])
        runs.append(run)
    if not runs:
        return None
    run = max(runs, key=lambda item: item["id"])
    if not isinstance(run.get("status"), str):
        raise GateError("invalid Strict CI status")
    if run.get("status") == "completed":
        if run.get("conclusion") != "success":
            conclusion = run.get("conclusion")
            known_failures = {
                "failure",
                "cancelled",
                "timed_out",
                "neutral",
                "skipped",
                "action_required",
                "stale",
                "startup_failure",
            }
            reason = (
                conclusion
                if isinstance(conclusion, str) and conclusion in known_failures
                else "unknown"
            )
            raise GateError(f"Strict CI completed without success: {reason}")
        return run
    if run.get("status") not in {"queued", "in_progress", "waiting", "pending", "requested"}:
        raise GateError("unknown Strict CI status")
    if run.get("conclusion") is not None:
        raise GateError("unfinished Strict CI has a conclusion")
    return None


def read_command(command: list[str], deadline: float) -> str:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise GateError("Strict CI wait timed out")
    return subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        timeout=min(30, remaining),
    ).stdout


def require_current_source(source_revision: str, deadline: float) -> None:
    head = read_command(["git", "rev-parse", "HEAD"], deadline).strip()
    remote = read_command(
        ["git", "ls-remote", "--exit-code", "origin", "refs/heads/main"], deadline
    ).split()
    if head != source_revision or remote != [source_revision, "refs/heads/main"]:
        raise GateError("publication source is no longer current main")


def wait_for_strict(source_revision: str) -> dict[str, Any]:
    require_context(source_revision)
    started = time.monotonic()
    deadline = started + WAIT_SECONDS
    polls = 0
    while True:
        require_current_source(source_revision, deadline)
        response = read_command(
            [
                "gh",
                "api",
                f"repos/{REPOSITORY}/actions/workflows/ci.yml/runs"
                f"?head_sha={source_revision}&event=push&per_page=20",
            ],
            deadline,
        )
        polls += 1
        run = successful_run(json.loads(response), source_revision)
        if run is not None:
            # Recheck after the API read; source advancement cannot be a success.
            require_current_source(source_revision, deadline)
            return {
                "schema_version": 1,
                "status": "passed",
                "source_revision": source_revision,
                "strict_workflow_id": WORKFLOW_ID,
                "strict_run_id": run["id"],
                "strict_run_attempt": run["run_attempt"],
                "strict_status": run["status"],
                "strict_conclusion": run["conclusion"],
                "polls": polls,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "scientific_admission": False,
            }
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise GateError("Strict CI wait timed out")
        time.sleep(min(POLL_SECONDS, remaining))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args(argv)
    receipt = {
        "schema_version": 1,
        "status": "failed",
        "source_revision": args.source_revision
        if re.fullmatch(r"[0-9a-f]{40}", args.source_revision)
        else None,
        "scientific_admission": False,
    }
    try:
        receipt = wait_for_strict(args.source_revision)
        print("Exact current-main Strict CI completed successfully.")
        return 0
    except (GateError, OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        receipt["failure_type"] = type(exc).__name__
        # API/process details can contain request information; retain only controlled reasons.
        if isinstance(exc, GateError):
            receipt["reason"] = str(exc)
        print("Publisher prerequisite failed; no publication is authorised.")
        return 1
    finally:
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
