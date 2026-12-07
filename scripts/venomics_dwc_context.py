"""Project selected V02 metadata to Darwin Core taxon context, not occurrence data."""

from __future__ import annotations

import hashlib

from venomics_metadata import (
    ANIMAL_SOURCES,
    FIELDS,
    MAX_BYTES,
    Record,
    items,
    json_source,
    record,
    text,
)


def project_context(raw: bytes, expected_sha256: str) -> Record:
    """Receive a pinned public metadata projection, not a new source acquisition.

    Retain BioSample as a digital record identifier. A source voucher, tissue
    or taxon does not establish a physical material entity, independent animal,
    occurrence, collection event, or clinical exposure link. The caller owns
    source authenticity, rights and the independently reviewed input digest.
    """
    if not raw or len(raw) > MAX_BYTES or hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Invalid metadata projection size or digest")
    source = json_source(raw)
    if (
        type(source.get("schema_version")) is not int
        or source["schema_version"] != 1
        or source.get("scope") != "Selected public metadata; no clinical rows or molecular payloads"
        or source.get("analysis_admitted") is not False
    ):
        raise ValueError("Unexpected public metadata projection scope")
    expected = {
        accession: (taxid, organism, f"PRJNA{project}")
        for accessions, taxid, organism, project in ANIMAL_SOURCES.values()
        for accession in accessions
    }
    rows = [record(row) for row in items(source.get("biosamples"))]
    ids = [text(row.get("biosample")) for row in rows]
    if len(ids) != len(expected) or set(ids) != expected.keys():
        raise ValueError("Selected BioSample identifier set differs")
    result: list[Record] = []
    for row in sorted(rows, key=lambda row: text(row["biosample"])):
        accession = text(row["biosample"])
        taxid, name, project = expected[accession]
        if (
            (row.get("taxid"), row.get("organism"), row.get("bioproject"))
            != (taxid, name, project)
            or row.get("access") != "public"
            or row.get("record_status") != "live"
        ):
            raise ValueError("Selected BioSample identity or status differs")
        literals: Record = {}
        for field in FIELDS:
            if field not in row:
                raise ValueError("Missing source literal field")
            value = row[field]
            literals[field] = None if value is None else text(value)
        result.append(
            {
                "biosample": accession,
                "bioproject": project,
                "source_record": f"https://www.ncbi.nlm.nih.gov/biosample/{accession}",
                "taxon_context": {
                    "scientificName": name,
                    "taxonID": (
                        f"https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?id={taxid}"
                    ),
                },
                "source_literals": literals,
            }
        )
    return {
        "schema_version": 1,
        "scope": "Selected public animal metadata; Darwin Core context only",
        "source_projection_sha256": expected_sha256,
        "darwin_core_term_reference": "https://dwc.tdwg.org/list/",
        "unresolved_identity_fields": ["materialEntityID", "organismID", "occurrenceID", "eventID"],
        "independent_animal_count": None,
        "analysis_admitted": False,
        "records": result,
    }
