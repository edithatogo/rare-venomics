#!/usr/bin/env python3
"""Typed immutable Gold result families; structural validation grants no new admission."""

from __future__ import annotations

import importlib
import json
import shutil
from pathlib import Path
from typing import Any, cast

import experiment_pipeline as ep
import silver_feature_lake as silver
import silver_gene_identifiers as genes
import venomics_requalification as vreq

ROOT = Path(__file__).resolve().parents[1]
SILVER_REVIEW = (
    "research/qualification/silver-multimodality-2026-12-26/bounded-read-review-2026-12-27.json"
)
SILVER_READER = (
    *genes.SOURCES,
    *silver.PROBE_SOURCES,
    "scripts/dense_encoder.py",
    SILVER_REVIEW,
    "research/qualification/silver-multimodality-2026-12-26/receive_plan.py",
    "research/qualification/methylation-silver-2026-12-26/inspect_tables.py",
    "scripts/graphrag_snapshot.py",
    "scripts/methylation_silver.py",
)
CODE = (
    "scripts/gold_result_index.py",
    "scripts/medallion_gold.py",
    "research/qualification/medallion-gold-2026-12-26/study-reports.json",
    "research/registries/analysis-tranches.json",
    *SILVER_READER,
    "research/qualification/silver-multimodality-2026-12-26/verify_public_keys.py",
    "research/qualification/methylation-silver-2026-12-26/public_projection.py",
    "research/qualification/methylation-silver-2026-12-26/matrix.py",
    "research/qualification/silver-multimodality-2026-12-26/proteomics-publication-receiving-2026-12-27.json",
    "research/qualification/silver-multimodality-2026-12-26/proteomics-normalization.json",
    ".github/workflows/reusable-graphrag-build.yml",
    ".github/workflows/reusable-analysis-tranche.yml",
    "scripts/scientific_tranche_pipeline.py",
    "scripts/experiment_pipeline.py",
    "scripts/factorial_pipeline.py",
    "scripts/model_eval.py",
    "scripts/named_artifact_receiving.py",
    "scripts/layered_hybrid_graphrag.py",
    "scripts/silver_feature_lake.py",
    "scripts/study_graph_sources.py",
    "scripts/dataset_backup_inventory.py",
    "scripts/publisher_strict_gate.py",
    "scripts/publish_limma_replay_evidence.py",
    "scripts/venomics_requalification.py",
    "research/experiments/pipeline.json",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pipeline.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    ".github/workflows/publish-hf.yml",
    ".github/workflows/medallion-graphrag-orchestrator.yml",
)
SOURCE_MANIFESTS = (
    "research/releases/2026-12-11-v01-public-sources/manifest.json",
    "research/releases/2026-12-11-v02-animal-originals/manifest.json",
    "research/releases/2026-12-11-t06-response-originals/manifest.json",
)
INDEX_NAME = "results_index.parquet"
MAX_ROWS = 256
MAX_FILES = 512
MAX_BYTES = 128 * 1024 * 1024
MAX_INDEX_BYTES = 4 * 1024 * 1024
MAX_INDEX_DECODED_BYTES = 16 * 1024 * 1024
PYARROW_VERSION = "26.0.1"
PREFIX = "gold/scientific-results/v1/"
CONSUMERS = {"first-results": 5, "vit": 3}
STATUSES = {"passed", "cached", "held", "failed", "missing"}
FIELDS = (
    ("schema_version", "int32", False),
    ("cell_id", "string", False),
    ("consumer", "string", False),
    ("tier", "string", False),
    ("status", "string", False),
    ("attempt_id", "string", False),
    ("binding_sha256", "string", False),
    ("input_objects_sha256", "string", False),
    ("software_sha256", "string", False),
    ("protocol_sha256", "string", False),
    ("parameters_sha256", "string", False),
    ("source_revision", "string", False),
    ("workflow_run_id", "int64", True),
    ("workflow_run_attempt", "int32", True),
    ("expected_outputs", "int32", False),
    ("complete_outputs", "int32", False),
    ("held_outputs", "int32", False),
    ("failed_outputs", "int32", False),
    ("null_outputs", "int32", False),
    ("output_family_sha256", "string", True),
    ("receipt_path", "string", False),
    ("receipt_sha256", "string", False),
    ("fresh_numerical_execution", "bool", False),
    ("reason_codes_json", "string", False),
)
SUCCESS = {"passed", "cached"}


def digest(value: object) -> str:
    return ep.digest(ep.canonical(value))


def strict(path: Path, *, limit: int = MAX_INDEX_BYTES) -> dict[str, Any]:
    value, _ = ep.load(path, max_bytes=limit)
    return cast(dict[str, Any], value)


def regular(root: Path, name: str) -> Path:
    return ep.regular(root, ep.relative(name))


def source_paths(root: Path = ROOT) -> tuple[str, ...]:
    """Complete fixed implementation, runtime, freeze and accepted-output closure."""
    names = set(CODE) | set(SOURCE_MANIFESTS) | set(vreq.SUPPORT) | {vreq.ADDENDUM}
    for lane in sorted(CONSUMERS):
        spec = vreq.LANES[lane]
        analysis, release = str(spec["analysis"]), str(spec["release"])
        freeze_path = analysis + "/freeze.json"
        freeze = strict(regular(root, freeze_path))
        names.add(freeze_path)
        names.update(ep.mapping(freeze["code_and_evidence"]))
        names.update(
            release + "/" + leaf for leaf in ("manifest.json", "N2.json", "execution.json")
        )
        names.update(
            release + "/payloads/" + name + (".gz" if name.endswith(".csv") else "")
            for name in spec["outputs"]
        )
        if lane == "first-results":
            names.update(
                analysis + "/" + stream + "/n1.json" for stream in ("v01", "bothrops", "t06")
            )
        else:
            names.add(analysis + "/t06/n1.json")
    return tuple(sorted(names))


def file_record(root: Path, name: str) -> dict[str, Any]:
    path = regular(root, name)
    size = path.stat().st_size
    ep.require(size <= MAX_BYTES, "Gold object exceeds bound")
    return {"path": name, "size_bytes": size, "sha256": ep.digest(path.read_bytes())}


def expected_outputs(receiver: str, root: Path = ROOT) -> list[dict[str, Any]]:
    ep.require(receiver in CONSUMERS, "unknown scientific consumer")
    values = vreq.historical_outputs(root, receiver)
    ep.require(len(values) == CONSUMERS[receiver], "complete frozen family changed")
    return [
        {"path": name, "size_bytes": row["size_bytes"], "sha256": row["sha256"]}
        for name, row in sorted(values.items())
    ]


def validate_row(value: object) -> dict[str, Any]:
    row = cast(dict[str, Any], ep.mapping(value, {name for name, _, _ in FIELDS}))
    ep.require(type(row["schema_version"]) is int and row["schema_version"] == 1, "Gold schema")
    ep.require(row["consumer"] in CONSUMERS, "unknown Gold consumer")
    ep.require(row["tier"] == "confirmatory_frozen", "Gold tier differs")
    ep.require(row["status"] in STATUSES, "Gold status differs")
    ep.identifier(row["attempt_id"])
    for name in (
        "cell_id",
        "binding_sha256",
        "input_objects_sha256",
        "software_sha256",
        "protocol_sha256",
        "parameters_sha256",
        "receipt_sha256",
    ):
        ep.sha(row[name])
    ep.sha(row["source_revision"], 40)
    ep.require(
        row["cell_id"] == row["binding_sha256"],
        "cell identity differs from exact scientific binding",
    )
    for name in (
        "expected_outputs",
        "complete_outputs",
        "held_outputs",
        "failed_outputs",
        "null_outputs",
    ):
        ep.require(type(row[name]) is int and row[name] >= 0, "invalid full-family count")
    ep.require(row["expected_outputs"] == CONSUMERS[row["consumer"]], "family denominator changed")
    ep.require(
        sum(
            row[name]
            for name in ("complete_outputs", "held_outputs", "failed_outputs", "null_outputs")
        )
        == row["expected_outputs"],
        "family outcomes do not reconcile",
    )
    ep.require(type(row["fresh_numerical_execution"]) is bool, "invalid execution scope")
    expected_path = f"receipts/{row['cell_id']}/{row['attempt_id']}.json"
    ep.require(row["receipt_path"] == expected_path, "receipt locator differs")
    reasons = json.loads(
        ep.text(row["reason_codes_json"]),
        object_pairs_hook=ep.unique,
        parse_constant=ep.reject_constant,
    )
    ep.strings(reasons)
    ep.require(ep.canonical(reasons).decode() == row["reason_codes_json"], "noncanonical reasons")
    if row["status"] in SUCCESS:
        ep.require(
            row["complete_outputs"] == row["expected_outputs"], "partial family cannot cache"
        )
        ep.sha(row["output_family_sha256"])
        for name in ("workflow_run_id", "workflow_run_attempt"):
            ep.require(type(row[name]) is int and row[name] > 0, "missing actual workflow identity")
        ep.require(not reasons, "completed family retains blocking reasons")
        ep.require(
            row["fresh_numerical_execution"] is (row["status"] == "passed"),
            "cached output is not fresh execution",
        )
    else:
        ep.require(
            row["complete_outputs"] == 0
            and row["null_outputs"] == 0
            and row["held_outputs"]
            == (row["expected_outputs"] if row["status"] in {"held", "missing"} else 0)
            and row["failed_outputs"]
            == (row["expected_outputs"] if row["status"] == "failed" else 0),
            "unverified family cannot report complete output objects",
        )
        ep.require(row["output_family_sha256"] is None, "unverified output has no cache identity")
        ep.require(row["fresh_numerical_execution"] is False and bool(reasons), "unexecuted scope")
        for name in ("workflow_run_id", "workflow_run_attempt"):
            ep.require(
                row[name] is None or (type(row[name]) is int and row[name] > 0),
                "invalid attempted workflow identity",
            )
    return row


def arrow_libraries() -> tuple[Any, Any]:
    pa = importlib.import_module("pyarrow")
    ep.require(pa.__version__ == PYARROW_VERSION, "unqualified Gold PyArrow version")
    return pa, importlib.import_module("pyarrow.parquet")


def arrow_schema(pa: Any) -> Any:
    return pa.schema(
        [
            pa.field(name, getattr(pa, "bool_" if kind == "bool" else kind)(), nullable=nullable)
            for name, kind, nullable in FIELDS
        ],
        metadata={b"rare_venomics_gold_schema": b"scientific-result-families-v1"},
    )


def write_index(rows: list[dict[str, Any]], path: Path) -> dict[str, Any]:
    ep.require(0 < len(rows) <= MAX_ROWS, "Gold row bound")
    ordered = sorted(
        (validate_row(row) for row in rows), key=lambda r: (r["cell_id"], r["attempt_id"])
    )
    keys = [(row["cell_id"], row["attempt_id"]) for row in ordered]
    ep.require(len(keys) == len(set(keys)), "duplicate result attempt")
    ep.require(not path.exists() and not path.is_symlink(), "Gold index already exists")
    pa, pq = arrow_libraries()
    table = pa.Table.from_pylist(ordered, schema=arrow_schema(pa))
    with path.open("xb") as stream:
        pq.write_table(table, stream, compression="zstd", version="2.6")
    ep.require(path.stat().st_size <= MAX_INDEX_BYTES, "Gold index exceeds bound")
    size_bytes = path.stat().st_size
    sha256 = ep.digest(path.read_bytes())
    pin = {"size_bytes": size_bytes, "sha256": sha256}
    actual = read_index(path, sha256, size_bytes)
    ep.require(actual == ordered, "Parquet logical round trip differs")
    return {
        **pin,
        "rows": len(ordered),
        "logical_rows_sha256": digest(ordered),
        "status_counts": {
            status: sum(row["status"] == status for row in ordered) for status in sorted(STATUSES)
        },
    }


def read_index(path: Path, expected_sha256: str, expected_size_bytes: int) -> list[dict[str, Any]]:
    ep.sha(expected_sha256)
    ep.require(
        type(expected_size_bytes) is int and 0 < expected_size_bytes <= MAX_INDEX_BYTES,
        "Gold index size bound",
    )
    ep.model_eval.verify_artifact(path, expected_size_bytes, expected_sha256)
    pa, pq = arrow_libraries()
    parquet = pq.ParquetFile(path)
    metadata = parquet.metadata
    ep.require(metadata is not None, "Gold Parquet metadata missing")
    ep.require(
        type(metadata.num_rows) is int
        and 0 < metadata.num_rows <= MAX_ROWS
        and type(metadata.num_row_groups) is int
        and 0 < metadata.num_row_groups <= MAX_ROWS,
        "Gold Parquet metadata row bound",
    )
    ep.require(
        parquet.schema_arrow.equals(arrow_schema(pa), check_metadata=True),
        "Gold Arrow schema differs",
    )
    expanded = 0
    declared_rows = 0
    for number in range(metadata.num_row_groups):
        group = metadata.row_group(number)
        ep.require(
            type(group.num_rows) is int
            and group.num_rows > 0
            and type(group.total_byte_size) is int
            and group.total_byte_size > 0,
            "invalid Gold Parquet row-group metadata",
        )
        declared_rows += group.num_rows
        expanded += group.total_byte_size
        ep.require(expanded <= MAX_INDEX_DECODED_BYTES, "Gold Parquet expansion exceeds bound")
    ep.require(declared_rows == metadata.num_rows, "Gold Parquet row-group denominator differs")
    table = parquet.read()
    ep.require(
        table.schema.equals(arrow_schema(pa), check_metadata=True), "Gold Arrow schema differs"
    )
    ep.require(table.num_rows == metadata.num_rows, "Gold materialized row count differs")
    rows = [validate_row(row) for row in table.to_pylist()]
    ep.require(
        rows == sorted(rows, key=lambda r: (r["cell_id"], r["attempt_id"])),
        "Gold index order differs",
    )
    ep.require(
        len({(row["cell_id"], row["attempt_id"]) for row in rows}) == len(rows),
        "duplicate Gold row",
    )
    return rows


def row_for_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    binding = receipt["binding"]
    family = receipt["family"]
    return validate_row(
        {
            "schema_version": 1,
            "cell_id": receipt["cell_id"],
            "consumer": receipt["consumer"],
            "tier": binding["tier"],
            "status": receipt["status"],
            "attempt_id": receipt["attempt_id"],
            "binding_sha256": digest(binding),
            "input_objects_sha256": binding["input_objects_sha256"],
            "software_sha256": binding["software_sha256"],
            "protocol_sha256": binding["protocol_sha256"],
            "parameters_sha256": binding["parameters_sha256"],
            "source_revision": receipt["source_revision"],
            "workflow_run_id": receipt.get("workflow_run_id"),
            "workflow_run_attempt": receipt.get("workflow_run_attempt"),
            "expected_outputs": family["expected"],
            "complete_outputs": family["complete"],
            "held_outputs": family["held"],
            "failed_outputs": family["failed"],
            "null_outputs": family["null"],
            "output_family_sha256": receipt.get("output_family_sha256"),
            "receipt_path": f"receipts/{receipt['cell_id']}/{receipt['attempt_id']}.json",
            "receipt_sha256": digest(receipt),
            "fresh_numerical_execution": receipt["fresh_numerical_execution"],
            "reason_codes_json": ep.canonical(receipt["reason_codes"]).decode(),
        }
    )


def validate_receipt(
    receipt: dict[str, Any], task: dict[str, Any], family_dir: Path | None, *, root: Path = ROOT
) -> dict[str, Any]:
    ep.require(
        type(receipt["schema_version"]) is int
        and receipt["schema_version"] == 1
        and receipt["record_type"] == "scientific_family_attempt"
        and receipt["consumer"] == task["consumer"]
        and ep.canonical(receipt["binding"]) == ep.canonical(task["binding"])
        and receipt["cell_id"] == task["cell_id"]
        and receipt["scientific_admission"] is False,
        "scientific receipt binding differs",
    )
    family = ep.mapping(
        receipt["family"], {"unit", "expected", "complete", "held", "failed", "null"}
    )
    ep.require(family["unit"] == "registered_output_objects", "scientific family unit differs")
    row = row_for_receipt(receipt)
    if row["status"] in SUCCESS:
        ep.require(task["status"] == "ready", "held task cannot supply a cache result")
        ep.require(
            ep.sha(receipt.get("artifact_archive_sha256"))
            == ep.mapping(receipt.get("provider_artifact")).get("sha256"),
            "provider archive hash differs",
        )
        for key in ("strict_run_id", "strict_run_attempt"):
            ep.require(type(receipt.get(key)) is int and receipt[key] > 0, "invalid Strict run")
        expected = expected_outputs(task["consumer"], root)
        ep.require(
            ep.canonical(receipt["outputs"]) == ep.canonical(expected),
            "complete output family differs",
        )
        ep.require(
            receipt["output_family_sha256"] == digest(expected), "output family hash differs"
        )
        ep.require(family_dir is not None, "full result bytes required")
        assert family_dir is not None
        names = {
            p.relative_to(family_dir).as_posix()
            for p in family_dir.rglob("*")
            if p.is_file() or p.is_symlink()
        }
        ep.require(names == {row["path"] for row in expected}, "missing or extra family files")
        for output in expected:
            ep.model_eval.verify_artifact(
                regular(family_dir, output["path"]), output["size_bytes"], output["sha256"]
            )
        ep.require(
            receipt.get("result_scope") == "verified_frozen_replay"
            and receipt.get("provider_verification") == "fixed_workflow_source_and_complete_family",
            "result scope differs",
        )
    else:
        ep.require(receipt.get("outputs") == [], "unverified attempt cannot publish result bytes")
    return row


def _export_tasks(plan: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Require every planned family, allowing multiple attempts for a single cell."""
    tasks = {task["cell_id"]: task for task in plan["tasks"]}
    ep.require(
        len(tasks) == len(plan["tasks"]) and tasks.keys() == {row["cell_id"] for row in rows},
        "Gold task coverage differs",
    )
    if (
        plan["execution_enabled"] is not True
        or plan["execute_frozen_replays_requested"] is not True
    ):
        ep.require(
            not any(row["status"] in SUCCESS for row in rows), "scientific execution disabled"
        )
    return tasks


def write_export(
    plan: dict[str, Any], attempts: list[dict[str, Any]], output: Path
) -> dict[str, Any]:
    ep.require(not output.exists() and not output.is_symlink(), "Gold export must be fresh")
    ep.require(0 < len(attempts) <= MAX_ROWS, "attempt bound")
    tasks = _export_tasks(plan, [item["receipt"] for item in attempts])
    output.mkdir(parents=True)
    (output / "plan.json").write_bytes(ep.canonical(plan))
    rows: list[dict[str, Any]] = []
    for item in attempts:
        receipt = cast(dict[str, Any], item["receipt"])
        task = tasks[receipt["cell_id"]]
        family_dir = cast(Path | None, item.get("family_dir"))
        row = validate_receipt(receipt, task, family_dir)
        target = output / row["receipt_path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(ep.canonical(receipt))
        if row["status"] in SUCCESS:
            assert family_dir is not None
            for pin in receipt["outputs"]:
                name = f"families/{row['cell_id']}/{row['attempt_id']}/{pin['path']}"
                destination = output / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                with regular(family_dir, pin["path"]).open("rb") as source:
                    with destination.open("xb") as sink:
                        shutil.copyfileobj(source, sink)
        rows.append(row)
    index = write_index(rows, output / INDEX_NAME)
    names = sorted(p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file())
    objects = [file_record(output, name) for name in names]
    ep.require(
        len(objects) < MAX_FILES and sum(row["size_bytes"] for row in objects) <= MAX_BYTES,
        "export bound",
    )
    content = {
        "schema_version": 1,
        "record_type": "scientific_gold_export",
        "source_revision": plan["source_revision"],
        "orchestration_run_id": plan["orchestration_run_id"],
        "orchestration_run_attempt": plan["orchestration_run_attempt"],
        "plan_sha256": digest(plan),
        "index": {"path": INDEX_NAME, **index},
        "objects": objects,
        "scientific_admission": False,
        "result_scope": "existing_frozen_families_only",
    }
    manifest = {**content, "content_id": digest(content)}
    manifest_raw = ep.canonical(manifest)
    ep.require(
        sum(row["size_bytes"] for row in objects) + len(manifest_raw) <= MAX_BYTES,
        "complete export byte bound",
    )
    (output / "output-manifest.json").write_bytes(manifest_raw)
    validate_export(output, source_revision=plan["source_revision"])
    return manifest


def validate_export(bundle: Path, *, source_revision: str | None = None) -> dict[str, Any]:
    manifest = strict(regular(bundle, "output-manifest.json"))
    ep.mapping(
        manifest,
        {
            "schema_version",
            "record_type",
            "source_revision",
            "orchestration_run_id",
            "orchestration_run_attempt",
            "plan_sha256",
            "index",
            "objects",
            "scientific_admission",
            "result_scope",
            "content_id",
        },
    )
    ep.require(
        type(manifest["schema_version"]) is int
        and manifest["schema_version"] == 1
        and manifest["record_type"] == "scientific_gold_export"
        and manifest["scientific_admission"] is False
        and manifest["result_scope"] == "existing_frozen_families_only",
        "Gold manifest scope differs",
    )
    content = {key: value for key, value in manifest.items() if key != "content_id"}
    ep.require(manifest["content_id"] == digest(content), "Gold manifest identity differs")
    ep.sha(manifest["source_revision"], 40)
    if source_revision is not None:
        ep.require(manifest["source_revision"] == source_revision, "Gold source differs")
    objects = cast(list[dict[str, Any]], ep.sequence(manifest["objects"]))
    ep.require(0 < len(objects) < MAX_FILES, "Gold object count bound")
    for row in objects:
        ep.mapping(row, {"path", "size_bytes", "sha256"})
        ep.require(
            type(row["size_bytes"]) is int and 0 <= row["size_bytes"] <= MAX_BYTES,
            "Gold object size bound",
        )
        ep.sha(row["sha256"])
    names = [ep.relative(row["path"]) for row in objects]
    ep.require(
        len(names) == len(set(names)) and names == sorted(names), "Gold inventory order/duplicates"
    )
    actual = {
        p.relative_to(bundle).as_posix() for p in bundle.rglob("*") if p.is_file() or p.is_symlink()
    }
    ep.require(actual == set(names) | {"output-manifest.json"}, "Gold export inventory differs")
    ep.require(
        sum(row["size_bytes"] for row in objects)
        + regular(bundle, "output-manifest.json").stat().st_size
        <= MAX_BYTES,
        "Gold export size bound",
    )
    for row in objects:
        ep.require(file_record(bundle, row["path"]) == row, "Gold object hash differs")
    plan = strict(regular(bundle, "plan.json"))
    ep.require(digest(plan) == manifest["plan_sha256"], "Gold plan hash differs")
    ep.require(plan["source_revision"] == manifest["source_revision"], "Gold plan source differs")
    for key in ("orchestration_run_id", "orchestration_run_attempt"):
        ep.require(
            type(manifest[key]) is int
            and manifest[key] >= 0
            and type(plan[key]) is int
            and plan[key] == manifest[key],
            "Gold orchestration binding differs",
        )
    index = cast(
        dict[str, Any],
        ep.mapping(
            manifest["index"],
            {"path", "size_bytes", "sha256", "rows", "logical_rows_sha256", "status_counts"},
        ),
    )
    ep.require(index["path"] == INDEX_NAME, "Gold index name differs")
    rows = read_index(regular(bundle, INDEX_NAME), index["sha256"], index["size_bytes"])
    ep.require(
        type(index["rows"]) is int
        and len(rows) == index["rows"]
        and digest(rows) == index["logical_rows_sha256"]
        and ep.canonical(index["status_counts"])
        == ep.canonical(
            {status: sum(row["status"] == status for row in rows) for status in STATUSES}
        ),
        "Gold logical rows differ",
    )
    tasks = _export_tasks(plan, rows)
    accounted = {"plan.json", INDEX_NAME}
    for row in rows:
        if row["status"] == "passed":
            ep.require(
                row["source_revision"] == manifest["source_revision"], "fresh result source differs"
            )
        receipt = strict(regular(bundle, row["receipt_path"]))
        ep.require(digest(receipt) == row["receipt_sha256"], "Gold receipt differs")
        task = tasks[row["cell_id"]]
        prefix = f"families/{row['cell_id']}/{row['attempt_id']}"
        family_dir = bundle / prefix if row["status"] in SUCCESS else None
        ep.require(validate_receipt(receipt, task, family_dir) == row, "Gold row/receipt differs")
        accounted.add(row["receipt_path"])
        accounted.update(prefix + "/" + obj["path"] for obj in receipt["outputs"])
    ep.require(accounted == set(names), "unregistered Gold export object")
    return manifest
