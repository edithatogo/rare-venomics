"""Synthetic-only Phenopackets v2 receiving projection, not clinical admission."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Phenotype:
    source_key: str
    subject_id: str | None
    hpo_id: str | None
    assertion: str
    origin: str
    exact_mapping: bool


@dataclass(frozen=True)
class Specimen:
    source_key: str
    specimen_id: str | None
    subject_id: str | None
    linked: bool


def _synthetic_id(value: str) -> bool:
    return re.fullmatch(r"synthetic-[A-Za-z0-9_-]{1,100}", value) is not None


def project_phenopacket(
    phenotypes: Sequence[Phenotype],
    specimens: Sequence[Specimen],
    *,
    subject_id: str,
    created: datetime,
    active_hpo_terms: Mapping[str, str],
    terms_sha256: str,
    hpo_release: str,
) -> dict[str, object]:
    """Project reviewed synthetic declarations; never turn HPOA into observations.

    The caller supplies a complete reviewed active-term subset from a pinned
    HPO release, separate source evidence, and declared subject/specimen links.
    The digest binds the exact supplied term table, not the entire ontology.
    No ontology lookup, schema certification, genomic interpretation, clinical
    identity verification, specimen inference or analysis is performed.
    """
    if not _synthetic_id(subject_id) or created.utcoffset() != timedelta(0):
        raise ValueError("synthetic subject and explicit UTC creation time required")
    terms = dict(active_hpo_terms)
    digest = hashlib.sha256(
        json.dumps(terms, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    ).hexdigest()
    if not hpo_release.strip() or not terms or digest != terms_sha256:
        raise ValueError("pinned active HPO subset required")
    if any(re.fullmatch(r"HP:[0-9]{7}", k) is None or not v.strip() for k, v in terms.items()):
        raise ValueError("invalid HPO subset entry")
    keys = [row.source_key for row in (*phenotypes, *specimens)]
    if len(keys) != len(set(keys)) or not all(_synthetic_id(key) for key in keys):
        raise ValueError("invalid or duplicate source evidence key")
    for row in (*phenotypes, *specimens):
        if row.subject_id is not None and not _synthetic_id(row.subject_id):
            raise ValueError("non-synthetic declared subject")
    ids = [row.specimen_id for row in specimens if row.specimen_id is not None]
    if len(ids) != len(set(ids)) or not all(_synthetic_id(key) for key in ids):
        raise ValueError("invalid or duplicate physical specimen declaration")

    observations: dict[str, set[str]] = {}
    dispositions: list[tuple[Phenotype, str]] = []
    for row in phenotypes:
        if row.origin != "individual":
            status = "not_individual_evidence"
        elif row.subject_id != subject_id:
            status = "subject_unresolved"
        elif row.assertion not in {"present", "excluded"}:
            status = "assertion_unresolved"
        elif not row.exact_mapping or row.hpo_id is None or row.hpo_id not in terms:
            status = "mapping_unresolved"
        else:
            observations.setdefault(row.hpo_id, set()).add(row.assertion)
            status = "candidate"
        dispositions.append((row, status))
    features = [
        {"type": {"id": term, "label": terms[term]}, "excluded": assertions == {"excluded"}}
        for term, assertions in sorted(observations.items())
        if len(assertions) == 1
    ]
    phenotype_audit = [
        {
            "source_key": row.source_key,
            "hpo_id": row.hpo_id,
            "origin": row.origin,
            "assertion": row.assertion,
            "status": (
                "conflicting_assertions"
                if status == "candidate" and len(observations[row.hpo_id or ""]) > 1
                else status
            ),
        }
        for row, status in dispositions
    ]
    biosamples: list[dict[str, str]] = []
    specimen_audit: list[dict[str, str | None]] = []
    for row in specimens:
        status = "specimen_link_unresolved"
        if row.linked and row.subject_id == subject_id and row.specimen_id is not None:
            biosamples.append({"id": row.specimen_id, "individualId": subject_id})
            status = "candidate"
        specimen_audit.append(
            {"source_key": row.source_key, "specimen_id": row.specimen_id, "status": status}
        )
    return {
        "scope": "synthetic_only",
        "analysis_admitted": False,
        "terms_sha256": digest,
        "phenopacket": {
            "id": subject_id + "-packet",
            "subject": {"id": subject_id},
            "phenotypicFeatures": features,
            "biosamples": sorted(biosamples, key=lambda row: row["id"]),
            "metaData": {
                "created": created.isoformat().replace("+00:00", "Z"),
                "createdBy": "rare-venomics-synthetic-projection",
                "phenopacketSchemaVersion": "2.0",
                "resources": [
                    {
                        "id": "hp",
                        "name": "Human Phenotype Ontology",
                        "namespacePrefix": "HP",
                        "iriPrefix": "http://purl.obolibrary.org/obo/HP_",
                        "url": "http://purl.obolibrary.org/obo/hp.obo",
                        "version": hpo_release,
                    },
                ],
            },
        },
        "phenotype_audit": phenotype_audit,
        "specimen_audit": specimen_audit,
    }
