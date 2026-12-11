#!/usr/bin/env python3
"""Summarise captured public Actions metadata; no network, scheduler or write authority."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean, median
from typing import Any, cast

REPOSITORY = "edithatogo/rare-venomics"


def stamp(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("An explicit timezone is required")
    return result.astimezone(UTC)


def distribution(values: list[float]) -> dict[str, int | float | None]:
    ordered = sorted(values)
    return {
        "n": len(ordered),
        "mean": mean(ordered) if ordered else None,
        "median": median(ordered) if ordered else None,
        "p95_nearest_rank": ordered[math.ceil(len(ordered) * 0.95) - 1] if ordered else None,
        "maximum": max(ordered) if ordered else None,
    }


def measure(snapshot: dict[str, Any], start: str, end: str) -> dict[str, Any]:
    """Use main push runs only; elapsed and recovery are labelled metadata proxies."""
    left, right = stamp(start), stamp(end)
    observed = stamp(snapshot["observed_at"])
    runs = cast(list[dict[str, Any]], snapshot["runs"])
    if (
        type(snapshot["schema_version"]) is not int
        or snapshot["schema_version"] != 1
        or snapshot["repository"] != REPOSITORY
        or not left < right <= observed
        or len(runs) != snapshot["pagination"]["reported_total"]
        or len(runs) > 1000
    ):
        raise ValueError("Unsupported or incomplete capture/window")
    grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
    seen: set[int] = set()
    for run in runs:
        if (
            type(run["id"]) is not int
            or run["id"] <= 0
            or run["id"] in seen
            or type(run["workflow_id"]) is not int
            or run["workflow_id"] <= 0
            or run["event"] != "push"
            or run["head_branch"] != "main"
            or not run["html_url"].startswith(f"https://github.com/{REPOSITORY}/actions/runs/")
        ):
            raise ValueError("Duplicate or out-of-scope run")
        seen.add(run["id"])
        created = stamp(run["created_at"])
        started = stamp(run["run_started_at"]) if run.get("run_started_at") else None
        updated = stamp(run["updated_at"]) if run.get("updated_at") else None
        if (started is not None and started < created) or (
            updated is not None
            and (updated < created or (started is not None and updated < started))
        ):
            raise ValueError("Invalid provider run chronology")
        if left <= stamp(run["created_at"]) <= right:
            grouped[run["workflow_id"]].append(run)
    workflows: list[dict[str, Any]] = []
    for workflow_id, selected in sorted(grouped.items()):
        selected.sort(key=lambda run: (stamp(run["updated_at"] or run["created_at"]), run["id"]))
        queue: list[float] = []
        elapsed: list[float] = []
        recoveries: list[dict[str, Any]] = []
        incident: dict[str, Any] | None = None
        last_success: datetime | None = None
        outcomes: Counter[str] = Counter()
        post_window: Counter[str] = Counter()
        for run in selected:
            created = stamp(run["created_at"])
            started = stamp(run["run_started_at"]) if run.get("run_started_at") else None
            updated = stamp(run["updated_at"]) if run.get("updated_at") else None
            if started is not None and created <= started <= right:
                queue.append((started - created).total_seconds())
            outcome = run["conclusion"] or run["status"]
            if updated is not None and updated > right:
                outcomes["unknown_at_window_end"] += 1
                post_window[outcome] += 1
                continue
            if run["status"] == "completed" and updated is None:
                outcomes["unknown_completion_time"] += 1
                continue
            outcomes[outcome] += 1
            if run["status"] != "completed" or updated is None:
                continue
            if started is not None and started <= updated:
                elapsed.append((updated - started).total_seconds())
            if run["conclusion"] in {"failure", "timed_out"}:
                if incident is None:
                    incident = {
                        "first_failed_run": run["id"],
                        "first_failed_updated_at": run["updated_at"],
                        "failed_runs": 0,
                        "prior_success_in_window": last_success is not None,
                    }
                incident["failed_runs"] += 1
            elif run["conclusion"] == "success":
                last_success = updated
                if incident is not None:
                    interval = (
                        updated - stamp(incident["first_failed_updated_at"])
                    ).total_seconds()
                    recoveries.append(
                        {**incident, "recovered_by_run": run["id"], "seconds": interval}
                    )
                    incident = None
        workflows.append(
            {
                "workflow_id": workflow_id,
                "name": selected[-1]["name"],
                "path": selected[-1]["path"],
                "run_count": len(selected),
                "outcomes": dict(sorted(outcomes.items())),
                "post_window_outcomes": dict(sorted(post_window.items())),
                "queue_seconds": distribution(queue),
                "elapsed_upper_bound_seconds": distribution(elapsed),
                "last_success_updated_at": last_success.isoformat() if last_success else None,
                "success_age_seconds": (right - last_success).total_seconds()
                if last_success
                else None,
                "completed_recovery_proxy_seconds": distribution(
                    [r["seconds"] for r in recoveries]
                ),
                "recovery_pairs": recoveries,
                "unresolved_failure_episode": incident,
            }
        )
    return {
        "schema_version": 1,
        "repository": REPOSITORY,
        "window_start": start,
        "window_end": end,
        "captured_runs": len(runs),
        "selected_runs": sum(w["run_count"] for w in workflows),
        "workflows": workflows,
        "limitations": [
            "Read-only main-push observations; excludes PR, scheduled and manual runs.",
            "Window membership uses creation time; runs begun before the window are excluded.",
            "The provider returns the latest attempt per run, not every historical retry.",
            "Updated timestamps are completion upper bounds, not measured CPU or runner billing.",
            "Recovery pairs are failure-to-next-success proxies, not incident-confirmed MTTR.",
            "Completion-order timestamps handle overlapping runs; they cannot establish a repair cause.",
            "Unresolved and left-censored episodes are retained; cancellation is not recovery.",
            "No causal performance improvement, reliability guarantee or scientific acceptance.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    args = parser.parse_args(argv)
    if args.input.resolve() == args.output.resolve() or args.output.exists():
        raise ValueError("Preserve input and existing evidence")
    raw = args.input.read_bytes()
    result = measure(json.loads(raw), args.start, args.end)
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
