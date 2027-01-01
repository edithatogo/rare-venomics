#!/usr/bin/env python3
"""Aggregate-only T05.01-T05.03 Sotos/ADNP pairing reconciliation and ontology freeze."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path
from typing import Any, TypedDict, cast

from qualification_manifest import loads_strict_json

MAX_RESPONSE_BYTES = 4 * 1024 * 1024
REACTOME_ID = "R-HSA-4839726"
REACTOME_NAME = "Chromatin organization"
ADNP_LABEL = "ADNP-related multiple congenital anomalies - intellectual disability - autism spectrum disorder"
ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t05-sotos-adnp-reconciliation-2026-12-13"

COHORT_PAIRS = (
    ("Sotos", "GSE191276", "GSE191274", "GSE191277"),
    ("ADNP", "GSE152427", "GSE152421", "GSE152428"),
)

# Distinct GSM totals from the 13 December pairing report in OUT_DIR_DEFAULT.
EXPECTED_GSM_TOTALS = {"GSE191276": 7, "GSE191274": 25, "GSE152427": 57, "GSE152421": 36}
# SHA-256 of sorted distinct GSM accessions, one per line with a final LF.
# Tests rederive all four sets from the registered 8 December assay catalogue.
EXPECTED_GSM_MEMBERSHIP = {
    "GSE152421": "56345072a6c89b2a9105d619eb0675cbebbdb35c5dfdf90c29f03a35906a9cc6",
    "GSE152427": "3e0e186fb50c7eefede409c2100ec3f743997c64f874fcdee12ebd49f3b57934",
    "GSE191274": "23000ad480af2a910796038ba0ad7d1426dd07987a4eaf20dc7df68c9329973c",
    "GSE191276": "002a52f69c07ee2a8239d4b4631274571abb1080cd9517e8a475fed5793167d8",
}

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
            if response.geturl() != url:
                raise RuntimeError("Unreviewed metadata redirect")
            lengths = response.headers.get_all("Content-Length", [])
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if lengths and lengths != [str(len(body))]:
                raise RuntimeError("Incomplete or ambiguous metadata response length")
            status = int(getattr(response, "status", 200))
    except urllib.error.HTTPError as exc:
        with exc:
            if exc.url != url:
                raise RuntimeError("Unreviewed metadata redirect") from None
            body = exc.read(MAX_RESPONSE_BYTES + 1)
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
    return _geo_inventory(soft_text)[:3]


def _geo_inventory(soft_text: str) -> tuple[int, int, set[str], str]:
    """Bind coverage to a source list without returning individual GSM identifiers."""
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
        elif re.match(r"!\s*Sample\s*_\s*geo\s*_\s*accession", line, re.IGNORECASE):
            declared = re.fullmatch(r"!\s*Sample\s*_\s*geo\s*_\s*accession\s*=\s*(GSM[0-9]+)", line)
            if not declared or declared[1] != gsm:
                raise RuntimeError("GEO sample accession disagrees with its record")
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
    membership = hashlib.sha256(("\n".join(sorted(gsms)) + "\n").encode("ascii")).hexdigest()
    return len(gsms), len(covered), biosamples, membership


def _fetch(
    fetcher: Fetcher, provenance: list[ProvenanceRecord], label: str, url: str
) -> FetchResult:
    res = fetcher(url)
    if (
        res.url != url
        or len(res.body) > MAX_RESPONSE_BYTES
        or hashlib.sha256(res.body).hexdigest() != res.sha256
        or type(res.status) is not int
    ):
        raise RuntimeError("Invalid metadata response identity, integrity or size")
    try:
        when = datetime.fromisoformat(res.fetched_at_utc)
    except ValueError:
        raise RuntimeError("Invalid metadata response time") from None
    if when.tzinfo != UTC or when.isoformat() != res.fetched_at_utc:
        raise RuntimeError("Metadata response time must be canonical UTC")
    provenance.append(
        {
            "label": label,
            "url": url,
            "status": res.status,
            "bytes": len(res.body),
            "sha256": res.sha256,
            "fetched_at_utc": when.isoformat(),
        }
    )
    return res


def _records(data: object, key: str) -> list[dict[str, object]]:
    if isinstance(data, dict):
        items = cast(dict[str, object], data).get(key)
        if isinstance(items, list) and all(isinstance(v, dict) for v in cast(list[object], items)):
            return cast(list[dict[str, object]], items)
    raise RuntimeError("Unexpected ontology response structure")


def _ontology_term(body: bytes, query: str, expected: str) -> dict[str, str]:
    payload = loads_strict_json(body.decode("utf-8"))
    response = (
        cast(dict[str, object], payload).get("response") if isinstance(payload, dict) else None
    )
    matches = [d for d in _records(response, "docs") if d.get("obo_id") == expected]
    prefix = expected.partition(":")[0]
    key = expected.replace(":", "_")
    iri = "http://purl.obolibrary.org/obo/" + key
    labels = (query, ADNP_LABEL) if expected == "MONDO:0014379" else (query,)
    if (
        len(matches) != 1
        or matches[0].get("iri") != iri
        or matches[0].get("label") not in labels
        or matches[0].get("is_obsolete", False) is not False
        or matches[0].get("type", "class") != "class"
        or matches[0].get("ontology_name", prefix.lower()) != prefix.lower()
        or matches[0].get("ontology_prefix", prefix) != prefix
        or matches[0].get("short_form", key) != key
    ):
        raise RuntimeError(f"OLS4 did not return expected ontology term {expected} unambiguously")
    return {"obo_id": expected, "label": str(matches[0]["label"]), "iri": iri}


def _chromatin_pathway(body: bytes) -> dict[str, str]:
    payload = loads_strict_json(body.decode("utf-8"))
    matches = [
        (group, item)
        for group in _records(payload, "results")
        for item in _records(group, "entries")
        if item.get("stId") == REACTOME_ID
    ]
    if len(matches) != 1:
        raise RuntimeError("Expected exactly one human chromatin organization pathway")
    group, item = matches[0]
    name = item.get("name")
    if (
        not isinstance(name, str)
        or group.get("typeName", "Pathway") != "Pathway"
        or item.get("type", "Pathway") != "Pathway"
        or item.get("exactType", "Pathway") not in ("Pathway", "TopLevelPathway")
        or (
            item.get("exactType") == "TopLevelPathway"
            and ("typeName" not in group or not {"id", "type", "species"} <= item.keys())
        )
        or item.get("id", REACTOME_ID) != REACTOME_ID
        or item.get("species", ["Homo sapiens"]) != ["Homo sapiens"]
    ):
        raise RuntimeError("Inconsistent human pathway identity")
    # Strip only the service's matched highlighting spans, never arbitrary markup.
    cleaned = re.sub(r'<span class="highlighting"\s*>([^<>]*)</span>', r"\1", name)
    if " ".join(cleaned.split()) != REACTOME_NAME:
        raise RuntimeError("Unexpected label for the human chromatin organization pathway")
    return {"stId": REACTOME_ID, "name": REACTOME_NAME}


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
        m_res = _fetch(active_fetcher, provenance, f"geo_soft:{meth_gse}", meth_url)
        r_res = _fetch(active_fetcher, provenance, f"geo_soft:{rna_gse}", rna_url)
        if m_res.status != 200 or r_res.status != 200:
            raise RuntimeError(f"GEO fetch failed for {cohort}: {m_res.status}/{r_res.status}")
        m_cnt, m_covered, m_bio, m_members = _geo_inventory(
            m_res.body.decode("utf-8", errors="replace")
        )
        r_cnt, r_covered, r_bio, r_members = _geo_inventory(
            r_res.body.decode("utf-8", errors="replace")
        )
        shared_biosamples = len(m_bio & r_bio)
        expected_m = EXPECTED_GSM_TOTALS[meth_gse]
        expected_r = EXPECTED_GSM_TOTALS[rna_gse]
        changed = (m_cnt, r_cnt) != (expected_m, expected_r)
        m_match = m_members == EXPECTED_GSM_MEMBERSHIP[meth_gse]
        r_match = r_members == EXPECTED_GSM_MEMBERSHIP[rna_gse]
        complete = not changed and m_match and r_match and m_covered == m_cnt and r_covered == r_cnt
        if shared_biosamples:
            overlap = "observed_shared" if complete else "observed_shared_partial"
        elif complete:
            overlap = "observed_disjoint"
        else:
            overlap = "unknown"
        pair_rows.append(
            {
                "cohort": cohort,
                "parent_gse": parent_gse,
                "methylation_gse": meth_gse,
                "expected_methylation_gsm_count": expected_m,
                "methylation_gsm_count": m_cnt,
                "methylation_gsms_with_biosample": m_covered,
                "methylation_biosample_count": len(m_bio),
                "rna_gse": rna_gse,
                "expected_rna_gsm_count": expected_r,
                "rna_gsm_count": r_cnt,
                "rna_gsms_with_biosample": r_covered,
                "rna_biosample_count": len(r_bio),
                "methylation_membership_match": m_match,
                "rna_membership_match": r_match,
                "source_total_review_required": changed,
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
        res = _fetch(active_fetcher, provenance, f"ols4:{ontology}:{query}", url)
        if res.status != 200:
            raise RuntimeError(f"OLS4 query failed for {ontology}/{query}: HTTP {res.status}")
        ols_terms.append(
            {
                "ontology": ontology.upper(),
                "query": query,
                **_ontology_term(res.body, query, expected_obo_id),
            }
        )

    reactome_url = "https://reactome.org/ContentService/search/query?" + urllib.parse.urlencode(
        {"query": "chromatin organization", "species": "Homo sapiens", "types": "Pathway"}
    )
    r_res = _fetch(active_fetcher, provenance, "reactome:chromatin_organization", reactome_url)
    if r_res.status != 200:
        raise RuntimeError(f"Reactome query failed: HTTP {r_res.status}")
    reactome_entries = [_chromatin_pathway(r_res.body)]

    pairing_report = {
        "schema_version": 4,
        "scope": "T05.01/T05.02 aggregate GEO pairing reconciliation; zero sample IDs emitted",
        "cohorts": pair_rows,
    }
    ontology_report = {
        "schema_version": 2,
        "scope": "T05.03 live MONDO/UBERON/CL/GO/Reactome ontology freeze",
        "ols4_terms": ols_terms,
        "reactome_pathways": reactome_entries,
        "analysis_family_admitted": False,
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
        "A complete count needs the reviewed lists and a BioSample link for every record.",
        "Observed matches describe only the responses. If membership changes,",
        "they may include records outside the reviewed cohort.",
        "Neither shared nor disjoint BioSample identifiers establish",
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
            "Coverage shows linked records over distinct observed records.",
            "The distinct GSM identifiers must match each list in the 8 December catalogue.",
        ]
    )
    for row in pair_rows:
        for arm in ("methylation", "rna"):
            if not row[f"{arm}_membership_match"]:
                readme_lines.append(
                    f"- Review required for {row[f'{arm}_gse']}. The GSM membership changed."
                )
        if row["source_total_review_required"]:
            readme_lines.append(
                f"- Review required for {row['cohort']}. The 13 December reference has "
                f"{row['expected_methylation_gsm_count']} methylation and "
                f"{row['expected_rna_gsm_count']} RNA records."
            )
    readme_lines.extend(
        [
            "",
            "The exact Reactome identifier and label select one reference pathway.",
            "Search rank does not define an analysis family. No analysis was admitted.",
            "",
            f"- The audit matched {len(ols_terms)} OLS4 terms.",
            f"- It matched {len(reactome_entries)} Reactome pathway.",
            f"- It logged {len(provenance)} HTTP responses with SHA-256 digests.",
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


def _cli_fetch(url: str) -> FetchResult:
    """Name the requested service without logging URLs, bodies or exception text."""
    service = {
        "www.ncbi.nlm.nih.gov": "GEO",
        "www.ebi.ac.uk": "OLS4",
        "reactome.org": "Reactome",
    }.get(urllib.parse.urlsplit(url).netloc)
    if not service:
        raise RuntimeError("Unexpected metadata service")
    print(f"Requesting {service} metadata", file=sys.stderr)
    result = default_fetcher(url)
    if type(result.status) is int and 100 <= result.status <= 599:
        print(f"{service} HTTP {result.status}", file=sys.stderr)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    out_dir = args.out_dir or (root / OUT_DIR_DEFAULT)
    summary = run_reconciliation(root, out_dir=out_dir, fetcher=_cli_fetch)
    print(json.dumps(summary, indent=2))
    return 0


def _cli() -> int:
    try:
        return main()
    except (OSError, ValueError, RuntimeError, HTTPException) as exc:
        reason = (
            "transport or file access"
            if isinstance(exc, (OSError, HTTPException))
            else "validation"
        )
        print(f"T05 metadata reconciliation failed during {reason}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(_cli())
