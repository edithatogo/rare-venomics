#!/usr/bin/env python3
"""Source-bound V02 molecular reference audit for Bothrops toxins and Morbakka/Cubozoa."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypedDict, cast

ROOT = Path(__file__).resolve().parents[1]
BOTHROPS_CSV_DEFAULT = (
    "research/analyses/venomics-clinical-completion-2026-12-13/bothrops-complete-family.csv"
)
MORBAKKA_AUDIT_REL = (
    "research/qualification/venomics-evidence-resolution-2026-12-12/morbakka/sequence-audit.json"
)
SCIENTIFIC_RECEIVING_REL = "research/qualification/scientific-use-2026-12-12/receiving.json"
OUT_DIR_DEFAULT = "artifacts/verification/v02-molecular-reference"

TOXIN_FAMILY_QUERIES: dict[str, str] = {
    "CRISP": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"cysteine-rich secretory" OR gene:CRISP)',
    "CTL": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"C-type lectin" OR protein_name:snaclec)',
    "HYAL": "(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:hyaluronidase)",
    "LAAO": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"L-amino-acid oxidase")',
    "NGF": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"nerve growth factor")',
    "NUC": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"nucleotidase" OR protein_name:ectonucleotidase)',
    "PDE": "(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:phosphodiesterase)",
    "PLA2": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"phospholipase A2")',
    "SVMP - I": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"metalloproteinase" AND protein_name:P-I)',
    "SVMP - II": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"metalloproteinase" AND protein_name:P-II)',
    "SVMP - III": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"metalloproteinase" AND protein_name:P-III)',
    "SVSP": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"serine protease" OR protein_name:"thrombin-like")',
    "VEGF": '(taxonomy_id:8689) AND (reviewed:true) AND (protein_name:"vascular endothelial growth factor")',
}


@dataclass(frozen=True)
class FetchResult:
    url: str
    status: int
    body: bytes
    sha256: str
    fetched_at_utc: str


Fetcher = Callable[[str], FetchResult]


class ProvenanceRecord(TypedDict):
    label: str
    url: str
    status: int
    bytes: int
    sha256: str
    fetched_at_utc: str


def default_fetcher(url: str, *, timeout: int = 30) -> FetchResult:
    """Fetch a public URL with explicit User-Agent and return raw bytes + SHA-256."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "rare-venomics-audit/1.0 (+https://github.com/edithatogo/rare-venomics)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            status = int(getattr(response, "status", 200))
    except urllib.error.HTTPError as exc:
        body = exc.read()
        status = int(exc.code)
    return FetchResult(
        url=url,
        status=status,
        body=body,
        sha256=hashlib.sha256(body).hexdigest(),
        fetched_at_utc=datetime.now(UTC).isoformat(),
    )


def load_bothrops_families(csv_path: Path) -> list[str]:
    """Read unique canonical toxin family labels from bothrops-complete-family.csv."""
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        families = sorted({row["group"].strip() for row in reader if row.get("group")})
    if not families:
        raise ValueError(f"No toxin family groups found in {csv_path}")
    return families


def _positive_int(value: Any, label: str) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError(f"{label} must be a positive integer")
    return value


def _query_count(value: Any) -> int:
    """Accept NCBI's integer or canonical decimal string, without coercion."""
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]*", value):
        return int(value)
    raise ValueError("Query count must be a canonical nonnegative integer")


def input_identity(path: str, raw: bytes) -> dict[str, Any]:
    """Identify the exact bytes already consumed, without re-reading a path."""
    return {"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _version(value: Any) -> tuple[str, int]:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Z]+[0-9]+\.[1-9][0-9]*", value):
        raise ValueError("Expected an accession.version identity")
    base, number = value.rsplit(".", 1)
    return base, int(number)


def load_received_morbakka_pins(
    root: Path, *, received_comparison: Path | None = None
) -> dict[str, int | None]:
    return load_received_morbakka_inventory(root, received_comparison=received_comparison)[0]


def load_received_morbakka_inventory(
    root: Path, *, received_comparison: Path | None = None
) -> tuple[dict[str, int | None], list[dict[str, Any]]]:
    """Retain every received version; optional exact accepted output supplies BK lengths.

    Without that private output, BK expected lengths remain unknown. The latest
    version within the received PV inventory is selected; this is not a query of
    the latest version currently available at NCBI.
    """
    pins_by_base: dict[str, tuple[int, str, int]] = {}
    audit_path = root / MORBAKKA_AUDIT_REL
    rec_path = root / SCIENTIFIC_RECEIVING_REL
    if not audit_path.is_file() or not rec_path.is_file():
        raise ValueError("Both received Morbakka source inventories are required")
    audit_raw = audit_path.read_bytes()
    receiving_raw = rec_path.read_bytes()
    inputs = [
        input_identity(MORBAKKA_AUDIT_REL, audit_raw),
        input_identity(SCIENTIFIC_RECEIVING_REL, receiving_raw),
    ]
    audit_data = json.loads(audit_raw)
    seen: set[str] = set()
    for item in audit_data["genbank_feature_inventory"]:
        ver_str = item["version"]
        base, ver_num = _version(ver_str)
        slen = _positive_int(item["length_bp"], "Received length")
        if ver_str in seen:
            raise ValueError("Duplicate received accession.version")
        seen.add(ver_str)
        prev = pins_by_base.get(base)
        if prev is None or ver_num > prev[0]:
            pins_by_base[base] = (ver_num, ver_str, slen)
    pins: dict[str, int | None] = {ver_str: slen for _, ver_str, slen in pins_by_base.values()}
    morb = json.loads(receiving_raw)["morbakka"]
    raw_versions: Any = morb["tpa_versions"]
    if not isinstance(raw_versions, list) or not raw_versions:
        raise ValueError("A nonempty unique TPA version list is required")
    versions = cast(list[str], raw_versions)
    for version in versions:
        _version(version)
        if version in pins:
            raise ValueError("TPA and PV expected sets overlap")
        pins[version] = None
    if len(set(versions)) != len(versions):
        raise ValueError("A nonempty unique TPA version list is required")
    if len(pins) != _positive_int(morb["records"], "Received record count"):
        raise ValueError("Received accession count differs from the accepted inventory")
    if sum(row[2] for row in pins_by_base.values()) != morb["received_pv_total_bp"]:
        raise ValueError("Received PV total length differs")
    if received_comparison is not None:
        raw = received_comparison.read_bytes()
        expected = morb["result"]
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("Accepted reference-comparison bytes differ")
        inputs.append(input_identity("private/reference-comparison.json", raw))
        comparison = json.loads(raw)
        source_pins = [
            row
            for row in comparison["source_input_pins"]
            if row["sha256"] == morb["tpa_source_sha256"]
            and row["bytes"] == morb["tpa_source_bytes"]
            and set(row["versions"]) == set(versions)
        ]
        tpa = comparison["tpa_reference"]
        if len(source_pins) != 1 or set(tpa) != set(versions):
            raise ValueError("Accepted comparison does not bind the complete TPA source")
        for version, item in tpa.items():
            if item["version"] != version:
                raise ValueError("TPA key and accession.version differ")
            pins[version] = _positive_int(item["length_bp"], "TPA length")
        if sum(cast(int, pins[v]) for v in versions) != morb["tpa_total_bp"]:
            raise ValueError("Received TPA total length differs")
    return dict(sorted(pins.items())), inputs


def reconcile_morbakka_records(
    records: list[dict[str, Any]],
    total_count: int,
    pinned_accessions: dict[str, int | None],
    *,
    search_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Compare a recorded query snapshot, without a database-wide absence claim."""
    if type(total_count) is not int or total_count < 0:
        raise ValueError("Query count must be a nonnegative integer")
    uids = [row.get("uid") for row in records]
    versions = [row.get("accession_version") for row in records]
    valid_rows = all(
        isinstance(row.get("uid"), str)
        and bool(row["uid"])
        and isinstance(row.get("accession_version"), str)
        and bool(row["accession_version"])
        and type(row.get("slen")) is int
        and row["slen"] > 0
        for row in records
    )
    unique_rows = len(set(uids)) == len(uids) and len(set(versions)) == len(versions)
    if not valid_rows or not unique_rows or len(records) > total_count:
        raise ValueError("Invalid, duplicated or excess NCBI summary records")
    id_coverage = None
    if search_ids is not None:
        if len(set(search_ids)) != len(search_ids) or not set(uids).issubset(search_ids):
            raise ValueError("Duplicate search IDs or unexpected summary identity")
        id_coverage = set(uids) == set(search_ids) and len(search_ids) == total_count
    count_complete = len(records) == total_count
    observed = {row["accession_version"]: row["slen"] for row in records}
    if not pinned_accessions:
        raise ValueError("An expected accession inventory is required")
    pinned_matches: dict[str, dict[str, Any]] = {}
    for accession, expected_bp in pinned_accessions.items():
        _version(accession)
        if expected_bp is not None:
            _positive_int(expected_bp, "Expected length")
        pinned_matches[accession] = {
            "expected_bp": expected_bp,
            "observed_bp": observed.get(accession),
            "version_observed": accession in observed,
            "matches_pin": None if expected_bp is None else observed.get(accession) == expected_bp,
            "length_comparison": "unavailable_expected_length"
            if expected_bp is None
            else "match"
            if observed.get(accession) == expected_bp
            else "mismatch_or_missing",
        }
    length_matches = sum(row["matches_pin"] is True for row in pinned_matches.values())
    unknown_lengths = sum(row["expected_bp"] is None for row in pinned_matches.values())
    has_702bp = any(row["slen"] == 702 for row in records)
    note = (
        f"Matched {length_matches}/{len(pinned_matches)} received version-and-length pins; "
        f"{unknown_lengths} expected lengths unavailable. "
        f"{'A' if has_702bp else 'No'} 702 bp whole-record length was observed among "
        f"the {len(records)} records returned for this recorded query and snapshot. "
    )
    if not count_complete:
        note += (
            f"{total_count - len(records)} of {total_count} reported records were not retrieved. "
        )
    note += (
        "The cited 702 bp identity remains unresolved. Feature/subsequence absence "
        "and database-wide absence are not established."
    )
    return {
        "pinned_accession_reconciliation": pinned_matches,
        "morbakka_query_record_count_complete": count_complete,
        "morbakka_query_id_coverage_verified": id_coverage,
        "morbakka_702bp_whole_record_observed": has_702bp,
        "cited_702bp_identity_resolved": False,
        "feature_or_subsequence_absence_established": False,
        "resolution_note": note,
    }


def _extract_uniprot_entry(entry: dict[str, Any]) -> dict[str, Any]:
    accession = str(entry.get("primaryAccession", ""))
    organism = cast(dict[str, Any], entry.get("organism", {})).get("scientificName", "")
    protein_desc = cast(dict[str, Any], entry.get("proteinDescription", {}))
    rec_name = cast(dict[str, Any], protein_desc.get("recommendedName", {}))
    full_name = cast(dict[str, Any], rec_name.get("fullName", {})).get("value", "")
    seq_len = cast(dict[str, Any], entry.get("sequence", {})).get("length")
    xrefs = cast(list[dict[str, Any]], entry.get("uniProtKBCrossReferences", []))
    interpro = sorted(
        {str(x["id"]) for x in xrefs if x.get("database") == "InterPro" and "id" in x}
    )
    pdb = sorted({str(x["id"]) for x in xrefs if x.get("database") == "PDB" and "id" in x})
    alphafold = sorted(
        {str(x["id"]) for x in xrefs if x.get("database") == "AlphaFoldDB" and "id" in x}
    )
    return {
        "accession": accession,
        "organism": str(organism),
        "recommended_name": str(full_name),
        "length_aa": int(seq_len) if isinstance(seq_len, int) else None,
        "interpro_ids": interpro[:12],
        "pdb_ids": pdb[:12],
        "alphafolddb_ids": alphafold[:4],
    }


def query_bothrops_references(
    families: list[str],
    fetcher: Fetcher,
    provenance: list[ProvenanceRecord],
) -> dict[str, Any]:
    """Anchor each canonical Bothrops toxin family to reviewed Viperidae UniProtKB entries."""
    family_rows: list[dict[str, Any]] = []
    for family in families:
        query = TOXIN_FAMILY_QUERIES.get(family)
        if query is None:
            raise ValueError(f"Unmapped toxin family: {family}")
        encoded = urllib.parse.urlencode({"query": query, "format": "json", "size": "5"})
        url = f"https://rest.uniprot.org/uniprotkb/search?{encoded}"
        res = fetcher(url)
        provenance.append(
            {
                "label": f"uniprot:{family}",
                "url": res.url,
                "status": res.status,
                "bytes": len(res.body),
                "sha256": res.sha256,
                "fetched_at_utc": res.fetched_at_utc,
            }
        )
        if res.status != 200:
            raise RuntimeError(f"UniProtKB query failed for {family}: HTTP {res.status}")
        payload = cast(dict[str, Any], json.loads(res.body.decode("utf-8")))
        results = cast(list[dict[str, Any]], payload.get("results", []))
        entries = [_extract_uniprot_entry(item) for item in results]
        family_rows.append(
            {
                "family": family,
                "reviewed_hits_returned": len(entries),
                "entries": entries,
            }
        )
    return {
        "schema_version": 1,
        "scope": "Up to five reviewed Viperidae reference examples per query; not species-specific or measured-protein identification",
        "query_page_size": 5,
        "complete_family_inventory": False,
        "structures_retrieved_or_validated": False,
        "family_count": len(family_rows),
        "families": family_rows,
    }


def query_morbakka_cubozoa_audit(
    fetcher: Fetcher,
    provenance: list[ProvenanceRecord],
    pinned_accessions: dict[str, int | None],
) -> dict[str, Any]:
    """Query NCBI nuccore/protein, UniProtKB Cubozoa, and Europe PMC for Morbakka reconciliation."""
    ncbi_taxa: dict[str, Any] = {}
    for db in ("nuccore", "protein"):
        for taxon in ("Morbakka", "Carukia barnesi", "Chironex fleckeri"):
            retmax = 200 if (db == "nuccore" and taxon == "Morbakka") else 25
            esearch_q = urllib.parse.urlencode(
                {"db": db, "term": f'"{taxon}"[Organism]', "retmax": str(retmax), "retmode": "json"}
            )
            esearch_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?{esearch_q}"
            r_search = fetcher(esearch_url)
            provenance.append(
                {
                    "label": f"ncbi_esearch:{db}:{taxon}",
                    "url": r_search.url,
                    "status": r_search.status,
                    "bytes": len(r_search.body),
                    "sha256": r_search.sha256,
                    "fetched_at_utc": r_search.fetched_at_utc,
                }
            )
            if r_search.status != 200:
                raise RuntimeError(f"NCBI esearch failed for {db}/{taxon}: HTTP {r_search.status}")
            s_json = cast(dict[str, Any], json.loads(r_search.body.decode("utf-8")))
            es_res = cast(dict[str, Any], s_json.get("esearchresult", {}))
            raw_ids: Any = es_res["idlist"]
            if not isinstance(raw_ids, list):
                raise ValueError("Expected a list of NCBI UID strings")
            unvalidated_ids = cast(list[Any], raw_ids)
            if any(
                not isinstance(uid, str) or not re.fullmatch(r"[1-9][0-9]*", uid)
                for uid in unvalidated_ids
            ):
                raise ValueError("Expected a list of NCBI UID strings")
            idlist = cast(list[str], unvalidated_ids)
            total_count = _query_count(es_res["count"])
            if len(set(idlist)) != len(idlist) or len(idlist) > total_count:
                raise ValueError("Invalid NCBI search identity count")
            summaries: list[dict[str, Any]] = []
            for start in range(0, len(idlist), 50):
                batch = idlist[start : start + 50]
                esum_q = urllib.parse.urlencode(
                    {"db": db, "id": ",".join(batch), "retmode": "json"}
                )
                esum_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?{esum_q}"
                r_sum = fetcher(esum_url)
                provenance.append(
                    {
                        "label": f"ncbi_esummary:{db}:{taxon}:{start}",
                        "url": r_sum.url,
                        "status": r_sum.status,
                        "bytes": len(r_sum.body),
                        "sha256": r_sum.sha256,
                        "fetched_at_utc": r_sum.fetched_at_utc,
                    }
                )
                if r_sum.status != 200:
                    raise RuntimeError(
                        f"NCBI esummary failed for {db}/{taxon}: HTTP {r_sum.status}"
                    )
                sum_json = cast(dict[str, Any], json.loads(r_sum.body.decode("utf-8")))
                result_map = cast(dict[str, Any], sum_json.get("result", {}))
                for uid in batch:
                    item = cast(dict[str, Any], result_map.get(uid, {}))
                    if item:
                        if item.get("uid", uid) != uid:
                            raise ValueError("NCBI summary UID differs from its requested key")
                        summaries.append(
                            {
                                "uid": uid,
                                "accession_version": str(item.get("accessionversion", "")),
                                "title": str(item.get("title", "")),
                                "slen": _positive_int(item.get("slen"), "NCBI summary length"),
                            }
                        )
            ncbi_taxa.setdefault(taxon, {})[db] = {
                "total_count": total_count,
                "returned": len(summaries),
                "complete_retrieval": len(summaries) == len(idlist) == total_count,
                "search_ids": idlist,
                "query": f'"{taxon}"[Organism]',
                "retmax": retmax,
                "records": summaries,
            }

    morbakka_nuc = cast(dict[str, Any], ncbi_taxa["Morbakka"]["nuccore"])
    reconciliation = reconcile_morbakka_records(
        morbakka_nuc["records"],
        morbakka_nuc["total_count"],
        pinned_accessions,
        search_ids=morbakka_nuc["search_ids"],
    )

    epmc_q = urllib.parse.urlencode(
        {
            "query": '"Morbakka" AND (mitochondrial OR chromosome OR 702 OR CYTB OR cob OR venom)',
            "format": "json",
            "pageSize": "10",
        }
    )
    epmc_url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?{epmc_q}"
    r_epmc = fetcher(epmc_url)
    provenance.append(
        {
            "label": "europepmc:morbakka",
            "url": r_epmc.url,
            "status": r_epmc.status,
            "bytes": len(r_epmc.body),
            "sha256": r_epmc.sha256,
            "fetched_at_utc": r_epmc.fetched_at_utc,
        }
    )
    if r_epmc.status != 200:
        raise RuntimeError(f"Europe PMC query failed: HTTP {r_epmc.status}")
    epmc_json = cast(dict[str, Any], json.loads(r_epmc.body.decode("utf-8")))
    epmc_hits = cast(
        list[dict[str, Any]],
        cast(dict[str, Any], epmc_json.get("resultList", {})).get("result", []),
    )
    papers = [
        {
            "pmid": str(hit.get("pmid", "")),
            "pmcid": str(hit.get("pmcid", "")),
            "doi": str(hit.get("doi", "")),
            "title": str(hit.get("title", "")),
            "pub_year": str(hit.get("pubYear", "")),
        }
        for hit in epmc_hits
    ]

    cubozoa_q = urllib.parse.urlencode(
        {"query": "(taxonomy_id:6137) AND (reviewed:true)", "format": "json", "size": "10"}
    )
    cubozoa_url = f"https://rest.uniprot.org/uniprotkb/search?{cubozoa_q}"
    r_cub = fetcher(cubozoa_url)
    provenance.append(
        {
            "label": "uniprot:cubozoa",
            "url": r_cub.url,
            "status": r_cub.status,
            "bytes": len(r_cub.body),
            "sha256": r_cub.sha256,
            "fetched_at_utc": r_cub.fetched_at_utc,
        }
    )
    if r_cub.status != 200:
        raise RuntimeError(f"UniProtKB Cubozoa query failed: HTTP {r_cub.status}")
    cub_json = cast(dict[str, Any], json.loads(r_cub.body.decode("utf-8")))
    cub_entries = [
        _extract_uniprot_entry(item)
        for item in cast(list[dict[str, Any]], cub_json.get("results", []))
    ]

    return {
        "schema_version": 2,
        "scope": "Recorded NCBI/UniProt/EuropePMC query snapshot for Morbakka and Cubozoa",
        "ncbi_taxa": ncbi_taxa,
        **reconciliation,
        "europepmc_scope": "First unscreened page, at most10 hits; not a literature or novelty review",
        "uniprot_scope": "First reviewed Cubozoa page, at most10 entries; not a complete protein inventory",
        "europepmc_hits": papers,
        "uniprot_cubozoa_reviewed": cub_entries,
    }


def render_readme(
    bothrops_report: dict[str, Any],
    morbakka_report: dict[str, Any],
    provenance: list[ProvenanceRecord],
) -> str:
    """Render an MD013-compliant summary README for the V02 molecular reference bundle."""
    lines = [
        "# V02 molecular reference audit (Bothrops and Morbakka)",
        "",
        "Scope: source-bound molecular",
        "reference annotation via public UniProtKB, InterPro/PDB/AlphaFoldDB links,",
        "NCBI E-utilities, and Europe PMC. This bundle provides reference molecular",
        "identities only and does not replace sample-specific abundance tables or",
        "admit new clinical/specimen claims.",
        "The UniProt queries return up to five reviewed Viperidae examples per family.",
        "Their links do not identify measured proteins or validate a structure.",
        "",
        "## Bothrops toxin-family reference coverage",
        "",
        "| Family | Reviewed Viperidae hits | Sample UniProtKB | InterPro | PDB |",
        "| --- | ---: | --- | --- | --- |",
    ]
    for fam in cast(list[dict[str, Any]], bothrops_report["families"]):
        entries = cast(list[dict[str, Any]], fam["entries"])
        first = entries[0] if entries else {}
        acc = str(first.get("accession", "none"))
        ipr = ", ".join(cast(list[str], first.get("interpro_ids", []))[:2]) or "none"
        pdb = ", ".join(cast(list[str], first.get("pdb_ids", []))[:2]) or "none"
        lines.append(
            f"| {fam['family']} | {fam['reviewed_hits_returned']} | {acc} | {ipr} | {pdb} |"
        )

    pins = cast(dict[str, dict[str, Any]], morbakka_report["pinned_accession_reconciliation"])
    matched_pins = sum(row["matches_pin"] is True for row in pins.values())
    unknown_lengths = sum(row["expected_bp"] is None for row in pins.values())
    total_pins = len(pins)
    lines.extend(
        [
            "",
            "## Morbakka and Cubozoa reconciliation",
            "",
            f"- Pinned Morbakka accessions verified in NCBI nuccore: {matched_pins}/{total_pins}.",
            f"- Expected lengths unavailable: {unknown_lengths}; these are not successful length checks.",
            f"- Retrieved record count matches the recorded Morbakka query total: "
            f"{morbakka_report['morbakka_query_record_count_complete']}.",
            f"- Search ID coverage verified: {morbakka_report['morbakka_query_id_coverage_verified']}.",
            f"- A 702 bp whole-record length observed in this snapshot: "
            f"{morbakka_report['morbakka_702bp_whole_record_observed']}.",
            "- Cited 702 bp identity, feature/subsequence absence and database-wide absence remain unresolved.",
            f"- Reviewed Cubozoa UniProtKB entries returned: "
            f"{len(cast(list[Any], morbakka_report['uniprot_cubozoa_reviewed']))}.",
            f"- Europe PMC Morbakka literature hits returned: "
            f"{len(cast(list[Any], morbakka_report['europepmc_hits']))}.",
            f"- HTTP responses with observed SHA-256 digests in provenance: {len(provenance)}.",
            "- UniProt and Europe PMC counts are limited returned pages, without completeness or novelty claims.",
            "",
        ]
    )
    return "\n".join(lines)


def run_audit(
    root: Path,
    *,
    bothrops_csv: Path,
    out_dir: Path,
    fetcher: Fetcher | None = None,
    received_comparison: Path | None = None,
) -> dict[str, Any]:
    """Execute the full V02 molecular reference audit and write JSON + README artifacts."""
    output_names = (
        "bothrops-toxin-reference.json",
        "morbakka-cubozoa-audit.json",
        "provenance.json",
        "README.md",
    )
    if any((out_dir / name).exists() for name in output_names):
        raise ValueError("Use a fresh output directory; historical evidence is not overwritten")
    active_fetcher = fetcher or default_fetcher
    families = load_bothrops_families(bothrops_csv)
    pinned_accessions, received_inputs = load_received_morbakka_inventory(
        root, received_comparison=received_comparison
    )
    provenance: list[ProvenanceRecord] = []
    bothrops_report = query_bothrops_references(families, active_fetcher, provenance)
    morbakka_report = query_morbakka_cubozoa_audit(active_fetcher, provenance, pinned_accessions)
    morbakka_report["received_inputs"] = received_inputs
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "bothrops-toxin-reference.json").write_text(
        json.dumps(bothrops_report, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "morbakka-cubozoa-audit.json").write_text(
        json.dumps(morbakka_report, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "provenance.json").write_text(
        json.dumps({"schema_version": 1, "requests": provenance}, indent=2) + "\n",
        encoding="utf-8",
    )
    (out_dir / "README.md").write_text(
        render_readme(bothrops_report, morbakka_report, provenance),
        encoding="utf-8",
    )
    return {
        "families_audited": len(families),
        "pins_checked": len(pinned_accessions),
        "requests_logged": len(provenance),
        "out_dir": str(out_dir.relative_to(root)) if out_dir.is_relative_to(root) else str(out_dir),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--bothrops-csv", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument(
        "--received-comparison",
        type=Path,
        default=None,
        help="Optional exact private accepted reference-comparison.json; never copied to output",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()
    bothrops_csv = args.bothrops_csv or (root / BOTHROPS_CSV_DEFAULT)
    out_dir = args.out_dir or (root / OUT_DIR_DEFAULT)
    summary = run_audit(
        root,
        bothrops_csv=bothrops_csv,
        out_dir=out_dir,
        received_comparison=args.received_comparison,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
