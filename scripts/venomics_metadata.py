"""Replay four selected public metadata responses; never admit scientific data."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import cast

MAX_BYTES = 4 * 1024 * 1024
PMIDS = ("12492390", "23508658", "42731606", "32511239", "27641771", "37505720")
UQ_DOI = "10.14264/89cc2ac"
ANIMAL_SOURCES = {
    "animal-biosamples-alatina.xml": (
        tuple(f"SAMN0456989{i}" for i in range(3, 8)),
        "1193083",
        "Alatina alata",
        "312373",
    ),
    "animal-biosamples-morbakka.xml": (
        tuple(f"SAMN1021977{i}" for i in range(7, 10)),
        "686327",
        "Morbakka virulenta",
        "494059",
    ),
}
FIELDS = ("tissue", "dev_stage", "sex", "specimen_voucher")
Record = dict[str, object]


def record(value: object) -> Record:
    if not isinstance(value, dict):
        raise ValueError("Expected a metadata object")
    return cast(Record, value)


def items(value: object) -> list[object]:
    if not isinstance(value, list):
        raise ValueError("Expected a metadata list")
    return cast(list[object], value)


def text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing or invalid metadata text")
    return value


def unique_object(pairs: list[tuple[str, object]]) -> Record:
    result: Record = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def reject_constant(_value: str) -> object:
    raise ValueError("Non-finite JSON constant")


def read_source(path: Path) -> tuple[bytes, Record]:
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Empty or oversized metadata source")
    return raw, {
        "file": path.name,
        "size_bytes": len(raw),
        "raw_response_sha256": hashlib.sha256(raw).hexdigest(),
    }


def json_source(raw: bytes) -> Record:
    value: object = json.loads(
        raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=reject_constant
    )
    return record(value)


def publications(raw: bytes) -> list[Record]:
    source = json_source(raw)
    if record(source.get("header")).get("type") != "esummary":
        raise ValueError("Unexpected PubMed response type")
    result = record(source.get("result"))
    ids = [text(uid) for uid in items(result.get("uids"))]
    if len(ids) != len(PMIDS) or set(ids) != set(PMIDS) or set(result) != {*PMIDS, "uids"}:
        raise ValueError("PubMed identifier set differs")
    output: list[Record] = []
    for uid in PMIDS:
        entry = record(result[uid])
        if entry.get("uid") != uid or entry.get("doctype") != "citation":
            raise ValueError("PubMed record identity or type differs")
        identifiers = [record(value) for value in items(entry.get("articleids"))]
        own_ids = [value.get("value") for value in identifiers if value.get("idtype") == "pubmed"]
        dois = [text(value.get("value")) for value in identifiers if value.get("idtype") == "doi"]
        if own_ids != [uid] or len(dois) > 1:
            raise ValueError("Ambiguous PubMed record identifiers")
        electronic_date = entry.get("epubdate")
        output.append(
            {
                "pmid": uid,
                "title": text(entry.get("title")),
                "publication_date": text(entry.get("pubdate")),
                "electronic_publication_date": (
                    None if electronic_date in (None, "") else text(electronic_date)
                ),
                "journal": text(entry.get("fulljournalname")),
                "doi": dois[0] if dois else None,
            }
        )
    return output


def uq_resource(raw: bytes) -> Record:
    source = json_source(raw)
    if source.get("status") != "ok" or source.get("message-type") != "work":
        raise ValueError("Unsuccessful Crossref work response")
    entry = record(source.get("message"))
    if entry.get("DOI") != UQ_DOI or entry.get("type") != "dissertation":
        raise ValueError("Crossref DOI or resource type differs")
    titles = [text(value) for value in items(entry.get("title"))]
    degrees = [text(value) for value in items(entry.get("degree"))]
    if not titles or not degrees:
        raise ValueError("Missing Crossref title or degree")
    return {
        "doi": UQ_DOI,
        "resource_type": "dissertation",
        "title": titles,
        "degree": degrees,
        "publisher": text(entry.get("publisher")),
    }


def one(parent: ET.Element, path: str) -> ET.Element:
    matches = parent.findall(path)
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous BioSample field")
    return matches[0]


def biosamples(raw: bytes, filename: str) -> list[Record]:
    expected, taxid, organism, project = ANIMAL_SOURCES[filename]
    xml = raw.decode("utf-8")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", xml, re.IGNORECASE):
        raise ValueError("DTD and entity declarations are not accepted")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as error:
        raise ValueError("Malformed BioSample XML") from error
    if root.tag != "BioSampleSet" or any(child.tag != "BioSample" for child in root):
        raise ValueError("Unexpected BioSample response type")
    ids = [sample.get("accession") for sample in root]
    if len(ids) != len(expected) or set(ids) != set(expected):
        raise ValueError("BioSample identifier set differs")
    output: list[Record] = []
    for sample in sorted(root, key=lambda value: text(value.get("accession"))):
        accession = text(sample.get("accession"))
        primary = one(sample, "./Ids/Id[@db='BioSample']")
        taxon = one(sample, "./Description/Organism")
        link = one(sample, "./Links/Link[@target='bioproject']")
        if sample.get("access") != "public" or one(sample, "./Status").get("status") != "live":
            raise ValueError("BioSample is not explicitly public and live")
        if (
            primary.text != accession
            or primary.get("is_primary") != "1"
            or sample.get("id") != str(int(accession.removeprefix("SAMN")))
            or taxon.get("taxonomy_id") != taxid
            or taxon.get("taxonomy_name") != organism
            or one(taxon, "./OrganismName").text != organism
            or link.text != project
            or link.get("label") != f"PRJNA{project}"
            or link.get("type") != "entrez"
        ):
            raise ValueError("BioSample identity, organism or project differs")
        attributes: dict[str, str] = {}
        for attribute in sample.findall("./Attributes/Attribute"):
            key = attribute.get("harmonized_name", attribute.get("attribute_name", ""))
            if key in FIELDS:
                if key in attributes or attribute.get("attribute_name") != key:
                    raise ValueError("Ambiguous selected BioSample attribute")
                attributes[key] = text(attribute.text)
        output.append(
            {
                "biosample": accession,
                "organism": organism,
                "taxid": taxid,
                "bioproject": f"PRJNA{project}",
                "access": "public",
                "record_status": "live",
                **{key: attributes.get(key) for key in FIELDS},
            }
        )
    return output


def project(source_dir: Path) -> Record:
    raw: dict[str, bytes] = {}
    sources: list[Record] = []
    for name in ("pubmed-summary.json", "uq-crossref.json", *ANIMAL_SOURCES):
        raw[name], receipt = read_source(source_dir / name)
        sources.append(receipt)
    articles = publications(raw["pubmed-summary.json"])
    resource = uq_resource(raw["uq-crossref.json"])
    samples = [sample for name in ANIMAL_SOURCES for sample in biosamples(raw[name], name)]
    return {
        "schema_version": 1,
        "scope": "Selected public metadata; no clinical rows or molecular payloads",
        "source_files": sources,
        "publications": articles,
        "uq_resource": resource,
        "biosamples": samples,
        "counts": {
            "bibliographic_metadata_records": len(articles),
            "crossref_metadata_records": 1,
            "biosample_metadata_records": len(samples),
            "independent_animal_count": None,
            "independent_participant_count": None,
        },
        "analysis_admitted": False,
        "limits": [
            "Input hashes identify supplied bytes, not authenticated origin or reuse permission.",
            "BioSample public/live status does not establish scientific admission.",
            "Shared vouchers and pooled tissue literals do not establish independent animals.",
            "A dissertation record does not establish an available genome assembly.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source_dir = cast(Path, args.source_dir)
    output = cast(Path, args.output)
    created = False
    try:
        projection = project(source_dir)
        payload = (
            json.dumps(projection, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode("utf-8")
        with output.open("xb") as stream:
            created = True
            stream.write(payload)
    except (OSError, ValueError) as error:
        if created:
            output.unlink(missing_ok=True)
        print(f"Metadata replay failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
