#!/usr/bin/env python3
"""Assemble the fixed eight EN07 execution batches without changing native rows."""

# SPDX-FileCopyrightText: Rare Venomics contributors
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any, TypeAlias, TypeGuard, cast

# JSON values remain heterogeneous at the transport boundary; the validators
# below check their exact runtime shapes before assembling any native records.
JsonObject: TypeAlias = dict[str, Any]
NativeFiles: TypeAlias = dict[str, bytes]
Metadata: TypeAlias = dict[str, str]
GroupedRows: TypeAlias = dict[str, dict[str, list[bytes]]]
ParsedRows: TypeAlias = dict[str, dict[str, list[list[str]]]]

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "scripts/tests/meth_enrichment_known_truth.R"
ASSEMBLER = Path(__file__).resolve()
BATCH_COUNT = 8
MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_BATCH_BYTES = 64 * 1024 * 1024
MAX_INPUT_BYTES = 512 * 1024 * 1024
MAX_OUTPUT_BYTES = 256 * 1024 * 1024
MAX_JSON_BYTES = 256 * 1024
MAX_LINE_BYTES = 4096
PARTITION = "replicate_minus_one_modulo_8"
SCENARIOS = (
    ("balanced-null-threshold", 1, 1, "threshold", 512),
    ("density-null-threshold", 2, 1, "threshold", 512),
    ("shared-null-threshold", 3, 1, "threshold", 512),
    ("combined-null-threshold", 4, 1, "threshold", 512),
    ("combined-null-top", 4, 1, "top", 512),
    ("combined-weak-threshold", 4, 2, "threshold", 128),
    ("combined-strong-threshold", 4, 5, "threshold", 128),
    ("combined-weak-top", 4, 2, "top", 128),
    ("combined-strong-top", 4, 5, "top", 128),
)
SETS = tuple(f"block-{index:02d}" for index in range(1, 9)) + ("overlap", "high", "low")
COMMON_FILES = (
    "packages.tsv",
    "native-function-flat.R",
    "native-function-mapped.R",
    "native-function-pwf.R",
    "native-function-gsameth.R",
    "native-functions.tsv",
    "scenarios.tsv",
    "planned.tsv",
    "planned-results.tsv",
    "identities.tsv",
    "sets.tsv",
    "set-truth.tsv",
    "probes.tsv",
    "pairs.tsv",
    "native-flat.tsv",
    "streams.tsv",
    "intervals.tsv",
)
DYNAMIC_HEADERS = {
    "selected.tsv": ("case_id", "probe"),
    "truth-genes.tsv": (
        "case_id",
        "gene",
        "selected",
        "frequency",
        "equivalent",
        "fractional",
        "pwf",
    ),
    "native-results.tsv": (
        "case_id",
        "set_id",
        "N",
        "fractional_DE",
        "DE",
        "draws",
        "odds",
        "raw_p",
        "raw_fdr",
        "status",
    ),
    "case-status.tsv": ("case_id", "selected_probes", "status", "reason"),
}
PLAN_HEADER = ("case_id", "scenario", "layout", "effect", "selection", "replicate")
FILES = frozenset(
    (
        *COMMON_FILES,
        *DYNAMIC_HEADERS,
        "metadata.tsv",
        "sha256sums.txt",
        "assigned-cases.tsv",
        "assigned-results.tsv",
    )
)
BATCH_METADATA = {
    "execution_mode": "disjoint_batch",
    "batch_count": "8",
    "partition_rule": PARTITION,
    "assigned_cases": "384",
    "assigned_set_results": "4224",
    "budget_scope": "per_native_R_invocation",
}
PINS = {
    "missMethyl": "1.44.0",
    "BiasedUrn": "2.0.12",
    "limma": "3.66.0",
    "org.Hs.eg.db": "3.22.0",
}
HOLDS = (
    "standalone_qualification",
    "replacement",
    "scientific_admission",
    "sample_admission",
    "performance_acceptance",
    "production_default_changed",
)
STATUSES = ("computed", "native_error", "undefined_native", "budget_not_run")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def read_bounded(path: Path, limit: int) -> bytes:
    require(path.is_file() and not path.is_symlink(), f"not a regular input: {path.name}")
    require(path.stat().st_size <= limit, f"input exceeds byte cap: {path.name}")
    with path.open("rb") as stream:
        value = stream.read(limit + 1)
    require(len(value) <= limit, f"input grew beyond byte cap: {path.name}")
    return value


def tsv(value: bytes, header: tuple[str, ...]) -> list[tuple[list[str], bytes]]:
    require(
        value.endswith(b"\n") and b"\r" not in value and b"\x00" not in value,
        "invalid TSV framing",
    )
    lines = value.splitlines(keepends=True)
    require(
        bool(lines) and lines[0] == ("\t".join(header) + "\n").encode(),
        "unexpected TSV header",
    )
    result: list[tuple[list[str], bytes]] = []
    for line in lines[1:]:
        require(len(line) <= MAX_LINE_BYTES, "TSV line exceeds byte cap")
        fields = line[:-1].decode("utf-8").split("\t")
        require(len(fields) == len(header), "unexpected TSV column count")
        result.append((fields, line))
    return result


def key_values(value: bytes, header: tuple[str, str]) -> dict[str, str]:
    result: Metadata = {}
    for fields, _ in tsv(value, header):
        require(fields[0] not in result, "duplicate TSV key")
        result[fields[0]] = fields[1]
    return result


def encode_tsv(header: tuple[str, ...], rows: Iterable[Iterable[str]]) -> bytes:
    return ("\t".join(header) + "\n" + "".join("\t".join(row) + "\n" for row in rows)).encode()


def frozen_plan() -> list[tuple[str, ...]]:
    # This independent catalog is an execution-axis check, not a statistical oracle.
    return [
        (f"{name}--{replicate:04d}", name, str(layout), str(effect), selector, str(replicate))
        for replicate in range(1, 513)
        for name, layout, effect, selector, count in SCENARIOS
        if replicate <= count
    ]


def assigned_plan(index: int) -> list[tuple[str, ...]]:
    require(type(index) is int and 0 <= index < BATCH_COUNT, "invalid fixed batch index")
    return [row for row in frozen_plan() if (int(row[5]) - 1) % BATCH_COUNT == index]


def verify_manifest(files: NativeFiles) -> None:
    require(set(files) == FILES, "batch must contain exactly the 25 frozen input files")
    declared: Metadata = {}
    for line in files["sha256sums.txt"].decode("ascii").splitlines():
        require(len(line) > 66 and line[64:66] == "  ", "invalid native SHA manifest")
        checksum, name = line[:64], line[66:]
        require(re.fullmatch(r"[0-9a-f]{64}", checksum) is not None, "invalid native digest")
        require(
            name in FILES - {"sha256sums.txt"} and name not in declared,
            "invalid manifest member",
        )
        declared[name] = checksum
    require(set(declared) == FILES - {"sha256sums.txt"}, "incomplete native SHA manifest")
    for name, checksum in declared.items():
        require(digest(files[name]) == checksum, f"native hash mismatch: {name}")


def load_batch(directory: Path) -> NativeFiles:
    require(directory.is_dir() and not directory.is_symlink(), "missing batch directory")
    require({path.name for path in directory.iterdir()} == FILES, "unexpected batch member set")
    files = {name: read_bounded(directory / name, MAX_FILE_BYTES) for name in sorted(FILES)}
    require(sum(map(len, files.values())) <= MAX_BATCH_BYTES, "batch exceeds expanded byte cap")
    verify_manifest(files)
    return files


def validate_batch(
    files: NativeFiles,
    index: int,
    helper_sha: str,
) -> tuple[Metadata, GroupedRows, dict[str, int]]:
    metadata = key_values(files["metadata.tsv"], ("key", "value"))
    for key, value in BATCH_METADATA.items():
        require(metadata.get(key) == value, f"invalid batch metadata: {key}")
    require(metadata.get("batch_index") == str(index), "batch index does not match collection")
    require(
        metadata.get("generator_sha256") == helper_sha
        and metadata.get("launcher_sha256") == helper_sha,
        "batch does not bind the current native helper",
    )
    for key in HOLDS:
        require(metadata.get(key) == "false", f"qualification hold changed: {key}")
    require(metadata.get("planned_cases") == "3072", "changed global case count")
    require(metadata.get("planned_set_results") == "33792", "changed global outcome count")
    require(metadata.get("soft_budget_seconds") == "540", "changed per-invocation soft bound")
    require(metadata.get("outer_budget_seconds") == "600", "changed per-invocation hard bound")

    plan = frozen_plan()
    assigned = assigned_plan(index)
    require(files["planned.tsv"] == encode_tsv(PLAN_HEADER, plan), "changed frozen global plan")
    outcomes = [(row[0], set_id) for row in plan for set_id in SETS]
    require(
        files["planned-results.tsv"] == encode_tsv(("case_id", "set_id"), outcomes),
        "changed frozen outcome axes",
    )
    require(
        files["assigned-cases.tsv"] == encode_tsv(PLAN_HEADER, assigned),
        "wrong, duplicate or missing assigned case",
    )
    require(
        files["assigned-results.tsv"]
        == encode_tsv(("case_id", "set_id"), [(row[0], term) for row in assigned for term in SETS]),
        "wrong, duplicate or missing assigned outcome",
    )
    identifiers = tsv(files["identities.tsv"], ("ordinal", "gene", "symbol"))
    genes = [fields[1] for fields, _ in identifiers]
    require(
        len(genes) == 128
        and len(set(genes)) == 128
        and [fields[0] for fields, _ in identifiers] == [str(i) for i in range(1, 129)],
        "incomplete native gene identifiers",
    )
    owned = {row[0] for row in assigned}
    grouped: GroupedRows = {name: {case: [] for case in owned} for name in DYNAMIC_HEADERS}
    parsed: ParsedRows = {name: {case: [] for case in owned} for name in DYNAMIC_HEADERS}
    for name, header in DYNAMIC_HEADERS.items():
        for fields, raw in tsv(files[name], header):
            require(fields[0] in owned, f"off-partition dynamic row: {name}")
            grouped[name][fields[0]].append(raw)
            parsed[name][fields[0]].append(fields)

    attempted = computed = 0
    status_counts = dict.fromkeys(STATUSES, 0)
    for case in owned:
        statuses = parsed["case-status.tsv"][case]
        require(len(statuses) == 1, "missing or duplicate owned case status")
        status = statuses[0][2]
        require(status in status_counts, "unknown native case status")
        selected = parsed["selected.tsv"][case]
        require(len({row[1] for row in selected}) == len(selected), "duplicate selected probe")
        require(statuses[0][1] == str(len(selected)), "selected count differs from native rows")
        gene_rows = parsed["truth-genes.tsv"][case]
        require(
            [row[1] for row in gene_rows] == ([] if status == "budget_not_run" else genes),
            "missing, duplicate or reordered native gene axis",
        )
        native = parsed["native-results.tsv"][case]
        require([row[1] for row in native] == list(SETS), "incomplete or reordered 11-set family")
        require(
            [row[2] for row in native] == ["16"] * 9 + ["64"] * 2,
            "native set-size axis differs",
        )
        require(all(row[9] == status for row in native), "native outcome/status conflict")
        if status == "budget_not_run":
            require(not selected, "unrun case has selected probes")
            require(
                statuses[0][3] == "prespecified_540_second_soft_budget"
                and all(all(value == "NA" for value in row[3:9]) for row in native),
                "unrun case contains native results",
            )
        else:
            attempted += 1
        if status == "computed":
            computed += 1
            require(statuses[0][3] == "none", "computed case has failure reason")
        status_counts[status] += 1
    require(metadata.get("native_calls") == str(attempted), "false batch native_calls")
    require(metadata.get("native_computed") == str(computed), "false batch native_computed")
    return metadata, grouped, status_counts


def no_duplicate_keys(pairs: list[tuple[str, Any]]) -> JsonObject:
    result: JsonObject = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def is_json_object(value: object) -> TypeGuard[JsonObject]:
    return isinstance(value, dict)


def is_json_array(value: object) -> TypeGuard[list[Any]]:
    return isinstance(value, list)


def json_object(value: bytes) -> JsonObject:
    require(len(value) <= MAX_JSON_BYTES, "JSON exceeds byte cap")
    result: object = json.loads(value, object_pairs_hook=no_duplicate_keys)
    require(is_json_object(result), "JSON object required")
    return cast(JsonObject, result)


def canonical_json(value: JsonObject) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def expected_identity() -> dict[str, str]:
    names = {
        "repository": "GITHUB_REPOSITORY",
        "repository_id": "GITHUB_REPOSITORY_ID",
        "source_revision": "GITHUB_SHA",
        "event_head_sha": "EN07_EVENT_HEAD_SHA",
        "run_id": "GITHUB_RUN_ID",
        "run_attempt": "GITHUB_RUN_ATTEMPT",
        "reference_image": "REFERENCE_IMAGE",
    }
    identity = {key: os.environ.get(variable, "") for key, variable in names.items()}
    require(identity["repository"] == "edithatogo/rare-venomics", "unexpected hosted repository")
    for key in ("repository_id", "run_id", "run_attempt"):
        require(re.fullmatch(r"[1-9][0-9]*", identity[key]) is not None, f"invalid hosted {key}")
    for key in ("source_revision", "event_head_sha"):
        require(re.fullmatch(r"[0-9a-f]{40}", identity[key]) is not None, f"invalid hosted {key}")
    require(
        identity["reference_image"] == "bioconductor/bioconductor_docker@sha256:"
        "67ab741591c5cd068f8993ca5f0371794c300da9cc5e0b3b2c1c90c9058e4c6f",
        "changed native image pin",
    )
    identity["generator_sha256"] = digest(read_bounded(HELPER, MAX_FILE_BYTES))
    identity["launcher_sha256"] = identity["generator_sha256"]
    identity["assembler_sha256"] = digest(read_bounded(ASSEMBLER, MAX_FILE_BYTES))
    return identity


def checked_digest(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def artifact_id(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[1-9][0-9]*", value) is not None


def validate_native(native: JsonObject, files: NativeFiles, metadata: Metadata) -> None:
    require(
        set(native)
        == {
            "R_version",
            "packages",
            "functions",
            "org_Hs_eg_db_sqlite_sha256",
            "installed_packages_sha256",
            "repositories_sha256",
        },
        "unexpected native closure fields",
    )
    require(native["packages"] == PINS, "native package closure drift")
    require(
        key_values(files["packages.tsv"], ("package", "version")) == PINS,
        "native package table drift",
    )
    functions = key_values(files["native-functions.tsv"], ("name", "sha256"))
    require(set(functions) == {"flat", "mapped", "pwf", "gsameth"}, "native function set drift")
    require(
        all(functions[name] == digest(files[f"native-function-{name}.R"]) for name in functions),
        "native function body/hash mismatch",
    )
    require(native["functions"] == functions, "native function closure drift")
    require(native["R_version"] == metadata.get("R_version"), "native R version drift")
    require(
        native["org_Hs_eg_db_sqlite_sha256"] == metadata.get("org_Hs_eg_db_sqlite_sha256"),
        "native annotation database drift",
    )
    for key in (
        "org_Hs_eg_db_sqlite_sha256",
        "installed_packages_sha256",
        "repositories_sha256",
    ):
        require(checked_digest(native[key]), f"invalid native closure digest: {key}")


def validate_collection(
    collection: JsonObject,
    anchor: JsonObject,
    anchor_bytes: bytes,
    identity: Metadata,
) -> dict[int, JsonObject]:
    require(
        set(collection) == {"schema", "identity", "reference", "batches"}
        and collection["schema"] == "meth-enrichment-known-truth-collection-v1",
        "invalid collection schema",
    )
    require(collection["identity"] == identity, "collection is not from this source/run/attempt")
    require(
        set(anchor) == {"schema", "identity", "native"}
        and anchor["schema"] == "meth-enrichment-known-truth-native-anchor-v1",
        "invalid original-reference anchor",
    )
    require(anchor["identity"] == identity, "original reference source/run/attempt differs")
    reference = collection["reference"]
    require(
        is_json_object(reference)
        and set(reference) == {"outcome", "artifact_id", "sha256", "size_bytes"}
        and reference["outcome"] == "success"
        and artifact_id(reference["artifact_id"])
        and type(reference["size_bytes"]) is int
        and reference["size_bytes"] == len(anchor_bytes)
        and reference["sha256"] == digest(anchor_bytes),
        "original-reference artifact binding differs",
    )
    receipts = collection["batches"]
    require(
        is_json_array(receipts) and len(receipts) == BATCH_COUNT,
        "eight batch receipts required",
    )
    indexed: dict[int, JsonObject] = {}
    artifact_ids: set[str] = {reference["artifact_id"]}
    receipt_keys = {
        "schema",
        "identity",
        "batch_index",
        "batch_count",
        "planned_cases",
        "planned_results",
        "status",
        "native_exit_code",
        "native",
        "payload",
    }
    for receipt in receipts:
        require(is_json_object(receipt) and set(receipt) == receipt_keys, "invalid batch receipt")
        require(
            receipt["schema"] == "meth-enrichment-known-truth-batch-receipt-v1"
            and receipt["identity"] == identity,
            "batch source/run/attempt differs",
        )
        index = receipt["batch_index"]
        require(
            type(index) is int and 0 <= index < BATCH_COUNT and index not in indexed,
            "duplicate or invalid batch index",
        )
        for key, expected in (
            ("batch_count", 8),
            ("planned_cases", 384),
            ("planned_results", 4224),
        ):
            require(type(receipt[key]) is int and receipt[key] == expected, f"changed batch {key}")
        require(
            receipt["status"] == "ready"
            and type(receipt["native_exit_code"]) is int
            and receipt["native_exit_code"] == 0,
            "unavailable native batch",
        )
        require(
            receipt["native"] == anchor["native"],
            "native runtime differs from original reference",
        )
        payload = receipt["payload"]
        require(
            is_json_object(payload)
            and set(payload) == {"artifact_id", "sha256", "size_bytes", "files"}
            and artifact_id(payload["artifact_id"])
            and payload["artifact_id"] not in artifact_ids
            and checked_digest(payload["sha256"])
            and type(payload["size_bytes"]) is int
            and 0 < payload["size_bytes"] <= 65 * 1024 * 1024,
            "invalid or reused batch artifact identity",
        )
        artifact_ids.add(payload["artifact_id"])
        indexed[index] = receipt
    require(set(indexed) == set(range(BATCH_COUNT)), "missing fixed batch index")
    return indexed


def validate_inventory(payload: JsonObject, files: NativeFiles) -> None:
    members = payload["files"]
    require(
        is_json_array(members) and len(members) == len(FILES),
        "incomplete payload inventory",
    )
    seen: set[str] = set()
    for member in members:
        require(
            is_json_object(member) and set(member) == {"name", "size_bytes", "sha256"},
            "invalid payload member record",
        )
        name = member["name"]
        require(
            isinstance(name, str) and name in FILES and name not in seen,
            "invalid payload member",
        )
        require(
            type(member["size_bytes"]) is int
            and member["size_bytes"] == len(files[name])
            and member["sha256"] == digest(files[name]),
            "payload member size/hash differs",
        )
        seen.add(name)
    require(seen == FILES, "missing payload member")


def assemble(collection_directory: Path, output_directory: Path) -> JsonObject:
    require(
        collection_directory.is_dir() and not collection_directory.is_symlink(),
        "collection must be a regular directory",
    )
    collection_directory = collection_directory.resolve()
    output_directory = output_directory.absolute()
    require(
        not output_directory.is_symlink()
        and not output_directory.resolve().is_relative_to(collection_directory)
        and not collection_directory.is_relative_to(output_directory.resolve()),
        "assembly output overlaps immutable inputs",
    )
    require(
        not output_directory.exists()
        or (output_directory.is_dir() and not any(output_directory.iterdir())),
        "assembly output must be empty",
    )
    expected_members = {"collection.json", "native-reference-anchor.json"} | {
        f"batch-{index}" for index in range(BATCH_COUNT)
    }
    require(
        {path.name for path in collection_directory.iterdir()} == expected_members,
        "collection has missing or unexpected members",
    )
    identity = expected_identity()
    collection_bytes = read_bounded(collection_directory / "collection.json", MAX_JSON_BYTES)
    anchor_bytes = read_bounded(
        collection_directory / "native-reference-anchor.json",
        MAX_JSON_BYTES,
    )
    collection = json_object(collection_bytes)
    anchor = json_object(anchor_bytes)
    receipts = validate_collection(collection, anchor, anchor_bytes, identity)
    inputs: list[NativeFiles] = []
    metadata_rows: list[Metadata] = []
    dynamic: GroupedRows = {name: {} for name in DYNAMIC_HEADERS}
    batches: list[JsonObject] = []
    variable_metadata = {"batch_index", "native_calls", "native_computed"}
    for index in range(BATCH_COUNT):
        files = load_batch(collection_directory / f"batch-{index}")
        validate_inventory(receipts[index]["payload"], files)
        metadata, grouped, counts = validate_batch(files, index, identity["generator_sha256"])
        validate_native(receipts[index]["native"], files, metadata)
        if inputs:
            for name in COMMON_FILES:
                require(files[name] == inputs[0][name], f"common native input differs: {name}")
            require(
                {key: value for key, value in metadata.items() if key not in variable_metadata}
                == {
                    key: value
                    for key, value in metadata_rows[0].items()
                    if key not in variable_metadata
                },
                "common native metadata differs",
            )
        for name in DYNAMIC_HEADERS:
            require(not (set(dynamic[name]) & set(grouped[name])), "duplicate case ownership")
            dynamic[name].update(grouped[name])
        payload = receipts[index]["payload"]
        batches.append(
            {
                "batch_index": index,
                "artifact_id": payload["artifact_id"],
                "payload_sha256": payload["sha256"],
                "payload_size_bytes": payload["size_bytes"],
                "native_manifest_sha256": digest(files["sha256sums.txt"]),
                "native_metadata_sha256": digest(files["metadata.tsv"]),
                "assigned_cases": 384,
                "assigned_set_results": 4224,
                "native_calls": int(metadata["native_calls"]),
                "native_computed": int(metadata["native_computed"]),
                "case_status_counts": counts,
            }
        )
        inputs.append(files)
        metadata_rows.append(metadata)
    require(
        sum(sum(map(len, files.values())) for files in inputs) <= MAX_INPUT_BYTES,
        "collection exceeds expanded byte cap",
    )
    plan = frozen_plan()
    case_ids = [row[0] for row in plan]
    for cases in dynamic.values():
        require(
            set(cases) == set(case_ids),
            "assembled case union differs from all 3072 planned IDs",
        )
    output = {name: inputs[0][name] for name in COMMON_FILES}
    for name, header in DYNAMIC_HEADERS.items():
        output[name] = ("\t".join(header) + "\n").encode() + b"".join(
            row for case in case_ids for row in dynamic[name][case]
        )
    native_calls: int = sum(batch["native_calls"] for batch in batches)
    native_computed: int = sum(batch["native_computed"] for batch in batches)
    aggregate_metadata = {
        key: value
        for key, value in metadata_rows[0].items()
        if key not in {"batch_index", "assigned_cases", "assigned_set_results"}
    }
    aggregate_metadata.update(
        {
            "execution_mode": "assembled_disjoint_batches",
            "native_calls": str(native_calls),
            "native_computed": str(native_computed),
            "assembly_generator_sha256": identity["assembler_sha256"],
            "assembly_source_revision": identity["source_revision"],
            "assembly_run_id": identity["run_id"],
            "assembly_run_attempt": identity["run_attempt"],
            "assembly_input_cases": "3072",
            "assembly_input_set_results": "33792",
        }
    )
    output["metadata.tsv"] = encode_tsv(("key", "value"), aggregate_metadata.items())
    receipt: JsonObject = {
        "schema": "meth-enrichment-known-truth-assembly-v1",
        "identity": identity,
        "scope": "derived_view_of_eight_immutable_native_batches",
        "prior_attempts_included": False,
        "partition_rule": PARTITION,
        "budget_scope": "per_native_R_invocation",
        "native_soft_budget_seconds": 540,
        "native_hard_budget_seconds": 600,
        "collection_sha256": digest(collection_bytes),
        "reference": collection["reference"],
        "common_native_inputs": {name: digest(output[name]) for name in COMMON_FILES},
        "batches": batches,
        "planned_cases": 3072,
        "planned_set_results": 33792,
        "native_calls": native_calls,
        "native_computed": native_computed,
        "execution_records_complete": True,
        "native_computation_complete": native_computed == 3072,
        "scientific_assessment": "pending_existing_full_family_rust_receiver",
        **dict.fromkeys(HOLDS, False),
    }
    output["known-truth-assembly.json"] = canonical_json(receipt)
    require(
        len(output["known-truth-assembly.json"]) <= 32 * 1024,
        "assembly receipt exceeds log cap",
    )
    output["sha256sums.txt"] = "".join(
        f"{digest(value)}  {name}\n" for name, value in sorted(output.items())
    ).encode()
    require(sum(map(len, output.values())) <= MAX_OUTPUT_BYTES, "assembled output exceeds byte cap")

    # Recheck every original byte before creating the derived view. The workflow
    # independently validates provider artifact IDs/digests and bounded ZIP extraction.
    require(expected_identity() == identity, "executed source identity changed during assembly")
    require(
        read_bounded(collection_directory / "collection.json", MAX_JSON_BYTES) == collection_bytes
        and read_bounded(collection_directory / "native-reference-anchor.json", MAX_JSON_BYTES)
        == anchor_bytes,
        "collection receipt changed during assembly",
    )
    for index, before in enumerate(inputs):
        require(
            load_batch(collection_directory / f"batch-{index}") == before,
            "raw native batch changed during assembly",
        )
    output_directory.mkdir(parents=True, exist_ok=True)
    for name, value in output.items():
        (output_directory / name).write_bytes(value)
    for index, before in enumerate(inputs):
        require(
            load_batch(collection_directory / f"batch-{index}") == before,
            "raw native batch changed after assembly",
        )
    print(
        f"Assembled 3072 original case IDs and 33792 set outcomes; "
        f"native_computed={native_computed}/3072; scientific receiver pending."
    )
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--assemble",
        nargs=2,
        metavar=("COLLECTION_DIR", "OUTPUT_DIR"),
        required=True,
    )
    args = parser.parse_args()
    assemble(Path(args.assemble[0]), Path(args.assemble[1]))


if __name__ == "__main__":
    main()
