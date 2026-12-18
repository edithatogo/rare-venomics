#!/usr/bin/env python3
"""Live source-bound T06 clinical toxicology and pharmacogenomics reference audit."""

from __future__ import annotations

import argparse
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
OUT_DIR_DEFAULT = "artifacts/t06-toxicology-reference"
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
PANEL_GENES = (
    "TPSAB1",
    "KIT",
    "F2",
    "F5",
    "F10",
    "FGA",
    "FGB",
    "FGG",
    "CYP2D6",
    "CYP2C19",
    "SLCO1B1",
    "HLA-B",
)
PATHWAY_QUERIES = (
    "Coagulation cascade",
    "Complement cascade",
    "Fc epsilon receptor",
)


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
    """Fetch public JSON metadata with explicit User-Agent and SHA-256 digest."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "rare-venomics-audit/2.0 (+https://github.com/edithatogo/rare-venomics)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
            status = int(getattr(response, "status", 200))
    except urllib.error.HTTPError as exc:
        body = exc.read(MAX_RESPONSE_BYTES + 1)
        status = int(exc.code)
    return FetchResult(
        url=url,
        status=status,
        body=body,
        sha256=hashlib.sha256(body).hexdigest(),
        fetched_at_utc=datetime.now(UTC).isoformat(),
    )


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("Expected a source JSON object")
    return cast(dict[str, Any], value)


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected nonblank source text")
    return value


def _list(value: object) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError("Expected an explicit source list")
    return cast(list[Any], value)


def _count(value: object) -> int:
    """Same canonical count grammar as the existing molecular-reference owner."""
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]*", value):
        return int(value)
    raise ValueError("Query count must be a canonical nonnegative integer")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate source JSON key")
        result[key] = value
    return result


def _response(
    fetcher: Fetcher, url: str, label: str, provenance: list[ProvenanceRecord]
) -> dict[str, Any]:
    res = fetcher(url)
    if res.url != url or type(res.status) is not int:
        raise ValueError("Source response request identity mismatch")
    if type(res.body) is not bytes or not 0 < len(res.body) <= MAX_RESPONSE_BYTES:
        raise ValueError("Source response size out of bounds")
    observed_sha256 = hashlib.sha256(res.body).hexdigest()
    if res.sha256 != observed_sha256:
        raise ValueError("Source response digest mismatch")
    fetched = datetime.fromisoformat(_text(res.fetched_at_utc).replace("Z", "+00:00"))
    if fetched.utcoffset() is None or fetched > datetime.now(UTC):
        raise ValueError("Source timestamp must be completed and timezone-aware")
    provenance.append(
        {
            "label": label,
            "url": res.url,
            "status": res.status,
            "bytes": len(res.body),
            "sha256": observed_sha256,
            "fetched_at_utc": res.fetched_at_utc,
        }
    )
    if res.status != 200:
        raise RuntimeError(f"{label} query failed: HTTP {res.status}")
    payload = _object(json.loads(res.body.decode("utf-8"), object_pairs_hook=_unique_object))
    if "error" in payload or "ERROR" in payload:
        raise ValueError("Source returned an error object")
    return payload


def _uniprot_hits(payload: dict[str, Any], gene: str) -> list[dict[str, Any]]:
    """A gene_exact search includes synonyms; primary gene identity is separate."""
    rows = _list(payload.get("results"))
    if len(rows) > 3:
        raise ValueError("UniProt response exceeds the declared three-hit query bound")
    hits: list[dict[str, Any]] = []
    seen: set[str] = set()
    for value in rows:
        row = _object(value)
        accession = _text(row.get("primaryAccession"))
        if re.fullmatch(r"[A-Z0-9]{6,10}", accession) is None or accession in seen:
            raise ValueError("Invalid or duplicate UniProt accession")
        seen.add(accession)
        primary_names: list[str] = []
        synonyms: list[str] = []
        for item in _list(row.get("genes", [])):
            entry = _object(item)
            if "geneName" in entry:
                primary_names.append(_text(_object(entry["geneName"]).get("value")))
            synonyms.extend(
                _text(_object(s).get("value")) for s in _list(entry.get("synonyms", []))
            )
        taxon = _object(row["organism"]).get("taxonId") if "organism" in row else None
        if taxon is not None and (type(taxon) is not int or taxon <= 0):
            raise ValueError("Invalid UniProt taxon identity")
        entry_type = _text(row["entryType"]) if "entryType" in row else None
        gene_match = (
            "primary_exact_match"
            if gene in primary_names
            else "synonym_only_match"
            if gene in synonyms
            else "unresolved"
            if not primary_names and not synonyms
            else "no_gene_match"
        )
        scope = (
            "human_reviewed"
            if taxon == 9606 and entry_type == "UniProtKB reviewed (Swiss-Prot)"
            else "unresolved"
            if taxon is None or entry_type is None
            else "outside_query_scope"
        )
        hits.append(
            {
                "accession": accession,
                "primary_gene_names": primary_names,
                "synonyms": synonyms,
                "taxon_id": taxon,
                "entry_type": entry_type,
                "gene_identity_status": gene_match,
                "source_scope_status": scope,
            }
        )
    return hits


def run_toxicology_audit(
    root: Path,
    *,
    out_dir: Path,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Query Reactome, UniProtKB, NCBI ClinVar counts, ChEMBL, and openFDA aggregates."""
    if out_dir.resolve() != out_dir.absolute() or out_dir.exists():
        raise ValueError(
            "Use a fresh, unlinked output directory; historical evidence is not overwritten"
        )
    active_fetcher = fetcher or default_fetcher
    import tempfile

    from t06_vit_day7_benchmark import verify_synthetic_controls

    provenance: list[ProvenanceRecord] = []

    gene_rows: list[dict[str, Any]] = []
    for gene in PANEL_GENES:
        up_q = urllib.parse.urlencode(
            {
                "query": f"(gene_exact:{gene}) AND (organism_id:9606) AND (reviewed:true)",
                "format": "json",
                "size": "3",
            }
        )
        up_json = _response(
            active_fetcher,
            f"https://rest.uniprot.org/uniprotkb/search?{up_q}",
            f"uniprot:{gene}",
            provenance,
        )
        up_hits = _uniprot_hits(up_json, gene)

        cv_q = urllib.parse.urlencode(
            {
                "db": "clinvar",
                "term": f"{gene}[gene] AND pathogenic[clinical_significance]",
                "retmax": "0",
                "retmode": "json",
            }
        )
        cv_json = _response(
            active_fetcher,
            f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?{cv_q}",
            f"clinvar_count:{gene}",
            provenance,
        )
        cv_result = _object(cv_json.get("esearchresult"))
        errorlist = cv_result.get("errorlist")
        if errorlist and any(errorlist.values()):
            raise ValueError("ClinVar returned query errors")
        if "ERROR" in cv_result or "error" in cv_result:
            raise ValueError("ClinVar returned query errors")
        cv_count = _count(cv_result.get("count"))
        gene_rows.append(
            {
                "gene": gene,
                "uniprot_search_hits": up_hits,
                "uniprot_human_reviewed_primary_gene_accessions": [
                    hit["accession"]
                    for hit in up_hits
                    if hit["gene_identity_status"] == "primary_exact_match"
                    and hit["source_scope_status"] == "human_reviewed"
                ],
                "clinvar_pathogenic_query_count": cv_count,
            }
        )

    pathways: list[dict[str, Any]] = []
    for term in PATHWAY_QUERIES:
        rq = urllib.parse.urlencode({"query": term, "species": "Homo sapiens", "types": "Pathway"})
        r_json = _response(
            active_fetcher,
            f"https://reactome.org/ContentService/search/query?{rq}",
            f"reactome:{term}",
            provenance,
        )
        groups = _list(r_json.get("results"))
        entries: list[dict[str, str]] = []
        for grp in groups[:1]:
            for value in _list(_object(grp).get("entries"))[:3]:
                row = _object(value)
                stable_id = _text(row.get("stId"))
                if re.fullmatch(r"R-HSA-[0-9]+", stable_id) is None:
                    raise ValueError("Invalid human Reactome stable identifier")
                entries.append({"stId": stable_id, "name": _text(row.get("name"))})
        pathways.append({"query": term, "search_candidates": entries})

    chem_q = urllib.parse.urlencode({"q": "epinephrine", "limit": "3"})
    chem_json = _response(
        active_fetcher,
        f"https://www.ebi.ac.uk/chembl/api/data/molecule/search.json?{chem_q}",
        "chembl:epinephrine",
        provenance,
    )
    chem_ids = [
        _text(_object(m).get("molecule_chembl_id")) for m in _list(chem_json.get("molecules"))[:3]
    ]
    if any(re.fullmatch(r"CHEMBL[0-9]+", identity) is None for identity in chem_ids):
        raise ValueError("Invalid ChEMBL molecule identifier")

    fda_json = _response(
        active_fetcher,
        "https://api.fda.gov/drug/label.json?search=openfda.generic_name:epinephrine&limit=1",
        "openfda:epinephrine_label_count",
        provenance,
    )
    fda_total = _count(_object(_object(fda_json.get("meta")).get("results")).get("total"))

    with tempfile.TemporaryDirectory() as folder:
        vit_controls = verify_synthetic_controls(Path(folder))

    ref_payload = {
        "schema_version": 2,
        "scope": "T06 bounded public reference queries; not clinical actionability",
        "query_limits": {
            "uniprot": "At most three returned hits per gene query; no complete inventory. Primary gene, synonyms, taxon and review status are separately inspected.",
            "clinvar": "Source-reported query count, not independently gene-mapped causal variants or clinical recommendations.",
            "reactome": "First result group, first three entries; search candidates, not adjudicated biological pathways.",
            "chembl": "First three molecule search candidates; compound identity and clinical use are not adjudicated.",
            "openfda": "Source-reported label query count, not safety or efficacy evidence.",
        },
        "panel_genes": gene_rows,
        "reactome_pathways": pathways,
        "chembl_epinephrine_search_candidate_ids": chem_ids,
        "openfda_epinephrine_label_total": fda_total,
    }
    if out_dir.resolve() != out_dir.absolute():
        raise ValueError("Output parents changed to linked paths")
    out_dir.mkdir(parents=True, exist_ok=False)
    (out_dir / "vit-synthetic-controls-receipt.json").write_text(
        json.dumps(vit_controls, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "toxicology-pgx-reference.json").write_text(
        json.dumps(ref_payload, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "provenance.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "digest_semantics": "Observed same-buffer SHA-256, not a prospectively pinned response identity",
                "requests": provenance,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    readme_lines = [
        "# T06 VIT Day7 benchmark and toxicology reference audit",
        "",
        "Retrieval times are recorded per response in provenance.json. Scope: synthetic-only",
        "Day7 arithmetic and CSV-contract controls plus live public",
        "reference snapshots for Reactome, UniProtKB, ClinVar counts, ChEMBL,",
        "and openFDA label counts. No biological efficacy or clinical",
        "actionability is claimed.",
        "",
        "## Verification and reference summary",
        "",
        f"- VIT equal-visits zero control: {vit_controls['equal_visits_zero_passed']}.",
        "- VIT visit-swap sign reversal control: "
        f"{vit_controls['visit_swap_sign_reversal_passed']}.",
        "- VIT column-permutation invariance control: "
        f"{vit_controls['column_permutation_invariance_passed']}.",
        f"- Toxicology/PGx gene queries inspected: {len(gene_rows)}.",
        f"- Reactome pathway groups queried: {len(pathways)}.",
        f"- openFDA epinephrine label records indexed: {fda_total}.",
        f"- HTTP responses logged with observed SHA-256 digests: {len(provenance)}.",
        "- Gene synonyms are separate from primary-gene matches; missing identity metadata remains unresolved.",
        "- Pathway and compound results are bounded search candidates, not validated biological assignments.",
        "- Counts describe the exact provider query and do not establish clinical actionability.",
        "",
    ]
    (out_dir / "README.md").write_text("\n".join(readme_lines), encoding="utf-8")
    return {
        "genes_audited": len(gene_rows),
        "requests_logged": len(provenance),
        "out_dir": str(out_dir.relative_to(root)) if out_dir.is_relative_to(root) else str(out_dir),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    out_dir = args.out_dir or (root / OUT_DIR_DEFAULT)
    summary = run_toxicology_audit(root, out_dir=out_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
