#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Freeze and orchestrate existing rare-disease definitions without publication.

This is a consumer of Conductor and the registered manifest pipeline, never a
second readiness registry. Private adapters cannot run in public hosted jobs.
The currently planned E4/E5 consumers stay held even after benchmark replay.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, cast

import cohort_input_inventory
import cohort_native_qc
import experiment_pipeline as pipeline

ROOT = Path(__file__).resolve().parents[1]
PLAN = "research/experiments/pipeline.json"
DISPOSITIONS = "research/experiments/source-dispositions.json"
RIGHTS = "research/registries/dataset-rights.json"
BENCHMARK = "research/qualification/kabuki-cpg-completion-2026-12-10.json"
PROTOCOL = "research/qualification/first-science-2026-12-10/protocol.md"
STUDIES = {"T02": ("E2", "E3"), "T03": ("E4",), "T04": ("E5",)}
STAGES = {"E0", *(stage for stages in STUDIES.values() for stage in stages)}
CODE = (
    "scripts/studies_orchestrator.py",
    "scripts/cohort_qc_orchestration.py",
    "scripts/cohort_input_inventory.py",
    "scripts/kabuki_benchmark_replay.py",
    "scripts/kabuki_replay_outputs.py",
    "scripts/methylation_catalogue_reconcile.py",
    "scripts/rare_disease_graph.py",
    "scripts/study_evidence_graph.py",
    "scripts/study_graph_sources.py",
    "scripts/study_design.py",
    "scripts/rare_disease_batch.py",
    "scripts/experiment_pipeline.py",
    "scripts/cohort_archive_preflight.py",
    "scripts/cohort_native_qc.py",
    "scripts/native_cohort_qc.R",
    "scripts/cohort_inference.py",
    "scripts/native_cohort_inference.R",
    "scripts/cohort_transfer.py",
    "scripts/cohort_m_receive.py",
    "scripts/post_qc_design.py",
    "scripts/native_named_consumer.R",
    "tools/hf-release/pipeline.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    ".github/workflows/rare-disease-orchestration.yml",
)
Record = dict[str, Any]


def read(path: Path) -> Record:
    return cast(Record, pipeline.load(path)[0])


def pin(root: Path, name: str) -> Record:
    path = (
        pipeline.regular(root / ".github", name.removeprefix(".github/"))
        if name.startswith(".github/")
        else pipeline.regular(root, name)
    )
    return {"path": name, "sha256": cohort_native_qc.digest(path), "bytes": path.stat().st_size}


def write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Exclusive creation preserves failed/old attempts instead of overwriting them.
    cohort_native_qc.private_json(path, cast(Record, value))


def study_roles(root: Path) -> tuple[pipeline.Config, dict[str, Record]]:
    """Resolve roles from existing definitions, not ordinal study guesses."""
    config = pipeline.read_config(root / PLAN)
    stages = {stage.id: stage for stage in config.stages}
    pipeline.require(STAGES <= stages.keys(), "canonical rare-disease stage is missing")
    pipeline.require(stages["E2"].parameters["cohort"] == "GSE97362", "benchmark cohort changed")
    candidates = pipeline.strings(stages["E3"].axes["candidate_cohort"])
    pipeline.require("GSE116300" in candidates, "accepted replication definition is missing")
    roles: dict[str, Record] = {}

    def add(accession: str, track: str, required: bool) -> None:
        role = roles.setdefault(
            accession, {"accession": accession, "required_by": [], "optional_for": []}
        )
        role["required_by" if required else "optional_for"].append(track)

    add("GSE97362", "T02", True)
    for accession in candidates:
        add(accession, "T02", accession == "GSE116300")
    add(pipeline.identifier(stages["E4"].parameters["primary_source"]), "T03", True)
    add(pipeline.identifier(stages["E4"].parameters["corroboration_candidate"]), "T03", False)
    return config, roles


def source_selection(root: Path) -> tuple[pipeline.Config, list[Record], dict[str, Record]]:
    """Resolve the reviewed release objects for the study roles."""
    config, roles = study_roles(root)
    dispositions = {row["accession"]: row for row in read(root / DISPOSITIONS)["datasets"]}
    rights = {row["accession"]: row for row in read(root / RIGHTS)["datasets"]}
    for accession, role in roles.items():
        pipeline.require(accession in dispositions and accession in rights, "uncataloged cohort")
        role.update(disposition=dispositions[accession], rights=rights[accession])
    releases: dict[str, Record] = {}
    for key, registration in config.releases.items():
        manifest = read(root / pipeline.relative(registration["manifest"]))
        objects = [obj for obj in manifest["objects"] if obj.get("accession") in roles]
        if objects:
            identity = pin(root, pipeline.relative(registration["manifest"]))
            pipeline.require(
                identity["sha256"] == registration["manifest_sha256"], "manifest changed"
            )
            releases[key] = {"registration": registration, "manifest": identity, "objects": objects}
    for role in roles.values():
        role["releases"] = [
            key
            for key, release in releases.items()
            if any(obj.get("accession") == role["accession"] for obj in release["objects"])
        ]
        pipeline.require(bool(role["releases"]), "cohort has no reviewed release objects")
    return config, sorted(roles.values(), key=lambda row: row["accession"]), releases


def arrival_states(root: Path, releases: dict[str, Record], inventory: Path | None) -> Record:
    """Verify bindings on receipts from the existing immutable Hub inspector."""
    observed: dict[str, Record] = {}
    if inventory is not None:
        document = read(inventory)
        pipeline.require(
            document.get("record_type") == "pipeline_inventory", "wrong inventory type"
        )
        pipeline.require(
            document.get("plan_sha256") == pin(root, PLAN)["sha256"], "stale inventory plan"
        )
        pipeline.sha(document["hub_revision"], 40)
        for entry in document["releases"]:
            key = pipeline.identifier(entry["release_id"])
            pipeline.require(key not in observed, "duplicate arrival")
            observed[key] = entry
    states: Record = {}
    for key, release in releases.items():
        entry = observed.get(key)
        if entry is None or entry.get("status") != "remote_verified":
            states[key] = {"status": "held", "reason": "immutable_arrival_unverified"}
            continue
        manifest = read(root / release["manifest"]["path"])
        expected = [pipeline.object_pin(obj, receipt=False) for obj in manifest["objects"]]
        actual = [pipeline.object_pin(obj, receipt=True) for obj in entry["objects"]]
        pipeline.require(
            entry.get("role") == "input"
            and entry.get("record_type") == "verified_pipeline_input"
            and entry.get("dataset_repo_id") == pipeline.HUB_REPOSITORY
            and entry.get("manifest_sha256") == release["manifest"]["sha256"]
            and entry.get("plan_sha256") == pin(root, PLAN)["sha256"]
            and actual == expected,
            "arrival differs from reviewed manifest",
        )
        revision = pipeline.sha(entry["hub_revision"], 40)
        registration = release["registration"]
        pipeline.require(
            registration["mode"] != "reuse" or registration["revision"] == revision,
            "arrival differs from immutable reuse revision",
        )
        states[key] = {"status": "remote_verified", "hub_revision": revision, "receipt": entry}
    return states


def cohort_arrival_states(
    root: Path,
    cohorts: list[Record],
    arrivals: Record,
    cohort_inventory: Record | None,
    *,
    source_revision: str,
) -> Record:
    """Use scoped observed evidence, or an already complete verified release."""
    sources = {row["accession"]: row["disposition"]["originals"]["release_id"] for row in cohorts}
    if cohort_inventory is not None:
        pipeline.require(
            cohort_inventory["source_revision"] == source_revision,
            "scoped inventory source differs from frozen source",
        )
        return cohort_input_inventory.verify_receipts(
            root,
            cohort_inventory["hub_revision"],
            sources,
            cohort_inventory["cohort_inputs"],
            source_revision=source_revision,
        )
    return {
        accession: {
            "status": "cohort_verified"
            if arrivals[release]["status"] == "remote_verified"
            else "held",
            "release_id": release,
            "basis": "complete_verified_release"
            if arrivals[release]["status"] == "remote_verified"
            else "cohort_arrival_unverified",
        }
        for accession, release in sources.items()
    }


def catalogue_evidence(
    root: Path,
    catalogue: Path | None,
    expected_sha256: str | None,
    cohorts: list[Record],
    releases: dict[str, Record],
) -> Record:
    """Bind the reviewed source graph without promoting it to cohort admission."""
    if catalogue is None:
        pipeline.require(expected_sha256 is None, "catalogue path missing")
        return {
            "catalogue": None,
            "evidence_graph": None,
            "evidence_definitions": None,
            "evidence_designs": {},
            "catalogue_cohorts": {},
        }
    import rare_disease_graph as evidence

    name = catalogue.absolute().relative_to(root.absolute()).as_posix()
    binding = pin(root, name)
    pipeline.require(
        expected_sha256 is not None and binding["sha256"] == pipeline.sha(expected_sha256),
        "reviewed catalogue digest differs",
    )
    document = read(root / name)
    pipeline.require(
        document.get("record_type") == "methylation_catalogue_reconciliation"
        and document["hub"]["repo_id"] == pipeline.HUB_REPOSITORY,
        "unreviewed catalogue type or destination",
    )
    for source in document["source_bindings"]:
        pipeline.require(
            pin(root, source["path"])["sha256"] == source["sha256"],
            "catalogue source binding changed",
        )
    graph = evidence.build_graph(document, inventory_sha256=binding["sha256"], root=root)
    definitions = evidence.study_definitions(root)
    records = {item["accession"]: item for item in document["accessions"]}
    states: Record = {}
    for cohort in cohorts:
        accession = cohort["accession"]
        files = {item["path_in_repo"]: item for item in records.get(accession, {}).get("files", [])}
        expected = [
            item
            for release in releases.values()
            for item in release["objects"]
            if item["accession"] == accession
        ]
        matched = all(
            item["path_in_repo"] in files
            and all(
                files[item["path_in_repo"]][key] == item[key] for key in ("sha256", "size_bytes")
            )
            and files[item["path_in_repo"]]["presence"] == "present"
            and files[item["path_in_repo"]]["verification"].get("tier")
            == "immutable_LFS_metadata_hash_and_size"
            and files[item["path_in_repo"]]["verification"].get("intake_action") == "skip_exact"
            for item in expected
        )
        states[accession] = {
            "status": "verified" if matched and expected else "held",
            "reason": "immutable_object_identities_match"
            if matched and expected
            else "selected_objects_missing_or_different_in_reviewed_catalogue",
            "catalogue_hub_revision": document["hub"]["revision"],
            "scientific_admission": False,
        }
    return {
        "catalogue": binding,
        "evidence_graph": graph,
        "evidence_definitions": definitions,
        "evidence_designs": evidence.prepare_studies(graph, definitions, root=root),
        "catalogue_cohorts": states,
    }


def freeze(
    root: Path,
    inventory: Path | None = None,
    *,
    catalogue: Path | None = None,
    catalogue_sha256: str | None = None,
) -> Record:
    config, cohorts, releases = source_selection(root)
    graph = pipeline.milestone_snapshot(root, config)
    source_revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    pipeline.sha(source_revision, 40)
    inventory_sha256 = cohort_native_qc.digest(inventory) if inventory else None
    document = read(inventory) if inventory else None
    cohort_inventory = (
        {key: document[key] for key in ("source_revision", "hub_revision", "cohort_inputs")}
        if document is not None and "cohort_inputs" in document
        else None
    )
    arrivals = arrival_states(root, releases, inventory)
    cohort_arrivals = cohort_arrival_states(
        root, cohorts, arrivals, cohort_inventory, source_revision=source_revision
    )
    pipeline.require(
        inventory is None or cohort_native_qc.digest(inventory) == inventory_sha256,
        "inventory changed during freeze",
    )
    protocols = {
        pipeline.relative(stage.parameters["protocol"])
        for stage in config.stages
        if stage.id in STAGES
    }
    paths = {
        PLAN,
        DISPOSITIONS,
        RIGHTS,
        BENCHMARK,
        PROTOCOL,
        "conductor/dependencies.json",
        *CODE,
        *protocols,
    }
    paths.update(release["manifest"]["path"] for release in releases.values())
    evidence = catalogue_evidence(root, catalogue, catalogue_sha256, cohorts, releases)
    if evidence["catalogue"] is not None:
        import rare_disease_graph as evidence_api

        paths.add(evidence["catalogue"]["path"])
        paths.update(evidence_api.provenance_paths(root))
        paths.update(
            item["path"] for item in read(root / evidence["catalogue"]["path"])["source_bindings"]
        )
        definitions = evidence["evidence_definitions"]
        paths.add(definitions["publication_plan_source"]["path"])
        paths.update(stage["source"]["protocol_path"] for stage in definitions["stages"])
    source_dirty = bool(
        subprocess.check_output(
            ["git", "status", "--porcelain", "--", *sorted(paths)], cwd=root, text=True
        ).strip()
    )
    if os.environ.get("GITHUB_ACTIONS") == "true":
        pipeline.require(not source_dirty, "hosted source tree differs from selected revision")
    frozen: Record = {
        "schema_version": 1,
        "record_type": "frozen_rare_disease_inventory",
        "source_revision": source_revision,
        "source_tree_dirty": source_dirty,
        "source_files": [pin(root, name) for name in sorted(paths)],
        "canonical_studies": {track: list(stages) for track, stages in STUDIES.items()},
        "numbered_study_aliases": None,
        "graph": graph,
        "stages": [asdict(stage) for stage in config.stages if stage.id in STAGES],
        "cohorts": cohorts,
        "releases": releases,
        "arrivals": arrivals,
        "cohort_inventory": cohort_inventory,
        "cohort_arrivals": cohort_arrivals,
        "inventory_receipt_sha256": inventory_sha256,
        "runtime": {"python": platform.python_version(), "system": platform.system()},
        "publication_enabled": False,
        "scientific_promotion": False,
        **evidence,
    }
    frozen["freeze_id"] = pipeline.digest(pipeline.canonical(frozen))
    return frozen


def verify_freeze(root: Path, frozen: Record) -> None:
    body = {key: value for key, value in frozen.items() if key != "freeze_id"}
    pipeline.require(
        pipeline.digest(pipeline.canonical(body)) == frozen["freeze_id"], "freeze modified"
    )
    for item in frozen["source_files"]:
        pipeline.require(pin(root, item["path"]) == item, "frozen source changed")
    pipeline.require(
        frozen["canonical_studies"] == {key: list(value) for key, value in STUDIES.items()},
        "study mapping changed",
    )
    actual_revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    pipeline.require(actual_revision == frozen["source_revision"], "frozen revision changed")
    if os.environ.get("GITHUB_ACTIONS") == "true":
        pipeline.require(
            frozen["source_tree_dirty"] is False, "development freeze cannot execute on Actions"
        )
    catalogue = frozen.get("catalogue")
    current = freeze(
        root,
        catalogue=None if catalogue is None else root / catalogue["path"],
        catalogue_sha256=None if catalogue is None else catalogue["sha256"],
    )
    for key in (
        "source_files",
        "canonical_studies",
        "numbered_study_aliases",
        "graph",
        "stages",
        "cohorts",
        "releases",
        "publication_enabled",
        "scientific_promotion",
        "catalogue",
        "evidence_graph",
        "evidence_definitions",
        "evidence_designs",
        "catalogue_cohorts",
    ):
        pipeline.require(
            frozen[key] == current[key], "frozen definition differs from canonical source"
        )
    pipeline.require(
        frozen["cohort_arrivals"]
        == cohort_arrival_states(
            root,
            current["cohorts"],
            frozen["arrivals"],
            frozen["cohort_inventory"],
            source_revision=actual_revision,
        ),
        "frozen cohort arrival differs from its evidence",
    )


def held(reason: str) -> Record:
    return {"status": "held", "reason_codes": [reason]}


def study_inputs(frozen: Record, track: str, qc: Record, benchmark: Record) -> Record:
    selected = [stage for stage in frozen["stages"] if stage["id"] in STUDIES[track]]
    cohorts = [
        row
        for row in frozen["cohorts"]
        if track in row["required_by"] or track in row["optional_for"]
    ]
    return {
        "schema_version": 1,
        "freeze_id": frozen["freeze_id"],
        "track": track,
        "stages": selected,
        "cohorts": [
            {
                "accession": row["accession"],
                "required": track in row["required_by"],
                "releases": row["releases"],
                "required_original_release": row["disposition"]["originals"]["release_id"],
                "preprocessing": qc[row["accession"]],
                "catalogue_evidence": frozen["catalogue_cohorts"].get(row["accession"]),
                "arrival": frozen["cohort_arrivals"][row["accession"]],
            }
            for row in cohorts
        ],
        "benchmark": benchmark,
        "graph_sha256": frozen["graph"]["source_sha256"],
        "evidence_graph_revision": None
        if frozen["evidence_graph"] is None
        else frozen["evidence_graph"]["graph_revision"],
        "evidence_designs": {
            stage_id: frozen["evidence_designs"][stage_id]
            for stage_id in STUDIES[track]
            if stage_id in frozen["evidence_designs"]
        },
        "publication_enabled": False,
        "scientific_promotion": False,
    }


def disposition(frozen: Record, inputs: Record, previous: dict[str, Record]) -> Record:
    """Retain every unmet condition; optional cohorts never become global gates."""
    reasons: list[str] = []
    for cohort in inputs["cohorts"]:
        catalogue = cohort.get("catalogue_evidence")
        if cohort["required"] and catalogue is not None and catalogue["status"] != "verified":
            reasons.append(f"required_catalogue:{cohort['accession']}:held")
        if cohort["required"] and cohort["preprocessing"]["status"] != "passed":
            reasons.append(
                f"required_cohort:{cohort['accession']}:{cohort['preprocessing']['status']}"
            )
        if cohort["required"]:
            release = cohort["required_original_release"]
            if cohort["arrival"]["status"] != "cohort_verified":
                reasons.append(f"required_arrival:{release}:{cohort['accession']}:unverified")
    if inputs["benchmark"]["status"] != "passed":
        reasons.append("accepted_kabuki_benchmark_not_replayed")
    milestones = frozen["graph"]["milestones"]
    checked: set[str] = set()

    def milestone(key: str) -> None:
        if key in checked:
            return
        checked.add(key)
        if milestones[key]["status"] != "complete":
            reasons.append(f"milestone:{key}:{milestones[key]['status']}")
        for parent in milestones[key]["requires"]:
            milestone(parent)

    stages_by_id = {stage["id"]: stage for stage in frozen["stages"]}
    checked_stages: set[str] = set()

    def prerequisites(stage: Record) -> None:
        if stage["id"] in checked_stages:
            return
        checked_stages.add(stage["id"])
        for key in stage["milestones"]:
            milestone(key)
        for parent in stage["requires"]:
            prerequisites(stages_by_id[parent])
            parent_track = next((track for track, ids in STUDIES.items() if parent in ids), None)
            if parent_track != inputs["track"]:
                if parent_track is None or previous.get(parent_track, {}).get("status") != "passed":
                    reasons.append(f"required_stage:{parent}:held")

    for stage in inputs["stages"]:
        design = inputs.get("evidence_designs", {}).get(stage["id"])
        if design is not None and design["status"] != "ready_for_design_review":
            reasons.append(f"evidence_design:{stage['id']}:{design['status']}")
        prerequisites(stage)
        # No configuration or receipt may select code or promote planned science.
        pipeline.require(stage["adapter"] == "planned-science", "unreviewed scientific adapter")
        reasons.append(f"consumer:{stage['id']}:planned_science_not_executable")
    return {
        "track": inputs["track"],
        "status": "held",
        "reason_codes": list(dict.fromkeys(reasons)),
        "canonical_hold_reasons": {stage["id"]: stage["hold_reason"] for stage in inputs["stages"]},
        "input_sha256": pipeline.digest(pipeline.canonical(inputs)),
        "scientific_promotion": False,
    }


def private_input(root: Path, entry: Record) -> Path:
    path = Path(entry["path"])
    if not path.is_absolute():
        path = root / pipeline.relative(entry["path"])
    pipeline.require(
        cohort_native_qc.digest(path) == pipeline.sha(entry["sha256"]), "private input changed"
    )
    return path


def private_adapters(root: Path, document: Record, work: Path) -> tuple[Record, Record]:
    """Fixed private consumers only; never log or return private exception text."""
    import cohort_qc_orchestration as preprocessing
    import kabuki_benchmark_replay as replay
    import kabuki_replay_outputs as replay_outputs
    import rare_disease_batch as bundle

    cohort_native_qc.execution_route()
    qc: Record = {key: held("private_qc_inventory_missing") for key in ("GSE97362", "GSE116300")}
    benchmark: Record = held("retained_private_benchmark_missing")
    if "qc" in document:
        try:
            config = document["qc"]
            prepared = preprocessing.prepare(
                root,
                private_input(root, config["manifest"]),
                Path(config["archives"]).absolute(),
                work / "prepared",
                config["rscript"],
            )
            result = preprocessing.run(
                root,
                work / "prepared/prepare.local.json",
                root / "data/silver/orchestration-qc-cache",
                work / "qc",
                expected_prepare_sha256=prepared["prepare_sha256"],
            )
            pipeline.require(not result.get("error_type"), "shared private QC validation failed")
            receipt_pin = cohort_native_qc.digest(work / "qc/receipt.local.json")
            for cohort in result["cohorts"]:
                pipeline.require(cohort["series"] in qc, "unknown private cohort")
                qc[cohort["series"]] = {
                    "status": "passed"
                    if cohort["status"] == "qc_execution_completed_pending_adjudication"
                    else "failed",
                    "reason_codes": ["qc_requires_separate_adjudication_and_design"],
                    "receipt_sha256": receipt_pin,
                }
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            qc = {
                key: {"status": "failed", "reason_codes": ["private_qc_failed_see_private_receipt"]}
                for key in qc
            }
    if "benchmark" in document:
        try:
            config = document["benchmark"]
            result = replay.run(
                root,
                private_input(root, config),
                work / "benchmark",
                inventory_sha256=config["sha256"],
            )
            pipeline.require(
                result["status"] in {"passed", "held", "failed"}, "invalid replay outcome"
            )
            replay_receipt = work / "benchmark/replay.local.json"
            pipeline.require(read(replay_receipt) == result, "retained replay receipt differs")
            frozen_path = work / "frozen-inventory.local.json"
            run_id = (
                "kabuki-"
                + cohort_native_qc.digest(frozen_path)[:16]
                + "-"
                + (pipeline.digest(pipeline.canonical(work.name))[:12])
            )
            received = replay_outputs.seal(
                root,
                work / "benchmark",
                private_input(root, config),
                inventory_sha256=config["sha256"],
                run_id=run_id,
                frozen_inventory=frozen_path,
                frozen_inventory_sha256=cohort_native_qc.digest(frozen_path),
            )
            index_path = root / "data/silver/orchestration-batch-indexes" / (run_id + ".json")
            bundle.build_index([work / "benchmark"], index_path, private_root=root)
            receiving_failed = (
                result["status"] == "passed" and received["benchmark_result_eligible"] is not True
            )
            benchmark = {
                "status": "failed" if receiving_failed else result["status"],
                "reason_codes": [
                    "complete_private_replay_receiving_failed"
                    if receiving_failed
                    else "full_private_replay_receipt_retained"
                ],
                "receipt_sha256": cohort_native_qc.digest(replay_receipt),
                "output_manifest_sha256": cohort_native_qc.digest(
                    work / "benchmark/output-manifest.json"
                ),
                "private_index_sha256": cohort_native_qc.digest(index_path),
                "output_readback": "verified",
                "result_scope": "accepted_benchmark_replay_only",
                "batch_inference_eligible": False,
            }
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            benchmark = {
                "status": "failed",
                "reason_codes": ["private_replay_failed_see_private_receipt"],
            }
    return qc, benchmark


def run(
    root: Path,
    output: Path,
    *,
    inventory: Path | None = None,
    mode: str = "dry-run",
    private_inventory: Path | None = None,
    private_inventory_sha256: str | None = None,
    frozen_inventory: Path | None = None,
    frozen_inventory_sha256: str | None = None,
    catalogue: Path | None = None,
    catalogue_sha256: str | None = None,
) -> Record:
    pipeline.require(mode in {"dry-run", "execute-private"}, "invalid mode")
    # The hosted-only Actions entry has no approved route for private inputs.
    # Decide before dereferencing private locators; preserve the historical
    # private receivers and their separate execution guard.
    hosted_private_hold = mode == "execute-private" and os.environ.get("GITHUB_ACTIONS") == "true"
    pipeline.require(output.absolute().resolve() == output.absolute(), "linked output")
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    pipeline.require(
        not (inventory and frozen_inventory), "choose a frozen inventory or a Hub receipt"
    )
    if frozen_inventory is not None:
        pipeline.require(
            catalogue is None and catalogue_sha256 is None,
            "catalogue must come from the frozen inventory",
        )
        pipeline.require(
            frozen_inventory_sha256 is not None, "independent frozen inventory hash required"
        )
        frozen = read(
            private_input(root, {"path": str(frozen_inventory), "sha256": frozen_inventory_sha256})
        )
    else:
        frozen = freeze(root, inventory, catalogue=catalogue, catalogue_sha256=catalogue_sha256)
    verify_freeze(root, frozen)
    write(output / "frozen-inventory.json", frozen)
    if frozen["catalogue"] is not None:
        import rare_disease_batch as bundle

        with (output / "input-inventory.json").open("xb") as stream:
            stream.write((root / frozen["catalogue"]["path"]).read_bytes())
        write(output / "graph.json", frozen["evidence_graph"])
        write(output / "study-definitions.json", frozen["evidence_definitions"])
        for design in frozen["evidence_designs"].values():
            bundle.retain_design(output, design)
    qc = {row["accession"]: held("cohort_preprocessing_not_admitted") for row in frozen["cohorts"]}
    benchmark = held("dry_run_does_not_replay_benchmark")
    if hosted_private_hold:
        benchmark = held("approved_hosted_private_route_unavailable")
        for accession in ("GSE97362", "GSE116300"):
            qc[accession] = held("approved_hosted_private_route_unavailable")
    elif mode == "execute-private":
        cohort_native_qc.execution_route()
        if private_inventory is None or private_inventory_sha256 is None:
            benchmark = held("retained_private_inventory_missing")
        elif any(
            frozen["cohort_arrivals"][row["accession"]]["status"] != "cohort_verified"
            for row in frozen["cohorts"]
            if "T02" in row["required_by"]
        ):
            benchmark = held("immutable_selected40_arrival_unverified")
        elif frozen["catalogue"] is not None and any(
            frozen["catalogue_cohorts"][row["accession"]]["status"] != "verified"
            for row in frozen["cohorts"]
            if "T02" in row["required_by"]
        ):
            benchmark = held("reviewed_selected40_catalogue_unverified")
        else:
            document = read(
                private_input(
                    root, {"path": str(private_inventory), "sha256": private_inventory_sha256}
                )
            )
            pipeline.require(
                type(document.get("schema_version")) is int and document["schema_version"] == 1,
                "private inventory schema",
            )
            work = root / "data/silver/orchestration-attempts" / frozen["freeze_id"] / output.name
            work.mkdir(parents=True, mode=0o700, exist_ok=False)
            write(work / "frozen-inventory.local.json", frozen)
            selected, benchmark = private_adapters(root, document, work)
            qc.update(selected)
    else:
        for accession in ("GSE97362", "GSE116300"):
            qc[accession] = held("dry_run_private_preprocessing_not_executed")
    verify_freeze(root, frozen)
    write(output / "preprocessing.json", qc)
    write(output / "benchmark.json", benchmark)
    results: dict[str, Record] = {}
    for track in STUDIES:
        verify_freeze(root, frozen)
        inputs = study_inputs(frozen, track, qc, benchmark)
        write(output / f"{track}.inputs.json", inputs)
        results[track] = disposition(frozen, inputs, results)
        write(output / f"{track}.receipt.json", results[track])
    summary: Record = {
        "schema_version": 1,
        "mode": mode,
        "freeze_id": frozen["freeze_id"],
        "status": "dry_run_complete" if mode == "dry-run" else "held",
        "benchmark": benchmark,
        "studies": results,
        "publication_enabled": False,
        "scientific_promotion": False,
    }
    write(output / "run.json", summary)
    return summary


def inspect_hub(root: Path, output: Path, revision: str | None) -> int:
    """Retain whole-release results and fresh, independently scoped observations."""
    config, cohorts, releases = source_selection(root)
    raw_output = output.with_name(output.name + ".whole-release.json")
    pipeline.require(
        not any(path.exists() or path.is_symlink() for path in (output, raw_output)),
        "inventory output already exists",
    )
    source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    command = [
        sys.executable,
        str(root / "tools/hf-release/pipeline.py"),
        "inventory-inputs",
        "--root",
        str(root),
        "--config",
        PLAN,
        "--source-revision",
        source,
        "--receipt",
        str(raw_output),
    ]
    if revision:
        command.extend(("--revision", pipeline.sha(revision, 40)))
    for release in sorted(releases):
        command.extend(("--release", release))
    result = subprocess.run(command, cwd=root, timeout=900, check=False)
    document = read(raw_output)
    pipeline.require(
        document.get("record_type") == "pipeline_inventory"
        and document.get("source_revision") == source
        and document.get("plan_sha256") == pipeline.digest(config.raw),
        "whole-release inventory binding differs",
    )
    selected_revision = pipeline.sha(document["hub_revision"], 40)
    sources = {row["accession"]: row["disposition"]["originals"]["release_id"] for row in cohorts}
    document["cohort_inputs"] = cohort_input_inventory.inspect_cohorts(
        root, selected_revision, sources, source_revision=source
    )
    document["whole_release_receipt_sha256"] = cohort_native_qc.digest(raw_output)
    write(output, document)
    held_cohorts = any(row["status"] != "cohort_verified" for row in document["cohort_inputs"])
    return result.returncode or int(held_cohorts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "inventory"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--hub-inventory", type=Path)
    parser.add_argument("--frozen-inventory", type=Path)
    parser.add_argument("--frozen-inventory-sha256")
    parser.add_argument("--hub-revision")
    parser.add_argument("--mode", choices=("dry-run", "execute-private"), default="dry-run")
    parser.add_argument("--private-inventory", type=Path)
    parser.add_argument("--private-inventory-sha256")
    parser.add_argument("--catalogue", type=Path)
    parser.add_argument("--catalogue-sha256")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.command == "inventory":
            return inspect_hub(ROOT, args.out.absolute(), args.hub_revision)
        result = run(
            ROOT,
            args.out.absolute(),
            inventory=args.hub_inventory,
            mode=args.mode,
            private_inventory=args.private_inventory,
            private_inventory_sha256=args.private_inventory_sha256,
            frozen_inventory=args.frozen_inventory,
            frozen_inventory_sha256=args.frozen_inventory_sha256,
            catalogue=args.catalogue,
            catalogue_sha256=args.catalogue_sha256,
        )
        print(
            json.dumps(
                {
                    "status": result["status"],
                    "freeze_id": result["freeze_id"],
                    "benchmark_reason_codes": result.get("benchmark", {}).get("reason_codes", []),
                    "publication_enabled": False,
                }
            )
        )
        return 0 if args.mode == "dry-run" else 2
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        # Raw errors can include private paths, sample IDs or native output.
        print("Orchestration failed: inspect the retained local attempt.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
