"""Freeze public study inputs and retain an honest, checksummed dry-run bundle.

This is the read-only entry to the existing scientific consumers. It does not
turn a catalogue, graph, QC declaration or historical result into permission to
run a new analysis. Private native preprocessing and inference keep their
existing admission/environment contracts. Publication uses the existing trusted
publisher after a separate exact-file review.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import os
import platform
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, cast

import experiment_pipeline as ep
import rare_disease_graph as graph_api

ROOT = Path(__file__).resolve().parents[1]
Record = dict[str, Any]
REFERENCE = "research/qualification/kabuki-cpg-completion-2026-12-10.json"
REFERENCE_SHA256 = "ac79f9c9486bad98ccb956e7e3f1f68529e8ae8dfb6118cfccede987ade6fa89"
CODE_PATHS = (
    "scripts/rare_disease_batch.py",
    "scripts/rare_disease_graph.py",
    "scripts/study_evidence_graph.py",
    "scripts/study_graph_sources.py",
    "scripts/study_design.py",
    "scripts/methylation_catalogue_reconcile.py",
    "scripts/studies_orchestrator.py",
    "scripts/cohort_qc_orchestration.py",
    "scripts/cohort_input_inventory.py",
    "scripts/kabuki_benchmark_replay.py",
    "scripts/kabuki_replay_outputs.py",
    "scripts/experiment_pipeline.py",
    "scripts/post_qc_design.py",
    "scripts/cohort_native_qc.py",
    "scripts/cohort_m_receive.py",
    "scripts/cohort_inference.py",
    "scripts/cohort_transfer.py",
    "scripts/native_cohort_qc.R",
    "scripts/native_cohort_inference.R",
)
ENVIRONMENT_PATHS = (
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    ".github/workflows/rare-disease-orchestration.yml",
)


def read_json(path: Path) -> tuple[Record, bytes]:
    value, raw = ep.load(path)
    return cast(Record, value), raw


def file_pin(root: Path, relative: str) -> Record:
    if relative == ".github/workflows/rare-disease-orchestration.yml":
        path = root.absolute() / relative
        ep.require(path.resolve() == path and path.is_file(), "linked or missing workflow source")
    else:
        path = ep.regular(root, relative)
    with path.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"path": relative, "sha256": checksum, "size_bytes": path.stat().st_size}


def write_json(root: Path, relative: str, value: object) -> None:
    path = root / ep.relative(relative)
    ep.require(path.resolve() == path.absolute(), "linked output path")
    path.parent.mkdir(parents=True, exist_ok=True)
    ep.write_json(path, value)


def write_table(root: Path, relative: str, columns: list[str], rows: list[list[object]]) -> None:
    path = root / ep.relative(relative)
    ep.require(path.resolve() == path.absolute(), "linked output path")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def source_identity(root: Path) -> Record:
    def git(*args: str) -> str:
        return subprocess.check_output(
            ["git", "-C", str(root), *args], text=True, stderr=subprocess.PIPE, timeout=30
        ).strip()

    paths = tuple(
        dict.fromkeys((*CODE_PATHS, *ENVIRONMENT_PATHS, *graph_api.provenance_paths(root)))
    )
    files = [file_pin(root, path) for path in paths]
    return {
        "revision": ep.sha(git("rev-parse", "HEAD"), 40),
        "tree": ep.sha(git("rev-parse", "HEAD^{tree}"), 40),
        "dirty": bool(git("status", "--porcelain", "--", *paths)),
        "files": files,
        "content_revision": ep.digest(ep.canonical(files)),
    }


def benchmark_gate(root: Path) -> Record:
    reference, raw = read_json(ep.regular(root, REFERENCE))
    ep.require(ep.digest(raw) == REFERENCE_SHA256, "accepted Kabuki reference changed")
    return {
        "status": "held",
        "reference_path": REFERENCE,
        "reference_sha256": REFERENCE_SHA256,
        "accepted_source_revision": reference["source_commit"],
        "protocol_sha256": reference["protocol_sha256"],
        "retained_primary_comparison_sha256": reference[
            "primary_replay_six_file_byte_equality_sha256"
        ],
        "reference_verified": True,
        "replay_executed": False,
        "numerical_comparison_passed": False,
        "reason": "fresh_private_native_replay_and_retained_numerical_readback_required",
        "existing_consumers": ["scripts/cohort_inference.py", "scripts/cohort_transfer.py"],
    }


def prepare_cohort(entry: Record, graph_revision: str, code_revision: str) -> Record:
    """Prepare each cohort independently; absence never masquerades as QC success."""
    accession = ep.identifier(entry["accession"])
    files = [
        {key: file[key] for key in ("path_in_repo", "sha256", "hub_revision", "artifact_class")}
        for file in entry["files"]
    ]
    key = ep.digest(ep.canonical([accession, files, graph_revision, code_revision]))
    methylation = entry["assay"]["modality"] == "DNA_methylation"
    return {
        "accession": accession,
        "preparation_revision": key,
        "graph_revision": graph_revision,
        "input_files": files,
        "status": "held",
        "phase": "preprocessing_preflight",
        "reasons": [
            "reviewed_sample_selection_and_qualified_runtime_not_bound_to_this_run"
            if methylation
            else "non_methylation_context_only"
        ],
        "raw_preprocessing_executed": False,
        "qc_outputs": [],
        "reusable_qc": False,
        "required_existing_receiver": "scripts/cohort_native_qc.py" if methylation else None,
        "scope": "cohort-specific input preparation; no new QC acceptance",
    }


def prepare_cohorts(inventory: Record, graph_revision: str, code_revision: str) -> list[Record]:
    """Continue independent cohorts after an affected cohort's preparation fails."""

    def one(entry: Record) -> Record:
        try:
            return prepare_cohort(entry, graph_revision, code_revision)
        except (KeyError, TypeError, ValueError, OSError) as error:
            return {
                "accession": entry.get("accession"),
                "status": "failed",
                "phase": "preprocessing_preflight",
                "failure_type": type(error).__name__,
                "reasons": ["cohort_preparation_failed"],
                "qc_outputs": [],
                "reusable_qc": False,
                "raw_preprocessing_executed": False,
            }

    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(one, inventory["accessions"]))


def retain_design(output: Path, result: Record) -> None:
    prefix = "studies/" + ep.identifier(result["study_id"])
    write_json(output, prefix + "/design-report.json", result)
    samples = result["eligible_samples"]
    columns = ["dataset_accession", "assay_accession", "role", "disease", "tissue", "platform"]
    write_table(
        output,
        prefix + "/eligible-samples.tsv",
        columns,
        [[row.get(key) for key in columns] for row in samples],
    )
    write_table(
        output,
        prefix + "/exclusions.tsv",
        ["assay_accession", "reasons"],
        [[row["assay_accession"], ";".join(row["reasons"])] for row in result["exclusions"]],
    )
    write_json(output, prefix + "/contrasts.json", {"contrasts": result["requested_contrasts"]})
    write_json(
        output,
        prefix + "/missing-combinations.json",
        {"combinations": result["missing_combinations"]},
    )
    for index, design in enumerate(result["designs"]):
        write_table(
            output,
            f"{prefix}/design-{index:02d}.tsv",
            ["assay", *design["columns"]],
            [
                [identity, *values]
                for identity, values in zip(design["row_ids"], design["matrix"], strict=True)
            ],
        )


def finish_manifest(
    output: Path,
    metadata: Record,
    *,
    private_root: Path | None = None,
    projection_root: Path = ROOT,
) -> Record:
    ep.require(not (output / "output-manifest.json").exists(), "run already sealed")
    objects = [
        file_pin(output, path.relative_to(output).as_posix())
        for path in sorted(output.rglob("*"))
        if path.is_file() or path.is_symlink()
    ]
    manifest = {
        "schema_version": 1,
        "record_type": "rare_disease_run",
        **metadata,
        "objects": objects,
    }
    if manifest.get("mode") == "private-replay":
        import cohort_native_qc

        cohort_native_qc.private_json(output / "output-manifest.json", manifest)
    else:
        write_json(output, "output-manifest.json", manifest)
    # Reopen every retained file. A successful write is not a clean readback.
    verify_run(output, private_root=private_root, projection_root=projection_root)
    return manifest


def verify_objects(output: Path, manifest: Record) -> dict[str, Record]:
    """Verify the common immutable manifest and every member, for either lane."""
    ep.require(
        type(manifest.get("schema_version")) is int
        and manifest["schema_version"] == 1
        and manifest.get("record_type") == "rare_disease_run",
        "unsupported run manifest",
    )
    ep.identifier(manifest["run_id"])
    expected: dict[str, Record] = {}
    for row in manifest["objects"]:
        name = ep.relative(row["path"])
        ep.require(name != "output-manifest.json" and name not in expected, "duplicate output")
        ep.sha(row["sha256"])
        ep.require(type(row["size_bytes"]) is int and row["size_bytes"] >= 0, "invalid output size")
        ep.require(file_pin(output, name) == row, "output checksum or size differs")
        expected[name] = row
    actual = {
        path.relative_to(output).as_posix()
        for path in output.rglob("*")
        if path.is_file() or path.is_symlink()
    }
    ep.require(actual == set(expected) | {"output-manifest.json"}, "output inventory differs")
    return expected


def verify_run(
    output: Path, *, private_root: Path | None = None, projection_root: Path = ROOT
) -> Record:
    manifest, _ = read_json(ep.regular(output, "output-manifest.json"))
    if manifest.get("mode") == "private-replay":
        import kabuki_replay_outputs

        # The private route guard runs before reading any native result bytes.
        return kabuki_replay_outputs.verify(output, manifest, root=private_root or ROOT)
    expected = verify_objects(output, manifest)
    graph, _ = read_json(ep.regular(output, "graph.json"))
    # Historical public projections use the producer's data with this verifier.
    graph_api.validate_graph(graph, root=projection_root)
    inventory, inventory_raw = read_json(ep.regular(output, "input-inventory.json"))
    ep.require(
        graph["inventory_sha256"] == ep.digest(inventory_raw)
        and graph["inventory_content_sha256"] == ep.digest(ep.canonical(inventory)),
        "graph inventory binding differs",
    )
    ep.require(graph["graph_revision"] == manifest["graph_revision"], "graph binding differs")
    ep.require(
        expected["input-inventory.json"]["sha256"] == manifest["input_inventory_sha256"],
        "input inventory binding differs",
    )
    ep.require(
        expected["study-definitions.json"]["sha256"] == manifest["study_definitions_sha256"],
        "study definitions binding differs",
    )
    result, _ = read_json(ep.regular(output, "result.json"))
    ep.require(result["studies"] == manifest["studies"], "study outcomes differ")
    ep.require(
        manifest["scientific_admission"] is False,
        "this adapter cannot certify executed scientific results",
    )
    if manifest["mode"] == "dry-run":
        ep.require(
            result["scientific_fits_ran"] is False and result["raw_preprocessing_ran"] is False,
            "dry-run execution claim differs",
        )
    else:
        ep.require(
            manifest["mode"] == "private-status"
            and result["scientific_fits_ran"] is None
            and result["raw_preprocessing_ran"] is None
            and result.get("native_result_scope") == "private_receipts_not_embedded",
            "unsupported or unverified native execution claim",
        )
    if "orchestration" in manifest:
        frozen, summary, _, _ = verify_orchestration(output)
        ep.require(
            manifest["orchestration"]
            == {
                "freeze_id": frozen["freeze_id"],
                "source_revision": frozen["source_revision"],
                "mode": summary["mode"],
            },
            "orchestration binding differs",
        )
        ep.require(
            manifest["mode"] == ("dry-run" if summary["mode"] == "dry-run" else "private-status"),
            "orchestration mode differs",
        )
    ep.require(
        all(
            study["status"] in {"held", "failed"}
            and study["estimates"] == []
            and study["uncertainty"] == []
            and study["batch_inference_eligible"] is False
            for study in manifest["studies"]
        ),
        "dry-run contains unqualified results",
    )
    return manifest


def run(
    root: Path, inventory_path: Path, expected_sha256: str, output: Path, run_id: str
) -> Record:
    inventory, raw = read_json(inventory_path)
    ep.require(ep.digest(raw) == ep.sha(expected_sha256), "reviewed inventory digest differs")
    output = output.absolute()
    ep.require(output.resolve() == output, "linked run output")
    ep.identifier(run_id)
    ep.require(
        inventory.get("record_type") == "methylation_catalogue_reconciliation",
        "unreviewed inventory type",
    )
    for binding in inventory["source_bindings"]:
        ep.require(
            file_pin(root, binding["path"])["sha256"] == binding["sha256"],
            "inventory source binding changed",
        )
    graph = graph_api.build_graph(inventory, inventory_sha256=expected_sha256, root=root)
    definitions = graph_api.study_definitions(root)
    source = source_identity(root)
    benchmark = benchmark_gate(root)
    output.mkdir(parents=True, exist_ok=False)
    with (output / "input-inventory.json").open("xb") as stream:
        stream.write(raw)
    write_json(output, "study-definitions.json", definitions)
    write_json(output, "graph.json", graph)
    write_json(output, "benchmark.json", benchmark)
    write_json(
        output,
        "environment.json",
        {
            "python": platform.python_version(),
            "system": platform.system(),
            "machine": platform.machine(),
            "lockfiles": [file_pin(root, p) for p in ENVIRONMENT_PATHS],
            "native_analysis_runtime": "not_executed",
        },
    )
    preparations = prepare_cohorts(inventory, graph["graph_revision"], source["content_revision"])
    for item in preparations:
        write_json(output, "preprocessing/" + ep.identifier(item["accession"]) + ".json", item)
    studies: list[Record] = []
    for definition in definitions["stages"]:
        design = graph_api.prepare_study(graph, definition)
        retain_design(output, design)
        reasons = list(design["reasons"])
        reasons.append("dry_run_no_inference")
        if definition["id"] != "E0":
            reasons.append("accepted_kabuki_benchmark_not_replayed_in_this_run")
        studies.append(
            {
                "study_id": definition["id"],
                "status": "held",
                "reasons": sorted(set(reasons)),
                "requires": definition["requires"],
                "requires_milestones": definition["requires_milestones"],
                "design": "studies/" + definition["id"] + "/design-report.json",
                "estimates": [],
                "uncertainty": [],
                "batch_inference_eligible": False,
            }
        )
    write_json(
        output,
        "result.json",
        {
            "studies": studies,
            "preprocessing": preparations,
            "ran": [
                "inventory_freeze",
                "source_graph",
                "parallel_cohort_preflight",
                "study_design_reports",
            ],
            "scientific_fits_ran": False,
            "raw_preprocessing_ran": False,
        },
    )
    ep.require(source_identity(root) == source, "source changed during dry-run")
    return finish_manifest(
        output,
        {
            "run_id": run_id,
            "mode": "dry-run",
            "status": "completed_with_holds",
            "input_inventory_sha256": expected_sha256,
            "graph_revision": graph["graph_revision"],
            "study_definitions_sha256": file_pin(output, "study-definitions.json")["sha256"],
            "code": source,
            "studies": studies,
            "scientific_admission": False,
            "publication": {
                "status": "staged_for_review",
                "destination": ep.HUB_REPOSITORY,
                "publisher": "tools/hf-release/publisher.py",
                "uploaded": False,
            },
        },
    )


def verify_orchestration(output: Path) -> tuple[Record, Record, Record, Record]:
    """Receive the existing scheduler's public projection, never private results."""
    import studies_orchestrator as orchestration

    frozen, _ = read_json(ep.regular(output, "frozen-inventory.json"))
    summary, _ = read_json(ep.regular(output, "run.json"))
    qc, _ = read_json(ep.regular(output, "preprocessing.json"))
    benchmark, _ = read_json(ep.regular(output, "benchmark.json"))
    body = {key: value for key, value in frozen.items() if key != "freeze_id"}
    ep.require(ep.digest(ep.canonical(body)) == frozen["freeze_id"], "orchestration freeze differs")
    ep.require(
        summary["freeze_id"] == frozen["freeze_id"]
        and summary["mode"] in {"dry-run", "execute-private"}
        and summary["status"] == ("dry_run_complete" if summary["mode"] == "dry-run" else "held")
        and summary["publication_enabled"] is False
        and summary["scientific_promotion"] is False
        and summary["benchmark"] == benchmark,
        "orchestration summary differs",
    )
    ep.require(frozen.get("catalogue") is not None, "reviewed catalogue not bound to orchestration")
    graph, _ = read_json(ep.regular(output, "graph.json"))
    definitions, _ = read_json(ep.regular(output, "study-definitions.json"))
    ep.require(graph["samples"] == [], "public projection must omit private sample rows")
    ep.require(
        graph == frozen["evidence_graph"] and definitions == frozen["evidence_definitions"],
        "frozen evidence graph or definitions differ",
    )
    ep.require(
        file_pin(output, "input-inventory.json")["sha256"] == frozen["catalogue"]["sha256"],
        "frozen catalogue differs",
    )
    with tempfile.TemporaryDirectory() as temporary:
        expected_root = Path(temporary).resolve()
        for design in frozen["evidence_designs"].values():
            retain_design(expected_root, design)
        expected_paths = {
            path.relative_to(expected_root).as_posix()
            for path in expected_root.rglob("*")
            if path.is_file()
        }
        actual_paths = {
            path.relative_to(output).as_posix()
            for path in (output / "studies").rglob("*")
            if path.is_file() or path.is_symlink()
        }
        ep.require(actual_paths == expected_paths, "design export inventory differs")
        ep.require(
            all(file_pin(output, name) == file_pin(expected_root, name) for name in expected_paths),
            "design export bytes differ from frozen design",
        )
    previous: dict[str, Record] = {}
    for track in orchestration.STUDIES:
        inputs, _ = read_json(ep.regular(output, f"{track}.inputs.json"))
        receipt, _ = read_json(ep.regular(output, f"{track}.receipt.json"))
        ep.require(
            inputs == orchestration.study_inputs(frozen, track, qc, benchmark),
            "orchestration study inputs differ",
        )
        ep.require(
            receipt == orchestration.disposition(frozen, inputs, previous),
            "orchestration study disposition differs",
        )
        previous[track] = receipt
    ep.require(summary["studies"] == previous, "orchestration study summary differs")
    if summary["mode"] == "dry-run":
        ep.require(
            benchmark["status"] == "held" and all(item["status"] == "held" for item in qc.values()),
            "dry-run contains a native execution claim",
        )
    return frozen, summary, qc, benchmark


def finalize_orchestration(root: Path, output: Path, run_id: str) -> Record:
    """Seal outputs of the sole scheduler; do not run preprocessing or inference."""
    import studies_orchestrator as orchestration

    ep.identifier(run_id)
    output = output.absolute()
    ep.require(output.resolve() == output, "linked run output")
    ep.require(not (output / "output-manifest.json").exists(), "run already sealed")
    frozen, summary, qc, benchmark = verify_orchestration(output)
    orchestration.verify_freeze(root, frozen)
    source = source_identity(root)
    ep.require(source["revision"] == frozen["source_revision"], "execution source differs")
    definitions = frozen["evidence_definitions"]
    studies: list[Record] = []
    for definition in definitions["stages"]:
        identity = definition["id"]
        design, _ = read_json(ep.regular(output, f"studies/{identity}/design-report.json"))
        ep.require(design == frozen["evidence_designs"][identity], "frozen design report differs")
        track = next((key for key, ids in orchestration.STUDIES.items() if identity in ids), None)
        reasons = list(design["reasons"])
        if track is not None:
            reasons.extend(summary["studies"][track]["reason_codes"])
        else:
            reasons.append("prerequisite_or_optional_stage_without_current_empirical_consumer")
        studies.append(
            {
                "study_id": identity,
                "status": "held",
                "reasons": sorted(set(reasons)),
                "requires": definition["requires"],
                "requires_milestones": definition["requires_milestones"],
                "design": f"studies/{identity}/design-report.json",
                "execution_graph_revision": None,
                "result_scope": "public_preparation_and_status_only",
                "estimates": [],
                "uncertainty": [],
                "batch_inference_eligible": False,
            }
        )
    dry_run = summary["mode"] == "dry-run"
    write_json(
        output,
        "environment.json",
        {
            "python": platform.python_version(),
            "system": platform.system(),
            "machine": platform.machine(),
            "lockfiles": [file_pin(root, p) for p in ENVIRONMENT_PATHS],
            "native_analysis_runtime": "not_executed"
            if dry_run
            else "see_private_runtime_receipts",
        },
    )
    write_json(
        output,
        "result.json",
        {
            "studies": studies,
            "preprocessing": qc,
            "benchmark": benchmark,
            "ran": [
                "received_existing_orchestration",
                "evidence_graph",
                "design_exports",
                "checksum_sealing",
            ],
            "scientific_fits_ran": False if dry_run else None,
            "raw_preprocessing_ran": False if dry_run else None,
            "native_result_scope": "not_executed" if dry_run else "private_receipts_not_embedded",
            "branches": {
                "fresh_qc": "requires_separate_adjudication_and_candidate_receiving",
                "benchmark": "replays_separately_retained_admitted_M_and_design_candidates",
            },
        },
    )
    ep.require(source_identity(root) == source, "source changed during receiving")
    return finish_manifest(
        output,
        {
            "run_id": run_id,
            "mode": "dry-run" if dry_run else "private-status",
            "status": "completed_with_holds",
            "input_inventory_sha256": frozen["catalogue"]["sha256"],
            "graph_revision": frozen["evidence_graph"]["graph_revision"],
            "study_definitions_sha256": file_pin(output, "study-definitions.json")["sha256"],
            "code": source,
            "studies": studies,
            "scientific_admission": False,
            "orchestration": {
                "freeze_id": frozen["freeze_id"],
                "source_revision": frozen["source_revision"],
                "mode": summary["mode"],
            },
            "publication": {
                "status": "staged_for_review",
                "destination": ep.HUB_REPOSITORY,
                "publisher": "tools/hf-release/publisher.py",
                "uploaded": False,
            },
        },
        projection_root=root,
    )


def build_index(runs: list[Path], output: Path, *, private_root: Path | None = None) -> Record:
    """Replace only a derived index; run directories and manifests stay immutable."""
    import kabuki_replay_outputs

    rows: dict[str, Record] = {}
    output = output.absolute()
    ep.require(output.resolve() == output, "linked summary index")
    if private_root is not None:
        kabuki_replay_outputs.require_private_path(private_root, output)
    for folder in runs:
        folder = folder.absolute()
        ep.require(
            not output.is_relative_to(folder), "summary index must be outside immutable runs"
        )
        candidate, _ = read_json(ep.regular(folder, "output-manifest.json"))
        ep.require(
            candidate.get("mode") != "private-replay" or private_root is not None,
            "private replay requires an explicitly private summary index",
        )
        if private_root is not None:
            kabuki_replay_outputs.require_private_path(private_root, folder)
        manifest = verify_run(folder, private_root=private_root)
        pin = file_pin(folder, "output-manifest.json")
        row: Record = {
            "run_id": manifest["run_id"],
            "manifest_sha256": pin["sha256"],
            "manifest_path": os.path.relpath(folder / pin["path"], output.parent),
            "graph_revision": manifest["graph_revision"],
            "status": manifest["status"],
            "eligible_studies": [],
            "held_or_failed_studies": len(manifest["studies"]),
        }
        if manifest["mode"] == "private-replay":
            row.update(
                benchmark_result_eligible=manifest["benchmark_result_eligible"],
                retained_benchmark_studies=[
                    study["study_id"]
                    for study in manifest["studies"]
                    if study["benchmark_result_eligible"]
                ],
                held_or_failed_studies=sum(
                    study["status"] in {"held", "failed"} for study in manifest["studies"]
                ),
                batch_inference_ineligible_studies=len(manifest["studies"]),
            )
        ep.require(
            row["run_id"] not in rows or rows[row["run_id"]] == row,
            "conflicting immutable run identity",
        )
        rows[row["run_id"]] = row
    value = {
        "schema_version": 1,
        "record_type": "rare_disease_batch_index",
        "scope": (
            "private retained benchmark index; no cross-disease admission"
            if private_root is not None
            else "derived locator index; held runs cannot supply inference inputs"
        ),
        "runs": [rows[key] for key in sorted(rows)],
    }
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        candidate = Path(temporary) / "index.json"
        if private_root is not None:
            import cohort_native_qc

            cohort_native_qc.private_json(candidate, value)
        else:
            ep.write_json(candidate, value)
        candidate.replace(output)
    return value


def stage_approved(run_dir: Path, approval_path: Path, output: Path) -> Record:
    """Create the existing publisher's allowlist, never upload or assume approval."""
    candidate, _ = read_json(ep.regular(run_dir, "output-manifest.json"))
    ep.require(
        candidate.get("mode") != "private-replay",
        "private replay outputs cannot enter the public release allowlist",
    )
    manifest = verify_run(run_dir)
    approval, _ = read_json(approval_path)
    ep.require(
        approval.get("repo_id") == ep.HUB_REPOSITORY
        and approval.get("status") == "approved_exact_deliverables",
        "release review missing",
    )
    pin = file_pin(run_dir, "output-manifest.json")
    ep.require(approval.get("run_manifest_sha256") == pin["sha256"], "reviewed run changed")
    by_path = {row["path"]: row for row in [*manifest["objects"], pin]}
    selected: set[str] = set()
    objects: list[Record] = []
    for row in approval["files"]:
        name = ep.relative(row["path"])
        ep.require(
            name in by_path and name not in selected and row["sha256"] == by_path[name]["sha256"],
            "unreviewed or duplicate deliverable",
        )
        ep.require(
            isinstance(row["redistribution_basis"], str)
            and bool(row["redistribution_basis"].strip()),
            "release rights missing",
        )
        selected.add(name)
        objects.append(
            {
                "kind": "metadata",
                "source_path": name,
                "path_in_repo": f"releases/rd-{pin['sha256'][:32]}/artifacts/{name}",
                "size_bytes": by_path[name]["size_bytes"],
                "sha256": row["sha256"],
                "redistribution_basis": row["redistribution_basis"],
            }
        )
    ep.require(bool(objects), "no approved deliverables")
    ep.require(output.resolve() == output.absolute(), "linked release proposal")
    ep.require(
        not output.absolute().is_relative_to(run_dir.absolute()),
        "release proposal must be outside immutable run",
    )
    release = {
        "schema_version": 1,
        "repo_id": ep.HUB_REPOSITORY,
        "release_id": "rd-" + pin["sha256"][:32],
        "objects": objects,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    ep.write_json(output, release)
    return release


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    execute = commands.add_parser("dry-run")
    execute.add_argument("--inventory", type=Path, required=True)
    execute.add_argument("--expected-sha256", required=True)
    execute.add_argument("--out", type=Path, required=True)
    execute.add_argument("--run-id", required=True)
    finalize = commands.add_parser("finalize")
    finalize.add_argument("--run", type=Path, required=True)
    finalize.add_argument("--run-id", required=True)
    verify = commands.add_parser("verify")
    verify.add_argument("--run", type=Path, required=True)
    verify.add_argument("--private-root", type=Path)
    index = commands.add_parser("index")
    index.add_argument("--run", type=Path, action="append", required=True)
    index.add_argument("--output", type=Path, required=True)
    index.add_argument("--private-root", type=Path)
    stage = commands.add_parser("stage-approved")
    stage.add_argument("--run", type=Path, required=True)
    stage.add_argument("--approval", type=Path, required=True)
    stage.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "dry-run":
        result = run(ROOT, args.inventory, args.expected_sha256, args.out, args.run_id)
    elif args.command == "finalize":
        result = finalize_orchestration(ROOT, args.run, args.run_id)
    elif args.command == "verify":
        result = verify_run(args.run, private_root=args.private_root)
    elif args.command == "index":
        result = build_index(args.run, args.output, private_root=args.private_root)
    else:
        result = stage_approved(args.run, args.approval, args.output)
    print(
        ep.canonical({"command": args.command, "status": result.get("status", "verified")}).decode()
    )


if __name__ == "__main__":
    main()
