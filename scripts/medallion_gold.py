#!/usr/bin/env python3
"""Build the public Gold catalogue from independently checked, same-attempt evidence.

This is a positive projection. The full replay carrier, opaque provider data and
free-form failures never enter the public file inventory. A metadata cache can
only skip deterministic metadata work, never a scientific consumer.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import experiment_pipeline as ep
import factorial_pipeline as fp
import gold_result_index as gold
import layered_hybrid_graphrag as graph
import scientific_tranche_pipeline as science

ROOT = Path(__file__).resolve().parents[1]
REVIEW = gold.SILVER_REVIEW
PREFIX = "gold/medallion/v1/"
SCOPE = "reviewed_metadata_only"
LAYER = "layer_3_gold_results"
MANIFEST = "output-manifest.json"
INDEX = "results_index.parquet"
FAMILIES = "frozen_families.parquet"
SILVER = "silver_tables.parquet"
BRONZE = "bronze_sources.parquet"
STUDIES = "study_evidence.parquet"
REPORTS = "research/qualification/medallion-gold-2026-12-26/study-reports.json"
REPORTS_SHA256 = "6f6eb24e24787ac720d8aa30b2ecf42f45725d7680155f48b16d350198b23da2"
METADATA = (INDEX, SILVER, BRONZE, STUDIES, "layer-3.json")
FILES = (*METADATA, FAMILIES, "NOTICE.md", MANIFEST)
MAX_ROWS = 100_000
Record = dict[str, Any]
Rows = list[Record]

# Every column has a fixed type. Nullable fields end with '?'.
COLUMNS = {
    INDEX: (
        "cell_id tranche_id tranche_version tier mode source_dataset_id source_input_sha256 "
        "target_dataset_id target_input_sha256 graph_rev metadata_status metadata_reason "
        "evidence_sha256? scientific_status scientific_reason scientific_admission"
    ),
    SILVER: (
        "dataset_id modality normalization_id publication_run_id receipt_sha256 hub_revision "
        "table_name table_uri size_bytes sha256 row_count range_status prefix_bytes duckdb_bytes "
        "mapping_hold held_mapping_count? scientific_admission"
    ),
    BRONZE: "dataset_id release_id manifest_sha256 normalization_id",
    STUDIES: (
        "study_scope stream dependency_group report_path report_sha256 review_path review_sha256 "
        "unit denominator interpretation_limit related_consumer? fresh_numerical_execution scientific_admission"
    ),
    FAMILIES: (
        "consumer cell_id tier attempt_id status reason? source_revision workflow_run_id? "
        "workflow_run_attempt? strict_run_id? strict_run_attempt? receipt_sha256 "
        "protocol_sha256 input_objects_sha256 software_sha256 parameters_sha256 "
        "family_unit expected_outputs complete_outputs held_outputs failed_outputs null_outputs "
        "output_family_sha256? historical_release_id? historical_revision? "
        "historical_receipt_sha256? historical_outputs? fresh_numerical_execution scientific_admission"
    ),
}
INTEGERS = frozenset(
    "denominator publication_run_id size_bytes row_count range_status prefix_bytes duckdb_bytes held_mapping_count "
    "workflow_run_id workflow_run_attempt strict_run_id strict_run_attempt expected_outputs "
    "complete_outputs held_outputs failed_outputs null_outputs historical_outputs".split()
)
BOOLEANS = {"fresh_numerical_execution", "scientific_admission"}
NOTICE = """# Gold evidence catalogue

This release contains metadata only. No participant measurements, individual
contrasts, clinical predictions or new scientific admissions are included.
Use results_index.parquet for the full factorial decision set. Completed means
the metadata contract passed. The run manifest separates executed and reused
cells. A scientific hold still applies to every factorial cell.

Join silver_tables.parquet to bronze_sources.parquet by dataset_id and
normalization_id. Each Silver row identifies a versioned table. prefix_bytes
covers its signature. duckdb_bytes sums the validated Content-Length
headers for the logged trailer and footer reads. These metadata checks
cannot establish biological independence. Mapping holds apply at dataset
level. The planning descriptors are a separate inventory.

study_evidence.parquet indexes earlier public reports across the three
streams and related work. Read the unit before using a denominator. Shared
dependency groups flag overlap. Do not add counts or assume groups are
independent. Report and review paths are relative to the rare-venomics
repository at the Git source revision in output-manifest.json.

frozen_families.parquet records one row per registered replay attempt. Counts
are output files, never people or discoveries. Historical receipts describe
the original N2 families. Neither a historical receipt nor a cached result is
a new execution. layer-3.json is a sidecar for the exact input graph.
Original source terms and restrictions continue to apply. Consult the
repository release manifests and reviewed protocols before reuse.
The fifth Silver catalogue entry credits Moura-da-Silva and coauthors
(2020, DOI 10.1371/journal.pntd.0008299) and the National Library of
Medicine. Its source is licensed under CC BY 4.0. This catalogue adds
storage metadata only. See the original release notice for attribution.
For eAtlas acknowledgements and the supplied metadata, see the
[documentation audit](https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/research/analyses/irukandji-clinical-information-2026-12-13/source-notice.md)
and the [reporting and care audit](https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/research/analyses/venomics-clinical-completion-2026-12-13/source-notice.md).
"""


@dataclass(frozen=True)
class Run:
    revision: str
    run_id: int
    attempt: int
    preview: bool = False

    def __post_init__(self) -> None:
        ep.sha(self.revision, 40)
        ep.require(type(self.run_id) is int and self.run_id > 0, "invalid Gold run")
        ep.require(type(self.attempt) is int and self.attempt > 0, "invalid Gold attempt")

    def status(self, attempt: int) -> Record:
        return {
            "schema_version": 1,
            "run_id": str(self.run_id),
            "run_attempt": str(attempt),
            "source_revision": self.revision,
            "scientific_admission": False,
            "fresh_numerical_execution": False,
        }


def same(value: object, expected: object, label: str) -> None:
    ep.require(ep.canonical(value) == ep.canonical(expected), f"Gold {label} differs")


def load(directory: Path, name: str) -> Record:
    return gold.strict(gold.regular(directory, name), limit=32 * 1024 * 1024)


def schema(pa: Any, name: str) -> Any:
    fields: list[Any] = []
    for column in COLUMNS[name].split():
        key = column.rstrip("?")
        kind = pa.int64() if key in INTEGERS else pa.bool_() if key in BOOLEANS else pa.string()
        fields.append(pa.field(key, kind, nullable=column.endswith("?")))
    return pa.schema(
        fields, metadata={b"rare_venomics_gold_schema": ("medallion-v1/" + name).encode()}
    )


def table_summary(name: str, rows: Rows) -> Record:
    result: Record = {"rows": len(rows), "logical_rows_sha256": gold.digest(rows)}
    if name == INDEX:
        result["status_counts"] = dict(Counter(row["metadata_status"] for row in rows))
    return result


def write_table(directory: Path, name: str, rows: Rows) -> Record:
    ep.require(0 < len(rows) <= MAX_ROWS, "Gold catalogue table bound")
    pa, pq = gold.arrow_libraries()
    expected = schema(pa, name)
    table = pa.Table.from_pylist(rows, schema=expected)
    path = directory / name
    with path.open("xb") as stream:
        pq.write_table(table, stream, compression="zstd", version="2.6")
    ep.require(0 < path.stat().st_size <= gold.MAX_INDEX_BYTES, "Gold catalogue bytes")
    reader = pq.ParquetFile(path)
    ep.require(reader.schema_arrow.equals(expected, check_metadata=True), "Gold catalogue schema")
    same(reader.read().to_pylist(), rows, "Parquet round trip")
    return table_summary(name, rows)


def study_evidence() -> Rows:
    """Index reviewed public reports. Never extract row values or infer new cohort links."""
    record, raw = ep.load(gold.regular(ROOT, REPORTS))
    ep.require(ep.digest(raw) == REPORTS_SHA256, "Gold report selection differs")
    hashes = ep.mapping(record["sources"])
    for path, expected in hashes.items():
        ep.require(gold.file_record(ROOT, path)["sha256"] == expected, "Gold review source differs")
    return [
        {
            **{
                key: entry[key]
                for key in (
                    "study_scope",
                    "stream",
                    "dependency_group",
                    "report_path",
                    "review_path",
                    "unit",
                    "denominator",
                    "interpretation_limit",
                    "related_consumer",
                )
            },
            "report_sha256": hashes[ep.text(entry["report_path"])],
            "review_sha256": hashes[ep.text(entry["review_path"])],
            "fresh_numerical_execution": False,
            "scientific_admission": False,
        }
        for entry in map(ep.mapping, ep.sequence(record["studies"]))
    ]


def silver_lineage(snapshot: Record, observation: Record, revision: str) -> tuple[Rows, Rows]:
    """Bind every public table to its reviewed address, count and byte ranges."""
    review = load(ROOT, REVIEW)
    checks = sorted(observation["tables"], key=lambda row: row["uri_sha256"])
    counts_digest = gold.digest(checks)
    ep.require(
        counts_digest == review["evidence"]["expected_counts_sha256"], "Silver observation set"
    )
    same(
        observation,
        {
            "verified": True,
            "source_revision": revision,
            "input_graph_rev": graph.input_graph_rev(snapshot),
            "snapshot_id": snapshot["snapshot_id"],
            "selection_sha256": review["evidence"]["selected_addresses_sha256"],
            "duckdb": "2.0.1",
            "tables": observation["tables"],
            "scope": "public_prefix_and_footer_count_only",
            "scientific_admission": False,
        },
        "Silver address check",
    )
    remaining = {row["uri_sha256"]: row for row in checks}
    selected: list[list[Any]] = []
    tables: Rows = []
    sources: Rows = []
    for node in snapshot["layers"]["layer_0_provenance"]["nodes"]:
        if "received_silver" not in node:
            continue
        ref = node["received_silver"]
        ep.require(
            ref["publication_verified"] is True
            and ref["remote_read_verified"] is True
            and ref["scientific_admission"] is False
            and ref.get("participant_measurements", False) is False,
            "unreviewed Silver publication",
        )
        identity = {key: ref[key] for key in ("dataset_id", "normalization_id")}
        manifests = ref.get("source_manifests") or {
            ref["source_release_id"]: ref["source_manifest_sha256"]
        }
        for release, sha in sorted(manifests.items()):
            sources.append({**identity, "release_id": release, "manifest_sha256": sha})
        hold, count = {
            "pgx_reference": (
                "held_no_gene_drug_table_and_unpinned_hgnc",
                ref.get("held_unpinned_hgnc_genes"),
            ),
            "expression": ("held_no_pinned_entrez_map", ref.get("held_no_pinned_entrez_map")),
            "proteomics": ("held_no_pinned_uniprot_map", ref.get("held_no_pinned_uniprot_map")),
            "clinical_aggregate": (ref.get("biological_mapping"), None),
            "methylation": ("no_new_mapping_admission", None),
        }[ref["modality"]]
        for obj in ref["objects"]:
            path = obj["path_in_repo"]
            if not path.endswith(".parquet"):
                continue
            name = Path(path).stem
            uri = f"hf://datasets/{ep.HUB_REPOSITORY}@{ref['hub_revision']}/{path}"
            selected.append([ref["publication_run_id"], uri, obj["size_bytes"], obj["sha256"]])
            check = remaining.pop(ep.digest(uri.encode()))
            ep.require(
                check["table"] == name and check["run"] == ref["publication_run_id"],
                "Silver receipt identity",
            )
            tables.append(
                {
                    **identity,
                    **{
                        key: ref[key]
                        for key in (
                            "modality",
                            "publication_run_id",
                            "receipt_sha256",
                            "hub_revision",
                        )
                    },
                    "table_name": name,
                    "table_uri": uri,
                    "size_bytes": obj["size_bytes"],
                    "sha256": obj["sha256"],
                    "row_count": check["rows"],
                    "range_status": check["range_status"],
                    "prefix_bytes": check["prefix_bytes"],
                    "duckdb_bytes": check["duckdb_bytes"],
                    "mapping_hold": hold,
                    "held_mapping_count": count,
                    "scientific_admission": False,
                }
            )
    ep.require(not remaining, "Silver selection")
    same(
        review,
        {
            "schema_version": 1,
            "scope": observation["scope"],
            "evidence": {
                "selected_addresses_sha256": gold.digest(sorted(selected)),
                "expected_counts_sha256": counts_digest,
                "total_object_bytes": sum(table["size_bytes"] for table in tables),
                "prefix_bytes": sum(table["prefix_bytes"] for table in tables),
                "duckdb_bytes": sum(table["duckdb_bytes"] for table in tables),
            },
            "scientific_admission": False,
        },
        "Silver review",
    )
    return tables, sources


def silver_key_digest(directory: Path, run: Run, observation: Record, tables: Rows) -> str | None:
    """Require same-attempt key coverage before any trusted history, cache or export."""
    path = directory / "silver-key-check.json"
    if run.preview:
        ep.require(not path.exists() and not path.is_symlink(), "Silver proof in preview")
        return None
    proof = load(directory, path.name)
    # Derive every total from the pinned graph and the checked row observations.
    # Only the number of GET attempts varies between reads.
    groups: dict[int, dict[str, Record]] = {}
    for table in tables:
        groups.setdefault(table["publication_run_id"], {})[table["table_name"]] = table
    reports = ep.sequence(proof.get("publications"))
    ep.require(len(reports) == len(groups), "Silver publications")
    expected: Rows = []
    for publication, report in zip(sorted(groups), reports, strict=True):
        group = groups[publication]
        attempts = ep.mapping(ep.mapping(report).get("fetch_attempts"))
        ep.require(
            attempts.keys() == group.keys()
            and all(type(n) is int and 1 <= n <= 3 for n in attempts.values()),
            "Silver fetch attempts",
        )
        features = group["features"]
        expected.append(
            {
                "publication_run_id": publication,
                "objects": len(group),
                "bytes_verified": sum(row["size_bytes"] for row in group.values()),
                "fetch_attempts": attempts,
                "factual_index_rows": group["source_index"]["row_count"]
                if "source_index" in group
                else 0,
                "joined_rows": features["row_count"],
                "sample_metadata_keys": group["sample_metadata"]["row_count"],
                "feature_map_keys": group["feature_entity_map"]["row_count"],
                "distinct_observation_keys": features["row_count"],
                "grain": "workbook_rows"
                if features["modality"] == "pgx_reference"
                else "complete_rectangle",
            }
        )
    same(
        proof,
        {
            "schema_version": 1,
            "source_revision": run.revision,
            "workflow_run_id": run.run_id,
            "attempt": run.attempt,
            "snapshot_id": observation["snapshot_id"],
            "input_graph_rev": observation["input_graph_rev"],
            "range_check_sha256": gold.digest(observation),
            "selection_sha256": observation["selection_sha256"],
            "verified": True,
            "publications": expected,
            "pyarrow": gold.PYARROW_VERSION,
            "duckdb": observation["duckdb"],
            "scope": "public_table_integrity_and_key_coverage",
            "participant_measurements": False,
            "cross_publication_linkage": False,
            "scientific_admission": False,
        },
        "Silver key coverage",
    )
    return gold.digest(proof)


FACTORIAL_HOLD = "no_registered_frozen_scientific_consumer_for_factorial_cell"


@dataclass(frozen=True)
class Catalogue:
    """Trusted checkout expectations, kept separate from observed producer evidence."""

    start: Record
    cold: Record
    complete: Record
    tables: Rows
    sources: Rows
    history: dict[str, Record]
    silver_check_sha256: str
    silver_key_check_sha256: str | None

    @property
    def key(self) -> str:
        return ep.sha(self.cold["plan_sha256"])

    @property
    def eligible(self) -> list[str]:
        return sorted(row["cell_id"] for row in self.cold["cells"] if row["status"] == "scheduled")

    def decisions(self) -> Rows:
        descriptors = {r["dataset_id"]: r["input_sha256"] for r in fp.extract_datasets(self.start)}
        evidence = {
            r["cell_id"]: r["evidence_sha256"] for r in self.complete["layers"][LAYER]["receipts"]
        }
        ep.require(sorted(evidence) == self.eligible, "Gold evidence coverage")
        return [
            {
                **{
                    key: row[key]
                    for key in (
                        "cell_id",
                        "tranche_id",
                        "tranche_version",
                        "mode",
                        "source_dataset_id",
                        "target_dataset_id",
                    )
                },
                "tier": self.cold["tier"],
                "source_input_sha256": descriptors[row["source_dataset_id"]],
                "target_input_sha256": descriptors[row["target_dataset_id"]],
                "graph_rev": self.cold["graph_rev"],
                "metadata_status": "metadata_completed"
                if row["status"] == "scheduled"
                else row["status"],
                "metadata_reason": row["reason"],
                "evidence_sha256": evidence.get(row["cell_id"]),
                "scientific_status": "held",
                "scientific_reason": FACTORIAL_HOLD,
                "scientific_admission": False,
            }
            for row in self.cold["cells"]
        ]

    def write_metadata(self, directory: Path) -> Record:
        science.save(
            directory / "layer-3.json",
            {
                "schema_version": 1,
                "input_graph_rev": self.cold["graph_rev"],
                "snapshot_id": self.complete["snapshot_id"],
                "scientific_admission": False,
                LAYER: self.complete["layers"][LAYER],
            },
        )
        return {
            name: write_table(directory, name, rows)
            for name, rows in (
                (INDEX, self.decisions()),
                (SILVER, self.tables),
                (BRONZE, self.sources),
                (STUDIES, study_evidence()),
            )
        }


def catalogue(directory: Path, run: Run) -> Catalogue:
    base = graph.build_layered_graphrag()
    observation = load(directory, "silver-range-check.json")
    tables, sources = silver_lineage(base, observation, run.revision)
    key_digest = silver_key_digest(directory, run, observation, tables)
    history: dict[str, Record] = {}
    if not run.preview:
        same(load(directory, "graphrag-metadata-snapshot.json"), base, "Layer 0-2 input")
        for consumer in sorted(gold.CONSUMERS):
            expected = fp.expected_historical_receipt(
                consumer, fp.historical_result_contract(consumer)
            )
            name = (
                "received-vit-results.json" if consumer == "vit" else "received-first-results.json"
            )
            same(load(directory, name), expected, "historical family")
            history[consumer] = expected
    start = graph.merge_historical_results(base, list(history.values())) if history else base
    cold = fp.plan_factorial_cells(start, fp.load_analysis_tranches())
    complete = fp.execute_shard(start, cold, tranche_id="all")["updated_snapshot"]
    return Catalogue(
        start, cold, complete, tables, sources, history, gold.digest(observation), key_digest
    )


def public_prefix(manifest: Record) -> str:
    ep.require(
        manifest["record_type"] == "medallion_gold"
        and manifest["result_scope"] == SCOPE
        and manifest["preview"] is False
        and manifest["scientific_admission"] is False,
        "Gold public scope",
    )
    return PREFIX + ep.sha(manifest["metadata_key"]) + "/" + ep.sha(manifest["content_id"]) + "/"


def check_cache(
    ref: Catalogue, expected: Path, projections: Record, revision: str, content: str, hub: Any
) -> None:
    """Compare all cache-authoritative bytes to freshly derived, typed expectations."""
    publisher_path = str(ROOT / "tools/hf-release")
    if publisher_path not in sys.path:
        sys.path.insert(0, publisher_path)
    import publisher

    prefix = PREFIX + ref.key + "/" + ep.sha(content) + "/"
    remote = science.public_object(
        publisher, hub, revision, prefix + MANIFEST, limit=gold.MAX_INDEX_BYTES
    )
    doc = gold.strict(remote)
    ep.require(
        public_prefix(doc) == prefix
        and doc["input_graph_rev"] == ref.cold["graph_rev"]
        and doc["snapshot_id"] == ref.complete["snapshot_id"]
        and gold.digest({k: v for k, v in doc.items() if k != "content_id"}) == content,
        "Gold cache identity",
    )
    # The variable replay table is specific to the earlier attempt. Only the
    # four stable table summaries can be compared with this fresh projection.
    summaries = ep.mapping(doc.get("tables"), set(COLUMNS))
    same(
        {name: summaries[name] for name in COLUMNS if name != FAMILIES},
        projections,
        "cache table summaries",
    )
    stable = {
        "schema_version": 1,
        "pyarrow": gold.PYARROW_VERSION,
        "held_scientific_cells": len(ref.cold["cells"]),
        "historical_families": len(ref.history),
    }
    same({key: doc.get(key) for key in stable}, stable, "cache stable counts and format")
    pins = {row["path"]: row for row in doc["objects"]}
    ep.require(
        len(pins) == len(doc["objects"]) and pins.keys() == set(FILES) - {MANIFEST},
        "Gold cache inventory",
    )
    # Read every published byte, even though the variable attempt table cannot
    # authorize a skip. The stable metadata is also regenerated from source.
    ep.require(remote.read_bytes() == ep.canonical(doc), "noncanonical Gold cache manifest")
    for name in (*METADATA, FAMILIES, "NOTICE.md"):
        pin = pins[name]
        ep.mapping(pin, {"path", "sha256", "size_bytes"})
        if name in METADATA:
            same(pin, gold.file_record(expected, name), "cache object pin")
        if name == "NOTICE.md":
            ep.require(pin["sha256"] == ep.digest(NOTICE.encode()), "changed Gold notice")
        science.public_object(
            publisher, hub, revision, prefix + name, limit=gold.MAX_INDEX_BYTES, pin=pin
        )


def public_hub() -> Any:
    from huggingface_hub import HfApi

    return HfApi(token=False)


def prepare_cache(directory: Path, run: Run) -> Record:
    """Resolve the mutable Hub tip once. A miss schedules the complete metadata matrix."""
    ep.require(not run.preview, "cache requires main")
    ref = catalogue(directory, run)
    snapshot = directory / "graphrag-snapshot.json"
    same(load(directory, snapshot.name), ref.start, "cache input graph")
    hub = public_hub()
    info = hub.repo_info(ep.HUB_REPOSITORY, repo_type="dataset")
    ep.require(info.private is False, "Gold cache must remain public")
    revision = ep.sha(info.sha, 40)
    prefix = PREFIX + ref.key
    content = None
    if hub.get_paths_info(ep.HUB_REPOSITORY, [prefix], repo_type="dataset", revision=revision):
        folders = iter(
            hub.list_repo_tree(
                ep.HUB_REPOSITORY,
                path_in_repo=prefix,
                recursive=False,
                repo_type="dataset",
                revision=revision,
            )
        )
        # Every release for this input key has the same verified metadata. No scan of run history.
        folder = next(folders, None)
        if folder is None or not folder.path.startswith(prefix + "/"):
            raise ValueError("Gold cache prefix")
        content = ep.sha(folder.path.removeprefix(prefix + "/"))
        with tempfile.TemporaryDirectory() as tmp:
            projections = ref.write_metadata(Path(tmp))
            check_cache(ref, Path(tmp), projections, revision, content, hub)
        replacement = directory / "restored-snapshot.json"
        science.save(replacement, ref.complete)
        replacement.replace(snapshot)
    ids = ref.eligible if content else []
    proof = {
        "metadata_key": ref.key,
        "hub_revision": revision,
        "content_id": content,
        "reused_cells": len(ids),
    }
    science.save(directory / "gold-cache.json", proof)
    science.save(directory / "existing-cells.json", ids)
    return proof


def plan_input(
    directory: Path, run: Run, ref: Catalogue, expected: Path, projections: Record
) -> tuple[Record, Record, Record | None]:
    proof = None
    ids: list[str] = []
    if not run.preview:
        proof = load(directory, "gold-cache.json")
        revision = ep.sha(proof["hub_revision"], 40)
        content = proof["content_id"]
        ids = ref.eligible if content is not None else []
        same(
            proof,
            {
                "metadata_key": ref.key,
                "hub_revision": revision,
                "content_id": content,
                "reused_cells": len(ids),
            },
            "cache receipt",
        )
        path = gold.regular(directory, "existing-cells.json")
        ep.require(
            path.stat().st_size <= gold.MAX_INDEX_BYTES and path.read_bytes() == ep.canonical(ids),
            "cache cell list",
        )
        if content is not None:
            check_cache(ref, expected, projections, revision, content, public_hub())
    snapshot = ref.complete if ids else ref.start
    same(load(directory, "graphrag-snapshot.json"), snapshot, "graph handoff")
    plan = fp.plan_factorial_cells(
        snapshot, fp.load_analysis_tranches(), existing_cell_ids=set(ids)
    )
    same(load(directory, "factorial-plan.json"), plan, "factorial plan")
    same(load(directory, "factorial-matrix.json"), fp.matrix_for_plan(plan), "matrix")
    return snapshot, plan, proof


def receive_metadata(
    directory: Path, run: Run, snapshot: Record, plan: Record, ref: Catalogue
) -> Record:
    """Retain prior failures but require a complete, current, successful matrix."""
    status = load(directory, "workflow-status.json")
    same(
        status,
        {
            **run.status(run.attempt),
            "record_type": "factorial_workflow_reconciliation",
            "status": "metadata_complete",
            "matrix_result": "success" if plan["shard_count"] else "skipped",
            "handoff_outcome": "success",
            "attempts_download_outcome": "success"
            if plan["shard_count"] or run.attempt > 1
            else "skipped",
            "reconciliation_outcome": "success",
        },
        "metadata workflow status",
    )
    required = {(row["tranche_id"], row["shard_index"]) for row in plan["shards"]}
    cold_keys = {(row["tranche_id"], row["shard_index"]) for row in ref.cold["shards"]}
    current: set[tuple[str, int]] = set()
    reports: Rows = []
    previous: Rows = []
    paths = sorted((directory / "receipts").glob("*"))
    ep.require(len(paths) <= 1024, "Gold attempt limit")
    for folder in paths:
        match = re.fullmatch(
            r"medallion-tranche-receipt-(.+)-(0|[1-9][0-9]*)-([1-9][0-9]*)", folder.name
        )
        if not match:
            raise ValueError("unexpected metadata receipt path")
        tranche, shard, attempt = match[1], int(match[2]), int(match[3])
        key = tranche, shard
        ep.require(
            attempt <= run.attempt and key in (required if attempt == run.attempt else cold_keys),
            "stale or foreign metadata attempt",
        )
        record = load(folder, "tranche-workflow-status.json")
        handoff, execution = record["handoff_outcome"], record["execution_outcome"]
        ep.require(
            (handoff == "success" and execution in {"success", "failure", "skipped", "cancelled"})
            or (handoff in {"failure", "skipped", "cancelled"} and execution == "skipped"),
            "invalid metadata attempt outcome",
        )
        same(
            record,
            {
                **run.status(attempt),
                "record_type": "factorial_workflow_attempt",
                "handoff_outcome": handoff,
                "execution_outcome": execution,
            },
            "metadata attempt",
        )
        success = handoff == execution == "success"
        if attempt == run.attempt:
            ep.require(success, "current metadata attempt failed")
            current.add(key)
        else:
            previous.append(
                {
                    "tranche_id": tranche,
                    "shard_index": shard,
                    "attempt": attempt,
                    "handoff": handoff,
                    "execution": execution,
                }
            )
        files = {p.name for p in folder.iterdir()}
        ep.require(
            files <= {"tranche-workflow-status.json", "tranche-receipt.json"},
            "metadata attempt inventory",
        )
        if "tranche-receipt.json" not in files:
            ep.require(not success, "missing metadata receipt")
            continue
        report = load(folder, "tranche-receipt.json")
        ep.require(
            (report["tranche_id"], report["shard_index"]) == key
            and report["attempt_id"] == f"run-{run.run_id}-attempt-{attempt}"
            and handoff == "success"
            and execution in {"success", "failure"}
            and (report["status"] == "metadata_only") == success,
            "metadata attempt binding",
        )
        if attempt < run.attempt:
            previous[-1]["receipt_sha256"] = gold.digest(report)
        reports.append(report)
    ep.require(current == required, "incomplete current metadata attempts")
    if not required and reports:
        # Another release may have populated the cache between attempts.
        # Check older cold evidence against the original matrix only.
        fp.reconcile_shards(ref.start, ref.cold, reports)
        reports = []
    observed = fp.reconcile_shards(snapshot, plan, reports)
    same(load(directory, "reconciliation.json"), observed, "shard reconciliation")
    ep.require(observed["all_shards_succeeded"] is True, "incomplete metadata")
    same(observed["updated_snapshot"], ref.complete, "Layer 3")
    return {
        "counts": observed["counts"],
        "reconciliation_sha256": gold.digest(observed),
        "shards": len(required),
        "prior_attempts": previous,
    }


def replay_attempt(
    task: Record, receipt: Record, run: Run, enabled: bool
) -> tuple[bool, str | None]:
    """Validate an attempt against the fixed orchestration naming and evidence contract."""
    consumer = task["consumer"]
    if not enabled:
        reasons = task["reason_codes"] or ["explicit_frozen_replay_opt_in_required"]
        same(
            receipt,
            science.empty_attempt(task, run.revision, "missing", "held", reasons),
            "disabled replay",
        )
        return True, ep.text(reasons[0])
    match = re.fullmatch(
        rf"run-{run.run_id}-attempt-([1-9][0-9]*)-{consumer}", receipt["attempt_id"]
    )
    if not match or int(match[1]) > run.attempt:
        raise ValueError("foreign replay attempt")
    latest = int(match[1]) == run.attempt
    if task["status"] == "held":
        same(
            receipt,
            science.empty_attempt(
                task, run.revision, receipt["attempt_id"], "held", task["reason_codes"]
            ),
            "held replay",
        )
        return latest, ep.text(task["reason_codes"][0])
    if receipt["status"] == "failed" and not latest:
        # Never publish arbitrary SDK text. Retain only the disposition and the evidence digest.
        failure = science.empty_attempt(
            task, run.revision, receipt["attempt_id"], "failed", receipt["reason_codes"]
        )
        if "workflow_run_id" in receipt:
            failure.update(
                workflow_run_id=receipt["workflow_run_id"],
                workflow_run_attempt=receipt["workflow_run_attempt"],
            )
        same(receipt, failure, "prior replay failure")
        return False, "prior_attempt_failed"
    ep.require(receipt["status"] in gold.SUCCESS, "incomplete replay family")
    fields = set(science.empty_attempt(task, run.revision, "missing", "held", ["validation"])) | {
        "receiving_mode",
        "provider_artifact",
        "provider_verification",
        "workflow_run_id",
        "workflow_run_attempt",
        "strict_run_id",
        "strict_run_attempt",
        "artifact_archive_sha256",
        "execution_receipt_sha256",
        "qualification_receipt_sha256",
        "strict_receipt_sha256",
    }
    mode = receipt["receiving_mode"]
    if mode == "verified_gold_cache":
        fields.add("cache_source")
        cache = ep.mapping(
            receipt["cache_source"],
            {"repo_id", "revision", "prefix", "content_id", "receipt_sha256"},
        )
        ep.sha(cache["revision"], 40)
        ep.sha(cache["receipt_sha256"])
        ep.require(
            cache["repo_id"] == ep.HUB_REPOSITORY
            and cache["prefix"] == gold.PREFIX + ep.sha(cache["content_id"]),
            "replay cache locator",
        )
    else:
        ep.require(
            receipt["source_revision"] == run.revision
            and mode in {"new_provider_run", "existing_provider_run"},
            "replay provider revision",
        )
    ep.require((mode == "new_provider_run") == (receipt["status"] == "passed"), "replay origin")
    ep.mapping(receipt, fields)
    for key in (
        "execution_receipt_sha256",
        "qualification_receipt_sha256",
        "strict_receipt_sha256",
    ):
        ep.sha(receipt[key])
    return latest, None


def receive_science(directory: Path, run: Run, plan: Record, ref: Catalogue) -> tuple[Record, Rows]:
    manifest = gold.validate_export(directory, source_revision=run.revision)
    frozen = load(directory, "plan.json")
    science.validate_plan(frozen)
    enabled = frozen["execution_enabled"]
    ep.require(
        frozen["orchestration_run_id"] == run.run_id
        and frozen["orchestration_run_attempt"] == run.attempt
        and frozen["metadata_plan_sha256"] == gold.digest(plan)
        and enabled is frozen["execute_frozen_replays_requested"]
        and not (enabled and run.preview),
        "scientific handoff",
    )
    same(
        frozen["held_factorial_cells"],
        [
            {
                "cell_id": row["cell_id"],
                "tier": plan["tier"],
                "status": "held",
                "reason_codes": [FACTORIAL_HOLD],
            }
            for row in plan["cells"]
        ],
        "scientific hold coverage",
    )
    tasks = {row["consumer"]: row for row in frozen["tasks"]}
    index = manifest["index"]
    rows = gold.read_index(
        gold.regular(directory, gold.INDEX_NAME), index["sha256"], index["size_bytes"]
    )
    current: list[str] = []
    families: Rows = []
    for row in rows:
        consumer = row["consumer"]
        receipt = load(directory, row["receipt_path"])
        latest, reason = replay_attempt(tasks[consumer], receipt, run, enabled)
        if latest:
            current.append(consumer)
        history = ref.history.get(consumer)
        if history and row["status"] in gold.SUCCESS:
            ep.require(
                row["output_family_sha256"] == history["output_family_sha256"],
                "different historical and replay families",
            )
        families.append(
            {
                **{
                    k: row[k]
                    for k in (
                        "consumer",
                        "cell_id",
                        "tier",
                        "attempt_id",
                        "status",
                        "source_revision",
                        "workflow_run_id",
                        "workflow_run_attempt",
                        "receipt_sha256",
                        "protocol_sha256",
                        "input_objects_sha256",
                        "software_sha256",
                        "parameters_sha256",
                        "expected_outputs",
                        "complete_outputs",
                        "held_outputs",
                        "failed_outputs",
                        "null_outputs",
                        "output_family_sha256",
                        "fresh_numerical_execution",
                    )
                },
                "reason": reason,
                "strict_run_id": receipt.get("strict_run_id"),
                "strict_run_attempt": receipt.get("strict_run_attempt"),
                "family_unit": "registered_output_objects",
                "historical_release_id": history["release_id"] if history else None,
                "historical_revision": history["source"]["revision"] if history else None,
                "historical_receipt_sha256": history["payload_sha256"] if history else None,
                "historical_outputs": history["family"]["complete"] if history else None,
                "scientific_admission": False,
            }
        )
    ep.require(sorted(current) == sorted(gold.CONSUMERS), "missing current replay attempt")
    return manifest, families


def build(
    graph_dir: Path, metadata_dir: Path, scientific_dir: Path, output: Path, run: Run
) -> Record:
    """Reconstruct every public byte from a fixed checkout and the three original carriers."""
    ref = catalogue(graph_dir, run)
    output.mkdir()
    projections = ref.write_metadata(output)
    snapshot, plan, cache = plan_input(graph_dir, run, ref, output, projections)
    metadata = receive_metadata(metadata_dir, run, snapshot, plan, ref)
    verified, families = receive_science(scientific_dir, run, plan, ref)
    projections[FAMILIES] = write_table(output, FAMILIES, families)
    (output / "NOTICE.md").write_text(NOTICE, encoding="utf-8", newline="\n")
    content = {
        "schema_version": 1,
        "record_type": "medallion_gold",
        "result_scope": SCOPE,
        "source_revision": run.revision,
        "orchestration_run_id": run.run_id,
        "orchestration_run_attempt": run.attempt,
        "preview": run.preview,
        "metadata_key": ref.key,
        "metadata_plan_sha256": gold.digest(plan),
        "input_graph_rev": plan["graph_rev"],
        "snapshot_id": ref.complete["snapshot_id"],
        "metadata": metadata,
        "cache": cache,
        "scientific_admission": False,
        "held_scientific_cells": plan["total_cells"],
        "historical_families": len(ref.history),
        "scientific_export_id": verified["content_id"],
        "replay_attempts": verified["index"]["status_counts"],
        "silver_check_sha256": ref.silver_check_sha256,
        "silver_key_check_sha256": ref.silver_key_check_sha256,
        "tables": projections,
        "pyarrow": gold.PYARROW_VERSION,
        "objects": [gold.file_record(output, name) for name in sorted(set(FILES) - {MANIFEST})],
    }
    manifest = {**content, "content_id": gold.digest(content)}
    science.save(output / MANIFEST, manifest)
    return manifest


def verify_public(directory: Path, expected: Record) -> None:
    """Only the manifest independently rebuilt by the trusted receiver is authoritative."""
    public_prefix(expected)
    ep.require({p.name for p in directory.iterdir()} == set(FILES), "unexpected public Gold files")
    ep.require(
        [row["path"] for row in expected["objects"]] == sorted(set(FILES) - {MANIFEST}),
        "unexpected Gold inventory",
    )
    path = gold.regular(directory, MANIFEST)
    ep.require(
        path.stat().st_size <= gold.MAX_INDEX_BYTES and path.read_bytes() == ep.canonical(expected),
        "public manifest mismatch",
    )
    pa, pq = gold.arrow_libraries()
    for pin in expected["objects"]:
        name = pin["path"]
        same(gold.file_record(directory, name), pin, "public object")
        if name in COLUMNS:
            # Decode only bytes already matched to the freshly generated object.
            reader = pq.ParquetFile(directory / name)
            ep.require(
                reader.schema_arrow.equals(schema(pa, name), check_metadata=True),
                "public Gold schema",
            )
            rows = reader.read().to_pylist()
            same(
                table_summary(name, rows),
                expected["tables"][name],
                "public Gold rows",
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("cache", "build"))
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("--scientific", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        run = Run(
            os.environ["GITHUB_SHA"],
            int(os.environ["GITHUB_RUN_ID"]),
            int(os.environ["GITHUB_RUN_ATTEMPT"]),
            os.environ["GITHUB_EVENT_NAME"] == "pull_request",
        )
        if args.command == "cache":
            receipt = prepare_cache(args.graph, run)
        else:
            manifest = build(args.graph, args.metadata, args.scientific, args.out, run)
            if not run.preview:
                verify_public(args.out, manifest)
                science.verify_export_providers(
                    args.scientific, gold.validate_export(args.scientific)
                )
            receipt = {
                "content_id": manifest["content_id"],
                "metadata": manifest["metadata"]["counts"],
                "replay_attempts": manifest["replay_attempts"],
                "preview": run.preview,
            }
        print(ep.canonical(receipt).decode())
    except Exception as error:
        # Never print SDK errors, redirects, row values or arbitrary receipt text.
        print(f"Gold {args.command} failed ({type(error).__name__})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
