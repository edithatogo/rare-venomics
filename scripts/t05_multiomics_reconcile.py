#!/usr/bin/env python3
"""Aggregate-only T05.01-T05.03 Sotos/ADNP pairing reconciliation and ontology freeze."""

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
OUT_DIR_DEFAULT = "research/qualification/t05-sotos-adnp-reconciliation-2026-12-13"

COHORT_PAIRS = (
    ("Sotos", "GSE191276", "GSE191274", "GSE191277"),
    ("ADNP", "GSE152427", "GSE152421", ""),
)

OLS_QUERIES = (
    ("mondo", "Sotos syndrome", "MONDO:0019349"),
    ("mondo", "Helsmoortel-Van der Aa syndrome", "MONDO:0014379"),
    ("uberon", "blood", "UBERON:0000178"),
    ("cl", "peripheral blood mononuclear cell", "CL:2000001"),
    ("go", "histone H3K36 methyltransferase activity", "GO:0046975"),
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
    """Fetch public GEO/OLS/Reactome bytes with SHA-256 digest."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "rare-venomics-audit/1.0 (+https://github.com/edithatogo/rare-venomics)",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            status = int(getattr(response, "status", 200))
    except urllib.error.HTTPError as exc:
        with exc:
            body = exc.read()
            status = int(exc.code)
    return FetchResult(
        url=url,
        status=status,
        body=body,
        sha256=hashlib.sha256(body).hexdigest(),
        fetched_at_utc=datetime.now(UTC).isoformat(),
    )


def parse_geo_soft_biosamples(soft_text: str) -> tuple[int, int, set[str]]:
    """Count distinct GSMs and covered GSMs separately from distinct BioSamples."""
    gsms: set[str] = set()
    covered: set[str] = set()
    biosamples: set[str] = set()
    gsm = None
    soft_text = soft_text.removeprefix("\ufeff")
    if "\ufeff" in soft_text or "\ufffd" in soft_text:
        raise RuntimeError("Invalid GEO SOFT encoding")
    for raw_line in soft_text.splitlines():
        line = raw_line.strip()
        if line.startswith("^"):
            gsm = None
            if re.match(r"\^\s*SAMPLE", line, re.IGNORECASE):
                header = re.fullmatch(r"\^\s*SAMPLE\s*=\s*(GSM[0-9]+)", line)
                if not header:
                    raise RuntimeError("Invalid GEO SOFT sample accession")
                gsm = header[1]
                gsms.add(gsm)
        elif gsm and re.match(r"!\s*Sample\s*_\s*relation", line, re.IGNORECASE):
            if not re.search(r"Bio\s*Sample|SAM(?:N|EA|D)[0-9]", line, re.IGNORECASE):
                continue
            relation = re.fullmatch(
                r"!\s*Sample\s*_\s*relation\s*=\s*Bio\s*Sample\s*:\s*"
                r"(?:https?://[^/\s?#]+/(?:[^/\s?#]+/)*)?(SAM(?:N|EA|D)[0-9]+)/?",
                line,
            )
            if not relation:
                raise RuntimeError("Invalid GEO SOFT BioSample relation")
            covered.add(gsm)
            biosamples.add(relation[1])
    if not gsms:
        raise RuntimeError("GEO SOFT response contained zero ^SAMPLE records")
    return len(gsms), len(covered), biosamples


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


def run_reconciliation(
    root: Path,
    *,
    out_dir: Path,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Run live T05 GEO aggregate pairing reconciliation and OLS4/Reactome ontology freeze."""
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError("Existing output path; select a fresh --out-dir")
    active_fetcher = fetcher or default_fetcher
    provenance: list[ProvenanceRecord] = []
    pair_rows: list[dict[str, Any]] = []
    for cohort, meth_gse, rna_gse, parent_gse in COHORT_PAIRS:
        meth_url = f"https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc={meth_gse}&targ=gsm&form=text&view=brief"
        rna_url = f"https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc={rna_gse}&targ=gsm&form=text&view=brief"
        m_res = active_fetcher(meth_url)
        _record(provenance, f"geo_soft:{meth_gse}", m_res)
        r_res = active_fetcher(rna_url)
        _record(provenance, f"geo_soft:{rna_gse}", r_res)
        if m_res.status != 200 or r_res.status != 200:
            raise RuntimeError(f"GEO fetch failed for {cohort}: {m_res.status}/{r_res.status}")
        m_cnt, m_covered, m_bio = parse_geo_soft_biosamples(
            m_res.body.decode("utf-8", errors="replace")
        )
        r_cnt, r_covered, r_bio = parse_geo_soft_biosamples(
            r_res.body.decode("utf-8", errors="replace")
        )
        shared_biosamples = len(m_bio & r_bio)
        complete = m_covered == m_cnt and r_covered == r_cnt
        if shared_biosamples:
            overlap = "observed_shared" if complete else "observed_shared_partial"
        elif complete:
            overlap = "observed_disjoint"
        else:
            overlap = "unknown"
        pair_rows.append(
            {
                "cohort": cohort,
                "parent_gse": parent_gse or None,
                "methylation_gse": meth_gse,
                "methylation_gsm_count": m_cnt,
                "methylation_gsms_with_biosample": m_covered,
                "methylation_biosample_count": len(m_bio),
                "rna_gse": rna_gse,
                "rna_gsm_count": r_cnt,
                "rna_gsms_with_biosample": r_covered,
                "rna_biosample_count": len(r_bio),
                "biosample_overlap": overlap,
                "observed_shared_biosample_count": shared_biosamples,
                "shared_biosample_count": shared_biosamples if complete else None,
                "sample_wise_correlation_admitted": False,
                "disposition": "Biological pairing unresolved; no sample-wise inference admitted.",
            }
        )

    ols_terms: list[dict[str, str]] = []
    for ontology, query, expected_obo_id in OLS_QUERIES:
        params = urllib.parse.urlencode(
            {"q": query, "ontology": ontology, "exact": "true", "rows": "5"}
        )
        url = f"https://www.ebi.ac.uk/ols4/api/search?{params}"
        res = active_fetcher(url)
        _record(provenance, f"ols4:{ontology}:{query}", res)
        if res.status != 200:
            raise RuntimeError(f"OLS4 query failed for {ontology}/{query}: HTTP {res.status}")
        payload = cast(dict[str, Any], json.loads(res.body.decode("utf-8")))
        docs = cast(
            list[dict[str, Any]],
            cast(dict[str, Any], payload.get("response", {})).get("docs", []),
        )
        matched = next((d for d in docs if d.get("obo_id") == expected_obo_id), None)
        if matched is None or not matched.get("label") or not matched.get("iri"):
            raise RuntimeError(
                f"OLS4 did not return expected ontology term {expected_obo_id} for {query!r}"
            )
        ols_terms.append(
            {
                "ontology": ontology.upper(),
                "query": query,
                "obo_id": str(matched["obo_id"]),
                "label": str(matched["label"]),
                "iri": str(matched["iri"]),
            }
        )

    reactome_url = "https://reactome.org/ContentService/search/query?" + urllib.parse.urlencode(
        {"query": "chromatin organization", "species": "Homo sapiens", "types": "Pathway"}
    )
    r_res = active_fetcher(reactome_url)
    _record(provenance, "reactome:chromatin_organization", r_res)
    if r_res.status != 200:
        raise RuntimeError(f"Reactome query failed: HTTP {r_res.status}")
    r_json = cast(dict[str, Any], json.loads(r_res.body.decode("utf-8")))
    reactome_entries: list[dict[str, str]] = []
    for grp in cast(list[dict[str, Any]], r_json.get("results", []))[:1]:
        for item in cast(list[dict[str, Any]], grp.get("entries", []))[:3]:
            reactome_entries.append(
                {"stId": str(item.get("stId", "")), "name": str(item.get("name", ""))}
            )

    pairing_report = {
        "schema_version": 2,
        "scope": "T05.01/T05.02 aggregate GEO pairing reconciliation; zero sample IDs emitted",
        "cohorts": pair_rows,
    }
    ontology_report = {
        "schema_version": 1,
        "scope": "T05.03 live MONDO/UBERON/CL/GO/Reactome ontology freeze",
        "ols4_terms": ols_terms,
        "reactome_pathways": reactome_entries,
    }

    out_dir.mkdir(parents=True, exist_ok=False)
    for filename, report in (
        ("pairing-reconciliation.json", pairing_report),
        ("ontology-freeze.json", ontology_report),
        ("provenance.json", {"schema_version": 1, "requests": provenance}),
    ):
        with (out_dir / filename).open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
    readme_lines = [
        "# T05 Sotos and ADNP pairing reconciliation and ontology freeze",
        "",
        "Scope: T05.01-T05.03",
        "aggregate GEO BioSample overlap check and live EMBL-EBI OLS4 / Reactome",
        "ontology term freeze. No individual sample IDs or cross-modal fits are",
        "published here.",
        "",
        "## Cohort pairing summary",
        "",
        "GSM coverage is records with a BioSample accession / total records.",
        "With incomplete coverage, observed matches are a lower bound and zero",
        "leaves overlap unknown. Neither shared nor disjoint identifiers establish",
        "biological pairing or independence. No sample-wise inference is admitted.",
        "",
        "| Cohort | Methylation | RNA-seq | Observed shared IDs | BioSample overlap |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for row in pair_rows:
        readme_lines.append(
            f"| {row['cohort']} | {row['methylation_gsms_with_biosample']}/{row['methylation_gsm_count']} "
            f"| {row['rna_gsms_with_biosample']}/{row['rna_gsm_count']} "
            f"| {row['observed_shared_biosample_count']} | {row['biosample_overlap']} |"
        )
    readme_lines.extend(
        [
            "",
            f"- Frozen OLS4 ontology terms: {len(ols_terms)}.",
            f"- Frozen Reactome pathways: {len(reactome_entries)}.",
            f"- SHA-256-pinned HTTP requests logged: {len(provenance)}.",
            "",
        ]
    )
    with (out_dir / "README.md").open("x", encoding="utf-8") as stream:
        stream.write("\n".join(readme_lines))
    return {
        "cohorts_audited": len(pair_rows),
        "terms_frozen": len(ols_terms),
        "requests_logged": len(provenance),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    out_dir = args.out_dir or (root / OUT_DIR_DEFAULT)
    summary = run_reconciliation(root, out_dir=out_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
