"""Plan and reconcile the reviewed envenomation archive, without publishing data."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

Record = dict[str, Any]
CATALOGUE_PATH = "research/releases/2026-12-18-envenomation-omics-intake/sources.json"
COVERAGE_PATH = "research/qualification/envenomation-archive-2026-12-18/coverage-2026-12-26.json"
BATCH_LIMIT = 4_000_000_000
# The manual publisher may select only these reviewed, preservation-only manifests.
# This also pins any notice and metadata in the batches, not just original files.
HOSTED_MANIFESTS = {
    "2026-12-08-plos-supplements": "b80a8aad5fbadb055c50194838d4b0e94022236cc9ce7fb2b05a3feb7d4cbbcc",
    "2026-12-08-skin-supplement": "a5860a6acd5ad64ee0572cd6c917cc6e787412eb07046af19f9a9c0a4df7a535",
    "2026-12-18-envenomation-omics-intake": "93ec9ba4dea83d3d4f17b099ed94c4dc1158be38127145f5d9e28d458fc308c6",
    "2026-12-25-pmc-supplements": "6aede5a4f954deab384e0559c7031ee10b15769e06ba1ec6c2e89ae62bbcb084",
    "2026-12-26-bronze-inventory": "3f8910aebae0af8d614fac89d877970881152b2206c1964f30794307b3373597",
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
    return list(records.values()), list(references)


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
