"""Receive pinned Searchright metadata through the existing catalogue boundary.

This offline projection never fetches source URLs, resolves biological identity,
downloads molecular files, or admits a scientific analysis.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

from experiment_pipeline import (
    Record,
    canonical,
    digest,
    identifier,
    load,
    mapping,
    regular,
    require,
    sequence,
    sha,
    text,
)

SCHEMA = "org.searchright.dataset-collection.v1"
ROOT = Path(__file__).resolve().parents[1]
COLLECTION_PATH = "research/registries/searchright-collection.json"
MAX_EXPORT = 32 * 1024 * 1024
MAX_RELATED_IDENTIFIERS = 128
HUB_REPOSITORY = "edithatogo/rare-omics-atlas"
# The frozen publisher uses this historical GitHub name for the same repository.
PUBLISHER_SOURCE_REPOSITORY = "https://github.com/edithatogo/rare-omics-atlas"
PREFIX = "silver/catalogue/searchright"
OUTPUTS = (
    "source-export.json",
    "filter-profile.json",
    "collection-profile.json",
    "catalogue.jsonl",
    "sources.json",
    "accessions.json",
    "receipt.json",
)
PROFILE_FIELDS = {
    "schema_version",
    "profile_id",
    "collection_profile_id",
    "collection_manifest",
    "producer_revision",
    "taxonomy_ids",
    "organism_labels",
    "terms_any",
    "exclude_terms",
    "exclude_accessions",
}
RECORD_FIELDS = {
    "schema_version",
    "record_id",
    "source_receipt_id",
    "native_id",
    "kind",
    "identifiers",
    "title",
    "abstract_text",
    "authors",
    "container_title",
    "publication_year",
    "publication_date",
    "languages",
    "subjects",
    "urls",
    "provider_metadata",
}
METADATA_FIELDS = {
    "source",
    "accession",
    "taxonomy_ids",
    "rights_status",
    "file_availability",
    "related_identifiers",
    "related_identifiers_total",
    "related_identifiers_truncated",
    "version",
    "metadata_updated_at",
    "metadata_created_at",
    "entry_type",
    "assay_type",
    "organism_label",
    "reported_platform_ids",
    "reported_sample_count",
    "sample_count_unit",
    "source_query_translation",
    "assay_labels",
}
RECEIPT_FIELDS = (
    "schema_version",
    "receipt_id",
    "review_id",
    "run_id",
    "provider_id",
    "source_label",
    "strategy_id",
    "query_hash",
    "executed_at",
    "records_retrieved",
    "pages_retrieved",
    "execution_mode",
    "endpoint",
    "policy",
    "provider_version",
    "compiler_version",
    "result_digest",
    "cache_hits",
    "cache_writes",
    "warnings",
)
METADATA_BASIS = (
    "Reviewed project-authored factual dataset catalogue projection; source attribution and "
    "source-declared relationships retained. Underlying data rights remain unverified; "
    "no article abstracts, raw API responses, participant attributes or molecular files selected."
)


def label(value: object, limit: int = 4096) -> str:
    result = text(value)
    require(bool(result.strip()) and len(result) <= limit and "\x00" not in result, "invalid text")
    return result


def labels(value: object) -> list[str]:
    result = [label(item) for item in sequence(value)]
    require(len(result) == len(set(result)), "duplicate text value")
    return result


def count(value: object) -> int:
    require(type(value) is int and 0 <= value <= 100_000, "invalid count")
    return int(str(value))


def timestamp(value: object) -> str:
    result = label(value, 64)
    require(datetime.fromisoformat(result).utcoffset() is not None, "timestamp needs timezone")
    return result


def source_rows(value: object, collection: Record) -> tuple[list[Record], dict[str, Record]]:
    items = sequence(value)
    approved = [mapping(item) for item in sequence(collection["requests"])]
    expected = {label(item["request_id"]): item for item in approved}
    require(0 < len(items) == len(expected) == len(approved) <= 32, "invalid source inventory size")
    rows: list[Record] = []
    by_receipt: dict[str, Record] = {}
    requests: set[str] = set()
    for item in items:
        source = mapping(
            item,
            {
                "request_id",
                "provider_id",
                "source_label",
                "native_query",
                "request",
                "status",
                "receipt",
                "error_code",
            },
        )
        request_id = label(source["request_id"])
        require(
            request_id in expected and request_id not in requests,
            "unknown or duplicate source request",
        )
        requests.add(request_id)
        provider = label(source["provider_id"])
        source_label = label(source["source_label"])
        query = label(source["native_query"], 16_384)
        request = mapping(
            source["request"],
            {
                "review_id",
                "run_id",
                "strategy",
                "cursor",
                "page_size",
                "policy",
            },
        )
        strategy = mapping(
            request["strategy"],
            {
                "schema_version",
                "strategy_id",
                "dialect",
                "query",
                "warnings",
                "fidelity",
                "review_required",
                "loss_codes",
                "compilation_hash",
                "compiler_version",
            },
        )
        selected = expected[request_id]
        require(
            provider == selected["provider_id"]
            and source_label == selected["source_label"]
            and query == strategy["query"] == selected["native_query"]
            and request["policy"] == collection["policy"]
            and request["review_id"] == collection["profile_id"]
            and request["run_id"] == collection["collection_id"]
            and request["page_size"] == selected["page_size"]
            and request["cursor"] is None
            and strategy["strategy_id"] == request_id,
            "source request differs from reviewed collection",
        )
        require(
            strategy["schema_version"] == "org.searchright.compiled-strategy.v1"
            and strategy["dialect"] == {"custom": f"{provider}.native"}
            and strategy["fidelity"] == "exact"
            and strategy["review_required"] is False
            and strategy["loss_codes"] == [],
            "invalid native strategy declaration",
        )
        sha(strategy["compilation_hash"])
        for warning in sequence(strategy["warnings"]):
            warning = mapping(warning, {"code", "message", "review_required"})
            label(warning["code"])
            label(warning["message"])
            require(warning["review_required"] is False, "strategy warning requires review")
        status = source["status"]
        require(status in ("complete", "partial", "failed"), "unknown source status")
        error = source.get("error_code")
        require(
            error is None or re.fullmatch(r"[A-Za-z0-9_.:-]+", label(error, 128)) is not None,
            "invalid error code",
        )
        receipt: Record | None = None
        if status == "failed":
            require(
                source["receipt"] is None and error is not None, "failed source needs its error"
            )
        else:
            original = mapping(source["receipt"], set(RECEIPT_FIELDS))
            receipt = {key: original[key] for key in RECEIPT_FIELDS}
            require(
                receipt["schema_version"] == "org.searchright.source-receipt.v1"
                and receipt["provider_id"] == provider
                and receipt["source_label"] == source_label
                and receipt["review_id"] == request["review_id"]
                and receipt["run_id"] == request["run_id"]
                and receipt["strategy_id"] == strategy["strategy_id"]
                and receipt["compiler_version"] == strategy["compiler_version"]
                and receipt["policy"] == request["policy"],
                "source receipt binding mismatch",
            )
            receipt_id = label(receipt["receipt_id"])
            require(receipt_id not in by_receipt, "duplicate source receipt")
            for key in ("records_retrieved", "pages_retrieved", "cache_hits", "cache_writes"):
                count(receipt[key])
            sha(receipt["query_hash"])
            sha(receipt["result_digest"])
            timestamp(receipt["executed_at"])
            labels(receipt["warnings"])
            label(receipt["execution_mode"])
            label(receipt["provider_version"])
            if receipt["endpoint"] is not None:
                label(receipt["endpoint"])
            require(error is None, "successful source has an error")
        row: Record = {
            "request_id": request_id,
            "provider_id": provider,
            "source_label": source_label,
            "native_query": query,
            "status": status,
            "error_code": error,
            "request": {
                "review_id": label(request["review_id"]),
                "run_id": label(request["run_id"]),
                "strategy_id": label(strategy["strategy_id"]),
                "compilation_hash": label(strategy["compilation_hash"]),
                "compiler_version": label(strategy["compiler_version"]),
                "page_size": count(request["page_size"]),
                "policy": mapping(request["policy"]),
            },
            "receipt": receipt,
        }
        rows.append(row)
        if receipt is not None:
            by_receipt[label(receipt["receipt_id"])] = row
    return rows, by_receipt


def project(record: Record, source: Record, profile: Record) -> Record:
    mapping(record, RECORD_FIELDS)
    require(
        record["schema_version"] == "org.searchright.bibliographic-record.v1",
        "unsupported bibliographic record schema",
    )
    metadata = mapping(record["provider_metadata"])
    require(metadata.keys() <= METADATA_FIELDS, "unexpected provider metadata in public export")
    require(
        record["abstract_text"] is None
        and record["authors"] == []
        and record["container_title"] is None
        and record["languages"] == []
        and record["publication_year"] is None
        and record["publication_date"] is None,
        "unsupported descriptive or personal fields in public export",
    )
    identifiers = mapping(
        record["identifiers"],
        {
            "doi",
            "pmid",
            "pmcid",
            "trial_registration",
            "openalex",
            "isbn",
            "other",
        },
    )
    require(
        all(
            identifiers[key] is None
            for key in ("pmid", "pmcid", "trial_registration", "openalex", "isbn")
        ),
        "publication identifiers must remain explicit dataset relationships",
    )
    if identifiers["doi"] is not None:
        label(identifiers["doi"])
    other_identifiers = mapping(identifiers["other"])
    require(len(other_identifiers) <= 8, "too many native identifiers")
    for key, value in other_identifiers.items():
        label(key)
        label(value)
    if record["kind"] != "dataset":
        label(mapping(record["kind"], {"other"})["other"])
    namespace = label(metadata["source"])
    accession = label(metadata["accession"])
    require(
        record["native_id"] == accession
        and (source["provider_id"] == "omicsdi" or source["provider_id"] == namespace),
        "dataset native identity or source namespace differs",
    )
    if source["provider_id"] == "datacite":
        require(identifiers["doi"] == accession, "DataCite DOI differs from dataset identity")
    title = label(record["title"], 16_384)
    subjects = labels(record.get("subjects", []))
    assay_labels = [label(item) for item in sequence(metadata.get("assay_labels", []))]
    require(len(assay_labels) <= 32, "too many source assay labels")
    taxids = labels(metadata["taxonomy_ids"])
    require(all(re.fullmatch(r"[1-9][0-9]*", taxid) for taxid in taxids), "invalid taxonomy ID")
    require(
        metadata["rights_status"] == metadata["file_availability"] == "unverified",
        "discovery metadata cannot supply file or rights clearance",
    )
    relations = [
        {
            key: label(mapping(item, {"relation_type", "identifier_type", "identifier"})[key])
            for key in ("relation_type", "identifier_type", "identifier")
        }
        for item in sequence(metadata.get("related_identifiers", []))
    ]
    relationship_metadata: Record = {}
    has_total = "related_identifiers_total" in metadata
    has_truncated = "related_identifiers_truncated" in metadata
    require(has_total == has_truncated, "incomplete relationship projection markers")
    if has_total:
        require(
            source["provider_id"] == "datacite",
            "relationship projection markers require DataCite",
        )
        require("related_identifiers" in metadata, "relationship projection list is absent")
        total_value = metadata["related_identifiers_total"]
        truncated = metadata["related_identifiers_truncated"]
        require(
            type(total_value) is int and 0 <= total_value <= 18_446_744_073_709_551_615,
            "invalid related identifier total",
        )
        total = int(str(total_value))
        require(type(truncated) is bool, "invalid relationship truncation marker")
        require(
            len(relations) == min(total, MAX_RELATED_IDENTIFIERS)
            and truncated == (total > len(relations)),
            "relationship projection markers differ from retained identifiers",
        )
        relationship_metadata = {
            "related_identifiers_total": total,
            "related_identifiers_truncated": truncated,
        }
    version = metadata.get("version")
    require(version is None or bool(label(version)), "invalid source version")
    source_metadata: Record = dict(relationship_metadata)
    for field in (
        "metadata_updated_at",
        "metadata_created_at",
        "entry_type",
        "assay_type",
        "organism_label",
        "reported_platform_ids",
        "source_query_translation",
    ):
        if field in metadata:
            value = text(metadata[field])
            require(len(value) <= 16_384 and "\x00" not in value, "invalid source metadata")
            source_metadata[field] = value
    if "reported_sample_count" in metadata:
        value = metadata["reported_sample_count"]
        require(type(value) is int and int(str(value)) >= 0, "invalid source sample count")
        require(metadata.get("sample_count_unit") == "source_samples", "invalid sample count unit")
        source_metadata["reported_sample_count"] = value
        source_metadata["sample_count_unit"] = "source_samples"
    else:
        require("sample_count_unit" not in metadata, "sample count unit without count")
    search_text = " ".join(
        [title, *subjects, *assay_labels, text(source_metadata.get("assay_type", ""))]
    ).casefold()
    terms = labels(profile["terms_any"])
    matches = [term for term in terms if term.casefold() in search_text]
    reasons: list[str] = []
    if record["kind"] != "dataset":
        reasons.append("not_a_dataset_record")
    if accession in labels(profile["exclude_accessions"]):
        reasons.append("excluded_accession")
    if terms and not matches:
        reasons.append("required_text_not_found")
    if any(term.casefold() in search_text for term in labels(profile["exclude_terms"])):
        reasons.append("excluded_text_found")
    wanted_taxids = set(labels(profile["taxonomy_ids"]))
    wanted_organisms = {value.casefold() for value in labels(profile["organism_labels"])}
    organism = text(source_metadata.get("organism_label", "")).strip().casefold()
    matched_taxid = bool(wanted_taxids.intersection(taxids))
    matched_organism = organism in wanted_organisms
    matched_taxonomy = matched_taxid or matched_organism
    constrained_taxonomy = bool(wanted_taxids or wanted_organisms)
    if constrained_taxonomy and (taxids or organism) and not matched_taxonomy:
        reasons.append("taxonomy_outside_profile")
    excluded = bool(reasons)
    if (
        wanted_taxids
        and wanted_organisms
        and taxids
        and organism
        and matched_taxid != matched_organism
    ):
        reasons.append("taxonomy_assertions_disagree")
    if constrained_taxonomy and not taxids and not organism:
        reasons.append("taxonomy_unreported")
    if source["status"] != "complete":
        reasons.append("source_incomplete")
    status = "excluded" if excluded else "held" if reasons else "candidate"
    return {
        "record_id": label(record["record_id"]),
        "source_receipt_id": label(record["source_receipt_id"]),
        "request_id": source["request_id"],
        "provider_id": source["provider_id"],
        "native_id": label(record["native_id"]),
        "kind": record["kind"],
        "source": namespace,
        "accession": accession,
        "title": title,
        "subjects": subjects,
        "assay_labels": assay_labels,
        "taxonomy_ids": taxids,
        "urls": labels(record.get("urls", [])),
        "related_identifiers": relations,
        "source_metadata": source_metadata,
        "version": version,
        "relationship_status": (
            "source_reported_incomplete_unverified"
            if relationship_metadata.get("related_identifiers_truncated") is True
            else "source_reported_unverified"
        ),
        "rights_status": "unverified",
        "file_availability": "unverified",
        "selection": status,
        "reasons": reasons,
        "matched_terms": matches,
        "scientific_admission": False,
    }


def resolve_registration_reference(
    reference: Record, reviewed: Record, disposition: Record, registration: Record
) -> Record:
    """Resolve references against one existing reviewed registration, without side effects."""
    result: Record = {
        "decision": "held",
        "reason": "review_identity_incomplete",
        "registration": None,
        "provider_revision": reviewed.get("version"),
        "provider_revision_kind": reviewed.get("revision_kind", "provider_version"),
        "aliases": [],
        "canonical_identity": None,
        "reference_kind": reference.get("kind"),
        "rights_registry_pointer": disposition.get("rights_registry_pointer"),
        "observation_identity": None,
        "acquisition_authorised": False,
        "scientific_admission": False,
    }
    try:
        provider = label(reviewed["provider_id"])
        accession = label(reviewed["accession"])
        version = label(reviewed["version"])
        url = label(reviewed["source_url"])
        aliases = labels(reviewed["aliases"])
        result["aliases"] = aliases
        if result["provider_revision_kind"] not in ("provider_version", "source_last_update_date"):
            return result
        kind = reference.get("kind")
        matches = False
        if kind == "accession":
            matches = reference.get("value") in [accession, *aliases]
        elif kind == "provider_url":
            matches = reference.get("value") == url
        elif kind == "searchright":
            observation = mapping(reference["observation"])
            result["observation_identity"] = [
                label(observation["source_receipt_id"]),
                label(observation["record_id"]),
            ]
            revision = observation.get("version")
            if result["provider_revision_kind"] == "source_last_update_date":
                revision = mapping(observation.get("source_metadata", {})).get(
                    "metadata_updated_at"
                )
            matches = (
                observation.get("source") == provider
                and observation.get("accession") == accession
                and revision == version
                and observation.get("selection") == "candidate"
                and observation.get("rights_status") == "unverified"
                and observation.get("file_availability") == "unverified"
                and observation.get("scientific_admission") is False
            )
        if not matches:
            result["reason"] = "reference_not_exactly_reviewed"
            return result
        originals = mapping(disposition["originals"])
        if (
            disposition.get("accession") != accession
            or disposition.get("source_url") != url
            or re.fullmatch(
                r"/datasets/(0|[1-9][0-9]*)", str(disposition.get("rights_registry_pointer"))
            )
            is None
            or originals.get("selection") != "registered_publish"
            or originals.get("release_id") != registration.get("id")
            or registration.get("mode") != "publish"
        ):
            result["reason"] = "existing_reviewed_selection_unavailable"
            return result
        identifier(registration["id"])
        label(registration["manifest"])
        sha(registration["manifest_sha256"])
    except (ValueError, KeyError, TypeError):
        return result
    result.update(
        decision="existing_registration",
        reason="reviewed_identity_and_manifest_registration_match",
        registration=dict(registration),
        canonical_identity=[provider, accession, result["provider_revision_kind"], version],
    )
    return result


def _one_accession(rows: object, accession: str, key: str = "accession") -> Record:
    selected = [mapping(row) for row in sequence(rows) if mapping(row).get(key) == accession]
    require(len(selected) == 1, "reviewed identity absent or ambiguous")
    return selected[0]


def resolve_registered_rare_disease_reference(
    reference: Record,
    accession: str,
    evidence_sha256: str,
    *,
    repository_root: Path = ROOT,
) -> Record:
    """Replay the existing reviewed processed rare-disease registration, metadata only.

    This first adapter is bounded to the previously reviewed processed-source
    qualification. A different source family needs its own reviewed adapter.
    Provider URLs are reference strings, never fetch destinations.
    """
    root = repository_root
    require(re.fullmatch(r"GSE[1-9][0-9]*", accession) is not None, "unsupported accession")
    dispositions, disposition_raw = load(
        regular(root, "research/experiments/source-dispositions.json")
    )
    disposition = _one_accession(dispositions["datasets"], accession)
    originals = mapping(disposition["originals"])
    evidence_path = "research/qualification/processed-source-qualification-2026-12-10.json"
    require(
        originals.get("qualification_evidence") == evidence_path
        and originals.get("selection") == "registered_publish",
        "source is outside the reviewed processed selection",
    )
    evidence, evidence_raw = load(regular(root, evidence_path))
    require(digest(evidence_raw) == sha(evidence_sha256), "source review digest differs")
    require(
        evidence.get("scientific_admission") is False
        and evidence.get("candidate_release_id") == originals.get("release_id"),
        "review scope or release differs",
    )
    rights_pin = mapping(dispositions["rights_registry"])
    rights, rights_raw = load(regular(root, "research/registries/dataset-rights.json"))
    require(
        rights_pin.get("path") == "research/registries/dataset-rights.json"
        and digest(rights_raw) == sha(rights_pin["sha256"]),
        "rights registry pin differs",
    )
    rights_row = _one_accession(rights["datasets"], accession)
    rights_rows = [mapping(row) for row in sequence(rights["datasets"])]
    require(
        disposition.get("rights_registry_pointer") == f"/datasets/{rights_rows.index(rights_row)}"
        and rights_row.get("source_url") == disposition.get("source_url")
        and rights_row.get("source_specific_prohibition_found") is False,
        "reviewed rights identity differs",
    )
    series = _one_accession(evidence["source_series_receipts"], accession)
    facts = mapping(series["factual_projection"])
    require(
        series.get("status") == 200 and facts.get("Series_geo_accession") == [accession],
        "provider record differs",
    )
    versions = labels(facts["Series_last_update_date"])
    require(len(versions) == 1, "provider record edition is ambiguous")
    reviewed: Record = {
        "provider_id": "geo",
        "accession": accession,
        "version": versions[0],
        "revision_kind": "source_last_update_date",
        "source_url": rights_row["source_url"],
        "aliases": [],
    }
    pipeline, pipeline_raw = load(regular(root, "research/experiments/pipeline.json"))
    registration = _one_accession(
        pipeline["input_releases"], label(originals["release_id"]), key="id"
    )
    result = resolve_registration_reference(reference, reviewed, disposition, registration)
    result["file_selection"] = []
    if result["decision"] != "existing_registration":
        return result
    manifest, manifest_raw = load(regular(root, text(registration["manifest"])))
    require(
        digest(manifest_raw) == sha(registration["manifest_sha256"])
        and manifest.get("release_id") == registration.get("id"),
        "existing manifest identity differs",
    )
    selected = [
        mapping(row)
        for row in sequence(manifest["objects"])
        if mapping(row).get("source_record") == accession
    ]
    received = [
        mapping(row)
        for row in sequence(evidence["objects"])
        if mapping(row).get("accession") == accession
    ]
    received_by_url = {label(row["source_url"]): row for row in received}
    require(
        len(selected)
        == len(received)
        == len(received_by_url)
        == originals.get("selected_original_files")
        and bool(selected)
        and {label(row["source_url"]) for row in selected} == received_by_url.keys(),
        "selected file inventory differs",
    )
    file_selection: list[Record] = []
    for item in selected:
        source = received_by_url[label(item["source_url"])]
        size = item["size_bytes"]
        checksum = sha(item["sha256"])
        require(
            item.get("kind") == "external_source"
            and type(size) is int
            and size > 0
            and source.get("size_bytes") == size
            and source.get("sha256") == checksum
            and source.get("status") == "acquired_exact_original"
            and source.get("scientific_admission") is False
            and bool(label(item["redistribution_basis"])),
            "selected original differs from reviewed receiving",
        )
        file_selection.append(
            {
                "path_in_repo": item["path_in_repo"],
                "size_bytes": size,
                "sha256": checksum,
                "source_record": accession,
                "source_url": item["source_url"],
            }
        )
    require(
        len({label(item["path_in_repo"]) for item in file_selection}) == len(file_selection)
        and sum(int(str(item["size_bytes"])) for item in file_selection)
        == originals.get("selected_original_bytes"),
        "selected file count or bytes differs",
    )
    result.update(
        file_selection=file_selection,
        provider_record_sha256=sha(series["sha256"]),
        source_evidence_sha256=evidence_sha256,
        rights_registry_sha256=digest(rights_raw),
        source_dispositions_sha256=digest(disposition_raw),
        pipeline_sha256=digest(pipeline_raw),
    )
    return result


RV_A1_ACCESSION = "GSE191274"
RV_A1_PROVIDER_URL = "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191274"
RV_A1_EVIDENCE_SHA256 = "e73c8276d51dd65ad5cc31dd1e8665b230a4768d53c6edcdec053a604f534060"
RV_A1_RIGHTS_POINTER = "/datasets/5"
RV_A1_REGISTRATION_ID = "2026-12-10-rare-disease-processed-originals"
RV_A1_MANIFEST_SHA256 = "e73e7f922cdaad478531cbc2f75a6910ea2aa5e83302d45f0a31110b17d72540"
RV_A1_EDITION = "Jun 28 2022"
RV_A1_FILE_BYTES = 4175499
RV_A1_FILE_SHA256 = "932a632462eb9eb1b68c3e072f3f51165a760396f7c03996751e0cae1c042caf"
RV_A1_SYNTHETIC_FIXTURE_NOTE = (
    "Searchright-shaped matching and mismatched observations are invented synthetic fixtures, "
    "not newly received producer observations."
)


def _write_canonical_atomic(output_path: Path, payload: bytes) -> None:
    require(not output_path.is_symlink(), "output path cannot be a symlink")
    target = output_path.absolute()
    require(target.resolve() == target, "linked or aliased output path")
    require(not target.exists() or target.is_file(), "output path is not a regular file")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=target.parent, prefix=f".{target.name}.", suffix=".tmp", delete=False
    ) as handle:
        tmp_path = Path(handle.name)
        try:
            handle.write(payload)
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp_path, target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def _require_canary_match(result: Record, label_name: str) -> tuple[Record, list[Record]]:
    require(result["decision"] == "existing_registration", f"{label_name} did not match")
    registration = mapping(result["registration"])
    files = sequence(result["file_selection"])
    require(
        result["provider_revision"] == RV_A1_EDITION
        and result["provider_revision_kind"] == "source_last_update_date"
        and result["rights_registry_pointer"] == RV_A1_RIGHTS_POINTER
        and registration["id"] == RV_A1_REGISTRATION_ID
        and registration["manifest_sha256"] == RV_A1_MANIFEST_SHA256
        and len(files) == 1
        and result["acquisition_authorised"] is False
        and result["scientific_admission"] is False,
        f"{label_name} violated reviewed registration invariants",
    )
    selected = mapping(files[0])
    require(
        selected["size_bytes"] == RV_A1_FILE_BYTES and selected["sha256"] == RV_A1_FILE_SHA256,
        f"{label_name} selected unexpected file metadata",
    )
    return registration, [selected]


def _require_canary_held(result: Record, label_name: str) -> None:
    require(
        result["decision"] == "held"
        and result["registration"] is None
        and result["file_selection"] == []
        and result["acquisition_authorised"] is False
        and result["scientific_admission"] is False,
        f"{label_name} was not held cleanly",
    )


def run_rv_a1_canary(
    source_revision: str,
    output_path: Path | None = None,
    *,
    repository_root: Path = ROOT,
) -> Record:
    """Execute the bounded read-only RV-A1 replay canary and return its canonical receipt."""
    revision = sha(source_revision, 40)
    by_accession = resolve_registered_rare_disease_reference(
        {"kind": "accession", "value": RV_A1_ACCESSION},
        RV_A1_ACCESSION,
        RV_A1_EVIDENCE_SHA256,
        repository_root=repository_root,
    )
    by_url = resolve_registered_rare_disease_reference(
        {"kind": "provider_url", "value": RV_A1_PROVIDER_URL},
        RV_A1_ACCESSION,
        RV_A1_EVIDENCE_SHA256,
        repository_root=repository_root,
    )
    reg_accession, files_accession = _require_canary_match(by_accession, "manual_accession")
    reg_url, files_url = _require_canary_match(by_url, "provider_url")
    require(
        reg_accession == reg_url
        and files_accession == files_url
        and by_accession["canonical_identity"] == by_url["canonical_identity"],
        "manual accession and provider URL did not converge",
    )

    matching_observation: Record = {
        "source": "geo",
        "accession": RV_A1_ACCESSION,
        "version": None,
        "source_metadata": {"metadata_updated_at": RV_A1_EDITION},
        "source_receipt_id": "invented-source-receipt",
        "record_id": "invented-observation",
        "selection": "candidate",
        "rights_status": "unverified",
        "file_availability": "unverified",
        "scientific_admission": False,
    }
    by_searchright_match = resolve_registered_rare_disease_reference(
        {"kind": "searchright", "observation": matching_observation},
        RV_A1_ACCESSION,
        RV_A1_EVIDENCE_SHA256,
        repository_root=repository_root,
    )
    reg_sr, files_sr = _require_canary_match(by_searchright_match, "searchright_matching")
    require(
        reg_sr == reg_accession
        and files_sr == files_accession
        and by_searchright_match["canonical_identity"] == by_accession["canonical_identity"],
        "matching synthetic Searchright fixture did not converge",
    )

    mismatched_observation: Record = {
        **matching_observation,
        "source_metadata": {"metadata_updated_at": "different edition"},
    }
    by_searchright_mismatch = resolve_registered_rare_disease_reference(
        {"kind": "searchright", "observation": mismatched_observation},
        RV_A1_ACCESSION,
        RV_A1_EVIDENCE_SHA256,
        repository_root=repository_root,
    )
    _require_canary_held(by_searchright_mismatch, "searchright_mismatched")

    unknown_url = resolve_registered_rare_disease_reference(
        {"kind": "provider_url", "value": "https://example.invalid"},
        RV_A1_ACCESSION,
        RV_A1_EVIDENCE_SHA256,
        repository_root=repository_root,
    )
    _require_canary_held(unknown_url, "unknown_url")

    try:
        resolve_registered_rare_disease_reference(
            {"kind": "accession", "value": RV_A1_ACCESSION},
            RV_A1_ACCESSION,
            "f" * 64,
            repository_root=repository_root,
        )
    except ValueError as exc:
        tampered_reason = str(exc)
    else:
        raise ValueError("tampered evidence digest was not rejected")

    receipt: Record = {
        "schema_version": 1,
        "record_type": "rv_a1_canary_receipt",
        "status": "rv_a1_canary_verified",
        "source_revision": revision,
        "accession": RV_A1_ACCESSION,
        "provider_url": RV_A1_PROVIDER_URL,
        "evidence_sha256": RV_A1_EVIDENCE_SHA256,
        "rights_registry_pointer": RV_A1_RIGHTS_POINTER,
        "registration_id": RV_A1_REGISTRATION_ID,
        "manifest_sha256": RV_A1_MANIFEST_SHA256,
        "selected_file_bytes": RV_A1_FILE_BYTES,
        "selected_file_sha256": RV_A1_FILE_SHA256,
        "synthetic_fixture_note": RV_A1_SYNTHETIC_FIXTURE_NOTE,
        "checks": {
            "manual_accession": {
                "decision": by_accession["decision"],
                "reason": by_accession["reason"],
                "canonical_identity": by_accession["canonical_identity"],
                "rights_registry_pointer": by_accession["rights_registry_pointer"],
                "registration_id": reg_accession["id"],
                "selected_file_count": len(files_accession),
                "acquisition_authorised": by_accession["acquisition_authorised"],
                "scientific_admission": by_accession["scientific_admission"],
            },
            "provider_url": {
                "decision": by_url["decision"],
                "reason": by_url["reason"],
                "canonical_identity": by_url["canonical_identity"],
                "rights_registry_pointer": by_url["rights_registry_pointer"],
                "registration_id": reg_url["id"],
                "selected_file_count": len(files_url),
                "acquisition_authorised": by_url["acquisition_authorised"],
                "scientific_admission": by_url["scientific_admission"],
            },
            "searchright_matching": {
                "synthetic_fixture": True,
                "not_newly_received_producer_observation": True,
                "decision": by_searchright_match["decision"],
                "reason": by_searchright_match["reason"],
                "canonical_identity": by_searchright_match["canonical_identity"],
                "observation_identity": by_searchright_match["observation_identity"],
                "registration_id": reg_sr["id"],
                "selected_file_count": len(files_sr),
                "acquisition_authorised": by_searchright_match["acquisition_authorised"],
                "scientific_admission": by_searchright_match["scientific_admission"],
            },
            "searchright_mismatched": {
                "synthetic_fixture": True,
                "not_newly_received_producer_observation": True,
                "decision": by_searchright_mismatch["decision"],
                "reason": by_searchright_mismatch["reason"],
                "registration": by_searchright_mismatch["registration"],
                "selected_file_count": len(sequence(by_searchright_mismatch["file_selection"])),
                "acquisition_authorised": by_searchright_mismatch["acquisition_authorised"],
                "scientific_admission": by_searchright_mismatch["scientific_admission"],
            },
            "unknown_url": {
                "decision": unknown_url["decision"],
                "reason": unknown_url["reason"],
                "registration": unknown_url["registration"],
                "selected_file_count": len(sequence(unknown_url["file_selection"])),
                "acquisition_authorised": unknown_url["acquisition_authorised"],
                "scientific_admission": unknown_url["scientific_admission"],
            },
            "tampered_evidence_sha256": {
                "rejected": True,
                "error_type": "ValueError",
                "reason": tampered_reason,
            },
        },
        "acquisition_authorised": False,
        "publication": False,
        "scientific_admission": False,
    }
    if output_path is not None:
        _write_canonical_atomic(output_path, canonical(receipt) + b"\n")
    return receipt


def receive(
    export_path: Path,
    export_sha256: str,
    producer_revision: str,
    profile_path: Path,
    source_revision: str,
    output_dir: Path,
    *,
    repository_root: Path | None = None,
) -> Record:
    """Validate one exact export and write or replay a fixed metadata snapshot."""
    export, raw = load(export_path, max_bytes=MAX_EXPORT)
    mapping(
        export,
        {
            "schema_version",
            "collection_id",
            "profile_id",
            "producer_revision",
            "generated_at",
            "scientific_admission",
            "sources",
            "records",
        },
    )
    require(digest(raw) == sha(export_sha256), "export SHA-256 mismatch")
    require(
        export["schema_version"] == SCHEMA
        and export["scientific_admission"] is False
        and export["producer_revision"] == sha(producer_revision, 40),
        "export schema, admission or producer revision differs",
    )
    profile, profile_raw = load(profile_path)
    mapping(profile, PROFILE_FIELDS)
    require(
        type(profile["schema_version"]) is int and profile["schema_version"] == 1,
        "invalid profile schema",
    )
    profile_id = identifier(profile["profile_id"])
    require(
        profile["producer_revision"] == producer_revision
        and profile["collection_manifest"] == COLLECTION_PATH,
        "producer revision or collection path differs from reviewed profile",
    )
    require(
        export["profile_id"] == label(profile["collection_profile_id"]),
        "collection profile differs",
    )
    for field in (
        "taxonomy_ids",
        "organism_labels",
        "terms_any",
        "exclude_terms",
        "exclude_accessions",
    ):
        labels(profile[field])
    require(
        all(re.fullmatch(r"[1-9][0-9]*", item) for item in labels(profile["taxonomy_ids"])),
        "invalid profile taxonomy ID",
    )
    collection, collection_raw = load(regular(repository_root or ROOT, COLLECTION_PATH))
    require(
        collection["schema_version"] == "org.searchright.dataset-collection-manifest.v1"
        and collection["profile_id"] == export["profile_id"]
        and collection["collection_id"] == export["collection_id"],
        "collection identity differs from reviewed manifest",
    )
    sources, receipts = source_rows(export["sources"], collection)
    records = sequence(export["records"])
    require(len(records) <= 10_000, "record inventory exceeds limit")
    rows: list[Record] = []
    seen: set[tuple[str, str]] = set()
    received: Counter[str] = Counter()
    for value in records:
        record = mapping(value)
        receipt_id = label(record["source_receipt_id"])
        identity = (receipt_id, label(record["record_id"]))
        require(
            receipt_id in receipts and identity not in seen,
            "unknown receipt or duplicate observation",
        )
        seen.add(identity)
        received[receipt_id] += 1
        rows.append(project(record, receipts[receipt_id], profile))
    for receipt_id, source in receipts.items():
        require(
            received[receipt_id] == mapping(source["receipt"])["records_retrieved"],
            "incomplete exported source inventory",
        )
    rows.sort(key=lambda row: (text(row["source_receipt_id"]), text(row["record_id"])))
    pins: Record = {
        "export_sha256": export_sha256,
        "producer_repository": "edithatogo/searchright",
        "producer_revision": producer_revision,
        "receiver_repository": "edithatogo/rare-venomics",
        "source_revision": sha(source_revision, 40),
        "receiver_sha256": digest(Path(__file__).read_bytes()),
        "profile_sha256": digest(profile_raw),
        "collection_manifest_sha256": digest(collection_raw),
    }
    snapshot = digest(canonical(pins))
    candidates = [row for row in rows if row["selection"] == "candidate"]
    accession_sets = {"geo": set[str](), "pride": set[str]()}
    for row in candidates:
        namespace = text(row["source"]).casefold()
        accession = text(row["accession"])
        pattern = {"geo": r"GSE[1-9][0-9]*", "pride": r"PXD[0-9]{6,}"}.get(namespace)
        if pattern is not None and re.fullmatch(pattern, accession):
            accession_sets[namespace].add(accession)
    statuses = Counter(text(row["selection"]) for row in rows)
    source_statuses = Counter(text(row["status"]) for row in sources)
    receipt: Record = {
        "schema_version": 1,
        "status": "received"
        if source_statuses["complete"] == len(sources)
        else "received_with_source_holds",
        "snapshot_id": snapshot,
        "profile_id": profile_id,
        "collection_id": label(export["collection_id"]),
        "collection_profile_id": export["profile_id"],
        "generated_at": timestamp(export["generated_at"]),
        "pins": pins,
        "source_counts": {
            status: source_statuses[status] for status in ("complete", "partial", "failed")
        },
        "observation_count": len(rows),
        "selection_counts": {
            status: statuses[status] for status in ("candidate", "held", "excluded")
        },
        "distinct_source_accessions": len(
            {(text(row["source"]), text(row["accession"])) for row in rows}
        ),
        "independent_participant_count": None,
        "scientific_admission": False,
        "payload_acquisition": False,
        "publication": False,
    }
    accessions: Record = {
        "schema_version": 1,
        "purpose": "source_metadata_enrichment_only",
        "geo": sorted(accession_sets["geo"]),
        "pride": sorted(accession_sets["pride"]),
        "scientific_admission": False,
    }
    payloads = {
        "source-export.json": raw,
        "filter-profile.json": profile_raw,
        "collection-profile.json": collection_raw,
        "catalogue.jsonl": b"".join(canonical(row) + b"\n" for row in rows),
        "sources.json": canonical({"schema_version": 1, "sources": sources}) + b"\n",
        "accessions.json": canonical(accessions) + b"\n",
        "receipt.json": canonical(receipt) + b"\n",
    }
    prefix = f"{PREFIX}/{profile_id}/{snapshot}"
    manifest: Record = {
        "schema_version": 1,
        "repo_id": HUB_REPOSITORY,
        "release_id": f"searchright-{snapshot[:48]}",
        "source_repository": PUBLISHER_SOURCE_REPOSITORY,
        "scientific_admission": False,
        "objects": [
            {
                "kind": "metadata",
                "source_path": name,
                "path_in_repo": f"{prefix}/{name}",
                "size_bytes": len(payloads[name]),
                "sha256": digest(payloads[name]),
                "redistribution_basis": METADATA_BASIS,
            }
            for name in OUTPUTS
        ],
    }
    payloads["manifest.json"] = canonical(manifest) + b"\n"
    require(output_dir.resolve() == output_dir.absolute(), "linked or aliased output directory")
    if output_dir.exists():
        require(
            output_dir.is_dir() and {path.name for path in output_dir.iterdir()} == payloads.keys(),
            "output inventory differs",
        )
        for name, content in payloads.items():
            path = output_dir / name
            require(
                not path.is_symlink() and path.is_file() and path.read_bytes() == content,
                "existing snapshot differs",
            )
    else:
        output_dir.mkdir(parents=True)
        for name, content in payloads.items():
            (output_dir / name).write_bytes(content)
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rv-a1-canary", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--export", type=Path)
    parser.add_argument("--export-sha256")
    parser.add_argument("--producer-revision")
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--source-revision")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(argv)
    if args.rv_a1_canary:
        receive_args = (
            args.export,
            args.export_sha256,
            args.producer_revision,
            args.profile,
            args.output_dir,
        )
        try:
            require(
                all(value is None for value in receive_args),
                "--rv-a1-canary cannot be combined with receive flags",
            )
            source_revision = args.source_revision
            output_path = args.output
            if source_revision is None or output_path is None:
                raise ValueError("--source-revision and --output are required for --rv-a1-canary")
            receipt = run_rv_a1_canary(source_revision, output_path, repository_root=ROOT)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(json.dumps({"status": "rejected", "reason": str(exc)}))
            return 2
        print(json.dumps(receipt, sort_keys=True))
        return 0
    if args.output is not None:
        parser.error("--output is only valid with --rv-a1-canary")
    missing = [
        flag
        for flag, value in (
            ("--export", args.export),
            ("--export-sha256", args.export_sha256),
            ("--producer-revision", args.producer_revision),
            ("--profile", args.profile),
            ("--source-revision", args.source_revision),
            ("--output-dir", args.output_dir),
        )
        if value is None
    ]
    if missing:
        parser.error(f"the following arguments are required: {', '.join(missing)}")
    try:
        receipt = receive(
            args.export,
            args.export_sha256,
            args.producer_revision,
            args.profile,
            args.source_revision,
            args.output_dir,
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "rejected", "reason": str(exc)}))
        return 2
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
