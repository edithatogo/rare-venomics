#!/usr/bin/env python3
"""Reconcile the existing catalogue and approved manifests; never acquire or publish."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

from advisory_triage import load_json

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/hf-release"))
import publisher as pub

ROOT = Path(__file__).resolve().parents[1]
REPO_ID = "edithatogo/rare-omics-atlas"
VENOMICS_LABEL_REVIEW_SHA256 = "bdfaf861d5aa8db357bed910ac3f5d4261733cd296b1c61d5a9eacf5e382ce0f"
TARGETS = {
    "GSE97362": ["Kabuki", "CHARGE"],
    "GSE116300": ["Kabuki"],
    "GSE218186": ["Kabuki"],
    "GSE74432": ["Sotos", "Weaver"],
    "GSE191276": ["Sotos"],
    "GSE152427": ["ADNP"],
    "GSE191274": ["Sotos RNA companion"],
    "GSE152421": ["ADNP RNA companion"],
    "GSE199836": ["Kabuki/KMT2D", "KMT2B comparator"],
    "GSE289158": ["Kabuki neural model, histone ChIP companion"],
    "GSE289159": ["Kabuki neural model, RNA companion"],
}
RAW_IDAT_ACCESSIONS = {"GSE97362", "GSE116300", "GSE218186", "GSE74432", "GSE191276"}
SOURCE_PATHS = (
    "research/datasets.md",
    "research/analyses.md",
    "research/registries/dataset-rights.json",
    "research/experiments/pipeline.json",
    "research/experiments/source-dispositions.json",
    "research/qualification/t00-rights-reconciliation-2026-12-10.json",
    "research/qualification/bronze-platform-source-release-review-2026-12-09.json",
    "research/qualification/bronze-methylation-receiving-2026-12-08.json",
    "research/qualification/processed-source-qualification-2026-12-10.json",
    "research/releases/2026-12-10-kabuki-neural-chip-original/NOTICE.md",
    "research/registries/v02-source-feasibility.json",
    "conductor/tracks/t03-comparison/spec.md",
)


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _relative(value: str) -> str:
    path = PurePosixPath(value)
    if not value or "\\" in value or path.is_absolute() or ".." in path.parts or str(path) != value:
        raise ValueError("Noncanonical relative object path")
    return value


def _identity(row: dict[str, Any]) -> tuple[int, str]:
    size, digest = row.get("size_bytes"), row.get("sha256")
    if type(size) is not int or size < 0 or not isinstance(digest, str):
        raise ValueError("Invalid object identity")
    if re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        raise ValueError("Invalid object SHA-256")
    return size, digest


def intake_plan(
    objects: list[dict[str, Any]], remote: list[dict[str, Any]], approved: set[str]
) -> list[dict[str, Any]]:
    """Plan only; ambiguous hashes, paths, rights and approval remain holds."""
    by_path: dict[str, dict[str, Any]] = {}
    by_content: dict[tuple[int, str], str] = {}
    planned_content: dict[tuple[int, str], str] = {}
    for row in remote:
        path = _relative(row["path_in_repo"])
        if path in by_path:
            raise ValueError("Duplicate remote object path")
        by_path[path] = row
        if row.get("sha256") is not None:
            by_content.setdefault(_identity(row), path)
    expected: dict[str, tuple[int, str]] = {}
    conflicts: set[str] = set()
    for obj in objects:
        path, identity = _relative(obj["path_in_repo"]), _identity(obj)
        if path in expected and expected[path] != identity:
            conflicts.add(path)
        expected[path] = identity
    result: list[dict[str, Any]] = []
    seen: set[tuple[str, int, str]] = set()
    for obj in objects:
        path, identity = obj["path_in_repo"], _identity(obj)
        key = (path, *identity)
        if key in seen:
            continue
        seen.add(key)
        entry = {
            key: obj.get(key) for key in ("path_in_repo", "size_bytes", "sha256", "release_id")
        }
        action, reason = "hold", "reviewed_release_or_redistribution_basis_missing"
        if path in conflicts:
            reason = "conflicting_manifest_objects_at_same_path"
        elif obj.get("release_id") in approved and obj.get("redistribution_basis"):
            if path in by_path:
                actual = by_path[path]
                if actual.get("sha256") is None:
                    reason = "present_but_content_identity_unverified"
                elif _identity(actual) == identity:
                    action, reason = "skip_exact", "immutable_hub_hash_and_size_match"
                else:
                    reason = "existing_path_hash_or_size_mismatch_no_overwrite"
            elif identity in by_content:
                action, reason = "skip_duplicate", "same_content_already_preserved"
                entry["reuse_path"] = by_content[identity]
            elif identity in planned_content:
                action, reason = "reuse_after_planned_copy", "copy_prerequisite_unexecuted"
                entry["prerequisite_path"] = planned_content[identity]
            else:
                action, reason = (
                    "copy_approved_missing",
                    "reviewed_object_absent_at_frozen_revision",
                )
                planned_content[identity] = path
        entry.update(action=action, reason=reason)
        result.append(entry)
    return result


def modality(assay_types: list[str]) -> str:
    """Use measured assay declarations, never a disease name or epigenomics label."""
    if any(label.startswith("Methylation profiling") for label in assay_types):
        return "DNA_methylation"
    if any(label.startswith("Expression profiling") for label in assay_types):
        return "expression"
    if any("binding/occupancy" in label for label in assay_types):
        return "chromatin_marks_or_occupancy"
    if any("proteomics" in label.lower() for label in assay_types):
        return "proteomics"
    return "not_explicitly_documented"


def artifact_class(accession: str, path: str) -> tuple[str, str]:
    if accession in RAW_IDAT_ACCESSIONS and path.endswith(f"/{accession}_RAW.tar"):
        return "raw", "Original IDAT intensity archive; ancillary platform files may be included"
    if accession == "GSE199836" and path.endswith("_RAW.tar"):
        return (
            "processed",
            "49 processed methylation coverage files; original sequence reads separate",
        )
    if accession == "GSE289158":
        return (
            "processed",
            "18 H3K4me1 ChIP bigWig tracks; not DNA methylation or raw sequence reads",
        )
    if "signal_intensities" in path.lower():
        return (
            "processed",
            "Source signal-intensity matrix; not a qualified normalized beta/M output",
        )
    if accession in {"GSE152421", "GSE191274", "GSE289159"}:
        return "processed", "Source expression/count matrix; raw in a filename does not mean reads"
    return (
        "processed",
        "Source-provided methylation summary; preprocessing/QC qualification separate",
    )


def _read_documents(root: Path, snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    docs: dict[str, dict[str, Any]] = {}
    for doc in snapshot["documents"]:
        path = _relative(doc["path"])
        if path in docs or doc.get("truncated") is not False:
            raise ValueError("Duplicate or incomplete Hub text observation")
        raw = doc["content"].encode("utf-8")
        if len(raw) != doc["size"]:
            raise ValueError("Hub text byte count mismatch")
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if blob != doc["oid"]:
            raise ValueError("Hub text Git object mismatch")
        payload: dict[str, Any] = json.loads(raw)
        docs[path] = {
            "payload": payload,
            "sha256": _digest(raw),
            "size_bytes": len(raw),
            "uri": doc["uri"],
        }
        if path.endswith("/manifest.json"):
            pub.validate_manifest(payload)
            if (
                payload["repo_id"] != REPO_ID
                or path != f"releases/{payload['release_id']}/manifest.json"
            ):
                raise ValueError("Manifest dataset or release namespace mismatch")
            local = root / "research" / path
            if local.read_bytes() != raw:
                raise ValueError("Local and immutable Hub manifests disagree")
    for path, doc in docs.items():
        if path.endswith("/manifest.json"):
            provenance = docs[path.replace("manifest.json", "provenance.json")]["payload"]
            if provenance["manifest_sha256"] != doc["sha256"]:
                raise ValueError("Manifest/provenance hash mismatch")
            source = provenance.get("source_revision")
            if not isinstance(source, str) or re.fullmatch(r"[0-9a-f]{40}", source) is None:
                raise ValueError("Unpinned release source revision")
            expected = [
                {key: obj[key] for key in ("path_in_repo", "size_bytes", "sha256")}
                for obj in doc["payload"]["objects"]
            ]
            expected.append(
                {"path_in_repo": path, "size_bytes": doc["size_bytes"], "sha256": doc["sha256"]}
            )
            publisher = provenance.get("publisher_sha256")
            # Offline equivalent of pipeline.existing_provenance: validate the
            # entire original release inventory, including its generated
            # manifest. No selected-object subset can replace that binding.
            if (
                type(provenance.get("schema_version")) is not int
                or provenance["schema_version"] != 1
                or provenance.get("release_id") != doc["payload"]["release_id"]
                or provenance.get("source_repository") != pub.REPOSITORY
                or provenance.get("source_commit_url") != f"{pub.REPOSITORY}/commit/{source}"
                or not isinstance(publisher, str)
                or re.fullmatch(r"[0-9a-f]{64}", publisher) is None
                or json.dumps(provenance.get("objects"), sort_keys=True, allow_nan=False)
                != json.dumps(expected, sort_keys=True, allow_nan=False)
            ):
                raise ValueError("Full release provenance binding differs")
    return docs


def reconcile(root: Path, snapshot: dict[str, Any]) -> dict[str, Any]:
    hub = snapshot["hub"]
    revision = hub["sha"]
    if hub["id"] != REPO_ID or re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("Expected fixed dataset and immutable Hub revision")
    docs = _read_documents(root, snapshot)
    catalogue = snapshot["catalogue"]
    raw_catalogue = catalogue["content"].encode("utf-8")
    cat_manifest = docs["releases/2026-12-08-catalogue-35/manifest.json"]["payload"]
    cat_object = next(o for o in cat_manifest["objects"] if o["path_in_repo"] == catalogue["path"])
    if (len(raw_catalogue), _digest(raw_catalogue)) != _identity(cat_object):
        raise ValueError("Immutable catalogue content hash mismatch")
    datasets: dict[str, dict[str, Any]] = {}
    for line in raw_catalogue.decode().splitlines():
        row: dict[str, Any] = json.loads(line)
        if row["accession"] in datasets:
            raise ValueError("Duplicate catalogue accession")
        datasets[row["accession"]] = row
    tree: dict[str, dict[str, Any]] = {}
    for listing in snapshot["tree_listings"]:
        completeness = listing["completeness"]
        if (
            listing["revision"] != revision
            or completeness.get("hasMore") is not False
            or completeness.get("truncated", False) is not False
        ):
            raise ValueError("Unpinned or incomplete accession tree")
        for item in listing["items"]:
            if item["path"] in tree:
                raise ValueError("Duplicate accession tree object")
            tree[item["path"]] = item
    remote: list[dict[str, Any]] = []
    for listing in snapshot["lfs_metadata"]:
        if f"/tree/{revision}/" not in listing["request_url"]:
            raise ValueError("Unpinned LFS metadata request")
        for item in listing["items"]:
            prior = tree.get(item["path"])
            if not prior or prior["size"] != item["size"] or prior["oid"] != item["oid"]:
                raise ValueError("Connector and LFS metadata disagree")
            lfs: dict[str, Any] | None = item.get("lfs")
            if (
                not isinstance(lfs, dict)
                or type(lfs.get("size")) is not int
                or lfs["size"] != item["size"]
            ):
                raise ValueError("Incomplete or inconsistent LFS metadata")
            size, checksum = _identity({"size_bytes": item["size"], "sha256": lfs.get("oid")})
            remote.append(
                {
                    "path_in_repo": item["path"],
                    "size_bytes": size,
                    "sha256": checksum,
                    "git_oid": item["oid"],
                }
            )
    if {r["path_in_repo"] for r in remote} != set(tree):
        raise ValueError("Missing LFS metadata for observed object")
    objects: list[dict[str, Any]] = []
    for path, doc in docs.items():
        if path.endswith("/manifest.json"):
            manifest = doc["payload"]
            provenance = docs[path.replace("manifest.json", "provenance.json")]["payload"]
            for obj in manifest["objects"]:
                parts = PurePosixPath(obj["path_in_repo"]).parts
                if len(parts) >= 4 and parts[:2] == ("bronze", "geo") and parts[2] in TARGETS:
                    objects.append(
                        {
                            **obj,
                            "accession": parts[2],
                            "release_id": manifest["release_id"],
                            "release_manifest_path": path,
                            "source_revision": provenance["source_revision"],
                            "release_manifest_sha256": doc["sha256"],
                        }
                    )
    pipeline = load_json(root / "research/experiments/pipeline.json")
    approved = {r["id"] for r in pipeline["input_releases"]}
    registered = {r["id"]: r for r in pipeline["input_releases"]}
    for obj in objects:
        release = registered.get(obj["release_id"])
        if release and (
            release["manifest"] != "research/" + obj["release_manifest_path"]
            or release["manifest_sha256"] != obj["release_manifest_sha256"]
        ):
            raise ValueError("Current intake registration does not match reviewed manifest")
    plan = intake_plan(objects, remote, approved)
    actions = {p["path_in_repo"]: p for p in plan}
    rights = {r["accession"]: r for r in load_json(root / SOURCE_PATHS[2])["datasets"]}
    owner = load_json(root / SOURCE_PATHS[5])["owner_determination"]["registered_accessions"]
    accessions: list[dict[str, Any]] = []
    for accession, conditions in TARGETS.items():
        dataset = datasets[accession]
        files: list[dict[str, Any]] = []
        for obj in objects:
            if obj["accession"] != accession:
                continue
            kind, detail = artifact_class(accession, obj["path_in_repo"])
            action = actions[obj["path_in_repo"]]
            files.append(
                {
                    **obj,
                    "artifact_class": kind,
                    "processing_state": detail,
                    "hub_revision": revision,
                    "presence": "present" if obj["path_in_repo"] in tree else "missing",
                    "verification": {
                        "tier": "immutable_LFS_metadata_hash_and_size"
                        if action["action"] == "skip_exact"
                        else "not_verified",
                        "fresh_binary_readback": False,
                        "intake_action": action["action"],
                    },
                }
            )
        selected_urls: set[str] = {f["source_url"].replace("ftp://", "https://", 1) for f in files}
        held: list[dict[str, Any]] = []
        for source in snapshot["source_files"]["rows"]:
            url = source["source_url"].replace("ftp://", "https://", 1)
            if source["dataset_accession"] != accession or url in selected_urls:
                continue
            reason = (
                "No approved exact-file release; source listing alone does not authorize copying"
            )
            kind = "unknown"
            pin: dict[str, Any] = {}
            if accession == "GSE152427" and url.endswith("GSE152427_RAW.tar"):
                reason = (
                    "Reference-only GPL21145 vendor archive, zero IDAT measurements; retain locator"
                )
                kind = "metadata_reference_only"
                pin = {
                    "size_bytes": 169021440,
                    "sha256": "6468a3f7ef6e10ae75205f73d1069f85104e3c02b98060c1758f8c74c2401be5",
                    "evidence": SOURCE_PATHS[6],
                }
            held.append(
                {
                    "source_url": url,
                    "path_in_repo": None,
                    "status": "held",
                    "artifact_class": kind,
                    "reason": reason,
                    **pin,
                }
            )
        accessions.append(
            {
                "accession": accession,
                "conditions": conditions,
                "assay": {
                    "modality": modality(dataset["assay_types"]),
                    "source_assay_types": dataset["assay_types"],
                    "platform_accessions": dataset.get("platform_accessions", []),
                    "source_assay_count": dataset.get("source_assay_count"),
                    "independent_participants": None,
                },
                "source_catalogue": {
                    "path": catalogue["path"],
                    "sha256": _digest(raw_catalogue),
                    "source_updated": dataset.get("last_update_date", []),
                    "hub_revision": revision,
                },
                "rights": {
                    "research_use_status": "owner_confirmed_registered_scope"
                    if accession in owner
                    else "source_specific_release_review",
                    "registry_path": SOURCE_PATHS[2] if accession in rights else None,
                    "source_assessment": rights.get(accession, {}).get(
                        "source_research_reuse_assessment"
                    ),
                    "access_status": "public_ungated_hub_snapshot",
                    "redistribution_basis": "Exact per-file reviewed manifest basis; no blanket dataset licence",
                },
                "status": sorted(
                    {f["artifact_class"] for f in files} | ({"held"} if held else set())
                ),
                "files": files,
                "missing_or_held": held,
                "scientific_admission": "Separate selected cohort, QC, molecular/linkage, design and N1 decisions; no admission from this inventory",
            }
        )
    if _digest((root / SOURCE_PATHS[10]).read_bytes()) != VENOMICS_LABEL_REVIEW_SHA256:
        raise ValueError("Venomics source labels changed; repeat the bounded label review")
    venomics = load_json(root / SOURCE_PATHS[10])
    labels = [
        {
            "source_id": s["id"],
            "identifiers": s["identifiers"],
            "source_labels": s["available_measurements"],
            "dna_methylation": "not_explicitly_documented_in_reviewed_labels",
            "evidence": SOURCE_PATHS[10],
        }
        for s in venomics["sources"]
    ]
    pxd = datasets["PXD003403"]
    labels.append(
        {
            "source_id": "PXD003403",
            "source_labels": pxd["assay_types"],
            "modality": modality(pxd["assay_types"]),
            "dna_methylation": "not_explicitly_documented_in_reviewed_labels",
            "evidence": catalogue["path"],
        }
    )
    return {
        "schema_version": 1,
        "record_type": "methylation_catalogue_reconciliation",
        "observed_on": snapshot["observed_on"],
        "source_revision": snapshot["source_revision"],
        "hub": {
            "repo_id": REPO_ID,
            "revision": revision,
            "access": {"visibility": hub["visibility"], "gated": hub["gated"]},
        },
        "source_bindings": [
            {"path": p, "sha256": _digest((root / p).read_bytes())} for p in SOURCE_PATHS
        ],
        "accessions": accessions,
        "intake_plan": plan,
        "intake_counts": dict(Counter(p["action"] for p in plan)),
        "venomics_labels": labels,
        "scientific_admission": False,
        "publication_performed": False,
        "intake_route": "Existing research/experiments/pipeline.json -> tools/hf-release/pipeline.py publish-inputs -> trusted publish-hf.yml; this report executes no transfers",
        "discrepancies": [
            {
                "source": "research/datasets.md",
                "finding": "Opening dated 22 November describes three received Kabuki archives; present immutable manifests also preserve Sotos/Weaver and ADNP measurement files. Historical register is not a current transfer ledger.",
            },
            {
                "source": "research/catalogue/2026-11-22/files.jsonl",
                "finding": "download_verified=false describes metadata-only catalogue collection; it does not override later per-file publication evidence.",
            },
            {
                "source": "GSE152427_RAW.tar",
                "finding": "RAW filename is reference-only, zero IDAT; ADNP measurements are the separate signal-intensity matrix.",
            },
            {
                "source": "GSE199836/GSE289158",
                "finding": "RAW archives hold processed methylation coverage and histone ChIP tracks respectively; not raw sequence reads or interchangeable DNA-methylation arrays.",
            },
            {
                "source": "GSE191274/GSE152421/GSE289159",
                "finding": "RNA count files, including filenames containing raw, remain expression measurements. Cross-modal participant pairing is not established by source names.",
            },
            {
                "source": "GSE74432",
                "finding": "One mixed Sotos/Weaver accession with shared controls and fibroblast assays; neither independent cohorts nor eligible participant counts follow from catalogue membership.",
            },
        ],
        "limitations": [
            "Leaf LFS SHA-256 and size matched to immutable manifests; this audit did not repeat large binary downloads.",
            "The complete declared-series file catalogue was read back and hashed; individual IDAT URLs remain within original archives, not duplicate copy candidates.",
            "No new venom-specific source acquisition, mirroring, inferred methylation label or scientific execution.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    report = reconcile(args.root, load_json(args.snapshot))
    report["observation_sha256"] = _digest(args.snapshot.read_bytes())
    report["code_sha256"] = _digest(Path(__file__).read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
