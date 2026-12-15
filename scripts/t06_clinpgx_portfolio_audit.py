#!/usr/bin/env python3
"""Live source-bound T06 ClinPGx and clinical toxicology reference portfolio audit."""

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
OUT_DIR_DEFAULT = "research/qualification/t06-clinpgx-portfolio-2026-12-13"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024

CPIC_GENE_SYMBOLS = (
    "CYP2D6",
    "CYP2C19",
    "SLCO1B1",
    "HLA-B",
    "DPYD",
    "TPMT",
    "NUDT15",
    "VKORC1",
    "G6PD",
    "UGT1A1",
)
CPIC_GENE_FIELDS = (
    "symbol",
    "hgncid",
    "ncbiid",
    "clinpgxid",
    "ensemblid",
    "lookupmethod",
    "version",
)
CPIC_GUIDELINE_LIMIT = 20
TOXPROT_QUERY = "(keyword:KW-0800) AND (taxonomy_id:33208) AND (reviewed:true)"
TOXPROT_LIMIT = 5
GTOPDB_TARGET_SYMBOLS = ("SCN9A", "CACNA1A", "CHRNA7", "F2", "KIT")

AUDIT_SCOPE = (
    "Live source-bound T06 ClinPGx/CPIC, UniProtKB Tox-Prot, and IUPHAR/GtoPdb metadata audit "
    "plus Issue #117 18-source disposition matrix; does not promote T06.pgx_reference or "
    "T06.toxicology_sources or admit clinical use."
)

SOURCE_DISPOSITION_MATRIX: tuple[dict[str, str], ...] = (
    {
        "resource": "ClinPGx/PharmGKB",
        "category": "clinpgx_ecosystem",
        "owner": "T06",
        "live_probe_status": "referenced_via_cpic_clinpgxid_and_urls",
        "disposition": "held_pending_rights_verification",
        "rights_and_availability": (
            "Registry notes CC BY-SA 4.0 for certain archives, not byte-verified here; "
            "retain legacy PharmGKB IDs as provenance only."
        ),
        "safety_boundary": (
            "No bulk data acquisition, automated scraping, or clinical treatment advice."
        ),
    },
    {
        "resource": "PharmCAT",
        "category": "clinpgx_ecosystem",
        "owner": "T06",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "held_pending_consumer_and_rights_gate",
        "rights_and_availability": (
            "Upstream MPL-2.0 software does not govern bundled external data sources."
        ),
        "safety_boundary": (
            "No fork, no software execution, no personal genotype upload, and no custom rules."
        ),
    },
    {
        "resource": "CPIC",
        "category": "clinpgx_ecosystem",
        "owner": "T06",
        "live_probe_status": "live_http_200",
        "disposition": "metadata_audited_not_promoted",
        "rights_and_availability": (
            "Public REST API metadata reachable; schema replaced pharmgkbid with clinpgxid."
        ),
        "safety_boundary": (
            "Reference metadata only; does not promote T06.pgx_reference or admit clinical use."
        ),
    },
    {
        "resource": "PharmDOG",
        "category": "clinpgx_ecosystem",
        "owner": "T06",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "excluded_from_automation_manual_reference_only",
        "rights_and_availability": "Interactive ClinPGx web tool; not a bulk data distribution.",
        "safety_boundary": (
            "Manual presentation reference only; no automation, genotype upload, or deployment."
        ),
    },
    {
        "resource": "GSI",
        "category": "clinpgx_ecosystem",
        "owner": "T06",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "excluded_from_automation_manual_reference_only",
        "rights_and_availability": "Interactive ClinPGx web tool; not a bulk data distribution.",
        "safety_boundary": (
            "Manual guidance-comparison reference only; no automation or clinical advice."
        ),
    },
    {
        "resource": "PharmVar",
        "category": "clinpgx_ecosystem",
        "owner": "T06",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "held_pending_key_and_terms_verification",
        "rights_and_availability": (
            "Public downloads and key-gated beta API; no API key requested in this increment."
        ),
        "safety_boundary": "Human nomenclature reference only; structural alleles may be absent.",
    },
    {
        "resource": "ClinGen/ClinVar",
        "category": "clinpgx_ecosystem",
        "owner": "T01/T06",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "deferred_to_shared_t01_t06_owner",
        "rights_and_availability": "Public NCBI/ClinGen reference metadata; ClinPGx affiliate.",
        "safety_boundary": (
            "Retain review status and conflicts; Mendelian pathogenicity is not drug response."
        ),
    },
    {
        "resource": "regulatory/guideline sources",
        "category": "clinpgx_ecosystem",
        "owner": "T06",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "held_pending_per_source_terms_review",
        "rights_and_availability": (
            "DPWG, FDA PGx tables, and related authorities require per-source terms verification."
        ),
        "safety_boundary": (
            "Comparison of evidence standards only; no prescribing rule execution."
        ),
    },
    {
        "resource": "CTD",
        "category": "toxicology_and_cross_condition",
        "owner": "T06/T08",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "held_pending_rights_verification",
        "rights_and_availability": (
            "Direct CTD terms not retrieved in planning review; acquisition remains held."
        ),
        "safety_boundary": (
            "Clinical exposure/disease metadata only; no mechanistic or target network integration."
        ),
    },
    {
        "resource": "T3DB",
        "category": "toxicology_and_cross_condition",
        "owner": "V01/T08",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "held_pending_permission_and_scope_gate",
        "rights_and_availability": (
            "Downloads page states commercial reuse or redistribution requires explicit permission."
        ),
        "safety_boundary": (
            "Clinical naming metadata only; exclude targets, mechanisms, structures, and potency."
        ),
    },
    {
        "resource": "Tox-Prot",
        "category": "toxicology_and_cross_condition",
        "owner": "V02",
        "live_probe_status": "live_http_200",
        "disposition": "metadata_audited_not_promoted",
        "rights_and_availability": (
            "Reviewed UniProtKB Swiss-Prot KW-0800 Metazoa (taxonomy_id:33208) metadata accessible under UniProt attribution."
        ),
        "safety_boundary": (
            "Accession, taxon, and protein name only; no sequence, binding, or toxicity prediction."
        ),
    },
    {
        "resource": "VenomZone",
        "category": "toxicology_and_cross_condition",
        "owner": "V02",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "metadata_index_only_overlaps_toxprot",
        "rights_and_availability": (
            "ExPASy portal index linked to Tox-Prot; not an independent evidence source."
        ),
        "safety_boundary": "Taxonomy/citation cross-check only; no activity or target joins.",
    },
    {
        "resource": "ConoServer",
        "category": "toxicology_and_cross_condition",
        "owner": "V02",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "held_pending_availability_and_terms",
        "rights_and_availability": "Live availability and redistribution terms not verified.",
        "safety_boundary": (
            "Species and bibliographic metadata only; no molecular data or prediction tools."
        ),
    },
    {
        "resource": "ArachnoServer",
        "category": "toxicology_and_cross_condition",
        "owner": "V02",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "held_pending_availability_and_terms",
        "rights_and_availability": "Live availability and redistribution terms not verified.",
        "safety_boundary": (
            "Graded taxonomic and citation metadata only; no molecular data or prediction tools."
        ),
    },
    {
        "resource": "VenomsBase",
        "category": "toxicology_and_cross_condition",
        "owner": "V02",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "literature_tracking_only_no_service",
        "rights_and_availability": (
            "Published FAIR vision paper only; no deployed API or service verified."
        ),
        "safety_boundary": "Interoperability/provenance tracking only; no new service integration.",
    },
    {
        "resource": "IUPHAR/GtoPdb",
        "category": "toxicology_and_cross_condition",
        "owner": "T06",
        "live_probe_status": "live_http_401_api_key_required",
        "disposition": "unavailable_without_api_key",
        "rights_and_availability": (
            "Database ODbL / contents CC BY-SA 4.0 per publisher; REST endpoints returned HTTP 401 "
            "requiring API key registration."
        ),
        "safety_boundary": (
            "Therapeutic-drug naming metadata only; no venom/chemical target or binding integration."
        ),
    },
    {
        "resource": "gnomAD",
        "category": "toxicology_and_cross_condition",
        "owner": "T01/T06",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "held_pending_release_and_consumer_gate",
        "rights_and_availability": (
            "Public aggregate population frequencies; verify current release and terms."
        ),
        "safety_boundary": (
            "Aggregate coverage/frequency context only; no individual ancestry or genotype upload."
        ),
    },
    {
        "resource": "Open TG-GATEs",
        "category": "toxicology_and_cross_condition",
        "owner": "T06/T05",
        "live_probe_status": "not_queried_in_increment",
        "disposition": "held_offline_archive_unverified",
        "rights_and_availability": (
            "Registry reports original site offline in Oct 2026; archived copies not verified."
        ),
        "safety_boundary": (
            "Study-design metadata only; no payload acquisition, potency, or clinical inference."
        ),
    },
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
    snapshot: str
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
        with exc:
            body = exc.read(MAX_RESPONSE_BYTES + 1)
            status = int(exc.code)
    return FetchResult(
        url=url,
        status=status,
        body=body,
        sha256=hashlib.sha256(body).hexdigest(),
        fetched_at_utc=datetime.now(UTC).isoformat(),
    )


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate source JSON key: {key}")
        result[key] = value
    return result


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("Expected a source JSON object")
    return cast(dict[str, Any], value)


def _list(value: object) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError("Expected an explicit source JSON list")
    return cast(list[Any], value)


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected nonblank source text")
    return value.strip()


def _parse_json(body: bytes) -> object:
    return cast(object, json.loads(body.decode("utf-8"), object_pairs_hook=_unique_object))


def _fetch_and_snapshot(
    fetcher: Fetcher,
    url: str,
    label: str,
    out_dir: Path,
    provenance: list[ProvenanceRecord],
) -> tuple[int, bytes]:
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

    snap_dir = out_dir / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    snap_rel = f"snapshots/{observed_sha256}.json"
    snap_path = out_dir / snap_rel
    if snap_path.exists():
        if snap_path.read_bytes() != res.body:
            raise ValueError(f"Snapshot SHA-256 content mismatch for {snap_rel}")
    else:
        snap_path.write_bytes(res.body)

    provenance.append(
        {
            "label": label,
            "url": res.url,
            "status": res.status,
            "bytes": len(res.body),
            "sha256": observed_sha256,
            "snapshot": snap_rel,
            "fetched_at_utc": res.fetched_at_utc,
        }
    )
    return res.status, res.body


def _fetch_required_json(
    fetcher: Fetcher,
    url: str,
    label: str,
    out_dir: Path,
    provenance: list[ProvenanceRecord],
) -> object:
    status, body = _fetch_and_snapshot(fetcher, url, label, out_dir, provenance)
    if status != 200:
        raise RuntimeError(f"{label} query failed: HTTP {status}")
    parsed = _parse_json(body)
    if isinstance(parsed, dict):
        parsed_obj = cast(dict[str, Any], parsed)
        if "error" in parsed_obj or "ERROR" in parsed_obj:
            raise ValueError(f"{label} returned an error object")
    return cast(object, parsed)


def _cpic_genes_url() -> str:
    select = ",".join(CPIC_GENE_FIELDS)
    symbols = ",".join(CPIC_GENE_SYMBOLS)
    return f"https://api.cpicpgx.org/v1/gene?select={select}&symbol=in.({symbols})"


def _cpic_guidelines_url() -> str:
    return (
        f"https://api.cpicpgx.org/v1/guideline?select=id,name,url"
        f"&order=id.asc&limit={CPIC_GUIDELINE_LIMIT}"
    )


def _toxprot_url() -> str:
    query = urllib.parse.urlencode(
        {
            "query": TOXPROT_QUERY,
            "fields": "accession,id,organism_name,protein_name",
            "format": "json",
            "size": str(TOXPROT_LIMIT),
        }
    )
    return f"https://rest.uniprot.org/uniprotkb/search?{query}"


def _gtopdb_url(symbol: str) -> str:
    query = urllib.parse.urlencode({"geneSymbol": symbol})
    return f"https://www.guidetopharmacology.org/services/targets?{query}"


def _extract_cpic_genes(raw: object) -> list[dict[str, Any]]:
    rows = _list(raw)
    if not rows:
        raise ValueError("CPIC gene query returned zero records")
    extracted: list[dict[str, Any]] = []
    seen_symbols: set[str] = set()
    for item in rows:
        obj = _object(item)
        symbol = _text(obj.get("symbol"))
        seen_symbols.add(symbol)
        extracted.append(
            {
                "symbol": symbol,
                "hgncid": _text(obj.get("hgncid")),
                "ncbiid": _text(obj.get("ncbiid")),
                "clinpgxid": _text(obj.get("clinpgxid")),
                "ensemblid": _text(obj.get("ensemblid")),
                "lookupmethod": _text(obj.get("lookupmethod")),
                "version": obj.get("version"),
            }
        )
    missing = [sym for sym in CPIC_GENE_SYMBOLS if sym not in seen_symbols]
    if missing:
        raise ValueError(f"CPIC gene query missing symbols: {', '.join(missing)}")
    extracted.sort(key=lambda row: str(row["symbol"]))
    return extracted


def _extract_cpic_guidelines(raw: object) -> list[dict[str, Any]]:
    rows = _list(raw)
    if not rows:
        raise ValueError("CPIC guideline query returned zero records")
    extracted: list[dict[str, Any]] = []
    for item in rows:
        obj = _object(item)
        gid = obj.get("id")
        if type(gid) is not int or gid <= 0:
            raise ValueError("CPIC guideline id must be a positive integer")
        url = _text(obj.get("url"))
        if not url.startswith("https://"):
            raise ValueError("CPIC guideline url must use https")
        extracted.append(
            {
                "id": gid,
                "name": _text(obj.get("name")),
                "url": url,
            }
        )
    return extracted


def _extract_toxprot_entries(raw: object) -> list[dict[str, Any]]:
    payload = _object(raw)
    results = _list(payload.get("results"))
    if not results:
        raise ValueError("UniProtKB Tox-Prot query returned zero reviewed entries")
    entries: list[dict[str, Any]] = []
    for item in results:
        obj = _object(item)
        organism = _object(obj.get("organism"))
        taxon_id = organism.get("taxonId")
        if type(taxon_id) is not int or taxon_id <= 0:
            raise ValueError("Tox-Prot entry missing positive taxonId")
        protein_desc = _object(obj.get("proteinDescription"))
        rec_name = _object(protein_desc.get("recommendedName"))
        full_name = _object(rec_name.get("fullName"))
        entries.append(
            {
                "primary_accession": _text(obj.get("primaryAccession")),
                "uniprot_id": _text(obj.get("uniProtkbId")),
                "entry_type": _text(obj.get("entryType")),
                "organism_name": _text(organism.get("scientificName")),
                "taxon_id": taxon_id,
                "protein_name": _text(full_name.get("value")),
            }
        )
    return entries


def _probe_gtopdb(
    fetcher: Fetcher,
    out_dir: Path,
    provenance: list[ProvenanceRecord],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for symbol in GTOPDB_TARGET_SYMBOLS:
        url = _gtopdb_url(symbol)
        status, body = _fetch_and_snapshot(
            fetcher, url, f"gtopdb:target:{symbol}", out_dir, provenance
        )
        if status == 200:
            parsed = _parse_json(body)
            target_items = _list(parsed)
            compact_targets = [
                {
                    "target_id": _object(t).get("targetId"),
                    "name": _text(_object(t).get("name")),
                    "type": _text(_object(t).get("type")),
                }
                for t in target_items[:5]
            ]
            rows.append(
                {
                    "symbol": symbol,
                    "url": url,
                    "http_status": status,
                    "available": True,
                    "target_count": len(target_items),
                    "targets": compact_targets,
                    "disposition": "metadata_observed_not_promoted",
                }
            )
        else:
            api_msg = ""
            parsed_err: object = None
            try:
                parsed_err = _parse_json(body)
            except (UnicodeDecodeError, ValueError):
                parsed_err = None
            if isinstance(parsed_err, dict):
                msg_val = cast(dict[str, Any], parsed_err).get("message")
                if isinstance(msg_val, str):
                    api_msg = msg_val.strip()
            rows.append(
                {
                    "symbol": symbol,
                    "url": url,
                    "http_status": status,
                    "available": False,
                    "target_count": 0,
                    "targets": [],
                    "api_message": api_msg,
                    "disposition": (
                        "unavailable_without_api_key"
                        if status == 401
                        else f"unavailable_http_{status}"
                    ),
                }
            )
    return rows


def _prepare_output_dir(out_dir: Path, *, overwrite: bool) -> None:
    if out_dir.resolve() != out_dir.absolute():
        raise ValueError("Output directory or parent path contains a symlink")
    if out_dir.exists():
        if not overwrite:
            raise FileExistsError(
                f"Output directory already exists (pass --overwrite to replace): {out_dir}"
            )
        snap_dir = out_dir / "snapshots"
        if snap_dir.exists():
            for stale_snap in snap_dir.glob("*.json"):
                stale_snap.unlink()
        for filename in ("portfolio-audit.json", "provenance.json", "README.md"):
            (out_dir / filename).unlink(missing_ok=True)
    else:
        out_dir.mkdir(parents=True, exist_ok=False)


def _render_readme(
    *,
    cpic_genes: list[dict[str, Any]],
    cpic_guidelines: list[dict[str, Any]],
    toxprot_entries: list[dict[str, Any]],
    gtopdb_rows: list[dict[str, Any]],
    provenance: list[ProvenanceRecord],
) -> str:
    gtopdb_statuses = sorted({int(row["http_status"]) for row in gtopdb_rows})
    status_summary = ", ".join(str(code) for code in gtopdb_statuses)
    lines = [
        "# T06 ClinPGx and clinical toxicology portfolio audit",
        "",
        "Dated metadata audit advancing issue #117. Scope: live metadata",
        "snapshots and static rights/availability dispositions only. This audit",
        "does not promote `T06.pgx_reference` or `T06.toxicology_sources` or",
        "admit clinical use, prescribing advice, or personal genotype upload.",
        "",
        "## Observed API probes and schema notes",
        "",
        f"- CPIC genes queried (HTTP 200): {len(cpic_genes)} of {len(CPIC_GENE_SYMBOLS)}.",
        f"- CPIC guidelines sampled (HTTP 200): {len(cpic_guidelines)}.",
        "- CPIC `/v1/gene` schema note: legacy `pharmgkbid` and `cpicstatus`",
        "  fields are replaced by `clinpgxid`, `lookupmethod`, and `version`.",
        f"- UniProtKB Tox-Prot reviewed entries (HTTP 200): {len(toxprot_entries)}.",
        f"- IUPHAR/GtoPdb queries logged: {len(gtopdb_rows)} (HTTP {status_summary}).",
        "- IUPHAR/GtoPdb note: HTTP 401 records API-key gating cleanly without",
        "  requesting credentials or asserting target pharmacology.",
        f"- Provenance requests logged in provenance.json: {len(provenance)}.",
        "",
        "## Issue #117 disposition coverage",
        "",
        f"- Static disposition matrix entries: {len(SOURCE_DISPOSITION_MATRIX)}.",
        "- Artifacts: [portfolio-audit.json](portfolio-audit.json) and",
        "  [provenance.json](provenance.json).",
        "",
    ]
    return "\n".join(lines)


def run_clinpgx_portfolio_audit(
    root: Path,
    *,
    out_dir: Path,
    overwrite: bool = False,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Execute fail-closed T06 ClinPGx/Tox-Prot/GtoPdb metadata audit and write artifacts."""
    active_fetcher = fetcher or default_fetcher
    _prepare_output_dir(out_dir, overwrite=overwrite)
    provenance: list[ProvenanceRecord] = []

    cpic_genes_raw = _fetch_required_json(
        active_fetcher, _cpic_genes_url(), "cpic:genes", out_dir, provenance
    )
    cpic_genes = _extract_cpic_genes(cpic_genes_raw)

    cpic_guidelines_raw = _fetch_required_json(
        active_fetcher, _cpic_guidelines_url(), "cpic:guidelines", out_dir, provenance
    )
    cpic_guidelines = _extract_cpic_guidelines(cpic_guidelines_raw)

    toxprot_raw = _fetch_required_json(
        active_fetcher, _toxprot_url(), "uniprot:tox_prot", out_dir, provenance
    )
    toxprot_entries = _extract_toxprot_entries(toxprot_raw)

    gtopdb_rows = _probe_gtopdb(active_fetcher, out_dir, provenance)

    audit_payload: dict[str, Any] = {
        "schema_version": 1,
        "issue_ref": "#117",
        "scope": AUDIT_SCOPE,
        "safety_boundaries": [
            "Metadata and rights/availability qualification only.",
            "Does not promote T06.pgx_reference or T06.toxicology_sources.",
            "Does not admit clinical use, prescribing advice, or personal genotype upload.",
            "No toxin sequence payload, target binding, or activity/interaction prediction.",
        ],
        "cpic_api": {
            "schema_observation": (
                "CPIC /v1/gene replaced legacy pharmgkbid and cpicstatus columns with "
                "clinpgxid, lookupmethod, and version."
            ),
            "genes_queried": list(CPIC_GENE_SYMBOLS),
            "genes": cpic_genes,
            "guidelines_limit": CPIC_GUIDELINE_LIMIT,
            "guidelines": cpic_guidelines,
        },
        "tox_prot_api": {
            "query": TOXPROT_QUERY,
            "limit": TOXPROT_LIMIT,
            "entries": toxprot_entries,
        },
        "gtopdb_api": {
            "symbols_queried": list(GTOPDB_TARGET_SYMBOLS),
            "results": gtopdb_rows,
        },
        "source_disposition_matrix": list(SOURCE_DISPOSITION_MATRIX),
        "summary": {
            "cpic_genes_returned": len(cpic_genes),
            "cpic_guidelines_returned": len(cpic_guidelines),
            "toxprot_entries_returned": len(toxprot_entries),
            "gtopdb_queries_logged": len(gtopdb_rows),
            "gtopdb_available_count": sum(1 for row in gtopdb_rows if row["available"]),
            "disposition_matrix_entries": len(SOURCE_DISPOSITION_MATRIX),
            "requests_logged": len(provenance),
        },
    }

    (out_dir / "portfolio-audit.json").write_text(
        json.dumps(audit_payload, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "provenance.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "digest_semantics": (
                    "Observed response-body SHA-256 paired with content-addressed snapshots"
                ),
                "requests": provenance,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    readme_text = _render_readme(
        cpic_genes=cpic_genes,
        cpic_guidelines=cpic_guidelines,
        toxprot_entries=toxprot_entries,
        gtopdb_rows=gtopdb_rows,
        provenance=provenance,
    )
    (out_dir / "README.md").write_text(readme_text, encoding="utf-8")

    return {
        "cpic_genes": len(cpic_genes),
        "cpic_guidelines": len(cpic_guidelines),
        "toxprot_entries": len(toxprot_entries),
        "gtopdb_queries": len(gtopdb_rows),
        "disposition_entries": len(SOURCE_DISPOSITION_MATRIX),
        "requests_logged": len(provenance),
        "out_dir": str(out_dir.relative_to(root)) if out_dir.is_relative_to(root) else str(out_dir),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    out_dir = args.out_dir or (root / OUT_DIR_DEFAULT)
    summary = run_clinpgx_portfolio_audit(root, out_dir=out_dir, overwrite=args.overwrite)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
