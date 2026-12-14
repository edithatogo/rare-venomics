"""Run only the source-bound, independently reviewed GSE92866 paired benchmark."""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import re
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import publisher
import publisher_strict_gate as strict_gate
import venomics_requalification as requalification
from venomics_first_results import checked_path, digest

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = "research/analyses/venomics-vit-pilot-2026-12-11"
PROTOCOL = ANALYSIS + "/t06/n1.json"
CONSUMER = "scripts/venomics_vit_results.py"
WORKFLOW = ".github/workflows/venomics-vit-results.yml"
SOURCE_MANIFEST = "research/releases/2026-12-11-t06-response-originals/manifest.json"
HUB_REVISION = "5d6bc611a16e39b061c670f60611a05a3b187afe"
NAMES = {
    "GSE92866_series_matrix.txt.gz",
    "GSE92866_gsm_2026-12-11.txt",
    "GSE92866_series_2026-12-11.txt",
}
OUTPUTS = {"feature-response.csv", "excluded-features.csv", "receipt.json"}
FEATURE_FIELDS = [
    "feature_key",
    "contrast",
    "mean",
    "median",
    "minimum",
    "maximum",
    "range",
    "positive_people",
    "zero_people",
    "negative_people",
    "loo_mean_minimum",
    "loo_mean_maximum",
    "loo_max_absolute_shift",
    "loo_sign_stable",
    "loo_sign_reversal",
]
REQUIRED_CODE = {
    CONSUMER,
    WORKFLOW,
    "scripts/venomics_vit_run.py",
    "scripts/venomics_first_results.py",
    "scripts/publisher_strict_gate.py",
    "scripts/post_qc_design.py",
    "research/qualification/venomics-designs-2026-12-11/t06/qualify_designs.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
}


def wait_for_strict(revision: str) -> dict[str, Any]:
    """Reuse the existing gate primitives, bound to this fixed read-only job."""
    expected = {
        "GITHUB_REPOSITORY": strict_gate.REPOSITORY,
        "GITHUB_REPOSITORY_ID": str(strict_gate.REPOSITORY_ID),
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": revision,
        "GITHUB_WORKFLOW_REF": f"{strict_gate.REPOSITORY}/{WORKFLOW}@refs/heads/main",
    }
    if (
        re.fullmatch(r"[0-9a-f]{40}", revision) is None
        or any(os.environ.get(k) != v for k, v in expected.items())
        or os.environ.get("GITHUB_EVENT_NAME") not in {"push", "workflow_dispatch"}
    ):
        raise strict_gate.GateError("fixed VIT consumer context differs")
    started = time.monotonic()
    deadline = started + strict_gate.WAIT_SECONDS
    while True:
        strict_gate.require_current_source(revision, deadline)
        response = strict_gate.read_command(
            [
                "gh",
                "api",
                f"repos/{strict_gate.REPOSITORY}/actions/workflows/ci.yml/runs"
                f"?head_sha={revision}&event=push&per_page=20",
            ],
            deadline,
        )
        run = strict_gate.successful_run(json.loads(response), revision)
        if run is not None:
            strict_gate.require_current_source(revision, deadline)
            return {
                "schema_version": 1,
                "status": "passed",
                "source_revision": revision,
                "strict_run_id": run["id"],
                "strict_run_attempt": run["run_attempt"],
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "scientific_admission": False,
            }
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise strict_gate.GateError("Strict CI wait timed out")
        time.sleep(min(strict_gate.POLL_SECONDS, remaining))


def read_freeze(root: Path) -> dict[str, Any]:
    value: dict[str, Any] = json.loads(checked_path(root, ANALYSIS + "/freeze.json").read_bytes())
    if value.get("schema_version") != 1 or value.get("status") != "frozen_reviewed":
        raise ValueError("VIT analysis is not frozen and reviewed")
    revision = value.get("n1_revision", "")
    if not isinstance(revision, str) or re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("missing immutable N1 revision")
    raw = checked_path(root, PROTOCOL).read_bytes()
    historic = subprocess.check_output(
        ["git", "show", f"{revision}:{PROTOCOL}"], cwd=root, timeout=30
    )
    if digest(raw) != value["protocol_sha256"] or historic != raw:
        raise ValueError("frozen VIT protocol changed")
    if not REQUIRED_CODE.issubset(value["code_and_evidence"]):
        raise ValueError("missing fixed consumer binding")
    reviews = value["independent_reviews"]
    if not reviews or any(name not in value["code_and_evidence"] for name in reviews):
        raise ValueError("missing bound independent review")
    for name in reviews:
        if (
            json.loads(checked_path(root, name).read_bytes()).get("decision")
            != "accepted_before_execution"
        ):
            raise ValueError("independent VIT review has not admitted execution")
    if digest(checked_path(root, SOURCE_MANIFEST).read_bytes()) != value["manifest_sha256"]:
        raise ValueError("source manifest changed")
    if value["hub_revision"] != HUB_REVISION:
        raise ValueError("unreviewed VIT input revision")
    requalification.validate_bindings(root, "vit", value)
    return value


def selected_sources(root: Path) -> list[dict[str, Any]]:
    manifest = json.loads(checked_path(root, SOURCE_MANIFEST).read_bytes())
    selected = [
        obj
        for obj in manifest["objects"]
        if obj["kind"] == "external_source"
        and obj["path_in_repo"].startswith("bronze/geo/GSE92866/")
    ]
    if len(selected) != 3 or {Path(obj["path_in_repo"]).name for obj in selected} != NAMES:
        raise ValueError("unexpected fixed VIT source family")
    return selected


def receive(root: Path, work: Path) -> list[dict[str, Any]]:
    inventory: list[dict[str, Any]] = []
    for obj in selected_sources(root):
        cached = publisher.public_download(
            "edithatogo/rare-omics-atlas", obj["path_in_repo"], HUB_REVISION
        )
        with cached.open("rb") as handle:
            raw = handle.read(obj["size_bytes"] + 1)
        if len(raw) != obj["size_bytes"] or digest(raw) != obj["sha256"]:
            raise ValueError("immutable VIT source readback differs")
        target = checked_path(work, "GSE92866/" + Path(obj["path_in_repo"]).name)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as handle:
            handle.write(raw)
        inventory.append({k: obj[k] for k in ("path_in_repo", "size_bytes", "sha256")})
    return inventory


def validate_outputs(output: Path, protocol_sha256: str) -> list[dict[str, Any]]:
    if {p.name for p in output.iterdir()} != OUTPUTS or any(
        p.is_symlink() or not p.is_file() for p in output.iterdir()
    ):
        raise ValueError("unregistered VIT output")
    receipt = json.loads((output / "receipt.json").read_bytes())
    if (
        receipt["protocol_sha256"] != protocol_sha256
        or receipt["inventory"]["complete_pairs"] != 11
        or receipt["results"]["eligible_features"] != 18487
        or receipt["results"]["excluded_features"] != 0
        or receipt["private_object"] is not None
        or any(
            receipt[k]
            for k in (
                "population_inference",
                "clinical_efficacy_estimate",
                "natural_envenomation_estimate",
                "causal_claim",
            )
        )
    ):
        raise ValueError("VIT output exceeds admitted scope")
    if len(receipt["public_objects"]) != 2 or {
        obj["file"] for obj in receipt["public_objects"]
    } != OUTPUTS - {"receipt.json"}:
        raise ValueError("VIT consumer inventory differs")
    for obj in receipt["public_objects"]:
        raw = checked_path(output, obj["file"]).read_bytes()
        if len(raw) != obj["bytes"] or digest(raw) != obj["sha256"]:
            raise ValueError("consumer output identity differs")
    for name, count in (("feature-response.csv", 18487), ("excluded-features.csv", 0)):
        with (output / name).open(newline="", encoding="utf-8") as handle:
            rows = csv.reader(handle)
            header = next(rows)
            expected = FEATURE_FIELDS if count else ["feature_key", "reason"]
            keys: list[str] = []
            if header != expected:
                raise ValueError("VIT output schema exceeds admitted aggregate fields")
            for row in rows:
                if (
                    len(row) != len(header)
                    or re.fullmatch(r"[0-9]+_at", row[0]) is None
                    or row[1] != "after12months_minus_prior"
                ):
                    raise ValueError("invalid aggregate VIT feature row")
                keys.append(row[0])
            if len(keys) != count or len(set(keys)) != count:
                raise ValueError("VIT output family or disclosure differs")
    return [
        {
            "path": name,
            "size_bytes": (output / name).stat().st_size,
            "sha256": digest((output / name).read_bytes()),
        }
        for name in sorted(OUTPUTS)
    ]


def run(
    root: Path, work: Path, output: Path, qualification_receipt: Path | None = None
) -> dict[str, Any]:
    freeze = (
        requalification.preflight(root, "vit", read_freeze, qualification_receipt)
        if qualification_receipt is not None
        else read_freeze(root)
    )
    for folder in (work, output, output.with_name(output.name + "-validated")):
        if (
            folder.resolve().is_relative_to(root.resolve())
            or folder.exists()
            or folder.is_symlink()
        ):
            raise ValueError("work and output require new external directories")
    if work.resolve().is_relative_to(output.resolve()) or output.resolve().is_relative_to(
        work.resolve()
    ):
        raise ValueError("work and output overlap")
    work.mkdir(parents=True, mode=0o700)
    validated = output.with_name(output.name + "-validated")
    validated.mkdir(parents=True, mode=0o700)
    started = time.monotonic()
    receipt: dict[str, Any] = {
        "schema_version": 1,
        "status": "failed",
        "source_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip(),
        "n1_revision": freeze["n1_revision"],
        "protocol_sha256": freeze["protocol_sha256"],
        "execution_qualification": requalification.identity(root, "vit"),
        "hub_revision": HUB_REVISION,
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "python": sys.version,
        "platform": platform.platform(),
        "command": [
            sys.executable,
            CONSUMER,
            "--source-root",
            "<private-inputs>",
            "--protocol",
            PROTOCOL,
            "--frozen-protocol-sha256",
            freeze["protocol_sha256"],
            "--public-output",
            "<aggregate-output>",
        ],
    }
    try:
        receipt["inputs"] = receive(root, work)
        command = [
            sys.executable,
            str(root / CONSUMER),
            "--source-root",
            str(work),
            "--protocol",
            str(root / PROTOCOL),
            "--frozen-protocol-sha256",
            freeze["protocol_sha256"],
            "--public-output",
            str(output),
        ]
        with (work / "consumer.log").open("xb") as log:
            completed = subprocess.run(
                command, cwd=root, stdout=log, stderr=subprocess.STDOUT, timeout=600, check=False
            )
        receipt["exit_code"] = completed.returncode
        if completed.returncode:
            raise ValueError("fixed VIT consumer failed")
        receipt["outputs"] = validate_outputs(output, freeze["protocol_sha256"])
        receipt["historical_replay"] = requalification.compare_outputs(root, "vit", output)
        for name in OUTPUTS:
            shutil.copyfile(output / name, validated / name)
        receipt["status"] = "passed"
    except Exception as error:
        # Source/provider exceptions can contain URLs or data. Preserve type only.
        receipt["error_type"] = type(error).__name__
        raise
    finally:
        receipt["elapsed_seconds"] = round(time.monotonic() - started, 6)
        receipt["max_child_peak_rss_bytes"] = resource.getrusage(
            resource.RUSAGE_CHILDREN
        ).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
        receipt["rss_interpretation"] = (
            "Maximum child peak RSS, not summed memory; platform-qualified units."
        )
        (validated / "execution.json").write_text(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n"
        )
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gate-source")
    parser.add_argument("--gate-receipt", type=Path)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--qualification-receipt", type=Path)
    args = parser.parse_args()
    try:
        if (
            args.gate_source
            and args.gate_receipt
            and not args.work
            and not args.output
            and not args.qualification_receipt
        ):
            receipt: dict[str, Any] = {
                "schema_version": 1,
                "status": "failed",
                "source_revision": args.gate_source
                if re.fullmatch(r"[0-9a-f]{40}", args.gate_source)
                else None,
                "scientific_admission": False,
            }
            try:
                receipt.update(wait_for_strict(args.gate_source))
            except Exception as error:
                receipt["error_type"] = type(error).__name__
                raise
            finally:
                args.gate_receipt.write_text(json.dumps(receipt, indent=2) + "\n")
        elif args.work and args.output and not args.gate_source and not args.gate_receipt:
            run(ROOT, args.work, args.output, args.qualification_receipt)
        else:
            raise ValueError("choose the fixed gate or execution mode")
    except Exception as error:
        print("VIT execution failed: " + type(error).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
