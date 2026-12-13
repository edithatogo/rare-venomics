#!/usr/bin/env python3
"""Live source-bound T06 clinical toxicology and pharmacogenomics reference audit."""

from __future__ import annotations

import argparse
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
OUT_DIR_DEFAULT = "research/qualification/t06-vit-and-toxicology-reference-2026-12-13"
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


def _record(provenance: list[ProvenanceRecord], label: str, res: FetchResult) -> None:
    provenance.append(
        {
            "label": label,
            "url": res.url,
            "status": res.status,
            "bytes": len(res.body),
            "sha256": res.sha256,
            "fetched_at_utc": res.fetched_at_utc,
        }
    )


def run_toxicology_audit(
    root: Path,
    *,
    out_dir: Path,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Query Reactome, UniProtKB, NCBI ClinVar counts, ChEMBL, and openFDA aggregates."""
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
        up_res = active_fetcher(f"https://rest.uniprot.org/uniprotkb/search?{up_q}")
        _record(provenance, f"uniprot:{gene}", up_res)
        if up_res.status != 200:
            raise RuntimeError(f"UniProt query failed for {gene}: HTTP {up_res.status}")
        up_json = cast(dict[str, Any], json.loads(up_res.body.decode("utf-8")))
        up_hits = [
            str(item.get("primaryAccession", ""))
            for item in cast(list[dict[str, Any]], up_json.get("results", []))
        ]

        cv_q = urllib.parse.urlencode(
            {
                "db": "clinvar",
                "term": f"{gene}[gene] AND pathogenic[clinical_significance]",
                "retmax": "0",
                "retmode": "json",
            }
        )
        cv_res = active_fetcher(
            f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?{cv_q}"
        )
        _record(provenance, f"clinvar_count:{gene}", cv_res)
        if cv_res.status != 200:
            raise RuntimeError(f"ClinVar query failed for {gene}: HTTP {cv_res.status}")
        cv_json = cast(dict[str, Any], json.loads(cv_res.body.decode("utf-8")))
        cv_count = int(cast(dict[str, Any], cv_json.get("esearchresult", {})).get("count", "0"))
        gene_rows.append(
            {
                "gene": gene,
                "uniprot_reviewed_accessions": up_hits,
                "clinvar_pathogenic_count": cv_count,
            }
        )

    pathways: list[dict[str, Any]] = []
    for term in PATHWAY_QUERIES:
        rq = urllib.parse.urlencode({"query": term, "species": "Homo sapiens", "types": "Pathway"})
        r_res = active_fetcher(f"https://reactome.org/ContentService/search/query?{rq}")
        _record(provenance, f"reactome:{term}", r_res)
        if r_res.status != 200:
            raise RuntimeError(f"Reactome query failed for {term}: HTTP {r_res.status}")
        r_json = cast(dict[str, Any], json.loads(r_res.body.decode("utf-8")))
        groups = cast(list[dict[str, Any]], r_json.get("results", []))
        entries: list[dict[str, str]] = []
        for grp in groups[:1]:
            for row in cast(list[dict[str, Any]], grp.get("entries", []))[:3]:
                entries.append({"stId": str(row.get("stId", "")), "name": str(row.get("name", ""))})
        pathways.append({"query": term, "top_pathways": entries})

    chem_q = urllib.parse.urlencode({"q": "epinephrine", "limit": "3"})
    chem_res = active_fetcher(
        f"https://www.ebi.ac.uk/chembl/api/data/molecule/search.json?{chem_q}"
    )
    _record(provenance, "chembl:epinephrine", chem_res)
    if chem_res.status != 200:
        raise RuntimeError(f"ChEMBL query failed: HTTP {chem_res.status}")
    chem_json = cast(dict[str, Any], json.loads(chem_res.body.decode("utf-8")))
    chem_ids = [
        str(m.get("molecule_chembl_id", ""))
        for m in cast(list[dict[str, Any]], chem_json.get("molecules", []))[:3]
    ]

    fda_res = active_fetcher(
        "https://api.fda.gov/drug/label.json?search=openfda.generic_name:epinephrine&limit=1"
    )
    _record(provenance, "openfda:epinephrine_label_count", fda_res)
    if fda_res.status != 200:
        raise RuntimeError(f"openFDA query failed: HTTP {fda_res.status}")
    fda_json = cast(dict[str, Any], json.loads(fda_res.body.decode("utf-8")))
    fda_total = int(
        cast(dict[str, Any], cast(dict[str, Any], fda_json.get("meta", {})).get("results", {})).get(
            "total", 0
        )
    )

    with tempfile.TemporaryDirectory() as folder:
        vit_controls = verify_synthetic_controls(Path(folder))

    ref_payload = {
        "schema_version": 1,
        "scope": "T06 clinical toxicology & PGx source reference; not clinical actionability",
        "panel_genes": gene_rows,
        "reactome_pathways": pathways,
        "chembl_epinephrine_ids": chem_ids,
        "openfda_epinephrine_label_total": fda_total,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "vit-synthetic-controls-receipt.json").write_text(
        json.dumps(vit_controls, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "toxicology-pgx-reference.json").write_text(
        json.dumps(ref_payload, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "provenance.json").write_text(
        json.dumps({"schema_version": 1, "requests": provenance}, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_lines = [
        "# T06 VIT Day7 benchmark and toxicology reference audit",
        "",
        "Date: 13 December 2026 (Australia/Brisbane). Scope: synthetic-only",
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
        f"- Toxicology/PGx genes anchored: {len(gene_rows)}.",
        f"- Reactome pathway groups queried: {len(pathways)}.",
        f"- openFDA epinephrine label records indexed: {fda_total}.",
        f"- HTTP responses logged with observed SHA-256 digests: {len(provenance)}.",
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
