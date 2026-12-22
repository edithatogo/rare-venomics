"""Read-only, cohort-scoped observations within unchanged registered releases.

Whole-release inspection keeps its original all-or-nothing meaning. This
adapter independently verifies shared release controls and exact accession
objects at one immutable Hub revision, without acquiring source payloads or
granting scientific admission. Callers must freeze the resulting inventory.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/hf-release"))
import pipeline as transport
import publisher as pub
from huggingface_hub import HfApi
from huggingface_hub.hf_api import RepoFile, RepoFolder

Record = dict[str, Any]
PLAN = "research/experiments/pipeline.json"
SUCCESS_FIELDS = {"status", "remote_objects", "shared_remote_objects", "provenance"}
FAILURE_FIELDS = {"status", "reason", "failure_type"}


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise pub.ReleaseError(reason)


def same(left: object, right: object) -> bool:
    """Compare JSON values without treating true as an integer pin."""
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False
    )


def pins(payloads: list[pub.Payload]) -> list[Record]:
    return [
        {"path_in_repo": item.path_in_repo, "size_bytes": item.size_bytes, "sha256": item.sha256}
        for item in payloads
    ]


@dataclass(frozen=True)
class Selection:
    plan: transport.Plan
    release: transport.Release
    accession: str
    expected: list[pub.Payload]
    shared: list[pub.Payload]
    selected: list[pub.Payload]


def selections(
    root: Path,
    hub_revision: str,
    cohort_releases: dict[str, str],
    source_revision: str,
) -> dict[str, Selection]:
    transport.hex_value(hub_revision, 40)
    transport.hex_value(source_revision, 40)
    require(bool(cohort_releases), "no cohort inputs selected")
    plan = transport.read_plan(root, PLAN)
    transport.assert_checkout(plan, source_revision)
    return plan_selections(plan, hub_revision, cohort_releases)


def plan_selections(
    plan: transport.Plan, hub_revision: str, cohort_releases: dict[str, str]
) -> dict[str, Selection]:
    """Select registered metadata only; the caller establishes its source authority."""
    transport.hex_value(hub_revision, 40)
    require(bool(cohort_releases), "no cohort inputs selected")
    releases = {release.id: release for release in plan.releases}
    expected_by_release: dict[str, list[pub.Payload]] = {}
    result: dict[str, Selection] = {}
    for accession, release_id in sorted(cohort_releases.items()):
        require(bool(re.fullmatch(r"GSE[0-9]+", accession)), "invalid cohort accession")
        require(release_id in releases, "cohort release is not registered")
        release = releases[release_id]
        require(not release.legacy, "cohort inspection requires registered release provenance")
        require(
            release.revision is None or release.revision == hub_revision,
            "cohort revision differs from immutable reuse revision",
        )
        if release_id not in expected_by_release:
            expected_by_release[release_id] = transport.expectations(
                plan, release, plan.root / "unused-source-cache"
            )
        expected = expected_by_release[release_id]
        scoped = {obj["path_in_repo"]: obj.get("accession") for obj in release.manifest["objects"]}
        selected = [item for item in expected if scoped.get(item.path_in_repo) == accession]
        shared = [item for item in expected if not scoped.get(item.path_in_repo)]
        require(bool(selected), "cohort has no objects in its registered release")
        result[accession] = Selection(plan, release, accession, expected, shared, selected)
    return result


def base_record(selection: Selection, hub_revision: str, source_revision: str) -> Record:
    return {
        "schema_version": 1,
        "record_type": "verified_pipeline_cohort_input",
        "dataset_repo_id": pub.HUB_REPOSITORY,
        "accession": selection.accession,
        "release_id": selection.release.id,
        "source_revision": source_revision,
        "plan_sha256": selection.plan.sha256,
        "source_manifest": {
            "path": selection.release.path,
            "sha256": transport.digest(selection.release.content),
        },
        "hub_revision": hub_revision,
        "objects": pins(selection.selected),
        "shared_objects": pins(selection.shared),
        "scientific_admission": False,
        "publication_enabled": False,
    }


def failure(record: Record, reason: str, exc: Exception) -> Record:
    result = {**record, "status": "held", "reason": reason, "failure_type": type(exc).__name__}
    transport.record_http_status(result, exc)
    return result


def inspect_payloads(api: HfApi, revision: str, expected: list[pub.Payload]) -> list[Record]:
    """Use the publisher's LFS verification without downloading cohort bytes."""
    infos = api.get_paths_info(
        pub.HUB_REPOSITORY,
        [item.path_in_repo for item in expected],
        repo_type="dataset",
        revision=revision,
    )
    require(
        len(infos) == len(expected)
        and all(isinstance(info, RepoFile) and info.lfs is not None for info in infos),
        "cohort source lacks complete verifiable LFS metadata",
    )

    class ImmutableMetadata:
        def get_paths_info(self, **_kwargs: object) -> list[RepoFile | RepoFolder]:
            return infos

    # Replay the captured immutable metadata through the existing validator.
    # A second provider response cannot switch to its ordinary-blob download
    # fallback after the LFS-only guard above.
    return pub.verify_remote(
        cast(HfApi, ImmutableMetadata()), pub.HUB_REPOSITORY, revision, expected
    )


def inspect_cohorts(
    root: Path,
    hub_revision: str,
    cohort_releases: dict[str, str],
    *,
    source_revision: str,
    api: HfApi | None = None,
) -> list[Record]:
    """Verify controls once per release, then each cohort without publication.

    Shared nonaccession objects include NOTICE and any registered input/review
    records. Full provenance still names every release object; an unselected
    accession's payload is never silently removed from that binding.
    """
    selected = selections(root, hub_revision, cohort_releases, source_revision)
    client = HfApi(token=False) if api is None else api
    groups: dict[str, list[Selection]] = {}
    for selection in selected.values():
        groups.setdefault(selection.release.id, []).append(selection)
    result: list[Record] = []
    for group in groups.values():
        first = group[0]
        try:
            # This original validator checks the entire registered provenance,
            # not a manufactured smaller release. It performs bounded readback.
            provenance = transport.existing_provenance(
                client, first.release, hub_revision, first.expected
            )
            require(isinstance(provenance.content, bytes), "provenance is not retained bytes")
            content = cast(bytes, provenance.content).decode("utf-8")
            shared = pub.verify_remote(
                client, pub.HUB_REPOSITORY, hub_revision, [*first.shared, provenance]
            )
            provenance_record = {**pins([provenance])[0], "content": content}
        except Exception as exc:
            result.extend(
                failure(
                    base_record(item, hub_revision, source_revision),
                    "shared_input_control_failed",
                    exc,
                )
                for item in group
            )
            continue
        for item in group:
            record = base_record(item, hub_revision, source_revision)
            try:
                observed = inspect_payloads(client, hub_revision, item.selected)
            except Exception as exc:
                result.append(failure(record, "cohort_payload_verification_failed", exc))
            else:
                result.append(
                    {
                        **record,
                        "status": "cohort_verified",
                        "remote_objects": observed,
                        "shared_remote_objects": [dict(row) for row in shared],
                        "provenance": dict(provenance_record),
                    }
                )
    # Recheck source bindings after all observations, including failed cohorts.
    verify_receipts(root, hub_revision, cohort_releases, result, source_revision=source_revision)
    return result


def verify_observations(value: object, expected: list[pub.Payload]) -> None:
    rows = transport.records(value)
    require(len(rows) == len(expected), "cohort observations are incomplete or duplicated")
    for row, item in zip(rows, expected, strict=True):
        method = row.get("verification_method")
        require(
            method == "lfs_sha256"
            or (method == "download_sha256" and item.size_bytes <= pub.SMALL_FILE),
            "unsupported cohort observation method",
        )
        wanted = {
            "path_in_repo": item.path_in_repo,
            "size_bytes": item.size_bytes,
            "local_sha256": item.sha256,
            "verification_method": method,
            "observed_hash": item.sha256,
            "status": "verified",
        }
        require(same(row, wanted), "cohort observation differs from expected object")


def verified_provenance(value: object, selection: Selection) -> pub.Payload:
    require(isinstance(value, dict), "cohort provenance is missing")
    record = cast(Record, value)
    content = record.get("content")
    require(isinstance(content, str), "cohort provenance bytes are missing")
    data = cast(str, content).encode("utf-8")
    require(len(data) <= transport.MAX_RECORD, "cohort provenance exceeds its readback bound")
    payload = pub.bytes_payload(pub.generated_paths(selection.release.manifest)[1], data)
    require(
        same(record, {**pins([payload])[0], "content": content}),
        "cohort provenance bytes differ from their pin",
    )
    original = transport.load_json(data)
    # Same full catalogue/source identity as existing_provenance, checked again
    # against the local plan when an already frozen inventory is consumed.
    require(
        type(original.get("schema_version")) is int
        and original["schema_version"] == 1
        and original.get("release_id") == selection.release.id
        and original.get("source_repository") == pub.REPOSITORY
        and original.get("manifest_sha256") == transport.digest(selection.release.content)
        and same(original.get("objects"), pins(selection.expected)),
        "cohort provenance differs from the full registered release",
    )
    old_source = transport.hex_value(original.get("source_revision"), 40)
    transport.hex_value(original.get("publisher_sha256"))
    require(
        original.get("source_commit_url") == f"{pub.REPOSITORY}/commit/{old_source}",
        "cohort provenance source identity mismatch",
    )
    return payload


def verify_receipts(
    root: Path,
    hub_revision: str,
    cohort_releases: dict[str, str],
    records: list[Record],
    *,
    source_revision: str,
) -> dict[str, Record]:
    """Validate frozen cohort receipts without treating them as whole releases."""
    selected = selections(root, hub_revision, cohort_releases, source_revision)
    return verify_selected_receipts(
        selected, hub_revision, records, source_revision=source_revision
    )


def verify_selected_receipts(
    selected: dict[str, Selection],
    hub_revision: str,
    records: list[Record],
    *,
    source_revision: str,
) -> dict[str, Record]:
    """Verify frozen observations without transport or a second source authority."""
    transport.hex_value(hub_revision, 40)
    transport.hex_value(source_revision, 40)
    result: dict[str, Record] = {}
    controls: dict[str, object] = {}
    shared_failures: set[str] = set()
    payload_checks: set[str] = set()
    for record in transport.records(records):
        accession = record.get("accession")
        require(
            isinstance(accession, str) and accession in selected and accession not in result,
            "unexpected or duplicate cohort receipt",
        )
        accession = cast(str, accession)
        selection = selected[accession]
        base = base_record(selection, hub_revision, source_revision)
        require(
            same({key: record.get(key) for key in base}, base),
            "cohort receipt differs from frozen source or object bindings",
        )
        if record.get("status") == "cohort_verified":
            require(set(record) == set(base) | SUCCESS_FIELDS, "invalid successful cohort receipt")
            provenance = verified_provenance(record.get("provenance"), selection)
            verify_observations(record.get("remote_objects"), selection.selected)
            require(
                all(row["verification_method"] == "lfs_sha256" for row in record["remote_objects"]),
                "cohort source observation must not claim a payload download",
            )
            verify_observations(
                record.get("shared_remote_objects"), [*selection.shared, provenance]
            )
            control = [record["provenance"], record["shared_remote_objects"]]
            prior = controls.setdefault(selection.release.id, control)
            require(same(prior, control), "cohort receipts disagree about shared controls")
            payload_checks.add(selection.release.id)
        else:
            extra: set[str] = {"http_status"} if "http_status" in record else set()
            require(
                set(record) == set(base) | FAILURE_FIELDS | extra
                and record.get("status") == "held"
                and record.get("reason")
                in {"shared_input_control_failed", "cohort_payload_verification_failed"}
                and isinstance(record.get("failure_type"), str)
                and bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,127}", record["failure_type"])),
                "invalid held cohort receipt",
            )
            require(
                not extra
                or (type(record["http_status"]) is int and 100 <= record["http_status"] <= 599),
                "invalid cohort failure HTTP status",
            )
            target = (
                shared_failures
                if record["reason"] == "shared_input_control_failed"
                else payload_checks
            )
            target.add(selection.release.id)
        result[accession] = record
    require(set(result) == set(selected), "cohort receipt inventory is incomplete")
    require(not shared_failures & payload_checks, "cohort receipts disagree about shared failure")
    return result
