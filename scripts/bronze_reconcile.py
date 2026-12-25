"""Check the two existing hosted receipts against every registered input. No network I/O."""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections import Counter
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
    for row in files:
        key = row["id"]
        if type(key) is not int or key in seen:
            raise ValueError("invalid or repeated reference ID")
        seen.add(key)
        if row["status"] == "held_reference_identity":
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
        "selected": len(selected),
        "verified": len(selected) if matches[0] in verified else 0,
        "scientific_acceptance": False,
    }


def disposition_rows(plan: Plan, doc: Record, pins: dict[str, str], verified: set[str]) -> Record:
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
    if not additional:
        raise ValueError("missing additional source register")
    return {
        "core": core,
        "additional": additional,
        "historical_publish_now_reused": sorted(now_reused),
        "releases_outside_disposition_index": sorted(registered.keys() - frozen.keys()),
    }


def source_coverage(
    plan: Plan, head: str, observed: dict[str, Record], verified: set[str]
) -> Record:
    pins: dict[str, str] = {}
    inputs = checked_document(plan.root, inventory_registry.INVENTORY_PATH, pins)
    if (
        inputs["pipeline_manifest"] != CONFIG
        or inputs["hub_repository"] != pub.HUB_REPOSITORY
        or inputs["source_dispositions"] != "research/experiments/source-dispositions.json"
    ):
        raise ValueError("backup registry does not match this plan")
    doc = checked_document(plan.root, inputs["source_dispositions"], pins)
    rows = disposition_rows(plan, doc, pins, verified)
    catalogue_raw = pinned(plan.root, external.CATALOGUE_PATH, pins)
    raw = pinned(plan.root, inputs["envenomation_coverage"], pins)
    coverage, evidence = external.read_coverage(plan.root, catalogue_raw, raw)
    for path in evidence:
        pinned(plan.root, path, pins)
    catalogue = pipeline.load_json(catalogue_raw)
    if len(coverage) != 18:
        raise ValueError("fixed source denominator changed")
    selected = external.plan_archive(
        catalogue,
        coverage,
        {
            r.id: {"objects": r.manifest["objects"], "consumers": r.consumers, "mode": r.mode}
            for r in plan.releases
        },
    )
    fixed = external.reconcile(
        selected, [observed[rid] for rid in selected["release_ids"] if rid in verified], head
    )
    # Preserve an explicit unknown denominator. No free-text fields are copied.
    for entry in fixed["sources"]:
        info = entry.pop("inventory")
        entry["expected_files"] = info["expected_files"]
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
    members = reference_members(plan.root, pins)
    return {
        **rows,
        "reference_members": members,
        "fixed_sources": fixed,
        "cpic": cpic,
        "input_sha256": pins,
        "status": "incomplete"
        if not fixed["complete"]
        or members["public_disposition"] != "accepted_exact_members"
        or rows["releases_outside_disposition_index"]
        or any(s["held"] for s in cpic.values())
        or len(verified) != len(plan.releases)
        or any(r["state"] == "unselected" for r in rows["core"] + rows["additional"])
        else "review_required",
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


def reconcile(plan: Plan, source: str, publication: Record, inventory: Record) -> Record:
    """Reject missing/extra releases and count only fully attested releases."""
    ids = {release.id for release in plan.releases}
    result: Record = {
        "schema_version": 1,
        "record_type": "bronze_reconciliation",
        "verification_scope": "registered_input_transfers",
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
        result["coverage"] = source_coverage(plan, head, observed, verified)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        # Keep independent readback counts even if a source crosswalk is invalid.
        result.update(status="held", failure_stage="source_coverage", error_type=type(exc).__name__)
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
    sources = coverage["fixed_sources"]["sources"]
    print(
        f"- Fixed register of {len(sources)} sources. "
        f"Source–file references verified {sum(r['verified_files'] for r in sources)}/{sum(r['qualified_files'] for r in sources)}. "
        f"Unknown file totals {sum(r['expected_files'] is None for r in sources)}. "
        f"Rights held {sum(r['status'] == 'rights_hold' for r in sources)}."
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
    args = parser.parse_args(argv)
    directory = args.receipts.absolute()
    result: Record = {
        "schema_version": 1,
        "record_type": "bronze_reconciliation",
        "verification_scope": "registered_input_transfers",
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
