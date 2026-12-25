"""Check the two existing hosted receipts against every registered input. No network I/O."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import cast

import cohort_input_inventory as readback
import dataset_backup_inventory as inventory_registry

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/hf-release"))
import envenomation_archive as external
import pipeline
import publisher as pub
import reference_evidence as reference
from pipeline import Plan, Record, Release

ROOT = Path(__file__).resolve().parents[1]
CONFIG = "research/experiments/pipeline.json"


def revision(value: object) -> str:
    result = pipeline.hex_value(value, 40)
    if result == "0" * 40:
        raise ValueError("empty revision")
    return result


def index(rows: object, field: str) -> dict[str, Record]:
    return external.unique(pipeline.records(rows), field)


def check_inventory(plan: Plan, release: Release, row: Record, head: str, source: str) -> None:
    expected = pipeline.input_receipt(plan, release, release.revision or head, source)
    # Compare JSON types as well as values, including ordered manifest rows.
    actual = {key: value for key, value in row.items() if key != "remote_objects"}
    if not readback.same(actual, expected):
        raise ValueError("inventory differs from registered release")
    check_readback(release, row, None)


def check_readback(release: Release, row: Record, new_source: str | None) -> None:
    objects = {
        o["path_in_repo"]: (o["size_bytes"], o["sha256"]) for o in release.manifest["objects"]
    }
    if not release.legacy:
        objects[pub.generated_paths(release.manifest)[0]] = (
            len(release.content),
            pipeline.digest(release.content),
        )
    remote = index(row["remote_objects"], "path_in_repo")
    if new_source is not None:
        # A newly published commit is verified with provenance. A routine
        # inventory verifies provenance separately and omits it from this list.
        provenance = pub.generated_paths(release.manifest)[1]
        if not isinstance(row["missing_paths"], list):
            raise ValueError("missing publication path list")
        additions = cast(list[object], row["missing_paths"])
        if (
            not additions
            or len(additions) != len(set(additions))
            or not set(additions) <= remote.keys()
        ):
            raise ValueError("invalid published additions")
        if provenance in additions:
            descriptors = [
                pub.Payload(o["path_in_repo"], b"", o["size_bytes"], o["sha256"], None)
                for o in release.manifest["objects"]
            ]
            generated = pub.release_payloads(
                release.manifest, release.content, descriptors, new_source
            )[-1]
            objects[provenance] = (generated.size_bytes, generated.sha256)
        else:
            # A repaired release can reuse old provenance validated by
            # pipeline.existing_provenance at the immutable parent.
            prior = remote[provenance]
            size, digest = prior["size_bytes"], pipeline.hex_value(prior["local_sha256"])
            if type(size) is not int or not 0 < size <= pipeline.MAX_RECORD or digest == "0" * 64:
                raise ValueError("invalid reused provenance")
            objects[provenance] = (size, digest)
    if remote.keys() != objects.keys():
        raise ValueError("incomplete or unexpected read-back paths")
    readback.verify_observations(
        list(remote.values()),
        [pub.Payload(path, b"", *objects[path], None) for path in remote],
    )


def check_publication(
    plan: Plan, release: Release, row: Record, source: str, head: str
) -> tuple[str, str]:
    if release.mode == "reuse":
        pin = revision(release.revision)
        check_inventory(plan, release, row, pin, source)
        return "reused", pin
    if row["role"] != "input" or row["manifest_sha256"] != pipeline.digest(release.content):
        raise ValueError("wrong published manifest")
    common = {
        "release_id",
        "role",
        "status",
        "manifest_sha256",
        "hub_parent_commit",
        "source_cache_cleanup",
    }
    if "source_cache_cleanup" in row:
        cleanup = row["source_cache_cleanup"]
        if cleanup["status"] != "complete" or cleanup["retained"] != []:
            raise ValueError("source cache cleanup incomplete")
    parent = revision(row["hub_parent_commit"])
    if (
        row["status"] == "already_published_verified"
        and row["hub_verified_revision"] == parent
        and row.keys() <= common | {"hub_verified_revision"}
    ):
        return "existing", parent
    # A new commit can be followed by further writes. Its immutable preimage
    # cannot be the inventory attesting the newly added or replaced bytes.
    if (
        row["status"] == "published_verified"
        and head != parent
        and revision(row["hub_commit"]) != parent
        and row.keys()
        <= common
        | {
            "hub_commit",
            "hub_commit_url",
            "source_disk_budget",
            "source_fetches",
            "remote_objects",
            "missing_paths",
        }
    ):
        check_readback(release, row, source)
        return "published", row["hub_commit"]
    raise ValueError("publication not verified")


def object_totals(plan: Plan, head: str, verified: set[str], prefix: str = "") -> Record:
    """Different revisions may reuse a path. Conflicting bytes at one pin are invalid."""
    declared: dict[tuple[str, str], tuple[int, str]] = {}
    present: set[tuple[str, str]] = set()
    paths: set[str] = set()
    entries: Counter[str] = Counter()
    for release in plan.releases:
        pin = release.revision or head
        for obj in release.manifest["objects"]:
            path = obj["path_in_repo"]
            if not path.startswith(prefix):
                continue
            entries[release.id] += 1
            key = (pin, path)
            identity = (obj["size_bytes"], obj["sha256"])
            paths.add(path)
            if declared.setdefault(key, identity) != identity:
                raise ValueError("conflicting object at immutable revision")
            if release.id in verified:
                present.add(key)
    return {
        "registered": len(entries),
        "verified_releases": len(entries.keys() & verified),
        "declared_entries": entries.total(),
        "repeated_entries": entries.total() - len(declared),
        "verified_entries": sum(entries[rid] for rid in verified),
        "distinct_paths": len(paths),
        "distinct_objects": len(declared),
        "distinct_bytes": sum(size for size, _ in declared.values()),
        "verified_distinct_objects": len(present),
        "verified_distinct_bytes": sum(declared[key][0] for key in present),
    }


def pinned(root: Path, path: str, pins: dict[str, str]) -> bytes:
    raw = pub.local_path(root, path).read_bytes()
    pins[path] = pipeline.digest(raw)
    return raw


def checked_document(root: Path, path: str, pins: dict[str, str]) -> Record:
    doc = pipeline.load_json(pinned(root, path, pins))
    if not readback.same(doc["schema_version"], 1):
        raise ValueError("unsupported registry schema")
    return doc


def reference_members(root: Path, pins: dict[str, str]) -> Record:
    """Keep these independent rights decisions outside the publishing denominator."""
    _, review = reference.read_contract(
        pinned(root, reference.MANIFEST_PATH, pins),
        pinned(root, reference.REVIEW_PATH, pins),
        pinned(root, reference.NOTICE_PATH, pins),
    )
    if review["decision"] == "accepted_exact_members":
        reference.require_approval(review)
    return {
        "declared": len(reference.MEMBERS),
        "public_disposition": review["decision"],
        "member_sha256": [digest for _, digest in reference.MEMBERS.values()],
        "private_readback": None,
    }


def reference_snapshot(
    plan: Plan,
    path: str,
    edition: str,
    pins: dict[str, str],
    verified: set[str],
    expected_release: str | None = None,
) -> Record:
    """Resolve the exact selected reference files. Never advance the scientific pin."""
    doc = checked_document(plan.root, path, pins)
    files = pipeline.records(doc["files"])
    if (
        not files
        or doc.get("edition", edition) != edition
        or doc["scientific_acceptance"] is not False
    ):
        raise ValueError("invalid reference snapshot scope")
    seen: set[int] = set()
    selected: dict[int, tuple[str, int, str]] = {}
    held_ids: list[int] = []
    for row in files:
        key = row["id"]
        if type(key) is not int or key in seen:
            raise ValueError("invalid or repeated reference ID")
        seen.add(key)
        if row["status"] == "held_reference_identity":
            held_ids.append(key)
            continue
        if (
            row["status"] != "reference_bytes_observed_not_admitted"
            or type(row["size_bytes"]) is not int
        ):
            raise ValueError("unsupported reference disposition")
        selected[key] = (row["url"], row["size_bytes"], pipeline.hex_value(row["sha256"]))
    held = len(files) - len(selected)
    counts = doc["status_counts"]
    other = counts["metadata_only_other_type"]
    if (
        type(other) is not int
        or other < 0
        or not readback.same(doc["catalogue_count"], len(files) + other)
        or not readback.same(counts["held_reference_identity"], held)
        or not readback.same(counts["reference_bytes_observed_not_admitted"], len(selected))
    ):
        raise ValueError("reference snapshot denominator differs")
    matches: list[str] = []
    for release in plan.releases:
        original = [o for o in release.manifest["objects"] if o["kind"] in external.SOURCE_KINDS]
        if (
            selected
            and len(original) == len(selected)
            and all(type(o.get("source_record_id")) is int for o in original)
            and {
                o.get("source_record_id"): (o.get("source_url"), o["size_bytes"], o["sha256"])
                for o in original
            }
            == selected
        ):
            matches.append(release.id)
    if len(matches) != 1 or (expected_release is not None and matches[0] != expected_release):
        raise ValueError("versioned reference selection is not bound to one exact release")
    return {
        "edition": edition,
        "pin": path,
        "release_id": matches[0],
        "declared": len(files),
        "held": held,
        "held_ids": held_ids,
        "selected": len(selected),
        "verified": len(selected) if matches[0] in verified else 0,
        "scientific_acceptance": False,
    }


def disposition_rows(
    plan: Plan, doc: Record, pins: dict[str, str], verified: set[str], supplement: Record
) -> Record:
    """Account for registry rows without equating a selection with an entire source."""
    registered = {release.id: release for release in plan.releases}
    frozen = index(doc["registered_releases"], "id")
    current = index(plan.value["input_releases"], "id")
    now_reused: list[str] = []
    for rid, row in frozen.items():
        active = current[rid]
        if (row["manifest"], row["manifest_sha256"]) != (
            active["manifest"],
            active["manifest_sha256"],
        ):
            raise ValueError("disposition index conflicts with the reviewed plan")
        if row["mode"] == "publish" and row.get("revision") is None and active["mode"] == "reuse":
            revision(active["revision"])
            now_reused.append(rid)
        elif (row["mode"], row.get("revision")) != (active["mode"], active.get("revision")):
            raise ValueError("original reuse revision differs from the reviewed plan")
    rights = doc["rights_registry"]
    path = "research/registries/dataset-rights.json"
    registry = checked_document(plan.root, path, pins)
    datasets = index(doc["datasets"], "accession")
    accessions = index(registry["datasets"], "accession")
    if (
        rights["path"] != path
        or pins[path] != rights["sha256"]
        or doc["execution_plan"] != CONFIG
        or doc["record_type"] != "source_artifact_dispositions"
        or datasets.keys() != accessions.keys()
        or not readback.same(len(datasets), doc["registered_dataset_count"])
        or not readback.same(len(datasets), registry["counts"]["accession_records"])
    ):
        raise ValueError("core source or rights denominator changed")
    core: list[Record] = []
    for number, (accession, policy) in enumerate(accessions.items()):
        row = datasets[accession]
        meta = row["metadata_release"]
        if (
            row["rights_registry_pointer"] != f"/datasets/{number}"
            or row["source_url"] != policy["source_url"]
            or meta not in frozen
            or not registered[meta].legacy
            or any(o["kind"] != "metadata" for o in registered[meta].manifest["objects"])
        ):
            raise ValueError("unbound source rights or metadata")
        original = row["originals"]
        scope, rid = original["selection"], original["release_id"]
        item: Record = {
            "accession": accession,
            "scope": scope,
            "metadata_release": meta,
            "metadata_verified": meta in verified,
            "release_id": rid,
            "state": "unselected",
            "rights_pointer": row["rights_registry_pointer"],
        }
        if scope == "registered_publish":
            if rid not in registered or registered[rid].mode != "publish":
                raise ValueError("unknown original selection")
            matches = [
                o
                for o in registered[rid].manifest["objects"]
                if o["kind"] in external.SOURCE_KINDS
                and (
                    o.get("accession") == accession
                    or (
                        o["kind"] == "external_source"
                        and "accession" not in o
                        and o["path_in_repo"].startswith(f"bronze/geo/{accession}/")
                    )
                )
            ]
            size = sum(o["size_bytes"] for o in matches)
            if (
                not matches
                or not readback.same(
                    original.get("selected_original_files", len(matches)), len(matches)
                )
                or not readback.same(original.get("selected_original_bytes", size), size)
            ):
                raise ValueError("original selection differs from the released objects")
            item.update(
                selected_files=len(matches),
                selected_bytes=size,
                state="selection_verified" if rid in verified else "transfer_held",
            )
        elif rid is not None or scope not in {
            "metadata_only_selected",
            "conditional_source_linked",
            "held_exact_source_rights",
        }:
            raise ValueError("unexpected core disposition")
        core.append(item)
    additional: list[Record] = []
    for key, entry in index(doc["additional_sources"], "source_id").items():
        scope, rid = entry["release_selection"], entry.get("registered_release")
        state = "unselected"
        if rid is not None and rid not in registered:
            raise ValueError("unknown additional release")
        if scope in {"registered_publish", "registered_reuse"}:
            if rid is None or scope != "registered_" + registered[rid].mode:
                raise ValueError("registered selection mode differs")
            state = "release_verified" if rid in verified else "transfer_held"
        elif scope == "source_linked_reference":
            state = "reference_only"
        elif rid is not None or scope not in {
            "not_selected_member_specific_review",
            "not_selected_unverified_bytes",
            "held_source_access_and_admission",
            "excluded_from_public_release",
            "reuse_existing_source_bound_assets",
            "not_selected",
        }:
            raise ValueError("unknown or contradictory additional disposition")
        additional.append({"source_id": key, "scope": scope, "release_id": rid, "state": state})
    if not additional or not readback.same(
        [len(core), len(additional)], [supplement["core_count"], supplement["additional_count"]]
    ):
        raise ValueError("source register denominator differs")
    # Retain historical evidence verbatim. Every later release must have its
    # own reviewed identity and counts, including releases without Bronze files.
    extensions = index(supplement["additional_releases"], "id")
    if extensions.keys() != registered.keys() - frozen.keys():
        raise ValueError("release disposition supplement has omissions or overlaps")
    for rid, item in extensions.items():
        row = current[rid]
        objects = registered[rid].manifest["objects"]
        expected = {
            name: row[name]
            for name in ("id", "manifest", "manifest_sha256", "mode", "revision")
            if name in row
        }
        expected.update(
            registered_objects=len(objects),
            bronze_objects=sum(o["path_in_repo"].startswith("bronze/") for o in objects),
        )
        if not readback.same(item, expected):
            raise ValueError("additional release disposition differs from the reviewed plan")
    return {
        "core": core,
        "additional": additional,
        "historical_publish_now_reused": sorted(now_reused),
        "historical_release_count": len(frozen),
        "supplemental_releases": sorted(extensions),
        "releases_outside_disposition_index": sorted(
            registered.keys() - frozen.keys() - extensions.keys()
        ),
    }


def fixed_selection(plan: Plan, pins: dict[str, str]) -> Record:
    catalogue_raw = pinned(plan.root, external.CATALOGUE_PATH, pins)
    raw = pinned(plan.root, external.COVERAGE_PATH, pins)
    coverage, evidence = external.read_coverage(plan.root, catalogue_raw, raw)
    for path in evidence:
        pinned(plan.root, path, pins)
    catalogue = pipeline.load_json(catalogue_raw)
    if len(coverage) != 18:
        raise ValueError("fixed source denominator changed")
    return external.plan_archive(
        catalogue,
        coverage,
        {
            r.id: {"objects": r.manifest["objects"], "consumers": r.consumers, "mode": r.mode}
            for r in plan.releases
        },
    )


def fixed_coverage(
    selected: Record, observed: dict[str, Record], verified: set[str], head: str
) -> Record:
    fixed = external.reconcile(
        selected, [observed[rid] for rid in selected["release_ids"] if rid in verified], head
    )
    # Preserve an explicit unknown denominator. No free-text fields are copied.
    for entry in fixed["sources"]:
        info = entry.pop("inventory")
        entry["expected_files"] = info["expected_files"]
    fixed["qualified_transfers_complete"] = bool(selected["release_ids"]) and all(
        r["verified_files"] == r["qualified_files"] for r in fixed["sources"]
    )
    return fixed


def add_provider_listings(root: Path, ref: Record, fixed: Record, pins: dict[str, str]) -> None:
    """Attach the reviewed projections separately, never as source totals or rights."""
    doc = checked_document(root, ref["path"], pins)
    if (
        pins[ref["path"]] != ref["sha256"]
        or doc["record_type"] != "bronze_provider_observations"
        or doc["run_id"] != 51791614965
        or doc["source_catalogue_sha256"] != pins[external.CATALOGUE_PATH]
        or doc["scientific_admission"] is not False
        or doc["publication"] is not False
        or doc["full_source_backup_complete"] is not False
    ):
        raise ValueError("provider receipt does not match the fixed source register")
    sources = index(fixed["sources"], "source_id")
    records = index(
        [
            row
            for obs in pipeline.records(doc["observations"])
            for row in pipeline.records(obs["records"])
        ],
        "source_id",
    )
    if len(records) != 9 or not records.keys() <= sources.keys():
        raise ValueError("unknown or absent provider source")
    for key, item in records.items():
        if (
            item["complete_source_inventory"] is not False
            or type(item["declared_files"]) is not int
            or item["declared_files"] <= 0
        ):
            raise ValueError("listing cannot establish whole-source coverage")
        sources[key]["provider_listing"] = {
            k: item[k]
            for k in (
                "scope",
                "declared_files",
                "declared_bytes",
                "files_missing_size",
                "files_missing_checksum",
                "projection_sha256",
            )
        }
    fixed["provider_listing_count"] = len(records)


def article_listings(root: Path, ref: Record, fixed: Record, pins: dict[str, str]) -> None:
    """Account for public declarations without extending the transfer selection."""
    doc = checked_document(root, ref["path"], pins)
    sources = index(fixed["sources"], "source_id")
    listings = index(doc["records"], "source_id")
    catalogue = index(checked_document(root, external.CATALOGUE_PATH, pins)["records"], "source_id")
    if (
        pins[ref["path"]] != ref["sha256"]
        or doc["record_type"] != "bronze_article_listing_review"
        or doc["source_catalogue_sha256"] != pins[external.CATALOGUE_PATH]
        or doc["complete_source_inventory"] is not False
        or doc["scientific_admission"] is not False
        or not readback.same([doc["attachment_downloads"], doc["publications"]], [0, 0])
        or listings.keys() != sources.keys()
        or catalogue.keys() != sources.keys()
    ):
        raise ValueError("article listings do not match the fixed register")
    for key, item in listings.items():
        row = sources[key]
        n = row["qualified_files"]
        state = item["status"]
        if not readback.same(item["previously_qualified"], n):
            raise ValueError("registered attachment count changed")
        row["article_listing"] = {"status": state}
        pmc = catalogue[key].get("pmcid")
        doi = catalogue[key].get("doi")
        if not pmc:
            allowed = {"source_id", "previously_qualified", "status"}
            expected = "no_article_identifier_in_catalogue"
            if doi:
                allowed.update({"doi_metadata_url", "response_sha256"})
                expected = "no_pmc_identifier_in_matching_doi_record"
            if n or item.keys() != allowed or state != expected:
                raise ValueError("unmatched article must not supply any media counts")
            continue
        total = item["non_image_media"]
        types: Record = item["extensions"]
        if not isinstance(item["extensions"], dict):
            raise ValueError("invalid article media grouping")
        excluded = item["image_files_excluded"]
        if (
            state != "non_image_media_listed"
            or item["article_version"] != f"{pmc}.1"
            or item["doi"] != doi
            or type(total) is not int
            or total < n
            or type(excluded) is not int
            or excluded < 0
            or not readback.same(item["media_count"], total + excluded)
            or not types
            or not types.keys() <= {".docx", ".xlsx", ".zip", ".pdf"}
            or any(type(count) is not int or count <= 0 for count in types.values())
            or sum(types.values()) != total
            or not readback.same(item["md5_declared"], total)
            or not readback.same(item["registered_source_paths_and_sizes_matched"], n)
            or not readback.same(item["unqualified_media_count"], total - n)
        ):
            raise ValueError("article media and qualified subset disagree")
        row["article_listing"].update(non_image_media=total, unqualified_media=total - n)
    fixed["article_media_declared"] = sum(
        r["article_listing"].get("non_image_media", 0) for r in sources.values()
    )
    fixed["article_media_unqualified"] = sum(
        r["article_listing"].get("unqualified_media", 0) for r in sources.values()
    )
    # The reviewed 25 December crosswalk may only change with a new census.
    if (
        sum("non_image_media" in r["article_listing"] for r in sources.values()),
        fixed["article_media_declared"],
        fixed["article_media_unqualified"],
    ) != (12, 47, 39):
        raise ValueError("reviewed article inventory totals changed")


def supplemental_catalogues(root: Path, ref: Record, fixed: Record, pins: dict[str, str]) -> Record:
    """Keep directory link counts and a dataset-level declaration outside the file census."""
    doc = checked_document(root, ref["path"], pins)
    if (
        pins[ref["path"]] != ref["sha256"]
        or doc["record_type"] != "supplemental_public_catalogue_counts"
        or doc["publication"] is not False
        or doc["whole_archive_complete"] is not False
        or doc["scientific_admission"] is not False
        or not readback.same([doc["file_payload_downloads"], doc["newly_qualified_files"]], [0, 0])
    ):
        raise ValueError("unexpected public count receipt or transfer claim")
    prior_by_path = index(doc["prior_sources"], "path")
    folder = "research/qualification/bronze-backup-reconciliation-2026-12-19/"
    if prior_by_path.keys() != {
        folder + "primary-provider-contracts-review.json",
        folder + "source-metadata-observations.json",
    }:
        raise ValueError("missing or unexpected historical catalogue evidence")
    for prior in prior_by_path.values():
        if pipeline.digest(pinned(root, prior["path"], pins)) != prior["sha256"]:
            raise ValueError("historical catalogue evidence changed")
    m = doc["massive"]
    directories = index(doc["metabolights"], "source_id")
    parents = {"MTBLS9306": "MTBLS9306", "MTBLS5430": "MTBLS5430", "MTBLS11304": "PXD056368"}
    sources = index(fixed["sources"], "source_id")
    if (
        directories.keys() != parents.keys()
        or not (set(parents.values()) | {"PXD057613"}) <= sources.keys()
        or directories["MTBLS11304"]["companion_to"] != parents["MTBLS11304"]
        or (m["source_id"], m["provider_id"]) != ("PXD057613", "MSV000096324")
        or m["file_list_received"] is not False
        or m["followup"]["selected_fields_match"] is not True
        or not readback.same([m["matched_rows"], m["provider_file_count"]], [1, 8])
    ):
        raise ValueError("unexpected catalogue ID, alias, count or scope")
    for entry in [m, *directories.values()]:
        if (
            entry["publication_approved"] is not False
            or entry["complete_source_inventory"] is not False
            or entry["exact_total_bytes"] is not None
        ):
            raise ValueError("declaration cannot supply a file inventory or permission")
    out: Record = {
        m["provider_id"]: {"source_id": m["source_id"], "declared_files": m["provider_file_count"]}
    }
    # Bind the two observed walks and the unavailable companion to this dated review.
    for key, pages, links in [
        ("MTBLS9306", 11, 93),
        ("MTBLS5430", 15, 209),
        ("MTBLS11304", 0, None),
    ]:
        row = directories[key]
        again = row["followup"]
        status = 200 if pages else 404
        digest = pipeline.hex_value(row["listing_index_hash"]) if pages else None
        if (
            row["observed_index_walk_complete"] is not bool(pages)
            or not readback.same(
                [row["listing_pages"], row["child_directory_links"], row["unvisited_pages"]],
                [pages, pages - 1 if pages else None, 0],
            )
            or not readback.same(row["failed_index_pages"], {} if pages else {"404": 1})
            or not all(
                readback.same(
                    [v["root_http_status"], v["visible_file_links"], v["listing_index_hash"]],
                    [status, links, digest],
                )
                for v in (row, again)
            )
        ):
            raise ValueError("directory observations differ or a missing count was imputed")
        out[key] = {"source_id": parents[key], "visible_file_links": links}
    return out


def cpic_export_observation(
    root: Path, ref: Record, additional: object, pins: dict[str, str]
) -> Record:
    """The hosted measurement refines an old transport failure. The selection stays closed."""
    doc = checked_document(root, ref["path"], pins)
    row = index(additional, "source_id")["CPIC_SQL_database_dump"]
    sample = doc["measurements"]
    manifest_path = "research/releases/2026-12-06-cpic-change-history/source-manifest.json"
    manifest = checked_document(root, manifest_path, pins)
    if (
        pins[ref["path"]] != ref["sha256"]
        or doc["record_type"] != "cpic_export_aggregate_observation"
        or doc["repository"] != "edithatogo/rare-venomics"
        or doc["workflow"] != ".github/workflows/t06-cpic-source.yml"
        or doc["event"] != "workflow_dispatch"
        or not readback.same(
            [doc["run_id"], doc["run_attempt"], doc["job_id"], doc["artifact_id"]],
            [51808172263, 1, 160166759598, 17857705296],
        )
        or doc["artifact_member"] != "cpic-export.json"
        or doc["artifact_digest"]
        != "sha256:5a370e5a3a8f20de84f40a22a1b3d9637f8dc113c487660d66fb22abd1621f67"
        or doc["receipt_sha256"]
        != "558bb779d69e0a769301cac16c27515efbfc72f19a89e45237d2e3dbfd3f2cb6"
        or doc["source_manifest"] != manifest_path
        or sample["manifest_sha256"] != pins[manifest_path]
        or sample["source_tag"] != manifest["source_tag"]
        or sample["status"] != "observed_pending_review"
        or pipeline.digest((json.dumps(sample, indent=2) + "\n").encode()) != doc["receipt_sha256"]
    ):
        raise ValueError("database measurement differs from the hosted receipt")
    if (
        row["state"] != "unselected"
        or row["release_id"] is not None
        or doc["publication_approved"] is not False
        or not readback.same(doc["transfer_credit"], 0)
        or any(
            sample[k] is not False for k in ("scientific_admission", "sql_executed", "publication")
        )
    ):
        raise ValueError("database measurement cannot authorize publication")
    return {
        "run_id": doc["run_id"],
        "status": sample["status"],
        "size_bytes": sample["size_bytes"],
        "observed_sha256": pipeline.hex_value(sample["sha256"]),
        "publication": False,
    }


def storage_coverage(
    plan: Plan, spec: Record, snapshots: Record, pins: dict[str, str], verified: set[str]
) -> Record:
    """Match both dated originals against the hosted evidence and historical holds."""
    ref = spec["evidence"]
    evidence = checked_document(plan.root, ref["path"], pins)
    releases = {r.id: r for r in plan.releases}
    release = releases[spec["release_id"]]
    if (
        pins[ref["path"]] != ref["sha256"]
        or evidence["record_type"] != "cpic_storage_observation"
        or evidence["scientific_admission"] is not False
        or evidence["published_by_qualification"] is not False
        or not readback.same(evidence["provider_record"]["id"], 1405723)
        or evidence["provider_record"]["status"] != "storage_pair_observed"
        or spec["scientific_acceptance"] is not False
        or set(snapshots) != {"current", "pending"}
        or release.mode != "publish"
        or release.consumers
        or release.manifest.get("source_receipt") != ref["path"]
    ):
        raise ValueError("invalid storage supplement")
    observed = index(evidence["files"], "edition")
    selected = index(
        [o for o in release.manifest["objects"] if o["kind"] in external.SOURCE_KINDS],
        "source_report_date",
    )
    if selected.keys() != observed.keys() or set(observed) != {"2026-10-26", "2026-12-11"}:
        raise ValueError("wrong storage editions")
    rows: dict[str, Record] = {}
    for snapshot in snapshots.values():
        date = snapshot["edition"]
        file = selected[date]
        item = observed[date]
        filename = "MT-RNR1_Diplotype_Phenotype_Table.xlsx"
        url = f"https://files.cpicpgx.org/data/report/{date}/diplotype_phenotype/{filename}"
        if (
            snapshot["held_ids"] != [1405723]
            or snapshot["declared"] != 16
            or file["kind"] != "external_source"
            or file["path_in_repo"] != f"bronze/reference/cpic/diplotypes/{date}/{filename}"
            or file["source_url"] != url
            or item["url"] != url
            or not readback.same(file["source_record_id"], 1405723)
            or not readback.same(item["size_bytes"], file["size_bytes"])
            or item["sha256"] != file["sha256"]
            or not readback.same(item["embedded_assets"], 0)
            or item["status"] != "reference_bytes_observed_not_admitted"
        ):
            raise ValueError("supplement does not resolve the exact held workbook")
        rows[date] = {
            "declared": snapshot["declared"],
            "verified": snapshot["verified"] + int(release.id in verified),
        }
    if len(rows) != 2:
        raise ValueError("duplicate storage edition")
    total = sum(row["declared"] for row in rows.values())
    count = sum(row["verified"] for row in rows.values())
    return {
        "release_id": release.id,
        "editions": rows,
        "declared": total,
        "verified": count,
        "complete": count == total,
        "scientific_admission": False,
    }


def source_coverage(
    plan: Plan, head: str, observed: dict[str, Record], verified: set[str]
) -> Record:
    pins: dict[str, str] = {}
    inputs = checked_document(plan.root, inventory_registry.INVENTORY_PATH, pins)
    if (
        inputs["pipeline_manifest"] != CONFIG
        or inputs["hub_repository"] != pub.HUB_REPOSITORY
        or inputs["envenomation_coverage"] != external.COVERAGE_PATH
        or inputs["source_dispositions"] != "research/experiments/source-dispositions.json"
    ):
        raise ValueError("backup registry does not match this plan")
    doc = checked_document(plan.root, inputs["source_dispositions"], pins)
    if pins[inputs["source_dispositions"]] != inputs["disposition_index"]["sha256"]:
        raise ValueError("historical source dispositions changed")
    rows = disposition_rows(plan, doc, pins, verified, inputs["disposition_index"])
    selected = fixed_selection(plan, pins)
    fixed = fixed_coverage(selected, observed, verified, head)
    add_provider_listings(plan.root, inputs["provider_listings"], fixed, pins)
    article_listings(plan.root, inputs["article_listings"], fixed, pins)
    fixed["supplemental_catalogues"] = supplemental_catalogues(
        plan.root, inputs["supplemental_catalogues"], fixed, pins
    )
    export = cpic_export_observation(plan.root, inputs["cpic_export"], rows["additional"], pins)
    if set(inputs["external_snapshots"]) != {"cpic_corpus"}:
        raise ValueError("unaccounted external snapshot")
    specs = inputs["external_snapshots"]["cpic_corpus"]
    cpic = {
        "current": reference_snapshot(plan, specs["current_pin"], specs["edition"], pins, verified)
    }
    pending = specs.get("pending_snapshot")
    if pending is not None:
        if (
            pending["scientific_acceptance"] is not False
            or not pending.get("release_id")
            or pending["edition"] == specs["edition"]
            or pending["release_id"] == cpic["current"]["release_id"]
        ):
            raise ValueError("storage cannot change scientific authority")
        cpic["pending"] = reference_snapshot(
            plan, pending["pin"], pending["edition"], pins, verified, pending["release_id"]
        )
    storage = storage_coverage(plan, specs["storage_supplement"], cpic, pins, verified)
    members = reference_members(plan.root, pins)
    # These counts overlap. A reference-only link or a pending denominator
    # is never evidence of a complete source, even after a clean transfer.
    blockers = {
        "core_without_original_selection": sum(r["state"] == "unselected" for r in rows["core"]),
        "additional_unselected": sum(r["state"] == "unselected" for r in rows["additional"]),
        "additional_reference_only": sum(
            r["state"] == "reference_only" for r in rows["additional"]
        ),
        "fixed_sources_incomplete": sum(r["status"] != "fully_archived" for r in fixed["sources"]),
        "unqualified_article_media": fixed["article_media_unqualified"],
        "unknown_fixed_file_totals": sum(r["expected_files"] is None for r in fixed["sources"]),
        "reference_members_unresolved": (
            0 if members["public_disposition"] == "accepted_exact_members" else members["declared"]
        ),
        "cpic_storage_outstanding": storage["declared"] - storage["verified"],
        "registered_releases_outstanding": len(plan.releases) - len(verified),
    }
    return {
        **rows,
        "reference_members": members,
        "fixed_sources": fixed,
        "cpic": cpic,
        "cpic_storage": storage,
        "cpic_export": export,
        "input_sha256": pins,
        "outstanding": blockers,
        "status": "incomplete" if any(blockers.values()) else "review_required",
        "whole_archive_complete": False,
        "scientific_admission": False,
    }


def release_rows(rows: object) -> dict[str, Record]:
    """An ambiguous release must never win by row order. Preserve its siblings."""
    result: dict[str, Record] = {}
    for row in pipeline.records(rows):
        rid = row["release_id"]
        if not isinstance(rid, str) or not rid:
            raise ValueError("invalid receipt identity")
        result[rid] = {"status": "duplicate"} if rid in result else row
    return result


def reconcile(
    plan: Plan, source: str, publication: Record, inventory: Record, *, archive_only: bool = False
) -> Record:
    """Reject missing/extra releases and count only fully attested releases."""
    pins: dict[str, str] = {}
    selected: Record | None = None
    if archive_only:
        selected = fixed_selection(plan, pins)
        chosen = external.hosted_selection(
            selected, {r.id: pipeline.digest(r.content) for r in plan.releases}
        )
        # Restrict the denominator while preserving the full pinned plan identity.
        plan = replace(plan, releases=[r for r in plan.releases if r.id in chosen])
    ids = {release.id for release in plan.releases}
    result: Record = {
        "schema_version": 1,
        "record_type": "bronze_reconciliation",
        "verification_scope": "reviewed_archive_batch"
        if archive_only
        else "registered_input_transfers",
        "whole_archive_complete": False,
        "status": "held",
        "dataset_repo_id": pub.HUB_REPOSITORY,
        "source_revision": revision(source),
        "plan_sha256": plan.sha256,
        "scientific_admission": False,
    }
    for record, command, kind in (
        (publication, "publish-inputs", "pipeline_publication"),
        (inventory, "inventory-inputs", "pipeline_inventory"),
    ):
        if (
            type(record["schema_version"]) is not int
            or record["schema_version"] != 1
            or record["command"] != command
            or record["record_type"] != kind
            or record["source_revision"] != source
            or record["plan_sha256"] != plan.sha256
            or (
                record["status"] == "complete"
                and {"failure_type", "failure_message", "http_status"} & record.keys()
            )
        ):
            raise ValueError("unbound archive evidence")
        revision(record["hub_revision"])
    published = release_rows(publication["releases"])
    observed = release_rows(inventory["releases"])
    head = inventory["hub_revision"]
    counts: Counter[str] = Counter()
    kinds: Counter[str] = Counter()
    releases: list[Record] = []
    for release in plan.releases:
        entry: Record = {
            "release_id": release.id,
            "status": "held",
            "revision": release.revision or head,
            "manifest_sha256": pipeline.digest(release.content),
            "objects": len(release.manifest["objects"]),
        }
        releases.append(entry)
        stage = "publication"
        try:
            state, pin = check_publication(plan, release, published[release.id], source, head)
            entry["publication_revision"] = pin
            stage = "inventory"
            check_inventory(plan, release, observed[release.id], head, source)
        except (KeyError, ValueError, TypeError):
            rows = published if stage == "publication" else observed
            reason = rows.get(release.id, {}).get("status")
            entry["failure_stage"] = stage
            entry["disposition"] = (
                "missing"
                if release.id not in rows
                else reason
                if reason in ("failed", "unavailable", "duplicate")
                else "invalid_evidence"
            )
            continue
        counts[state] += 1
        kinds.update(o["kind"] for o in release.manifest["objects"])
        entry["status"] = state
    if (
        ids
        and published.keys() == observed.keys() == ids
        and publication["status"] == inventory["status"] == "complete"
        and counts.total() == len(ids)
    ):
        result["status"] = "verified"
    verified = {e["release_id"] for e in releases if e["status"] != "held"}
    result.update(
        **object_totals(plan, head, verified),
        bronze=object_totals(plan, head, verified, "bronze/"),
        registered_status=result["status"],
        missing_publication=sorted(ids - published.keys()),
        missing_inventory=sorted(ids - observed.keys()),
        unexpected_publication=len(published.keys() - ids),
        unexpected_inventory=len(observed.keys() - ids),
        publication_start_revision=publication["hub_revision"],
        inventory_revision=head,
        object_kinds=dict(kinds),
        published=counts["published"],
        existing=counts["existing"],
        reused=counts["reused"],
        releases=releases,
    )
    try:
        if selected is None:
            report: Record = source_coverage(plan, head, observed, verified)
        else:
            fixed = fixed_coverage(selected, observed, verified, head)
            report = {
                "fixed_sources": fixed,
                "input_sha256": pins,
                "status": "review_required" if fixed["complete"] else "incomplete",
                "whole_archive_complete": False,
                "scientific_admission": False,
            }
        result["coverage"] = report
        if not report["fixed_sources"]["qualified_transfers_complete"]:
            result["status"] = "held"
    except (OSError, KeyError, TypeError, ValueError) as exc:
        # Keep independent readback counts even if a source crosswalk is invalid.
        result.update(status="held", failure_stage="source_coverage", error_type=type(exc).__name__)
    result["bronze"]["transfer_complete"] = (
        result["status"] == "verified" and result["bronze"]["distinct_objects"] > 0
    )
    return result


def check_tracked(root: Path, pins: dict[str, str]) -> None:
    """Extend pipeline.assert_checkout to the read-only reconciliation inputs."""
    paths = [
        "scripts/bronze_reconcile.py",
        "scripts/cohort_input_inventory.py",
        "scripts/dataset_backup_inventory.py",
        "scripts/publish_limma_replay_evidence.py",
        "scripts/publisher_strict_gate.py",
        "tools/hf-release/envenomation_archive.py",
        "tools/hf-release/reference_evidence.py",
        ".github/workflows/publish-hf.yml",
        *pins,
    ]
    for command in (["ls-files", "--error-unmatch"], ["diff", "--quiet", "HEAD"]):
        subprocess.run(
            ["git", "-C", str(root), "--literal-pathspecs", *command, "--", *paths],
            capture_output=True,
            check=True,
        )


def summary(result: Record) -> None:
    print("### Bronze archive\n")
    if result["verification_scope"] == "reviewed_archive_batch":
        print("**Scope limited to the reviewed preservation batch.**\n")
    if "verified_releases" not in result:
        print("**Held** — missing, invalid or unbound evidence.\n")
        return
    print(
        f"**Registered transfers {result['registered_status']}** — "
        f"{result['verified_releases']}/{result['registered']} releases, "
        f"{result['verified_entries']}/{result['declared_entries']} manifest entries, "
        f"{result['verified_distinct_objects']}/{result['distinct_objects']} pinned objects "
        f"({result['verified_distinct_bytes']:,}/{result['distinct_bytes']:,} bytes).\n"
    )
    print(
        f"Newly published {result['published']} · Already present {result['existing']} · Pinned reuse {result['reused']}.\n"
    )
    bronze = result["bronze"]
    print(
        f"**Under `bronze/`** — {bronze['verified_releases']}/{bronze['registered']} releases, "
        f"{bronze['verified_entries']}/{bronze['declared_entries']} entries, "
        f"{bronze['verified_distinct_objects']}/{bronze['distinct_objects']} pinned objects "
        f"({bronze['verified_distinct_bytes']:,}/{bronze['distinct_bytes']:,} bytes).\n"
    )
    head = result["inventory_revision"]
    print(
        f"[Inventory revision {head}](https://huggingface.co/datasets/{pub.HUB_REPOSITORY}/tree/{head}). "
        "Reused releases retain their own pins.\n"
    )
    for row in result["releases"]:
        if row["status"] == "held":
            print(
                f"- Held release {row['release_id']} during {row['failure_stage']} ({row['disposition']})"
            )
    if "coverage" not in result:
        print("**Held** — the source registers could not be reconciled.\n")
        return
    coverage = result["coverage"]
    print(
        f"\n**Source coverage {coverage['status']}**. These groups overlap and must not be added.\n"
    )
    sources = coverage["fixed_sources"]["sources"]
    print(
        f"- Fixed register of {len(sources)} sources. "
        f"Source–file references verified {sum(r['verified_files'] for r in sources)}/{sum(r['qualified_files'] for r in sources)}. "
        f"Unknown file totals {sum(r['expected_files'] is None for r in sources)}. "
        f"Rights held {sum(r['status'] == 'rights_hold' for r in sources)}."
    )
    if result["verification_scope"] == "reviewed_archive_batch":
        print("\nNo whole-source completion or scientific admission is inferred.")
        return
    print(
        f"- Disposition coverage includes {coverage['historical_release_count']} historical and {len(coverage['supplemental_releases'])} later registrations."
    )
    print(
        f"- Provider listings observed for {coverage['fixed_sources']['provider_listing_count']} sources. The listings do not establish redistribution rights or complete file totals."
    )
    print(
        f"- The article register lists {coverage['fixed_sources']['article_media_declared']} non-image media entries. {coverage['fixed_sources']['article_media_unqualified']} are outside the approved selection."
    )
    counts = coverage["fixed_sources"]["supplemental_catalogues"]
    links = ", ".join(
        f"{key} {rec['visible_file_links'] if rec['visible_file_links'] is not None else 'unknown'}"
        for key, rec in counts.items()
        if "visible_file_links" in rec
    )
    print(
        f"- Visible file links in directory indexes for {links}. MassIVE declared {counts['MSV000096324']['declared_files']} files. These counts add no transfer credit."
    )
    print(
        f"- CPIC database measured in run {coverage['cpic_export']['run_id']}. It remains excluded pending review."
    )
    core, additional = coverage["core"], coverage["additional"]
    print(
        f"- Core selections verified {sum(r['state'] == 'selection_verified' for r in core)}/{len(core)}. "
        f"Metadata release links verified {sum(r['metadata_verified'] for r in core)}/{len(core)}. "
        f"Transfers held {sum(r['state'] == 'transfer_held' for r in core)}. "
        f"Source-linked {sum(r['scope'] == 'conditional_source_linked' for r in core)}, "
        f"rights held {sum(r['scope'] == 'held_exact_source_rights' for r in core)}, "
        f"metadata only {sum(r['scope'] == 'metadata_only_selected' for r in core)}."
    )
    links = [r["release_id"] for r in additional if r["state"] == "release_verified"]
    print(
        f"- Additional links verified in the current register {len(links)}/{len(additional)} across {len(set(links))} distinct releases. "
        f"Transfers held {sum(r['state'] == 'transfer_held' for r in additional)}. "
        f"Reference only {sum(r['state'] == 'reference_only' for r in additional)}, "
        f"unselected {sum(r['state'] == 'unselected' for r in additional)}."
    )
    storage = coverage["cpic_storage"]
    print(
        f"- CPIC storage verified {storage['verified']}/{storage['declared']} dated workbooks. Historical selections below remain unchanged."
    )
    for name, snap in coverage["cpic"].items():
        print(
            f"- CPIC {name} selection verified {snap['verified']}/{snap['selected']}, held {snap['held']}."
        )
    members = coverage["reference_members"]
    print(
        f"- Separate reference members {members['declared']} ({members['public_disposition']}). Private retention was not checked."
    )
    print("\nNo whole-source completion or scientific admission is inferred.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--run-attempt", type=int, required=True)
    parser.add_argument("--scope", choices=("registered", "archive"), default="registered")
    args = parser.parse_args(argv)
    archive_only = args.scope == "archive"
    directory = args.receipts.absolute()
    result: Record = {
        "schema_version": 1,
        "record_type": "bronze_reconciliation",
        "verification_scope": "reviewed_archive_batch"
        if archive_only
        else "registered_input_transfers",
        "whole_archive_complete": False,
        "status": "held",
        "scientific_admission": False,
    }
    stage = "run"
    try:
        if min(args.run_id, args.run_attempt) <= 0:
            raise ValueError("invalid Actions run identity")
        result.update(run_id=args.run_id, run_attempt=args.run_attempt)
        stage = "checkout"
        plan = pipeline.read_plan(ROOT, CONFIG)
        pipeline.assert_checkout(plan, args.source_revision)
        result.update(source_revision=revision(args.source_revision), plan_sha256=plan.sha256)
        stage = "publication"
        publication = pub.local_path(directory, "input-publication.json").read_bytes()
        result["publication_sha256"] = pipeline.digest(publication)
        stage = "inventory"
        inventory = pub.local_path(directory, "inventory.json").read_bytes()
        result["inventory_sha256"] = pipeline.digest(inventory)
        stage = "reconciliation"
        report = reconcile(
            plan,
            args.source_revision,
            pipeline.load_json(publication),
            pipeline.load_json(inventory),
            archive_only=archive_only,
        )
        stage = "checkout"
        if "coverage" in report:
            check_tracked(ROOT, report["coverage"]["input_sha256"])
        result.update(report)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        result.update(failure_stage=stage, error_type=type(exc).__name__)
    pub.write_receipt(pub.local_path(directory, "bronze-reconciliation.json"), result)
    summary(result)
    return 0 if result["status"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
