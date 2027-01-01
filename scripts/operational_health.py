#!/usr/bin/env python3
"""Summarise captured public Actions metadata; no network, scheduler or write authority."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import mean, median
from typing import Any, cast

from a01_registry_policy_audit import parse_json_strict
from a07_workflow_health_monitor import (
    ACTIVE_RUN_STATUSES,
    COMPLETED_OUTCOMES,
    observed_outcome,
    parse_iso_utc,
)

REPOSITORY = "edithatogo/rare-venomics"
REPOSITORY_ID = 1467227964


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
        selected.sort(
            key=lambda run: (stamp(run.get("updated_at") or run["created_at"]), run["id"])
        )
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
            latest = updated or started or created
            outcome = observed_outcome(run, updated, latest, observed)
            if right < latest <= observed:
                outcomes["unknown_at_window_end"] += 1
                post_window[outcome] += 1
                continue
            outcomes[outcome] += 1
            if updated is None or outcome not in COMPLETED_OUTCOMES:
                continue
            if started is not None and started <= updated:
                elapsed.append((updated - started).total_seconds())
            if outcome in {"failure", "timed_out"}:
                if incident is None:
                    incident = {
                        "first_failed_run": run["id"],
                        "first_failed_updated_at": run["updated_at"],
                        "failed_runs": 0,
                        "prior_success_in_window": last_success is not None,
                    }
                incident["failed_runs"] += 1
            elif outcome == "success":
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


def _record(value: object, fields: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(cast(dict[str, Any], value)) != set(fields.split()):
        raise ValueError("Unexpected main activity capture fields")
    return cast(dict[str, Any], value)


def _items(value: object) -> list[object]:
    if not isinstance(value, list) or not value:
        raise ValueError("Missing Actions pages or runs")
    return cast(list[object], value)


RUN_COLUMNS = (
    "id workflow_id run_attempt head_sha head_branch html_url event "
    "created_at run_started_at updated_at status conclusion repository head_repository"
)


def _project(value: object, names: str) -> dict[str, Any]:
    """Require provider fields before discarding free text and other metadata."""
    if not isinstance(value, dict):
        raise ValueError("Expected a GitHub object")
    record = cast(dict[str, Any], value)
    if set(names.split()) - record.keys():
        raise ValueError("Incomplete GitHub object")
    return {name: record[name] for name in names.split()}


def _count(value: object) -> int:
    # Filtered GitHub queries cap results at 1,000. A full cap is ambiguous.
    if type(value) is not int or not 0 < value < 1000:
        raise ValueError("Empty, invalid or capped Actions response")
    return value


def _revision(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value) or value == "0" * 40:
        raise ValueError("Expected the exact main commit")
    return value


def capture_main(read: Callable[[str], bytes]) -> dict[str, Any]:
    """Reduce raw pages from a caller-supplied reader, retaining no run titles."""

    def fetch(path: str) -> object:
        payload = parse_json_strict(read(f"repos/{REPOSITORY}/{path}").decode("utf-8"))
        json.dumps(payload, allow_nan=False)
        return payload

    def tip() -> str:
        ref = _project(fetch("git/ref/heads/main"), "ref object")
        target = _project(ref["object"], "type sha")
        if ref["ref"] != "refs/heads/main" or target["type"] != "commit":
            raise ValueError("Expected a main branch reference")
        return _revision(target["sha"])

    start = datetime.now(UTC)
    before = tip()
    pages: list[dict[str, Any]] = []
    while True:
        endpoint = f"actions/runs?branch=main&head_sha={before}&per_page=100&page={len(pages) + 1}"
        page = _project(fetch(endpoint), "total_count workflow_runs")
        count = _count(page["total_count"])
        rows: list[dict[str, Any]] = []
        for record in _items(page["workflow_runs"]):
            row = _project(record, RUN_COLUMNS)
            for key in ("repository", "head_repository"):
                repo = _project(row[key], "id full_name")
                if repo["full_name"] != REPOSITORY:
                    raise ValueError("Unexpected run repository")
                row[key] = repo["id"]
            rows.append(row)
        pages.append({"total_count": count, "workflow_runs": rows})
        if len(pages) * 100 >= count:
            break
    return {
        "before": before,
        "after": tip(),
        "started_at": start.isoformat(),
        "observed_at": datetime.now(UTC).isoformat(),
        "pages": pages,
    }


def main_activity(snapshot: object, revision: str) -> dict[str, Any]:
    """List unfinished runs in a bounded observation of a single main revision."""
    data = _record(snapshot, "before after started_at observed_at pages")
    observed = parse_iso_utc(data["observed_at"], "observed_at")
    started = parse_iso_utc(data["started_at"], "started_at")
    if data["before"] != _revision(revision) or data["after"] != revision or started > observed:
        raise ValueError("Main moved or the observation interval is invalid")
    pages = _items(data["pages"])
    active: list[dict[str, Any]] = []
    completed: Counter[str] = Counter()
    seen: set[int] = set()
    total = 0
    for number, page_data in enumerate(pages):
        page = _record(page_data, "total_count workflow_runs")
        count, rows = _count(page["total_count"]), _items(page["workflow_runs"])
        if (
            (number and count != total)
            or len(pages) != (count + 99) // 100
            or len(rows) != min(100, count - number * 100)
        ):
            raise ValueError("Changing or incomplete Actions response")
        total = count
        for raw in rows:
            run = _record(raw, RUN_COLUMNS)
            run_id = run["id"]
            if (
                any(
                    type(run[k]) is not int or run[k] <= 0
                    for k in ("id", "workflow_id", "run_attempt")
                )
                or any(
                    type(run[k]) is not int or run[k] != REPOSITORY_ID
                    for k in ("repository", "head_repository")
                )
                or run_id in seen
                or run["head_branch"] != "main"
                or run["head_sha"] != revision
                or run["html_url"] != f"https://github.com/{REPOSITORY}/actions/runs/{run_id}"
                or not isinstance(run["event"], str)
                or not re.fullmatch(r"[a-z][a-z0-9_]*", run["event"])
            ):
                raise ValueError("Invalid or duplicate main run")
            seen.add(run_id)
            created = parse_iso_utc(run["created_at"], "created_at")
            updated = parse_iso_utc(run["updated_at"], "updated_at")
            if run["run_started_at"] is not None:
                began = parse_iso_utc(run["run_started_at"], "run_started_at")
                if not created <= began <= updated:
                    raise ValueError("Invalid run start time")
            outcome = observed_outcome(run, updated, updated, observed)
            if created > updated or outcome not in ACTIVE_RUN_STATUSES | COMPLETED_OUTCOMES:
                raise ValueError("Unknown or inconsistent run state or chronology")
            if outcome in ACTIVE_RUN_STATUSES:
                active.append(
                    {
                        k: run[k]
                        for k in ("id", "workflow_id", "run_attempt", "event", "status", "html_url")
                    }
                )
            else:
                completed[outcome] += 1
    return {
        "schema_version": 1,
        "repository": REPOSITORY,
        "revision": revision,
        "started_at": started.isoformat(),
        "observed_at": observed.isoformat(),
        "state": "active" if active else "no_active_runs_observed",
        "total": total,
        "active": sorted(active, key=lambda row: row["id"]),
        "completed": dict(sorted(completed.items())),
        "authorizes_merge": False,
        "authorizes_publication": False,
    }


def _covered(spans: list[tuple[datetime, datetime]]) -> timedelta:
    """Count concurrent intervals once, including nested and touching intervals."""
    total = timedelta()
    right = datetime.min.replace(tzinfo=UTC)
    for start, end in sorted(spans):
        if end > right:
            total += end - max(start, right)
            right = end
    return total


def _check_steps(steps: object) -> None:
    numbers: set[int] = set()
    executed = False
    for item in _items(steps):
        step = _project(item, "number status conclusion")
        number = step["number"]
        outcome = step["conclusion"]
        if (
            type(number) is not int
            or number <= 0
            or number in numbers
            or step["status"] != "completed"
            or not isinstance(outcome, str)
            or outcome not in COMPLETED_OUTCOMES
        ):
            raise ValueError("Invalid, incomplete or duplicate job step")
        numbers.add(number)
        executed |= outcome != "skipped"
    if not executed:
        raise ValueError("Assigned job has no executed steps")


def _job_times(run: dict[str, Any], read: Callable[[str], bytes], seen: set[int]) -> dict[str, Any]:
    start = parse_iso_utc(run["run_started_at"], "run_started_at")
    end = parse_iso_utc(run["updated_at"], "updated_at")
    route = f"repos/{REPOSITORY}/actions/runs/{run['id']}"
    raw = read(f"{route}/attempts/{run['run_attempt']}/jobs?per_page=100")
    try:
        payload = parse_json_strict(raw.decode("utf-8"))
        json.dumps(payload, allow_nan=False)
    except ValueError:
        raise ValueError("Invalid Actions jobs JSON") from None
    page = _project(payload, "total_count jobs")
    jobs = _items(page["jobs"])
    if _count(page["total_count"]) != len(jobs) or len(jobs) > 100:
        raise ValueError("Expected a single complete Actions jobs page")
    active: list[tuple[datetime, datetime]] = []
    pending: list[tuple[datetime, datetime]] = []
    unassigned: Counter[str] = Counter()
    for item in jobs:
        job = _project(
            item,
            "id run_id run_url run_attempt head_sha head_branch runner_id "
            "status conclusion steps created_at started_at completed_at",
        )
        identity = job["id"]
        outcome = job["conclusion"]
        if (
            type(identity) is not int
            or identity <= 0
            or identity in seen
            or type(job["run_id"]) is not int
            or job["run_id"] != run["id"]
            or type(job["run_attempt"]) is not int
            or job["run_attempt"] != run["run_attempt"]
            or job["run_url"] != f"https://api.github.com/{route}"
            or job["head_sha"] != run["head_sha"]
            or job["head_branch"] != "main"
            or job["status"] != "completed"
            or not isinstance(outcome, str)
            or outcome not in COMPLETED_OUTCOMES
        ):
            raise ValueError("Invalid, duplicate or mismatched job")
        seen.add(identity)
        runner = job["runner_id"]
        if runner is not None and (type(runner) is not int or runner < 0):
            raise ValueError("Invalid runner identity")
        if not runner:
            # GitHub may reverse a skipped job's timestamps or give queue
            # timestamps to a cancelled job that never received a runner.
            if outcome not in {"skipped", "cancelled"} or job["steps"] not in (None, []):
                raise ValueError("Unassigned job has execution evidence")
            unassigned[outcome] += 1
            continue
        if outcome == "skipped":
            raise ValueError("Assigned job marked skipped")
        _check_steps(job["steps"])
        try:
            created = parse_iso_utc(job["created_at"], "created_at")
            began = parse_iso_utc(job["started_at"], "started_at")
            finished = parse_iso_utc(job["completed_at"], "completed_at")
        except (ValueError, OverflowError):
            raise ValueError("Invalid Actions job timestamp") from None
        if not start <= created <= began <= finished <= end:
            raise ValueError("Job timestamps outside the attempt or out of order")
        pending.append((created, began))
        active.append((began, finished))
    busy = _covered(active)
    accounted = _covered(active + pending)
    return {
        **{k: run[k] for k in ("id", "workflow_id", "run_attempt", "event", "conclusion")},
        "assigned_jobs": len(active),
        "unassigned": dict(sorted(unassigned.items())),
        "job_seconds": sum((b - a).total_seconds() for a, b in active),
        "start_delay_seconds": sum((b - a).total_seconds() for a, b in pending),
        "active_seconds": busy.total_seconds(),
        "waiting_only_seconds": (accounted - busy).total_seconds(),
        "unattributed_seconds": (end - start - accounted).total_seconds(),
        "elapsed_upper_bound_seconds": (end - start).total_seconds(),
    }


def completed_job_times(
    snapshot: dict[str, Any], revision: str, read: Callable[[str], bytes]
) -> dict[str, Any]:
    """Measure every recorded completed attempt using its own GitHub jobs page."""
    report = main_activity(snapshot, revision)
    if report["active"]:
        raise ValueError("Cannot account for unfinished attempts")
    seen: set[int] = set()
    report["runs"] = [
        _job_times(run, read, seen) for page in snapshot["pages"] for run in page["workflow_runs"]
    ]
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--main-revision", help="Report active runs for this exact main commit")
    args = parser.parse_args(argv)
    if args.input.resolve() == args.output.resolve() or args.output.exists():
        raise ValueError("Preserve input and existing evidence")
    if args.main_revision is None:
        if args.start is None or args.end is None:
            parser.error("Supply --start and --end, or --main-revision")
        raw = args.input.read_bytes()
        result = measure(json.loads(raw), args.start, args.end)
    else:
        if args.start is not None or args.end is not None:
            parser.error("Main activity and historical windows are separate observations")
        raw = args.input.read_bytes()
        result = main_activity(parse_json_strict(raw.decode("utf-8")), args.main_revision)
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return 3 if result.get("state") == "active" else 0


if __name__ == "__main__":
    raise SystemExit(main())
