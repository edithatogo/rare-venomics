"""Bind the reviewed catalogue to the shared typed evidence graph and designs.

The upstream study_evidence_graph, study_graph_sources and study_design modules
own graph validation, source projection and design diagnostics. This adapter
only joins catalogue evidence and preserves the existing orchestration API.
Its version 2 envelope does not reinterpret historical version 1 run artifacts.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, cast

import experiment_pipeline as ep
import study_evidence_graph as core
import study_graph_sources as sources
from study_design import build_design

Record = dict[str, Any]
ROOT = Path(__file__).resolve().parents[1]
CANONICAL_STAGES = ("E0", "E2", "E3", "E4", "E5", "E6")
CORE_IDENTITY = "study_evidence_graph/v1"


def _hash(value: object) -> str:
    return ep.digest(ep.canonical(value))


def _same_json(left: object, right: object) -> bool:
    """Reject both shape drift and equal-valued substitutions such as True for 1."""
    return left == right and ep.canonical(left) == ep.canonical(right)


def _public_graph(root: Path) -> core.ValidatedGraph:
    return core.validate_graph(sources.build_public_graph(root), root)


def provenance_paths(root: Path = ROOT) -> tuple[str, ...]:
    """Validate the shared source projection and return its exact input paths."""
    graph = _public_graph(root)
    return tuple(sorted(item["path"] for item in graph.document["evidence"]))


def _catalogue_bindings(inventory: Record, graph: core.ValidatedGraph) -> Record:
    """Join byte identities across immutable revisions, retaining local holds."""
    ep.require(
        type(inventory.get("schema_version")) is int
        and inventory["schema_version"] == 1
        and inventory.get("record_type") == "methylation_catalogue_reconciliation",
        "unsupported reviewed catalogue",
    )
    ep.sha(inventory["source_revision"], 40)
    hub = inventory["hub"]
    ep.require(hub["repo_id"] == ep.HUB_REPOSITORY, "unapproved Hub repository")
    ep.sha(hub["revision"], 40)
    entries: dict[str, Record] = {}
    objects: dict[tuple[str, str], Record] = {}
    for entry in inventory["accessions"]:
        accession = ep.identifier(entry["accession"])
        ep.require(accession not in entries, "duplicate inventory accession")
        entries[accession] = entry
        for item in entry["files"]:
            ep.require(
                item.get("accession", accession) == accession
                and item.get("repo_id", hub["repo_id"]) == hub["repo_id"],
                "catalogue object identity differs from its accession or approved repository",
            )
            path = ep.relative(item["path_in_repo"])
            key = accession, path
            ep.require(key not in objects, "duplicate catalogue object")
            ep.sha(item["hub_revision"], 40)
            ep.sha(item["sha256"])
            ep.require(
                type(item["size_bytes"]) is int and item["size_bytes"] > 0,
                "invalid catalogue object size",
            )
            objects[key] = {**item, "accession": accession, "repo_id": hub["repo_id"]}
    links: list[Record] = []
    cohort_reasons: dict[str, set[str]] = {}
    used: set[tuple[str, str]] = set()
    for node in graph.nodes.values():
        if node["kind"] != "cohort":
            continue
        accession = node["attrs"]["accession"]
        entry = entries.get(accession, {})
        reasons: set[str] = set()
        assays = [
            graph.nodes[edge["source"]]["attrs"]
            for edge in graph.document["links"]
            if edge["relation"] == "in_cohort" and edge["target"] == node["id"]
        ]
        expected_measurements = {row["measurement"] for row in assays}
        declared = entry.get("assay", {})
        modality = {"DNA_methylation": "DNA_methylation", "expression": "RNA_expression"}.get(
            declared.get("modality")
        )
        if {modality} != expected_measurements:
            reasons.add("catalogue_source_measurement_differs")
        if declared.get("platform_accessions") != sorted({row["platform"] for row in assays}):
            reasons.add("catalogue_source_platform_differs")
        rights = entry.get("rights", {})
        if (
            rights.get("research_use_status") != "owner_confirmed_registered_scope"
            or rights.get("access_status") != "public_ungated_hub_snapshot"
        ):
            reasons.add("catalogue_rights_or_access_held")
        for edge in graph.outgoing.get(node["id"], []):
            if edge["relation"] != "cohort_file" or edge["status"] != "confirmed":
                continue
            file = graph.nodes[edge["target"]]["attrs"]
            if file["role"] not in core.DATA_ROLES:
                continue
            key = accession, file["path"]
            item = objects.get(key)
            why: list[str] = []
            if item is None:
                why.append("catalogue_object_missing")
            else:
                used.add(key)
                if any(item[field] != file[field] for field in ("sha256", "size_bytes")):
                    why.append("catalogue_object_bytes_differ")
                expected_class = "raw" if file["role"] == "raw_archive" else "processed"
                if item.get("artifact_class") != expected_class:
                    why.append("catalogue_object_class_differs")
                if item.get("redistribution_basis") != file["redistribution_basis"]:
                    why.append("catalogue_object_rights_differ")
                verification = item.get("verification", {})
                if (
                    item.get("presence") != "present"
                    or verification.get("tier") != "immutable_LFS_metadata_hash_and_size"
                    or verification.get("intake_action") != "skip_exact"
                ):
                    why.append("catalogue_object_not_verified")
            reasons.update(why)
            links.append(
                {
                    "accession": accession,
                    "file_node_id": edge["target"],
                    "path_in_repo": file["path"],
                    "graph_hub_revision": file["revision"],
                    "catalogue_hub_revision": None if item is None else item["hub_revision"],
                    "status": "held" if why else "same_immutable_content",
                    "reasons": why,
                }
            )
        cohort_reasons[accession] = reasons
    return {
        "objects": [objects[key] for key in sorted(objects)],
        "links": sorted(links, key=ep.canonical),
        "cohorts": {
            accession: {
                "status": "held" if reasons else "verified_source_binding",
                "reasons": sorted(reasons),
                "scientific_admission": False,
            }
            for accession, reasons in sorted(cohort_reasons.items())
        },
        "catalogue_only": [
            {"accession": accession, "path_in_repo": path, "status": "context_only"}
            for accession, path in sorted(objects.keys() - used)
        ],
        "scientific_admission": False,
    }


def build_graph(
    inventory: Record,
    sample_manifest: Record | None = None,
    *,
    inventory_sha256: str,
    sample_manifest_sha256: str | None = None,
    root: Path = ROOT,
) -> Record:
    """Bind one upstream public graph and all reviewed catalogue file records.

    The flat sample declaration interface is retained only to reject legacy
    input explicitly. Private typed graphs use the existing guarded upstream
    route, whose classification never grants scientific admission.
    """
    ep.sha(inventory_sha256)
    ep.require(
        sample_manifest is None and sample_manifest_sha256 is None,
        "legacy flat sample declarations are not accepted; use the reviewed typed graph route",
    )
    graph = _public_graph(root)
    result: Record = {
        "schema_version": 2,
        "record_type": "rare_disease_evidence_graph",
        "core_implementation": CORE_IDENTITY,
        "scope": "public_catalogue_binding",
        "source_revision": inventory["source_revision"],
        "inventory_sha256": inventory_sha256,
        "inventory_content_sha256": _hash(inventory),
        "catalogue_inventory": inventory,
        "projection_plan_sha256": ep.digest(ep.regular(root, sources.PLAN).read_bytes()),
        "typed_graph": graph.document,
        "typed_graph_sha256": _hash(graph.document),
        "catalogue_bindings": _catalogue_bindings(inventory, graph),
        "samples": [],
        "scientific_admission": False,
    }
    result["graph_revision"] = _hash(result)
    return result


def validate_graph(graph: Record, root: Path = ROOT) -> core.ValidatedGraph:
    """Reject legacy envelopes, changed sources and altered graph snapshots.

    Reconstruct joins from the retained inventory content. The run receiver
    separately checks both the original inventory byte hash and canonical hash
    against input-inventory.json; parsed JSON cannot reproduce original spacing.
    """
    ep.require(
        type(graph.get("schema_version")) is int and graph["schema_version"] == 2,
        "legacy or unsupported graph envelope; use its recorded verifier version",
    )
    ep.require(
        graph.get("record_type") == "rare_disease_evidence_graph"
        and graph.get("core_implementation") == CORE_IDENTITY,
        "wrong graph implementation",
    )
    ep.require(
        graph.get("scientific_admission") is False
        and graph.get("scope") == "public_catalogue_binding"
        and graph.get("samples") == [],
        "public projection must omit private sample rows and admission",
    )
    ep.require(
        _hash({key: value for key, value in graph.items() if key != "graph_revision"})
        == ep.sha(graph["graph_revision"]),
        "graph revision differs",
    )
    ep.sha(graph["inventory_sha256"])
    ep.sha(graph["inventory_content_sha256"])
    checked = _public_graph(root)
    inventory = graph["catalogue_inventory"]
    ep.require(
        _hash(inventory) == graph["inventory_content_sha256"]
        and inventory["source_revision"] == graph["source_revision"],
        "catalogue inventory content or source revision differs",
    )
    ep.require(
        _same_json(graph["catalogue_bindings"], _catalogue_bindings(inventory, checked)),
        "catalogue bindings differ from retained inventory",
    )
    ep.require(
        graph["typed_graph"] == checked.document
        and _hash(graph["typed_graph"]) == graph["typed_graph_sha256"] == _hash(checked.document)
        and graph["projection_plan_sha256"]
        == ep.digest(ep.regular(root, sources.PLAN).read_bytes()),
        "typed graph source projection differs",
    )
    return checked


def study_definitions(root: Path = ROOT) -> Record:
    """Group the shared projections under the unchanged canonical Conductor IDs."""
    loaded_config, raw = ep.load(ep.regular(root, "research/experiments/pipeline.json"))
    loaded_plan, plan_raw = ep.load(ep.regular(root, sources.PLAN))
    config, plan = cast(Record, loaded_config), cast(Record, loaded_plan)
    ep.require(
        type(plan.get("schema_version")) is int and plan["schema_version"] == 1,
        "unsupported projection plan",
    )
    projections: dict[str, list[Record]] = {stage: [] for stage in CANONICAL_STAGES}
    seen: set[str] = set()
    for spec in plan["studies"]:
        identity = ep.identifier(spec["id"])
        stage_id = identity.split(".")[0]
        ep.require(
            identity not in seen and stage_id in projections and stage_id != "E0",
            "unknown or duplicated canonical projection",
        )
        seen.add(identity)
        projections[stage_id].append(spec)
    stages: list[Record] = []
    for stage in config["stages"]:
        if stage["id"] not in CANONICAL_STAGES:
            continue
        value: Record = dict(stage)
        protocol = ep.regular(root, stage["parameters"]["protocol"])
        value["source"] = {
            "pipeline_path": "research/experiments/pipeline.json",
            "pipeline_sha256": ep.digest(raw),
            "protocol_path": stage["parameters"]["protocol"],
            "protocol_sha256": ep.digest(protocol.read_bytes()),
            "projection_plan_path": sources.PLAN,
            "projection_plan_sha256": ep.digest(plan_raw),
            "projection_source_revision": ep.sha(plan["source_revision"], 40),
        }
        value["projections"] = projections[stage["id"]]
        value["definition_sha256"] = _hash(value)
        stages.append(value)
    ep.require(
        {stage["id"] for stage in stages} == set(CANONICAL_STAGES), "canonical stages missing"
    )
    ep.require(len(stages) == len(CANONICAL_STAGES), "duplicate canonical stage")
    return {
        "schema_version": 1,
        "stages": stages,
        "requested_sequence": [
            {"track_id": "T02", "stage_ids": ["E2", "E3"]},
            {"track_id": "T03", "stage_ids": ["E4"]},
            {"track_id": "T04", "stage_ids": ["E5"]},
        ],
        "prerequisite_stage_ids": ["E0"],
        "optional_stage_ids": ["E6"],
        "sequence_provenance": {
            "status": "owner_confirmed_canonical_sequence",
            "confirmed_at": "2026-12-18T06:26:26Z",
            "source": "owner_clarification",
            "numbered_aliases_created": False,
        },
        "publication_bundles": {
            "P1": {"required": ["E0", "E2", "E3"], "optional": ["E1"]},
            "P1_extended": {"required": ["E0", "E2", "E3", "E4"], "optional": ["E1"]},
            "P2_conditional": {"required": ["E4", "E5"], "optional": ["E6"]},
        },
        "publication_plan_source": {
            "path": "research/experiment-publication-plan.md",
            "sha256": ep.digest(
                ep.regular(root, "research/experiment-publication-plan.md").read_bytes()
            ),
        },
    }


def project_rows(graph: core.ValidatedGraph, spec: Record, stage_id: str) -> list[Record]:
    """Use the shared projector and repeat detector in the registered E3 scope.

    Same-platform replication is checked against discovery. Conditional EPIC
    is checked against both preceding cohorts. An unused optional cohort never
    participates in discovery or primary replication's independence check.
    """
    rows = core.project_study(graph, spec)
    if stage_id != "E3":
        return rows
    scope = set(spec["cohort_ids"]) | {"cohort.GSE97362"}
    if "cohort.GSE218186" in scope:
        scope.add("cohort.GSE116300")
    scope &= graph.nodes.keys()
    comparison = core.project_study(graph, {**spec, "cohort_ids": sorted(scope)})
    result = build_design(comparison, spec)
    repeated = {
        item["assay_id"]: [reason for reason in item["reasons"] if reason.startswith("repeated_")]
        for item in result["exclusions"]
    }
    return [
        {**row, "reasons": sorted({*row["reasons"], *repeated.get(row["assay_id"], [])})}
        for row in rows
    ]


def prepare_study(graph: Record, definition: Record, root: Path = ROOT) -> Record:
    """Adapt shared projection diagnostics to the existing per-stage output API."""
    checked = validate_graph(graph, root)
    return _prepare_study(graph, definition, checked, study_definitions(root))


def prepare_studies(graph: Record, definitions: Record, root: Path = ROOT) -> Record:
    """Share one validated public projection only within this complete catalogue visit."""
    checked = validate_graph(graph, root)
    revision = graph["graph_revision"]
    canonical = study_definitions(root)
    expected = _hash(canonical)
    ep.require(_hash(definitions) == expected, "study definitions differ from canonical inputs")
    designs = {
        stage["id"]: _prepare_study(graph, stage, checked, canonical)
        for stage in definitions["stages"]
    }
    # Detect changed inputs or shared in-memory indexes before returning any design.
    fresh = validate_graph(graph, root)
    ep.require(
        graph["graph_revision"] == revision
        and _same_json(
            (checked.document, checked.nodes, checked.outgoing),
            (fresh.document, fresh.nodes, fresh.outgoing),
        ),
        "public graph changed during preparation",
    )
    ep.require(
        _hash(definitions) == expected == _hash(study_definitions(root)),
        "study definitions changed during preparation",
    )
    return designs


def _prepare_study(
    graph: Record, definition: Record, checked: core.ValidatedGraph, canonical: Record
) -> Record:
    stage_id = definition["id"]
    ep.require(stage_id in CANONICAL_STAGES, "unknown canonical study stage")
    ep.require(
        _hash({key: value for key, value in definition.items() if key != "definition_sha256"})
        == definition["definition_sha256"],
        "study definition differs",
    )
    ep.require(
        definition["source"]["projection_plan_sha256"] == graph["projection_plan_sha256"],
        "projection plan binding differs",
    )
    canonical_definition = next(stage for stage in canonical["stages"] if stage["id"] == stage_id)
    ep.require(
        _same_json(definition, canonical_definition),
        "study definition differs from canonical Conductor and projection inputs",
    )
    result: Record = {
        "study_id": stage_id,
        "graph_revision": graph["graph_revision"],
        "definition_sha256": definition["definition_sha256"],
        "status": "held",
        "reasons": ["design_review_does_not_execute_or_admit_science"],
        "eligible_samples": [],
        "exclusions": [],
        "requested_contrasts": [],
        "requested_comparisons": [],
        "designs": [],
        "missing_combinations": [],
        "non_estimable_combinations": [],
        "scientific_admission": False,
        "requires": definition["requires"],
        "requires_milestones": definition["requires_milestones"],
        "existing_hold_reason": definition["hold_reason"],
    }
    exclusions: dict[str, Record] = {}
    for spec in definition["projections"]:
        rows = project_rows(checked, spec, stage_id)
        for row in rows:
            cohort_id = row["cohort_id"]
            if cohort_id is None:
                row["reasons"] = sorted({*row["reasons"], "catalogue_cohort_binding_unresolved"})
                continue
            accession = checked.nodes[cohort_id]["attrs"]["accession"]
            row["reasons"] = sorted(
                {
                    *row["reasons"],
                    *graph["catalogue_bindings"]["cohorts"][accession]["reasons"],
                }
            )
        design = build_design(rows, spec)
        # This route only receives the strict public graph; it cannot export
        # private or newly admitted rows even if an upstream implementation changes.
        ep.require(not design["eligible_rows"], "public catalogue cannot admit study rows")
        result["designs"].append(
            {
                **{
                    key: value
                    for key, value in design.items()
                    if key not in {"eligible_rows", "exclusions"}
                },
                "projection_id": spec["id"],
                "cohort_ids": spec["cohort_ids"],
                "status": "held",
                "row_ids": [],
                "eligible_sample_count": len(design["eligible_rows"]),
                "excluded_or_held_count": len(design["exclusions"]),
            }
        )
        result["requested_contrasts"].extend(
            {"projection_id": spec["id"], **contrast} for contrast in design["contrasts"]
        )
        result["requested_comparisons"].extend(
            {"projection_id": spec["id"], "comparison": comparison}
            for comparison in spec.get("requested_comparisons", [])
        )
        for field in ("missing_combinations", "non_estimable_combinations"):
            result[field].extend({"projection_id": spec["id"], **cell} for cell in design[field])
        by_assay = {row["assay_id"]: row for row in rows}
        for item in design["exclusions"]:
            row = by_assay[item["assay_id"]]
            summary = exclusions.setdefault(
                row["assay_id"],
                {
                    "assay_id": row["assay_id"],
                    "assay_accession": row["assay_accession"],
                    "dataset_accession": None
                    if row["cohort_id"] is None
                    else checked.nodes[row["cohort_id"]]["attrs"]["accession"],
                    "reasons": [],
                    "projection_reasons": {},
                },
            )
            summary["projection_reasons"][spec["id"]] = item["reasons"]
            summary["reasons"] = sorted({*summary["reasons"], *item["reasons"]})
    result["exclusions"] = [exclusions[key] for key in sorted(exclusions)]
    result["reasons"].append("no_eligible_sample_inventory")
    if not definition["projections"]:
        result["reasons"].append("prerequisite_has_no_sample_design_projection")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--samples", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.absolute()
    if args.samples is not None:
        from cohort_native_qc import execution_route

        execution_route()
        ep.require(
            output.resolve() == output and output.is_relative_to(ROOT / "data/silver"),
            "sample graph output must remain under ignored data/silver",
        )
        raise ValueError("legacy flat sample declarations require the reviewed typed graph route")
    inventory, raw = ep.load(args.inventory)
    graph = build_graph(inventory, inventory_sha256=ep.digest(raw))
    from cohort_native_qc import private_json

    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    private_json(output, graph)
    value, _ = ep.load(output)
    validate_graph(value)


if __name__ == "__main__":
    main()
