"""Hosted-only replay of public aggregate evidence and notional funding benchmarks."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DAPANE_REPO = "edithatogo/dapane"
DAPANE_REVISION = "41a34e1be3136ad714675aee0d82bdf015ee13ab"
DAPANE_PATH = "providers/mchs/nwau_py/data/pricing_constants.json"
DAPANE_BLOB = "90172c3fe820ae86fd2a83f2e7917395d95c3cad"
SOURCE_URLS = {
    "2025": "https://www.ihacpa.gov.au/resources/national-efficient-price-determination-2025-26",
    "2026": "https://www.ihacpa.gov.au/resources/national-efficient-price-determination-2026-27",
}
EXPECTED_PRICES = {"2025": 7258, "2026": 7418}
CATEGORY_ROWS = (3, 14, 21, 27, 29, 31, 33, 39, 46, 48, 50, 52)


def verify_partition(rows):
    """Accept only the complete published mutually exclusive Table 7 partition."""
    expected = {f"AIHW:Table7:C{number}" for number in CATEGORY_ROWS}
    if len(rows) != len(expected) or {row["phenotype_id"] for row in rows} != expected:
        raise ValueError("incomplete or duplicate published category partition")
    denominator = rows[0]["denominator"]
    if type(denominator) is not int or denominator <= 0:
        raise ValueError("invalid published denominator")
    if any(
        type(row["count"]) is not int
        or row["count"] < 0
        or type(row["denominator"]) is not int
        or row["denominator"] != denominator
        for row in rows
    ):
        raise ValueError("inconsistent published source counts or denominator")
    if sum(row["count"] for row in rows) != denominator:
        raise ValueError("published partition does not reconcile")
    return denominator


def notional_quotes(quotes):
    """Illustrative weighted-activity price arithmetic, never a cost estimate."""
    if not isinstance(quotes, dict) or set(quotes) != set(EXPECTED_PRICES):
        raise ValueError("unexpected public pricing editions")
    output = []
    for year, expected in EXPECTED_PRICES.items():
        item = quotes[year]
        if (
            not isinstance(item, dict)
            or set(item) != {"value", "source_url"}
            or type(item["value"]) is not int
            or item["value"] != expected
            or item["source_url"] != SOURCE_URLS[year]
        ):
            raise ValueError("public funding benchmark changed")
        for quantity in ("0.5", "1", "2"):
            output.append(
                {
                    "pricing_year": f"{year}-{int(year) + 1}",
                    "activity_unit": f"NWAU({year[2:]})",
                    "unit_price_aud": expected,
                    "source_url": item["source_url"],
                    "synthetic_activity": True,
                    "illustrative_activity": quantity,
                    "notional_funding_aud": str(
                        (Decimal(quantity) * Decimal(expected)).quantize(Decimal("0.01"))
                    ),
                    "observed_cost": False,
                    "actual_payment": False,
                }
            )
    return output


def generate(output, support_path, support_sha, pricing_path):
    """Reuse previously qualified source reader and same-run public-context evidence."""
    from qualify import REVISION, hosted_output, read_bounded, sha256

    runner, output, revision = hosted_output(output)
    if runner not in support_path.resolve().parents or runner not in pricing_path.resolve().parents:
        raise ValueError("inputs must be in the hosted runner directory")
    support_raw = read_bounded(support_path, 65536)
    if sha256(support_raw) != support_sha:
        raise ValueError("source-support receipt differs")
    support = json.loads(support_raw)
    if (
        support["scope"] != "engineering_source_support_summary"
        or support["source_revision"] != revision
        or support["hub_revision"] != REVISION
        or support["run_id"] != os.environ["GITHUB_RUN_ID"]
        or support["run_attempt"] != os.environ["GITHUB_RUN_ATTEMPT"]
        or support["scientific_admission"] is not False
        or support["joined_tables"] is not False
        or set(support["tables"]) != {"population", "seifa"}
    ):
        raise ValueError("source-support context is not the same-run bounded receipt")

    sys.path.insert(0, str(ROOT / "scripts"))
    import silver_feature_lake as silver
    import venomics_v01_results as v01

    normalized = silver.aihw_silver_tables(ROOT)
    denominator = verify_partition(normalized["tables"]["features"])
    raw = read_bounded(ROOT / silver.AIHW_SOURCE, 128 * 1024)
    if sha256(raw) != silver.AIHW_SHA256:
        raise ValueError("original aggregate projection differs")
    published = v01.australian_tables(raw)
    if published["venomous_administrative_case_total"] != denominator:
        raise ValueError("source replay denominator differs")

    # Preserve only a small, publicly released pricing record from the pinned
    # producer. Do not execute the upstream repository or infer resource use.
    pricing_raw = read_bounded(pricing_path, 4096)
    header = f"blob {len(pricing_raw)}".encode() + bytes([0])
    if hashlib.sha1(header + pricing_raw, usedforsecurity=False).hexdigest() != DAPANE_BLOB:
        raise ValueError("Dapane public pricing blob differs")
    quotes = notional_quotes(json.loads(pricing_raw))
    result = {
        "schema_version": 1,
        "scope": "public_aggregate_replay_and_synthetic_funding_qualification",
        "source_revision": revision,
        "run_id": os.environ["GITHUB_RUN_ID"],
        "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "adapter_sha256": sha256(Path(__file__).read_bytes()),
        "source_support_receipt_sha256": support_sha,
        "clinical": {
            "status": "published_aggregate_replay",
            "source": normalized["source"],
            "reader_sha256": normalized["qualified_reader_sha256"],
            "financial_year": published["financial_year"],
            "unit": normalized["unit"],
            "exclusive_category_denominator": denominator,
            "complete_category_partition": normalized["tables"]["features"],
            "source_category_labels": normalized["tables"]["feature_entity_map"],
            "unique_people_estimated": False,
        },
        "epidemiology": {
            "status": "published_source_literal_replay",
            "age_and_remoteness_strata": published["Table6"],
            "animal_categories": published["Table7"],
            "published_category_column_meanings": published["Table7_C_to_H_meaning"],
            "published_value_representation": published["published_value_representation"],
            "suppression_literal": published["suppression_literal"],
            "source_suppression_literals_preserved": normalized["suppression_literals_preserved"],
            "population_rates_recomputed": False,
            "suppressed_cells_reconstructed": False,
            "population_context_joined": False,
        },
        "economics": {
            "status": "synthetic_notional_funding_only",
            "source_repository": DAPANE_REPO,
            "source_revision": DAPANE_REVISION,
            "source_path": DAPANE_PATH,
            "source_git_blob": DAPANE_BLOB,
            "source_sha256": sha256(pricing_raw),
            "quotes": quotes,
            "cost_of_illness": "held_no_matched_resource_quantities_and_unit_costs",
            "case_specific_weighted_activity": "held_no_qualified_case_mix",
            "historical_case_counts_multiplied_by_current_prices": False,
            "cost_effectiveness": "held_no_qualified_effects_and_comparators",
        },
        "fresh_scientific_inference": False,
        "scientific_admission": False,
        "publication_verified": False,
    }
    output.mkdir(parents=True, exist_ok=False)
    with (output / "aggregate-replay.json").open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--support-summary", type=Path, required=True)
    parser.add_argument("--support-sha256", required=True)
    parser.add_argument("--pricing-input", type=Path, required=True)
    args = parser.parse_args()
    result = generate(
        args.output_dir, args.support_summary, args.support_sha256, args.pricing_input
    )
    print(json.dumps({"scope": result["scope"], "scientific_admission": False}))
