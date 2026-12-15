#!/usr/bin/env python3
"""V01 public clinical toxinology literature audit and synthetic extraction stress suite."""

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
OUT_DIR_DEFAULT = "research/qualification/v01-literature-and-stress-audit-2026-12-13"

LITERATURE_QUERIES = (
    (
        "irukandji_syndrome",
        '"Irukandji" AND ("Carukia" OR "jellyfish") AND (Australia OR Queensland)',
    ),
    (
        "australian_envenoming",
        '"envenoming" AND ("Australia" OR "AIHW") AND ("hospital" OR "surveillance")',
    ),
)

SYNTHETIC_STRESS_CASES = (
    {
        "case_id": "SYN-NEG-01",
        "text": "Synthetic note: patient denies diaphoresis or back pain after ocean swim.",
        "expected_decision": "abstain",
        "reason": "explicit_negation",
    },
    {
        "case_id": "SYN-HEDGE-02",
        "text": "Synthetic note: possible jellyfish contact, unclear if Irukandji syndrome.",
        "expected_decision": "abstain",
        "reason": "hedged_attribution",
    },
    {
        "case_id": "SYN-MULTI-03",
        "text": "Synthetic note: exposed to either box jellyfish or bluebottle; taxon unresolved.",
        "expected_decision": "abstain",
        "reason": "multi_taxon_ambiguity",
    },
    {
        "case_id": "SYN-TIME-04",
        "text": "Synthetic note: severe pain and sweating documented, onset time missing.",
        "expected_decision": "abstain",
        "reason": "missing_timing",
    },
    {
        "case_id": "SYN-POS-05",
        "text": "Synthetic note: confirmed Carukia barnesi sting 30 min prior with severe back pain and diaphoresis.",
        "expected_decision": "synthetic_feature_pattern_match",
        "reason": "declared_synthetic_grammar",
    },
    {
        "case_id": "SYN-NONE-06",
        "text": "Synthetic note: confirmed Carukia barnesi sting 30 min prior.",
        "expected_decision": "abstain",
        "reason": "no_feature_evidence",
    },
    {
        "case_id": "SYN-NEG-FEATURE-07",
        "text": "Synthetic note: confirmed Carukia barnesi sting 30 min prior with no severe back pain and no diaphoresis.",
        "expected_decision": "abstain",
        "reason": "negated_features",
    },
    {
        "case_id": "SYN-HISTORY-08",
        "text": "Synthetic note: confirmed Carukia barnesi sting 30 min prior with a history of severe back pain and diaphoresis.",
        "expected_decision": "abstain",
        "reason": "historical_features",
    },
    {
        "case_id": "SYN-SUBJECT-09",
        "text": "Synthetic note: confirmed Carukia barnesi sting 30 min prior with mother reporting severe back pain and diaphoresis in herself.",
        "expected_decision": "abstain",
        "reason": "other_subject",
    },
    {
        "case_id": "SYN-CONTRADICTION-10",
        "text": "Synthetic note: confirmed Carukia barnesi sting 30 min prior with severe back pain and diaphoresis. These symptoms are denied on review.",
        "expected_decision": "abstain",
        "reason": "additional_clause_outside_grammar",
    },
)


def classify_synthetic_note(text: str) -> str:
    """Recognize one invented grammar; abstain on every other text.

    This is neither a clinical extractor nor a syndrome diagnosis. Full-string
    matching deliberately excludes unknown clauses, subjects and temporal scope.
    Expected labels and fixture identifiers are not inputs to the decision.
    """
    pattern = (
        r"synthetic note: confirmed carukia barnesi sting [1-9][0-9]* min prior "
        r"with severe back pain and diaphoresis\."
    )
    if re.fullmatch(pattern, text.strip(), re.IGNORECASE):
        return "synthetic_feature_pattern_match"
    return "abstain"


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
    """Fetch public Europe PMC / NCBI metadata with SHA-256 digest."""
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


def evaluate_synthetic_stress_cases() -> dict[str, Any]:
    """Run deterministic abstention/assertion checks on purely synthetic test strings."""
    results: list[dict[str, Any]] = []
    unsupported_assertions = 0
    for case in SYNTHETIC_STRESS_CASES:
        predicted = classify_synthetic_note(case["text"])
        passed = predicted == case["expected_decision"]
        if predicted != "abstain" and case["expected_decision"] == "abstain":
            unsupported_assertions += 1
        results.append(
            {
                "case_id": case["case_id"],
                "expected_decision": case["expected_decision"],
                "predicted_decision": predicted,
                "reason": case["reason"],
                "passed": passed,
            }
        )
    return {
        "schema_version": 2,
        "scope": "Closed-grammar synthetic demonstration; not clinical extraction validation",
        "production_extractor_validation": False,
        "clinical_diagnosis": False,
        "total_cases": len(results),
        "passed_cases": sum(1 for r in results if r["passed"]),
        "unsupported_issued_assertions": unsupported_assertions,
        "cases": results,
    }


def run_v01_audit(
    root: Path,
    *,
    out_dir: Path,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Query Europe PMC + PubMed for V01 clinical toxinology literature and run stress suite."""
    active_fetcher = fetcher or default_fetcher
    provenance: list[ProvenanceRecord] = []
    literature_groups: list[dict[str, Any]] = []
    for label, query in LITERATURE_QUERIES:
        epmc_q = urllib.parse.urlencode({"query": query, "format": "json", "pageSize": "10"})
        epmc_res = active_fetcher(
            f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?{epmc_q}"
        )
        provenance.append(
            {
                "label": f"europepmc:{label}",
                "url": epmc_res.url,
                "status": epmc_res.status,
                "bytes": len(epmc_res.body),
                "sha256": epmc_res.sha256,
                "fetched_at_utc": epmc_res.fetched_at_utc,
            }
        )
        if epmc_res.status != 200:
            raise RuntimeError(f"Europe PMC query failed for {label}: HTTP {epmc_res.status}")
        epmc_json = cast(dict[str, Any], json.loads(epmc_res.body.decode("utf-8")))
        hits = cast(
            list[dict[str, Any]],
            cast(dict[str, Any], epmc_json.get("resultList", {})).get("result", []),
        )
        records = [
            {
                "pmid": str(h.get("pmid", "")),
                "pmcid": str(h.get("pmcid", "")),
                "doi": str(h.get("doi", "")),
                "title": str(h.get("title", "")),
                "journal": str(h.get("journalTitle", "")),
                "pub_year": str(h.get("pubYear", "")),
                "is_open_access": str(h.get("isOpenAccess", "")),
            }
            for h in hits
        ]

        pm_q = urllib.parse.urlencode(
            {"db": "pubmed", "term": query, "retmax": "0", "retmode": "json"}
        )
        pm_res = active_fetcher(
            f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?{pm_q}"
        )
        provenance.append(
            {
                "label": f"pubmed_count:{label}",
                "url": pm_res.url,
                "status": pm_res.status,
                "bytes": len(pm_res.body),
                "sha256": pm_res.sha256,
                "fetched_at_utc": pm_res.fetched_at_utc,
            }
        )
        if pm_res.status != 200:
            raise RuntimeError(f"PubMed query failed for {label}: HTTP {pm_res.status}")
        pm_json = cast(dict[str, Any], json.loads(pm_res.body.decode("utf-8")))
        pm_count = int(cast(dict[str, Any], pm_json.get("esearchresult", {})).get("count", "0"))
        literature_groups.append(
            {
                "query_label": label,
                "query": query,
                "pubmed_total_count": pm_count,
                "europepmc_returned": len(records),
                "europepmc_reported_hits": epmc_json.get("hitCount"),
                "europepmc_requested_page_size": 10,
                "pages_requested": 1,
                "followed_next_cursor": False,
                "relevance_screened": False,
                "records": records,
            }
        )

    stress = evaluate_synthetic_stress_cases()
    lit_payload = {
        "schema_version": 2,
        "scope": "Unscreened first-page metadata samples and separate PubMed hit counts",
        "systematic_review": False,
        "novelty_established": False,
        "cross_provider_deduplicated": False,
        "queries": literature_groups,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "literature-inventory.json").write_text(
        json.dumps(lit_payload, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "synthetic-stress-results.json").write_text(
        json.dumps(stress, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "provenance.json").write_text(
        json.dumps({"schema_version": 1, "requests": provenance}, indent=2) + "\n",
        encoding="utf-8",
    )
    readme_lines = [
        "# V01 clinical toxinology literature audit and synthetic stress suite",
        "",
        "Date: 13 December 2026 (Australia/Brisbane). Scope: public Europe PMC",
        "first-page metadata samples and separate PubMed counts, with no relevance",
        "screening or cross-provider deduplication. This is not a systematic review",
        "or a novelty determination. The closed-grammar synthetic demonstration",
        "does not validate a clinical extractor or diagnose a syndrome.",
        "",
        "## Summary",
        "",
        f"- Literature query groups audited: {len(literature_groups)}.",
        f"- Synthetic stress cases passed: {stress['passed_cases']}/{stress['total_cases']}.",
        f"- Unsupported issued assertions: {stress['unsupported_issued_assertions']}.",
        f"- HTTP responses logged with observed SHA-256 digests: {len(provenance)}.",
        "",
    ]
    (out_dir / "README.md").write_text("\n".join(readme_lines), encoding="utf-8")
    return {
        "queries_audited": len(literature_groups),
        "stress_passed": stress["passed_cases"],
        "requests_logged": len(provenance),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    out_dir = args.out_dir or (root / OUT_DIR_DEFAULT)
    summary = run_v01_audit(root, out_dir=out_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
