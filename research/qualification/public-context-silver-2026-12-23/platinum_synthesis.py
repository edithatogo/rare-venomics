"""Qualify a public service-planning synthesis without pooling clinical sources."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GOLD_REPO = "edithatogo/rare-omics-atlas"
GOLD_REVISION = "b3d44791001b18ffc4a49cf7193ef63daf1d9c86"
GOLD_RELEASE = "releases/2026-12-11-venomics-first-results"
ADMINISTRATIVE_ADDENDUM = (
    "research/qualification/venomics-curation-2026-12-11/v01/administrative-unit-addendum.md"
)
ADMINISTRATIVE_ADDENDUM_BLOB = "b98631101cf7423ec32e54b20fec98d08f5b3348"
ADMINISTRATIVE_ADDENDUM_REVISION = "052ce446c0d07c45549a8b1f6213e207909a643c"
GOLD_OBJECTS = {
    "results": (
        "gold/venomics/2026-12-11-first-results/v01/results.json",
        25453,
        "9015d19bc0749ce5db4a02915fe3973ea16d481e4c46ae6b7304f58b49d6b4ec",
    ),
    "n2": (
        GOLD_RELEASE + "/N2.json",
        8676,
        "2d51cbcaaafe30c659873eff5fcabff9bc1841b0d34bb0516f366c3ef2306182",
    ),
    "notice": (
        GOLD_RELEASE + "/NOTICE.md",
        5938,
        "1868b8ffd26ed6ee4f9038f52a168b2660fb0b88b4af48667d43bb6f3a1b6557",
    ),
}
AVIP_COUNTS = (
    "table1_cohort_total",
    "table2_age_sum",
    "table2_sex_sum",
    "table3_remoteness_residual_against_overall_total",
    "table3_state_residual_against_overall_total",
    "table4_A_residual_against_overall_total",
)
AVIP_UNIT = "published_NHMD_hospital_separation_aggregate_not_unique_person"


def historical_evidence(gold, replay):
    """Select only the two reviewed public Australian aggregate scopes."""
    aihw = gold["australia"]
    avip = gold["avip_separate_denominator_audit"]
    clinical = replay["clinical"]
    epi = replay["epidemiology"]
    if (
        gold["private_rows_exported"] is not False
        or gold["aihw_projection_sha256"] != clinical["source"]["sha256"]
        or aihw["financial_year"] != "2021-22"
        or clinical["financial_year"] != aihw["financial_year"]
        or clinical["exclusive_category_denominator"] != aihw["venomous_administrative_case_total"]
        or clinical["unique_people_estimated"] is not False
        or aihw["population_rates_recomputed"] is not False
        or aihw["suppressed_cells_reconstructed"] is not False
        or epi["population_rates_recomputed"] is not False
        or epi["suppressed_cells_reconstructed"] is not False
        or epi["population_context_joined"] is not False
        or epi["age_and_remoteness_strata"] != aihw["Table6"]
        or epi["animal_categories"] != aihw["Table7"]
        or epi["published_category_column_meanings"] != aihw["Table7_C_to_H_meaning"]
        or epi["published_value_representation"] != aihw["published_value_representation"]
        or epi["suppression_literal"] != aihw["suppression_literal"]
    ):
        raise ValueError("historical AIHW and same-run replay do not reconcile")
    if (
        avip["reference_years"] != [2002, 2020]
        or avip["unit"] != AVIP_UNIT
        or avip["table3_caption_rate_vs_columns_count_mismatch"] is not True
        or avip["new_population_rates_or_trend_models_fitted"] is not False
        or avip[
            "residuals_are_unexplained_source_denominator_differences_not_imputed_missing_people"
        ] is not True
        or any(type(avip[key]) is not int or avip[key] < 0 for key in AVIP_COUNTS)
        or type(aihw["venomous_administrative_case_total"]) is not int
        or aihw["venomous_administrative_case_total"] <= 0
        or avip["table1_cohort_total"] <= 0
    ):
        raise ValueError("historical AVIP denominator contract differs")
    return {
        "aihw": {
            "reference_period": aihw["financial_year"],
            "published_total": aihw["venomous_administrative_case_total"],
            "unit": "published_injury_hospitalisation_cases",
            "display_label": "AIHW estimated injury hospitalisation cases",
            "scope": (
                "Selected nominal external-cause administrative category, including bee allergy; "
                "estimated index cases in public and private hospitals, "
                "not raw separations, unique people or confirmed envenomation"
            ),
            "source": "https://www.aihw.gov.au/reports/injury/contact-with-animals/data",
            "suppression_literal": aihw["suppression_literal"],
            "population_rates_recomputed": False,
        },
        "avip": {
            "reference_years": avip["reference_years"],
            "unit": avip["unit"],
            "display_label": (
                "AVIP reported acute-care hospitalisation cases (transfer separations excluded)"
            ),
            "scope": (
                "Public-hospital acute-care cases, not all venomous-animal cases; "
                "source definitions differ from AIHW and do not identify unique people"
            ),
            "table_selection": (
                "Tables 1-3: external cause X20 (contact with venomous snakes and lizards)."
            ),
            "definition_uncertainty": (
                "The abstract and results describe X20 as a principal diagnosis alongside "
                "T63.0; Table 4 uses T63.0 as the principal-diagnosis toxic-effect criterion. "
                "The definitions are not established as equivalent; these are coded cases, "
                "not validated snake-only identifications."
            ),
            "source": "https://doi.org/10.1371/journal.pntd.0013763",
            **{key: avip[key] for key in AVIP_COUNTS},
            "table3_caption_rate_vs_columns_count_mismatch": True,
            "residuals_imputed": False,
        },
        "shared_underlying_source": "Australian National Hospital Morbidity Database",
        "independent_cohorts_established": False,
        "pooled_total_calculated": False,
        "trend_estimated": False,
    }


def avip_brief(avip):
    """Use the same source definitions in the brief and the evidence register."""
    return (
        f"- AVIP 2002-2020: {avip['table1_cohort_total']} reported public "
        "acute-care hospitalisation cases (Table 1; transfer separations excluded).\n"
        f"  {avip['table_selection']}\n"
        f"  {avip['definition_uncertainty']}"
    )


def reviewed_administrative_context(raw, historical):
    """Preserve reviewed historical source literals, not a fresh source estimate."""
    if not 0 < len(raw) <= 65536:
        raise ValueError("administrative addendum size differs")
    header = f"blob {len(raw)}".encode() + bytes([0])
    if (
        hashlib.sha1(header + raw, usedforsecurity=False).hexdigest()
        != ADMINISTRATIVE_ADDENDUM_BLOB
    ):
        raise ValueError("reviewed administrative addendum identity differs")
    if (
        historical["aihw"]["published_total"] != 2887
        or historical["avip"]["table1_cohort_total"] != 10763
    ):
        raise ValueError("reviewed administrative source denominators differ")
    # These are separately reported literals from the pinned reviewed addendum.
    # Do not recalculate or resolve a source disagreement.
    return {
        "source": {
            "repository": "edithatogo/rare-venomics",
            "revision": ADMINISTRATIVE_ADDENDUM_REVISION,
            "path": ADMINISTRATIVE_ADDENDUM,
            "git_blob": ADMINISTRATIVE_ADDENDUM_BLOB,
            "sha256": hashlib.sha256(raw).hexdigest(),
        },
        "aihw": {
            "workbook_venomous_total": 2887,
            "workbook_venomous_selector": "Table6 E20; Table9 D7",
            "narrative_venomous_total": 2867,
            "workbook_poisoning_or_toxic_effect": 2173,
            "workbook_poisoning_selector": "Table9 D4 within the venomous external-cause group",
            "narrative_poisoning_or_toxic_effect": 2293,
            "disagreements_resolved": False,
            "narrative_values_are_historical_reviewed_observations": True,
            "diagnosis_and_external_cause_definitions_interchangeable": False,
        },
        "avip": {
            "scope": "Public acute care; transfer separations excluded",
            "table_selection_and_narrative_equivalent_established": False,
            "unallocated_residuals_reconstructed": False,
        },
    }


def require_n2(n2):
    """Verify the bounded historical aggregate acceptance, not general Gold admission."""
    files = {item["path"]: item for item in n2["bound_files"]}
    if (
        n2["gate"] != "N2"
        or n2["decision"] != "accepted_for_bounded_aggregate_publication"
        or n2["actual_execution"]["all_three_consumers_succeeded"] is not True
        or n2["source_receiving"]["same_reviewed_and_received_tree"] is not True
        or n2["complete_reviewed_scopes"]["V01.aggregate_results"]
        != "Selected AIHW Tables 6, 7 and 9 and AVIP published denominator audits; "
        "suppression and incompatible totals retained."
    ):
        raise ValueError("historical N2 acceptance scope differs")
    for key, relative in (("results", "payloads/v01/results.json"), ("notice", "NOTICE.md")):
        _, size, digest = GOLD_OBJECTS[key]
        if files[relative]["size_bytes"] != size or files[relative]["sha256"] != digest:
            raise ValueError("historical N2 object binding differs")


def read_handoff(path, expected_sha, runner, revision, scope):
    from qualify import read_bounded, sha256

    if runner not in path.resolve().parents:
        raise ValueError("handoff must be in the hosted runner directory")
    raw = read_bounded(path, 256 * 1024)
    if sha256(raw) != expected_sha:
        raise ValueError("handoff identity differs")
    result = json.loads(raw)
    if (
        result["schema_version"] != 1
        or result["scope"] != scope
        or result["source_revision"] != revision
        or result["run_id"] != os.environ["GITHUB_RUN_ID"]
        or result["run_attempt"] != os.environ["GITHUB_RUN_ATTEMPT"]
        or result["scientific_admission"] is not False
        or result["publication_verified"] is not False
    ):
        raise ValueError("handoff is not the expected same-run qualification")
    return result


def generate(output, support_path, support_sha, replay_path, replay_sha):
    from aggregate_replay import (
        DAPANE_BLOB,
        DAPANE_PATH,
        DAPANE_REPO,
        DAPANE_REVISION,
        EXPECTED_PRICES,
        SOURCE_URLS,
        notional_quotes,
    )
    from qualify import HUB, REVISION, hosted_output, read_bounded, sha256

    runner, output, revision = hosted_output(output)
    support = read_handoff(
        support_path, support_sha, runner, revision, "engineering_source_support_summary"
    )
    replay = read_handoff(
        replay_path,
        replay_sha,
        runner,
        revision,
        "public_aggregate_replay_and_synthetic_funding_qualification",
    )
    if (
        replay["source_support_receipt_sha256"] != support_sha
        or replay["fresh_scientific_inference"] is not False
        or support["source_repository"] != HUB
        or support["hub_revision"] != REVISION
        or support["geography_vintage"] != "ASGS2021"
        or support["population_reference_year"] != 2021
        or support["joined_tables"] is not False
        or support["clinical_rate_calculated"] is not False
        or set(support["tables"]) != {"population", "seifa"}
    ):
        raise ValueError("public context handoff contract differs")
    economics = replay["economics"]
    expected_quotes = notional_quotes(
        {year: {"value": value, "source_url": SOURCE_URLS[year]}
         for year, value in EXPECTED_PRICES.items()}
    )
    if (
        economics["status"] != "synthetic_notional_funding_only"
        or economics["source_repository"] != DAPANE_REPO
        or economics["source_revision"] != DAPANE_REVISION
        or economics["source_path"] != DAPANE_PATH
        or economics["source_git_blob"] != DAPANE_BLOB
        or economics["quotes"] != expected_quotes
        or economics["historical_case_counts_multiplied_by_current_prices"] is not False
    ):
        raise ValueError("notional funding handoff differs")

    sys.path.insert(0, str(ROOT / "tools/hf-release"))
    selected = {}
    with tempfile.TemporaryDirectory(dir=runner) as cache:
        os.environ["HF_HOME"] = cache
        from publisher import public_download

        for key, (path, size, digest) in GOLD_OBJECTS.items():
            # The official Hub cache can use symlinks to its content-addressed
            # blobs. Use the existing bounded public readback pattern instead
            # of the separate no-symlink guard for same-run artifact inputs.
            cached = public_download(GOLD_REPO, path, GOLD_REVISION)
            with cached.open("rb") as stream:
                raw = stream.read(size + 1)
            if len(raw) != size or sha256(raw) != digest:
                raise ValueError("published Gold source bytes differ")
            if key != "notice":
                selected[key] = json.loads(raw)
    require_n2(selected["n2"])
    historical = historical_evidence(selected["results"], replay)
    administrative_context = reviewed_administrative_context(
        read_bounded(ROOT / ADMINISTRATIVE_ADDENDUM, 65536), historical
    )

    result = {
        "schema_version": 1,
        "record_type": "platinum_synthesis_qualification_candidate",
        "product_id": "australian-envenomation-service-planning-evidence-register",
        "consumer": "V01 public aggregate hospital service-planning research",
        "source_revision": revision,
        "run_id": os.environ["GITHUB_RUN_ID"],
        "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "adapter_sha256": sha256(Path(__file__).read_bytes()),
        "lineage": {
            "gold_repository": GOLD_REPO,
            "gold_revision": GOLD_REVISION,
            "gold_objects": [
                {"path": p, "bytes": s, "sha256": h}
                for p, s, h in GOLD_OBJECTS.values()
            ],
            "gold_scope": "historical N2-accepted V01 Australian public aggregate results only",
            "public_context_repository": HUB,
            "public_context_revision": REVISION,
            "public_context_summary_sha256": support_sha,
            "aggregate_replay_sha256": replay_sha,
            "pricing_repository": DAPANE_REPO,
            "pricing_revision": DAPANE_REVISION,
            "pricing_source_sha256": economics["source_sha256"],
        },
        "historical_evidence": historical,
        "reviewed_administrative_context": administrative_context,
        "population_context": {
            "geography_vintage": "ASGS2021",
            "reference_year": 2021,
            "tables": support["tables"],
            "clinical_denominator_admitted": False,
        },
        "synthetic_funding_scenarios": expected_quotes,
        "decision_register": {
            "published_national_burden_context": "bounded_historical_evidence",
            "geographic_and_disadvantage_context": "separate_source_support_only",
            "notional_funding_scenarios": "hypothetical_weighted_activity_only",
            "local_service_demand": "held_no_compatible_local_activity_and_catchment",
            "incidence_or_trend": "held_no_harmonized_case_definition_and_denominator",
            "cost_of_illness": "held_no_compatible_resource_use_and_unit_costs",
            "cost_effectiveness": "held_no_admitted_effects_and_comparators",
        },
        "uncertainty": "Source-definition, denominator, coverage and overlap limitations; "
        "no pooled estimate, uncertainty interval or causal claim.",
        "attribution": [
            "Australian Institute of Health and Welfare, Contact with animals, 2021-22; "
            "CC BY 4.0 subject to source-specific exceptions.",
            "Afsana Afroz, Timothy N. W. Jackson and Andrew D. Watt, "
            "DOI 10.1371/journal.pntd.0013763; CC BY 4.0.",
            "Australian Bureau of Statistics, ASGS Edition 3, Census 2021 and SEIFA; "
            "Digital Equity public derived tables, CC BY 4.0.",
            "IHACPA public NEP determinations; Dapane pinned public factual pricing reference.",
        ],
        "fresh_scientific_inference": False,
        "scientific_admission": False,
        "production_platinum_accepted": False,
        "publication_verified": False,
    }
    output.mkdir(parents=True, exist_ok=False)
    with (output / "evidence-register.json").open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    brief = [
        "# Australian envenomation service-planning evidence brief",
        "",
        "Qualification candidate; not an approved service model or economic evaluation.",
        "",
        "Historical public evidence (separate source definitions and periods):",
        "",
        f"- AIHW 2021-22: {historical['aihw']['published_total']} estimated index injury "
        "hospitalisation cases in the selected administrative category, including bee allergy.",
        f"  The historical narrative reported "
        f"{administrative_context['aihw']['narrative_venomous_total']}; the disagreement is unresolved.",
        f"  Workbook poisoning/toxic-effect subtotal "
        f"{administrative_context['aihw']['workbook_poisoning_or_toxic_effect']} versus "
        f"narrative {administrative_context['aihw']['narrative_poisoning_or_toxic_effect']}; "
        "distinct source definitions are not interchangeable.",
        avip_brief(historical["avip"]),
        "- Both sources use NHMD; neither count is unique people. No pooling or trend.",
        "",
        "Population and SEIFA remain separate 2021 context. Funding scenarios are "
        "hypothetical NWAU quotes, not observed costs or payments.",
        "",
        "Local demand, incidence, cost-of-illness and cost-effectiveness remain held.",
        "See evidence-register.json for exact source identities, notices and limitations.",
    ]
    with (output / "evidence-brief.md").open("x", encoding="utf-8") as handle:
        handle.write("\n".join(brief) + "\n")
    manifest = {
        "schema_version": 1,
        "record_type": "platinum_candidate_manifest",
        "source_revision": revision,
        "files": [
            {"path": name, "bytes": (output / name).stat().st_size,
             "sha256": sha256((output / name).read_bytes())}
            for name in ("evidence-register.json", "evidence-brief.md")
        ],
        "scientific_admission": False,
        "publication_verified": False,
    }
    with (output / "manifest.json").open("x", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--support-summary", required=True, type=Path)
    parser.add_argument("--support-sha256", required=True)
    parser.add_argument("--aggregate-replay", required=True, type=Path)
    parser.add_argument("--replay-sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(generate(
        args.output_dir, args.support_summary, args.support_sha256,
        args.aggregate_replay, args.replay_sha256,
    ), indent=2, allow_nan=False))
