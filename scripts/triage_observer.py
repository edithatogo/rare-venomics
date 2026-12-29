#!/usr/bin/env python3
"""Observe bounded public metadata and canonical Conductor state without acting."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NoReturn, cast

import repo_context

REPOSITORY = "edithatogo/rare-venomics"
REPOSITORY_ID = 1467227964
API_REPOSITORY = f"https://api.github.com/repos/{REPOSITORY}"
WEB_REPOSITORY = f"https://github.com/{REPOSITORY}"
POLICY_PATH = "conductor/triage-policy.json"
MAX_INPUT_BYTES = 4 * 1024 * 1024
MAX_ITEMS = 100
AREA_LABELS = {f"area:t{number:02d}" for number in range(10)} | {"area:v01", "area:v02"}
KIND_PATTERNS = {
    "dependencies": r"\b(?:dependencies|dependency|deps|renovate|dependabot)\b",
    "qualification": r"\b(?:qualification|qualify|qualified|benchmark|parity|regression|tests?)\b",
    "receiving": r"\b(?:receive|received|receiving|reconcile|reconciliation)\b",
    "documentation": r"\b(?:docs?|documentation|readme)\b",
    "maintenance": r"\b(?:ci|workflows?|maintenance|lint|formatting|refactor|chore)\b",
}
ALLOWED_LABELS = AREA_LABELS | {f"kind:{kind}" for kind in KIND_PATTERNS}
TRACK_PATTERN = re.compile(r"(?<![A-Za-z0-9])(T0[0-9]|V0[12])(?![A-Za-z0-9])", re.I)
RUN_STATUSES = {"queued", "in_progress", "completed", "waiting", "requested", "pending"}
RUN_CONCLUSIONS = {
    "success",
    "failure",
    "skipped",
    "neutral",
    "cancelled",
    "timed_out",
    "action_required",
    "stale",
    "startup_failure",
}
EXCLUDED_RUN_REASONS = ("foreign_repository", "different_revision", "other_branch", "other_event")


class ObservationError(ValueError):
    """Invalid or unavailable observation; diagnostics never echo provider prose."""


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ObservationError("Expected an object")
    return cast(dict[str, Any], value)


def _rows(value: object, limit: int = MAX_ITEMS) -> list[dict[str, Any]]:
    if not isinstance(value, list) or len(cast(list[Any], value)) > limit:
        raise ObservationError("Invalid or excessive collection")
    return [_object(row) for row in cast(list[Any], value)]


def _positive(value: object) -> int:
    if type(value) is not int or not 0 < value < 2**63:
        raise ObservationError("Invalid numeric identifier")
    return value


def _token(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", value):
        raise ObservationError("Invalid context identifier")
    return value


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ObservationError("Duplicate JSON key")
        result[key] = value
    return result


def _nonfinite(_: str) -> NoReturn:
    raise ObservationError("Non-finite JSON value")


def _plain_path(path: Path) -> Path:
    path = path.absolute()
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ObservationError("Symbolic link path is not accepted")
    return path.resolve()


def _read_json(path: Path) -> tuple[object, str]:
    path = _plain_path(path)
    if not path.is_file():
        raise ObservationError("Input is not a regular file")
    with path.open("rb") as stream:
        raw = stream.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        raise ObservationError("Input exceeds the byte limit")
    try:
        value: object = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_nonfinite
        )
    except RecursionError as error:
        raise ObservationError("JSON nesting exceeds the parser limit") from error
    return value, hashlib.sha256(raw).hexdigest()


def _digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()


def _policy(value: object) -> dict[str, Any]:
    policy = _object(value)
    expected = {
        "schema_version",
        "repository",
        "repository_id",
        "mode",
        "allowed_labels",
        "known_bot_logins",
    }
    labels: object = policy.get("allowed_labels")
    bots: object = policy.get("known_bot_logins")
    if (
        set(policy) != expected
        or type(policy.get("schema_version")) is not int
        or policy["schema_version"] != 1
        or policy.get("repository") != REPOSITORY
        or type(policy.get("repository_id")) is not int
        or policy["repository_id"] != REPOSITORY_ID
        or policy.get("mode") != "observe_only"
        or not isinstance(labels, list)
        or not all(isinstance(label, str) for label in cast(list[Any], labels))
        or len(cast(list[Any], labels)) != len(ALLOWED_LABELS)
        or set(cast(list[str], labels)) != ALLOWED_LABELS
        or not isinstance(bots, list)
        or len(cast(list[Any], bots)) > 20
        or not all(
            isinstance(bot, str) and re.fullmatch(r"[A-Za-z0-9-]{1,60}\[bot\]", bot)
            for bot in cast(list[Any], bots)
        )
        or len(set(cast(list[str], bots))) != len(cast(list[str], bots))
    ):
        raise ObservationError("Policy differs from the observation contract")
    return policy


def _git(root: Path, *arguments: str) -> str:
    return subprocess.check_output(
        ["git", "--no-optional-locks", *arguments],
        cwd=root,
        text=True,
        stderr=subprocess.PIPE,
        timeout=30,
    ).strip()


def _source(root: Path, revision: str) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ObservationError("Source revision must be an exact commit")
    if Path(_git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ObservationError("Root must be the checkout root")
    if _git(root, "rev-parse", "HEAD") != revision:
        raise ObservationError("Source revision differs from checkout HEAD")
    tree = _git(root, "rev-parse", "HEAD^{tree}")
    if not re.fullmatch(r"[0-9a-f]{40}", tree):
        raise ObservationError("Invalid committed tree identity")
    dirty = bool(_git(root, "status", "--porcelain", "--untracked-files=all"))
    return {"revision": revision, "committed_git_tree": tree, "dirty_context": dirty}


def _context(root: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, str]]:
    policy, policy_hash = _read_json(root / POLICY_PATH)
    dag, dag_hash = _read_json(root / repo_context.DAG_PATH)
    _, manifest_hash = _read_json(root / repo_context.MANIFEST_PATH)
    _, lock_hash = _read_json(root / repo_context.LOCK_PATH)
    manifest = repo_context.load_manifest(root)
    if manifest.get("repository") != REPOSITORY:
        raise ObservationError("Manifest belongs to a different repository")
    digests = {
        "policy_sha256": policy_hash,
        "dependencies_sha256": dag_hash,
        "manifest_sha256": manifest_hash,
        "assembled_manifest_sha256": _digest(manifest),
        "context_engine_lock_sha256": lock_hash,
    }
    return _policy(policy), _object(dag), manifest, digests


def _canonical_context(
    dag: dict[str, Any], manifest: dict[str, Any], ready: object
) -> dict[str, Any]:
    report = _object(ready)
    ready_ids = report.get("dependency_ready")
    authority = _object(report.get("authority"))
    if (
        not isinstance(ready_ids, list)
        or any(value is not False for value in authority.values())
        or set(authority)
        != {"write_authorized", "scientific_acceptance", "remote_state_verified", "status_mutation"}
    ):
        raise ObservationError("Unexpected central readiness response")
    selected = [_token(value) for value in cast(list[Any], ready_ids)]
    milestones: list[dict[str, Any]] = []
    for row in _rows(dag.get("milestones"), 10000):
        requires: object = row.get("requires")
        if not isinstance(requires, list):
            raise ObservationError("Invalid prerequisites")
        identifier = _token(row.get("id"))
        milestones.append(
            {
                "id": identifier,
                "recorded_status": _token(row.get("status")),
                "prerequisites": sorted(_token(item) for item in cast(list[Any], requires)),
                "dependency_ready_only": identifier in selected,
            }
        )
    ids = {row["id"] for row in milestones}
    if (
        len(ids) != len(milestones)
        or len(set(selected)) != len(selected)
        or not set(selected) <= ids
    ):
        raise ObservationError("Inconsistent canonical milestone identities")
    if any(not set(row["prerequisites"]) <= ids for row in milestones):
        raise ObservationError("Unknown prerequisite")
    packages: list[dict[str, Any]] = []
    for row in _rows(manifest.get("packages"), 10000):
        milestone_ids: object = row.get("milestones")
        if not isinstance(milestone_ids, list):
            raise ObservationError("Invalid package milestones")
        linked = [_token(item) for item in cast(list[Any], milestone_ids)]
        if not set(linked) <= ids:
            raise ObservationError("Unknown package milestone")
        pr: object = row.get("pull_request")
        packages.append(
            {
                "id": _token(row.get("id")),
                "recorded_status": _token(row.get("status")),
                "milestones": sorted(linked),
                "pull_request": None if pr is None else _positive(pr),
            }
        )
    if len({row["id"] for row in packages}) != len(packages):
        raise ObservationError("Duplicate package identifier")
    return {
        "readiness_authority": repo_context.DAG_PATH,
        "dependency_ready_only": sorted(selected),
        "recorded_status_counts": dict(Counter(row["recorded_status"] for row in milestones)),
        "milestones": sorted(milestones, key=lambda row: row["id"]),
        "packages": sorted(packages, key=lambda row: row["id"]),
        "active_package_ids": sorted(
            row["id"] for row in packages if row["recorded_status"] == "active"
        ),
        "reserved_package_ids": sorted(
            row["id"] for row in packages if row["recorded_status"] in {"active", "review", "held"}
        ),
    }


def _origin(user: object, known_bots: list[str]) -> str:
    if isinstance(user, dict):
        account = cast(dict[str, Any], user)
        if account.get("type") == "Bot":
            return (
                "known_bot_account" if account.get("login") in known_bots else "other_bot_account"
            )
        if account.get("type") == "User":
            return "user_account"
    return "unknown"


def _issues(
    value: object, policy: dict[str, Any], packages: list[dict[str, Any]]
) -> dict[str, Any]:
    rows = _rows(value)
    seen_ids: set[int] = set()
    seen_numbers: set[int] = set()
    observations: list[dict[str, Any]] = []
    closed = 0
    for row in rows:
        identity, number = _positive(row.get("id")), _positive(row.get("number"))
        if identity in seen_ids or number in seen_numbers:
            raise ObservationError("Duplicate issue identity")
        seen_ids.add(identity)
        seen_numbers.add(number)
        title: object = row.get("title")
        if (
            row.get("repository_url") != API_REPOSITORY
            or row.get("url") != f"{API_REPOSITORY}/issues/{number}"
            or not isinstance(row.get("state"), str)
            or row["state"] not in {"open", "closed"}
            or not isinstance(title, str)
            or len(title.encode("utf-8")) > 4096
            or ("pull_request" in row and not isinstance(row["pull_request"], dict))
        ):
            raise ObservationError("Invalid issue metadata")
        if row["state"] == "closed":
            closed += 1
            continue
        is_pr = "pull_request" in row
        tracks = sorted({match.upper() for match in TRACK_PATTERN.findall(title)})
        labels = {f"area:{track.lower()}" for track in tracks}
        labels.update(
            f"kind:{kind}"
            for kind, pattern in KIND_PATTERNS.items()
            if re.search(pattern, title, re.I)
        )
        matches: list[dict[str, str]] = []
        for package in packages:
            if is_pr and package["pull_request"] == number:
                matches.append({"package_id": package["id"], "basis": "recorded_pull_request"})
            elif re.search(
                r"(?<![A-Za-z0-9_.-])" + re.escape(package["id"]) + r"(?![A-Za-z0-9_.-])", title
            ):
                matches.append({"package_id": package["id"], "basis": "explicit_title_identifier"})
        observations.append(
            {
                "number": number,
                "item_type": "pull_request" if is_pr else "issue",
                "url": f"{WEB_REPOSITORY}/{'pull' if is_pr else 'issues'}/{number}",
                "origin": _origin(row.get("user"), policy["known_bot_logins"]),
                "classification": "suggested" if labels else "unclassified",
                "suggested_labels": sorted(labels),
                "explicit_tracks": tracks,
                "known_package_matches": matches,
            }
        )
    return {
        "input_count": len(rows),
        "excluded_closed_count": closed,
        "open_counts": dict(Counter(row["item_type"] for row in observations)),
        "collection_status": "incomplete" if len(rows) == MAX_ITEMS else "reported_page_complete",
        "items": sorted(observations, key=lambda row: row["number"]),
    }


def _runs(value: object, revision: str) -> dict[str, Any]:
    envelope = _object(value)
    total: object = envelope.get("total_count")
    rows = _rows(envelope.get("workflow_runs"))
    if type(total) is not int or not len(rows) <= total < 2**63:
        raise ObservationError("Invalid workflow-run count")
    seen: set[int] = set()
    excluded = dict.fromkeys(EXCLUDED_RUN_REASONS, 0)
    observations: list[dict[str, Any]] = []
    for row in rows:
        identity = _positive(row.get("id"))
        if identity in seen:
            raise ObservationError("Duplicate workflow-run identifier")
        seen.add(identity)
        repository = row.get("repository")
        repo = cast(dict[str, Any], repository) if isinstance(repository, dict) else {}
        reason = (
            "foreign_repository"
            if type(repo.get("id")) is not int
            or repo["id"] != REPOSITORY_ID
            or repo.get("full_name") != REPOSITORY
            else "different_revision"
            if row.get("head_sha") != revision
            else "other_branch"
            if row.get("head_branch") != "main"
            else "other_event"
            if row.get("event") != "push"
            else None
        )
        if reason is not None:
            excluded[reason] += 1
            continue
        status: object = row.get("status")
        conclusion: object = row.get("conclusion")
        if not isinstance(status, str) or not (conclusion is None or isinstance(conclusion, str)):
            raise ObservationError("Invalid workflow-run state")
        known = status in RUN_STATUSES and (conclusion is None or conclusion in RUN_CONCLUSIONS)
        consistent = (status == "completed") == (conclusion is not None)
        attempt = _positive(row.get("run_attempt"))
        url = f"{WEB_REPOSITORY}/actions/runs/{identity}"
        observations.append(
            {
                "id": identity,
                "workflow_id": _positive(row.get("workflow_id")),
                "run_attempt": attempt,
                "url": url,
                "attempt_url": f"{url}/attempts/{attempt}",
                "head_sha": revision,
                "head_branch": "main",
                "event": "push",
                "status": status if status in RUN_STATUSES else "unknown",
                "conclusion": conclusion
                if conclusion is None or conclusion in RUN_CONCLUSIONS
                else "unknown",
                "state_consistency": "unknown"
                if not known
                else "consistent"
                if consistent
                else "inconsistent",
                "observed_outcome": (conclusion if status == "completed" else status)
                if known and consistent
                else "unknown",
            }
        )
    return {
        "reported_total_count": total,
        "input_count": len(rows),
        "collection_status": "incomplete" if total > len(rows) else "reported_page_complete",
        "excluded_counts": excluded,
        "outcome_counts": dict(Counter(row["observed_outcome"] for row in observations)),
        "runs": sorted(observations, key=lambda row: row["id"]),
        "acceptance_evaluated": False,
    }


def observe(root: Path, issues: Path, runs: Path, source_revision: str) -> dict[str, Any]:
    """Inspect supplied snapshots; no transport, inference, or repository mutation."""
    root = _plain_path(root)
    source = _source(root, source_revision)
    policy, dag, manifest, digests = _context(root)
    issues_value, issues_hash = _read_json(issues)
    runs_value, runs_hash = _read_json(runs)
    context = _canonical_context(dag, manifest, repo_context.run_engine(root, "ready"))
    issue_observations = _issues(issues_value, policy, context["packages"])
    run_observations = _runs(runs_value, source_revision)
    if _context(root)[3] != digests or _source(root, source_revision) != source:
        raise ObservationError("Context changed during observation")
    return {
        "schema_version": 1,
        "repository": REPOSITORY,
        "repository_id": REPOSITORY_ID,
        "observed_at_utc": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "mode": "observe_only",
        "classifier": "deterministic_title_metadata_v1",
        "source": source,
        "input_digests": digests
        | {
            "issues_sha256": issues_hash,
            "runs_sha256": runs_hash,
            "observer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        },
        "snapshot_provenance": "supplied_api_response_unverified",
        "snapshot_freshness": "unverified",
        "issues": issue_observations,
        "workflow_runs": run_observations,
        "conductor": context,
        "model_calls": 0,
        "writes_performed": False,
        "labels_applied": [],
        "automation_eligibility_evaluated": False,
        "scientific_acceptance": False,
        "promotes_scientific_milestone": False,
        "status_transitions": [],
    }


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _breakdown(counts: dict[str, int]) -> str:
    return ", ".join(f"{count} `{label}`" for label, count in sorted(counts.items()))


def render_markdown(report: dict[str, Any]) -> str:
    """Render only the controlled projection produced by observe()."""
    items = report["issues"]["open_counts"]
    runs = report["workflow_runs"]
    context = report["conductor"]
    statuses = {row["id"]: row["recorded_status"] for row in context["milestones"]}
    lines = [
        "# Repository triage observation",
        "",
        f"Observed at: `{report['observed_at_utc']}`.",
        "",
        f"Source: `{report['source']['revision']}`; dirty context: `{report['source']['dirty_context']}`.",
        "",
        "Observation only. Proposed labels and account origin grant no automation eligibility.",
        "No model ran; no labels, issues or milestones were changed. Scientific acceptance is not evaluated.",
        "Snapshot freshness is unverified. Workflow conclusions remain individual observations.",
        "",
        f"Issue collection: `{report['issues']['collection_status']}`. "
        f"Run collection: `{report['workflow_runs']['collection_status']}`.",
        "",
        "## Issues and pull requests",
        "",
        f"The page contains {_count(items.get('issue', 0), 'open issue')} and "
        f"{_count(items.get('pull_request', 0), 'open pull request')}.",
        "",
        "| Item | Type | Proposed labels | Account origin | Package matches |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in report["issues"]["items"]:
        labels = ", ".join(row["suggested_labels"]) or "unclassified"
        packages = (
            ", ".join(match["package_id"] for match in row["known_package_matches"]) or "none"
        )
        lines.append(
            f"| [#{row['number']}]({row['url']}) | {row['item_type']} | {labels} | {row['origin']} | {packages} |"
        )
    lines += [
        "",
        "## Exact-source main push runs",
        "",
        f"{_count(len(runs['runs']), 'matching run')}, {sum(runs['excluded_counts'].values())} excluded, "
        f"{runs['reported_total_count'] - runs['input_count']} missing from the page.",
        "",
        _breakdown(runs["outcome_counts"]) or "No matching runs observed.",
        "",
        "| Run | Attempt | Status | Conclusion | Observed outcome | Consistency |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in runs["runs"]:
        lines.append(
            f"| [{row['id']}]({row['attempt_url']}) | {row['run_attempt']} | {row['status']} | {row['conclusion'] or 'not reported'} | {row['observed_outcome']} | {row['state_consistency']} |"
        )
    lines += [
        "",
        "## Canonical Conductor state",
        "",
        _breakdown(context["recorded_status_counts"]) or "No milestones recorded.",
        "",
        "Dependency-ready means prerequisite state only; it grants no scientific or execution authority.",
        "",
        "Active packages: "
        + (", ".join(report["conductor"]["active_package_ids"]) or "none")
        + ".",
        "",
        "| Milestone | Recorded status | Prerequisites | Dependency-ready only |",
        "| --- | --- | --- | --- |",
    ]
    for row in context["milestones"]:
        prerequisites = (
            ", ".join(f"{key} ({statuses[key]})" for key in row["prerequisites"]) or "none"
        )
        lines.append(
            f"| {row['id']} | {row['recorded_status']} | {prerequisites} | {row['dependency_ready_only']} |"
        )
    return "\n".join(lines) + "\n"


def write_observation(report: dict[str, Any], output_dir: Path, root: Path) -> None:
    destination = _plain_path(output_dir)
    if destination.is_relative_to(root.resolve()):
        raise ObservationError("Reports must be written outside the source checkout")
    targets = [destination / f"triage-observation.{suffix}" for suffix in ("json", "md")]
    if any(path.exists() or path.is_symlink() for path in targets):
        raise ObservationError("Report destinations already exist")
    destination.mkdir(parents=True, exist_ok=True)
    contents = [
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        render_markdown(report),
    ]
    for target, content in zip(targets, contents, strict=True):
        with target.open("x", encoding="utf-8") as stream:
            stream.write(content)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--issues", type=Path, required=True)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = observe(args.root, args.issues, args.runs, args.source_revision)
        write_observation(report, args.output_dir, args.root)
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Triage observation failed: invalid or unavailable input/context.", file=sys.stderr)
        return 2
    return 0


# Public helpers shared with bounded advisory consumers. Retain the original
# implementations so their validation and provenance semantics stay identical.
plain_path = _plain_path
read_json = _read_json
validate_policy = _policy
git_output = _git
source_identity = _source


if __name__ == "__main__":
    raise SystemExit(main())
