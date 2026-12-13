#!/usr/bin/env python3
"""Source-bound V02 molecular reference audit for Bothrops toxins and Morbakka/Cubozoa."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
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
OUT_DIR_DEFAULT = "research/qualification/v02-molecular-reference-2026-12-13"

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


def load_received_morbakka_pins(root: Path) -> dict[str, int]:
    """Derive Morbakka accession.version -> length_bp pins from received repo records."""
    pins_by_base: dict[str, tuple[int, str, int]] = {}
    audit_path = root / MORBAKKA_AUDIT_REL
    if audit_path.is_file():
        audit_data = cast(dict[str, Any], json.loads(audit_path.read_text(encoding="utf-8")))
        for item in cast(list[dict[str, Any]], audit_data.get("genbank_feature_inventory", [])):
            ver_str = str(item.get("version", ""))
            slen = item.get("length_bp")
            if "." in ver_str and isinstance(slen, int):
                base, ver_num_s = ver_str.rsplit(".", 1)
                ver_num = int(ver_num_s)
                prev = pins_by_base.get(base)
                if prev is None or ver_num > prev[0]:
                    pins_by_base[base] = (ver_num, ver_str, slen)

    pins: dict[str, int] = {ver_str: slen for _, ver_str, slen in sorted(pins_by_base.values())}
    rec_path = root / SCIENTIFIC_RECEIVING_REL
    if rec_path.is_file():
        rec_data = cast(dict[str, Any], json.loads(rec_path.read_text(encoding="utf-8")))
        morb = cast(dict[str, Any], rec_data.get("morbakka", {}))
        chr8 = morb.get("chr8_accession")
        chr8_len = morb.get("chr8_length_bp")
        if isinstance(chr8, str) and isinstance(chr8_len, int):
            pins[chr8] = chr8_len
    if not pins:
        raise ValueError("No received Morbakka accession pins found in repository")
    return pins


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
        "scope": "Reference molecular annotations for canonical Bothrops toxin families; not quantitative abundance",
        "family_count": len(family_rows),
        "families": family_rows,
    }


def query_morbakka_cubozoa_audit(
    fetcher: Fetcher,
    provenance: list[ProvenanceRecord],
    pinned_accessions: dict[str, int],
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
            idlist = [str(x) for x in cast(list[Any], es_res.get("idlist", []))]
            total_count = int(es_res.get("count", "0"))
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
                        summaries.append(
                            {
                                "uid": uid,
                                "accession_version": str(item.get("accessionversion", "")),
                                "title": str(item.get("title", "")),
                                "slen": int(item.get("slen", 0)) if item.get("slen") else None,
                            }
                        )
            ncbi_taxa.setdefault(taxon, {})[db] = {
                "total_count": total_count,
                "returned": len(summaries),
                "complete_retrieval": len(summaries) >= total_count,
                "records": summaries,
            }

    morbakka_nuc = cast(dict[str, Any], ncbi_taxa["Morbakka"]["nuccore"])
    morbakka_records = cast(list[dict[str, Any]], morbakka_nuc["records"])
    morbakka_total = int(morbakka_nuc["total_count"])
    complete_search = bool(morbakka_nuc["complete_retrieval"])

    observed_versions = {
        rec["accession_version"]: rec["slen"]
        for rec in morbakka_records
        if rec["accession_version"]
    }
    pinned_matches = {
        acc: {
            "expected_bp": exp_bp,
            "observed_bp": observed_versions.get(acc),
            "matches_pin": observed_versions.get(acc) == exp_bp,
        }
        for acc, exp_bp in pinned_accessions.items()
    }
    matched_count = sum(1 for row in pinned_matches.values() if row["matches_pin"])
    total_pins = len(pinned_matches)
    has_702bp = any(rec.get("slen") == 702 for rec in morbakka_records)

    if has_702bp:
        resolution_note = "A 702 bp Morbakka nuccore record was observed in the retrieved set."
    elif not complete_search:
        unexamined = max(0, morbakka_total - len(morbakka_records))
        resolution_note = (
            f"Matched {matched_count}/{total_pins} received Morbakka pins; "
            f"{unexamined} of {morbakka_total} NCBI nuccore records were not retrieved, "
            "so absence of a 702 bp record remains unresolved."
        )
    elif matched_count == total_pins:
        resolution_note = (
            f"All {matched_count}/{total_pins} received Morbakka pins matched across "
            f"all {len(morbakka_records)}/{morbakka_total} NCBI nuccore records; "
            "no 702 bp Morbakka record exists in NCBI nuccore."
        )
    else:
        resolution_note = (
            f"Matched {matched_count}/{total_pins} received Morbakka pins across "
            f"all {len(morbakka_records)}/{morbakka_total} NCBI nuccore records; "
            "no 702 bp Morbakka record exists in NCBI nuccore, but pin mismatches remain."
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
        "schema_version": 1,
        "scope": "Live NCBI/UniProt/EuropePMC reconciliation for Morbakka & Cubozoa",
        "ncbi_taxa": ncbi_taxa,
        "pinned_accession_reconciliation": pinned_matches,
        "complete_nuccore_search": complete_search,
        "morbakka_702bp_public_record_found": has_702bp,
        "resolution_note": resolution_note,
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
        "Date: 13 December 2026 (Australia/Brisbane). Scope: source-bound molecular",
        "reference annotation via public UniProtKB, InterPro/PDB/AlphaFoldDB links,",
        "NCBI E-utilities, and Europe PMC. This bundle provides reference molecular",
        "identities only and does not replace sample-specific abundance tables or",
        "admit new clinical/specimen claims.",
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
    matched_pins = sum(1 for row in pins.values() if row["matches_pin"])
    total_pins = len(pins)
    lines.extend(
        [
            "",
            "## Morbakka and Cubozoa reconciliation",
            "",
            f"- Pinned Morbakka accessions verified in NCBI nuccore: {matched_pins}/{total_pins}.",
            f"- Complete Morbakka nuccore search: {morbakka_report['complete_nuccore_search']}.",
            f"- Public 702 bp Morbakka nuccore record observed: "
            f"{morbakka_report['morbakka_702bp_public_record_found']}.",
            f"- Reviewed Cubozoa UniProtKB entries returned: "
            f"{len(cast(list[Any], morbakka_report['uniprot_cubozoa_reviewed']))}.",
            f"- Europe PMC Morbakka literature hits returned: "
            f"{len(cast(list[Any], morbakka_report['europepmc_hits']))}.",
            f"- Total SHA-256-pinned HTTP requests logged in provenance: {len(provenance)}.",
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
) -> dict[str, Any]:
    """Execute the full V02 molecular reference audit and write JSON + README artifacts."""
    active_fetcher = fetcher or default_fetcher
    families = load_bothrops_families(bothrops_csv)
    pinned_accessions = load_received_morbakka_pins(root)
    provenance: list[ProvenanceRecord] = []
    bothrops_report = query_bothrops_references(families, active_fetcher, provenance)
    morbakka_report = query_morbakka_cubozoa_audit(active_fetcher, provenance, pinned_accessions)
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
    args = parser.parse_args(argv)
    root = args.root.resolve()
    bothrops_csv = args.bothrops_csv or (root / BOTHROPS_CSV_DEFAULT)
    out_dir = args.out_dir or (root / OUT_DIR_DEFAULT)
    summary = run_audit(root, bothrops_csv=bothrops_csv, out_dir=out_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
