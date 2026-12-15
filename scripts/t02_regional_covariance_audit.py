#!/usr/bin/env python3
"""T02 regional covariance calibration (Brown vs Fisher) and KMT2D pathway freeze."""

from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypedDict, cast

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t02-regional-covariance-2026-12-13"

COMPASS_GENES = ("KMT2D", "KDM6A", "WDR5", "RBBP5", "ASH2L", "DPY30")
OLS_QUERIES = (
    ("mondo", "Kabuki syndrome", "MONDO:0016512"),
    ("go", "histone H3K4 methyltransferase activity", "GO:0042800"),
    ("uberon", "blood", "UBERON:0000178"),
)
BIN_PROBES = (3, 5, 10)
AR1_RHOS = (0.0, 0.3, 0.6, 0.85)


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
    snapshot: str
    fetched_at_utc: str


def default_fetcher(url: str, *, timeout: int = 30) -> FetchResult:
    """Fetch public UniProtKB/OLS4/Reactome metadata with SHA-256 digest."""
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


def brown_fisher_covariance(rho: float) -> float:
    """Kost-McDermott polynomial approximation of cov(-2 ln P_i, -2 ln P_j)."""
    if not 0.0 <= rho <= 1.0:
        raise ValueError(f"Correlation rho must be in [0, 1], got {rho}")
    return 3.263 * rho + 0.710 * (rho**2) + 0.027 * (rho**3)


def evaluate_covariance_calibration() -> dict[str, Any]:
    """Compute Brown scaled chi-squared parameters vs independent Fisher across AR(1) bins."""
    rows: list[dict[str, Any]] = []
    for k in BIN_PROBES:
        expected = 2.0 * k
        var_indep = 4.0 * k
        for rho in AR1_RHOS:
            cov_sum = 0.0
            for i in range(k):
                for j in range(i + 1, k):
                    cov_sum += brown_fisher_covariance(rho ** (j - i))
            var_brown = var_indep + 2.0 * cov_sum
            scale_c = var_brown / (2.0 * expected)
            df_f = (2.0 * (expected**2)) / var_brown
            rows.append(
                {
                    "probe_count": k,
                    "ar1_rho": rho,
                    "expected_stat": expected,
                    "var_independent": var_indep,
                    "var_brown": round(var_brown, 6),
                    "variance_inflation_ratio": round(var_brown / var_indep, 6),
                    "brown_scale_c": round(scale_c, 6),
                    "brown_effective_df": round(df_f, 6),
                }
            )
    return {
        "schema_version": 1,
        "scope": "Closed-form AR(1) Kost-McDermott Brown calibration; no clinical hypothesis test",
        "scenarios": rows,
    }


def _record(
    provenance: list[ProvenanceRecord],
    label: str,
    res: FetchResult,
    out_dir: Path,
) -> None:
    snap_dir = out_dir / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    snap_rel = f"snapshots/{res.sha256}.json"
    (out_dir / snap_rel).write_bytes(res.body)
    provenance.append(
        {
            "label": label,
            "url": res.url,
            "status": res.status,
            "bytes": len(res.body),
            "sha256": res.sha256,
            "snapshot": snap_rel,
            "fetched_at_utc": res.fetched_at_utc,
        }
    )


def run_t02_audit(
    root: Path,
    *,
    out_dir: Path,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Run analytical Brown calibration plus live KMT2D/COMPASS & OLS4/Reactome freeze."""
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Use a fresh --out-dir; refusing to replace {out_dir}")
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_dir.parent) as staging:
        candidate = Path(staging) / "candidate"
        summary = _build_audit(candidate, fetcher or default_fetcher)
        candidate.rename(out_dir)
        return summary


def _build_audit(out_dir: Path, fetch: Fetcher) -> dict[str, Any]:
    provenance: list[ProvenanceRecord] = []

    def active_fetcher(url: str) -> FetchResult:
        response = fetch(url)
        if response.url != url or hashlib.sha256(response.body).hexdigest() != response.sha256:
            raise ValueError("Response URL or digest mismatch")
        return response

    gene_rows: list[dict[str, Any]] = []
    for gene in COMPASS_GENES:
        q = urllib.parse.urlencode(
            {
                "query": f"(gene_exact:{gene}) AND (organism_id:9606) AND (reviewed:true)",
                "fields": "accession,id,gene_names,protein_name,organism_name,reviewed",
                "format": "json",
                "size": "3",
            }
        )
        res = active_fetcher(f"https://rest.uniprot.org/uniprotkb/search?{q}")
        _record(provenance, f"uniprot:{gene}", res, out_dir)
        if res.status != 200:
            raise RuntimeError(f"UniProtKB query failed for {gene}: HTTP {res.status}")
        payload = cast(dict[str, Any], json.loads(res.body.decode("utf-8")))
        accs = [
            str(item.get("primaryAccession", ""))
            for item in cast(list[dict[str, Any]], payload.get("results", []))
            if item.get("primaryAccession")
            and item.get("entryType") == "UniProtKB reviewed (Swiss-Prot)"
            and item.get("organism", {}).get("taxonId") == 9606
            and any(
                entry.get("geneName", {}).get("value") == gene for entry in item.get("genes", [])
            )
        ]
        if not accs:
            raise RuntimeError(f"UniProtKB returned zero reviewed human hits for {gene}")
        gene_rows.append({"gene": gene, "uniprot_reviewed_accessions": accs})

    ols_terms: list[dict[str, str]] = []
    for ont, query, expected_obo_id in OLS_QUERIES:
        params = urllib.parse.urlencode({"q": query, "ontology": ont, "exact": "true", "rows": "5"})
        res = active_fetcher(f"https://www.ebi.ac.uk/ols4/api/search?{params}")
        _record(provenance, f"ols4:{ont}:{query}", res, out_dir)
        if res.status != 200:
            raise RuntimeError(f"OLS4 query failed for {ont}/{query}: HTTP {res.status}")
        docs = cast(
            list[dict[str, Any]],
            cast(dict[str, Any], json.loads(res.body.decode("utf-8")).get("response", {})).get(
                "docs", []
            ),
        )
        matched = next((d for d in docs if d.get("obo_id") == expected_obo_id), None)
        if matched is None or not matched.get("label") or not matched.get("iri"):
            raise RuntimeError(f"OLS4 missing expected term {expected_obo_id} for {query!r}")
        ols_terms.append(
            {
                "ontology": ont.upper(),
                "obo_id": str(matched["obo_id"]),
                "label": str(matched["label"]),
                "iri": str(matched["iri"]),
            }
        )

    rq = urllib.parse.urlencode({"query": "KMT2D", "species": "Homo sapiens", "types": "Pathway"})
    r_res = active_fetcher(f"https://reactome.org/ContentService/search/query?{rq}")
    _record(provenance, "reactome:KMT2D", r_res, out_dir)
    if r_res.status != 200:
        raise RuntimeError(f"Reactome query failed: HTTP {r_res.status}")
    r_json = cast(dict[str, Any], json.loads(r_res.body.decode("utf-8")))
    pathways: list[dict[str, str]] = []
    for grp in cast(list[dict[str, Any]], r_json.get("results", []))[:1]:
        for item in cast(list[dict[str, Any]], grp.get("entries", []))[:5]:
            pathways.append({"stId": str(item.get("stId", "")), "name": str(item.get("name", ""))})
    if not pathways:
        raise RuntimeError("Reactome returned zero pathways for KMT2D")

    calibration = evaluate_covariance_calibration()
    ref_bundle = {
        "schema_version": 1,
        "scope": "KMT2D/COMPASS molecular and pathway reference; T02.results stays in_progress",
        "compass_genes": gene_rows,
        "ols4_terms": ols_terms,
        "reactome_pathways": pathways,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "covariance-calibration.json").write_text(
        json.dumps(calibration, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "kmt2d-pathway-reference.json").write_text(
        json.dumps(ref_bundle, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "provenance.json").write_text(
        json.dumps({"schema_version": 1, "requests": provenance}, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_lines = [
        "# T02 regional covariance calibration and KMT2D reference",
        "",
        f"First response: {provenance[0]['fetched_at_utc']}. Scope: Brown AR(1)",
        "covariance calibration across 3-, 5-, and 10-probe 1 kb bins plus live",
        "UniProtKB, OLS4, and Reactome reference identities for KMT2D/COMPASS.",
        "Does not promote `T02.results` or fit clinical data.",
        "",
        "## Calibration highlights",
        "",
        "| Probes | AR(1) rho | Var ratio (Brown/Indep) | Effective df |",
        "| ---: | ---: | ---: | ---: |",
    ]
    for row in cast(list[dict[str, Any]], calibration["scenarios"]):
        if row["ar1_rho"] in (0.0, 0.85):
            readme_lines.append(
                f"| {row['probe_count']} | {row['ar1_rho']} | {row['variance_inflation_ratio']} | {row['brown_effective_df']} |"
            )
    readme_lines.extend(
        [
            "",
            f"- Reviewed COMPASS genes anchored: {len(gene_rows)}.",
            f"- OLS4 ontology terms frozen: {len(ols_terms)}.",
            f"- Reactome KMT2D pathways indexed: {len(pathways)}.",
            f"- SHA-256-pinned HTTP requests & content-addressed snapshots logged: {len(provenance)}.",
            "",
        ]
    )
    (out_dir / "README.md").write_text("\n".join(readme_lines), encoding="utf-8")
    return {
        "scenarios": len(cast(list[Any], calibration["scenarios"])),
        "genes_audited": len(gene_rows),
        "requests_logged": len(provenance),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out-dir", type=Path, required=True, help="New directory for this freeze")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    out_dir = root / args.out_dir
    summary = run_t02_audit(root, out_dir=out_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
