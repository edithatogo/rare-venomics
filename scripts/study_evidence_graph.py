"""Versioned metadata graphs and design diagnostics; never scientific admission.

Identity links are reviewed assertions, not reidentification. Public catalogue
metadata cannot supply private diagnoses or biological units. Large assay
matrices stay in their immutable files and are never opened by this consumer.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from cohort_m_receive import private_stream
from cohort_native_qc import execution_route, private_json
from experiment_pipeline import (
    canonical,
    digest,
    identifier,
    load,
    mapping,
    regular,
    reject_constant,
    relative,
    require,
    sha,
    unique,
)
from study_design import build_design

Record = dict[str, Any]
MAX_NODES = 10000
MAX_LINKS = 50000
MAX_EVIDENCE = 256
MAX_EVIDENCE_BYTES = 8 * 1024 * 1024
KINDS = {"cohort", "assay", "file", "participant", "family", "specimen", "biological_unit"}
RELATIONS = {
    "in_cohort": ("assay", "cohort"),
    "measured_from": ("assay", "specimen"),
    "from_participant": ("specimen", "participant"),
    "in_family": ("participant", "family"),
    "independent_unit": ("assay", "biological_unit"),
    "data_file": ("assay", "file"),
    "cohort_file": ("cohort", "file"),
}
IDENTITY_RELATIONS = {"measured_from", "from_participant", "in_family", "independent_unit"}
COHORT_FIELDS = {
    "accession",
    "disease_context",
    "admission_status",
    "admission_scope",
    "approved_studies",
    "row_status",
    "rights",
    "notes",
}
ASSAY_FIELDS = {
    "assay_accession",
    "measurement",
    "disease",
    "tissue",
    "platform",
    "batch",
    "qc_status",
    "molecular_eligible",
    "covariates",
    "catalogue_tissue_literal",
}
FILE_FIELDS = {
    "repo_id",
    "revision",
    "path",
    "sha256",
    "size_bytes",
    "role",
    "release_id",
    "manifest_evidence",
    "publication_evidence",
    "redistribution_basis",
    "access",
}
DATA_ROLES = {"raw_archive", "processed_source", "assay_data"}
IDENTITY_FIELDS = {"namespace", "linkage_evidence_basis"}
UNIT_FIELDS = {"basis", "approved_studies", "linkage_evidence_basis"}
STUDY_COLUMNS = [
    "assay_id",
    "assay_accession",
    "cohort_id",
    "measurement",
    "disease",
    "tissue",
    "platform",
    "batch",
    "qc_status",
    "research_use",
    "source_access",
    "file_node_ids",
    "independent_unit",
    "unit_basis",
    "participant_id",
    "specimen_id",
    "family_id",
]
ROOT = Path(__file__).resolve().parents[1]
PLAN = "research/study-evidence/studies.json"
CODE_PATHS = (
    "scripts/study_evidence_graph.py",
    "scripts/study_design.py",
    "scripts/study_graph_sources.py",
    "scripts/post_qc_design.py",
    "scripts/experiment_pipeline.py",
    "scripts/cohort_native_qc.py",
    "scripts/cohort_m_receive.py",
)


def _record(value: object, fields: set[str] | None = None) -> Record:
    return dict(mapping(value, fields))


def _text(value: object, *, nullable: bool = False) -> str | None:
    if nullable and value is None:
        return None
    require(
        isinstance(value, str)
        and 0 < len(value) <= 4096
        and value.strip() == value
        and not any(char in value for char in "\t\r\n"),
        "expected bounded single-line text",
    )
    return str(value)


def _list(value: object, limit: int) -> list[Any]:
    require(isinstance(value, list), "expected bounded array")
    result = list(cast(list[Any], value))
    require(len(result) <= limit, "expected bounded array")
    return result


def _ids(value: object, *, nonempty: bool = False) -> list[str]:
    result = [identifier(item) for item in _list(value, MAX_EVIDENCE)]
    require(len(result) == len(set(result)) and (bool(result) or not nonempty), "invalid ID set")
    return sorted(result)


def _choice(value: object, allowed: set[str]) -> str:
    require(isinstance(value, str) and value in allowed, "unsupported declared value")
    return str(value)


def _parse(raw: bytes) -> Record:
    return _record(json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant))


def _attributes(kind: str, value: object, scope: str) -> Record:
    public = scope == "public_metadata"
    fields = (
        COHORT_FIELDS
        if kind == "cohort"
        else ASSAY_FIELDS
        if kind == "assay"
        else (
            FILE_FIELDS
            if kind == "file"
            else UNIT_FIELDS
            if kind == "biological_unit"
            else IDENTITY_FIELDS
        )
    )
    attrs = _record(value, fields)
    if kind == "cohort":
        for name in fields - {"approved_studies", "rights"}:
            _text(attrs[name])
        _choice(
            attrs["admission_status"],
            {"accepted_scoped", "approved_for_design", "conditional", "held", "denied"},
        )
        _choice(
            attrs["row_status"],
            {
                "available",
                "available_curated",
                "synthetic",
                "metadata_only",
                "unavailable_private",
                "held",
            },
        )
        attrs["approved_studies"] = _ids(attrs["approved_studies"])
        rights = _record(attrs["rights"], {"research_use", "redistribution", "access"})
        _choice(rights["research_use"], {"permitted", "unknown", "denied"})
        _choice(
            rights["redistribution"],
            {"artifact_specific", "permitted", "denied", "unknown", "local_only"},
        )
        _choice(rights["access"], {"public", "approved_private", "unknown", "denied"})
        require(
            not public or not attrs["approved_studies"], "public metadata cannot approve study rows"
        )
    elif kind == "assay":
        for name in fields - {"covariates", "molecular_eligible"}:
            _text(
                attrs[name],
                nullable=name
                in {"disease", "tissue", "platform", "batch", "catalogue_tissue_literal"},
            )
        _choice(attrs["measurement"], {"DNA_methylation", "RNA_expression"})
        _choice(attrs["qc_status"], {"passed", "failed", "excluded", "held", "unknown"})
        require(
            attrs["molecular_eligible"] is None or type(attrs["molecular_eligible"]) is bool,
            "invalid molecular eligibility",
        )
        covariates = _record(attrs["covariates"])
        require(len(covariates) <= 32, "too many covariates")
        for name, item in covariates.items():
            identifier(name)
            _text(item, nullable=True)
        if public:
            require(
                all(
                    attrs[name] is None
                    for name in ("disease", "tissue", "batch", "molecular_eligible")
                )
                and attrs["qc_status"] == "unknown"
                and not covariates,
                "public metadata cannot contain clinical or adjudicated sample attributes",
            )
    elif kind == "file":
        require(attrs["repo_id"] == "edithatogo/rare-omics-atlas", "unreviewed Hub repository")
        sha(attrs["revision"], 40)
        sha(attrs["sha256"])
        relative(attrs["path"])
        require(type(attrs["size_bytes"]) is int and attrs["size_bytes"] > 0, "invalid file size")
        _choice(attrs["role"], DATA_ROLES | {"catalogue_metadata", "reference_metadata"})
        _choice(attrs["access"], {"public", "approved_private", "unknown", "denied"})
        for name in ("release_id", "manifest_evidence", "publication_evidence"):
            identifier(attrs[name])
        _text(attrs["redistribution_basis"])
    else:
        require(not public, "identity nodes are forbidden in public metadata")
        _choice(
            attrs["linkage_evidence_basis"],
            {
                "synthetic_fixture"
                if scope == "synthetic"
                else "reviewed_assertion_not_reidentification"
            },
        )
        if kind == "biological_unit":
            identifier(attrs["basis"])
            attrs["approved_studies"] = _ids(attrs["approved_studies"])
        else:
            identifier(attrs["namespace"])
    return attrs


def _verify_file(attrs: Record, evidence: dict[str, Record], raw: dict[str, bytes]) -> None:
    """Join the existing immutable release inventory, never a mutable Hub URL."""
    manifest_id, publication_id = attrs["manifest_evidence"], attrs["publication_evidence"]
    require(manifest_id in raw and publication_id in raw, "file proof is missing")
    manifest = _parse(raw[manifest_id])
    require(
        manifest.get("repo_id") == attrs["repo_id"]
        and manifest.get("release_id") == attrs["release_id"],
        "file manifest identity differs",
    )
    expected = [
        obj
        for obj in _list(manifest.get("objects"), MAX_NODES)
        if _record(obj).get("path_in_repo") == attrs["path"]
    ]
    require(len(expected) == 1, "file is absent or duplicated in manifest")
    obj = _record(expected[0])
    require(
        obj.get("sha256") == attrs["sha256"]
        and type(obj.get("size_bytes")) is int
        and obj["size_bytes"] == attrs["size_bytes"]
        and obj.get("redistribution_basis") == attrs["redistribution_basis"],
        "file manifest bytes or rights differ",
    )
    inventory = _parse(raw[publication_id])
    require(inventory.get("status") == "complete", "incomplete retained publication inventory")
    releases = [
        entry
        for entry in _list(inventory.get("releases"), MAX_NODES)
        if _record(entry).get("release_id") == attrs["release_id"]
    ]
    require(len(releases) == 1, "missing or duplicated publication release")
    release = _record(releases[0])
    require(
        release.get("status") == "remote_verified"
        and release.get("dataset_repo_id") == attrs["repo_id"]
        and release.get("hub_revision") == attrs["revision"]
        and release.get("manifest_path") == evidence[manifest_id]["path"]
        and release.get("manifest_sha256") == digest(raw[manifest_id])
        and release.get("source_manifest")
        == {"path": evidence[manifest_id]["path"], "sha256": digest(raw[manifest_id])},
        "immutable publication binding differs",
    )
    manifest_remote = [
        item
        for item in _list(release.get("remote_objects"), MAX_NODES)
        if _record(item).get("path_in_repo") == f"releases/{attrs['release_id']}/manifest.json"
    ]
    require(len(manifest_remote) == 1, "missing or duplicated immutable manifest readback")
    manifest_proof = _record(manifest_remote[0])
    require(
        manifest_proof.get("status") == "verified"
        and manifest_proof.get("verification_method") in {"download_sha256", "lfs_sha256"}
        and type(manifest_proof.get("size_bytes")) is int
        and manifest_proof["size_bytes"] == len(raw[manifest_id])
        and manifest_proof.get("local_sha256") == digest(raw[manifest_id])
        and manifest_proof.get("observed_hash") == digest(raw[manifest_id]),
        "immutable manifest readback differs",
    )
    for key in ("objects", "remote_objects"):
        matches = [
            item
            for item in _list(release.get(key), MAX_NODES)
            if _record(item).get("path_in_repo") == attrs["path"]
        ]
        require(len(matches) == 1, "file is absent or duplicated in publication proof")
        item = _record(matches[0])
        require(
            type(item.get("size_bytes")) is int and item["size_bytes"] == attrs["size_bytes"],
            "publication file size differs",
        )
        if key == "objects":
            require(
                item.get("sha256") == attrs["sha256"], "publication declaration checksum differs"
            )
        else:
            require(
                item.get("status") == "verified"
                and item.get("verification_method") in {"lfs_sha256", "download_sha256"}
                and item.get("local_sha256") == attrs["sha256"]
                and item.get("observed_hash") == attrs["sha256"],
                "immutable readback differs",
            )


@dataclass(frozen=True)
class ValidatedGraph:
    document: Record
    nodes: dict[str, Record]
    outgoing: dict[str, list[Record]]


def validate_graph(document: object, root: Path | None = None) -> ValidatedGraph:
    """Validate exact schemas, source hashes and links; confer no new authority."""
    graph = _record(
        document, {"schema_version", "scope", "source_revision", "evidence", "nodes", "links"}
    )
    require(
        type(graph["schema_version"]) is int and graph["schema_version"] == 1,
        "unsupported graph version",
    )
    scope = _choice(graph["scope"], {"public_metadata", "synthetic", "approved_private"})
    sha(graph["source_revision"], 40)
    require(root is not None or scope == "synthetic", "real graph requires checked source evidence")
    evidence: dict[str, Record] = {}
    raw: dict[str, bytes] = {}
    paths: set[str] = set()
    for item in _list(graph["evidence"], MAX_EVIDENCE):
        record = _record(item, {"id", "path", "sha256"})
        key, path = identifier(record["id"]), relative(record["path"])
        sha(record["sha256"])
        require(key not in evidence and path not in paths, "duplicate source evidence")
        evidence[key] = record
        paths.add(path)
        if root is not None:
            source = regular(root, path)
            require(source.stat().st_size <= MAX_EVIDENCE_BYTES, "evidence exceeds metadata bound")
            payload = source.read_bytes()
            require(digest(payload) == record["sha256"], "source evidence checksum differs")
            raw[key] = payload
    require(bool(evidence), "missing graph source evidence")

    def refs(value: object) -> list[str]:
        ids = _ids(value, nonempty=True)
        require(set(ids) <= evidence.keys(), "unknown source evidence reference")
        return ids

    nodes: dict[str, Record] = {}
    file_ids: set[tuple[str, str, str]] = set()
    for item in _list(graph["nodes"], MAX_NODES):
        node = _record(item, {"id", "kind", "attrs", "evidence"})
        key, kind = identifier(node["id"]), _choice(node["kind"], KINDS)
        require(key not in nodes, "duplicate graph node")
        node["attrs"] = _attributes(kind, node["attrs"], scope)
        node["evidence"] = refs(node["evidence"])
        if kind == "file":
            attrs = node["attrs"]
            identity = (attrs["repo_id"], attrs["revision"], attrs["path"])
            require(identity not in file_ids, "duplicate immutable file node")
            file_ids.add(identity)
            require(
                {attrs["manifest_evidence"], attrs["publication_evidence"]}
                <= set(node["evidence"]),
                "file proofs must be bound node evidence",
            )
            if scope != "synthetic":
                _verify_file(attrs, evidence, raw)
        nodes[key] = node
    links: list[Record] = []
    outgoing: dict[str, list[Record]] = defaultdict(list)
    seen: set[tuple[str, str, str, str]] = set()
    singular: set[tuple[str, str]] = set()
    for item in _list(graph["links"], MAX_LINKS):
        edge = _record(item, {"source", "target", "relation", "status", "reason", "evidence"})
        source, target = identifier(edge["source"]), identifier(edge["target"])
        relation = _choice(edge["relation"], set(RELATIONS))
        status = _choice(edge["status"], {"confirmed", "uncertain", "rejected"})
        _text(edge["reason"])
        edge["evidence"] = refs(edge["evidence"])
        require(source in nodes and target in nodes, "dangling graph link")
        require(
            (nodes[source]["kind"], nodes[target]["kind"]) == RELATIONS[relation],
            "wrong link endpoint kinds",
        )
        key = (source, target, relation, status)
        require(key not in seen, "duplicate graph link")
        if status in {"confirmed", "rejected"}:
            opposite = "rejected" if status == "confirmed" else "confirmed"
            require(
                (source, target, relation, opposite) not in seen, "contradictory linkage assertions"
            )
        seen.add(key)
        if status == "confirmed" and relation not in {"data_file", "cohort_file"}:
            unique_key = (source, relation)
            require(unique_key not in singular, "ambiguous confirmed identity or membership")
            singular.add(unique_key)
        links.append(edge)
        outgoing[source].append(edge)
    for node in nodes.values():
        if node["kind"] == "assay":
            require(
                any(
                    e["relation"] == "in_cohort" and e["status"] != "rejected"
                    for e in outgoing[node["id"]]
                ),
                "assay has no declared cohort membership",
            )
    result = {
        **graph,
        "evidence": sorted(evidence.values(), key=lambda r: r["id"]),
        "nodes": sorted(nodes.values(), key=lambda r: r["id"]),
        "links": sorted(links, key=canonical),
    }
    return ValidatedGraph(
        result, nodes, {key: sorted(value, key=canonical) for key, value in outgoing.items()}
    )


def _identity(graph: ValidatedGraph, assay: str) -> tuple[dict[str, str], set[str]]:
    resolved: dict[str, str] = {}
    reasons: set[str] = set()
    pending = [assay]
    while pending:
        source = pending.pop()
        for edge in graph.outgoing.get(source, []):
            if edge["relation"] not in IDENTITY_RELATIONS or edge["status"] == "rejected":
                continue
            if edge["status"] == "uncertain":
                reasons.add("uncertain_link:" + edge["relation"])
                continue
            target = edge["target"]
            kind = graph.nodes[target]["kind"]
            require(kind not in resolved, "identity path has ambiguous entities")
            resolved[kind] = target
            pending.append(target)
    return resolved, reasons


def project_study(graph: ValidatedGraph, spec: Record) -> list[Record]:
    """Project every declared candidate, retaining unknown links and exclusions."""
    study_id = identifier(spec.get("id"))
    cohort_ids = _ids(spec.get("cohort_ids"), nonempty=True)
    require(
        all(key in graph.nodes and graph.nodes[key]["kind"] == "cohort" for key in cohort_ids),
        "unknown study cohort",
    )
    measurement = spec.get("measurement")
    allowed = (
        {measurement} if measurement is not None else set(_ids(spec.get("paired_measurements", [])))
    )
    require(
        bool(allowed) and allowed <= {"DNA_methylation", "RNA_expression"},
        "study measurement is unresolved",
    )
    rows: list[Record] = []
    for assay_id, node in sorted(graph.nodes.items()):
        if node["kind"] != "assay":
            continue
        memberships = [
            edge
            for edge in graph.outgoing.get(assay_id, [])
            if edge["relation"] == "in_cohort"
            and edge["target"] in cohort_ids
            and edge["status"] != "rejected"
        ]
        if not memberships:
            continue
        reasons: set[str] = set()
        confirmed = [edge for edge in memberships if edge["status"] == "confirmed"]
        cohort_id = confirmed[0]["target"] if confirmed else None
        if len(confirmed) != 1 or any(
            edge["relation"] == "in_cohort" and edge["status"] == "uncertain"
            for edge in graph.outgoing.get(assay_id, [])
        ):
            reasons.add("cohort_membership_unresolved")
        cohort = graph.nodes[cohort_id or memberships[0]["target"]]["attrs"]
        attrs = node["attrs"]
        if study_id not in cohort["approved_studies"]:
            reasons.add("cohort_not_approved_for_study")
        if cohort["admission_status"] not in {"accepted_scoped", "approved_for_design"}:
            reasons.add("cohort_admission_not_approved")
        if cohort["row_status"] not in {"available", "available_curated", "synthetic"}:
            reasons.add("curated_rows_unavailable")
        if cohort["rights"]["research_use"] != "permitted":
            reasons.add("research_rights_not_permitted")
        if cohort["rights"]["access"] not in {"public", "approved_private"}:
            reasons.add("source_access_unresolved")
        if attrs["measurement"] not in allowed:
            reasons.add("measurement_not_requested")
        if spec.get("paired_measurements"):
            reasons.add("paired_design_not_supported")
        if spec.get("tissue") is not None and attrs["tissue"] != spec["tissue"]:
            reasons.add("tissue_not_requested")
        for field in ("disease", "tissue", "platform", "batch"):
            if attrs[field] is None:
                reasons.add("missing_metadata:" + field)
        if attrs["qc_status"] != "passed":
            reasons.add("qc_not_passed:" + attrs["qc_status"])
        if attrs["molecular_eligible"] is not True:
            reasons.add(
                "molecular_eligibility_unresolved"
                if attrs["molecular_eligible"] is None
                else "molecularly_ineligible"
            )
        identities, identity_reasons = _identity(graph, assay_id)
        reasons.update(identity_reasons)
        unit_id = identities.get("biological_unit")
        basis = None
        if unit_id is None and "participant" in identities:
            unit_id, basis = identities["participant"], "verified_participant"
        elif unit_id is None:
            reasons.add("independent_unit_unresolved")
        else:
            unit = graph.nodes[unit_id]["attrs"]
            basis = unit["basis"]
            if study_id not in unit["approved_studies"]:
                reasons.add("unit_not_approved_for_study")
        files = [
            edge
            for edge in graph.outgoing.get(assay_id, [])
            if edge["relation"] == "data_file" and edge["status"] != "rejected"
        ]
        if any(edge["status"] == "uncertain" for edge in files):
            reasons.add("assay_file_link_uncertain")
        confirmed_files = [
            graph.nodes[edge["target"]]["attrs"] for edge in files if edge["status"] == "confirmed"
        ]
        if not confirmed_files or any(item["role"] not in DATA_ROLES for item in confirmed_files):
            reasons.add("assay_data_file_unresolved")
        if any(item["access"] not in {"public", "approved_private"} for item in confirmed_files):
            reasons.add("assay_file_access_unresolved")
        if graph.document["scope"] == "public_metadata":
            reasons.add("public_catalogue_is_not_curated_sample_admission")
        elif graph.document["scope"] == "approved_private":
            reasons.add("private_graph_admission_not_verified")
        rows.append(
            {
                "assay_id": assay_id,
                "assay_accession": attrs["assay_accession"],
                "cohort_id": cohort_id,
                **{
                    name: attrs[name]
                    for name in (
                        "measurement",
                        "disease",
                        "tissue",
                        "platform",
                        "batch",
                        "qc_status",
                        "covariates",
                    )
                },
                "independent_unit": unit_id,
                "unit_basis": basis,
                "participant_id": identities.get("participant"),
                "specimen_id": identities.get("specimen"),
                "family_id": identities.get("family"),
                "reasons": sorted(reasons),
                "research_use": cohort["rights"]["research_use"],
                "source_access": cohort["rights"]["access"],
                "file_node_ids": sorted(
                    edge["target"] for edge in files if edge["status"] == "confirmed"
                ),
                "linkage_evidence_basis": "synthetic_fixture"
                if graph.document["scope"] == "synthetic"
                else "reviewed_assertion_not_reidentification",
            }
        )
    counts = Counter(row["assay_accession"] for row in rows)
    for row in rows:
        if counts[row["assay_accession"]] > 1:
            row["reasons"] = sorted({*row["reasons"], "repeated_source_assay_accession"})
    return rows


def _table(path: Path, columns: list[str], rows: list[list[Any]]) -> None:
    with private_stream(path) as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(
            [
                [
                    json.dumps(value, separators=(",", ":")) if isinstance(value, list) else value
                    for value in row
                ]
                for row in rows
            ]
        )


def run_bundle(root: Path, graph_path: Path, studies_path: Path, out: Path) -> Record:
    """Write a deterministic, hash-bound review bundle to a fresh directory."""
    raw_graph, graph_bytes = load(graph_path.absolute())
    plan, plan_bytes = load(studies_path.absolute())
    output = out.absolute()
    require(
        output.resolve() == output and not output.exists(),
        "output must be a fresh non-symlink directory",
    )
    if raw_graph.get("scope") == "approved_private":
        execution_route()
        silver = root.resolve() / "data/silver"
        require(
            output != silver and output.is_relative_to(silver),
            "private output must stay under ignored data/silver",
        )
    graph = validate_graph(raw_graph, root)
    require(
        plan.get("schema_version") == 1 and type(plan.get("schema_version")) is int,
        "unsupported study plan",
    )
    require(
        plan.get("source_revision") == graph.document["source_revision"],
        "study and graph source revision differ",
    )
    studies = [_record(item) for item in _list(plan.get("studies"), 64)]
    ids = [identifier(spec.get("id")) for spec in studies]
    require(bool(ids) and len(ids) == len(set(ids)), "missing or duplicate study ID")
    results: list[tuple[Record, Record]] = []
    for spec in studies:
        effective = dict(spec)
        if spec.get("paired_measurements"):
            effective["holds"] = sorted({*spec.get("holds", []), "paired_design_not_supported"})
        results.append((spec, build_design(project_study(graph, spec), effective)))
    bindings = {
        "graph_input": digest(graph_bytes),
        "graph_canonical": digest(canonical(graph.document)),
        "study_plan": digest(plan_bytes),
    }
    code_pins = {name: digest(regular(ROOT, name).read_bytes()) for name in CODE_PATHS}
    output.mkdir(parents=True, mode=0o700)
    private_json(output / "graph.json", graph.document)
    summaries: list[Record] = []
    for spec, result in results:
        folder = output / identifier(spec["id"])
        folder.mkdir(mode=0o700)
        factor_names = sorted(spec.get("factors", {}))
        extra = [name for name in factor_names if name not in STUDY_COLUMNS]
        _table(
            folder / "eligible.tsv",
            [*STUDY_COLUMNS, *extra],
            [
                [
                    *(row.get(name) for name in STUDY_COLUMNS),
                    *(row.get(name, row.get("covariates", {}).get(name)) for name in extra),
                ]
                for row in result["eligible_rows"]
            ],
        )
        _table(
            folder / "exclusions.tsv",
            ["assay_id", "reasons"],
            [
                [row["assay_id"], json.dumps(row["reasons"], separators=(",", ":"))]
                for row in result["exclusions"]
            ],
        )
        _table(
            folder / "design.tsv",
            ["assay_id", *result["columns"]],
            [
                [row["assay_id"], *values]
                for row, values in zip(result["eligible_rows"], result["matrix"], strict=True)
            ],
        )
        _table(
            folder / "contrasts.tsv",
            ["contrast_id", "estimable", *result["columns"]],
            [
                [item["id"], str(item["estimable"]).lower(), *item["vector"]]
                for item in result["contrasts"]
            ],
        )
        report = {
            key: value
            for key, value in result.items()
            if key not in {"matrix", "eligible_rows", "exclusions"}
        }
        report.update(
            eligible_sample_count=len(result["eligible_rows"]),
            excluded_or_held_count=len(result["exclusions"]),
            sample_tables={
                "eligible": "eligible.tsv",
                "exclusions": "exclusions.tsv",
                "design": "design.tsv",
                "contrasts": "contrasts.tsv",
            },
            input_sha256=bindings,
            code_sha256=code_pins,
            study_spec_sha256=digest(canonical(spec)),
            requested_spec=spec,
            linkage_evidence_basis="synthetic_fixture"
            if graph.document["scope"] == "synthetic"
            else "reviewed_assertion_not_reidentification",
        )
        private_json(folder / "report.json", report)
        summaries.append(
            {
                "study_id": spec["id"],
                "eligible": len(result["eligible_rows"]),
                "excluded_or_held": len(result["exclusions"]),
                "ready": result["ready"],
                "scientific_admission": False,
            }
        )
    files = [
        {
            "path": path.relative_to(output).as_posix(),
            "sha256": digest(path.read_bytes()),
            "size_bytes": path.stat().st_size,
        }
        for path in sorted(output.rglob("*"))
        if path.is_file()
    ]
    manifest: Record = {
        "schema_version": 1,
        "scope": graph.document["scope"],
        "scientific_admission": False,
        "numerical_execution": False,
        "input_sha256": bindings,
        "code_sha256": code_pins,
        "source_revision": graph.document["source_revision"],
        "studies": summaries,
        "objects": files,
    }
    private_json(output / "manifest.json", manifest)
    return manifest


def main(argv: list[str] | None = None) -> int:
    """Exit 0 for ready diagnostics, 2 for retained holds, or 1 for rejection."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--graph", type=Path)
    inputs.add_argument("--bootstrap-public", action="store_true")
    parser.add_argument("--studies", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        studies = args.studies or args.root / PLAN
        if args.bootstrap_public:
            from study_graph_sources import build_public_graph

            document = build_public_graph(args.root)
            with tempfile.TemporaryDirectory(prefix="study-evidence-") as temporary:
                source = Path(temporary).resolve() / "graph.json"
                private_json(source, document)
                result = run_bundle(args.root, source, studies, args.out)
        else:
            result = run_bundle(args.root, args.graph, studies, args.out)
        if result["scope"] != "approved_private":
            print(
                json.dumps(
                    {
                        "scope": result["scope"],
                        "studies": len(result["studies"]),
                        "ready": sum(item["ready"] for item in result["studies"]),
                        "scientific_admission": False,
                    },
                    sort_keys=True,
                )
            )
        return 0 if all(item["ready"] for item in result["studies"]) else 2
    except (ValueError, OSError, KeyError, TypeError) as error:
        category = "input_or_output_unavailable" if isinstance(error, OSError) else "invalid_input"
        print(f"Evidence graph rejected ({category}).", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
