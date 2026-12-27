"""Plan and reconcile the reviewed envenomation archive, without publishing data."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any, cast

Record = dict[str, Any]
CATALOGUE_PATH = "research/releases/2026-12-18-envenomation-omics-intake/sources.json"
COVERAGE_PATH = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "coverage-metabolights-raw-2026-12-27.json"
)
MTBLS9306_REVIEW_PATH = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "mtbls9306-raw-inventory-review-2026-12-27.json"
)
MTBLS9306_REMAINING_REVIEW_PATH = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "mtbls9306-raw-remaining-inventory-review-2026-12-27.json"
)
MTBLS5430_REVIEW_PATH = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "mtbls5430-raw-inventory-review-2026-12-27.json"
)
MTBLS5430_RELEASE_MAP_SHA256 = "6e8ba86d8376ae869e5807b6e7c26fdc547b20a7a5ea0f3696339f25ffd6e19a"
MTBLS9306_RAW_ONLY_REVIEW_PATH = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "mtbls9306-raw-only-inventory-review-2026-12-27.json"
)
MTBLS9306_REMAINING_RAW_ONLY_REVIEW_PATH = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "mtbls9306-raw-only-remaining-inventory-review-2026-12-27.json"
)
MTBLS5430_RAW_ONLY_REVIEW_PATH = (
    "research/qualification/envenomation-archive-2026-12-18/"
    "mtbls5430-raw-only-inventory-review-2026-12-27.json"
)
MTBLS5430_ACTIVE_MAP_SHA256 = "eb43b336c46998b988546ec4f6fe212abc1df5768d0f799314868f937249ec65"
BATCH_LIMIT = 4_000_000_000
# The manual publisher may select only these reviewed, preservation-only manifests.
# This also pins any notice and metadata in the batches, not just original files.
HOSTED_MANIFESTS = {
    "2026-12-08-plos-supplements": "b80a8aad5fbadb055c50194838d4b0e94022236cc9ce7fb2b05a3feb7d4cbbcc",
    "2026-12-08-skin-supplement": "a5860a6acd5ad64ee0572cd6c917cc6e787412eb07046af19f9a9c0a4df7a535",
    "2026-12-18-envenomation-omics-intake": "93ec9ba4dea83d3d4f17b099ed94c4dc1158be38127145f5d9e28d458fc308c6",
    "2026-12-25-pmc-supplements": "6aede5a4f954deab384e0559c7031ee10b15769e06ba1ec6c2e89ae62bbcb084",
    "2026-12-26-bronze-inventory": "3f8910aebae0af8d614fac89d877970881152b2206c1964f30794307b3373597",
    "2026-12-27-mtbls9306-raw-originals": "bac7efed898ef82c586b6457a67ffda8e2786ed5b38acbf82c88225fcd26167a",
    "2026-12-27-mtbls9306-raw-remaining": "548592352c1d1c78e55c713632c55f7896b35ea138013cdbbfa1684ff06a0c86",
    "2026-12-27-mtbls5430-raw-batch-03": "c6e895851959516829242340883f994261ac3f3d04ca0f947d2a31f5a504505d",
    "2026-12-27-mtbls5430-raw-batch-04": "869d67dfeee8005237ebbfeaf60a3d723e81613a6043a764a302a9725f21f8ab",
    "2026-12-27-mtbls5430-raw-batch-05": "33556983a5c5b40e3f57a3420b2a905a2f587cae40932d3db9579571218c8a06",
    "2026-12-27-mtbls5430-raw-batch-06": "6d067ee22fbb36d95f89d4978ff1015cce7bba8687d4e97e1201e9b90398f3cc",
    "2026-12-27-mtbls5430-raw-batch-07": "7485cbbf73e533a578b773697ac6bd6c371b9db1fb322fb843c3529045b84470",
    "2026-12-27-mtbls5430-raw-batch-08": "e5770ee8fa499ebc79ddc521b3c12d0570d3777c5e438c2c86df4e5cdd7a6085",
    "2026-12-27-mtbls5430-raw-batch-09": "ec6bbc54bfb86e4ef37a55404132babf9e3301562abca47e4b3f7fd960423d5f",
    "2026-12-27-mtbls5430-raw-batch-10": "f5f9999736a0345773caa1261b08c80574a113e8834a15320edacbbf61572c09",
    "2026-12-27-mtbls5430-raw-batch-11": "650dc54d050d404945cd4de56fb7818126706c32508ab0f87faa28ac43322115",
    "2026-12-27-mtbls5430-raw-batch-12": "83bad9fbe84326e266121e785cd14b08ae8965e0833bf2812e65aa4fcb9b0000",
    "2026-12-27-mtbls5430-raw-batch-13": "c6d0047411019b83ba2749774a741246b19411b99c972b0ffbc07ecca8149ccb",
    "2026-12-27-mtbls5430-raw-batch-14": "dedf33ef79640f81944d87c7d899080afd64c9b02f94d6e7a800dd45f73e8e8a",
    "2026-12-27-mtbls5430-raw-batch-15": "325207eca7e2a3a58eb77563547742d22c92835f8fc3961af321909f763d3099",
    "2026-12-27-mtbls5430-raw-batch-16": "f197aa667756fca2600d373d0dd4395ab37733e3ab3200b7a9c8f9a57cd02303",
}
SOURCE_KINDS = {"source_archive", "external_source"}


def unique(rows: list[Record], key: str) -> dict[str, Record]:
    result: dict[str, Record] = {}
    for row in rows:
        value = row[key]
        if not isinstance(value, str) or not value or value in result:
            raise ValueError(f"invalid or duplicate {key}")
        result[value] = row
    return result


def file_reference(obj: Record) -> Record:
    release_id = obj.get("release_id")
    if release_id is None:
        match = re.fullmatch(
            r"research/releases/([A-Za-z0-9_-]+)/manifest\.json",
            str(obj.get("hash_evidence", "")),
        )
        if not match:
            raise ValueError("archive object lacks its registered release identity")
        release_id = match[1]
    path = obj["path_in_repo"]
    size = obj["size_bytes"]
    digest = obj["sha256"]
    if (
        not isinstance(release_id, str)
        or not release_id
        or not isinstance(path, str)
        or not path.startswith("bronze/")
        or not isinstance(digest, str)
        or not re.fullmatch(r"[0-9a-f]{64}", digest)
        or type(size) is not int
        or size <= 0
    ):
        raise ValueError("invalid original-file reference")
    return {"release_id": release_id, "path_in_repo": path, "size_bytes": size, "sha256": digest}


def pxd016503_transition(
    root: Path, coverage: list[Record], review: Record
) -> tuple[Record, list[str]]:
    """Receive one exact deposit transition without changing earlier source decisions."""
    import pipeline
    import publisher as pub

    directory = "research/qualification/pxd016503-publication-2026-12-27/"
    qualifier = "research/qualification/pxd016503-byte-qualification-2026-12-27/"
    release_id = "2026-12-27-pxd016503-originals"
    source_id = "PXD016503"
    paths: list[str] = []

    def require(condition: bool, message: str) -> None:
        if not condition:
            raise ValueError(message)

    def same(left: object, right: object) -> bool:
        return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
            right, sort_keys=True, allow_nan=False
        )

    def receive(binding: Record, expected_path: str | None = None) -> Record:
        path = binding.get("path")
        size = binding.get("size_bytes")
        require(
            isinstance(path, str)
            and (path == expected_path if expected_path is not None else path.startswith(directory))
            and type(size) is int
            and 0 < size <= 32 * 1024 * 1024,
            "PXD preservation evidence path or bound differs",
        )
        path = cast(str, path)
        checksum = pipeline.hex_value(binding.get("sha256"))
        file = pub.local_path(root, path)
        require(file.is_file() and file.stat().st_size == size, "PXD evidence size differs")
        raw = file.read_bytes()
        require(pipeline.digest(raw) == checksum, "PXD preservation evidence digest differs")
        paths.append(path)
        return pipeline.load_json(raw)

    require(
        type(review.get("schema_version")) is int
        and review["schema_version"] == 1
        and review.get("record_type") == "pxd016503_source_preservation_transition"
        and review.get("source_id") == source_id
        and review.get("status") == "approved_exact_public_preservation"
        and review.get("publication") is False
        and review.get("scientific_admission") is False
        and review.get("whole_archive_complete") is False,
        "PXD preservation transition is not received",
    )
    prior = review["prior_coverage"]
    require(
        prior["sha256"] == "2f81424c8b9012c2cda63d603b1b0e279280989e81e30a3f3c267f6f93371dad",
        "PXD transition historical coverage changed",
    )
    previous = receive(
        prior, "research/qualification/envenomation-archive-2026-12-18/coverage-2026-12-26.json"
    )
    old = unique(pipeline.records(previous["records"]), "source_id")
    current = unique(coverage, "source_id")
    require(
        len(current) == 18
        and current.keys() == old.keys()
        and all(same(row, current[key]) for key, row in old.items() if key != source_id)
        and same(
            review["source_catalogue"],
            {"path": CATALOGUE_PATH, "sha256": previous["catalogue_sha256"]},
        ),
        "PXD transition changes another source or catalogue",
    )
    historical = old[source_id]
    require(
        historical["state"] == "pending"
        and historical["files"] == []
        and historical["inventory"]["complete"] is False
        and historical["inventory"]["expected_files"] is None
        and same(historical["inventory"]["known_registered_files"], 0),
        "PXD historical source decision differs",
    )
    contracts = review["contracts"]
    require(
        contracts["data"]["sha256"]
        == "c3e9ef4fb7610d8ad8b8aa011cdf501780379a729dc58bdffe39a0009141861f"
        and contracts["companion"]["sha256"]
        == "4562fc6a0c62cadea8d2f9a73d288133963b9c54d6e744e46c5bb10afa33ebf0",
        "PXD qualification contract differs",
    )
    data = receive(contracts["data"], qualifier + "contract.json")
    companion = receive(contracts["companion"], qualifier + "companion-contract.json")
    require(
        review["source_map"]["sha256"]
        == "632b2030e1c19e78bb3d202f968bc8e20c49d61164d6e88fa8364ffc7a237486",
        "PXD reviewed locator map differs",
    )
    mapping = receive(review["source_map"], directory + "source-map.json")
    manifest = receive(review["manifest"], f"research/releases/{release_id}/manifest.json")
    pub.validate_manifest(manifest)
    require(
        manifest["release_id"] == release_id
        and manifest.get("preparation_status") == "received_public_preservation"
        and manifest.get("publication") is False
        and manifest.get("scientific_admission") is False
        and review["manifest"]["sha256"] == HOSTED_MANIFESTS[release_id],
        "PXD release is not the exact received preservation manifest",
    )
    released = unique(
        [row for row in pipeline.records(manifest["objects"]) if row["kind"] in SOURCE_KINDS],
        "path_in_repo",
    )
    originals = unique(pipeline.records(mapping["objects"]), "path_in_repo")
    selected = unique(pipeline.records(current[source_id]["files"]), "path_in_repo")
    require(
        len(originals) == len(released) == len(selected) == 13
        and originals.keys() == released.keys() == selected.keys(),
        "PXD deposit objects are missing, duplicated or substituted",
    )
    file_review = receive(review["file_review"], directory + "file-release-review.json")
    decision = file_review.get("release_decision", {})
    require(
        file_review.get("source_id") == source_id
        and file_review.get("status") == "approved_exact_public_preservation"
        and same(
            decision,
            {
                "status": "approved_exact_public_preservation",
                "public_copy_approved": True,
                "data_originals": 12,
                "provider_manifest_companions": 1,
                "deposit_objects": 13,
                "publication_performed": False,
                "scientific_admission": False,
            },
        )
        and file_review["nonhuman_source_basis"]["human_clinical_source"] is False
        and file_review["nonhuman_source_basis"]["source_catalogue_classification"] == "venom_only"
        and file_review["source_terms_decision"]["project_declared_licence"]
        == data["rights"]["label"]
        and file_review["source_terms_decision"]["source_license_value_sha256"]
        == data["rights"]["source_license_value_sha256"],
        "PXD exact file preservation decision is not approved",
    )
    receiving = receive(review["byte_receiving"], directory + "byte-receiving.json")
    require(
        receiving.get("record_type") == "pxd016503_byte_receiving"
        and receiving.get("source_id") == source_id
        and receiving.get("status") == "received"
        and receiving.get("conclusion") == "success"
        and receiving.get("workflow_path") == ".github/workflows/reusable-discovery-intake.yml"
        and receiving["independent_review"]["status"] == "accepted"
        and all(
            receiving.get(field) is False
            for field in ("publication", "scientific_admission", "full_source_backup_complete")
        ),
        "PXD hosted byte receipt has not been independently received",
    )
    for field in ("run_id", "run_attempt", "job_id"):
        require(
            type(receiving.get(field)) is int and receiving[field] > 0,
            "PXD hosted run identity differs",
        )
    for field in ("source_revision", "source_tree"):
        require(
            pipeline.hex_value(receiving.get(field), 40) != "0" * 40,
            "PXD hosted source identity is empty",
        )
    artifact = receiving["artifact"]
    require(
        type(artifact.get("id")) is int
        and artifact["id"] > 0
        and type(artifact.get("size_bytes")) is int
        and artifact["size_bytes"] > 0,
        "PXD artifact identity differs",
    )
    pipeline.hex_value(artifact.get("sha256"))
    receipt = receive(receiving["receipt"])
    require(
        receipt.get("status") == "fixed_native_subset_enumerated"
        and receipt.get("source_revision") == receiving["source_revision"]
        and receipt.get("run_id") == str(receiving["run_id"])
        and receipt.get("run_attempt") == str(receiving["run_attempt"])
        and same(receipt.get("source_bindings"), receiving["qualification_source_bindings"])
        and receipt.get("raw_metadata_cleanup_complete") is True
        and receipt.get("temporary_originals_cleanup_complete") is True
        and all(
            receipt.get(field) is False
            for field in (
                "publication",
                "scientific_admission",
                "full_source_backup_complete",
                "provider_errors_disclosed",
                "filename_and_locations_disclosed",
            )
        ),
        "PXD qualifier source, cleanup or admission evidence differs",
    )
    bindings = receiving["qualification_source_bindings"]
    require(
        len(bindings) == 12
        and pipeline.digest(json.dumps(bindings, sort_keys=True, separators=(",", ":")).encode())
        == "7d209433e6bea285ac70f37f064e95e0b24324366f9a485489427b14005aa9a2"
        and bindings[qualifier + "contract.json"] == contracts["data"]["sha256"]
        and bindings[qualifier + "companion-contract.json"] == contracts["companion"]["sha256"]
        and bindings[CATALOGUE_PATH] == previous["catalogue_sha256"],
        "PXD qualifier source contracts differ",
    )
    for checksum in bindings.values():
        pipeline.hex_value(checksum)
    metadata = unique(pipeline.records(receipt["records"]), "source_id")[source_id]
    require(
        metadata["status"] == "complete_primary_response_enumerated"
        and same(metadata["files"], data["selection"])
        and metadata["source_license_value_sha256"]
        == data["rights"]["source_license_value_sha256"],
        "PXD complete provider selection differs",
    )
    responses = unique(pipeline.records(metadata["metadata_responses"]), "source_url")
    for identity in (data["project_response"], data["files_response"]):
        seen = responses[identity["url"]]
        require(
            same([seen["size_bytes"], seen["sha256"]], [identity["size_bytes"], identity["sha256"]])
            and seen["redirect_observed"] is False
            and seen["cache_reused"] is False,
            "PXD current provider response identity differs",
        )
    payload = receipt["payload_qualification"]
    require(
        payload["source_id"] == source_id
        and payload["contract_sha256"] == contracts["data"]["sha256"]
        and payload["status"] == "qualified"
        and same([payload["qualified_count"], payload["qualified_bytes"]], [12, 1_900_055_265])
        and payload["provider_checksum_algorithm_explicit"] is False,
        "PXD twelve-data-object qualification is incomplete",
    )
    attempts = unique(pipeline.records(payload["attempts"]), "opaque_object_id")
    declarations = unique(pipeline.records(data["selection"]), "opaque_object_id")
    reviewed = unique(pipeline.records(file_review["files"]), "opaque_object_id")
    require(
        len(attempts) == 12 and attempts.keys() == declarations.keys() == reviewed.keys(),
        "PXD data qualifier has missing or duplicate original identities",
    )

    def measurement(seen: Record, size: int, observed_field: str) -> str:
        transfers = pipeline.records(seen["transfer_attempts"])
        require(
            seen["status"] == "qualified"
            and seen["download_attempted"] is True
            and same(seen["declared_bytes"], size)
            and same(seen[observed_field], size)
            and seen["temporary_object_removed"] is True
            and 0 < len(transfers) <= 2
            and all(
                type(row.get("received_bytes")) is int and row["received_bytes"] >= 0
                for row in transfers
            )
            and type(seen["transferred_bytes"]) is int
            and seen["transferred_bytes"] == sum(row["received_bytes"] for row in transfers)
            and seen["transferred_bytes"] >= size,
            "PXD original byte identity, transfer accounting or cleanup differs",
        )
        return pipeline.hex_value(seen["observed_sha256"])

    scope = {"data_originals": 12, "provider_manifest_companions": 1, "deposit_objects": 13}
    expected_scope = {
        **scope,
        "declared_data_bytes": 1_900_055_265,
        "declared_companion_bytes": 1330,
        "declared_deposit_bytes": 1_900_056_595,
    }
    require(same(review["scope"], expected_scope), "PXD deposit and data counts are conflated")
    companion_seen = receipt["companion_qualification"]
    companion_sha = measurement(companion_seen, 1330, "observed_bytes")
    companion_review = file_review["companion_review"]
    require(
        companion_seen["source_id"] == source_id
        and companion_seen["contract_sha256"] == contracts["companion"]["sha256"]
        and companion_seen["opaque_object_id"] == companion["opaque_object_id"]
        and companion_seen["source_selection_verified"] is True
        and companion_seen["source_checksum_algorithm"] == "MD5"
        and companion_seen["source_checksum"] == companion["declared_checksum"]
        and companion_seen["computed_md5"] == companion["declared_checksum"]
        and companion_seen["declared_md5_matches"] is True
        and same(companion_seen["source_file_credit"], 0)
        and companion_review["opaque_object_id"] == companion["opaque_object_id"]
        and companion_review["final_artifact_release_approved"] is True
        and same(
            [
                companion_review["verified_size_bytes"],
                companion_review["verified_sha256"],
                companion_review["verified_md5"],
                companion_review["exact_declared_md5_match"],
            ],
            [1330, companion_sha, companion["declared_checksum"], True],
        ),
        "PXD companion qualification or separate release decision differs",
    )
    require(
        all(
            result.get(field) is False
            for result in (payload, companion_seen)
            for field in (
                "contents_reviewed",
                "disclosure_approved",
                "publication",
                "scientific_admission",
                "full_source_backup_complete",
            )
        ),
        "PXD qualification is misrepresented as artifact or scientific admission",
    )
    seen_data: set[str] = set()
    for path, original in originals.items():
        obj, selected_file = released[path], selected[path]
        require(
            obj["kind"] == "external_source"
            and all(
                obj[field] == original[field]
                for field in ("source_url", "cache_path", "local_path", "path_in_repo")
            ),
            "PXD original route or destination differs",
        )
        if original["source_url"] == companion["source_url"]:
            size, checksum = 1330, companion_sha
            require(obj.get("md5") == companion["declared_checksum"], "PXD companion MD5 differs")
        else:
            opaque = original["review_binding"]["opaque_object_id"]
            require(opaque not in seen_data, "PXD original mapping is duplicated")
            seen_data.add(opaque)
            declaration, seen, approved = declarations[opaque], attempts[opaque], reviewed[opaque]
            size = declaration["source_size_bytes"]
            checksum = measurement(seen, size, "file_bytes_at_cleanup")
            require(
                seen["source_record_sha256"]
                == declaration["source_record_sha256"]
                == original["review_binding"]["source_record_sha256"]
                == approved["source_record_sha256"]
                and seen["source_file_category"] == declaration["source_file_category"]
                and seen["source_checksum"] == declaration["source_checksum"]
                and seen["source_checksum_algorithm"] is None
                and seen["computed_sha1"] == declaration["source_checksum"].lower()
                and seen["provider_literal_matches_computed_sha1"] is True
                and same(
                    [approved["verified_size_bytes"], approved["verified_sha256"]],
                    [size, checksum],
                ),
                "PXD original declaration, byte result or release review differs",
            )
        require(
            same([obj["size_bytes"], obj["sha256"]], [size, checksum])
            and same(
                selected_file,
                {
                    "release_id": release_id,
                    "path_in_repo": path,
                    "size_bytes": size,
                    "sha256": checksum,
                },
            ),
            "PXD selected original is not the exact received manifest object",
        )
    require(seen_data == declarations.keys(), "PXD source map omits a data original")
    row = current[source_id]
    inventory = row["inventory"]
    complete = inventory["complete"]
    require(
        type(complete) is bool
        and row["state"] == ("complete" if complete else "pending")
        and same(inventory["expected_files"], 13 if complete else None)
        and same(inventory["known_registered_files"], 13)
        and same(inventory["rights_scope"], historical["inventory"]["rights_scope"])
        and inventory["published_supplement_inventory"] is None
        and inventory["pending_supplement_qualification"] == [],
        "PXD deposit inventory or historical article scope differs",
    )
    return {
        **scope,
        "selected": 13,
        "selected_bytes": 1_900_056_595,
        "historical_selected": 0,
        "historical_state": "pending",
        "historical_expected_files": None,
        "inventory_complete": complete,
    }, list(dict.fromkeys(paths))


def _measured_raw_originals(
    source_id: str,
    release_id: str,
    reviewed: list[Record],
    manifest: Record,
    inventory: dict[str, Record],
    measurements: dict[str, Record],
    provider: Record,
    *,
    original_batch: int | None = None,
) -> tuple[list[Record], dict[int, int]]:
    """Bind unchanged instrument originals to exact metadata and individual byte receipts."""
    import pipeline

    def require(condition: bool, message: str) -> None:
        if not condition:
            raise ValueError(message)

    def same(left: object, right: object) -> bool:
        return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
            right, sort_keys=True, allow_nan=False
        )

    originals = unique(
        [obj for obj in pipeline.records(manifest["objects"]) if obj["kind"] in SOURCE_KINDS],
        "source_url",
    )
    require(
        len(reviewed) == len(originals)
        and {row["source_url"] for row in reviewed} == originals.keys(),
        "RAW manifest differs from its reviewed source locator set",
    )
    declared = unique(pipeline.records(provider["files"]), "file")
    refs: list[Record] = []
    runs: dict[int, int] = {}
    for row in reviewed:
        url = row["source_url"]
        locator = row["locator_sha256"]
        old_file, seen, declared_file = (
            inventory[url],
            measurements[locator],
            declared[row["provider_path"]],
        )
        obj = originals[url]
        if original_batch is not None:
            require(
                type(row.get("original_inventory_batch")) is int
                and row["original_inventory_batch"] == original_batch
                and row["measurement_record_group"] == original_batch
                and old_file["batch"] == seen["group"] == original_batch,
                "RAW original inventory group differs from the fixed release batch",
            )
        size, checksum = row["size_bytes"], row["observed_sha256"]
        receipt = row["actual_receipt"]
        cache = row["path_in_repo"].removeprefix("bronze/")
        require(
            locator == pipeline.digest(url.encode())
            and url == provider["base_url"] + row["provider_path"]
            and row["native_algorithm"] == "SHA-256"
            and checksum == row["native_checksum"] == declared_file["provider_sha256"]
            and row["provider_revision"] == provider["provider_revision"] == 2
            and old_file["source_id"] == source_id
            and old_file["origin"] == "current_deposit"
            and old_file["role"] == declared_file["role"] == "raw_data"
            and old_file["format"] == "raw"
            and old_file["public_copy_approved"] is False
            and old_file["archive_disposition"] == "source_linked"
            and "path_in_repo" not in old_file
            and same(
                [old_file["size_bytes"], old_file["observed_sha256"], old_file["batch"]],
                [size, checksum, seen["group"]],
            )
            and same([seen["size_bytes"], seen["sha256"]], [size, checksum])
            and same(declared_file["size_bytes"], size)
            and same(seen["receipt"], receipt)
            and all(
                same(old_file["receipt_" + field], receipt[field])
                for field in ("run_id", "run_attempt", "artifact_id", "job_id")
            )
            and same(seen["screen"], {"container": "opaque", "contents_reviewed": False})
            and "administrative" not in seen,
            "RAW original differs from its exact historical measurement",
        )
        require(
            obj["kind"] == "external_source"
            and obj["path_in_repo"] == row["path_in_repo"]
            and obj["cache_path"] == obj["local_path"] == cache
            and "md5" not in obj
            and same([obj["size_bytes"], obj["sha256"]], [size, checksum])
            and same(
                obj["review_binding"],
                {
                    "locator_sha256": locator,
                    "provider_revision": 2,
                    **(
                        {"original_inventory_batch": original_batch}
                        if original_batch is not None
                        else {}
                    ),
                    "native_algorithm": "SHA-256",
                    "native_checksum": checksum,
                    "actual_receipt": receipt,
                    "observed_screen": {"container": "opaque", "contents_reviewed": False},
                    "decision": "approved_for_unchanged_public_preservation",
                    "scientific_admission": False,
                },
            ),
            "RAW manifest route, bytes or source review binding differs",
        )
        runs[receipt["run_id"]] = runs.get(receipt["run_id"], 0) + 1
        refs.append(
            {
                "release_id": release_id,
                "path_in_repo": obj["path_in_repo"],
                "size_bytes": size,
                "sha256": checksum,
            }
        )
    return refs, runs


def mtbls9306_transition(
    root: Path, coverage: list[Record], review: Record
) -> tuple[Record, list[str]]:
    """Receive the first fixed RAW tranche after the separately validated PXD snapshot."""
    return _mtbls9306_raw_transition(root, coverage, review, remaining=False)


def mtbls9306_remaining_transition(
    root: Path, coverage: list[Record], review: Record
) -> tuple[Record, list[str]]:
    """Receive the second fixed RAW tranche while preserving its first-tranche predecessor."""
    return _mtbls9306_raw_transition(root, coverage, review, remaining=True)


def mtbls9306_raw_only_transition(
    root: Path, coverage: list[Record], review: Record
) -> tuple[Record, list[str]]:
    """Receive the fixed first RAW tranche without selecting unqualified PXD originals."""
    return _mtbls9306_raw_transition(root, coverage, review, remaining=False, raw_only=True)


def mtbls9306_remaining_raw_only_transition(
    root: Path, coverage: list[Record], review: Record
) -> tuple[Record, list[str]]:
    """Receive the fixed second RAW tranche after its RAW-only first predecessor."""
    return _mtbls9306_raw_transition(root, coverage, review, remaining=True, raw_only=True)


def _mtbls9306_raw_transition(
    root: Path,
    coverage: list[Record],
    review: Record,
    *,
    remaining: bool,
    raw_only: bool = False,
) -> tuple[Record, list[str]]:
    """Share the exact per-file checks between two independently frozen source decisions."""
    import pipeline
    import publisher as pub

    source_id = "MTBLS9306"
    if remaining:
        release_id = "2026-12-27-mtbls9306-raw-remaining"
        directory = "research/qualification/mtbls9306-raw-remaining-2026-12-27/"
        prior_path = (
            "research/qualification/envenomation-archive-2026-12-18/"
            "coverage-pxd016503-mtbls9306-2026-12-27.json"
        )
        record_type = "mtbls9306_remaining_raw_preservation_transition"
        review_sha = "6de18c202eb88ca157d3db02673c46a9b288362413b51529c0b8eb41a18f604c"
        count, distinct, total = 25, 22, 2_417_216_811
        previous_selected, previous_deposit = 45, 42
        notice_size = 1731
        notice_sha = "4eaf1aee4a4ed1a4881f1bc2e3530b346c630195a4223a8912a084079a385748"
        expected_runs = {51887104092: 17, 51908937384: 8}
        unresolved = (
            "Current revision 2 accounts for 70 study files: 67 are selected across the "
            "dated study tranche and the two reviewed RAW successors; the two ZIP files "
            "and the contact TXT remain source-linked. Whole-source completeness remains "
            "unproven. Three article attachments are selected separately; the remaining "
            "article hold is unchanged."
        )
    else:
        release_id = "2026-12-27-mtbls9306-raw-originals"
        directory = "research/qualification/mtbls9306-raw-preservation-2026-12-27/"
        prior_path = (
            "research/qualification/envenomation-archive-2026-12-18/coverage-2026-12-27.json"
        )
        record_type = "mtbls9306_additive_preservation_transition"
        review_sha = "01f4c08f3e2256ca5e190b24a33f6b4ac8d70b77a389f6fdbf46193b5b112ca0"
        count, distinct, total = 35, 32, 3_171_514_960
        previous_selected, previous_deposit = 10, 7
        notice_size = 1732
        notice_sha = "467d7088ccae86d513ab0f18f25d618adeeeab2a1c0a261b69c904d9a450cce1"
        expected_runs = {51887104092: 17, 51908937384: 18}
        unresolved = (
            "Current revision 2 accounts for 70 study files: 42 are selected across the "
            "dated study tranche and this 35-RAW successor; 28 remain source-linked. "
            "Whole-source completeness remains unproven. Three article attachments "
            "are selected separately; the remaining article hold is unchanged."
        )
    if raw_only:
        prior_path = (
            "research/qualification/envenomation-archive-2026-12-18/"
            + (
                "coverage-mtbls9306-raw-first-2026-12-27.json"
                if remaining
                else "coverage-2026-12-26.json"
            )
        )
        record_type = (
            "mtbls9306_remaining_raw_only_preservation_transition"
            if remaining
            else "mtbls9306_raw_only_preservation_transition"
        )
    manifest_status = (
        "source_qualified_awaiting_publication" if raw_only else "received_public_preservation"
    )
    paths: list[str] = []

    def require(condition: bool, message: str) -> None:
        if not condition:
            raise ValueError(message)

    def same(left: object, right: object) -> bool:
        return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
            right, sort_keys=True, allow_nan=False
        )

    def receive(binding: Record, expected_path: str) -> Record:
        size = binding.get("size_bytes")
        require(
            binding.get("path") == expected_path
            and type(size) is int
            and 0 < size <= 32 * 1024 * 1024,
            "RAW preservation evidence path or bound differs",
        )
        file = pub.local_path(root, expected_path)
        require(file.is_file() and file.stat().st_size == size, "RAW evidence size differs")
        raw = file.read_bytes()
        require(
            pipeline.digest(raw) == pipeline.hex_value(binding.get("sha256")),
            "RAW preservation evidence digest differs",
        )
        paths.append(expected_path)
        return pipeline.load_json(raw)

    require(
        review.get("record_type") == record_type
        and type(review.get("schema_version")) is int
        and review["schema_version"] == 1
        and review.get("source_id") == source_id
        and review.get("status") == "approved_exact_public_preservation"
        and all(
            review.get(field) is False
            for field in ("publication", "scientific_admission", "whole_archive_complete")
        ),
        "RAW preservation transition is not received",
    )
    previous = receive(review["prior_coverage"], prior_path)
    catalogue_raw = pub.local_path(root, CATALOGUE_PATH).read_bytes()
    previous_rows, previous_paths = read_coverage(
        root, catalogue_raw, pub.local_path(root, prior_path).read_bytes()
    )
    paths.extend(previous_paths)
    old = unique(previous_rows, "source_id")
    current = unique(coverage, "source_id")
    require(
        len(current) == 18
        and current.keys() == old.keys()
        and all(same(row, current[key]) for key, row in old.items() if key != source_id)
        and same(
            review["source_catalogue"],
            {"path": CATALOGUE_PATH, "sha256": previous["catalogue_sha256"]},
        ),
        "RAW transition changes another source or its predecessor",
    )
    predecessor: Record | None
    if raw_only:
        require(
            review.get("unqualified_pxd_state_unchanged") is True,
            "RAW-only transition must preserve the unqualified PXD source",
        )
    if remaining:
        first_review_path = MTBLS9306_RAW_ONLY_REVIEW_PATH if raw_only else MTBLS9306_REVIEW_PATH
        require(
            old[source_id]["evidence"] == first_review_path,
            "RAW second tranche lacks its exact first-tranche predecessor",
        )
        prior_review = pipeline.load_json(pub.local_path(root, first_review_path).read_bytes())
        if raw_only:
            predecessor, _ = mtbls9306_raw_only_transition(root, previous_rows, prior_review)
        else:
            predecessor, _ = mtbls9306_transition(root, previous_rows, prior_review)
    elif raw_only:
        require(
            review["prior_coverage"]["sha256"]
            == "2f81424c8b9012c2cda63d603b1b0e279280989e81e30a3f3c267f6f93371dad"
            and sum(len(row["files"]) for row in previous_rows) == 31
            and old["PXD016503"]["files"] == [],
            "RAW-only preservation requires the exact historical unselected PXD baseline",
        )
        predecessor = None
    else:
        pxd_review = pipeline.load_json(
            pub.local_path(root, old["PXD016503"]["evidence"]).read_bytes()
        )
        predecessor, _ = pxd016503_transition(root, previous_rows, pxd_review)
    require(
        review["file_review"]["sha256"] == review_sha,
        "RAW exact public preservation review differs",
    )
    approval = receive(review["file_review"], directory + "file-release-review.json")
    require(
        approval["source_id"] == source_id
        and approval["rights"]["declared_terms"] == "EMBL-EBI Terms of Use"
        and approval["rights"]["cc0"] is False
        and approval["rights"]["article_licence_inherited"] is False
        and approval["disclosure"]["contents_reviewed"] is False
        and approval["status"]["source_review_complete"] is True
        and approval["status"]["publication"] is False
        and approval["status"]["scientific_admission"] is False,
        "RAW source terms, opaque review or admission scope differs",
    )
    metadata: dict[str, Record] = {}
    expected_hashes = {
        "source_inventory": "2044cfb4e72a484877213ef334355a829fb3391f03fe4729eaa36f71124e8b01",
        "measurements": "75e12dc3882154e129143c7814dbaa9610d86f71ee444515566a561be72ea761",
        "provider": "d7670cf1f691d90099cfb10accaa3b2b2c2f00c33f3ff477a12ba0bd6a2f49d6",
    }
    expected_paths = {
        "source_inventory": "research/releases/2026-12-26-bronze-inventory/study-files.json",
        "measurements": (
            "research/qualification/bronze-backup-reconciliation-2026-12-19/"
            "source-file-measurements-2026-12-26.json"
        ),
        "provider": (
            "research/qualification/bronze-backup-reconciliation-2026-12-19/"
            "metabolights-current-2026-12-26.json"
        ),
    }
    require(review["metadata"].keys() == expected_paths.keys(), "RAW metadata scope differs")
    for name, path in expected_paths.items():
        binding = review["metadata"][name]
        require(binding["sha256"] == expected_hashes[name], "RAW historical measurement differs")
        metadata[name] = receive(binding, path)
    inventory = unique(pipeline.records(metadata["source_inventory"]["files"]), "url")
    measurements = unique(pipeline.records(metadata["measurements"]["files"]), "locator_sha256")
    provider = unique(pipeline.records(metadata["provider"]["studies"]), "study")[source_id]
    reviewed = pipeline.records(approval["files"])
    manifest = receive(review["manifest"], f"research/releases/{release_id}/manifest.json")
    pub.validate_manifest(manifest)
    require(
        manifest["release_id"] == release_id
        and manifest["preparation_status"] == manifest_status
        and review["manifest"]["sha256"] == HOSTED_MANIFESTS[release_id]
        and len(manifest["objects"]) == count + 1
        and all(
            manifest.get(field) is False
            for field in (
                "publication",
                "publication_verified",
                "scientific_admission",
                "complete_dataset_backup",
            )
        ),
        "RAW manifest is not the exact received preservation selection",
    )
    originals = unique(
        [obj for obj in pipeline.records(manifest["objects"]) if obj["kind"] in SOURCE_KINDS],
        "source_url",
    )
    require(
        len(reviewed) == len(originals) == count
        and {row["source_url"] for row in reviewed} == originals.keys()
        and len({row["observed_sha256"] for row in reviewed}) == distinct
        and sum(row["size_bytes"] for row in reviewed) == total,
        "RAW path count, payload multiplicity or byte total differs",
    )
    refs, runs = _measured_raw_originals(
        source_id, release_id, reviewed, manifest, inventory, measurements, provider
    )
    require(runs == expected_runs, "RAW receipt edition counts differ")
    (notice,) = [obj for obj in manifest["objects"] if obj["kind"] == "metadata"]
    notice_path = f"research/releases/{release_id}/NOTICE.md"
    require(
        notice["source_path"] == notice_path
        and notice["path_in_repo"] == f"releases/{release_id}/NOTICE.md"
        and same(notice["size_bytes"], notice_size)
        and notice["sha256"] == notice_sha,
        "RAW preservation notice differs",
    )
    pub.verify_file(pub.local_path(root, notice_path), notice)
    paths.append(notice_path)
    prior_row, row = old[source_id], current[source_id]
    expected_inventory = {
        **prior_row["inventory"],
        "known_registered_files": previous_selected + count,
        "unresolved": unresolved,
    }
    if remaining:
        prior_raw = prior_row["files"][10:]
        require(
            len(prior_raw) == 35
            and not (
                {obj["path_in_repo"] for obj in prior_row["files"]}
                & {obj["path_in_repo"] for obj in refs}
            )
            and len({obj["sha256"] for obj in [*prior_raw, *refs]}) == 54,
            "RAW second tranche overlaps the first selection or changes payload multiplicity",
        )
    require(
        len(prior_row["files"]) == previous_selected
        and prior_row["state"] == row["state"] == "pending"
        and same(prior_row["inventory"]["expected_files"], None)
        and prior_row["inventory"]["complete"] is False
        and same(row["files"], [*prior_row["files"], *refs])
        and same(row["inventory"], expected_inventory)
        and same(
            review["scope"],
            {
                "additional_originals": count,
                "distinct_additional_payloads": distinct,
                "additional_bytes": total,
                "previous_selected_objects": previous_selected,
                "current_selected_objects": previous_selected + count,
                "current_deposit_declared": 70,
                "previous_selected_deposit": previous_deposit,
                "current_selected_deposit": previous_deposit + count,
                "remaining_source_linked_deposit": 70 - previous_deposit - count,
            },
        ),
        "RAW transition changes the historical subset, article hold or unknown denominator",
    )
    return {
        "source_id": source_id,
        "data_originals": count,
        "provider_manifest_companions": 0,
        "selected": count,
        "selected_bytes": total,
        "historical_selected": previous_selected,
        "historical_state": "pending",
        "historical_expected_files": None,
        "inventory_complete": False,
        "predecessor": predecessor,
    }, list(dict.fromkeys(paths))


def mtbls5430_transition(
    root: Path, coverage: list[Record], review: Record
) -> tuple[Record, list[str]]:
    """Retain the historical PXD-dependent grouped-source qualification contract."""
    return _mtbls5430_transition(root, coverage, review, raw_only=False)


def mtbls5430_raw_only_transition(
    root: Path, coverage: list[Record], review: Record
) -> tuple[Record, list[str]]:
    """Receive the exact grouped originals after both RAW-only source transitions."""
    return _mtbls5430_transition(root, coverage, review, raw_only=True)


def _mtbls5430_transition(
    root: Path, coverage: list[Record], review: Record, *, raw_only: bool
) -> tuple[Record, list[str]]:
    """Share unchanged source and whole-file group checks between exact predecessor paths."""
    import pipeline
    import publisher as pub

    source_id = "MTBLS5430"
    directory = "research/qualification/mtbls5430-raw-preservation-2026-12-27/"
    prior_path = (
        "research/qualification/envenomation-archive-2026-12-18/"
        "coverage-pxd016503-mtbls9306-all-raw-2026-12-27.json"
    )
    if raw_only:
        prior_path = (
            "research/qualification/envenomation-archive-2026-12-18/"
            "coverage-mtbls9306-raw-all-2026-12-27.json"
        )
    predecessor_path = (
        MTBLS9306_REMAINING_RAW_ONLY_REVIEW_PATH if raw_only else MTBLS9306_REMAINING_REVIEW_PATH
    )
    record_type = (
        "mtbls5430_grouped_raw_only_preservation_transition"
        if raw_only
        else "mtbls5430_grouped_preservation_transition"
    )
    map_path = directory + ("publication-map.json" if raw_only else "release-map.json")
    map_sha = MTBLS5430_ACTIVE_MAP_SHA256 if raw_only else MTBLS5430_RELEASE_MAP_SHA256
    manifest_status = (
        "source_qualified_awaiting_publication" if raw_only else "received_public_preservation"
    )
    paths: list[str] = []

    def require(condition: bool, message: str) -> None:
        if not condition:
            raise ValueError(message)

    def same(left: object, right: object) -> bool:
        return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
            right, sort_keys=True, allow_nan=False
        )

    def receive(binding: Record, expected_path: str) -> Record:
        size = binding.get("size_bytes")
        require(
            binding.get("path") == expected_path
            and type(size) is int
            and 0 < size <= 32 * 1024 * 1024,
            "RAW preservation evidence path or bound differs",
        )
        file = pub.local_path(root, expected_path)
        require(file.is_file() and file.stat().st_size == size, "RAW evidence size differs")
        raw = file.read_bytes()
        require(
            pipeline.digest(raw) == pipeline.hex_value(binding.get("sha256")),
            "RAW preservation evidence digest differs",
        )
        paths.append(expected_path)
        return pipeline.load_json(raw)

    require(
        review.get("record_type") == record_type
        and type(review.get("schema_version")) is int
        and review["schema_version"] == 1
        and review.get("source_id") == source_id
        and review.get("status") == "approved_exact_public_preservation"
        and all(
            review.get(field) is False
            for field in ("publication", "scientific_admission", "whole_archive_complete")
        ),
        "Grouped RAW preservation transition is not received",
    )
    previous = receive(review["prior_coverage"], prior_path)
    previous_rows, previous_paths = read_coverage(
        root,
        pub.local_path(root, CATALOGUE_PATH).read_bytes(),
        pub.local_path(root, prior_path).read_bytes(),
    )
    paths.extend(previous_paths)
    old, current = unique(previous_rows, "source_id"), unique(coverage, "source_id")
    require(
        len(current) == 18
        and current.keys() == old.keys()
        and all(same(row, current[key]) for key, row in old.items() if key != source_id)
        and old["MTBLS9306"]["evidence"] == predecessor_path
        and same(
            review["source_catalogue"],
            {"path": CATALOGUE_PATH, "sha256": previous["catalogue_sha256"]},
        ),
        "Grouped RAW transition changes another source or its predecessor",
    )
    prior_review = pipeline.load_json(pub.local_path(root, predecessor_path).read_bytes())
    if raw_only:
        predecessor, _ = mtbls9306_remaining_raw_only_transition(root, previous_rows, prior_review)
    else:
        predecessor, _ = mtbls9306_remaining_transition(root, previous_rows, prior_review)
    require(
        review["file_review"]["sha256"]
        == "b9785ea9eae89e9355e6f0ca29d2649a1a33c5f029829471b979dec57b02de51"
        and review["release_map"]["sha256"] == map_sha,
        "Grouped RAW approved source decision or release map differs",
    )
    approval = receive(review["file_review"], directory + "file-release-review.json")
    release_map = receive(review["release_map"], map_path)
    if raw_only:
        require(
            review.get("unqualified_pxd_state_unchanged") is True
            and release_map.get("record_type") == "fixed_original_batch_publication_map"
            and release_map.get("status") == "source_qualified_awaiting_publication"
            and release_map["original_source_proposal"]["sha256"] == MTBLS5430_RELEASE_MAP_SHA256,
            "RAW-only grouped publication lacks its exact original source proposal",
        )
        original_map = receive(
            release_map["original_source_proposal"], directory + "release-map.json"
        )
        require(
            same(
                [
                    {key: value for key, value in group.items() if key != "manifest"}
                    for group in pipeline.records(release_map["groups"])
                ],
                [
                    {key: value for key, value in group.items() if key != "manifest"}
                    for group in pipeline.records(original_map["groups"])
                ],
            ),
            "RAW-only publication changes an original group, order, notice or byte bound",
        )
    require(
        approval["source_id"] == source_id
        and approval["decision"]
        == "approved_for_unchanged_public_preservation_pending_hosted_receiving"
        and approval["rights"]["declared_terms"] == "EMBL-EBI Terms of Use"
        and approval["rights"]["cc0"] is False
        and approval["rights"]["article_licence_inherited"] is False
        and approval["disclosure"]["classification"] == "public_nonhuman_mouse_study_originals"
        and approval["disclosure"]["contents_reviewed"] is False
        and approval["status"]["source_review_complete"] is True
        and approval["status"]["independent_review_complete"] is True
        and approval["status"]["publication"] is False
        and approval["status"]["scientific_admission"] is False
        and release_map["source_id"] == source_id
        and release_map["provider_revision"] == 2
        and release_map["source_review"]["sha256"] == review["file_review"]["sha256"]
        and all(
            release_map.get(field) is False
            for field in (
                "publication",
                "publication_verified",
                "scientific_admission",
                "complete_dataset_backup",
            )
        ),
        "Grouped RAW source review, terms or admission scope differs",
    )
    require(
        review["source_adoption"]["reviewer"] == "/root"
        and review["source_adoption"]["decision"] == "approved_exact_final_adoption"
        and review["source_adoption"]["source_commit"] == "b8d3ff797dee0cfa60e89a94b91181e30390ec9c"
        and review["source_adoption"]["hosted_execution_claimed"] is False,
        "Grouped RAW source adoption lacks its completed independent review",
    )
    metadata: dict[str, Record] = {}
    for binding in pipeline.records(approval["source_evidence"]):
        metadata[binding["path"]] = receive(binding, binding["path"])
    inventory_rows = pipeline.records(
        metadata["research/releases/2026-12-26-bronze-inventory/study-files.json"]["files"]
    )
    evidence_directory = "research/qualification/bronze-backup-reconciliation-2026-12-19/"
    inventory = unique(inventory_rows, "url")
    measured = metadata[evidence_directory + "source-file-measurements-2026-12-26.json"]
    measurements = unique(pipeline.records(measured["files"]), "locator_sha256")
    declared_provider = metadata[evidence_directory + "metabolights-current-2026-12-26.json"]
    provider = unique(pipeline.records(declared_provider["studies"]), "study")[source_id]
    projection = receive(
        release_map["provider_announcement_projection"],
        directory + "provider-announcement-projection.json",
    )
    reviewed = pipeline.records(approval["files"])
    declared = unique(pipeline.records(projection["raw_declarations"]), "name")
    require(
        len(reviewed) == len(declared) == 164
        and len({row["source_url"] for row in reviewed}) == 164
        and len({row["observed_sha256"] for row in reviewed}) == 164
        and sum(row["size_bytes"] for row in reviewed) == 51_490_431_664
        and max(row["size_bytes"] for row in reviewed) == 426_134_320
        and projection["repository_revision"] == 2
        and projection["license_name"] == "EMBL-EBI Terms of Use"
        and projection["license"] == "https://www.ebi.ac.uk/about/terms-of-use/"
        and same(
            projection["source_classification"],
            {
                "organism": "Mus musculus",
                "taxonomy_id": 10090,
                "material": "blood plasma",
                "public_nonhuman_source": True,
            },
        )
        and {row["provider_path"] for row in reviewed} == declared.keys()
        and all(
            declared[row["provider_path"]]["url_list"]
            == [row["source_url"].replace("https://", "ftp://", 1)]
            for row in reviewed
        ),
        "Grouped RAW count, native declarations, byte total or source scope differs",
    )
    groups = pipeline.records(release_map["groups"])
    expected_groups = [
        (3, 9, 3_777_826_299),
        (4, 9, 3_765_390_785),
        (5, 9, 3_741_453_330),
        (6, 9, 3_631_585_273),
        (7, 14, 3_824_066_288),
        (8, 16, 3_785_026_396),
        (9, 14, 3_686_674_094),
        (10, 19, 3_928_180_241),
        (11, 18, 3_974_342_600),
        (12, 12, 3_797_825_876),
        (13, 10, 3_831_809_284),
        (14, 10, 3_879_179_946),
        (15, 10, 3_906_429_814),
        (16, 5, 1_960_641_438),
    ]
    require(
        same(
            [
                (
                    group["original_inventory_batch"],
                    group["original_paths"],
                    group["original_bytes"],
                )
                for group in groups
            ],
            expected_groups,
        ),
        "Grouped RAW release boundaries differ from the original inventory groups",
    )
    refs: list[Record] = []
    attempts: dict[tuple[int, int], int] = {}
    for group in groups:
        batch = group["original_inventory_batch"]
        release_id = f"2026-12-27-mtbls5430-raw-batch-{batch:02d}"
        require(group["release_id"] == release_id, "Grouped RAW release identity differs")
        manifest_path = f"research/releases/{release_id}/manifest.json"
        manifest = receive(group["manifest"], manifest_path)
        pub.validate_manifest(manifest)
        selected = [row for row in reviewed if row["original_inventory_batch"] == batch]
        original_order = [
            row["url"]
            for row in inventory_rows
            if row["source_id"] == source_id and row["role"] == "raw_data" and row["batch"] == batch
        ]
        originals = [
            obj for obj in pipeline.records(manifest["objects"]) if obj["kind"] in SOURCE_KINDS
        ]
        require(
            manifest["release_id"] == release_id
            and manifest["preparation_status"] == manifest_status
            and group["manifest"]["sha256"] == HOSTED_MANIFESTS[release_id]
            and same(
                manifest["source_review"],
                {
                    "path": directory + "file-release-review.json",
                    "git_blob": "014da1977b27cc58320ffbc73193976bc66bc6c0",
                    "sha256": review["file_review"]["sha256"],
                },
            )
            and same(
                manifest["selection"],
                {
                    "original_inventory_batch": batch,
                    "original_paths": group["original_paths"],
                    "unique_payload_sha256": len({obj["sha256"] for obj in originals}),
                    "original_bytes": group["original_bytes"],
                    "maximum_original_bytes": max(obj["size_bytes"] for obj in originals),
                    "release_byte_ceiling": BATCH_LIMIT,
                    "whole_files_only": True,
                    "original_inventory_order_preserved": True,
                },
            )
            and len(manifest["objects"]) == len(selected) + 1
            and len(selected) == group["original_paths"]
            and [row["source_url"] for row in selected] == original_order
            and [obj["source_url"] for obj in originals] == original_order
            and sum(obj["size_bytes"] for obj in originals) == group["original_bytes"]
            and group["original_bytes"] <= BATCH_LIMIT
            and all(
                manifest.get(field) is False
                for field in (
                    "publication",
                    "publication_verified",
                    "scientific_admission",
                    "complete_dataset_backup",
                )
            ),
            "Grouped RAW manifest, size bound or unchanged original order differs",
        )
        projection_bytes = (
            json.dumps(
                [
                    [row["locator_sha256"], row["size_bytes"], row["observed_sha256"]]
                    for row in selected
                ],
                separators=(",", ":"),
            )
            + "\n"
        ).encode()
        require(
            pipeline.digest(projection_bytes) == group["ordered_members_sha256"],
            "Grouped RAW ordered member projection differs",
        )
        selected_refs, _ = _measured_raw_originals(
            source_id,
            release_id,
            selected,
            manifest,
            inventory,
            measurements,
            provider,
            original_batch=batch,
        )
        refs.extend(selected_refs)
        for row in selected:
            receipt = row["actual_receipt"]
            key = (receipt["run_id"], receipt["run_attempt"])
            attempts[key] = attempts.get(key, 0) + 1
        (notice,) = [obj for obj in manifest["objects"] if obj["kind"] == "metadata"]
        notice_path = f"research/releases/{release_id}/NOTICE.md"
        require(
            group["notice"]["path"] == notice_path
            and notice["source_path"] == notice_path
            and notice["path_in_repo"] == f"releases/{release_id}/NOTICE.md"
            and same(
                [notice["size_bytes"], notice["sha256"]],
                [group["notice"]["size_bytes"], group["notice"]["sha256"]],
            )
            and group["declared_object_bytes"] == group["original_bytes"] + notice["size_bytes"]
            and group["metadata_headroom_bytes"] == BATCH_LIMIT - group["declared_object_bytes"],
            "Grouped RAW source notice or release headroom differs",
        )
        pub.verify_file(pub.local_path(root, notice_path), notice)
        paths.append(notice_path)
    require(
        len(refs) == len({obj["path_in_repo"] for obj in refs}) == 164
        and attempts
        == {
            (51887104092, 1): 59,
            (51908937384, 1): 41,
            (51930415568, 1): 10,
            (51932579042, 1): 53,
            (51932579042, 2): 1,
        },
        "Grouped RAW exact original or individual-attempt accounting differs",
    )
    prior_row, row = old[source_id], current[source_id]
    expected_inventory = {
        **prior_row["inventory"],
        "known_registered_files": 178,
        "unresolved": (
            "Current revision 2 accounts for 178 study files: 177 are selected across "
            "the dated study tranche and the fourteen reviewed RAW groups; the contact "
            "TXT remains source-linked. Whole-source completeness remains unproven. "
            "The previously selected article ZIP is counted separately."
        ),
    }
    require(
        len(prior_row["files"]) == 14
        and prior_row["state"] == row["state"] == "pending"
        and same(prior_row["inventory"]["expected_files"], None)
        and prior_row["inventory"]["complete"] is False
        and same(row["files"], [*prior_row["files"], *refs])
        and same(row["inventory"], expected_inventory)
        and same(
            review["scope"],
            {
                "additional_originals": 164,
                "distinct_additional_payloads": 164,
                "additional_bytes": 51_490_431_664,
                "release_groups": 14,
                "original_inventory_batches": list(range(3, 17)),
                "previous_selected_objects": 14,
                "current_selected_objects": 178,
                "current_deposit_declared": 178,
                "previous_selected_deposit": 13,
                "current_selected_deposit": 177,
                "remaining_source_linked_deposit": 1,
            },
        ),
        "Grouped RAW transition changes the prior article, study selection or contact hold",
    )
    return {
        "source_id": source_id,
        "data_originals": 164,
        "provider_manifest_companions": 0,
        "selected": 164,
        "selected_bytes": 51_490_431_664,
        "historical_selected": 14,
        "historical_state": "pending",
        "historical_expected_files": None,
        "inventory_complete": False,
        "predecessor": predecessor,
    }, list(dict.fromkeys(paths))


def read_coverage(root: Path, catalogue_bytes: bytes, raw: bytes) -> tuple[list[Record], list[str]]:
    """Bind every source disposition to the exact catalogue and reviewed inventory evidence."""
    import pipeline
    import publisher as pub

    catalogue = pipeline.load_json(catalogue_bytes)
    sources = unique(catalogue["records"], "source_id")
    coverage = pipeline.load_json(raw)
    catalogue_sha = pipeline.digest(catalogue_bytes)
    if (
        type(coverage.get("schema_version")) is not int
        or coverage["schema_version"] != 2
        or coverage.get("catalogue_sha256") != catalogue_sha
        or coverage.get("inventory_scope") != "whole_source_raw_processed_and_supplements"
        or coverage.get("scientific_admission") is not False
    ):
        raise ValueError("qualification does not bind the exact whole-source catalogue")
    records = unique(coverage["records"], "source_id")
    if records.keys() != sources.keys():
        raise ValueError("every catalogue source requires one explicit disposition")
    references = unique(coverage["evidence_files"], "path")
    evidence: dict[str, Record] = {}
    for path, record in references.items():
        if not path.startswith("research/qualification/") or not path.endswith(".json"):
            raise ValueError("coverage evidence is outside the qualification record")
        data = pub.local_path(root, path).read_bytes()
        if pipeline.digest(data) != record.get("sha256"):
            raise ValueError("coverage evidence digest differs")
        value = pipeline.load_json(data)
        if value.get("source_catalogue", {}).get("sha256") != catalogue_sha:
            raise ValueError("inventory evidence belongs to a different catalogue")
        evidence[path] = value
    for source_id, row in records.items():
        path = row.get("evidence")
        if (
            not isinstance(path, str)
            or path not in evidence
            or row.get("evidence_sha256") != references[path]["sha256"]
        ):
            raise ValueError("source disposition lacks its exact inventory review")
        review = evidence[path]
        reviewed = unique(review["source_coverage"], "source_id")
        if source_id not in reviewed:
            raise ValueError("source disposition is absent from its inventory review")
        original = reviewed[source_id]
        if (row["state"] == "source_unavailable" or "state" in original) and original.get(
            "state"
        ) != row["state"]:
            raise ValueError("source disposition lacks an explicit matching review")
        inventory = row.get("inventory", {})
        complete = inventory.get("complete")
        expected = inventory.get("expected_files")
        registered = {obj["path_in_repo"] for obj in sources[source_id]["archive_objects"]}
        selected = {obj["path_in_repo"] for obj in row["files"]}
        if ("selected_files" in original or selected - registered) and (
            original.get("selected_files") != row["files"]
        ):
            raise ValueError("file selection differs from the source review")
        known = len(registered | selected)
        if (
            type(complete) is not bool
            or complete is not original.get("full_source_inventory_complete")
            or type(inventory.get("known_registered_files")) is not int
            or inventory["known_registered_files"] != known
            or original.get("known_registered_originals", known) != known
            or inventory.get("unresolved") != original.get("unresolved")
            or inventory.get("rights_scope") != original.get("rights_scope")
            or (not complete and expected is not None)
            or (
                complete
                and (
                    type(expected) is not int
                    or expected <= 0
                    or expected != len(row["files"])
                    or expected != original.get("source_file_count")
                )
            )
            or (row["state"] == "complete" and not complete)
        ):
            raise ValueError("source inventory denominator or disposition is unsupported")
        supplements = [
            value
            for value in review.get("published_supplement_inventories", [])
            if value["source_id"] == source_id
        ]
        pending = [
            value
            for value in review.get("reviewed_pending_supplements", [])
            if value["source_id"] == source_id
        ]
        if (
            len(supplements) > 1
            or inventory.get("published_supplement_inventory")
            != (supplements[0] if supplements else None)
            or inventory.get("pending_supplement_qualification") != pending
        ):
            raise ValueError("supplement subset evidence differs")
    paths = list(references)
    grouped_target = records.get("MTBLS5430")
    raw_target = records.get("MTBLS9306")
    target = records.get("PXD016503")
    if grouped_target is not None and grouped_target["evidence"] == MTBLS5430_RAW_ONLY_REVIEW_PATH:
        _, bound = mtbls5430_raw_only_transition(
            root, list(records.values()), evidence[grouped_target["evidence"]]
        )
        paths.extend(bound)
    elif (
        raw_target is not None
        and raw_target["evidence"] == MTBLS9306_REMAINING_RAW_ONLY_REVIEW_PATH
    ):
        _, bound = mtbls9306_remaining_raw_only_transition(
            root, list(records.values()), evidence[raw_target["evidence"]]
        )
        paths.extend(bound)
    elif raw_target is not None and raw_target["evidence"] == MTBLS9306_RAW_ONLY_REVIEW_PATH:
        _, bound = mtbls9306_raw_only_transition(
            root, list(records.values()), evidence[raw_target["evidence"]]
        )
        paths.extend(bound)
    elif grouped_target is not None and grouped_target["evidence"] == MTBLS5430_REVIEW_PATH:
        _, bound = mtbls5430_transition(
            root, list(records.values()), evidence[grouped_target["evidence"]]
        )
        paths.extend(bound)
    elif raw_target is not None and raw_target["evidence"] == MTBLS9306_REMAINING_REVIEW_PATH:
        _, bound = mtbls9306_remaining_transition(
            root, list(records.values()), evidence[raw_target["evidence"]]
        )
        paths.extend(bound)
    elif raw_target is not None and raw_target["evidence"] == MTBLS9306_REVIEW_PATH:
        _, bound = mtbls9306_transition(
            root, list(records.values()), evidence[raw_target["evidence"]]
        )
        paths.extend(bound)
    elif target is not None and target["files"]:
        _, bound = pxd016503_transition(root, list(records.values()), evidence[target["evidence"]])
        paths.extend(bound)
    return list(records.values()), list(dict.fromkeys(paths))


def plan_archive(catalogue: Record, coverage: list[Record], releases: dict[str, Record]) -> Record:
    """Select registered releases only; absent qualification is explicitly pending."""
    sources = unique(catalogue["records"], "source_id")
    reviewed = unique(coverage, "source_id")
    if not sources or reviewed.keys() - sources.keys():
        raise ValueError("qualification does not match the source catalogue")
    planned: list[Record] = []
    selected: dict[str, dict[str, Record]] = {}
    destinations: dict[str, Record] = {}
    for source_id, source in sources.items():
        known = unique([file_reference(o) for o in source["archive_objects"]], "path_in_repo")
        review = reviewed.get(source_id, {"state": "pending", "files": []})
        state = review["state"]
        if state not in {"pending", "complete", "source_unavailable", "rights_hold"}:
            raise ValueError("unknown file-inventory qualification state")
        evidence = review.get("evidence")
        if state != "pending" and (not isinstance(evidence, str) or not evidence.strip()):
            raise ValueError("reviewed qualification lacks evidence")
        files = unique([file_reference(o) for o in review["files"]], "path_in_repo")
        if state == "complete" and (not files or any(files.get(p) != o for p, o in known.items())):
            raise ValueError("complete review omits known originals")
        for path, obj in known.items():
            if path in files and files[path] != obj:
                raise ValueError("review changes a known original")
            files[path] = obj
        if files and state in {"rights_hold", "source_unavailable"}:
            raise ValueError("held original cannot enter the archive selection")
        for path, obj in files.items():
            rid = obj["release_id"]
            if rid not in releases:
                raise ValueError("original is not in a registered release")
            release = releases[rid]
            if release["consumers"] or release.get("mode", "publish") != "publish":
                raise ValueError("archive release must be preservation-only")
            originals = [o for o in release["objects"] if o["kind"] in SOURCE_KINDS]
            if sum(o["size_bytes"] for o in originals) > BATCH_LIMIT:
                raise ValueError("registered archive release exceeds batch budget")
            matches = [o for o in originals if o["path_in_repo"] == path]
            if len(matches) != 1 or any(matches[0][k] != obj[k] for k in ("size_bytes", "sha256")):
                raise ValueError("original differs from registered manifest")
            prior = destinations.setdefault(path, obj)
            if prior != obj:
                raise ValueError("conflicting original-file references")
            selected.setdefault(rid, {})[path] = obj
        item = {"source_id": source_id, "state": state, "files": list(files.values())}
        if "inventory" in review:
            item["inventory"] = review["inventory"]
        planned.append(item)
    for rid, files in selected.items():
        originals = {
            o["path_in_repo"] for o in releases[rid]["objects"] if o["kind"] in SOURCE_KINDS
        }
        if originals != files.keys():
            raise ValueError("archive release includes unaccounted original files")
    return {"release_ids": sorted(selected), "sources": planned, "scientific_admission": False}


def hosted_selection(selected: Record, manifests: dict[str, str]) -> list[str]:
    """Refuse an empty, expanded, stale or partial selection before requesting a write."""
    ids = sorted(HOSTED_MANIFESTS)
    if (
        not ids
        or selected["release_ids"] != ids
        or len(selected["sources"]) != 18
        or any(manifests.get(rid) != HOSTED_MANIFESTS[rid] for rid in ids)
    ):
        raise ValueError("archive selection differs from the approved hosted batch")
    return ids


def reconcile(plan: Record, receipts: list[Record], revision: str) -> Record:
    """Require the existing publisher's exact immutable object readback for each file."""
    if revision == "0" * 40 or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("archive verification requires an immutable Hub revision")
    by_release = unique(receipts, "release_id")
    if by_release.keys() - set(plan["release_ids"]):
        raise ValueError("receipt includes an unselected release")
    results: list[Record] = []
    for source in plan["sources"]:
        verified = 0
        for obj in source["files"]:
            receipt = by_release.get(obj["release_id"], {})
            if (
                receipt.get("status") != "remote_verified"
                or receipt.get("hub_revision") != revision
            ):
                continue
            remote = unique(receipt.get("remote_objects", []), "path_in_repo").get(
                obj["path_in_repo"], {}
            )
            if (
                remote.get("status") == "verified"
                and type(remote.get("size_bytes")) is int
                and remote["size_bytes"] == obj["size_bytes"]
                and remote.get("observed_hash") == obj["sha256"]
            ):
                verified += 1
        count = len(source["files"])
        state = source["state"]
        if verified != count:
            # An intended file failed even if the whole-source denominator is still open.
            status = "transfer_failed"
        elif state == "complete":
            status = "fully_archived" if count else "transfer_failed"
        elif state == "pending":
            status = "partially_archived" if verified else "inventory_pending"
        else:
            status = state
        item = {
            "source_id": source["source_id"],
            "status": status,
            "inventory_state": state,
            "qualified_files": count,
            "verified_files": verified,
        }
        if "inventory" in source:
            item["inventory"] = source["inventory"]
        results.append(item)
    return {
        "complete": bool(results) and all(r["status"] == "fully_archived" for r in results),
        "sources": results,
        "hub_revision": revision,
        "scientific_admission": False,
    }


def select_archive_receipts(
    selected: list[str], registered: set[str], receipts: list[Record]
) -> list[Record]:
    """Accept an exact full-plan inventory or the targeted archive receipts."""
    by_release = unique(receipts, "release_id")
    chosen = set(selected)
    if not chosen <= registered:
        raise ValueError("archive selection is not registered")
    observed = set(by_release)
    if observed != registered and not observed <= chosen:
        raise ValueError("inventory is neither full-plan nor archive-scoped")
    return [by_release[rid] for rid in sorted(chosen & observed)]


def main(argv: list[str] | None = None) -> int:
    import pipeline

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--inventory", type=Path)
    mode.add_argument("--hosted-releases", action="store_true")
    parser.add_argument("--source-revision", required=True)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    plan = pipeline.read_plan(root, "research/experiments/pipeline.json")
    pipeline.assert_checkout(plan, args.source_revision)
    catalogue_bytes = (root / CATALOGUE_PATH).read_bytes()
    catalogue = pipeline.load_json(catalogue_bytes)
    if len(catalogue["records"]) != 18:
        raise ValueError("the intake must contain exactly 18 sources")
    coverage, evidence_paths = read_coverage(
        root, catalogue_bytes, (root / COVERAGE_PATH).read_bytes()
    )
    paths = [
        CATALOGUE_PATH,
        COVERAGE_PATH,
        "tools/hf-release/envenomation_archive.py",
        *evidence_paths,
    ]
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *paths],
        check=True,
        capture_output=True,
    )
    if subprocess.check_output(["git", "-C", str(root), "status", "--porcelain", "--", *paths]):
        raise ValueError("archive qualification source inputs are not clean")
    if Path(__file__).resolve() != root / "tools/hf-release/envenomation_archive.py":
        raise ValueError("archive gate must execute from the source checkout")
    selected = plan_archive(
        catalogue,
        coverage,
        {
            r.id: {"objects": r.manifest["objects"], "consumers": r.consumers, "mode": r.mode}
            for r in plan.releases
        },
    )
    if args.hosted_releases:
        ids = hosted_selection(selected, {r.id: pipeline.digest(r.content) for r in plan.releases})
        print(json.dumps(ids, separators=(",", ":")))
        return 0
    if args.inventory is None:
        print(json.dumps(selected, indent=2))
        return 0
    inventory = pipeline.load_json(args.inventory.read_bytes())
    if (
        inventory.get("record_type") != "pipeline_inventory"
        or inventory.get("plan_sha256") != plan.sha256
        or inventory.get("source_revision") != args.source_revision
    ):
        raise ValueError("inventory does not bind the current registered plan")
    rows = select_archive_receipts(
        selected["release_ids"], {r.id for r in plan.releases}, inventory["releases"]
    )
    expected_manifests = {r.id: pipeline.digest(r.content) for r in plan.releases}
    if any(row.get("manifest_sha256") != expected_manifests[row["release_id"]] for row in rows):
        raise ValueError("archive receipt manifest differs from registered release")
    result = reconcile(selected, rows, inventory["hub_revision"])
    result["complete"] = result["complete"] and inventory.get("status") == "complete"
    print(json.dumps(result, indent=2))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
