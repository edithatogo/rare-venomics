"""Build a source-bound rare-disease graph and review study designs without fitting.

The catalogue contains file evidence, not people. Only an explicitly supplied,
permitted local manifest can create person/specimen links. Unknown links remain
unmatched. This adapter reuses the existing exact-rank and Kabuki design code;
it grants no scientific admission and introduces no numerical inference engine.
"""

from __future__ import annotations

import argparse
import itertools
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, cast

import experiment_pipeline as ep
import post_qc_design

Record = dict[str, Any]
ROOT = Path(__file__).resolve().parents[1]
CANONICAL_STAGES = ("E0", "E2", "E3", "E4", "E5", "E6")
SAMPLE_FIELDS = {
    "dataset_accession",
    "assay_accession",
    "participant_id",
    "specimen_id",
    "family_id",
    "link_status",
    "link_evidence_sha256",
    "identity_use_permitted",
    "independence",
    "molecular_eligibility",
    "role",
    "disease",
    "tissue",
    "platform",
    "batch",
    "sex",
    "chip",
    "array_position",
    "partition",
    "file_ids",
    "qc_status",
    "qc_receipt_sha256",
    "research_use_status",
    "admission_receipt_sha256",
    "analysis_admitted",
}
SOURCE_RECRUITMENT_DEFAULTS: Record = {
    "source_recruitment_unit_id": None,
    "source_recruitment_evidence_sha256": None,
    "source_assay_binding_status": "unknown",
    "source_assay_binding_sha256": None,
}


def _hash(value: object) -> str:
    return ep.digest(ep.canonical(value))


def _identifier_or_null(value: object) -> str | None:
    if value is None:
        return None
    result = ep.identifier(value)
    ep.require(
        result.lower() not in {"unknown", "none", "null", "na"}, "unknown identity must be null"
    )
    return result


def _add(nodes: dict[str, Record], node: Record) -> None:
    key = node["id"]
    ep.require(key not in nodes or nodes[key] == node, "conflicting graph node")
    nodes[key] = node


def build_graph(
    inventory: Record,
    sample_manifest: Record | None = None,
    *,
    inventory_sha256: str,
    sample_manifest_sha256: str | None = None,
) -> Record:
    """Bind reviewed inventory bytes and explicit declarations; never infer identities.

    ``inventory_sha256`` identifies the exact frozen reconciliation file. The
    caller verifies those bytes before this function; the graph separately binds
    the parsed content and any local sample manifest. Node/edge order is stable.
    Large measured matrices are represented only by immutable file references.

    Optional source recruitment units are caller-declared identifiers within
    ``identity_namespace``, not participant/specimen identities. Their evidence
    and separately verified source-to-assay bindings support structural review
    without creating private identity links. Omitted fields remain unknown.
    """
    ep.sha(inventory_sha256)
    ep.require(
        (sample_manifest is None) == (sample_manifest_sha256 is None),
        "sample manifest requires its exact byte digest",
    )
    if sample_manifest_sha256 is not None:
        ep.sha(sample_manifest_sha256)
    ep.require(inventory.get("schema_version") == 1, "unsupported inventory schema")
    source_revision = ep.sha(inventory["source_revision"], 40)
    hub = inventory["hub"]
    ep.require(hub["repo_id"] == ep.HUB_REPOSITORY, "unapproved Hub repository")
    ep.sha(hub["revision"], 40)
    nodes: dict[str, Record] = {}
    edges: list[Record] = []
    cohort_files: dict[str, set[str]] = {}
    for entry in inventory["accessions"]:
        accession = ep.identifier(entry["accession"])
        ep.require(accession not in cohort_files, "duplicate inventory accession")
        cohort_files[accession] = set()
        cohort_id, rights_id = f"cohort:{accession}", f"rights:{accession}"
        _add(
            nodes,
            {
                "id": cohort_id,
                "kind": "cohort",
                "accession": accession,
                "conditions": entry["conditions"],
                "assay": entry["assay"],
                "source_catalogue": entry["source_catalogue"],
                "missing_or_held": entry.get("missing_or_held", []),
                "sample_admission_inferred": False,
            },
        )
        _add(nodes, {"id": rights_id, "kind": "rights", "declaration": entry["rights"]})
        edges.append({"source": cohort_id, "relation": "has_rights", "target": rights_id})
        for file in entry["files"]:
            identity = {
                "repo_id": hub["repo_id"],
                "revision": ep.sha(file["hub_revision"], 40),
                "path_in_repo": ep.relative(file["path_in_repo"]),
                "sha256": ep.sha(file["sha256"]),
            }
            file_id = "file:" + _hash(identity)
            _add(
                nodes,
                {
                    "id": file_id,
                    "kind": "file",
                    **identity,
                    "size_bytes": file["size_bytes"],
                    "artifact_class": file["artifact_class"],
                    "presence": file["presence"],
                    "verification": file["verification"],
                },
            )
            cohort_files[accession].add(file_id)
            edges.append(
                {
                    "source": cohort_id,
                    "relation": "references_file",
                    "target": file_id,
                    "release_id": file["release_id"],
                    "release_manifest_path": file["release_manifest_path"],
                    "source_url": file["source_url"],
                }
            )
    samples: list[Record] = []
    seen_assays: set[str] = set()
    if sample_manifest is not None:
        ep.require(sample_manifest.get("schema_version") == 1, "unsupported sample schema")
        namespace = ep.identifier(sample_manifest["identity_namespace"])
        for declaration in sample_manifest["samples"]:
            ep.require(
                SAMPLE_FIELDS <= set(declaration)
                and set(declaration) <= SAMPLE_FIELDS | set(SOURCE_RECRUITMENT_DEFAULTS),
                "incomplete or unknown sample fields",
            )
            row = {**SOURCE_RECRUITMENT_DEFAULTS, **declaration}
            accession = ep.identifier(row["dataset_accession"])
            assay = ep.identifier(row["assay_accession"])
            ep.require(assay not in seen_assays, "duplicate assay across cohort declarations")
            seen_assays.add(assay)
            ep.require(accession in cohort_files, "sample cohort is absent from inventory")
            ep.require(row["link_status"] in {"verified", "uncertain", "unknown"}, "invalid link")
            ep.require(
                row["independence"] in {"verified", "source_reported", "overlap", "unknown"},
                "invalid independence",
            )
            for key in ("identity_use_permitted", "analysis_admitted"):
                ep.require(type(row[key]) is bool, "sample flags must be boolean")
            for key in ("participant_id", "specimen_id", "family_id"):
                row[key] = _identifier_or_null(row[key])
                if row["identity_use_permitted"] is False:
                    row[key] = None
            row["source_recruitment_unit_id"] = _identifier_or_null(
                row["source_recruitment_unit_id"]
            )
            ep.require(
                row["source_assay_binding_status"] in {"verified", "uncertain", "unknown"},
                "invalid source-to-assay binding",
            )
            for key in (
                "link_evidence_sha256",
                "qc_receipt_sha256",
                "admission_receipt_sha256",
                "source_recruitment_evidence_sha256",
                "source_assay_binding_sha256",
            ):
                if row[key] is not None:
                    ep.sha(row[key])
            for key in ("disease", "tissue", "platform", "batch", "sex", "chip", "array_position"):
                ep.require(row[key] is None or isinstance(row[key], str), "invalid sample factor")
            file_ids = [ep.text(value) for value in ep.sequence(row["file_ids"])]
            ep.require(
                len(file_ids) == len(set(file_ids)) and set(file_ids) <= cohort_files[accession],
                "unknown or duplicate sample file",
            )
            assay_id = f"assay:{accession}:{assay}"
            ep.require(assay_id not in nodes, "duplicate sample assay")
            _add(
                nodes,
                {
                    "id": assay_id,
                    "kind": "assay",
                    "accession": assay,
                    "role": row["role"],
                    "disease": row["disease"],
                },
            )
            edges.append(
                {"source": f"cohort:{accession}", "relation": "has_assay", "target": assay_id}
            )
            for file_id in file_ids:
                edges.append({"source": assay_id, "relation": "stored_in", "target": file_id})
            verified_link = (
                row["identity_use_permitted"]
                and row["link_status"] == "verified"
                and row["link_evidence_sha256"] is not None
                and any(
                    row[f"{kind}_id"] is not None for kind in ("participant", "specimen", "family")
                )
            )
            for kind in ("participant", "specimen", "family"):
                value = row[f"{kind}_id"]
                if verified_link and value is not None:
                    node_id = f"{kind}:{namespace}:{value}"
                    _add(nodes, {"id": node_id, "kind": kind})
                    edges.append(
                        {
                            "source": assay_id,
                            "relation": f"has_{kind}",
                            "target": node_id,
                            "certainty": "verified_declaration",
                            "evidence_sha256": row["link_evidence_sha256"],
                        }
                    )
            for kind in ("tissue", "platform", "batch"):
                if row[kind] is not None:
                    node_id = f"{kind}:" + _hash(
                        [accession if kind == "batch" else kind, row[kind]]
                    )
                    _add(nodes, {"id": node_id, "kind": kind, "label": row[kind]})
                    edges.append({"source": assay_id, "relation": f"has_{kind}", "target": node_id})
            qc_id = f"qc:{accession}:{assay}"
            _add(
                nodes,
                {
                    "id": qc_id,
                    "kind": "qc",
                    "status": row["qc_status"],
                    "receipt_sha256": row["qc_receipt_sha256"],
                },
            )
            edges.append({"source": assay_id, "relation": "has_qc", "target": qc_id})
            row["verified_identity_link"] = bool(verified_link)
            row["identity_namespace"] = namespace
            samples.append(row)
    graph: Record = {
        "schema_version": 1,
        "record_type": "rare_disease_evidence_graph",
        "inventory_sha256": inventory_sha256,
        "inventory_content_sha256": _hash(inventory),
        "sample_manifest_sha256": sample_manifest_sha256,
        "sample_manifest_content_sha256": None
        if sample_manifest is None
        else _hash(sample_manifest),
        "source_revision": source_revision,
        "scientific_admission": False,
        "scope": "declared_source_and_design_evidence_only",
        "nodes": [nodes[key] for key in sorted(nodes)],
        "edges": sorted(edges, key=lambda edge: ep.canonical(edge)),
        "samples": sorted(
            samples, key=lambda row: (row["dataset_accession"], row["assay_accession"])
        ),
    }
    graph["graph_revision"] = _hash(graph)
    return graph


def validate_graph(graph: Record) -> None:
    """Reject altered snapshots before generating any design inputs."""
    ep.require(graph.get("record_type") == "rare_disease_evidence_graph", "wrong graph type")
    ep.require(graph.get("scientific_admission") is False, "graph cannot grant admission")
    expected = ep.sha(graph["graph_revision"])
    ep.require(
        _hash({k: v for k, v in graph.items() if k != "graph_revision"}) == expected,
        "graph revision differs",
    )


def eligible_samples(
    graph: Record, *, cohort_scope: set[str] | None = None
) -> tuple[list[Record], list[Record]]:
    """Return structural design candidates and every excluded declaration/reason.

    Source evidence is not independently adjudicated here. Repeats and relatives
    require an explicit selection or a qualified dependence model; this simple
    design adapter does neither and therefore holds all affected observations.
    """
    validate_graph(graph)
    samples = [
        row
        for row in graph["samples"]
        if cohort_scope is None or row["dataset_accession"] in cohort_scope
    ]
    links: dict[tuple[str, str], list[int]] = defaultdict(list)
    reasons: list[set[str]] = [set() for _ in samples]
    file_nodes = {node["id"]: node for node in graph["nodes"] if node["kind"] == "file"}
    for index, row in enumerate(samples):
        identity_complete = (
            row["verified_identity_link"]
            and row["participant_id"] is not None
            and row["specimen_id"] is not None
        )
        recruitment_bound = (
            row.get("source_recruitment_unit_id") is not None
            and row.get("source_recruitment_evidence_sha256") is not None
        )
        source_assay_bound = (
            row.get("source_assay_binding_status") == "verified"
            and row.get("source_assay_binding_sha256") is not None
        )
        needs_source_recruitment = (
            row["independence"] == "source_reported" and not identity_complete
        )
        source_recruitment = (
            row["independence"] == "source_reported"
            and recruitment_bound
            and source_assay_bound
            and row["link_status"] != "uncertain"
        )
        checks = {
            "identity_use_not_permitted": row["identity_use_permitted"] is not True
            and not source_recruitment,
            "uncertain_or_unknown_identity_link": not row["verified_identity_link"]
            and not source_recruitment,
            "participant_unknown": row["participant_id"] is None and not source_recruitment,
            "specimen_unknown": row["specimen_id"] is None and not source_recruitment,
            "source_reported_recruitment_not_bound": needs_source_recruitment
            and not recruitment_bound,
            "source_assay_binding_not_verified": needs_source_recruitment
            and not source_assay_bound,
            "source_assay_binding_uncertain": row.get("source_assay_binding_status") == "uncertain",
            "independence_unresolved": row["independence"] not in {"verified", "source_reported"},
            "role_not_case_or_native_control": row["role"] not in {"case", "control"},
            "required_sample_context_unknown": any(
                row[key] in {None, "", "unknown"} for key in ("disease", "tissue", "platform")
            ),
            "molecular_eligibility_unresolved": not (
                row["molecular_eligibility"] == "eligible"
                or row["role"] == "control"
                and row["molecular_eligibility"] == "not_applicable"
            ),
            "qc_not_passed": row["qc_status"] != "passed" or row["qc_receipt_sha256"] is None,
            "research_use_not_approved": row["research_use_status"] != "approved",
            "sample_admission_not_bound": not row["analysis_admitted"]
            or row["admission_receipt_sha256"] is None,
            "measured_file_not_bound": not row["file_ids"]
            or not any(
                file_nodes[file_id]["artifact_class"] in {"raw", "processed"}
                for file_id in row["file_ids"]
            )
            or any(
                file_nodes[file_id]["presence"] != "present"
                or not isinstance(file_nodes[file_id]["verification"], dict)
                or file_nodes[file_id]["verification"].get("tier")
                != "immutable_LFS_metadata_hash_and_size"
                or file_nodes[file_id]["verification"].get("intake_action") != "skip_exact"
                for file_id in row["file_ids"]
            ),
        }
        reasons[index].update(key for key, failed in checks.items() if failed)
        if row["verified_identity_link"]:
            for kind in ("participant", "specimen", "family"):
                if row[f"{kind}_id"] is not None:
                    links[(kind, row[f"{kind}_id"])].append(index)
        if row.get("source_recruitment_unit_id") is not None:
            links[("source_recruitment_unit", row["source_recruitment_unit_id"])].append(index)
    for (kind, _), indices in links.items():
        if len(indices) > 1:
            for index in indices:
                reasons[index].add(f"repeated_{kind}_requires_selection_or_model")
    eligible: list[Record] = []
    excluded: list[Record] = []
    for row, held in zip(samples, reasons, strict=True):
        if held:
            excluded.append(
                {
                    "dataset_accession": row["dataset_accession"],
                    "assay_accession": row["assay_accession"],
                    "reasons": sorted(held),
                }
            )
        else:
            eligible.append(row)
    return eligible, excluded


def audit_design(rows: list[Record], spec: Record) -> Record:
    """Audit an explicitly requested categorical design using exact rational rank.

    This is a design check, not a contrast specification or a fit. The caller
    supplies the complete group levels, nuisance factors and zero-sum contrasts.
    Missing combinations are reported, never filled with invented observations.
    """
    group = ep.identifier(spec["group_factor"])
    levels = [ep.text(value) for value in ep.sequence(spec["group_levels"])]
    ep.require(
        len(levels) > 1 and len(levels) == len(set(levels)),
        "at least two unique group levels required",
    )
    factors = ep.strings(spec["covariates"])
    ep.require(group not in factors, "group cannot also be a covariate")
    min_df = spec["min_residual_df"]
    ep.require(type(min_df) is int and min_df > 0, "positive residual df required")
    for kind in ("participant", "specimen", "family", "source_recruitment_unit"):
        values = [row.get(f"{kind}_id") for row in rows if row.get(f"{kind}_id") is not None]
        ep.require(len(values) == len(set(values)), f"repeated_{kind}_requires_selection_or_model")
    for row in rows:
        ep.require(row[group] in levels, "undeclared group")
        ep.require(
            all(
                isinstance(row[factor], str)
                and row[factor]
                and row[factor].lower() not in {"unknown", "none", "null", "na", "n/a", "?"}
                for factor in factors
            ),
            "missing design covariate",
        )
    observed: dict[str, list[str]] = {
        factor: sorted({row[factor] for row in rows}) for factor in factors
    }
    terms = [(group, level) for level in levels[1:]] + [
        (factor, level) for factor in factors for level in observed[factor][1:]
    ]
    columns = ["intercept", *(f"{factor}={level}" for factor, level in terms)]
    matrix = [[1, *(int(row[factor] == level) for factor, level in terms)] for row in rows]
    matrix_rank = post_qc_design.rank(matrix)
    contrasts: list[Record] = []
    for contrast in spec["contrasts"]:
        weights = contrast["weights"]
        ep.require(
            set(weights) == set(levels)
            and all(type(v) is int for v in weights.values())
            and sum(weights.values()) == 0
            and any(weights.values()),
            "invalid contrast weights",
        )
        vector = [
            0,
            *(weights[level] for level in levels[1:]),
            *([0] * (len(columns) - len(levels))),
        ]
        contrasts.append(
            {
                "id": ep.identifier(contrast["id"]),
                "weights": weights,
                "vector": vector,
                "estimable": bool(rows) and post_qc_design.rank([*matrix, vector]) == matrix_rank,
            }
        )
    ep.require(bool(contrasts), "at least one explicit contrast required")
    factor_names = [group, *factors]
    ep.require(
        len(levels) * math.prod(len(observed[f]) for f in factors) <= ep.MAX_CELLS,
        "factor combination audit exceeds bound",
    )
    combinations = itertools.product(levels, *(observed[f] for f in factors))
    counts: dict[tuple[str, ...], int] = defaultdict(int)
    for row in rows:
        counts[tuple(row[factor] for factor in factor_names)] += 1
    missing = [
        dict(zip(factor_names, cell, strict=True)) for cell in combinations if not counts[cell]
    ]
    reasons: list[str] = []
    if matrix_rank != len(columns):
        reasons.append("rank_deficient_design")
    if not all(contrast["estimable"] for contrast in contrasts):
        reasons.append("requested_contrast_not_estimable")
    if len(rows) - matrix_rank < min_df:
        reasons.append("insufficient_residual_degrees_of_freedom")
    return {
        "status": "held" if reasons else "ready_for_design_review",
        "reasons": reasons,
        "columns": columns,
        "matrix": matrix,
        "rank": matrix_rank,
        "residual_df": len(rows) - matrix_rank,
        "contrasts": contrasts,
        "factor_levels": {group: levels, **observed},
        "missing_combinations": missing,
        "scientific_admission": False,
    }


def study_definitions(root: Path = ROOT) -> Record:
    """Read existing canonical stages; do not create numbered study boundaries."""
    path = ep.regular(root, "research/experiments/pipeline.json")
    loaded, raw = ep.load(path)
    config = cast(Record, loaded)
    stages: list[Record] = []
    for stage in config["stages"]:
        if stage["id"] in CANONICAL_STAGES:
            value: Record = dict(stage)
            protocol = ep.regular(root, stage["parameters"]["protocol"])
            value["source"] = {
                "pipeline_path": "research/experiments/pipeline.json",
                "pipeline_sha256": ep.digest(raw),
                "protocol_path": stage["parameters"]["protocol"],
                "protocol_sha256": ep.digest(protocol.read_bytes()),
            }
            value["definition_sha256"] = _hash(value)
            stages.append(value)
    ep.require(
        {stage["id"] for stage in stages} == set(CANONICAL_STAGES), "canonical stages missing"
    )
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


def prepare_study(graph: Record, definition: Record) -> Record:
    """Generate review inputs for canonical stages, preserving unsupported designs."""
    stage_id = definition["id"]
    ep.require(stage_id in CANONICAL_STAGES, "unknown canonical study stage")
    ep.require(
        _hash({k: v for k, v in definition.items() if k != "definition_sha256"})
        == definition["definition_sha256"],
        "study definition differs",
    )
    result: Record = {
        "study_id": stage_id,
        "graph_revision": graph["graph_revision"],
        "definition_sha256": definition["definition_sha256"],
        "status": "held",
        "reasons": [],
        "eligible_samples": [],
        "exclusions": [],
        "requested_contrasts": [],
        "designs": [],
        "missing_combinations": [],
        "scientific_admission": False,
        "requires": definition["requires"],
        "requires_milestones": definition["requires_milestones"],
        "existing_hold_reason": definition["hold_reason"],
    }
    parameters = definition["parameters"]
    if stage_id == "E2":
        cohorts = [parameters["cohort"]]
    elif stage_id == "E3":
        cohorts = list(parameters["study_designs"])
    elif stage_id == "E4":
        cohorts = [parameters["primary_source"], parameters["corroboration_candidate"]]
    elif stage_id == "E6":
        cohorts = [value for pair in parameters["candidate_pairs"] for value in pair]
    else:
        cohorts = parameters.get("candidate_accessions", [])
    eligible: list[Record] = []
    exclusions: list[Record] = []
    if stage_id == "E3":
        # Each prospective transfer compares its target with discovery. An
        # unused optional target cannot invalidate a different comparison.
        for cohort in cohorts:
            comparison_scope = {"GSE97362", cohort}
            if cohort == "GSE218186":
                comparison_scope.add("GSE116300")
            accepted, held = eligible_samples(graph, cohort_scope=comparison_scope)
            eligible.extend(row for row in accepted if row["dataset_accession"] == cohort)
            exclusions.extend(row for row in held if row["dataset_accession"] == cohort)
    else:
        eligible, exclusions = eligible_samples(graph, cohort_scope=set(cohorts))
    result["eligible_samples"] = [row for row in eligible if row["dataset_accession"] in cohorts]
    result["exclusions"] = [row for row in exclusions if row["dataset_accession"] in cohorts]
    if not result["eligible_samples"]:
        result["reasons"].append("no_eligible_sample_inventory")
    if stage_id not in {"E2", "E3"}:
        result["reasons"].append("frozen_executable_design_not_registered_for_this_adapter")
        result["requested_contrasts"] = [parameters.get("comparison", parameters.get("estimand"))]
        return result
    for cohort in cohorts:
        rows = [row for row in result["eligible_samples"] if row["dataset_accession"] == cohort]
        columns = (
            parameters["primary_design"]
            if stage_id == "E2"
            else parameters["study_designs"][cohort]
        )
        contrast: Record = {
            "id": "case_minus_native_control",
            "weights": {"control": -1, "case": 1},
        }
        result["requested_contrasts"].append({"cohort_id": cohort, **contrast})
        if not rows:
            result["designs"].append(
                {
                    "cohort_id": cohort,
                    "status": "held",
                    "reasons": ["no_eligible_samples"],
                    "columns": columns,
                    "matrix": [],
                    "row_ids": [],
                }
            )
            continue
        # The frozen sex/chip primary is within one blood-array context. It
        # cannot absorb a new platform/tissue factor by silently omitting it.
        expected_platform = {
            "GSE97362": "GPL13534",
            "GSE116300": "GPL13534",
            "GSE218186": "GPL21145",
        }.get(cohort)
        catalogue = next(node for node in graph["nodes"] if node["id"] == f"cohort:{cohort}")
        context_reasons: list[str] = []
        if catalogue["assay"].get("modality") != "DNA_methylation":
            context_reasons.append("source_modality_not_DNA_methylation")
        if expected_platform is None or catalogue["assay"].get("platform_accessions") != [
            expected_platform
        ]:
            context_reasons.append("source_platform_not_unambiguously_qualified")
        if any(row["platform"] != expected_platform for row in rows):
            context_reasons.append("platform_differs_from_frozen_source")
        if len({row["platform"] for row in rows}) > 1:
            context_reasons.append("mixed_platform_requires_separate_qualification")
        if any(row["tissue"] != "whole_blood" for row in rows):
            context_reasons.append("tissue_differs_from_frozen_blood_context")
        if any(row["role"] == "case" and row["disease"] != "Kabuki" for row in rows):
            context_reasons.append("case_disease_differs_from_frozen_Kabuki_subset")
        if any(row["role"] == "control" and row["disease"] != "control" for row in rows):
            context_reasons.append("control_disease_differs_from_native_control_definition")
        if "sex" in columns and any(row["sex"] not in {"f", "m"} for row in rows):
            context_reasons.append("source_sex_covariate_unresolved")
        if any(
            row["partition"] != ("discovery" if stage_id == "E2" else "replication") for row in rows
        ):
            context_reasons.append("sample_partition_differs_from_frozen_design")
        if context_reasons:
            result["designs"].append(
                {
                    "cohort_id": cohort,
                    "status": "held",
                    "reasons": context_reasons,
                    "columns": columns,
                    "matrix": [],
                    "row_ids": [],
                }
            )
            result["exclusions"].extend(
                {
                    "dataset_accession": cohort,
                    "assay_accession": row["assay_accession"],
                    "reasons": context_reasons,
                }
                for row in rows
            )
            result["eligible_samples"] = [
                row for row in result["eligible_samples"] if row["dataset_accession"] != cohort
            ]
            continue
        spec: Record = {
            "group_factor": "role",
            "group_levels": ["control", "case"],
            "covariates": [column for column in columns if column not in {"intercept", "case"}],
            "min_residual_df": 5,
            "contrasts": [contrast],
        }
        design: Record
        try:
            design = audit_design(rows, spec)
        except ValueError as error:
            design = {"status": "held", "reasons": [str(error)], "columns": columns, "matrix": []}
        design.update(
            cohort_id=cohort,
            row_ids=[row["assay_accession"] for row in rows] if design["matrix"] else [],
        )
        result["designs"].append(design)
        result["missing_combinations"].extend(
            {"cohort_id": cohort, **cell} for cell in design.get("missing_combinations", [])
        )
    result["reasons"].append("design_review_does_not_execute_or_admit_science")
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
    inventory, raw = ep.load(args.inventory)
    manifest, manifest_bytes = (None, None) if args.samples is None else ep.load(args.samples)
    graph = build_graph(
        inventory,
        manifest,
        inventory_sha256=ep.digest(raw),
        sample_manifest_sha256=None if manifest_bytes is None else ep.digest(manifest_bytes),
    )
    from cohort_native_qc import private_json

    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    private_json(output, graph)
    value, _ = ep.load(output)
    validate_graph(value)


if __name__ == "__main__":
    main()
