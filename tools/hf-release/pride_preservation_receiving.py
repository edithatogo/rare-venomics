"""Inactive finite PRIDE byte receiving; no transport, writes, or publication."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast

import pipeline
import publisher as pub

DIRECTORY = "research/qualification/pride-publication-preparation-2026-12-27/"
CONTRACT_PATH = DIRECTORY + "receiving-contract.json"
CONTRACT_SHA256 = "3b78076ef9da1e1acc9543af77ee593ba8e34f87eb582e18d0a4251b8fa27535"
PXD021561_RECOVERY: dict[str, Any] = {
    "path": (
        "research/qualification/pxd021561-byte-qualification-2026-12-27/"
        "object-recovery-contract.json"
    ),
    "git_blob": "993561b633272aed64a80ff3e3ac110c225a45a2",
    "size_bytes": 6312,
    "sha256": "95c1a22e31c7817ec2b55dbd2fdd8c7caf56a2056a77ebb696cc88e970f582ea",
}
PXD021561_DIALECT = "one_object_per_job_pxd021561_recovery"
WORKFLOW = ".github/workflows/reusable-discovery-intake.yml"
MEMBER = "bronze-source-inventory-receipt.json"
MAX_RECORD_BYTES = 32 * 1024 * 1024
RUNTIME_PATTERN = r"rustc 1\.95\.0 \([0-9a-f]{7,40} [0-9]{4}-[0-9]{2}-[0-9]{2}\)"
FALSE_FIELDS = ("publication", "scientific_admission", "full_source_backup_complete")
ROW_FALSE_FIELDS = (*FALSE_FIELDS, "contents_reviewed", "disclosure_approved")
RETRY_OUTCOMES = {
    "short_response",
    "socket_timeout",
    "http_error",
    "transport_error",
    "declared_length_mismatch",
}
RUN_CONCLUSIONS = {
    "success",
    "failure",
    "cancelled",
    "timed_out",
    "neutral",
    "skipped",
    "stale",
    "action_required",
}
QUALIFICATION_FIELDS = {
    "pxd021561_qualification",
    "pxd021561_recovery",
    "pxd021060_qualification",
    "listed_subset_qualification",
    "pxd016503_recovery",
    "payload_qualification",
}
Record = dict[str, Any]


class ReceivingError(ValueError):
    """A bounded diagnostic with no provider labels or locators."""


def require(condition: bool, code: str) -> None:
    if not condition:
        raise ReceivingError(code)


def encoded(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def native_encoded(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def same(left: object, right: object) -> bool:
    return encoded(left) == encoded(right)


def integer(value: object, minimum: int = 0, maximum: int = 2**63 - 1) -> int:
    require(
        type(value) is int and minimum <= cast(int, value) <= maximum,
        "pride_integer",
    )
    return cast(int, value)


def record(value: object) -> Record:
    require(isinstance(value, dict), "pride_record")
    result = cast(dict[object, object], value)
    require(all(isinstance(key, str) for key in result), "pride_record_keys")
    return cast(Record, result)


def matches(value: Record, expected: Record) -> bool:
    return all(key in value and same(value[key], item) for key, item in expected.items())


def false_flags(value: Record) -> None:
    require(all(value.get(key) is False for key in ROW_FALSE_FIELDS), "pride_false_flags")


def bound(
    root: Path,
    binding: Record,
    paths: list[str],
    *,
    expected_path: str | None = None,
) -> Record:
    path = binding["path"]
    require(
        isinstance(path, str)
        and path.endswith(".json")
        and (path == expected_path if expected_path is not None else path.startswith(DIRECTORY)),
        "pride_binding_path",
    )
    size = integer(binding["size_bytes"], 1, MAX_RECORD_BYTES)
    checksum = pipeline.hex_value(binding["sha256"])
    local = pub.local_path(root, path)
    require(local.is_file() and local.stat().st_size == size, "pride_binding_size")
    with local.open("rb") as stream:
        raw = stream.read(size + 1)
    require(len(raw) == size and pipeline.digest(raw) == checksum, "pride_binding_digest")
    value = pipeline.load_json(raw)
    encoded(value)
    paths.append(path)
    return value


def fixed_contract(root: Path, paths: list[str]) -> Record:
    local = pub.local_path(root, CONTRACT_PATH)
    return bound(
        root,
        {"path": CONTRACT_PATH, "size_bytes": local.stat().st_size, "sha256": CONTRACT_SHA256},
        paths,
        expected_path=CONTRACT_PATH,
    )


def independent_review(root: Path, value: Record, paths: list[str], kind: str) -> str:
    review = bound(root, record(value["independent_review"]), paths)
    projection = {key: item for key, item in value.items() if key != "independent_review"}
    reviewer, preparer = review["reviewer"], value["prepared_by"]
    require(
        isinstance(reviewer, str)
        and 1 <= len(reviewer) <= 160
        and reviewer.isprintable()
        and isinstance(preparer, str)
        and 1 <= len(preparer) <= 160
        and preparer.isprintable()
        and reviewer != preparer
        and matches(
            review,
            {
                "schema_version": 1,
                "record_type": kind,
                "source_id": value["source_id"],
                "status": "approved",
                "actual_independent_review": True,
                "reviewed_projection_sha256": pipeline.digest(encoded(projection)),
            },
        ),
        "pride_independent_review",
    )
    false_flags(review)
    return reviewer


def source_admission(
    root: Path,
    binding: Record,
    contract: Record,
    spec: Record,
    paths: list[str],
    *,
    receiver_sha256: str = CONTRACT_SHA256,
) -> Record:
    """Read reviewed historical source identity; never inspect current producer files."""
    value = bound(root, binding, paths)
    require(
        matches(
            value,
            {
                "schema_version": 1,
                "record_type": "pride_producer_source_admission",
                "status": "independently_admitted",
                "source_id": spec["source_id"],
                "dialect": spec["dialect"],
                "receiver_contract_sha256": receiver_sha256,
                "qualification_contract_sha256": spec["qualification_contract"]["sha256"],
                "repository": contract["repository"],
                "workflow_path": WORKFLOW,
                "event": "workflow_dispatch",
                "actual_final_source_reviewed": True,
            },
        ),
        "pride_source_admission",
    )
    false_flags(value)
    reviewer = independent_review(root, value, paths, "pride_producer_source_review")
    revision = pipeline.hex_value(value["actual_source_revision"], 40)
    tree = pipeline.hex_value(value["actual_source_tree"], 40)
    bindings = record(value["source_bindings"])
    entries = record(value["source_tree_entries"])
    expected_paths = spec["source_binding_paths"]
    require(
        set(bindings) == set(expected_paths)
        and set(entries) == set(expected_paths)
        and value["source_bindings_sha256"] == pipeline.digest(encoded(bindings)),
        "pride_source_map",
    )
    for path in expected_paths:
        row = record(entries[path])
        require(
            set(row) == {"git_blob", "size_bytes", "sha256"}
            and row["sha256"] == pipeline.hex_value(bindings[path]),
            "pride_source_entry",
        )
        pipeline.hex_value(row["git_blob"], 40)
        integer(row["size_bytes"], 1, MAX_RECORD_BYTES)
    fixed_entries = [
        *pipeline.records(contract["fixed_source_entries"]),
        spec["qualification_contract"],
    ]
    for fixed in fixed_entries:
        require(
            same(
                entries[fixed["path"]],
                {key: fixed[key] for key in ("git_blob", "size_bytes", "sha256")},
            ),
            "pride_fixed_source_entry",
        )
    actual = bound(root, record(value["source_tree_receipt"]), paths)
    require(
        matches(
            actual,
            {
                "schema_version": 1,
                "record_type": "pride_received_source_tree",
                "representation": "received_github_tree_projection",
                "repository": contract["repository"],
                "source_revision": revision,
                "source_tree": tree,
                "source_tree_entries": entries,
                "actual_source_tree_received": True,
                "reviewer": reviewer,
            },
        ),
        "pride_actual_source_tree",
    )
    pipeline.hex_value(actual["evidence_sha256"])
    false_flags(actual)
    return value


def hosted_attribution(
    root: Path,
    row: Record,
    admission: Record,
    spec: Record,
    reviewer: str,
    paths: list[str],
) -> Record:
    actual = bound(root, record(row["hosted_evidence"]), paths)
    run_id = integer(row["run_id"], 1)
    attempt = integer(row["run_attempt"], 1)
    job_id = integer(row["job_id"], 1)
    index = row["object_index"]
    if spec["dialect"] == "two_groups_one_job":
        require(index is None, "pride_grouped_job_index")
        suffix = ""
    else:
        integer(index, 0, spec["selected_count"] - 1)
        suffix = f"-{spec['source_id'].lower()}-{index}"
    artifact = record(actual["artifact"])
    member = record(actual["member"])
    receipt = record(row["producer_receipt"])
    revision = admission["actual_source_revision"]
    artifact_name = f"bronze-source-metadata-{revision}-{run_id}-{attempt}{suffix}"
    require(
        matches(
            actual,
            {
                "schema_version": 1,
                "record_type": "pride_hosted_artifact_receiving",
                "actual_evidence_received": True,
                "repository": "edithatogo/rare-venomics",
                "workflow_path": WORKFLOW,
                "event": "workflow_dispatch",
                "source_revision": revision,
                "source_tree": admission["actual_source_tree"],
                "source_bindings_sha256": admission["source_bindings_sha256"],
                "source_id": spec["source_id"],
                "object_index": index,
                "run_id": run_id,
                "run_attempt": attempt,
                "job_id": job_id,
                "run_status": "completed",
                "run_conclusion": row["run_conclusion"],
                "job_status": "completed",
                "job_conclusion": "success",
                "archive_size_sha256_verified": True,
                "all_member_crc32_verified": True,
                "archive_member_count": 1,
                "reviewer": reviewer,
            },
        )
        and row["run_conclusion"] in RUN_CONCLUSIONS
        and matches(artifact, {"name": artifact_name, "expired": False})
        and matches(
            member,
            {
                "name": MEMBER,
                "size_bytes": receipt["size_bytes"],
                "sha256": receipt["sha256"],
            },
        ),
        "pride_hosted_attribution",
    )
    false_flags(actual)
    integer(artifact["id"], 1)
    integer(artifact["size_bytes"], 1, MAX_RECORD_BYTES * 2)
    pipeline.hex_value(artifact["sha256"])
    integer(member["crc32"], 0, 2**32 - 1)
    require(
        same(actual["expanded_size_bytes"], integer(member["size_bytes"], 1, MAX_RECORD_BYTES)),
        "pride_archive_expansion",
    )
    name = actual["job_name"]
    require(
        isinstance(name, str)
        and name.startswith("Receive fixed Bronze source metadata")
        and len(name) <= 160,
        "pride_hosted_job_name",
    )
    upload = record(actual["upload_step"])
    require(
        matches(
            upload,
            {
                "representation": "received_upload_step_projection",
                "job_id": job_id,
                "artifact_id": artifact["id"],
                "artifact_name": artifact_name,
                "artifact_sha256": artifact["sha256"],
                "conclusion": "success",
            },
        ),
        "pride_upload_attribution",
    )
    pipeline.hex_value(upload["evidence_sha256"])
    return actual


def transfers(value: Record, size: int, *, exact: bool, metadata: bool = False) -> None:
    rows = pipeline.records(value["transfer_attempts"])
    require(1 <= len(rows) <= 2, "pride_transfer_count")
    total = 0
    for number, item in enumerate(rows, 1):
        require(same(item["number"], number), "pride_transfer_order")
        total += integer(item["received_bytes"], 0, 16_385 if metadata else size + 1)
        if exact:
            require(
                set(item)
                == {
                    "number",
                    "received_bytes",
                    "response_status",
                    "response_content_length",
                    "elapsed_milliseconds",
                    "outcome",
                },
                "pride_transfer_shape",
            )
            integer(item["elapsed_milliseconds"])
            if item["response_status"] is not None:
                integer(item["response_status"], 100, 599)
            if item["response_content_length"] is not None:
                integer(item["response_content_length"], 0, 10**20 - 1)
            require(
                item["outcome"] == "complete"
                if number == len(rows)
                else item["outcome"] in RETRY_OUTCOMES,
                "pride_transfer_outcome",
            )
        else:
            require(set(item) == {"number", "received_bytes"}, "pride_transfer_shape")
    require(
        same(rows[-1]["received_bytes"], size)
        and same(value["transferred_bytes"], total),
        "pride_transfer_accounting",
    )
    if exact:
        require(
            same(rows[-1]["response_status"], 200)
            and rows[-1]["response_content_length"] in (None, size),
            "pride_final_transfer",
        )


def response_identity(value: Record, url: str) -> None:
    require(
        matches(value, {"source_url": url, "redirect_observed": False, "cache_reused": False}),
        "pride_metadata_response",
    )
    integer(value["size_bytes"], 1, MAX_RECORD_BYTES)
    pipeline.hex_value(value["sha256"])


def native_selection(
    receipt: Record,
    qualification: Record,
    data: Record,
    inputs: Record,
) -> None:
    rows = pipeline.records(receipt["records"])
    require(
        same([row["source_id"] for row in rows], inputs["source_ids"])
        and all(
            row["status"]
            == (
                "complete_primary_response_enumerated"
                if row["source_id"] in inputs["native_pride_ids"]
                else "not_enumerated_by_this_adapter"
            )
            for row in rows
        ),
        "pride_native_source_set",
    )
    (metadata,) = [row for row in rows if row["source_id"] == data["source_id"]]
    require(
        matches(
            metadata,
            {
                "source_file_count": data["indexed_count"],
                "catalogue_sha256": inputs["catalogue_sha256"],
                "source_license_value_sha256": pipeline.digest(
                    native_encoded(data["rights"]["label"])
                ),
                "payloads_downloaded": True,
                "rights_review_complete": False,
                "source_path_disclosure_review_complete": False,
                "scientific_admission": False,
                "full_source_backup_complete": False,
            },
        ),
        "pride_native_selection",
    )
    objects = {
        item["opaque_object_id"]: item
        for item in pipeline.records(data["objects"])
        if item["source_file_category"] is not None
    }
    files = pipeline.records(metadata["files"])
    require(
        len(files) == data["indexed_count"] == len(objects)
        and set(row["opaque_object_id"] for row in files) == set(objects)
        and qualification["native_selection_sha256"] == pipeline.digest(native_encoded(files)),
        "pride_native_membership",
    )
    for row in files:
        declared = objects[row["opaque_object_id"]]
        require(
            matches(
                row,
                {
                    "source_size_bytes": declared["source_size_bytes"],
                    "source_file_category": declared["source_file_category"],
                    "source_checksum_algorithm": None,
                    "filename_and_locations_disclosed": False,
                    "download_verified": False,
                },
            )
            and row["source_checksum_declared"] is (row["source_checksum"] not in (None, "")),
            "pride_native_object",
        )
        pipeline.hex_value(row["source_record_sha256"])
        if row["source_checksum"] not in (None, ""):
            require(
                isinstance(row["source_checksum"], str)
                and row["source_checksum"].lower() == declared["declared_md5"],
                "pride_native_checksum_literal",
            )
    native_responses = pipeline.records(metadata["metadata_responses"])
    selected_responses = pipeline.records(qualification["metadata_responses"])
    require(
        len(native_responses) == 2 and same(native_responses, selected_responses),
        "pride_metadata_response_join",
    )
    for key, actual in zip(("project", "files"), native_responses, strict=True):
        response_identity(actual, data["metadata_reference"][key]["url"])
    checksum = record(qualification["checksum_inventory_response"])
    require(
        matches(
            checksum,
            {"wire_bytes_verified": True, "redirect_observed": False, "cache_reused": False},
        )
        and qualification["metadata_cleanup_complete"] is True,
        "pride_checksum_metadata",
    )
    if data["source_id"] == "PXD021561":
        require(checksum["source_url"] == data["checksum_inventory_url"], "pride_checksum_route")
    else:
        require(checksum["metadata_kind"] == "explicit_md5_inventory", "pride_checksum_kind")
    size = integer(checksum["size_bytes"], 1, data["limits"]["max_metadata_bytes"])
    pipeline.hex_value(checksum["sha256"])
    transfers(
        {
            "transfer_attempts": qualification["metadata_transfer_attempts"],
            "transferred_bytes": qualification["metadata_transferred_bytes"],
        },
        size,
        exact=False,
        metadata=True,
    )


def producer(
    receipt: Record,
    job: Record,
    admission: Record,
    spec: Record,
    data: Record,
    inputs: Record,
) -> Record:
    expected = {
        "schema_version": 1,
        "inventory_id": inputs["inventory_id"],
        "status": "fixed_native_subset_enumerated",
        "source_revision": admission["actual_source_revision"],
        "run_id": str(job["run_id"]),
        "run_attempt": str(job["run_attempt"]),
        "source_bindings": admission["source_bindings"],
        "native_exit_code": 0,
        "native_timed_out": False,
        "complete_primary_response_count": len(inputs["native_pride_ids"]),
        "not_enumerated_source_count": len(inputs["source_ids"]) - len(inputs["native_pride_ids"]),
        "raw_metadata_cleanup_complete": True,
        "temporary_originals_cleanup_complete": True,
        "provider_errors_disclosed": False,
        "filename_and_locations_disclosed": False,
    }
    require(
        matches(receipt, expected)
        and all(receipt.get(key) is False for key in FALSE_FIELDS)
        and not {"failure", "failure_stage", "error_code"}.intersection(receipt)
        and QUALIFICATION_FIELDS.intersection(receipt) == {spec["qualification_field"]},
        "pride_producer_receipt",
    )
    require(
        isinstance(receipt.get("native_runtime"), str)
        and re.fullmatch(RUNTIME_PATTERN, receipt["native_runtime"]) is not None,
        "pride_native_runtime",
    )
    if spec["dialect"] == "two_groups_one_job":
        require(
            "source_before_validated" not in receipt and "source_after_validated" not in receipt,
            "pride_grouped_source_guard_dialect",
        )
    else:
        require(
            receipt.get("source_before_validated") is True
            and receipt.get("source_after_validated") is True,
            "pride_matrix_source_guards",
        )
        if spec["source_id"] == "PXD021060":
            require(
                receipt["pxd021060_contract_sha256"] == spec["qualification_contract"]["sha256"],
                "pride_matrix_contract",
            )
        elif spec["source_id"] == "PXD021561":
            require(
                receipt["pxd021561_recovery_contract_sha256"]
                == spec["recovery_contract_sha256"],
                "pride_matrix_contract",
            )
        else:
            require(
                receipt["listed_subset_source_id"] == spec["source_id"]
                and receipt["listed_subset_contract_sha256"]
                == spec["qualification_contract"]["sha256"],
                "pride_matrix_contract",
            )
    qualification = record(receipt[spec["qualification_field"]])
    require(
        matches(
            qualification,
            {
                "source_id": spec["source_id"],
                "contract_sha256": spec["qualification_contract"]["sha256"],
                "source_selection_verified": True,
                "source_checksum_algorithm": "MD5",
                "status": "qualified",
            },
        )
        and not {"failure_stage", "error_code"}.intersection(qualification),
        "pride_qualification_header",
    )
    false_flags(qualification)
    native_selection(receipt, qualification, data, inputs)
    return qualification


def measurement(value: Record, declaration: Record, *, exact: bool) -> Record:
    size = integer(declaration["source_size_bytes"], 1, 4_000_000_000)
    require(
        matches(
            value,
            {
                "opaque_object_id": declaration["opaque_object_id"],
                "source_file_category": declaration["source_file_category"],
                "role": declaration["role"],
                "declared_bytes": size,
                "observed_bytes": size,
                "source_checksum_algorithm": "MD5",
                "status": "qualified",
                "download_attempted": True,
                "declared_md5_matches": True,
                "computed_md5": declaration["declared_md5"],
                "file_bytes_at_cleanup": size,
                "temporary_object_removed": True,
            },
        )
        and not {"failure_stage", "error_code"}.intersection(value),
        "pride_measurement",
    )
    if exact:
        require(
            same(value["source_identity_sha256"], declaration["source_identity_sha256"])
            and value["declared_md5"] == declaration["declared_md5"],
            "pride_matrix_object_identity",
        )
    else:
        require(
            value["source_checksum"] == declaration["declared_md5"],
            "pride_grouped_object_identity",
        )
    checksum = pipeline.hex_value(value["observed_sha256"])
    pipeline.hex_value(value["computed_md5"], 32)
    transfers(value, size, exact=exact)
    return {
        "opaque_object_id": declaration["opaque_object_id"],
        "name_sha256": declaration["name_sha256"],
        "source_identity_sha256": declaration["source_identity_sha256"],
        "role": declaration["role"],
        "source_file_category": declaration["source_file_category"],
        "size_bytes": size,
        "sha256": checksum,
        "provider_checksum_algorithm": "MD5",
        "computed_md5": value["computed_md5"],
        "transfer_attempts": value["transfer_attempts"],
        "transferred_bytes": value["transferred_bytes"],
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "scientific_admission": False,
        "full_source_backup_complete": False,
    }


def grouped(qualification: Record, data: Record) -> list[Record]:
    require(
        matches(
            qualification,
            {
                "selected_count": data["selected_count"],
                "selected_bytes": data["selected_bytes"],
                "qualified_count": data["selected_count"],
                "qualified_bytes": data["selected_bytes"],
                "role_counts": data["role_counts"],
            },
        ),
        "pride_grouped_totals",
    )
    groups = pipeline.records(qualification["groups"])
    fixed_groups = pipeline.records(data["groups"])
    objects = {row["opaque_object_id"]: row for row in pipeline.records(data["objects"])}
    require(len(groups) == len(fixed_groups) == 2, "pride_grouped_count")
    measured: dict[str, Record] = {}
    for actual, fixed in zip(groups, fixed_groups, strict=True):
        members = fixed["opaque_object_ids"]
        attempts = pipeline.records(actual["attempts"])
        expected_roles = {
            role: sum(objects[key]["role"] == role for key in members)
            for role in data["role_counts"]
        }
        require(
            matches(
                actual,
                {
                    "group_id": fixed["group_id"],
                    "selected_count": fixed["selected_count"],
                    "selected_bytes": fixed["selected_bytes"],
                    "qualified_count": fixed["selected_count"],
                    "qualified_bytes": fixed["selected_bytes"],
                    "qualified_role_counts": expected_roles,
                    "status": "qualified",
                },
            )
            and same([row["opaque_object_id"] for row in attempts], members),
            "pride_grouped_membership",
        )
        for attempt in attempts:
            key = attempt["opaque_object_id"]
            require(key not in measured, "pride_duplicate_object")
            measured[key] = measurement(attempt, objects[key], exact=False)
    require(set(measured) == set(objects), "pride_grouped_closure")
    return [measured[row["opaque_object_id"]] for row in data["objects"]]


def matrix_object(qualification: Record, data: Record, index: int) -> Record:
    declared = pipeline.records(data["objects"])[index]
    (group,) = [
        row for row in data["groups"] if declared["opaque_object_id"] in row["opaque_object_ids"]
    ]
    expected: Record = {
        "object_index": index,
        "indexed_objects": data["indexed_count"],
        "selected_count": 1,
        "qualified_count": 1,
        "qualified_bytes": declared["source_size_bytes"],
        "provider_checksum_algorithm_explicit": True,
        "group_qualified": False,
        "group_id": group["group_id"],
        "group_selected_count": group["selected_count"],
        "group_selected_bytes": group["selected_bytes"],
        "qualified_role_counts": {
            role: int(role == declared["role"]) for role in data["role_counts"]
        },
    }
    if data["source_id"] in ("PXD021060", "PXD021561"):
        expected.update(
            record_type=f"fixed_{data['source_id'].lower()}_object_qualification",
            deposit_objects=data["selected_count"],
        )
    else:
        holds = pipeline.records(data["held_checksum_declarations"])
        expected.update(
            record_type="fixed_pride_listed_subset_object_qualification",
            listed_objects=data["selected_count"],
            checksum_declared_objects=data["checksum_declared_count"],
            unlocated_declaration_count=len(holds),
            unlocated_qualified_count=0,
            unlocated_declared_bytes=sum(row["source_size_bytes"] for row in holds),
            checksum_declarations_verified=data["checksum_declared_count"],
            unlocated_declarations_verified=len(holds),
            taxonomy_discrepancy_retained=data["retained_holds"]["taxonomy"] is not None,
            linked_modality_unresolved=data["retained_holds"]["linked_modality"] is not None,
        )
    require(matches(qualification, expected), "pride_matrix_selection")
    attempts = pipeline.records(qualification["attempts"])
    require(len(attempts) == 1, "pride_single_object_attempt")
    result = measurement(attempts[0], declared, exact=True)
    result["object_index"] = index
    return result


def receive_grouped(
    root: Path, admission_binding: Record, receiving_binding: Record
) -> tuple[Record, list[str]]:
    """Receive the complete fixed PXD021561 two-group job."""
    return receive(
        root,
        "PXD021561",
        admission_binding,
        receiving_binding,
        expected_dialect="two_groups_one_job",
    )


def receive_matrix(
    root: Path,
    source_id: str,
    admission_binding: Record,
    receiving_binding: Record,
) -> tuple[Record, list[str]]:
    """Receive one complete frozen matrix source without activating its groups."""
    require(
        source_id in {"PXD021561", "PXD021060", "PXD056368", "PXD066016", "PXD073641"},
        "pride_matrix_source",
    )
    return receive(
        root,
        source_id,
        admission_binding,
        receiving_binding,
        expected_dialect=PXD021561_DIALECT if source_id == "PXD021561" else None,
    )


def receive(
    root: Path,
    source_id: str,
    admission_binding: Record,
    receiving_binding: Record,
    *,
    expected_dialect: str | None = None,
) -> tuple[Record, list[str]]:
    """The caller must pin both reviewed envelopes; no current-source fallback exists."""
    try:
        return _receive(
            root,
            source_id,
            admission_binding,
            receiving_binding,
            expected_dialect=expected_dialect,
        )
    except ReceivingError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, OSError, RecursionError):
        raise ReceivingError("pride_receiving_shape") from None


def _receive(
    root: Path,
    source_id: str,
    admission_binding: Record,
    receiving_binding: Record,
    *,
    expected_dialect: str | None = None,
) -> tuple[Record, list[str]]:
    paths: list[str] = []
    contract = fixed_contract(root, paths)
    (spec,) = [
        row for row in pipeline.records(contract["sources"]) if row["source_id"] == source_id
    ]
    recovery: Record | None = None
    receiver_sha256 = CONTRACT_SHA256
    if (
        source_id == "PXD021561"
        and bound(root, admission_binding, [])["dialect"] == PXD021561_DIALECT
    ):
        recovery = bound(
            root, PXD021561_RECOVERY, paths, expected_path=PXD021561_RECOVERY["path"]
        )
        require(
            recovery["source_id"] == source_id
            and recovery["dialect"] == PXD021561_DIALECT
            and recovery["base_receiver_contract_sha256"] == CONTRACT_SHA256
            and same(recovery["qualification_contract"], spec["qualification_contract"])
            and same(recovery["object_indices"], list(range(34)))
            and same(
                recovery["source_binding_paths"],
                [*spec["source_binding_paths"], PXD021561_RECOVERY["path"]],
            ),
            "pride_recovery_contract",
        )
        receiver_sha256 = PXD021561_RECOVERY["sha256"]
        spec = {
            **spec,
            "dialect": PXD021561_DIALECT,
            "qualification_field": "pxd021561_recovery",
            "source_binding_paths": recovery["source_binding_paths"],
            "recovery_contract_sha256": receiver_sha256,
        }
        contract = {
            **contract,
            "fixed_source_entries": [*contract["fixed_source_entries"], PXD021561_RECOVERY],
        }
    require(
        expected_dialect is None or spec["dialect"] == expected_dialect,
        (
            "pride_matrix_source"
            if expected_dialect == PXD021561_DIALECT
            else "pride_source_admission"
        ),
    )
    data = bound(
        root,
        record(spec["qualification_contract"]),
        paths,
        expected_path=spec["qualification_contract"]["path"],
    )
    inputs = bound(
        root,
        record(contract["input"]),
        paths,
        expected_path=contract["input"]["path"],
    )
    admission = source_admission(
        root, admission_binding, contract, spec, paths, receiver_sha256=receiver_sha256
    )
    receiving = bound(root, receiving_binding, paths)
    require(
        matches(
            receiving,
            {
                "schema_version": 1,
                "record_type": "pride_byte_receiving",
                "source_id": source_id,
                "status": "independently_received",
                "record_is_actual_receiving": True,
                "receiver_contract_sha256": receiver_sha256,
                "source_admission": admission_binding,
                "historical_receipt_credit": 0,
            },
        ),
        "pride_receiving_envelope",
    )
    false_flags(receiving)
    reviewer = independent_review(root, receiving, paths, "pride_byte_receiving_review")
    jobs = pipeline.records(receiving["jobs"])
    expected_jobs = 1 if spec["dialect"] == "two_groups_one_job" else spec["selected_count"]
    require(len(jobs) == expected_jobs <= contract["limits"]["max_jobs"], "pride_job_closure")
    indices: set[int] = set()
    job_ids: set[int] = set()
    artifact_ids: set[int] = set()
    receipt_paths: set[str] = set()
    run_outcomes: dict[tuple[int, int], str] = {}
    measured: dict[str, Record] = {}
    for job in jobs:
        actual = hosted_attribution(root, job, admission, spec, reviewer, paths)
        job_id, artifact_id = job["job_id"], actual["artifact"]["id"]
        receipt_path = job["producer_receipt"]["path"]
        require(
            job_id not in job_ids
            and artifact_id not in artifact_ids
            and receipt_path not in receipt_paths,
            "pride_duplicate_job_artifact",
        )
        job_ids.add(job_id)
        artifact_ids.add(artifact_id)
        receipt_paths.add(receipt_path)
        run_key = (job["run_id"], job["run_attempt"])
        conclusion = job["run_conclusion"]
        require(
            run_key not in run_outcomes or run_outcomes[run_key] == conclusion,
            "pride_run_conclusion_conflict",
        )
        run_outcomes[run_key] = conclusion
        receipt = bound(root, record(job["producer_receipt"]), paths)
        qualification = producer(receipt, job, admission, spec, data, inputs)
        if spec["dialect"] == "two_groups_one_job":
            values = grouped(qualification, data)
        else:
            index = integer(job["object_index"], 0, spec["selected_count"] - 1)
            require(index not in indices, "pride_duplicate_index")
            indices.add(index)
            values = [matrix_object(qualification, data, index)]
        for value in values:
            key = value["opaque_object_id"]
            require(key not in measured, "pride_duplicate_object")
            value["producer_receipt"] = job["producer_receipt"]
            value["hosted_evidence"] = job["hosted_evidence"]
            value["run_id"] = job["run_id"]
            value["run_attempt"] = job["run_attempt"]
            value["job_id"] = job["job_id"]
            value["artifact_id"] = actual["artifact"]["id"]
            measured[key] = value
    declarations = pipeline.records(data["objects"])
    require(
        set(measured) == {row["opaque_object_id"] for row in declarations}
        and len(measured) == data["selected_count"]
        and sum(row["size_bytes"] for row in measured.values()) == data["selected_bytes"]
        and (
            spec["dialect"] == "two_groups_one_job"
            or indices == set(range(spec["selected_count"]))
        ),
        "pride_complete_selected_source",
    )
    groups: list[Record] = []
    for fixed in pipeline.records(data["groups"]):
        keys = fixed["opaque_object_ids"]
        size = sum(measured[key]["size_bytes"] for key in keys)
        require(
            same(size, fixed["selected_bytes"])
            and len(keys) == fixed["selected_count"]
            and 0 < size <= contract["limits"]["max_original_group_bytes"],
            "pride_fixed_group_bound",
        )
        groups.append(
            {
                "group_id": fixed["group_id"],
                "opaque_object_ids": keys,
                "original_count": len(keys),
                "original_bytes": size,
                "notice_bytes": None,
                "manifest_binding": None,
                "registered": False,
                "publication": False,
                "scientific_admission": False,
                "full_source_backup_complete": False,
            }
        )
    historical = pipeline.records(receiving["historical_receipts"])
    require(len(historical) <= contract["limits"]["max_historical_records"], "pride_history_bound")
    initial = None if recovery is None else record(recovery["initial_failed_receipt"])
    if initial is not None:
        require(
            sum(same(binding, initial) for binding in historical) == 1,
            "pride_initial_failure_required",
        )
    historical_paths: set[str] = set()
    for binding in historical:
        require(
            binding["path"] not in receipt_paths and binding["path"] not in historical_paths,
            "pride_history_reuse",
        )
        historical_paths.add(binding["path"])
        if initial is not None and same(binding, initial):
            failed = bound(root, binding, paths, expected_path=initial["path"])
            require(
                failed["pxd021561_qualification"]["qualified_count"] == 0
                and failed["pxd021561_qualification"]["status"] == "incomplete",
                "pride_initial_failure_state",
            )
        else:
            bound(root, binding, paths)
    result = {
        "schema_version": 1,
        "record_type": "pride_selected_byte_identity",
        "source_id": source_id,
        "status": "complete_selected_source_byte_identity_received",
        "source_admission": admission_binding,
        "receiving": receiving_binding,
        "qualification_contract": spec["qualification_contract"],
        "actual_source_revision": admission["actual_source_revision"],
        "actual_source_tree": admission["actual_source_tree"],
        "source_bindings_sha256": admission["source_bindings_sha256"],
        "objects": [measured[row["opaque_object_id"]] for row in declarations],
        "selected_count": data["selected_count"],
        "selected_bytes": data["selected_bytes"],
        "groups": groups,
        "held_checksum_declarations": data.get("held_checksum_declarations", []),
        "retained_holds": data.get("retained_holds", {"linked_modality": None, "taxonomy": None}),
        "historical_receipts": historical,
        "historical_receipt_credit": 0,
        "rights_review_binding": data["rights"],
        "redistribution_approved": False,
        "registered": False,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "scientific_admission": False,
        "full_source_backup_complete": False,
    }
    return result, list(dict.fromkeys(paths))
