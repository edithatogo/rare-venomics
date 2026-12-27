"""Requalify an inherited evaluator on the same A/A block, then restore the accepted pin.

This step only reads the verified bundle from the preceding workflow step.
It never executes a command from the measurement plan or counts another block.
"""

from __future__ import annotations

import copy
import os
import tempfile
from pathlib import Path
from types import ModuleType
from typing import Any

import performance_harness_canary as canary

TRIAL = "conductor/performance-harness-trial.json"
STAGES = tuple(
    f"{arm}.{iteration}"
    for arm in ("baseline", "candidate")
    for iteration in ("warmup", "0", "1", "2")
)
Record = dict[str, Any]
require = canary.research.require
digest = canary.digest
canonical = canary.canonical


def load(path: Path) -> Record:
    return canary.research.load(path, max_bytes=canary.MAX_FILE)[0]


def verify_update(before: Record, trial: Record) -> None:
    """Only the measurement module may change. Keep the protocol and verifier fixed."""
    old, new = (canary.validate_pin(pin) for pin in (before, trial))
    left, right = ({row["path"]: row for row in p["files"]} for p in (old, new))
    changed = {path for path in left if left[path] != right[path]}
    require(
        old["revision"] != new["revision"]
        and old["receiving_run_url"] != new["receiving_run_url"]
        and changed == {"scripts/performance_measurement.py"}
        and left["scripts/performance_measurement.py"]["sha256"]
        != right["scripts/performance_measurement.py"]["sha256"],
        "unreviewed_or_empty_evaluator_update",
    )


def read_observation(
    bundle: Path, pin: Record, source: str, attempt: str
) -> tuple[Record, Record, Record]:
    """Bind the replay to the authoritative verification and the actual measurement attempt."""
    envelope = load(bundle / "research-run.json")
    verified = load(bundle / "research-verification.json")
    definition = envelope["definition"]
    execution = envelope["attempt"]
    require(
        verified["envelope_valid"] is True
        and verified["definition_identity_verified"] is True
        and verified["envelope_sha256"] == digest(canonical(envelope))
        and verified["run_id"] == envelope["run_id"]
        and verified["attempt_id"] == execution["id"] == attempt
        and definition["repository"] == "edithatogo/rare-venomics"
        and definition["source_revision"] == source
        and execution["execution_status"] == "passed"
        and execution["scientific_status"] == "not_assessed"
        and execution["publication_status"] == "not_published",
        "unverified_or_stale_measurement",
    )
    files = {f["locator"]: f for f in verified["local_artifacts"]}
    require(len(files) == len(verified["local_artifacts"]), "duplicate_verified_canary_file")
    references = execution["evidence"] + execution["outputs"]
    bound = {ref["locator"]: ref["sha256"] for ref in references}
    require(len(bound) == len(references), "duplicate_envelope_reference")
    docs: list[Record] = []
    for name in ("plan.json", "raw-receipt.json", "evaluation.json", "producer-pin.json"):
        doc, raw = canary.research.load(bundle / name, max_bytes=canary.MAX_FILE)
        require(
            name in files
            and files[name]["sha256"] == digest(raw) == bound.get(name)
            and files[name]["size_bytes"] == len(raw),
            "changed_canary_file",
        )
        docs.append(doc)
    plan, raw_receipt, evaluation, recorded = docs
    limits = (
        "timeout_seconds",
        "repetitions",
        "warmups",
        "first_arm",
        "max_spread_basis_points",
        "output_limit_bytes",
    )
    require(
        all(canonical(plan.get(k)) == canonical(canary.PROTOCOL[k]) for k in limits)
        and plan["arms"]["baseline"]["env"] == canary.PROTOCOL["env"]
        and 2 * (plan["warmups"] + plan["repetitions"]) * plan["timeout_seconds"]
        == canary.PROTOCOL["command_deadline_budget_seconds"]
        == 16,
        "canary_budget_changed",
    )
    require(
        canonical(recorded) == canonical(pin)
        and plan["run_id"] == envelope["run_id"]
        and plan["attempt_id"] == attempt
        and plan["protocol_sha256"] == digest(canonical(canary.PROTOCOL))
        and plan["arms"]["baseline"]["source_revision"] == source
        and canonical(plan["arms"]["baseline"]) == canonical(plan["arms"]["candidate"])
        and raw_receipt["collector_instrumentation_detected"] is False
        and evaluation["classification"] == "inconclusive"
        and evaluation["acceptance_authorized"] is False,
        "different_source_or_canary",
    )
    return plan, raw_receipt, evaluation


def check_work(engine: ModuleType, receipt: Record) -> Record:
    """Each declared item is one recorded invocation, including the two warmups."""
    rows = receipt["observations"]
    require(len(rows) == len(STAGES), "wrong_invocation_count")
    stages: dict[str, Record] = {}
    for row in rows:
        suffix = "warmup" if row["iteration"] == -1 else str(row["iteration"])
        key = f"{row['arm']}.{suffix}"
        require(
            key not in stages and type(row["wall_ns"]) is int and row["wall_ns"] > 0,
            "invalid_invocation",
        )
        stages[key] = {
            "status": row["status"],
            "duration_ns": row["wall_ns"],
            "bytes_processed": row["stdout_bytes"],
        }
    coverage = engine.validate_stage_coverage(STAGES, stages)
    require(
        coverage["valid"] is True
        and coverage["observed_stages"] == list(STAGES)
        and coverage["total_duration_ns"] == sum(row["wall_ns"] for row in rows)
        and coverage["acceptance_authorized"] is False,
        "stage_coverage_differs",
    )
    # Falsify the two additional guarantees with the same observed timings.
    for reason, control in (
        ("missing_required_stages", {k: v for k, v in stages.items() if k != STAGES[0]}),
        ("zero_work_stage", {**stages, STAGES[0]: {**stages[STAGES[0]], "bytes_processed": 0}}),
    ):
        try:
            engine.validate_stage_coverage(STAGES, control)
        except ValueError as exc:
            if str(exc) != reason:
                raise
        else:
            raise ValueError("evaluator_accepted_incomplete_work")
    return coverage


def replay(
    bundle: Path,
    baseline: Path,
    candidate: Path,
    source: str,
    attempt: str,
    *,
    attempts: list[Record] | None = None,
) -> Record:
    active = canary.validate_pin(load(canary.ROOT / canary.PIN_PATH))
    proposed = canary.validate_pin(load(canary.ROOT / TRIAL))
    verify_update(active, proposed)
    original_plan, original_receipt, expected = read_observation(bundle, active, source, attempt)
    observations = digest(canonical([original_plan, original_receipt]))
    checks: list[Record] = [] if attempts is None else attempts

    def inspect(pin: Record, runtime: Path, step: str) -> None:
        # A failed trial can mutate its arguments before raising. Restoration
        # must replay the original bytes even along that failure path.
        plan, receipt = copy.deepcopy((original_plan, original_receipt))
        item: Record = dict(
            step=step,
            status="failed",
            revision=pin["revision"],
            pin_sha256=digest(canonical(pin)),
            observation_sha256=observations,
        )
        checks.append(item)
        with canary.verified_engine(pin, runtime) as engine:
            outcome = engine.evaluate_blocks(
                [(plan, receipt)],
                context_sha256=plan["context_sha256"],
                budget_basis_points=canary.PROTOCOL["budget_basis_points"],
                expected_pairs=1,
            )
            require(canonical(outcome) == canonical(expected), "evaluation_changed")
            item["evaluation_sha256"] = digest(canonical(outcome))
            if step == "trial":
                coverage = check_work(engine, receipt)
                item.update(
                    coverage_sha256=digest(canonical(coverage)),
                    invocations=len(STAGES),
                    rejected_controls=["missing_required_stages", "zero_work_stage"],
                )
            require(digest(canonical([plan, receipt])) == observations, "observation_mutated")
        item["status"] = "passed"

    inspect(active, baseline, "original")
    try:
        inspect(proposed, candidate, "trial")
    finally:
        inspect(active, baseline, "restored")
    return dict(
        schema_version=1,
        source_revision=source,
        run_id=original_plan["run_id"],
        attempt_id=attempt,
        observation_sha256=observations,
        checks=checks,
        default_changed=False,
        additional_blocks=0,
        performance_acceptance=False,
        scientific_admission=False,
        speedup_claim=False,
        scope="Single-block replay of the verified synthetic A/A canary. No command execution or new elapsed observation.",
    )


def main() -> None:
    env = os.environ
    require(
        env.get("GITHUB_ACTIONS") == "true"
        and env.get("RUNNER_ENVIRONMENT") == "github-hosted"
        and env.get("GITHUB_REPOSITORY") == "edithatogo/rare-venomics"
        and env.get("GITHUB_JOB") == "native-methylaid-qc",
        "unexpected_workflow_context",
    )
    temp = Path(env["RUNNER_TEMP"]).resolve(strict=True)
    attempt = f"github-{env['GITHUB_RUN_ID']}-{env['GITHUB_RUN_ATTEMPT']}"
    with tempfile.TemporaryDirectory(dir=temp) as stage:
        trial = Path(stage) / "runtime"
        canary.receive_runtime(canary.validate_pin(load(canary.ROOT / TRIAL)), trial)
        checks: list[Record] = []
        output = canary.ROOT / "artifacts/meth-qc"
        try:
            summary = replay(
                canary.ROOT / "artifacts/performance-canary",
                temp / "performance-evidence-runtime",
                trial,
                env["GITHUB_SHA"],
                attempt,
                attempts=checks,
            )
        finally:
            if any(item["status"] == "failed" for item in checks):
                canary.write_json(
                    output / "performance-update-failure.json",
                    dict(
                        schema_version=1,
                        status="failed",
                        source_revision=env["GITHUB_SHA"],
                        attempt_id=attempt,
                        checks=checks,
                        performance_acceptance=False,
                        scientific_admission=False,
                        speedup_claim=False,
                    ),
                )
        canary.write_json(output / "performance-update.json", summary)


if __name__ == "__main__":
    main()
