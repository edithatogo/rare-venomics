"""Inactive fixed PXD016503 receiving check; no network, writes, or publication."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, cast

import pipeline
import publisher as pub

DIRECTORY = "research/qualification/pxd016503-recovery-publication-2026-12-27/"
CONTRACT_PATH = DIRECTORY + "receiving-contract.json"
CONTRACT_SHA256 = "471d6a75f2275debb21daae092e91c758b40c1c42bbcb84d2c5b09dd0e6d94c9"
SOURCE_BINDINGS_SHA256 = "e7a671229f2286d023655d78782d2e1eb48dbcfa59bd1bcd034a5543fb726910"
HISTORICAL_CONTRACT_PATH = DIRECTORY + "technical-contract-2687a141.json"
HISTORICAL_CONTRACT_SHA256 = "ad1f2f0cd8b158aff299e5c3d279c1285aa2e1fae022ef7c023be66debb890a4"
HISTORICAL_SOURCE_SHA256 = "94f385b416e8882ab0774dffcc2fde91c4d3353377c57aa546b5bf0874a894b7"
HISTORICAL_RECEIPT_SHA256 = "67299c9f9c9a5a5b335af3eeff8bd20f0e1f61ffde0c559acade20c1891e6de7"
WORKFLOW = ".github/workflows/reusable-discovery-intake.yml"
MEMBER = "bronze-source-inventory-receipt.json"
RUNTIME_PATTERN = r"rustc 1\.95\.0 \([0-9a-f]{7,40} [0-9]{4}-[0-9]{2}-[0-9]{2}\)"
MAX_RECORD_BYTES = 32 * 1024 * 1024
PROJECTION_FIELDS = (
    "source_id",
    "qualification_source_bindings",
    "qualification_source_bindings_sha256",
    "actual_qualifying_revisions",
    "objects",
    "companion_identity",
    "initial_failed_receipt",
    "attribution",
)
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
Record = dict[str, Any]


class ReceivingError(ValueError):
    """A fixed diagnostic without provider text or source locators."""


def require(condition: bool, code: str) -> None:
    if not condition:
        raise ReceivingError(code)


def encoded(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def same(left: object, right: object) -> bool:
    return encoded(left) == encoded(right)


def integer(value: object, minimum: int = 0, maximum: int = 2**63 - 1) -> int:
    require(type(value) is int and minimum <= cast(int, value) <= maximum, "pxd_integer")
    return cast(int, value)


def bound(
    root: Path, binding: Record, paths: list[str], expected_path: str | None = None
) -> Record:
    path = binding.get("path")
    require(
        isinstance(path, str)
        and (path == expected_path if expected_path is not None else path.startswith(DIRECTORY))
        and path.endswith(".json"),
        "pxd_evidence_path",
    )
    size = integer(binding.get("size_bytes"), 1, MAX_RECORD_BYTES)
    checksum = pipeline.hex_value(binding.get("sha256"))
    path = cast(str, path)
    file = pub.local_path(root, path)
    require(file.is_file() and file.stat().st_size == size, "pxd_evidence_size")
    with file.open("rb") as stream:
        raw = stream.read(size + 1)
    require(len(raw) == size, "pxd_evidence_size")
    require(pipeline.digest(raw) == checksum, "pxd_evidence_digest")
    paths.append(path)
    return pipeline.load_json(raw)


def fixed(root: Path, path: str, checksum: str, paths: list[str]) -> Record:
    file = pub.local_path(root, path)
    return bound(
        root, {"path": path, "size_bytes": file.stat().st_size, "sha256": checksum}, paths, path
    )


def transfers(value: Record, size: int, *, exact: bool) -> list[Record]:
    rows = pipeline.records(value["transfer_attempts"])
    require(1 <= len(rows) <= 2, "pxd_transfer_attempt_count")
    total = 0
    for number, row in enumerate(rows, 1):
        require(same(row["number"], number), "pxd_transfer_attempt_number")
        total += integer(row["received_bytes"], 0, size + int(exact))
        if exact:
            require(
                set(row)
                == {
                    "number",
                    "received_bytes",
                    "response_status",
                    "response_content_length",
                    "elapsed_milliseconds",
                    "outcome",
                },
                "pxd_transfer_diagnostic_fields",
            )
            integer(row["elapsed_milliseconds"])
            status, length = row["response_status"], row["response_content_length"]
            if status is not None:
                integer(status, 100, 599)
            if length is not None:
                integer(length, 0, 10**20 - 1)
            require(
                row["outcome"] == "complete"
                if number == len(rows)
                else row["outcome"] in RETRY_OUTCOMES,
                "pxd_transfer_outcome",
            )
        else:
            require(set(row) == {"number", "received_bytes"}, "pxd_companion_diagnostics")
    require(same(value["transferred_bytes"], total), "pxd_transfer_total")
    require(same(rows[-1]["received_bytes"], size), "pxd_final_transfer_size")
    if exact:
        require(
            same(rows[-1]["response_status"], 200)
            and rows[-1]["response_content_length"] in (None, size),
            "pxd_final_transfer_response",
        )
    return rows


def attribution(row: Record, actual: Record, reviewer: str) -> Record:
    index = integer(row["object_index"], 0, 11)
    revision = pipeline.hex_value(row["actual_source_revision"], 40)
    for key in ("run_id", "run_attempt", "job_id"):
        integer(row[key], 1)
    artifact, member = row["artifact"], row["receipt"]
    integer(artifact["id"], 1)
    integer(artifact["size_bytes"], 1, MAX_RECORD_BYTES * 2)
    pipeline.hex_value(artifact["sha256"])
    expected = {
        "object_index": index,
        "repository": "edithatogo/rare-venomics",
        "workflow_path": WORKFLOW,
        "event": "workflow_dispatch",
        "source_revision": revision,
        "run_id": row["run_id"],
        "run_attempt": row["run_attempt"],
        "job_id": row["job_id"],
        "run_status": "completed",
        "run_conclusion": row["run_conclusion"],
        "job_status": "completed",
        "job_conclusion": "success",
        "artifact_id": artifact["id"],
        "artifact_name": artifact["name"],
        "artifact_size_bytes": artifact["size_bytes"],
        "artifact_sha256": artifact["sha256"],
        "artifact_expired": False,
        "member_name": MEMBER,
        "member_size_bytes": member["size_bytes"],
        "member_sha256": member["sha256"],
        "reviewer": reviewer,
    }
    require(
        all(same(actual.get(key), value) for key, value in expected.items())
        and row["job_status"] == "completed"
        and row["job_conclusion"] == "success"
        and row["run_conclusion"] in RUN_CONCLUSIONS
        and member["member_name"] == MEMBER
        and artifact["name"]
        == (
            f"bronze-source-metadata-{revision}-{row['run_id']}-"
            f"{row['run_attempt']}-pxd016503-{index}"
        ),
        "pxd_job_artifact_attribution",
    )
    job_name = actual["job_name"]
    require(
        isinstance(job_name, str)
        and job_name.startswith("Receive fixed Bronze source metadata")
        and len(job_name) <= 160,
        "pxd_job_name",
    )
    upload = actual["upload_step"]
    require(
        same(upload["job_id"], row["job_id"])
        and same(upload["artifact_id"], artifact["id"])
        and upload["artifact_name"] == artifact["name"]
        and upload["artifact_sha256"] == artifact["sha256"]
        and upload["conclusion"] == "success"
        and upload["representation"] == "received_upload_step_projection",
        "pxd_upload_attribution",
    )
    pipeline.hex_value(upload["evidence_sha256"])
    return expected


def producer(receipt: Record, row: Record, contract: Record, data: Record, inputs: Record) -> None:
    expected = {
        "schema_version": 1,
        "inventory_id": "envenomation-fixed-source-metadata-2026-12-19",
        "status": "fixed_native_subset_enumerated",
        "source_revision": row["actual_source_revision"],
        "run_id": str(row["run_id"]),
        "run_attempt": str(row["run_attempt"]),
        "source_before_validated": True,
        "source_after_validated": True,
        "recovery_contract_sha256": contract["original_contracts"]["recovery"]["sha256"],
        "source_bindings": contract["source_bundle"]["source_bindings"],
        "native_exit_code": 0,
        "native_timed_out": False,
        "complete_primary_response_count": 7,
        "not_enumerated_source_count": 11,
        "raw_metadata_cleanup_complete": True,
        "temporary_originals_cleanup_complete": True,
    }
    require(
        all(same(receipt.get(key), value) for key, value in expected.items())
        and all(receipt.get(key) is False for key in FALSE_FIELDS)
        and receipt.get("provider_errors_disclosed") is False
        and receipt.get("filename_and_locations_disclosed") is False
        and not {
            "failure",
            "failure_stage",
            "error_code",
            "payload_qualification",
            "pxd021561_qualification",
        }.intersection(receipt),
        "pxd_producer_receipt",
    )
    require(
        isinstance(receipt.get("native_runtime"), str)
        and re.fullmatch(RUNTIME_PATTERN, receipt["native_runtime"]) is not None,
        "pxd_native_runtime",
    )
    rows = pipeline.records(receipt["records"])
    require(
        same([entry["source_id"] for entry in rows], inputs["source_ids"])
        and all(
            entry["status"]
            == (
                "complete_primary_response_enumerated"
                if entry["source_id"] in inputs["native_pride_ids"]
                else "not_enumerated_by_this_adapter"
            )
            for entry in rows
        ),
        "pxd_native_source_set",
    )
    (metadata,) = [entry for entry in rows if entry["source_id"] == "PXD016503"]
    require(
        same(metadata["files"], data["selection"])
        and same(metadata["source_file_count"], 12)
        and metadata["catalogue_sha256"] == data["catalogue"]["sha256"]
        and metadata["source_license_value_sha256"] == data["rights"]["source_license_value_sha256"]
        and metadata["payloads_downloaded"] is True
        and metadata["rights_review_complete"] is False
        and metadata["source_path_disclosure_review_complete"] is False
        and metadata["scientific_admission"] is False
        and metadata["full_source_backup_complete"] is False,
        "pxd_native_selection",
    )
    responses = pipeline.records(metadata["metadata_responses"])
    require(len(responses) == 2, "pxd_provider_responses")
    for declared, actual in zip(
        (data["project_response"], data["files_response"]), responses, strict=True
    ):
        require(
            actual["source_url"] == declared["url"]
            and same(actual["size_bytes"], declared["size_bytes"])
            and actual["sha256"] == declared["sha256"]
            and actual["redirect_observed"] is False
            and actual["cache_reused"] is False,
            "pxd_provider_response_identity",
        )


def measurement(receipt: Record, row: Record, contract: Record, declaration: Record) -> Record:
    value = receipt["pxd016503_recovery"]
    size = integer(declaration["source_size_bytes"], 1, 279_922_303)
    expected = {
        "source_id": "PXD016503",
        "record_type": "fixed_pxd016503_object_recovery",
        "contract_sha256": contract["original_contracts"]["recovery"]["sha256"],
        "data_contract_sha256": contract["original_contracts"]["data"]["sha256"],
        "object_index": row["object_index"],
        "indexed_objects": 12,
        "selected_count": 1,
        "status": "qualified",
        "qualified_count": 1,
        "qualified_bytes": size,
        "provider_checksum_algorithm_explicit": False,
    }
    require(
        all(same(value.get(key), item) for key, item in expected.items())
        and all(value.get(key) is False for key in ROW_FALSE_FIELDS),
        "pxd_object_qualification",
    )
    attempts = pipeline.records(value["attempts"])
    require(len(attempts) == 1, "pxd_single_object_attempt")
    seen = attempts[0]
    identity = (
        "opaque_object_id",
        "source_record_sha256",
        "source_file_category",
        "source_checksum",
    )
    require(
        all(
            same(seen[key], declaration[key]) and same(row[key], declaration[key])
            for key in identity
        )
        and seen["source_checksum_algorithm"] is None
        and row["source_checksum_algorithm"] is None
        and same(seen["declared_bytes"], size)
        and same(row["declared_bytes"], size)
        and seen["status"] == "qualified"
        and seen["download_attempted"] is True
        and seen["temporary_object_removed"] is True
        and same(seen["file_bytes_at_cleanup"], size)
        and same(row["observed_bytes"], size)
        and seen["provider_literal_matches_computed_sha1"] is True
        and row["source_before_validated"] is True
        and row["source_after_validated"] is True
        and row["cleanup_verified"] is True
        and row["accepted"] is True
        and not {"failure_stage", "error_code"}.intersection(seen),
        "pxd_object_identity",
    )
    checksum = pipeline.hex_value(seen["observed_sha256"])
    sha1 = pipeline.hex_value(seen["computed_sha1"], 40)
    require(
        row["observed_sha256"] == checksum
        and row["computed_sha1"] == sha1
        and sha1 == declaration["source_checksum"].lower(),
        "pxd_object_checksums",
    )
    transfers(seen, size, exact=True)
    return {
        "object_index": row["object_index"],
        "opaque_object_id": declaration["opaque_object_id"],
        "source_record_sha256": declaration["source_record_sha256"],
        "source_file_category": declaration["source_file_category"],
        "size_bytes": size,
        "sha256": checksum,
        "computed_sha1": sha1,
        "provider_checksum_algorithm": None,
        "contents_reviewed": False,
        "transferred_bytes": seen["transferred_bytes"],
        "transfer_attempts": seen["transfer_attempts"],
    }


def companion_measurement(receipt: Record, contract: Record, declaration: Record) -> Record:
    value = receipt["companion_qualification"]
    expected = {
        "source_id": "PXD016503",
        "contract_sha256": contract["original_contracts"]["companion"]["sha256"],
        "opaque_object_id": declaration["opaque_object_id"],
        "status": "qualified",
        "source_selection_verified": True,
        "download_attempted": True,
        "declared_bytes": 1330,
        "observed_bytes": 1330,
        "file_bytes_at_cleanup": 1330,
        "source_checksum_algorithm": "MD5",
        "source_checksum": declaration["declared_checksum"],
        "computed_md5": declaration["declared_checksum"],
        "declared_md5_matches": True,
        "source_file_credit": 0,
        "temporary_object_removed": True,
    }
    require(
        all(same(value.get(key), item) for key, item in expected.items())
        and all(value.get(key) is False for key in ROW_FALSE_FIELDS)
        and not {"failure_stage", "error_code", "reason"}.intersection(value),
        "pxd_companion_qualification",
    )
    checksum = pipeline.hex_value(value["observed_sha256"])
    transfers(value, 1330, exact=False)
    return {
        "opaque_object_id": declaration["opaque_object_id"],
        "size_bytes": 1330,
        "sha256": checksum,
        "declared_md5": declaration["declared_checksum"],
        "source_file_credit": 0,
        "contents_reviewed": False,
        "transferred_bytes": value["transferred_bytes"],
        "transfer_attempts": value["transfer_attempts"],
    }


def receive(root: Path, binding: Record) -> tuple[Record, list[str]]:
    """Validate already received metadata; the caller must bind its reviewed envelope."""
    try:
        return _receive(root, binding)
    except ReceivingError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, OSError):
        raise ReceivingError("pxd_receiving_shape") from None


def _receive(root: Path, binding: Record) -> tuple[Record, list[str]]:
    paths: list[str] = []
    contract = fixed(root, CONTRACT_PATH, CONTRACT_SHA256, paths)
    contract_path, contract_hash = CONTRACT_PATH, CONTRACT_SHA256
    source_hash = SOURCE_BINDINGS_SHA256
    # Only the exact reviewed receipt can select the later producer. An edited
    # envelope cannot choose a different source bundle by changing its own fields.
    historical = binding.get("sha256") == HISTORICAL_RECEIPT_SHA256
    if historical:
        contract_path, contract_hash = HISTORICAL_CONTRACT_PATH, HISTORICAL_CONTRACT_SHA256
        contract = fixed(root, contract_path, contract_hash, paths)
        source_hash = HISTORICAL_SOURCE_SHA256
    bundle = contract["source_bundle"]
    require(
        same(bundle["path_count"], 14)
        and len(bundle["source_bindings"]) == 14
        and pipeline.digest(encoded(bundle["source_bindings"])) == source_hash
        and bundle["source_bindings_sha256"] == source_hash,
        "pxd_fixed_source_bundle",
    )
    original = contract["original_contracts"]
    data = fixed(root, original["data"]["path"], original["data"]["sha256"], paths)
    companion = fixed(root, original["companion"]["path"], original["companion"]["sha256"], paths)
    fixed(root, original["recovery"]["path"], original["recovery"]["sha256"], paths)
    input_path = (
        "research/qualification/bronze-backup-reconciliation-2026-12-19/source-metadata-input.json"
    )
    inputs = fixed(root, input_path, bundle["source_bindings"][input_path], paths)
    initial = contract["initial_failed_receipt"]
    failed = bound(root, initial, paths, initial["path"])
    require(
        failed["status"] == "failed"
        and failed["error_code"] == "current_main_mismatch"
        and failed["failure_stage"] == "source_after"
        and failed["run_id"] == str(initial["run_id"])
        and failed["run_attempt"] == str(initial["run_attempt"])
        and same(initial["accepted_objects"], 0),
        "pxd_initial_failure_history",
    )
    value = bound(root, binding, paths, DIRECTORY + "byte-receiving.json")
    require(
        same(value.get("schema_version"), 1)
        and value.get("record_type") == "pxd016503_object_recovery_receiving"
        and value.get("status") == "independently_received"
        and value.get("record_is_actual_receiving") is True
        and value.get("source_id") == "PXD016503"
        and same(value.get("accepted_object_count"), 12)
        and same(value.get("accepted_companion_count"), 1)
        and all(value.get(key) is False for key in FALSE_FIELDS)
        and same(value["qualification_source_bindings"], bundle["source_bindings"])
        and value["qualification_source_bindings_sha256"] == source_hash
        and same(value["initial_failed_receipt"], initial)
        and same(value["contract"], {"path": contract_path, "sha256": contract_hash}),
        "pxd_receiving_not_accepted",
    )
    if historical:
        # Preserve every earlier observation without assigning additional credit.
        for earlier in pipeline.records(value["superseded_or_failed_recovery_observations"]):
            bound(root, earlier["receipt"], paths)
    review = bound(
        root,
        value["independent_receiving_review"],
        paths,
        DIRECTORY + "independent-receiving-review.json",
    )
    reviewer, preparer = review.get("reviewer"), value.get("prepared_by")
    require(
        isinstance(reviewer, str)
        and 0 < len(reviewer) <= 128
        and isinstance(preparer, str)
        and 0 < len(preparer) <= 128
        and reviewer != preparer
        and same(review.get("schema_version"), 1)
        and review.get("record_type") == "pxd016503_recovery_independent_review"
        and review.get("status") == "approved_actual_receiving"
        and review.get("source_id") == "PXD016503"
        and review.get("source_bindings_sha256") == source_hash
        and all(review.get(key) is False for key in FALSE_FIELDS)
        and review.get("approved_projection_sha256")
        == pipeline.digest(encoded({key: value[key] for key in PROJECTION_FIELDS})),
        "pxd_independent_receiving_review",
    )
    reviewer = cast(str, reviewer)
    attributions = bound(
        root, value["attribution"], paths, DIRECTORY + "job-artifact-attribution.json"
    )
    require(
        same(attributions.get("schema_version"), 1)
        and attributions.get("record_type") == "pxd016503_recovery_job_artifact_attribution"
        and attributions.get("status") == "independently_received"
        and attributions.get("source_id") == "PXD016503"
        and attributions.get("reviewer") == reviewer,
        "pxd_attribution_not_received",
    )
    jobs = pipeline.records(attributions["jobs"])
    rows = pipeline.records(value["objects"])
    require(
        len(rows) == len(jobs) == 12
        and {integer(row["object_index"], 0, 11) for row in rows} == set(range(12))
        and {integer(row["object_index"], 0, 11) for row in jobs} == set(range(12))
        and len({row["job_id"] for row in rows}) == 12
        and len({row["artifact"]["id"] for row in rows}) == 12
        and len({row["receipt"]["path"] for row in rows}) == 12,
        "pxd_twelve_unique_jobs",
    )
    revisions = value["actual_qualifying_revisions"]
    require(
        isinstance(revisions, list)
        and len(revisions) > 0
        and len(set(revisions)) == len(revisions)
        and set(revisions) == {row["actual_source_revision"] for row in rows},
        "pxd_qualifying_revisions",
    )
    for revision in revisions:
        pipeline.hex_value(revision, 40)
    by_index = {row["object_index"]: row for row in jobs}
    objects: list[Record] = []
    companions: list[Record] = []
    run_metadata: dict[tuple[int, int], Record] = {}
    source_revisions = pipeline.records(attributions["source_revisions"])
    require(
        len(source_revisions) == len(revisions)
        and {entry["source_revision"] for entry in source_revisions} == set(revisions),
        "pxd_source_revision_attribution",
    )
    expected_blobs = {entry["path"]: entry["git_blob"] for entry in bundle["files"]}
    for entry in source_revisions:
        require(
            same(entry["source_bindings"], bundle["source_bindings"])
            and entry["source_bindings_sha256"] == source_hash
            and same(entry["source_git_blobs"], expected_blobs)
            and entry["verified_by"] == reviewer
            and entry["source_tree_received"] is True,
            "pxd_source_tree_attribution",
        )
        pipeline.hex_value(entry["git_tree"], 40)
    for row in sorted(rows, key=lambda item: item["object_index"]):
        index = row["object_index"]
        actual = attribution(row, by_index[index], reviewer)
        run_key = (row["run_id"], row["run_attempt"])
        run = {key: actual[key] for key in ("source_revision", "run_status", "run_conclusion")}
        if run_key in run_metadata:
            require(same(run_metadata[run_key], run), "pxd_inconsistent_run_metadata")
        else:
            run_metadata[run_key] = run
        require(
            row["receipt"]["sha256"] != initial["sha256"],
            "pxd_initial_failure_not_recovery",
        )
        receipt = bound(root, row["receipt"], paths)
        producer(receipt, row, contract, data, inputs)
        observed = measurement(receipt, row, contract, data["selection"][index])
        observed["actual_receipt"] = {**actual, "retained_receipt": row["receipt"]}
        objects.append(observed)
        companion_seen = companion_measurement(receipt, contract, companion)
        companions.append(
            {
                "object_index": index,
                "run_id": row["run_id"],
                "run_attempt": row["run_attempt"],
                "job_id": row["job_id"],
                "receipt_sha256": row["receipt"]["sha256"],
                "observed_bytes": companion_seen["size_bytes"],
                "observed_sha256": companion_seen["sha256"],
                "transferred_bytes": companion_seen["transferred_bytes"],
                "transfer_attempts": companion_seen["transfer_attempts"],
            }
        )
    companion_digest = companions[0]["observed_sha256"]
    require(
        all(entry["observed_sha256"] == companion_digest for entry in companions),
        "pxd_companion_identity_disagreement",
    )
    companion_identity = {
        "opaque_object_id": companion["opaque_object_id"],
        "declared_bytes": 1330,
        "declared_checksum_algorithm": "MD5",
        "declared_checksum": companion["declared_checksum"],
        "observed_sha256": companion_digest,
        "accepted_job_observations": companions,
        "agrees_across_twelve_accepted_jobs": True,
        "source_file_credit": 0,
    }
    require(same(value["companion_identity"], companion_identity), "pxd_companion_receiving")
    require(
        len({entry["opaque_object_id"] for entry in objects}) == 12
        and sum(entry["size_bytes"] for entry in objects) == 1_900_055_265,
        "pxd_selected_object_closure",
    )
    require(value.get("deposit_inventory_decision") is None, "pxd_inventory_decision_separate")
    proof = {
        "record_type": "pxd016503_recovery_received_identity",
        "source_id": "PXD016503",
        "status": "independently_received",
        "source_bindings_sha256": source_hash,
        "actual_qualifying_revisions": revisions,
        "objects": objects,
        "companion": companion_identity,
        "data_object_count": 12,
        "companion_object_count": 1,
        "selected_object_count": 13,
        "selected_bytes": 1_900_056_595,
        "initial_failed_receipt": initial,
        "initial_failed_receipt_credit": 0,
        "contents_reviewed": False,
        "deposit_inventory_decision": None,
        "publication": False,
        "scientific_admission": False,
        "full_source_backup_complete": False,
    }
    return proof, list(dict.fromkeys(paths))
