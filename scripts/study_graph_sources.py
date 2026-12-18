"""Project reviewed catalogue metadata and immutable release receipts into a graph.

This is an offline projection of public evidence. It cannot reconstruct private
selected-cohort rows, confer scientific admission or create biological matches.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

from experiment_pipeline import (
    Record,
    canonical,
    digest,
    load,
    mapping,
    regular,
    reject_constant,
    relative,
    require,
    sequence,
    sha,
    text,
    unique,
)

PLAN = "research/study-evidence/studies.json"
CATALOGUE = "research/releases/2026-12-08-catalogue-refresh"
INVENTORY = "research/qualification/assurance-2026-12-11/fair-hub-refresh34-input-readback.json"
RIGHTS = "research/registries/dataset-rights.json"
ADMISSION = "conductor/tracks/t01-sources/plan.md"
ACCESSIONS = (
    "GSE97362",
    "GSE116300",
    "GSE218186",
    "GSE74432",
    "GSE191276",
    "GSE191274",
    "GSE152427",
    "GSE152421",
)
RELEASES = (
    "2026-12-08-catalogue-refresh",
    "2026-12-08-geo-originals",
    "2026-12-08-methylation-originals-wave1",
    "2026-12-09-methylation-originals-wave3",
    "2026-12-10-rare-disease-processed-originals",
    "2026-12-10-rare-disease-array-chromatin-originals",
    "2026-12-10-methylation-processed-originals",
)


def _evidence_id(path: str) -> str:
    return "evidence." + digest(path.encode("utf-8"))[:24]


def _parse(raw: bytes) -> object:
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)


def _records(raw: bytes) -> list[Record]:
    return [mapping(_parse(line)) for line in raw.splitlines() if line.strip()]


def _index(values: list[Record], key: str) -> dict[str, Record]:
    result: dict[str, Record] = {}
    for row in values:
        name = text(row[key])
        require(name not in result, "duplicate source record")
        result[name] = row
    return result


def _source_url(value: object) -> str:
    """GEO catalogues use FTP while reviewed manifests use HTTPS for the same file."""
    url = urlsplit(text(value))
    require(
        url.scheme in {"ftp", "https"}
        and url.netloc == "ftp.ncbi.nlm.nih.gov"
        and not url.query
        and not url.fragment,
        "unsupported catalogue source URL",
    )
    return "https://" + url.netloc + url.path


def _node(kind: str, node_id: str, attrs: Record, evidence: list[str]) -> Record:
    return {"id": node_id, "kind": kind, "attrs": attrs, "evidence": sorted(set(evidence))}


def _link(source: str, target: str, relation: str, reason: str, evidence: list[str]) -> Record:
    return {
        "source": source,
        "target": target,
        "relation": relation,
        "status": "confirmed",
        "reason": reason,
        "evidence": sorted(set(evidence)),
    }


def _rights(row: Record) -> Record:
    permission = "unknown"
    if row.get("source_specific_prohibition_found") is True:
        permission = "denied"
    elif row.get("source_specific_prohibition_found") is False and text(
        row["source_research_reuse_assessment"]
    ).startswith("Supported by public GEO release/policy;"):
        permission = "permitted"
    return {
        "research_use": permission,
        "redistribution": "artifact_specific",
        "access": "public",
    }


def _verified_files(
    snapshots: dict[str, bytes], source_memberships: dict[str, set[str]]
) -> tuple[list[Record], list[Record]]:
    inventory = mapping(_parse(snapshots[INVENTORY]))
    require(inventory["status"] == "complete", "incomplete immutable inventory")
    releases = _index([mapping(r) for r in sequence(inventory["releases"])], "release_id")
    require(set(RELEASES).issubset(releases), "required verified release missing")
    nodes: dict[str, Record] = {}
    links: list[Record] = []
    for release_id, release in sorted(releases.items()):
        manifest_path = relative(release["manifest_path"])
        if manifest_path not in snapshots:
            continue
        require(release["status"] == "remote_verified", "unverified release")
        manifest_raw = snapshots[manifest_path]
        require(digest(manifest_raw) == sha(release["manifest_sha256"]), "manifest mismatch")
        manifest = mapping(_parse(manifest_raw))
        repo = text(release["dataset_repo_id"])
        require(
            repo == "edithatogo/rare-omics-atlas"
            and manifest["repo_id"] == repo
            and manifest["release_id"] == release_id,
            "release identity mismatch",
        )
        revision = sha(release["hub_revision"], 40)
        declared = _index([mapping(o) for o in sequence(release["objects"])], "path_in_repo")
        remote = _index([mapping(o) for o in sequence(release["remote_objects"])], "path_in_repo")
        manifest_remote = remote.get("releases/" + release_id + "/manifest.json", {})
        require(
            release["source_manifest"] == {"path": manifest_path, "sha256": digest(manifest_raw)}
            and manifest_remote.get("status") == "verified"
            and manifest_remote.get("verification_method") == "download_sha256"
            and manifest_remote.get("local_sha256") == digest(manifest_raw)
            and manifest_remote.get("observed_hash") == digest(manifest_raw)
            and type(manifest_remote.get("size_bytes")) is int
            and manifest_remote.get("size_bytes") == len(manifest_raw),
            "immutable manifest proof mismatch",
        )
        for item in sequence(manifest["objects"]):
            obj = mapping(item)
            path = relative(obj["path_in_repo"])
            catalogue_object = path in {
                "silver/catalogue/2026-12-08/" + table + ".jsonl"
                for table in ("datasets", "assays", "files")
            }
            cohorts: set[str] = set(ACCESSIONS) if catalogue_object else set()
            if not catalogue_object and obj.get("source_url") is not None:
                # All selected manifests are GEO sources; unrelated objects stay out.
                cohorts = source_memberships.get(_source_url(obj["source_url"]), set())
            if not cohorts:
                continue
            expected_hash = sha(obj["sha256"])
            size = obj["size_bytes"]
            require(type(size) is int and size > 0, "invalid file size")
            require(path in declared and path in remote, "file missing from verified inventory")
            proof, declaration = remote[path], declared[path]
            require(
                declaration["sha256"] == expected_hash
                and type(declaration["size_bytes"]) is int
                and declaration["size_bytes"] == size
                and proof["status"] == "verified"
                and proof["verification_method"] in {"lfs_sha256", "download_sha256"}
                and proof["local_sha256"] == expected_hash
                and proof["observed_hash"] == expected_hash
                and type(proof["size_bytes"]) is int
                and proof["size_bytes"] == size,
                "immutable file proof mismatch",
            )
            if "accession" in obj:
                require(obj["accession"] in cohorts, "file accession disagrees with source URL")
            if catalogue_object:
                require(
                    digest(snapshots[text(obj["source_path"])]) == expected_hash,
                    "catalogue payload mismatch",
                )
            role = "catalogue_metadata" if catalogue_object else "processed_source"
            if obj["kind"] == "source_archive":
                role = "raw_archive"
            evidence = [_evidence_id(manifest_path), _evidence_id(INVENTORY)]
            node_id = "file." + digest(canonical([repo, revision, path]))[:24]
            node = _node(
                "file",
                node_id,
                {
                    "repo_id": repo,
                    "revision": revision,
                    "path": path,
                    "sha256": expected_hash,
                    "size_bytes": size,
                    "role": role,
                    "release_id": release_id,
                    "manifest_evidence": _evidence_id(manifest_path),
                    "publication_evidence": _evidence_id(INVENTORY),
                    "redistribution_basis": text(obj["redistribution_basis"]),
                    "access": "public",
                },
                evidence,
            )
            require(node_id not in nodes, "duplicate immutable file reference")
            nodes[node_id] = node
            for accession in sorted(cohorts):
                links.append(
                    _link(
                        "cohort." + accession,
                        node_id,
                        "cohort_file",
                        "Reviewed catalogue source URL and immutable release evidence; "
                        "not an assay-to-archive-member or participant match.",
                        [*evidence, _evidence_id(CATALOGUE + "/tables/files.jsonl")],
                    )
                )
    return list(nodes.values()), links


def build_public_graph(root: Path) -> Record:
    """Build from exact pinned local metadata without network or matrix access."""
    root = root.resolve(strict=True)
    plan, plan_raw = load(regular(root, PLAN))
    require(
        type(plan["schema_version"]) is int and plan["schema_version"] == 1,
        "unsupported study plan",
    )
    revision = sha(plan["source_revision"], 40)
    evidence = [mapping(item) for item in sequence(plan["evidence"])]
    snapshots: dict[str, bytes] = {}
    for item in evidence:
        path = relative(item["path"])
        require(path not in snapshots and path != PLAN, "duplicate or recursive evidence")
        require(item["id"] == _evidence_id(path), "invalid evidence identity")
        raw = regular(root, path).read_bytes()
        require(digest(raw) == sha(item["sha256"]), "pinned evidence changed: " + path)
        snapshots[path] = raw
    evidence.append({"id": _evidence_id(PLAN), "path": PLAN, "sha256": digest(plan_raw)})
    datasets_path = CATALOGUE + "/tables/datasets.jsonl"
    assays_path = CATALOGUE + "/tables/assays.jsonl"
    files_path = CATALOGUE + "/tables/files.jsonl"
    require(
        {
            datasets_path,
            assays_path,
            files_path,
            RIGHTS,
            INVENTORY,
            ADMISSION,
            *("research/releases/" + release + "/manifest.json" for release in RELEASES),
        }.issubset(snapshots),
        "required source evidence missing",
    )
    datasets = _index(_records(snapshots[datasets_path]), "accession")
    rights = _index(
        [mapping(r) for r in sequence(mapping(_parse(snapshots[RIGHTS]))["datasets"])],
        "accession",
    )
    nodes: list[Record] = []
    links: list[Record] = []
    measurements: dict[str, str] = {}
    for accession in sorted(ACCESSIONS):
        dataset = datasets[accession]
        assay_types = [text(v) for v in sequence(dataset["assay_types"])]
        require(len(assay_types) == 1, "ambiguous assay measurement")
        require(
            assay_types[0].startswith(("Methylation profiling", "Expression profiling")),
            "unsupported assay measurement",
        )
        measurements[accession] = (
            "DNA_methylation" if assay_types[0].startswith("Methylation") else "RNA_expression"
        )
        accepted = accession in {"GSE97362", "GSE116300"}
        nodes.append(
            _node(
                "cohort",
                "cohort." + accession,
                {
                    "accession": accession,
                    "disease_context": text(dataset["seed_condition_label"]),
                    "admission_status": "accepted_scoped" if accepted else "conditional",
                    "admission_scope": (
                        "Historical selected40 canonical frozen CpG route only; no row membership "
                        "or new design approval follows from this public catalogue."
                        if accepted
                        else "Candidate source; study-specific row admission remains unresolved."
                    ),
                    "approved_studies": [],
                    "row_status": "unavailable_private" if accepted else "metadata_only",
                    "rights": _rights(rights[accession]),
                    "notes": "Assays include source-defined cases and controls. Catalogue labels "
                    "are not individual diagnoses, biological identities or per-assay QC.",
                },
                [_evidence_id(datasets_path), _evidence_id(RIGHTS), _evidence_id(ADMISSION)],
            )
        )
    assay_ids: set[str] = set()
    for assay in _records(snapshots[assays_path]):
        accession = text(assay["dataset_accession"])
        if accession not in ACCESSIONS:
            continue
        platforms = [text(v) for v in sequence(assay["platform_accessions"])]
        require(len(platforms) == 1, "ambiguous assay platform")
        literals = [text(v) for v in sequence(assay["tissue_or_cell_annotations"])]
        gsm = text(assay["assay_accession"])
        node_id = "assay." + accession + "." + gsm
        require(node_id not in assay_ids, "duplicate catalogue assay")
        assay_ids.add(node_id)
        source = [_evidence_id(assays_path), _evidence_id(datasets_path)]
        nodes.append(
            _node(
                "assay",
                node_id,
                {
                    "assay_accession": gsm,
                    "measurement": measurements[accession],
                    "disease": None,
                    "tissue": None,
                    "platform": platforms[0],
                    "batch": None,
                    "qc_status": "unknown",
                    "molecular_eligible": None,
                    "covariates": {},
                    "catalogue_tissue_literal": json.dumps(literals) if literals else None,
                },
                source,
            )
        )
        links.append(
            _link(
                node_id,
                "cohort." + accession,
                "in_cohort",
                "Exact source catalogue membership, not an independent participant assertion.",
                source,
            )
        )
    source_memberships: dict[str, set[str]] = {}
    for row in _records(snapshots[files_path]):
        accession = text(row["dataset_accession"])
        if accession in ACCESSIONS and row["metadata_scope"] == "series":
            source_memberships.setdefault(_source_url(row["source_url"]), set()).add(accession)
    file_nodes, file_links = _verified_files(snapshots, source_memberships)
    return {
        "schema_version": 1,
        "scope": "public_metadata",
        "source_revision": revision,
        "evidence": sorted(evidence, key=lambda row: text(row["id"])),
        "nodes": sorted([*nodes, *file_nodes], key=lambda row: text(row["id"])),
        "links": sorted([*links, *file_links], key=canonical),
    }
