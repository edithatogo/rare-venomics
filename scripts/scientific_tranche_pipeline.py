#!/usr/bin/env python3
"""Schedule only the two existing frozen consumers and receive complete scientific families."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any, cast

import experiment_pipeline as ep
import factorial_pipeline as fp
import gold_result_index as gold
import publisher_strict_gate as gate
import venomics_requalification as vreq

ROOT = Path(__file__).resolve().parents[1]
CONSUMERS: dict[str, dict[str, Any]] = {
    "first-results": {
        "workflow": "venomics-first-results.yml",
        "workflow_id": 449229752,
        "module": "venomics_first_results",
        "artifact_prefix": "venomics-first-results",
        "result_dir": "venomics-results-validated",
        "gate_file": "venomics-strict-gate.json",
        "qualification_file": "venomics-qualification.json",
        "executed_status": "executed_pending_N2",
    },
    "vit": {
        "workflow": "venomics-vit-results.yml",
        "workflow_id": 449767086,
        "module": "venomics_vit_run",
        "artifact_prefix": "venomics-vit-results",
        "result_dir": "vit-results-validated",
        "gate_file": "vit-strict-gate.json",
        "qualification_file": "vit-qualification.json",
        "executed_status": "passed",
    },
}
MAX_ARCHIVE = 64 * 1024 * 1024
MAX_API = 4 * 1024 * 1024
WAIT_SECONDS = 2700
POLL_SECONDS = 20
JsonReader = Callable[[str], dict[str, Any]]


def digest(value: object) -> str:
    return ep.digest(ep.canonical(value))


def document(path: Path) -> dict[str, Any]:
    value, _ = ep.load(path)
    return cast(dict[str, Any], value)


def save(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(ep.canonical(value))


def _consumer(receiver: str) -> Any:
    ep.require(receiver in CONSUMERS, "unregistered scientific consumer")
    publisher_path = str(ROOT / "tools/hf-release")
    if publisher_path not in sys.path:
        sys.path.insert(0, publisher_path)
    if receiver == "first-results":
        import venomics_first_results

        return venomics_first_results
    import venomics_vit_run

    return venomics_vit_run


def source_files(root: Path, names: set[str]) -> dict[str, dict[str, str]]:
    files: dict[str, dict[str, str]] = {}
    for name in sorted(names):
        path = (
            ep.regular(root / ".github", name.removeprefix(".github/"))
            if name.startswith(".github/")
            else ep.regular(root, name)
        )
        raw = path.read_bytes()
        files[name] = {
            "sha256": ep.digest(raw),
            "git_blob": hashlib.sha1(
                b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False
            ).hexdigest(),
        }
    return files


def task_contract(receiver: str, root: Path = ROOT) -> dict[str, Any]:
    module = _consumer(receiver)
    freeze_path = str(vreq.LANES[receiver]["analysis"]) + "/freeze.json"
    freeze = document(ep.regular(root, freeze_path))
    historical = fp.historical_result_contract(receiver, root)
    names = set(gold.source_paths(root))
    software = {"files": source_files(root, names), "runtime": ep.execution_environment(root)}
    inputs = [
        {
            "repo_id": ep.HUB_REPOSITORY,
            "revision": module.HUB_REVISION,
            "path": obj["path_in_repo"],
            "size_bytes": obj["size_bytes"],
            "sha256": obj["sha256"],
        }
        for obj in module.selected_sources(root)
    ]
    inputs.sort(key=lambda row: row["path"])
    qualification = vreq.identity(root, receiver)
    binding = {
        "consumer": receiver,
        "tier": "confirmatory_frozen",
        "admission_scope": "existing_frozen_replay_only",
        "input_objects_sha256": digest(inputs),
        "software_sha256": digest(software),
        "protocol_sha256": historical["protocol_sha256"],
        "parameters_sha256": digest(freeze),
        "historical_contract_sha256": digest(historical),
        "execution_qualification": qualification,
    }
    reasons: list[str] = []
    try:
        module.read_freeze(root)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        reasons.append("current_execution_qualification_" + type(error).__name__)
    return {
        "consumer": receiver,
        "cell_id": digest(binding),
        "binding": binding,
        "software": software,
        "inputs": inputs,
        "n1_revision": freeze["n1_revision"],
        "numerical_protocol_sha256": freeze.get("protocol_sha256"),
        "expected_outputs": gold.expected_outputs(receiver, root),
        "status": "held" if reasons else "ready",
        "reason_codes": reasons,
    }


def build_plan(
    source_revision: str,
    metadata_plan: dict[str, Any],
    *,
    root: Path = ROOT,
    execute_frozen_replays: bool = False,
) -> dict[str, Any]:
    ep.require(type(execute_frozen_replays) is bool, "scientific replay opt-in type")
    ep.sha(source_revision, 40)
    cells = cast(list[dict[str, Any]], ep.sequence(metadata_plan["cells"]))
    ep.require(len(cells) <= 100000, "metadata plan exceeds bound")
    tasks = [task_contract(receiver, root) for receiver in sorted(CONSUMERS)]
    held = [
        {
            "cell_id": row["cell_id"],
            "tier": metadata_plan["tier"],
            "status": "held",
            "reason_codes": ["no_registered_frozen_scientific_consumer_for_factorial_cell"],
        }
        for row in cells
    ]
    plan = {
        "schema_version": 1,
        "record_type": "fixed_scientific_plan",
        "source_revision": source_revision,
        "orchestration_run_id": int(os.environ.get("GITHUB_RUN_ID", "0")),
        "orchestration_run_attempt": int(os.environ.get("GITHUB_RUN_ATTEMPT", "0")),
        "execution_enabled": execute_frozen_replays and host_context(source_revision),
        "execute_frozen_replays_requested": execute_frozen_replays,
        "metadata_plan_sha256": digest(metadata_plan),
        "scientific_admission": False,
        "scope": "existing_frozen_replays_and_explicit_unregistered_holds",
        "tasks": tasks,
        "held_factorial_cells": held,
        "registered_family_count": len(tasks),
        "ready_family_count": sum(row["status"] == "ready" for row in tasks),
    }
    return {**plan, "payload_sha256": digest(plan)}


def validate_plan(plan: dict[str, Any], *, root: Path = ROOT, current: bool = True) -> None:
    ep.mapping(
        plan,
        {
            "schema_version",
            "record_type",
            "source_revision",
            "orchestration_run_id",
            "orchestration_run_attempt",
            "execution_enabled",
            "execute_frozen_replays_requested",
            "metadata_plan_sha256",
            "scientific_admission",
            "scope",
            "tasks",
            "held_factorial_cells",
            "registered_family_count",
            "ready_family_count",
            "payload_sha256",
        },
    )
    ep.require(
        type(plan["schema_version"]) is int
        and plan["schema_version"] == 1
        and plan["record_type"] == "fixed_scientific_plan"
        and plan["scientific_admission"] is False
        and plan["scope"] == "existing_frozen_replays_and_explicit_unregistered_holds",
        "scientific plan scope differs",
    )
    ep.sha(plan["source_revision"], 40)
    ep.require(type(plan["execution_enabled"]) is bool, "scientific execution context type")
    ep.require(
        type(plan["execute_frozen_replays_requested"]) is bool, "scientific replay opt-in type"
    )
    ep.require(
        not plan["execution_enabled"] or plan["execute_frozen_replays_requested"],
        "scientific replay requires explicit opt-in",
    )
    for key in ("orchestration_run_id", "orchestration_run_attempt"):
        ep.require(type(plan[key]) is int and plan[key] >= 0, "orchestration identity differs")
    ep.require(
        plan["payload_sha256"] == digest({k: v for k, v in plan.items() if k != "payload_sha256"}),
        "scientific plan payload differs",
    )
    ep.sha(plan["metadata_plan_sha256"])
    held = cast(list[dict[str, Any]], ep.sequence(plan["held_factorial_cells"]))
    ep.require(len(held) <= 100000, "unregistered factorial hold bound")
    ep.require(len({row["cell_id"] for row in held}) == len(held), "duplicate factorial hold")
    for row in held:
        ep.mapping(row, {"cell_id", "status", "tier", "reason_codes"})
        ep.require(row["tier"] in {"exploratory_atlas", "confirmatory"}, "invalid held tier")
        ep.sha(row["cell_id"])
        ep.require(
            row["status"] == "held"
            and row["reason_codes"]
            == ["no_registered_frozen_scientific_consumer_for_factorial_cell"],
            "unregistered factorial cell cannot execute",
        )
    tasks = cast(list[dict[str, Any]], ep.sequence(plan["tasks"]))
    ep.require(
        [row["consumer"] for row in tasks] == sorted(CONSUMERS)
        and type(plan["registered_family_count"]) is int
        and plan["registered_family_count"] == len(tasks)
        and type(plan["ready_family_count"]) is int
        and plan["ready_family_count"] == sum(row["status"] == "ready" for row in tasks),
        "scientific consumer family differs",
    )
    for task in tasks:
        ep.require(task["status"] in {"held", "ready"}, "unknown scientific task state")
        ep.strings(task["reason_codes"])
        ep.require(
            bool(task["reason_codes"]) is (task["status"] == "held"),
            "scientific hold reasons differ",
        )
        ep.require(
            task["cell_id"] == digest(task["binding"])
            and task["binding"]["consumer"] == task["consumer"]
            and task["binding"]["tier"] == "confirmatory_frozen"
            and task["binding"]["software_sha256"] == digest(task["software"])
            and task["binding"]["input_objects_sha256"] == digest(task["inputs"]),
            "scientific task identity differs",
        )
        if current:
            ep.require(
                ep.canonical(task) == ep.canonical(task_contract(task["consumer"], root)),
                "scientific plan source changed",
            )


def empty_attempt(
    task: dict[str, Any], source: str, attempt: str, status: str, reasons: list[str]
) -> dict[str, Any]:
    ep.identifier(attempt)
    ep.require(status in {"held", "failed", "missing"}, "unexecuted attempt status differs")
    expected = len(task["expected_outputs"])
    receipt = {
        "schema_version": 1,
        "record_type": "scientific_family_attempt",
        "consumer": task["consumer"],
        "cell_id": task["cell_id"],
        "binding": task["binding"],
        "source_revision": source,
        "attempt_id": attempt,
        "status": status,
        "family": {
            "expected": expected,
            "complete": 0,
            "held": expected if status in {"held", "missing"} else 0,
            "failed": expected if status == "failed" else 0,
            "null": 0,
            "unit": "registered_output_objects",
        },
        "outputs": [],
        "output_family_sha256": None,
        "fresh_numerical_execution": False,
        "scientific_admission": False,
        "reason_codes": reasons,
        "result_scope": "unexecuted",
    }
    gold.row_for_receipt(receipt)
    return receipt


def github_json(endpoint: str) -> dict[str, Any]:
    ep.require(endpoint.startswith(f"repos/{gate.REPOSITORY}/"), "foreign API endpoint")
    raw = gate.read_command(["gh", "api", endpoint], time.monotonic() + 45)
    ep.require(len(raw.encode()) <= MAX_API, "API response exceeds bound")
    value = json.loads(raw, object_pairs_hook=ep.unique, parse_constant=ep.reject_constant)
    return cast(dict[str, Any], ep.mapping(value))


def host_context(source: str) -> bool:
    ep.sha(source, 40)
    expected = {
        "GITHUB_ACTIONS": "true",
        "RUNNER_ENVIRONMENT": "github-hosted",
        "GITHUB_REPOSITORY": gate.REPOSITORY,
        "GITHUB_REPOSITORY_ID": str(gate.REPOSITORY_ID),
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": source,
        "GITHUB_WORKFLOW_REF": f"{gate.REPOSITORY}/.github/workflows/medallion-graphrag-orchestrator.yml@refs/heads/main",
    }
    return (
        all(os.environ.get(k) == v for k, v in expected.items())
        and os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    )


def require_host(source: str) -> None:
    ep.require(host_context(source), "scientific scheduler context differs")


def current_strict(source: str, api: JsonReader = github_json) -> dict[str, Any]:
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        gate.require_current_source(source, deadline)
        response = api(
            f"repos/{gate.REPOSITORY}/actions/workflows/ci.yml/runs"
            f"?head_sha={source}&event=push&per_page=20"
        )
        run = gate.successful_run(response, source)
        if run is not None:
            gate.require_current_source(source, deadline)
            return run
        ep.require(time.monotonic() < deadline, "scientific Strict wait timed out")
        time.sleep(POLL_SECONDS)


def verify_run(run: dict[str, Any], receiver: str, source: str, attempt: int | None = None) -> None:
    expected = CONSUMERS[receiver]
    ep.require(
        run.get("workflow_id") == expected["workflow_id"]
        and run.get("path") == ".github/workflows/" + expected["workflow"]
        and run.get("head_sha") == source
        and run.get("head_branch") == "main"
        and run.get("event") in {"push", "workflow_dispatch"},
        "fixed scientific workflow identity differs",
    )
    for key in ("repository", "head_repository"):
        repository = ep.mapping(run.get(key))
        ep.require(
            repository.get("id") == gate.REPOSITORY_ID
            and repository.get("full_name") == gate.REPOSITORY,
            "workflow source repository differs",
        )
    for key in ("id", "run_attempt"):
        ep.require(type(run.get(key)) is int and run[key] > 0, "workflow run identity differs")
    ep.require(
        run.get("status")
        in {"completed", "queued", "in_progress", "waiting", "pending", "requested"},
        "unknown scientific workflow state",
    )
    if attempt is not None:
        ep.require(run["run_attempt"] == attempt, "workflow attempt differs")


def verify_software_source(
    task: dict[str, Any], source: str, api: JsonReader = github_json
) -> None:
    commit = api(f"repos/{gate.REPOSITORY}/git/commits/{source}")
    tree_sha = ep.sha(ep.mapping(commit["tree"])["sha"], 40)
    tree = api(f"repos/{gate.REPOSITORY}/git/trees/{tree_sha}?recursive=1")
    ep.require(tree.get("truncated") is False, "incomplete scientific source tree")
    items = cast(list[dict[str, Any]], ep.sequence(tree["tree"]))
    ep.require(len(items) <= 10000, "scientific source tree exceeds bound")
    blobs = {row["path"]: row["sha"] for row in items if row["type"] == "blob"}
    for name, pin in task["software"]["files"].items():
        ep.require(blobs.get(name) == pin["git_blob"], "executed software source differs")


def artifact_identity(
    artifact: dict[str, Any],
    run: dict[str, Any],
    receiver: str,
) -> dict[str, Any]:
    """Bind the run-level artifact to the actual selected provider attempt window."""
    expected_name = f"{CONSUMERS[receiver]['artifact_prefix']}-{run['head_sha']}-{run['id']}"
    ep.require(
        type(artifact.get("id")) is int
        and artifact["id"] > 0
        and artifact.get("name") == expected_name
        and type(artifact.get("size_in_bytes")) is int
        and 0 < artifact["size_in_bytes"] <= MAX_ARCHIVE
        and artifact.get("expired") is False,
        "provider artifact identity differs",
    )
    provider_digest = ep.text(artifact.get("digest"))
    ep.require(provider_digest.startswith("sha256:"), "provider artifact digest missing")
    sha256 = ep.sha(provider_digest.removeprefix("sha256:"))
    binding = ep.mapping(artifact.get("workflow_run"))
    wanted = {
        "id": run["id"],
        "repository_id": gate.REPOSITORY_ID,
        "head_repository_id": gate.REPOSITORY_ID,
        "head_sha": run["head_sha"],
    }
    ep.require(
        all(
            type(binding.get(key)) is type(value) and binding[key] == value
            for key, value in wanted.items()
        ),
        "provider artifact run differs",
    )
    created = ep.text(artifact.get("created_at"))
    started = ep.text(run.get("run_started_at"))
    completed = ep.text(run.get("updated_at"))
    instants = [
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        for value in (started, created, completed)
    ]
    ep.require(
        all(value.tzinfo is not None and value.utcoffset() is not None for value in instants)
        and instants[0] <= instants[1] <= instants[2],
        "artifact does not belong to the selected provider attempt",
    )
    return {
        "artifact_id": artifact["id"],
        "artifact_name": expected_name,
        "size_bytes": artifact["size_in_bytes"],
        "sha256": sha256,
        "created_at": created,
        "run_started_at": started,
        "workflow_run_id": run["id"],
        "workflow_run_attempt": run["run_attempt"],
    }


def verify_provider_receipt(
    receipt: dict[str, Any], task: dict[str, Any], api: JsonReader = github_json
) -> None:
    run_id = receipt["workflow_run_id"]
    attempt = receipt["workflow_run_attempt"]
    source = ep.sha(receipt["source_revision"], 40)
    for field in ("workflow_run_id", "workflow_run_attempt", "strict_run_id", "strict_run_attempt"):
        ep.require(
            type(receipt.get(field)) is int and receipt[field] > 0,
            "invalid provider receipt identity",
        )
    run = api(f"repos/{gate.REPOSITORY}/actions/runs/{run_id}/attempts/{attempt}")
    verify_run(run, task["consumer"], source, attempt)
    ep.require(
        run["id"] == run_id and run["status"] == "completed" and run["conclusion"] == "success",
        "scientific run not successful",
    )
    recorded = cast(dict[str, Any], ep.mapping(receipt["provider_artifact"]))
    ep.require(
        type(recorded.get("artifact_id")) is int and recorded["artifact_id"] > 0,
        "invalid provider artifact ID",
    )
    artifact = api(f"repos/{gate.REPOSITORY}/actions/artifacts/{recorded['artifact_id']}")
    ep.require(
        ep.canonical(recorded) == ep.canonical(artifact_identity(artifact, run, task["consumer"])),
        "provider artifact receipt differs",
    )
    ep.require(
        recorded["sha256"] == receipt["artifact_archive_sha256"], "provider archive hash differs"
    )
    verify_software_source(task, source, api)
    strict_id = receipt["strict_run_id"]
    strict_attempt = receipt["strict_run_attempt"]
    strict_run = api(f"repos/{gate.REPOSITORY}/actions/runs/{strict_id}/attempts/{strict_attempt}")
    accepted = gate.successful_run({"total_count": 1, "workflow_runs": [strict_run]}, source)
    ep.require(
        accepted is not None
        and accepted["id"] == strict_id
        and accepted["run_attempt"] == strict_attempt,
        "unverified Strict run",
    )


def receive_archive(
    archive: Path,
    task: dict[str, Any],
    run: dict[str, Any],
    attempt_id: str,
    output: Path,
    *,
    provider_artifact: dict[str, Any],
    execution_origin: str = "existing_provider_run",
    root: Path = ROOT,
    api: JsonReader = github_json,
) -> dict[str, Any]:
    ep.require(
        execution_origin in {"new_provider_run", "existing_provider_run"},
        "invalid numerical execution origin",
    )
    receiver = task["consumer"]
    config = CONSUMERS[receiver]
    source = ep.sha(run["head_sha"], 40)
    verify_run(run, receiver, source)
    ep.require(
        run["status"] == "completed" and run["conclusion"] == "success", "failed scientific run"
    )
    ep.require(
        task == task_contract(receiver, root) and task["status"] == "ready",
        "current qualification changed",
    )
    ep.require(
        archive.is_file() and not archive.is_symlink() and archive.stat().st_size <= MAX_ARCHIVE,
        "artifact archive bound",
    )
    ep.require(not output.exists() and not output.is_symlink(), "attempt output must be fresh")
    expected = task["expected_outputs"]
    result_dir = config["result_dir"]
    expected_names = {result_dir + "/" + obj["path"] for obj in expected} | {
        result_dir + "/execution.json",
        config["gate_file"],
        config["qualification_file"],
    }
    allowed_directories = {
        parent.as_posix()
        for name in expected_names
        for parent in Path(name).parents
        if parent != Path(".")
    }
    payloads: dict[str, bytes] = {}
    with zipfile.ZipFile(archive) as bundle:
        infos = bundle.infolist()
        ep.require(len(infos) <= 32, "artifact entry count bound")
        seen: set[str] = set()
        total = 0
        for info in infos:
            ep.relative(info.filename.rstrip("/"))
            ep.require(
                info.filename not in seen and not info.flag_bits & 1, "duplicate/encrypted artifact"
            )
            seen.add(info.filename)
            ep.require(not stat.S_ISLNK(info.external_attr >> 16), "linked artifact member")
            if info.is_dir():
                ep.require(
                    info.filename.rstrip("/") in allowed_directories,
                    "unexpected artifact directory",
                )
                continue
            ep.require(info.filename in expected_names, "unexpected scientific artifact member")
            total += info.file_size
            ep.require(
                total <= gold.MAX_BYTES and info.file_size <= gold.MAX_BYTES,
                "expanded artifact bound",
            )
            raw = bundle.read(info)
            ep.require(len(raw) == info.file_size, "artifact member length differs")
            payloads[info.filename] = raw
    ep.require(set(payloads) == expected_names, "incomplete scientific artifact family")

    def control(name: str) -> dict[str, Any]:
        raw = payloads[name]
        ep.require(len(raw) <= MAX_API, "scientific control object bound")
        return cast(
            dict[str, Any],
            ep.mapping(
                json.loads(raw, object_pairs_hook=ep.unique, parse_constant=ep.reject_constant)
            ),
        )

    execution = control(result_dir + "/execution.json")
    strict = control(config["gate_file"])
    qualification = control(config["qualification_file"])
    ep.require(
        execution["status"] == config["executed_status"]
        and execution["source_revision"] == source
        and str(execution["github_run_id"]) == str(run["id"])
        and execution["hub_revision"] == task["inputs"][0]["revision"]
        and execution["n1_revision"] == task["n1_revision"]
        and isinstance(execution["python"], str)
        and execution["python"].startswith(task["software"]["runtime"]["python"])
        and execution["execution_qualification"] == task["binding"]["execution_qualification"]
        and execution["historical_replay"]["status"] == "identical"
        and execution["historical_replay"]["comparison"] == "exact_bytes"
        and execution["historical_replay"]["outputs"] == expected
        and sorted(execution["outputs"], key=lambda obj: obj["path"]) == expected,
        "execution receipt differs from complete frozen replay",
    )
    if receiver == "first-results":
        ep.require(
            execution["freeze_sha256"] == vreq.ORIGINAL_FREEZES[receiver]
            and execution["failures"] == []
            and execution["source_scripts_executed"] is False
            and execution["participant_labelled_outputs"] is False
            and len(execution["commands"]) == 3
            and all(row["exit_code"] == 0 for row in execution["commands"]),
            "fixed complete consumer execution differs",
        )
    else:
        ep.require(
            execution["protocol_sha256"] == task["numerical_protocol_sha256"]
            and execution["exit_code"] == 0,
            "fixed VIT execution differs",
        )
    wanted_inputs = [
        {k: obj[k] for k in ("path", "size_bytes", "sha256")} for obj in task["inputs"]
    ]
    actual_inputs = sorted(
        [
            {"path": obj["path_in_repo"], "size_bytes": obj["size_bytes"], "sha256": obj["sha256"]}
            for obj in execution["inputs"]
        ],
        key=lambda obj: obj["path"],
    )
    ep.require(actual_inputs == wanted_inputs, "executed input family differs")
    ep.require(
        qualification["status"] == "passed"
        and qualification["lane"] == receiver
        and all(
            qualification.get(k) == v for k, v in task["binding"]["execution_qualification"].items()
        ),
        "execution qualification receipt differs",
    )
    ep.require(
        strict["status"] == "passed" and strict["source_revision"] == source,
        "scientific Strict receipt differs",
    )
    receipt: dict[str, Any] = {
        **empty_attempt(task, source, attempt_id, "held", ["receiving_not_complete"]),
        "status": "passed" if execution_origin == "new_provider_run" else "cached",
        "family": {
            "expected": len(expected),
            "complete": len(expected),
            "held": 0,
            "failed": 0,
            "null": 0,
            "unit": "registered_output_objects",
        },
        "outputs": expected,
        "output_family_sha256": digest(expected),
        "fresh_numerical_execution": execution_origin == "new_provider_run",
        "receiving_mode": execution_origin,
        "provider_artifact": provider_artifact,
        "reason_codes": [],
        "result_scope": "verified_frozen_replay",
        "provider_verification": "fixed_workflow_source_and_complete_family",
        "workflow_run_id": run["id"],
        "workflow_run_attempt": run["run_attempt"],
        "strict_run_id": strict["strict_run_id"],
        "strict_run_attempt": strict["strict_run_attempt"],
        "artifact_archive_sha256": ep.digest(archive.read_bytes()),
        "execution_receipt_sha256": ep.digest(payloads[result_dir + "/execution.json"]),
        "qualification_receipt_sha256": ep.digest(payloads[config["qualification_file"]]),
        "strict_receipt_sha256": ep.digest(payloads[config["gate_file"]]),
    }
    verify_provider_receipt(receipt, task, api)
    output.mkdir(parents=True)
    family_dir = output / "family"
    family_dir.mkdir()
    for obj in expected:
        raw = payloads[result_dir + "/" + obj["path"]]
        ep.require(
            len(raw) == obj["size_bytes"] and ep.digest(raw) == obj["sha256"],
            "scientific output bytes differ",
        )
        destination = family_dir / obj["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
    vreq.compare_outputs(root, receiver, family_dir)
    gold.validate_receipt(receipt, task, family_dir, root=root)
    save(output / "receipt.json", receipt)
    return receipt


def registered_artifact(run: dict[str, Any], receiver: str, api: JsonReader) -> dict[str, Any]:
    inventory = api(f"repos/{gate.REPOSITORY}/actions/runs/{run['id']}/artifacts?per_page=100")
    artifacts = cast(list[dict[str, Any]], ep.sequence(inventory["artifacts"]))
    ep.require(
        inventory["total_count"] == len(artifacts) and len(artifacts) <= 100,
        "artifact inventory incomplete",
    )
    expected_name = f"{CONSUMERS[receiver]['artifact_prefix']}-{run['head_sha']}-{run['id']}"
    matches = [row for row in artifacts if row["name"] == expected_name]
    ep.require(len(matches) == 1, "missing or ambiguous fixed result artifact")
    return matches[0]


def download_artifact(
    run: dict[str, Any], receiver: str, path: Path, api: JsonReader = github_json
) -> dict[str, Any]:
    artifact = registered_artifact(run, receiver, api)
    expected_name = artifact["name"]
    ep.require(
        artifact["expired"] is False
        and type(artifact["size_in_bytes"]) is int
        and 0 < artifact["size_in_bytes"] <= MAX_ARCHIVE
        and type(artifact["id"]) is int
        and artifact["id"] > 0,
        "result artifact unavailable or oversized",
    )
    actual = api(f"repos/{gate.REPOSITORY}/actions/runs/{run['id']}/attempts/{run['run_attempt']}")
    verify_run(actual, receiver, run["head_sha"], run["run_attempt"])
    ep.require(
        actual["id"] == run["id"]
        and actual["status"] == "completed"
        and actual["conclusion"] == "success",
        "provider attempt not successful",
    )
    identity = artifact_identity(artifact, actual, receiver)
    sha256 = identity["sha256"]
    source: dict[str, Any] = {
        "artifact_id": artifact["id"],
        "artifact_name": expected_name,
        "repository": gate.REPOSITORY,
        "repository_id": gate.REPOSITORY_ID,
        "run_id": run["id"],
        "head_revision": run["head_sha"],
        "checkout_revision": run["head_sha"],
        "source_path": "artifacts/scientific.zip",
        "size_bytes": artifact["size_in_bytes"],
        "sha256": sha256,
        "zip_members": {},
    }
    _download_registered_artifact(source, path)
    ep.model_eval.verify_artifact(path, source["size_bytes"], sha256)
    return identity


def _download_registered_artifact(source: dict[str, Any], path: Path) -> None:
    """Reuse the reviewed streaming byte/time bound and artifact identity receiver."""
    publisher_path = str(ROOT / "tools/hf-release")
    if publisher_path not in sys.path:
        sys.path.insert(0, publisher_path)
    import publish_limma_replay_evidence as replay

    replay.download_artifact(cast(replay.Artifact, source), path)


def _matching_runs(task: dict[str, Any], source: str, api: JsonReader) -> list[dict[str, Any]]:
    workflow = CONSUMERS[task["consumer"]]["workflow"]
    result = api(
        f"repos/{gate.REPOSITORY}/actions/workflows/{workflow}/runs?head_sha={source}&per_page=100"
    )
    runs = cast(list[dict[str, Any]], ep.sequence(result["workflow_runs"]))
    ep.require(
        result["total_count"] == len(runs) and len(runs) <= 100,
        "scientific run inventory incomplete",
    )
    for run in runs:
        verify_run(run, task["consumer"], source)
    return runs


def reusable_run(
    prior: list[dict[str, Any]], receiver: str, api: JsonReader
) -> dict[str, Any] | None:
    """Prefer the latest available provider without mistaking expiry for a valid cache hit."""
    for row in sorted(prior, key=lambda item: item["id"], reverse=True):
        if row["status"] != "completed":
            return row
        if row["conclusion"] == "success":
            expired = registered_artifact(row, receiver, api).get("expired")
            ep.require(type(expired) is bool, "provider expiry unknown")
            if not expired:
                return row
    return None


def _execute_task(
    plan: dict[str, Any],
    receiver: str,
    attempt_id: str,
    output: Path,
    *,
    api: JsonReader = github_json,
) -> dict[str, Any]:
    validate_plan(plan)
    task = next(row for row in plan["tasks"] if row["consumer"] == receiver)
    source = plan["source_revision"]
    ep.require(not output.exists() and not output.is_symlink(), "scientific attempt exists")
    if task["status"] != "ready" or not plan["execution_enabled"]:
        reasons = task["reason_codes"] or [
            "explicit_frozen_replay_opt_in_required"
            if not plan["execute_frozen_replays_requested"]
            else "trusted_main_execution_context_required"
        ]
        receipt = empty_attempt(task, source, attempt_id, "held", reasons)
        save(output / "receipt.json", receipt)
        return receipt
    require_host(source)
    current_strict(source, api)
    cached = restore_cached_attempt(task, attempt_id, output, api=api)
    if cached is not None:
        return cached
    deadline = time.monotonic() + WAIT_SECONDS
    prior = _matching_runs(task, source, api)
    selected = reusable_run(prior, receiver, api)
    launched = selected is None
    if selected is None:
        workflow = CONSUMERS[receiver]["workflow"]
        gate.require_current_source(source, deadline)
        gate.read_command(
            [
                "gh",
                "api",
                "--method",
                "POST",
                f"repos/{gate.REPOSITORY}/actions/workflows/{workflow}/dispatches",
                "-f",
                "ref=main",
            ],
            deadline,
        )
    ignored_ids: set[int] = {row["id"] for row in prior} if selected is None else set()
    try:
        while True:
            gate.require_current_source(source, deadline)
            if selected is None:
                matches = [
                    row for row in _matching_runs(task, source, api) if row["id"] not in ignored_ids
                ]
                ep.require(len(matches) <= 1, "ambiguous scientific dispatch receiving")
                selected = matches[0] if matches else None
            else:
                selected = api(f"repos/{gate.REPOSITORY}/actions/runs/{selected['id']}")
                verify_run(selected, receiver, source)
            if selected is not None and selected["status"] == "completed":
                ep.require(selected["conclusion"] == "success", "scientific consumer failed")
                with tempfile.TemporaryDirectory(prefix="scientific-receiving-") as temporary:
                    archive = Path(temporary) / "result.zip"
                    identity = download_artifact(selected, receiver, archive, api)
                    return receive_archive(
                        archive,
                        task,
                        selected,
                        attempt_id,
                        output,
                        provider_artifact=identity,
                        execution_origin="new_provider_run"
                        if launched
                        else "existing_provider_run",
                        api=api,
                    )
            ep.require(time.monotonic() < deadline, "scientific consumer timed out")
            time.sleep(POLL_SECONDS)
    except (ValueError, OSError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        receipt = empty_attempt(task, source, attempt_id, "failed", [type(error).__name__])
        if selected is not None:
            receipt.update(
                workflow_run_id=selected["id"], workflow_run_attempt=selected["run_attempt"]
            )
        save(output / "receipt.json", receipt)
        return receipt


def execute_task(
    plan: dict[str, Any],
    receiver: str,
    attempt_id: str,
    output: Path,
    *,
    api: JsonReader = github_json,
) -> dict[str, Any]:
    ep.require(receiver in CONSUMERS, "unregistered scientific consumer")
    ep.require(not output.exists() and not output.is_symlink(), "scientific attempt exists")
    task = next(row for row in plan["tasks"] if row["consumer"] == receiver)
    try:
        return _execute_task(plan, receiver, attempt_id, output, api=api)
    except Exception as error:
        # External SDK failures must retain a sanitized failed attempt too.
        receipt = empty_attempt(
            task, plan["source_revision"], attempt_id, "failed", [type(error).__name__]
        )
        save(output / "receipt.json", receipt)
        return receipt


def public_object(
    publisher: Any,
    hub: Any,
    revision: str,
    name: str,
    *,
    limit: int,
    pin: dict[str, Any] | None = None,
) -> Path:
    """Check immutable public object metadata before invoking the SDK transfer."""
    ep.sha(revision, 40)
    ep.relative(name)
    entries = cast(
        list[Any],
        ep.sequence(
            hub.get_paths_info(
                ep.HUB_REPOSITORY,
                [name],
                repo_type="dataset",
                revision=revision,
            )
        ),
    )
    ep.require(len(entries) == 1, "public Gold object metadata missing or ambiguous")
    entry = entries[0]
    ep.require(
        getattr(entry, "path", None) == name
        and type(getattr(entry, "size", None)) is int
        and 0 < entry.size <= limit,
        "public Gold object exceeds transfer bound",
    )
    if pin is not None:
        ep.require(
            type(pin["size_bytes"]) is int and pin["size_bytes"] == entry.size,
            "public Gold declared size differs",
        )
        ep.sha(pin["sha256"])
    cached = publisher.public_download(ep.HUB_REPOSITORY, name, revision).resolve(strict=True)
    ep.require(
        cached.is_file() and cached.stat().st_size == entry.size,
        "public Gold received size differs",
    )
    if pin is not None:
        ep.model_eval.verify_artifact(cached, pin["size_bytes"], pin["sha256"])
    return cast(Path, cached)


def receive_remote_export(
    revision: str,
    prefix: str,
    output: Path,
    *,
    publisher: Any,
    hub: Any = None,
) -> dict[str, Any]:
    ep.sha(revision, 40)
    ep.require(prefix.startswith(gold.PREFIX), "foreign Gold prefix")
    ep.sha(prefix.removeprefix(gold.PREFIX))
    ep.require(not output.exists() and not output.is_symlink(), "remote Gold destination exists")
    if hub is None:
        from huggingface_hub import HfApi

        hub = HfApi(token=False)
    manifest_path = prefix + "/output-manifest.json"
    cached = public_object(publisher, hub, revision, manifest_path, limit=MAX_API)
    manifest = document(cached)
    ep.require(
        manifest["content_id"] == prefix.removeprefix(gold.PREFIX)
        and manifest["content_id"]
        == digest({k: v for k, v in manifest.items() if k != "content_id"}),
        "Gold destination identity differs",
    )
    rows = cast(list[dict[str, Any]], ep.sequence(manifest["objects"]))
    ep.require(0 < len(rows) < gold.MAX_FILES, "remote Gold inventory bound")
    names = [ep.relative(row["path"]) for row in rows]
    ep.require(
        len(names) == len(set(names))
        and names == sorted(names)
        and "output-manifest.json" not in names,
        "remote Gold inventory differs",
    )
    for row in rows:
        ep.require(
            type(row["size_bytes"]) is int and 0 < row["size_bytes"] <= gold.MAX_BYTES,
            "remote Gold object size bound",
        )
        ep.sha(row["sha256"])
    ep.require(
        sum(row["size_bytes"] for row in rows) + cached.stat().st_size <= gold.MAX_BYTES,
        "remote Gold size bound",
    )
    output.mkdir(parents=True)
    (output / "output-manifest.json").write_bytes(cached.read_bytes())
    for row in rows:
        relative = ep.relative(row["path"])
        limit = gold.MAX_INDEX_BYTES if relative == gold.INDEX_NAME else gold.MAX_BYTES
        remote = public_object(
            publisher, hub, revision, prefix + "/" + relative, limit=limit, pin=row
        )
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            with remote.open("rb") as source:
                shutil.copyfileobj(source, stream)
    return gold.validate_export(output)


def cached_attempt(
    task: dict[str, Any], export: Path, attempt_id: str, *, api: JsonReader = github_json
) -> dict[str, Any] | None:
    manifest = gold.validate_export(export)
    rows = gold.read_index(
        export / gold.INDEX_NAME, manifest["index"]["sha256"], manifest["index"]["size_bytes"]
    )
    matches = [
        row for row in rows if row["cell_id"] == task["cell_id"] and row["status"] in gold.SUCCESS
    ]
    for row in sorted(
        matches,
        key=lambda item: (item["workflow_run_id"], item["workflow_run_attempt"]),
        reverse=True,
    ):
        receipt = document(gold.regular(export, row["receipt_path"]))
        family = export / f"families/{row['cell_id']}/{row['attempt_id']}"
        gold.validate_receipt(receipt, task, family)
        verify_provider_receipt(receipt, task, api)
        result = {
            **receipt,
            "attempt_id": attempt_id,
            "status": "cached",
            "fresh_numerical_execution": False,
            "receiving_mode": "verified_gold_cache",
            "cache_source": {
                "content_id": manifest["content_id"],
                "receipt_sha256": row["receipt_sha256"],
            },
        }
        gold.validate_receipt(result, task, family)
        return {"receipt": result, "family_dir": family}
    return None


def restore_cached_attempt(
    task: dict[str, Any],
    attempt_id: str,
    output: Path,
    *,
    api: JsonReader = github_json,
    publisher: Any = None,
    hub: Any = None,
) -> dict[str, Any] | None:
    """Discover one immutable Hub snapshot; only verified complete families can skip execution."""
    if publisher is None:
        publisher_path = str(ROOT / "tools/hf-release")
        if publisher_path not in sys.path:
            sys.path.insert(0, publisher_path)
        import publisher as publisher_module

        publisher = publisher_module
    if hub is None:
        from huggingface_hub import HfApi

        hub = HfApi(token=False)
    info = hub.repo_info(ep.HUB_REPOSITORY, repo_type="dataset")
    ep.require(info.private is False, "Gold cache repository must remain public")
    revision = ep.sha(info.sha, 40)
    prefix = gold.PREFIX.rstrip("/")
    if not hub.get_paths_info(ep.HUB_REPOSITORY, [prefix], repo_type="dataset", revision=revision):
        return None
    manifests: list[str] = []
    for entry_number, entry in enumerate(
        hub.list_repo_tree(
            ep.HUB_REPOSITORY,
            path_in_repo=prefix,
            recursive=True,
            repo_type="dataset",
            revision=revision,
        ),
        start=1,
    ):
        ep.require(entry_number <= 32 * (gold.MAX_FILES + 1), "Gold cache tree exceeds bound")
        path = entry.path
        if path.endswith("/output-manifest.json"):
            relative = path.removeprefix(gold.PREFIX)
            content_id, slash, name = relative.partition("/")
            ep.require(
                slash == "/" and name == "output-manifest.json", "unexpected Gold cache layout"
            )
            ep.sha(content_id)
            manifests.append(path)
            ep.require(len(manifests) <= 32, "Gold cache catalogue exceeds reviewed bound")
    ep.require(len(manifests) == len(set(manifests)), "duplicate Gold cache manifest")
    for name in sorted(manifests):
        remote = public_object(publisher, hub, revision, name, limit=MAX_API)
        manifest = document(remote)
        ep.require(
            manifest["content_id"]
            == digest({k: v for k, v in manifest.items() if k != "content_id"})
            and name == gold.PREFIX + manifest["content_id"] + "/output-manifest.json",
            "Gold cache manifest identity differs",
        )
        pin = manifest["index"]
        index_path = public_object(
            publisher,
            hub,
            revision,
            gold.PREFIX + manifest["content_id"] + "/" + gold.INDEX_NAME,
            limit=gold.MAX_INDEX_BYTES,
            pin=pin,
        )
        rows = gold.read_index(index_path, pin["sha256"], pin["size_bytes"])
        if not any(
            row["cell_id"] == task["cell_id"] and row["status"] in gold.SUCCESS for row in rows
        ):
            continue
        with tempfile.TemporaryDirectory(prefix="scientific-cache-") as temporary:
            export = Path(temporary) / "export"
            cache_prefix = gold.PREFIX + manifest["content_id"]
            receive_remote_export(revision, cache_prefix, export, publisher=publisher, hub=hub)
            received = cached_attempt(task, export, attempt_id, api=api)
            ep.require(received is not None, "matching Gold cache disappeared")
            assert received is not None
            receipt = received["receipt"]
            receipt["cache_source"].update(
                repo_id=ep.HUB_REPOSITORY, revision=revision, prefix=cache_prefix
            )
            output.mkdir(parents=True)
            shutil.copytree(received["family_dir"], output / "family")
            gold.validate_receipt(receipt, task, output / "family")
            save(output / "receipt.json", receipt)
            return cast(dict[str, Any], receipt)
    return None


def reconcile(plan: dict[str, Any], attempt_dirs: list[Path], output: Path) -> dict[str, Any]:
    validate_plan(plan)
    attempts: list[dict[str, Any]] = []
    tasks = {row["cell_id"]: row for row in plan["tasks"]}
    seen: set[tuple[str, str]] = set()
    for directory in attempt_dirs:
        receipt = document(ep.regular(directory, "receipt.json"))
        key = (receipt["cell_id"], receipt["attempt_id"])
        ep.require(key not in seen and key[0] in tasks, "duplicate or unknown scientific attempt")
        seen.add(key)
        family = directory / "family" if receipt["status"] in gold.SUCCESS else None
        gold.validate_receipt(receipt, tasks[key[0]], family)
        attempts.append({"receipt": receipt, "family_dir": family})
    for cell_id, task in tasks.items():
        if not any(key[0] == cell_id for key in seen):
            status = (
                "held" if task["status"] != "ready" or not plan["execution_enabled"] else "missing"
            )
            reason = task["reason_codes"] or [
                "scheduled_family_receipt_missing"
                if plan["execution_enabled"]
                else "explicit_frozen_replay_opt_in_required"
                if not plan["execute_frozen_replays_requested"]
                else "trusted_main_execution_context_required"
            ]
            receipt = empty_attempt(task, plan["source_revision"], "missing", status, reason)
            attempts.append({"receipt": receipt, "family_dir": None})
    manifest = gold.write_export(plan, attempts, output)
    receipts = [item["receipt"] for item in attempts]
    states = [row["status"] for row in receipts]
    succeeded = {row["cell_id"] for row in receipts if row["status"] in gold.SUCCESS}
    required = {cid for cid, task in tasks.items() if task["status"] == "ready"}
    complete = not plan["execution_enabled"] or required <= succeeded
    return {
        "schema_version": 1,
        "status": "complete" if complete else "incomplete",
        "content_id": manifest["content_id"],
        "counts": {status: states.count(status) for status in sorted(gold.STATUSES)},
        "unregistered_factorial_holds": len(plan["held_factorial_cells"]),
        "fresh_numerical_families": len(
            {row["cell_id"] for row in receipts if row["status"] == "passed"}
        ),
        "execution_enabled": plan["execution_enabled"],
        "scientific_admission": False,
    }


def verify_export_providers(bundle: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    """Recheck real provider evidence for every cache-eligible indexed family."""
    ep.require(
        gold.validate_export(bundle) == manifest, "Gold export changed before provider verification"
    )
    plan = document(gold.regular(bundle, "plan.json"))
    validate_plan(plan)
    tasks = {row["cell_id"]: row for row in plan["tasks"]}
    index = manifest["index"]
    rows = gold.read_index(
        gold.regular(bundle, gold.INDEX_NAME), index["sha256"], index["size_bytes"]
    )
    verified = 0
    seen: set[tuple[str, int, int, str, int, int, str]] = set()
    provider_runs: set[tuple[str, int, int, str]] = set()
    for row in rows:
        if row["status"] not in gold.SUCCESS:
            continue
        receipt = document(gold.regular(bundle, row["receipt_path"]))
        task = tasks[row["cell_id"]]
        provider = (
            task["consumer"],
            receipt["workflow_run_id"],
            receipt["workflow_run_attempt"],
            receipt["source_revision"],
        )
        key = (
            *provider,
            receipt["strict_run_id"],
            receipt["strict_run_attempt"],
            digest(receipt["provider_artifact"]),
        )
        if key not in seen:
            verify_provider_receipt(receipt, task)
            seen.add(key)
            provider_runs.add(provider)
        verified += 1
    expected = index["status_counts"]["passed"] + index["status_counts"]["cached"]
    ep.require(verified == expected, "Gold provider denominator differs")
    return {
        "schema_version": 1,
        "content_id": manifest["content_id"],
        "source_revision": manifest["source_revision"],
        "orchestration_run_id": manifest["orchestration_run_id"],
        "orchestration_run_attempt": manifest["orchestration_run_attempt"],
        "actual_provider_receipts_verified": verified,
        "unique_provider_runs_verified": len(provider_runs),
        "cache_authority": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    planner = sub.add_parser("plan")
    planner.add_argument("--metadata-plan", type=Path, required=True)
    planner.add_argument("--source-revision", required=True)
    planner.add_argument("--out", type=Path, required=True)
    planner.add_argument("--execute-frozen-replays", action="store_true")
    runner = sub.add_parser("run")
    runner.add_argument("--plan", type=Path, required=True)
    runner.add_argument("--consumer", choices=sorted(CONSUMERS), required=True)
    runner.add_argument("--attempt-id", required=True)
    runner.add_argument("--out", type=Path, required=True)
    receiver = sub.add_parser("reconcile")
    receiver.add_argument("--plan", type=Path, required=True)
    receiver.add_argument("--attempt-dir", type=Path, action="append", default=[])
    receiver.add_argument("--out", type=Path, required=True)
    receiver.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "plan":
        plan = build_plan(
            args.source_revision,
            document(args.metadata_plan),
            execute_frozen_replays=args.execute_frozen_replays,
        )
        save(args.out, plan)
        return 0
    plan = document(args.plan)
    if args.command == "run":
        receipt = execute_task(plan, args.consumer, args.attempt_id, args.out)
        return int(receipt["status"] in {"failed", "missing"})
    result = reconcile(plan, args.attempt_dir, args.out)
    save(args.receipt, result)
    return int(result["status"] != "complete")


if __name__ == "__main__":
    raise SystemExit(main())
