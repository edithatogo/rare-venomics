#!/usr/bin/env python3
"""Reconcile the existing catalogue and approved manifests; never acquire or publish."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path, PurePosixPath
from typing import Any, cast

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
CANDIDATE_ACCESSIONS = frozenset(
    {
        "GSE97362",
        "GSE104451",
        "GSE52588",
        "GSE64495",
        "GSE111629",
        "GSE42861",
        "GSE106648",
        "GSE40279",
        "GSE36054",
        "GSE207605",
    }
)
DERIVATIVE_PARENTS = frozenset(
    {
        "GSE55763",
        "GSE84727",
        "GSE154566",
        "GSE51032",
        "GSE87648",
        "GSE157131",
        "GSE73103",
        "GSE105018",
        "GSE147221",
        "GSE72680",
        "GSE64495",
        "GSE103657",
        "GSE42861",
        "GSE72775",
        "GSE40279",
        "GSE69270",
        "GSE41169",
        "GSE36054",
        "GSE30870",
    }
)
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


def validate_candidate_review(review: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
    """Validate metadata annotations without adding objects to the intake plan."""

    def fields(value: Any, expected: str) -> dict[str, Any]:
        if not isinstance(value, dict) or set(cast(dict[str, Any], value)) != set(expected.split()):
            raise ValueError("Unexpected candidate review fields")
        return cast(dict[str, Any], value)

    def sha256(value: Any) -> None:
        if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
            raise ValueError("Invalid candidate metadata SHA-256")

    def day(value: Any) -> date:
        if not isinstance(value, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
            raise ValueError("Invalid candidate observation date")
        return date.fromisoformat(value)

    fields(
        review,
        "schema_version record_type reviewed_on integrated_on evidence hub_observation "
        "grants_transfer_authority grants_scientific_admission transfer_selection candidates",
    )
    if type(review["schema_version"]) is not int or review["schema_version"] != 1:
        raise ValueError("Unsupported candidate review version")
    if review["record_type"] != "methylation_candidate_review":
        raise ValueError("Unexpected candidate review type")
    if (
        review["grants_transfer_authority"] is not False
        or review["grants_scientific_admission"] is not False
        or review["transfer_selection"] != []
    ):
        raise ValueError("Candidate annotations cannot grant transfer or admission")
    reviewed, integrated = day(review["reviewed_on"]), day(review["integrated_on"])
    if reviewed > integrated:
        raise ValueError("Candidate review follows integration date")
    evidence = fields(review["evidence"], "filename sha256 representation")
    sha256(evidence["sha256"])
    if not all(isinstance(v, str) and v.strip() for v in evidence.values()):
        raise ValueError("Incomplete candidate evidence description")
    hub = fields(review["hub_observation"], "repo_id revision observed_on scope")
    if (
        hub["repo_id"] != REPO_ID
        or not isinstance(hub["revision"], str)
        or re.fullmatch(r"[0-9a-f]{40}", hub["revision"]) is None
        or hub["scope"] != "canonical_accession_directories_only"
        or day(hub["observed_on"]) > integrated
    ):
        raise ValueError("Invalid candidate Hub observation")
    candidates = review["candidates"]
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Candidate review requires records")
    candidates = cast(list[dict[str, Any]], candidates)
    existing = {row["accession"]: row for row in report["accessions"]}
    seen: set[str] = set()
    for row in candidates:
        fields(
            row,
            "accession role condition modality platform tissue source counts group_counts "
            "feature_scope derivative_of source_files archive_listing hub_presence access_status "
            "research_use_status redistribution_status licence_evidence hold_reasons "
            "scientific_limits",
        )
        accession = row["accession"]
        if (
            not isinstance(accession, str)
            or re.fullmatch(r"GSE[1-9][0-9]*", accession) is None
            or accession in seen
            or accession not in CANDIDATE_ACCESSIONS
        ):
            raise ValueError("Invalid or duplicate candidate accession")
        seen.add(accession)
        annotation = accession in existing
        expected_role = "existing_annotation" if annotation else "unregistered_candidate"
        expected_presence = (
            "existing_reconciled_accession" if annotation else "canonical_directory_missing"
        )
        if (
            row["role"] != expected_role
            or row["hub_presence"] != expected_presence
            or annotation != (accession == "GSE97362")
            or (annotation and existing[accession]["assay"]["modality"] != "DNA_methylation")
        ):
            raise ValueError("Candidate cannot override reconciled accession status")
        if row["modality"] != "DNA_methylation" or not all(
            isinstance(row[k], str) and row[k].strip() for k in ("condition", "platform", "tissue")
        ):
            raise ValueError("Candidate requires documented DNA assay and specimen context")
        source = fields(
            row["source"],
            "url metadata_url metadata_sha256 metadata_hash_scope observed_at updated_on",
        )
        source_url = f"https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc={accession}"
        if (
            source["url"] != source_url
            or source["metadata_url"] != source_url + "&targ=self&form=text&view=quick"
            or source["metadata_hash_scope"] != "GEO_SOFT_response_bytes"
            or not isinstance(source["observed_at"], str)
        ):
            raise ValueError("Candidate source metadata role or locator differs")
        sha256(source["metadata_sha256"])
        observed = datetime.fromisoformat(source["observed_at"])
        if (
            observed.utcoffset() is None
            or observed.date() > reviewed
            or day(source["updated_on"]) > observed.date()
        ):
            raise ValueError("Candidate source observation dates differ")
        counts = fields(
            row["counts"],
            "geo_assay_records source_listed_idat_channels source_listed_idat_pairs "
            "independent_participants derived_source_observations selected_cpgs",
        )
        groups = row["group_counts"]
        if not isinstance(groups, dict):
            raise ValueError("Invalid candidate group counts")
        groups = cast(dict[str, Any], groups)
        for value in [*counts.values(), *groups.values()]:
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError("Candidate counts must be nonnegative integers or unknown")
        n, channels, pairs = (
            counts["geo_assay_records"],
            counts["source_listed_idat_channels"],
            counts["source_listed_idat_pairs"],
        )
        if (
            n is None
            or channels is None
            or counts["independent_participants"] is not None
            or any(v is None for v in groups.values())
            or (groups and sum(groups.values()) != n)
            or (pairs is not None and (pairs * 2 != channels or pairs > n))
        ):
            raise ValueError("Candidate count denominators or independence differ")
        parents = row["derivative_of"]
        if not isinstance(parents, list):
            raise ValueError("Invalid candidate derivative sources")
        parents = cast(list[Any], parents)
        if (
            any(
                not isinstance(p, str) or re.fullmatch(r"GSE[1-9][0-9]*", p) is None
                for p in parents
            )
            or len(set(parents)) != len(parents)
            or accession in parents
        ):
            raise ValueError("Invalid candidate derivative sources")
        if bool(parents) != (accession == "GSE207605"):
            raise ValueError("Reviewed derivative classification cannot be rewritten")
        if parents:
            if (
                row["feature_scope"] != "selected_age_cpgs"
                or counts["selected_cpgs"] != 2374
                or counts["derived_source_observations"] != 11910
                or n != 0
                or channels != 0
            ):
                raise ValueError("Derived feature subsets are not independent full methylomes")
        elif (
            row["feature_scope"] != "array_methylome"
            or counts["selected_cpgs"] is not None
            or counts["derived_source_observations"] is not None
        ):
            raise ValueError("Array candidates cannot hide derivative feature selection")
        listing: dict[str, Any] | None = row["archive_listing"]
        base = f"https://ftp.ncbi.nlm.nih.gov/geo/series/{accession[:-3]}nnn/{accession}/suppl/"
        if listing is not None:
            fields(
                listing,
                "url metadata_sha256 metadata_hash_scope reference_member_count interpretation",
            )
            sha256(listing["metadata_sha256"])
            if (
                listing["url"] != base + "filelist.txt"
                or listing["metadata_hash_scope"] != "provider_filelist_response_bytes"
                or type(listing["reference_member_count"]) is not int
                or listing["reference_member_count"] < 0
                or not isinstance(listing["interpretation"], str)
                or not listing["interpretation"].strip()
            ):
                raise ValueError("Invalid candidate archive metadata")
        files = row["source_files"]
        if not isinstance(files, list) or not files:
            raise ValueError("Candidate requires source file observations")
        files = cast(list[dict[str, Any]], files)
        filenames: set[str] = set()
        for obj in files:
            fields(
                obj, "filename url layer provider_size_bytes verified_payload_sha256 description"
            )
            name = obj["filename"]
            if (
                not isinstance(name, str)
                or not name.startswith(accession + "_")
                or PurePosixPath(_relative(name)).name != name
                or name in filenames
                or obj["url"] != base + name
            ):
                raise ValueError("Invalid or duplicate candidate file locator")
            filenames.add(name)
            if (
                obj["verified_payload_sha256"] is not None
                or obj["layer"]
                not in ("raw", "processed", "metadata_reference_only", "derived_features")
                or not isinstance(obj["description"], str)
                or not obj["description"].strip()
            ):
                raise ValueError("Candidate metadata is not verified payload identity")
            size = obj["provider_size_bytes"]
            if size is not None and (type(size) is not int or size < 0):
                raise ValueError("Invalid provider-listed candidate file size")
            if bool(parents) != (obj["layer"] == "derived_features"):
                raise ValueError("Candidate file layer differs from feature scope")
            if annotation and not any(
                PurePosixPath(f["path_in_repo"]).name == name
                and f["artifact_class"] == obj["layer"]
                and size in (None, f["size_bytes"])
                for f in existing[accession]["files"]
            ):
                raise ValueError("Candidate cannot override existing Hub object identity")
        if parents and (
            frozenset(parents) != DERIVATIVE_PARENTS
            or filenames != {f"{accession}_{parent}.csv.gz" for parent in parents}
        ):
            raise ValueError("Derivative source links differ from listed feature files")
        if bool(channels) != any(f["layer"] == "raw" for f in files):
            raise ValueError("Source-listed IDAT channels disagree with raw file classification")
        expected_rights = (
            ("existing_registered_scope", "existing_exact_releases_only")
            if annotation
            else ("not_qualified_by_this_review", "not_qualified_by_this_review")
        )
        expected_holds = (
            []
            if annotation
            else [
                "exact_payload_identity_unqualified",
                "exact_file_redistribution_basis_unqualified",
                "no_selected_release",
            ]
        )
        if (
            row["access_status"] != "public_source_listing"
            or (row["research_use_status"], row["redistribution_status"]) != expected_rights
            or row["hold_reasons"] != expected_holds
            or (not annotation and row["licence_evidence"] is not None)
            or (
                annotation
                and (
                    not isinstance(row["licence_evidence"], str)
                    or not row["licence_evidence"].strip()
                )
            )
        ):
            raise ValueError("Candidate access cannot clear source rights or selection holds")
        limits = row["scientific_limits"]
        if not isinstance(limits, list) or not limits:
            raise ValueError("Candidate requires explicit scientific limits")
        if not all(isinstance(v, str) and v.strip() for v in cast(list[Any], limits)):
            raise ValueError("Candidate requires explicit scientific limits")
    if frozenset(seen) != CANDIDATE_ACCESSIONS:
        raise ValueError("Candidate review must include the exact ten observed accessions")
    return review


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--candidate-review", type=Path)
    args = parser.parse_args()
    report = reconcile(args.root, load_json(args.snapshot))
    report["observation_sha256"] = _digest(args.snapshot.read_bytes())
    report["code_sha256"] = _digest(Path(__file__).read_bytes())
    if args.candidate_review is not None:
        raw_review = args.candidate_review.read_bytes()
        report["candidate_review"] = {
            "sha256": _digest(raw_review),
            "document": validate_candidate_review(json.loads(raw_review), report),
        }
    rendered = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
