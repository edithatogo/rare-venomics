"""Preserve fixed synthetic performance evidence through the existing trusted publisher."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import pipeline
import publisher as pub

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import publish_limma_replay_evidence as replay  # noqa: E402
import publisher_strict_gate as gate  # noqa: E402

from scripts.tests import performance_harness_canary as canary  # noqa: E402

if TYPE_CHECKING:
    from huggingface_hub import HfApi

PLAN = "research/experiments/performance-evidence.json"
PIN = "conductor/performance-harness.json"
MAX_ARCHIVE = 8 * 1024 * 1024
MAX_MEMBER = 2 * 1024 * 1024
MAX_UNPACKED = 16 * 1024 * 1024
RV_FILES = {
    "artifact-hashes.json",
    "attempt.json",
    "environment.json",
    "evaluation.json",
    "oracle-binding.json",
    "parameters.json",
    "plan.json",
    "producer-pin.json",
    "protocol.json",
    "raw-receipt.json",
    "receipt.json",
    "research-definition.json",
    "research-run.json",
    "source-closure.json",
}
LM_COMMON = {
    "block.json",
    "producer-pin.json",
    "protocol.json",
    "source.json",
    "oracle.json",
    "environment.json",
    "workflow.yml",
    "qualification.log",
    "oracle-complete.csv",
    "oracle-missing.csv",
    "controls.json",
}
CASES = ("complete", "missing")
MODES = ("normal", "slowdown", "wrong-output", "skipped-work")
CODE = [
    PLAN,
    PIN,
    "tools/hf-release/performance_evidence.py",
    ".github/workflows/publish-hf.yml",
    "scripts/tests/performance_harness_canary.py",
    "scripts/publish_limma_replay_evidence.py",
    "scripts/publisher_strict_gate.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pipeline.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
]
Record = dict[str, Any]
require = replay.require


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def document(raw: bytes) -> Record:
    require(len(raw) <= MAX_MEMBER, "JSON exceeds evidence bound")
    result = pipeline.load_json(raw)
    canonical(result)
    return result


def allowed_members(source: Record) -> set[str]:
    kind = source["format"]
    if kind == "rv_canary_v1":
        return RV_FILES | (
            {"research-verification.json"}
            if source["worker_schema_verification"] == "executed"
            else set()
        )
    if kind == "lm_block_v1":
        prefix = f"block-{source['block']}/"
        return (
            {prefix + name for name in LM_COMMON}
            | {
                f"{prefix}{case}-{mode}/{name}"
                for case in CASES
                for mode in MODES
                for name in (
                    "parameters.json",
                    "plan.json",
                    "raw.json",
                    "evaluation.json",
                    "research-run.json",
                    "verification.json",
                )
            }
            | ({prefix + "failure.json"} if source["record_state"] == "failed_partial" else set())
        )
    return {"provider-jobs.raw.json", "provider-jobs.json", "cohort.json"} | (
        {"failure.json"} if source["record_state"] == "failed_partial" else set()
    )


def read_plan(raw: bytes) -> Record:
    plan = document(raw)
    require(
        set(plan)
        == {
            "schema_version",
            "repo_id",
            "purpose",
            "scientific_admission",
            "performance_acceptance",
            "artifacts",
        }
        and type(plan["schema_version"]) is int
        and plan["schema_version"] == 1
        and plan["repo_id"] == pub.HUB_REPOSITORY
        and plan["purpose"] == "synthetic_performance_evidence_preservation"
        and plan["scientific_admission"] is False
        and plan["performance_acceptance"] is False,
        "performance preservation boundary differs",
    )
    sources = pipeline.records(plan["artifacts"])
    require(0 < len(sources) <= 8, "invalid evidence artifact count")
    seen: set[tuple[str, int]] = set()
    fields = {
        "repository",
        "repository_id",
        "workflow_path",
        "workflow_id",
        "source_revision",
        "run_id",
        "run_attempt",
        "conclusion",
        "artifact_id",
        "artifact_name",
        "size_bytes",
        "sha256",
        "format",
        "block",
        "record_state",
        "worker_schema_verification",
        "zip_members",
    }
    for source in sources:
        require(set(source) == fields, "unknown or missing artifact field")
        for key in (
            "repository_id",
            "workflow_id",
            "run_id",
            "run_attempt",
            "artifact_id",
            "size_bytes",
        ):
            require(type(source[key]) is int and source[key] > 0, "invalid artifact integer")
        require(source["size_bytes"] <= MAX_ARCHIVE, "artifact exceeds preservation bound")
        for key, size in (("source_revision", 40), ("sha256", 64)):
            pipeline.hex_value(source[key], size)
            require(bool(source[key].strip("0")), "zero artifact identity")
        require(
            source["record_state"] in ("complete", "failed_partial")
            and source["worker_schema_verification"] in ("not_executed", "executed", "unavailable")
            and source["conclusion"] in ("success", "failure", "cancelled", "timed_out"),
            "invalid original disposition",
        )
        require(
            source["worker_schema_verification"] != "unavailable"
            or source["record_state"] == "failed_partial",
            "complete evidence cannot lack an original disposition",
        )
        if source["format"] == "rv_canary_v1":
            require(
                source["repository"] == gate.REPOSITORY
                and source["repository_id"] == gate.REPOSITORY_ID
                and source["workflow_path"] == ".github/workflows/native-methylaid-qc.yml"
                and source["workflow_id"] == 441936482
                and source["block"] is None
                and source["artifact_name"] == "performance-canary-" + source["source_revision"],
                "RV artifact producer differs",
            )
        else:
            require(
                source["repository"] == "edithatogo/limma-rust"
                and source["repository_id"] == 1467383364
                and source["workflow_path"] == ".github/workflows/performance-qualification.yml"
                and source["format"] in ("lm_block_v1", "lm_cohort_v1"),
                "LM artifact producer differs",
            )
            suffix = f"{source['run_id']}-{source['run_attempt']}"
            if source["format"] == "lm_block_v1":
                require(type(source["block"]) is int and 0 <= source["block"] < 6, "invalid block")
                expected = f"limma-performance-block-{source['block']}-{suffix}"
            else:
                require(source["block"] is None, "cohort has a block identity")
                expected = f"limma-performance-cohort-{suffix}"
            require(source["artifact_name"] == expected, "LM artifact name differs")
        identity = (source["repository"], source["artifact_id"])
        require(identity not in seen, "duplicate artifact identity")
        seen.add(identity)
        raw_members = source["zip_members"]
        require(
            type(raw_members) is dict and 0 < len(raw_members) <= 128, "invalid member inventory"
        )
        permitted = allowed_members(source)
        require(set(raw_members) <= permitted, "unreviewed archive filename")
        members = cast(dict[str, Any], raw_members)
        if source["record_state"] == "complete":
            require(set(members) == permitted, "incomplete original evidence bundle")
        else:
            require(
                "receipt.json" in members
                or "failure.json" in members
                or any(name.endswith("/failure.json") for name in members),
                "failed original lacks an outcome",
            )
        for name, size in members.items():
            pub.relative_path(name)
            require(type(size) is int and 0 < size <= MAX_MEMBER, "invalid member size")
        require(sum(members.values()) <= MAX_UNPACKED, "unpacked evidence exceeds bound")
    return plan


def require_source(root: Path, revision: str, upload: bool) -> None:
    pipeline.hex_value(revision, 40)
    require(
        root.resolve() == ROOT.resolve()
        and Path(__file__).resolve()
        == pub.local_path(root, "tools/hf-release/performance_evidence.py"),
        "performance publisher is outside the source checkout",
    )
    for module, path in (
        (pub, "tools/hf-release/publisher.py"),
        (pipeline, "tools/hf-release/pipeline.py"),
        (canary, "scripts/tests/performance_harness_canary.py"),
        (replay, "scripts/publish_limma_replay_evidence.py"),
        (gate, "scripts/publisher_strict_gate.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == pub.local_path(root, path),
            "imported publisher code is outside the reviewed checkout",
        )
    actual = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    require(actual == revision, "publisher checkout revision differs")
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *CODE],
        check=True,
        capture_output=True,
        timeout=30,
    )
    subprocess.run(
        ["git", "-C", str(root), "diff", "--quiet", "HEAD", "--"],
        check=True,
        capture_output=True,
        timeout=30,
    )
    if upload:
        gate.require_context(revision)
        gate.require_current_source(revision, time.monotonic() + 30)


def validate_run(value: Record, source: Record) -> None:
    expected = {
        "id": source["run_id"],
        "run_attempt": source["run_attempt"],
        "workflow_id": source["workflow_id"],
        "path": source["workflow_path"],
        "head_sha": source["source_revision"],
        "head_branch": "main",
        "event": "push",
        "status": "completed",
        "conclusion": source["conclusion"],
    }
    require(
        all(
            type(value.get(key)) is type(wanted) and value[key] == wanted
            for key, wanted in expected.items()
        ),
        "producer run identity differs",
    )
    for key in ("repository", "head_repository"):
        repository = value.get(key)
        require(
            type(repository) is dict
            and repository.get("id") == source["repository_id"]
            and repository.get("full_name") == source["repository"],
            "producer repository differs",
        )


def inherited_verifier(root: Path, directory: Path) -> Record:
    pin = canary.validate_pin(document(pub.local_path(root, PIN).read_bytes()))
    expected = {
        "scripts/performance_measurement.py",
        "scripts/bounded_process.py",
        "scripts/paired_performance_budget.py",
        "scripts/research_evidence.py",
        "schemas/research-evidence-run.schema.json",
        "tooling/estate-evidence-requirements.txt",
    }
    require(
        {item["path"] for item in pin["files"]} == expected, "incomplete received verifier closure"
    )
    for item in pin["files"]:
        path = pub.local_path(directory, item["path"])
        canary.verified_bytes(canary.read_bytes(path), item)
    return pin


def archived_source(source: Record) -> replay.Artifact:
    return cast(
        replay.Artifact,
        {
            "artifact_id": source["artifact_id"],
            "artifact_name": source["artifact_name"],
            "repository": source["repository"],
            "repository_id": source["repository_id"],
            "run_id": source["run_id"],
            "head_revision": source["source_revision"],
            "checkout_revision": source["source_revision"],
            "source_path": "artifacts/evidence.zip",
            "size_bytes": source["size_bytes"],
            "sha256": source["sha256"],
            "zip_members": source["zip_members"],
        },
    )


def record_paths(source: Record) -> list[tuple[str, str, str, str]]:
    if source["format"] == "rv_canary_v1":
        return [("research-run.json", "", "plan.json", "raw-receipt.json")]
    if source["format"] == "lm_block_v1":
        prefix = f"block-{source['block']}"
        return [
            (
                f"{prefix}/{case}-{mode}/research-run.json",
                prefix,
                f"{prefix}/{case}-{mode}/plan.json",
                f"{prefix}/{case}-{mode}/raw.json",
            )
            for case in CASES
            for mode in MODES
        ]
    return []


def validate_contents(bundle: Path, source: Record) -> list[tuple[str, str, str, str]]:
    records = [row for row in record_paths(source) if row[0] in source["zip_members"]]
    if source["record_state"] == "complete":
        require(len(records) == len(record_paths(source)), "missing research envelope")
    checked_records: list[tuple[str, str, str, str]] = []
    for record_name, prefix, plan_name, raw_name in records:
        complete_measurement = (
            plan_name in source["zip_members"] and raw_name in source["zip_members"]
        )
        require(
            complete_measurement or source["record_state"] == "failed_partial",
            "partial measurement record",
        )
        checked_records.append(
            (record_name, prefix, plan_name, raw_name)
            if complete_measurement
            else (record_name, prefix, "", "")
        )
        record = document((bundle / record_name).read_bytes())
        expected_id = (
            f"github-{source['run_id']}-{source['run_attempt']}"
            if source["format"] == "rv_canary_v1"
            else f"gha-{source['run_id']}-{source['run_attempt']}-block-{source['block']}"
        )
        require(
            record["definition"]["repository"] == source["repository"]
            and record["definition"]["source_revision"] == source["source_revision"]
            and record["attempt"]["id"] == expected_id
            and record["attempt"]["scientific_status"] == "not_assessed"
            and record["attempt"]["publication_status"] == "not_published",
            "measurement source or admission differs",
        )
        if complete_measurement:
            plan = document((bundle / plan_name).read_bytes())
            require(
                plan["run_id"] == record["run_id"]
                and plan["attempt_id"] == expected_id
                and all(
                    arm["source_revision"] == source["source_revision"]
                    for arm in plan["arms"].values()
                ),
                "measurement plan differs",
            )
        if source["worker_schema_verification"] == "executed":
            worker_name = (
                "research-verification.json"
                if source["format"] == "rv_canary_v1"
                else record_name.replace("research-run.json", "verification.json")
            )
            worker = document((bundle / worker_name).read_bytes())
            require(
                worker["attempt_id"] == expected_id
                and worker["run_id"] == record["run_id"]
                and worker["envelope_sha256"] == pipeline.digest(canonical(record))
                and worker["envelope_valid"] is True,
                "stale worker verifier report",
            )
    if source["format"] == "rv_canary_v1":
        receipt = document((bundle / "receipt.json").read_bytes())
        require(
            all(
                receipt.get(key) is False
                for key in ("scientific_admission", "speedup_claim", "acceptance_authorized")
            ),
            "original canary makes an admission claim",
        )
        if (
            source["worker_schema_verification"] == "not_executed"
            and source["record_state"] == "complete"
        ):
            require(
                receipt.get("research_envelope_validation") == "central_verifier_not_executed",
                "historical verifier disposition differs",
            )
        if "oracle-binding.json" in source["zip_members"]:
            oracle = document((bundle / "oracle-binding.json").read_bytes())
            require(
                oracle["scope"] == "invented_HM450_native_intermediate_summary_only",
                "non-synthetic oracle scope",
            )
        inventory = document((bundle / "artifact-hashes.json").read_bytes())
        expected = set(source["zip_members"]) - {
            "artifact-hashes.json",
            "research-verification.json",
        }
        require(set(inventory) == expected, "partial original artifact inventory")
        for name, item in inventory.items():
            raw = (bundle / name).read_bytes()
            require(
                item == {"sha256": pipeline.digest(raw), "size_bytes": len(raw)},
                "original artifact hash differs",
            )
    elif source["format"] == "lm_block_v1":
        folder = bundle / f"block-{source['block']}"
        if (folder / "block.json").is_file():
            identity = document((folder / "block.json").read_bytes())
            require(
                all(
                    identity.get(key) == value
                    for key, value in {
                        "repository": source["repository"],
                        "source_revision": source["source_revision"],
                        "run_id": str(source["run_id"]),
                        "run_attempt": str(source["run_attempt"]),
                        "block": source["block"],
                    }.items()
                ),
                "LM block identity differs",
            )
            if (folder / "oracle.json").is_file():
                oracle = document((folder / "oracle.json").read_bytes())
                require(
                    oracle["fresh_R_execution"] is False and bool(oracle["files"]),
                    "LM reference provenance differs",
                )
    elif "cohort.json" in source["zip_members"]:
        cohort = document((bundle / "cohort.json").read_bytes())
        require(
            all(
                cohort.get(key) is False
                for key in ("speedup_claim", "scientific_admission", "acceptance_authorized")
            ),
            "cohort makes an admission claim",
        )
        require(
            cohort["identity"]
            == {
                "repository": source["repository"],
                "source_revision": source["source_revision"],
                "run_id": str(source["run_id"]),
                "run_attempt": str(source["run_attempt"]),
            },
            "LM cohort identity differs",
        )
    return checked_records


VERIFY = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import research_evidence as research
import performance_measurement as performance
root = Path(sys.argv[2])
results = []
for record_name, prefix, plan_name, raw_name in json.loads(sys.argv[3]):
    record = research.load_json(root / record_name)
    measurement = None
    if plan_name:
        plan = research.load_json(root / plan_name)
        raw = research.load_json(root / raw_name)
        measurement = performance.summarize_block(plan, raw)
    results.append({
        "record": record_name,
        "envelope": research.verify_artifacts(record, root / prefix),
        "measurement": measurement,
    })
print(json.dumps({"records": results}, sort_keys=True))
"""


def verify_bundle(
    bundle: Path, source: Record, verifier: Path, python: Path, pin: Record
) -> Record:
    records = validate_contents(bundle, source)
    result = subprocess.run(
        [
            str(python),
            "-I",
            "-c",
            VERIFY,
            str(verifier / "scripts"),
            str(bundle),
            json.dumps(records),
        ],
        check=True,
        capture_output=True,
        timeout=60,
        env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "PYTHONNOUSERSITE": "1"},
    )
    report = document(result.stdout)
    require(
        set(report) == {"records"} and len(report["records"]) == len(records),
        "incomplete verifier response",
    )
    for row, expected in zip(report["records"], records, strict=True):
        record = document((bundle / expected[0]).read_bytes())
        envelope = row["envelope"]
        require(
            row["record"] == expected[0]
            and envelope["envelope_valid"] is True
            and envelope["attempt_id"] == record["attempt"]["id"]
            and envelope["run_id"] == record["run_id"]
            and envelope["envelope_sha256"] == pipeline.digest(canonical(record))
            and envelope["scientific_status_verified"] is False,
            "stale or partial verifier response",
        )
    return {
        "schema_version": 1,
        "stage": "preservation_verification",
        "source_artifact": source,
        "verifier_repository": pin["repository"],
        "verifier_revision": pin["revision"],
        "original_worker_schema_verification": source["worker_schema_verification"],
        "original_bytes_modified": False,
        "checks": report["records"],
        "scientific_admission": False,
        "performance_acceptance": False,
        "measurement_complete": source["record_state"] == "complete",
    }


def preserve(
    root: Path,
    work: Path,
    revision: str,
    verifier: Path,
    python: Path,
    upload: bool,
    receipt: Record,
    api: HfApi | None = None,
) -> None:
    from huggingface_hub import HfApi

    require_source(root, revision, upload)
    raw_plan = pub.local_path(root, PLAN).read_bytes()
    plan = read_plan(raw_plan)
    pin = inherited_verifier(root, verifier)
    require(not work.exists() and not work.is_symlink(), "existing evidence work needs inspection")
    work.mkdir(parents=True, mode=0o700, exist_ok=False)
    api = api if api is not None else HfApi(token=False)
    info = api.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(info.private is False, "existing evidence target must be public")
    parent = pipeline.hex_value(info.sha, 40)
    payloads: list[pub.Payload] = []
    for source in plan["artifacts"]:
        prefix = (
            f"evidence/performance/{source['repository'].replace('/', '--')}/"
            f"{source['source_revision']}/{source['run_id']}-{source['run_attempt']}/"
            f"{source['artifact_id']}"
        )
        selected = work / str(source["artifact_id"])
        selected.mkdir()
        archive = selected / "artifact.zip"
        artifact = pub.Payload(
            prefix + "/artifact.zip", archive, source["size_bytes"], source["sha256"], None
        )
        provenance = pub.bytes_payload(
            prefix + "/provider.json",
            canonical(
                {
                    "schema_version": 1,
                    "source": source,
                    "artifact_provider_verified": True,
                    "run_provider_verified": True,
                }
            )
            + b"\n",
        )
        occupied = api.get_paths_info(
            pub.HUB_REPOSITORY,
            [artifact.path_in_repo, provenance.path_in_repo],
            repo_type="dataset",
            revision=parent,
        )
        if occupied:
            pub.verify_remote(api, pub.HUB_REPOSITORY, parent, [artifact, provenance])
            cached = pub.public_download(pub.HUB_REPOSITORY, artifact.path_in_repo, parent)
            with cached.open("rb") as handle:
                content = handle.read(source["size_bytes"] + 1)
            require(len(content) == source["size_bytes"], "retained archive size differs")
            archive.write_bytes(content)
        else:
            response = subprocess.run(
                [
                    "gh",
                    "api",
                    f"repos/{source['repository']}/actions/runs/"
                    f"{source['run_id']}/attempts/{source['run_attempt']}",
                ],
                check=True,
                capture_output=True,
                timeout=30,
            )
            validate_run(document(response.stdout), source)
            replay.download_artifact(
                archived_source(source),
                archive,
                repository=source["repository"],
                repository_id=source["repository_id"],
            )
        artifact = pub.verify_file(
            archive,
            {
                "path_in_repo": artifact.path_in_repo,
                "size_bytes": source["size_bytes"],
                "sha256": source["sha256"],
                "redistribution_basis": "Public invented qualification data",
            },
        )
        replay.validate_archive(archive, archived_source(source))
        bundle = selected / "bundle"
        bundle.mkdir()
        with zipfile.ZipFile(archive) as zipped:
            for name in source["zip_members"]:
                destination = pub.local_path(bundle, name)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as handle:
                    handle.write(zipped.read(name))
        checked = verify_bundle(bundle, source, verifier, python, pin)
        checked["publisher_source_revision"] = revision
        payloads.extend(
            [
                artifact,
                provenance,
                pub.bytes_payload(
                    f"{prefix}/preservation/{revision}/verification.json",
                    canonical(checked) + b"\n",
                ),
            ]
        )
    payloads.append(
        pub.bytes_payload(
            f"evidence/performance/plans/{revision}/performance-evidence.json", raw_plan
        )
    )
    receipt.update(
        status="dry_run_verified",
        source_revision=revision,
        plan_sha256=pipeline.digest(raw_plan),
        hub_parent_commit=parent,
        verifier_revision=pin["revision"],
        original_artifacts=len(plan["artifacts"]),
        objects=[
            {
                "path_in_repo": item.path_in_repo,
                "size_bytes": item.size_bytes,
                "sha256": item.sha256,
            }
            for item in payloads
        ],
    )
    if not upload:
        return
    occupied = api.get_paths_info(
        pub.HUB_REPOSITORY,
        [item.path_in_repo for item in payloads],
        repo_type="dataset",
        revision=parent,
    )
    present = {item.path for item in occupied}
    existing = [item for item in payloads if item.path_in_repo in present]
    if existing:
        pub.verify_remote(api, pub.HUB_REPOSITORY, parent, existing)
    additions = [item for item in payloads if item.path_in_repo not in present]
    require_source(root, revision, True)
    inherited_verifier(root, verifier)
    if additions:
        pub.commit_verified_payloads(
            HfApi(),
            pub.HUB_REPOSITORY,
            "performance-evidence-" + revision,
            parent,
            additions,
            payloads,
            receipt,
        )
    else:
        receipt.update(
            status="already_published_verified",
            hub_verified_revision=parent,
            remote_objects=pub.verify_remote(api, pub.HUB_REPOSITORY, parent, payloads),
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--verifier-root", required=True, type=Path)
    parser.add_argument("--verifier-python", required=True, type=Path)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args(argv)
    receipt: Record = {
        "schema_version": 1,
        "status": "failed",
        "scientific_admission": False,
        "performance_acceptance": False,
    }
    destination = args.receipt.absolute()
    require(
        destination.resolve() == destination
        and not destination.is_symlink()
        and not destination.is_relative_to(ROOT.resolve())
        and not destination.is_relative_to(args.work.resolve()),
        "receipt must be outside the checkout and evidence work",
    )
    try:
        preserve(
            ROOT,
            args.work,
            args.source_revision,
            args.verifier_root,
            args.verifier_python,
            args.upload,
            receipt,
        )
        return 0
    except Exception as error:
        receipt.update(status="failed", failure_type=type(error).__name__)
        return 1
    finally:
        pub.write_receipt(destination, receipt)


if __name__ == "__main__":
    raise SystemExit(main())
