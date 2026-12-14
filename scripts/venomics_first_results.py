"""Receive exact public sources and execute the three reviewed venomics consumers.

The entry points and input selection are repository owned. The freeze binds
protocols, code, review evidence and immutable source bytes; it cannot supply
commands or imports. Only aggregate outputs enter the result inventory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import resource
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import publisher
import publisher_strict_gate as strict_gate
import venomics_requalification as requalification

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = "research/analyses/venomics-first-results-2026-12-11"
HUB_REVISION = "5d6bc611a16e39b061c670f60611a05a3b187afe"
SOURCES = {
    "v01": "research/releases/2026-12-11-v01-public-sources/manifest.json",
    "bothrops": "research/releases/2026-12-11-v02-animal-originals/manifest.json",
    "t06": "research/releases/2026-12-11-t06-response-originals/manifest.json",
}
CONSUMERS = {
    "v01": "scripts/venomics_v01_results.py",
    "bothrops": "scripts/venomics_bothrops_results.py",
    "t06": "scripts/venomics_t06_results.py",
}
REQUIRED_CODE = {
    "scripts/venomics_first_results.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    "scripts/lysosomal_workbook_design.py",
    "scripts/post_qc_design.py",
    "scripts/publisher_strict_gate.py",
    ".github/workflows/venomics-first-results.yml",
    "research/qualification/venomics-designs-2026-12-11/v01/qualify.py",
    "research/qualification/venomics-designs-2026-12-11/v02/qualify.py",
    "research/qualification/venomics-designs-2026-12-11/joint/qualify.py",
    "research/qualification/venomics-designs-2026-12-11/t06/qualify_designs.py",
    *CONSUMERS.values(),
}
PUBLIC_OUTPUTS = {
    "v01/results.json",
    "bothrops/results.json",
    "t06/receipt.json",
    "t06/feature-response.csv",
    "t06/excluded-features.csv",
}


def wait_for_strict(source_revision: str) -> dict[str, Any]:
    """Reuse the verified read-only gate with this fixed consumer's own context."""
    workflow = (
        f"{strict_gate.REPOSITORY}/.github/workflows/venomics-first-results.yml@refs/heads/main"
    )
    expected = {
        "GITHUB_REPOSITORY": strict_gate.REPOSITORY,
        "GITHUB_REPOSITORY_ID": str(strict_gate.REPOSITORY_ID),
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": source_revision,
        "GITHUB_WORKFLOW_REF": workflow,
    }
    if (
        not re.fullmatch(r"[0-9a-f]{40}", source_revision)
        or any(os.environ.get(name) != value for name, value in expected.items())
        or os.environ.get("GITHUB_EVENT_NAME") not in {"push", "workflow_dispatch"}
    ):
        raise strict_gate.GateError("fixed consumer context differs")
    started = time.monotonic()
    deadline = started + strict_gate.WAIT_SECONDS
    while True:
        strict_gate.require_current_source(source_revision, deadline)
        response = strict_gate.read_command(
            [
                "gh",
                "api",
                f"repos/{strict_gate.REPOSITORY}/actions/workflows/ci.yml/runs"
                f"?head_sha={source_revision}&event=push&per_page=20",
            ],
            deadline,
        )
        run = strict_gate.successful_run(json.loads(response), source_revision)
        if run is not None:
            strict_gate.require_current_source(source_revision, deadline)
            return {
                "schema_version": 1,
                "status": "passed",
                "source_revision": source_revision,
                "strict_run_id": run["id"],
                "strict_run_attempt": run["run_attempt"],
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "scientific_admission": False,
            }
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise strict_gate.GateError("Strict CI wait timed out")
        time.sleep(min(strict_gate.POLL_SECONDS, remaining))


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def checked_path(root: Path, name: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9.][A-Za-z0-9._/-]*", name) or any(
        part in {"", ".", ".."} for part in name.split("/")
    ):
        raise ValueError("invalid fixed relative path")
    target = root.absolute() / name
    if target.is_symlink() or target.resolve() != target:
        raise ValueError("linked fixed path")
    return target


def read_freeze(root: Path) -> dict[str, Any]:
    freeze_path = checked_path(root, ANALYSIS + "/freeze.json")
    value: dict[str, Any] = json.loads(freeze_path.read_bytes())
    if value.get("schema_version") != 1 or value.get("status") != "frozen_reviewed":
        raise ValueError("analysis is not frozen and reviewed")
    revision = value.get("n1_revision", "")
    if not isinstance(revision, str) or re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("missing immutable N1 revision")
    if set(value["protocols"]) != set(SOURCES):
        raise ValueError("incomplete protocol family")
    if not REQUIRED_CODE.issubset(value["code_and_evidence"]):
        raise ValueError("missing consumer or environment binding")
    for stream, pin in value["protocols"].items():
        name = ANALYSIS + f"/{stream}/n1.json"
        raw = checked_path(root, name).read_bytes()
        historic = subprocess.check_output(
            ["git", "show", f"{revision}:{name}"], cwd=root, timeout=30
        )
        if digest(raw) != pin or historic != raw:
            raise ValueError("frozen N1 changed")
    if not value["independent_reviews"] or any(
        name not in value["code_and_evidence"] for name in value["independent_reviews"]
    ):
        raise ValueError("unbound independent review")
    for name in value["independent_reviews"]:
        review = json.loads(checked_path(root, name).read_bytes())
        if review.get("decision") != "accepted_before_execution":
            raise ValueError("independent review has not admitted execution")
    for stream, name in SOURCES.items():
        if digest(checked_path(root, name).read_bytes()) != value["manifests"][stream]:
            raise ValueError("source manifest changed")
    if value["hub_revision"] != HUB_REVISION:
        raise ValueError("unreviewed input revision")
    requalification.validate_bindings(root, "first-results", value)
    return value


def selected_sources(root: Path) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    for stream, name in SOURCES.items():
        manifest = json.loads(checked_path(root, name).read_bytes())
        for obj in manifest["objects"]:
            remote = obj["path_in_repo"]
            if obj["kind"] != "external_source":
                continue
            if stream == "bothrops" and not remote.startswith("bronze/venomics/bothrops-pairs/"):
                continue
            if stream == "t06" and not remote.startswith("bronze/geo/GSE287744/"):
                continue
            local = (
                obj["cache_path"]
                if stream == "v01"
                else "bothrops/" + Path(remote).name
                if stream == "bothrops"
                else "t06/GSE287744/" + Path(remote).name
            )
            selected.append({**obj, "stream": stream, "local_path": local})
    if len(selected) != 20 or len({obj["local_path"] for obj in selected}) != 20:
        raise ValueError("unexpected fixed source selection")
    return selected


def receive(root: Path, work: Path, selected_stream: str) -> list[dict[str, Any]]:
    if selected_stream not in SOURCES:
        raise ValueError("unregistered stream")
    inventory: list[dict[str, Any]] = []
    for obj in selected_sources(root):
        if obj["stream"] != selected_stream:
            continue
        try:
            cached = publisher.public_download(
                "edithatogo/rare-omics-atlas", obj["path_in_repo"], HUB_REVISION
            )
        except Exception as error:
            # Provider exception classes are outside the stdlib. Normalize only
            # this external boundary, without retaining response/credential text.
            raise ValueError("public source download failed: " + type(error).__name__) from error
        with cached.open("rb") as stream:
            raw = stream.read(obj["size_bytes"] + 1)
        if len(raw) != obj["size_bytes"] or digest(raw) != obj["sha256"]:
            raise ValueError("immutable input readback failed")
        target = checked_path(work, obj["local_path"])
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
        inventory.append(
            {key: obj[key] for key in ("stream", "path_in_repo", "size_bytes", "sha256")}
        )
    return inventory


def consumer_commands(
    root: Path, work: Path, output: Path, freeze: dict[str, Any]
) -> list[list[str]]:
    """Return only the three fixed entry points; remote input cannot select code."""
    return [
        [
            sys.executable,
            str(root / CONSUMERS["v01"]),
            "--cache",
            str(work),
            "--out",
            str(output / "v01" / "results.json"),
            "--frozen-protocol-sha256",
            freeze["protocols"]["v01"],
        ],
        [
            sys.executable,
            str(root / CONSUMERS["bothrops"]),
            "--source-root",
            str(work / "bothrops"),
            "--out",
            str(output / "bothrops" / "results.json"),
            "--frozen-protocol-sha256",
            freeze["protocols"]["bothrops"],
        ],
        [
            sys.executable,
            str(root / CONSUMERS["t06"]),
            "--source-root",
            str(work / "t06"),
            "--public-output",
            str(output / "t06"),
            "--frozen-protocol-sha256",
            freeze["protocols"]["t06"],
        ],
    ]


def output_inventory(output: Path, complete: bool) -> list[dict[str, Any]]:
    paths = list(output.rglob("*"))
    if any(path.is_symlink() for path in paths):
        raise ValueError("linked aggregate output")
    files = {path.relative_to(output).as_posix(): path for path in paths if path.is_file()}
    if not set(files).issubset(PUBLIC_OUTPUTS) or (complete and set(files) != PUBLIC_OUTPUTS):
        raise ValueError("aggregate output allowlist differs")
    return [
        {"path": name, "size_bytes": path.stat().st_size, "sha256": digest(path.read_bytes())}
        for name, path in sorted(files.items())
    ]


def run(
    root: Path, work: Path, output: Path, qualification_receipt: Path | None = None
) -> dict[str, Any]:
    started = time.monotonic()
    freeze = (
        requalification.preflight(root, "first-results", read_freeze, qualification_receipt)
        if qualification_receipt is not None
        else read_freeze(root)
    )
    validated = output.with_name(output.name + "-validated")
    if (
        work.exists()
        or output.exists()
        or work.is_relative_to(output)
        or output.is_relative_to(work)
        or validated.exists()
        or work.is_relative_to(validated)
        or validated.is_relative_to(work)
    ):
        raise ValueError("fresh separate work and aggregate directories required")
    if any(p.resolve().is_relative_to(root.resolve()) for p in (work, output)):
        raise ValueError("execution files must be outside the source checkout")
    work.mkdir(parents=True, mode=0o700)
    output.mkdir(parents=True, mode=0o700)
    (output / "v01").mkdir(mode=0o700)
    (output / "bothrops").mkdir(mode=0o700)
    validated.mkdir(parents=True, mode=0o700)
    receipt: dict[str, Any] = {
        "schema_version": 1,
        "status": "running",
        "observed_at": datetime.now(UTC).isoformat(),
        "source_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True, timeout=30
        ).strip(),
        "n1_revision": freeze["n1_revision"],
        "freeze_sha256": digest((root / ANALYSIS / "freeze.json").read_bytes()),
        "execution_qualification": requalification.identity(root, "first-results"),
        "hub_revision": HUB_REVISION,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "source_scripts_executed": False,
        "participant_labelled_outputs": False,
        "publication_status": "awaiting_independent_results_review",
        "commands": [],
        "inputs": [],
        "failures": [],
    }
    try:
        for stream_name, command in zip(
            SOURCES, consumer_commands(root, work, output, freeze), strict=True
        ):
            command_started = time.monotonic()
            try:
                receipt["inputs"].extend(receive(root, work, stream_name))
                completed = subprocess.run(command, cwd=root, check=False, timeout=600)
                receipt["commands"].append(
                    {
                        "stream": stream_name,
                        "command": command,
                        "exit_code": completed.returncode,
                        "elapsed_seconds": round(time.monotonic() - command_started, 3),
                    }
                )
                if completed.returncode:
                    raise ValueError("fixed consumer failed")
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                receipt["failures"].append(
                    {"stream": stream_name, "error": type(error).__name__ + ": " + str(error)}
                )
        if receipt["failures"]:
            raise ValueError("one or more independent consumers failed; all streams attempted")
        receipt["outputs"] = output_inventory(output, True)
        receipt["historical_replay"] = requalification.compare_outputs(
            root, "first-results", output
        )
        receipt["status"] = "executed_pending_N2"
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        receipt["status"] = "failed"
        receipt["error"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        receipt["elapsed_seconds"] = round(time.monotonic() - started, 3)
        receipt["maximum_child_peak_rss_bytes_linux"] = (
            int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024)
            if sys.platform.startswith("linux")
            else None
        )
        if "outputs" not in receipt:
            try:
                receipt["outputs"] = output_inventory(output, False)
            except ValueError:
                receipt["outputs"] = []
                receipt["output_inventory_error"] = (
                    "unexpected or linked output; no inventory admitted"
                )
        for entry in receipt["outputs"]:
            source = checked_path(output, entry["path"])
            if digest(source.read_bytes()) != entry["sha256"]:
                raise ValueError("aggregate changed during retention")
            target = checked_path(validated, entry["path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        raw_receipt = json.dumps(receipt, indent=2) + "\n"
        with (validated / "execution.json").open("x") as handle:
            handle.write(raw_receipt)
        # Convenience copy is never the artifact upload boundary.
        with (output / "execution.json").open("x") as handle:
            handle.write(raw_receipt)
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--gate-source")
    parser.add_argument("--gate-receipt", type=Path)
    parser.add_argument("--qualification-receipt", type=Path)
    args = parser.parse_args()
    if args.gate_source:
        if (
            args.gate_receipt is None
            or args.work is not None
            or args.output is not None
            or args.qualification_receipt is not None
        ):
            parser.error("gate-source requires only gate-receipt")
        gate_receipt: dict[str, Any] = {"status": "failed", "source_revision": args.gate_source}
        try:
            gate_receipt = wait_for_strict(args.gate_source)
        finally:
            args.gate_receipt.write_text(json.dumps(gate_receipt, indent=2) + "\n")
        return
    if args.work is None or args.output is None or args.gate_receipt is not None:
        parser.error("work and output required for fixed consumers")
    receipt = run(ROOT, args.work.absolute(), args.output.absolute(), args.qualification_receipt)
    print(json.dumps({"status": receipt["status"], "outputs": len(receipt["outputs"])}))


if __name__ == "__main__":
    main()
