#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bounded, exploratory prequential baselines for a captured A07 run snapshot."""

from __future__ import annotations

import argparse
import hashlib
import math
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, cast

import a07_ops_telemetry_audit as telemetry
import a07_workflow_health_monitor as health

MAX_SNAPSHOT_BYTES = 2_000_000
MAX_RUNS = 1_000
MAX_GITHUB_ID = (1 << 63) - 1
MODEL_NAMES = ("workflow_rate", "markov")
DECISIVE_FAILURES = frozenset({"failure", "timed_out"})
WORKFLOW_PATH_RE = re.compile(r"^\.github/workflows/[A-Za-z0-9][A-Za-z0-9_.-]*\.ya?ml$")
LIMITATIONS = (
    "Historical main-push metadata only; no live API calls or repository actions.",
    "Latest-attempt snapshots cannot reconstruct earlier attempts or retry effects.",
    "Only capture-time unrepeated first attempts are scored; this is not full online history.",
    "updated_at is a conservative observation-availability proxy, not exact completion.",
    "Timestamp proxies are not queue CPU, billing, or incident-confirmed MTTR.",
    "Prequential evaluation permits earlier evaluation outcomes after they are observable.",
    "Commit grouping does not make correlated failures independent incidents.",
    "Source inspected before rule selection; exploratory retrospective, not independent scores.",
    "No within-run parameter search, causal claim, neural-model qualification, or promotion.",
)


@dataclass(frozen=True)
class Run:
    """Validated metadata; outcomes are never features before availability."""

    run_id: int
    workflow_id: int
    path: str
    head_sha: str
    attempt: int
    status: str
    conclusion: str | None
    created: datetime
    updated: datetime

    @property
    def workflow(self) -> tuple[str, int]:
        return self.path, self.workflow_id

    @property
    def outcome(self) -> int:
        return int(self.conclusion in DECISIVE_FAILURES)


def _validated_runs(snapshot: object) -> tuple[dict[str, Any], list[Run]]:
    """Reuse A07 validation, then enforce this benchmark's narrower contract."""
    if not isinstance(snapshot, dict):
        raise ValueError("Snapshot must be a JSON object")
    data = cast(dict[str, Any], snapshot)
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("Snapshot requires integer schema_version 1")
    if data.get("repository") != "edithatogo/rare-venomics":
        raise ValueError("Snapshot repository is outside this benchmark's scope")
    raw_runs = data.get("runs")
    if not isinstance(raw_runs, list) or len(cast(list[object], raw_runs)) > MAX_RUNS:
        raise ValueError(f"Snapshot must contain a runs list of at most {MAX_RUNS} records")
    summary = telemetry.analyze_run_snapshot(data)
    observed = health.parse_iso_utc(data.get("observed_at"), "observed_at")
    runs: list[Run] = []
    for raw in cast(list[dict[str, Any]], raw_runs):
        run_id = cast(int, raw["id"])
        workflow_id = cast(int, raw["workflow_id"])
        if run_id > MAX_GITHUB_ID or workflow_id > MAX_GITHUB_ID:
            raise ValueError("Run/workflow identity exceeds the supported integer range")
        head = raw.get("head_sha")
        if not isinstance(head, str) or health.HEX_SHA_40_RE.fullmatch(head) is None:
            raise ValueError(f"Run {run_id} requires a lowercase 40-hex head_sha")
        attempt = raw.get("run_attempt")
        if type(attempt) is not int or not 1 <= attempt <= MAX_GITHUB_ID:
            raise ValueError(f"Run {run_id} requires a bounded positive integer run_attempt")
        path = raw.get("path")
        if not isinstance(path, str) or len(path) > 200 or WORKFLOW_PATH_RE.fullmatch(path) is None:
            raise ValueError(f"Run {run_id} requires a bounded workflow filename")
        if raw.get("event") != "push" or raw.get("head_branch") != "main":
            raise ValueError(f"Run {run_id} is outside the frozen main-push cohort")
        status = cast(str, raw["status"])
        conclusion = cast(str | None, raw.get("conclusion"))
        if status == "completed":
            if conclusion not in health.GREEN_CONCLUSIONS | health.FAILURE_CONCLUSIONS:
                raise ValueError(f"Run {run_id} has an unsupported completed conclusion")
        elif status not in health.ACTIVE_RUN_STATUSES or conclusion is not None:
            raise ValueError(f"Run {run_id} has inconsistent status/conclusion")
        created = health.parse_iso_utc(raw["created_at"], f"runs[{run_id}].created_at")
        updated = health.parse_iso_utc(raw.get("updated_at"), f"runs[{run_id}].updated_at")
        if updated > observed:
            raise ValueError(f"Run {run_id} updated_at is after observed_at")
        runs.append(
            Run(
                run_id,
                workflow_id,
                path,
                head,
                attempt,
                status,
                conclusion,
                created,
                updated,
            )
        )
    return summary, runs


def _visible_history(
    target: Run, availability_order: list[Run], prediction_times: dict[str, datetime]
) -> list[Run]:
    """Filter an availability-sorted list without reordering or using future labels."""
    return [
        prior
        for prior in availability_order
        if prior.workflow == target.workflow
        and prior.head_sha != target.head_sha
        and prior.updated < prediction_times[target.head_sha]
    ]


def _identity_digest(ids: list[int] | list[list[int]]) -> str:
    return hashlib.sha256(health.dump_strict_json(ids).encode("utf-8")).hexdigest()


def _scores(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Return proper binary scores; an empty evaluation has no score."""
    metrics: dict[str, Any] = {
        "n": len(rows),
        "failure_count": sum(cast(int, row["outcome"]) for row in rows),
        "models": {},
    }
    for model in MODEL_NAMES:
        probabilities = [cast(float, row["probabilities"][model]) for row in rows]
        outcomes = [cast(int, row["outcome"]) for row in rows]
        metrics["models"][model] = {
            "brier_score": (
                math.fsum((p - y) ** 2 for p, y in zip(probabilities, outcomes, strict=True))
                / len(rows)
                if rows
                else None
            ),
            "log_loss": (
                -math.fsum(
                    y * math.log(p) + (1 - y) * math.log1p(-p)
                    for p, y in zip(probabilities, outcomes, strict=True)
                )
                / len(rows)
                if rows
                else None
            ),
            "mean_probability": math.fsum(probabilities) / len(rows) if rows else None,
        }
    return metrics


def benchmark_snapshot(
    snapshot: object,
    *,
    evaluation_start: str | None = None,
    evaluation_end: str | None = None,
) -> dict[str, Any]:
    """Backtest fixed rules with legacy 70% warmup or a caller-selected UTC window."""
    summary, runs = _validated_runs(snapshot)
    cutoff: datetime | None = None
    end: datetime | None = None
    if evaluation_start is not None or evaluation_end is not None:
        if evaluation_start is None or evaluation_end is None:
            raise ValueError("evaluation-start and evaluation-end must be supplied together")
        cutoff = health.parse_iso_utc(evaluation_start, "evaluation-start")
        end = health.parse_iso_utc(evaluation_end, "evaluation-end")
        observed = health.parse_iso_utc(summary["observed_at_utc"], "observed_at")
        if not cutoff < end <= observed:
            raise ValueError("Evaluation window requires start < end <= observed_at")
    # Post-end siblings must not change earlier commit prediction times or purges.
    analysis_runs = [run for run in runs if end is None or run.created < end]
    groups: dict[str, list[Run]] = defaultdict(list)
    for run in analysis_runs:
        groups[run.head_sha].append(run)
    prediction_times = {head: min(run.created for run in group) for head, group in groups.items()}
    if end is None:
        ordered_heads = sorted(groups, key=lambda head: (prediction_times[head], head))
        cutoff = (
            prediction_times[ordered_heads[len(ordered_heads) * 7 // 10]]
            if len(ordered_heads) >= 2
            else None
        )
    partitions: dict[str, str] = {}
    for head, group in groups.items():
        if cutoff is None:
            partitions[head] = "warmup"
        elif prediction_times[head] >= cutoff:
            partitions[head] = "evaluation"
        elif max(run.updated for run in group) >= cutoff:
            partitions[head] = "purged"
        else:
            partitions[head] = "warmup"

    eligible: list[Run] = []
    excluded: list[dict[str, Any]] = []
    for run in sorted(runs, key=lambda item: item.run_id):
        reason: str | None = None
        if end is not None and run.created >= end:
            reason = "outside_window"
        elif partitions[run.head_sha] == "purged":
            reason = "boundary_commit_group"
        elif run.attempt != 1:
            reason = "latest_rerun_attempt"
        elif run.status != "completed":
            reason = "not_completed"
        elif end is not None and run.updated > end:
            reason = "label_after_window"
        elif run.conclusion not in {"success", *DECISIVE_FAILURES}:
            reason = f"nondecisive_{run.conclusion}"
        if reason is None:
            eligible.append(run)
        else:
            excluded.append({"run_id": run.run_id, "head_sha": run.head_sha, "reason": reason})
    warmup = [run for run in eligible if partitions[run.head_sha] == "warmup"]
    evaluation = [run for run in eligible if partitions[run.head_sha] == "evaluation"]
    enough_data = bool(warmup and evaluation)

    # One initial sort and precomputed predecessors keep the backtest O(n²).
    availability_order = sorted(eligible, key=lambda run: (run.updated, run.run_id))
    histories = (
        {
            run.run_id: _visible_history(run, availability_order, prediction_times)
            for run in eligible
        }
        if enough_data
        else {}
    )
    previous = {run_id: history[-1] if history else None for run_id, history in histories.items()}
    warmup_workflows = {run.workflow for run in warmup}
    predictions: list[dict[str, Any]] = []
    if enough_data:
        for run in sorted(
            evaluation,
            key=lambda item: (
                prediction_times[item.head_sha],
                item.head_sha,
                item.path,
                item.run_id,
            ),
        ):
            history = histories[run.run_id]
            last = previous[run.run_id]
            rate = (sum(prior.outcome for prior in history) + 1) / (len(history) + 2)
            transitions: list[Run] = []
            for prior in history:
                predecessor = previous[prior.run_id]
                if last is not None and predecessor is not None:
                    if predecessor.outcome == last.outcome:
                        transitions.append(prior)
            markov = (
                (sum(prior.outcome for prior in transitions) + 1) / (len(transitions) + 2)
                if transitions
                else rate
            )
            transition_pairs = [
                [cast(Run, previous[prior.run_id]).run_id, prior.run_id] for prior in transitions
            ]
            predictions.append(
                {
                    "run_id": run.run_id,
                    "head_sha": run.head_sha,
                    "workflow_path": run.path,
                    "workflow_id": run.workflow_id,
                    "prediction_at": prediction_times[run.head_sha].isoformat(),
                    "label_available_at": run.updated.isoformat(),
                    "outcome": run.outcome,
                    "history_count": len(history),
                    "history_ids_sha256": _identity_digest([prior.run_id for prior in history]),
                    "previous_run_id": last.run_id if last is not None else None,
                    "previous_available_at": last.updated.isoformat() if last is not None else None,
                    "previous_outcome": last.outcome if last is not None else None,
                    "transition_count": len(transitions),
                    "transition_pairs_sha256": _identity_digest(transition_pairs),
                    "markov_fallback": not transitions,
                    "workflow_unseen_in_warmup": run.workflow not in warmup_workflows,
                    "probabilities": {"workflow_rate": rate, "markov": markov},
                }
            )
    per_workflow: list[dict[str, Any]] = []
    for path, workflow_id in sorted({run.workflow for run in evaluation}):
        rows = [
            row
            for row in predictions
            if (row["workflow_path"], row["workflow_id"]) == (path, workflow_id)
        ]
        per_workflow.append({"path": path, "workflow_id": workflow_id, **_scores(rows)})
    receipt: dict[str, Any] = {
        "schema_version": 1,
        "work_package": "WP-A07-TEMPORAL-BASELINE-01",
        "milestone": "A07.operational_maturity",
        "evaluation_status": "evaluated" if enough_data else "insufficient_data",
        "input_summary": {
            "repository": summary["repository"],
            "observed_at_utc": summary["observed_at_utc"],
            "run_count": len(runs),
            "workflow_family_count": summary["workflow_family_count"],
            "overall_outcomes": summary["overall_outcomes"],
        },
        "protocol": {
            "kind": "prequential_fixed_rules_after_commit_group_warmup",
            "assessment": "exploratory_retrospective",
            "source_inspected_before_rule_selection": True,
            "cohort": "completed_decisive_first_attempts_unrepeated_at_capture",
            "cutoff_changes_with_snapshot": True,
            "preregistered": False,
            "independent_performance_estimate": False,
            "prediction_time": "earliest created_at of the target commit group",
            "availability": "completed decisive first attempt; updated_at < prediction_time",
            "target": {"success": 0, "failure": 1, "timed_out": 1},
            "workflow_identity": ["path", "workflow_id"],
            "workflow_rate": "(observable_failures + 1) / (observable_runs + 2)",
            "markov": "(observable_state_failures + 1) / (observable_state_transitions + 2)",
            "markov_fallback": "workflow_rate when no previous outcome or state transition",
            "prior": "Beta(1,1); no within-run parameter tuning",
        },
        "split": {
            "requested_warmup_fraction": 0.7,
            "cutoff_utc": cutoff.isoformat() if cutoff is not None else None,
            "source_commit_group_count": len(groups),
            "warmup_heads": sorted(head for head in groups if partitions[head] == "warmup"),
            "evaluation_heads": sorted(head for head in groups if partitions[head] == "evaluation"),
            "purged_heads": sorted(head for head in groups if partitions[head] == "purged"),
            "warmup_eligible_run_count": len(warmup),
            "warmup_eligible_head_count": len({run.head_sha for run in warmup}),
            "warmup_failure_count": sum(run.outcome for run in warmup),
            "evaluation_eligible_run_count": len(evaluation),
            "evaluation_eligible_head_count": len({run.head_sha for run in evaluation}),
            "evaluation_failure_count": sum(run.outcome for run in evaluation),
        },
        "eligible_run_count": len(eligible),
        "exclusion_counts": dict(sorted(Counter(row["reason"] for row in excluded).items())),
        "excluded_records": excluded,
        "cold_start_prediction_count": sum(row["history_count"] == 0 for row in predictions),
        "unseen_workflow_prediction_count": sum(
            bool(row["workflow_unseen_in_warmup"]) for row in predictions
        ),
        "scores": _scores(predictions),
        "per_workflow": per_workflow,
        "predictions": predictions,
        "promotes_a07": False,
        "promotes_scientific_milestone": False,
        "admits_real_cohorts": False,
        "timestamp_proxy_is_not_mttr": True,
        "timestamp_proxy_is_not_queue_cpu": True,
        "authorizes_actions": False,
        "estimates_retry_effect": False,
        "qualifies_neural_world_model": False,
        "limitations": list(LIMITATIONS),
    }
    if end is not None:
        receipt["work_package"] = "WP-A07-FIXED-WINDOW-01"
        receipt["protocol"].update(
            {
                "kind": "prequential_fixed_rules_in_explicit_window",
                "cutoff_changes_with_snapshot": False,
                "window_selection": "caller_supplied; preregistration not established",
                "prediction_interval": "evaluation_start <= prediction_time < evaluation_end",
                "label_endpoint": "updated_at <= evaluation_end",
            }
        )
        receipt["split"].update(
            {
                "requested_warmup_fraction": None,
                "evaluation_start_utc": receipt["split"]["cutoff_utc"],
                "evaluation_end_utc": end.isoformat(),
                "source_commit_group_count": len({run.head_sha for run in runs}),
                "analysis_commit_group_count": len(groups),
                "analysis_run_count": len(analysis_runs),
            }
        )
        receipt["limitations"].extend(
            [
                "Caller-selected dates do not establish preregistration or prospective utility.",
                "Unrelated post-end additions preserve analysis, not full capture summaries.",
                "Later captures may alter prior runs or attempts; fixed dates cannot recover them.",
            ]
        )
    return receipt


def run_benchmark(
    snapshot_path: Path,
    expected_sha256: str,
    source_revision: str,
    *,
    evaluation_start: str | None = None,
    evaluation_end: str | None = None,
) -> dict[str, Any]:
    """Read bounded, hash-bound input and bind the executed local implementation."""
    if health.HEX_SHA_64_RE.fullmatch(expected_sha256) is None:
        raise ValueError("expected-sha256 must be a 64-hex digest")
    if health.HEX_SHA_40_RE.fullmatch(source_revision) is None:
        raise ValueError("source-revision must be a lowercase 40-hex commit")
    resolved = health.resolve_caller_path(snapshot_path, "snapshot", must_exist=True)
    if not resolved.is_file():
        raise ValueError("Snapshot must be a regular file")
    with resolved.open("rb") as source:
        raw = source.read(MAX_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError(f"Snapshot exceeds {MAX_SNAPSHOT_BYTES} bytes")
    actual = hashlib.sha256(raw).hexdigest()
    if actual != expected_sha256.lower():
        raise ValueError("Snapshot SHA-256 mismatch")
    receipt = benchmark_snapshot(
        health.load_strict_json_bytes(raw, "snapshot"),
        evaluation_start=evaluation_start,
        evaluation_end=evaluation_end,
    )
    receipt["source_base_revision"] = source_revision
    receipt["snapshot_input"] = {
        "bytes": len(raw),
        "sha256": actual,
        "sha256_verified": True,
    }
    receipt["implementation_sha256"] = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (Path(__file__), Path(telemetry.__file__), Path(health.__file__))
    }
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--evaluation-start")
    parser.add_argument("--evaluation-end")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        snapshot_path = cast(Path, args.snapshot)
        receipt = run_benchmark(
            snapshot_path,
            args.expected_sha256,
            args.source_revision,
            evaluation_start=args.evaluation_start,
            evaluation_end=args.evaluation_end,
        )
        payload = health.dump_strict_json(receipt)
        if args.output is None:
            sys.stdout.write(payload)
        else:
            output = health.resolve_caller_path(cast(Path, args.output), "output")
            if output == snapshot_path.resolve() or (
                output.exists() and output.samefile(snapshot_path)
            ):
                raise ValueError("Output must not replace the input snapshot")
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("w" if args.overwrite else "x", encoding="utf-8") as handle:
                handle.write(payload)
    except (OSError, ValueError, RecursionError) as exc:
        print(
            f"A07 temporal baseline rejected input/output ({type(exc).__name__}); "
            "check schema, hashes, timestamps, limits, and paths.",
            file=sys.stderr,
        )
        return 2
    return 0 if receipt["evaluation_status"] == "evaluated" else 1


if __name__ == "__main__":
    raise SystemExit(main())
