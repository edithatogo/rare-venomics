"""Synthetic contract cases for the fixed public-context Silver receiver."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

MODULE = (
    Path(__file__).resolve().parents[2]
    / "research/qualification/public-context-silver-2026-12-23/qualify.py"
)
SPEC = importlib.util.spec_from_file_location("public_context_silver", MODULE)
assert SPEC is not None and SPEC.loader is not None
receiver = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(receiver)

POP = b"sa3_code_2021,mesh_block_count,persons_2021,dwellings_2021\n10001,10,0,2\n"
SEIFA_HEADER = (
    "geography_code,geography_name,geography_vintage,population_reference_year,"
    "included_population,excluded_population,total_population_in_source,"
    "included_population_fraction,population_in_sa1_irsd_below_900,"
    "share_below_900_in_included_population,status,measure_type,geography_type\n"
)
MEASURE = "distribution_of_area_scores_not_individual_disadvantage"
SEIFA = (
    SEIFA_HEADER + f"10001,Example,ASGS2021,2021,8,2,10,0.8,4,0.5,observed,{MEASURE},SA3\n"
).encode()


class TestPublicContextSilver(unittest.TestCase):
    def test_population_keeps_code_year_and_observed_zero(self):
        row = receiver.normalize("population", POP)[0]
        self.assertEqual(row["geography_code"], "10001")
        self.assertEqual(row["geography_vintage"], "ASGS2021")
        self.assertEqual(row["population_reference_year"], 2021)
        self.assertEqual(row["persons_2021"], 0)

    def test_population_rejects_duplicate_negative_and_ragged_rows(self):
        for bad in (
            POP + b"10001,10,0,2\n",
            POP.replace(b",0,2", b",-1,2"),
            POP.replace(b",0,2", b",0"),
            POP.replace(b"10001", b"10000"),
            POP.replace(b"persons_2021", b"population"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                receiver.normalize("population", bad)

    def test_seifa_preserves_source_denominators(self):
        row = receiver.normalize("seifa", SEIFA)[0]
        self.assertEqual(row["included_population"], 8)
        self.assertEqual(row["excluded_population"], 2)
        self.assertEqual(row["total_population_in_source"], 10)
        self.assertEqual(row["share_below_900_in_included_population"], 0.5)

    def test_seifa_keeps_missing_share_distinct_from_zero(self):
        raw = (
            SEIFA_HEADER
            + f"10001,Example,ASGS2021,2021,0,0,0,,0,,no_scored_population,{MEASURE},SA3\n"
        ).encode()
        row = receiver.normalize("seifa", raw)[0]
        self.assertIsNone(row["included_population_fraction"])
        self.assertIsNone(row["share_below_900_in_included_population"])

    def test_seifa_rejects_inconsistent_counts_fractions_and_vintage(self):
        for bad in (
            SEIFA.replace(b",8,2,10,", b",8,2,11,"),
            SEIFA.replace(b",0.8,", b",0.9,"),
            SEIFA.replace(b",0.5,", b",nan,"),
            SEIFA.replace(b",0.5,", b",,"),
            SEIFA.replace(b"ASGS2021", b"ASGS2026"),
            SEIFA.replace(b",SA3", b",STATE"),
            SEIFA.replace(b",observed,", b",no_scored_population,"),
            SEIFA.replace(b",4,0.5,", b",9,0.5,"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                receiver.normalize("seifa", bad)

    def test_support_summary_keeps_sources_and_nulls_separate(self):
        population = receiver.normalize("population", POP)
        seifa = receiver.normalize("seifa", SEIFA)
        self.assertEqual(
            receiver.summarize_rows("population", population),
            {
                "rows": 1,
                "source_totals": {
                    "mesh_block_count": 10,
                    "persons_2021": 0,
                    "dwellings_2021": 2,
                },
                "observed_zero_counts": {
                    "mesh_block_count": 0,
                    "persons_2021": 1,
                    "dwellings_2021": 0,
                },
                "null_fractions": {},
            },
        )
        support = receiver.summarize_rows("seifa", seifa)
        self.assertEqual(support["source_totals"]["total_population_in_source"], 10)
        self.assertEqual(support["source_totals"]["included_population"], 8)
        self.assertEqual(support["null_fractions"]["included_population_fraction"], 0)

    def test_support_summary_rejects_invalid_grain_and_counts(self):
        row = receiver.normalize("population", POP)[0]
        for bad in (
            [],
            [row, row],
            [{**row, "geography_vintage": "ASGS2026"}],
            [{**row, "persons_2021": -1}],
            [{**row, "persons_2021": True}],
            [{**row, "geography_type": "STATE"}],
            [{**row, "population_reference_year": 2026}],
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                receiver.summarize_rows("population", bad)

    def test_support_summary_counts_undefined_fractions_not_as_zeros(self):
        raw = (
            SEIFA_HEADER
            + f"10001,Example,ASGS2021,2021,0,0,0,,0,,no_scored_population,{MEASURE},SA3\n"
        ).encode()
        support = receiver.summarize_rows("seifa", receiver.normalize("seifa", raw))
        self.assertEqual(support["null_fractions"]["included_population_fraction"], 1)
        self.assertEqual(support["null_fractions"]["share_below_900_in_included_population"], 1)
        self.assertEqual(support["observed_zero_counts"]["included_population"], 1)


class TestPublicAggregateReplay(unittest.TestCase):
    @staticmethod
    def module():
        path = MODULE.with_name("aggregate_replay.py")
        spec = importlib.util.spec_from_file_location("public_aggregate_replay", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_notional_price_retains_years_and_synthetic_units(self):
        mod = self.module()
        quotes = {
            "2025": {
                "value": 7258,
                "source_url": mod.SOURCE_URLS["2025"],
            },
            "2026": {
                "value": 7418,
                "source_url": mod.SOURCE_URLS["2026"],
            },
        }
        rows = mod.notional_quotes(quotes)
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[0]["notional_funding_aud"], "3629.00")
        self.assertEqual(rows[-1]["notional_funding_aud"], "14836.00")
        self.assertTrue(all(row["synthetic_activity"] is True for row in rows))
        self.assertTrue(all(row["observed_cost"] is False for row in rows))

    def test_notional_price_rejects_changed_or_mixed_source(self):
        mod = self.module()
        valid = {
            "2025": {"value": 7258, "source_url": mod.SOURCE_URLS["2025"]},
            "2026": {"value": 7418, "source_url": mod.SOURCE_URLS["2026"]},
        }
        for bad in (
            {"2025": valid["2025"]},
            {**valid, "2026": {"value": True, "source_url": mod.SOURCE_URLS["2026"]}},
            {**valid, "2026": {"value": 7258, "source_url": mod.SOURCE_URLS["2026"]}},
            {**valid, "2026": {"value": 7418, "source_url": mod.SOURCE_URLS["2025"]}},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                mod.notional_quotes(bad)

    def test_aggregate_partition_rejects_missing_and_duplicate_categories(self):
        mod = self.module()
        rows = [
            {"phenotype_id": f"AIHW:Table7:C{i}", "count": 1, "denominator": 12}
            for i in mod.CATEGORY_ROWS
        ]
        self.assertEqual(mod.verify_partition(rows), 12)
        for bad in (rows[:-1], rows[:-1] + [rows[0]], [{**rows[0], "count": 2}, *rows[1:]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                mod.verify_partition(bad)


class TestPublicPlatinumCandidate(unittest.TestCase):
    @staticmethod
    def module():
        path = MODULE.with_name("platinum_synthesis.py")
        spec = importlib.util.spec_from_file_location("public_platinum_synthesis", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    @staticmethod
    def fixture():
        source = {
            "financial_year": "2021-22",
            "venomous_administrative_case_total": 12,
            "population_rates_recomputed": False,
            "suppressed_cells_reconstructed": False,
            "suppression_literal": "n.p. ",
            "Table6": [],
            "Table7": [],
            "Table7_C_to_H_meaning": [],
            "published_value_representation": "source literals",
        }
        gold = {
            "aihw_projection_sha256": "a" * 64,
            "private_rows_exported": False,
            "australia": source,
            "avip_separate_denominator_audit": {
                "reference_years": [2002, 2020],
                "unit": "published_NHMD_hospital_separation_aggregate_not_unique_person",
                "table1_cohort_total": 25,
                "table2_age_sum": 25,
                "table2_sex_sum": 25,
                "table3_caption_rate_vs_columns_count_mismatch": True,
                "table3_remoteness_residual_against_overall_total": 2,
                "table3_state_residual_against_overall_total": 1,
                "table4_A_residual_against_overall_total": 3,
                "new_population_rates_or_trend_models_fitted": False,
                "residuals_are_unexplained_source_denominator_differences_not_imputed_missing_people": True,
            },
        }
        replay = {
            "clinical": {
                "source": {"sha256": "a" * 64},
                "financial_year": "2021-22",
                "exclusive_category_denominator": 12,
                "unique_people_estimated": False,
            },
            "epidemiology": {
                "age_and_remoteness_strata": [],
                "animal_categories": [],
                "published_category_column_meanings": [],
                "published_value_representation": "source literals",
                "suppression_literal": "n.p. ",
                "population_rates_recomputed": False,
                "suppressed_cells_reconstructed": False,
                "population_context_joined": False,
            },
        }
        return gold, replay

    def test_historical_synthesis_never_pools_overlapping_sources(self):
        mod = self.module()
        gold, replay = self.fixture()
        evidence = mod.historical_evidence(gold, replay)
        self.assertEqual(evidence["aihw"]["published_total"], 12)
        self.assertEqual(evidence["avip"]["table1_cohort_total"], 25)
        self.assertFalse(evidence["independent_cohorts_established"])
        self.assertFalse(evidence["pooled_total_calculated"])
        self.assertEqual(evidence["avip"]["table3_state_residual_against_overall_total"], 1)

    def test_historical_synthesis_refuses_incompatible_replay(self):
        mod = self.module()
        gold, replay = self.fixture()
        replay["clinical"]["exclusive_category_denominator"] = 13
        with self.assertRaises(ValueError):
            mod.historical_evidence(gold, replay)

    def test_historical_synthesis_refuses_reconstructed_or_trend_values(self):
        mod = self.module()
        gold, replay = self.fixture()
        gold["avip_separate_denominator_audit"]["new_population_rates_or_trend_models_fitted"] = (
            True
        )
        with self.assertRaises(ValueError):
            mod.historical_evidence(gold, replay)
        gold, replay = self.fixture()
        replay["epidemiology"]["suppressed_cells_reconstructed"] = True
        with self.assertRaises(ValueError):
            mod.historical_evidence(gold, replay)

    def test_source_specific_administrative_units_are_explicit(self):
        mod = self.module()
        gold, replay = self.fixture()
        evidence = mod.historical_evidence(gold, replay)
        self.assertEqual(
            evidence["aihw"]["display_label"], "AIHW estimated injury hospitalisation cases"
        )
        self.assertEqual(
            evidence["avip"]["display_label"],
            "AVIP reported acute-care hospitalisation cases (transfer separations excluded)",
        )

    def test_reviewed_source_disagreements_are_retained_without_reconciliation(self):
        mod = self.module()
        raw = (MODULE.parents[3] / mod.ADMINISTRATIVE_ADDENDUM).read_bytes()
        historical = {
            "aihw": {"published_total": 2887},
            "avip": {"table1_cohort_total": 10763},
        }
        context = mod.reviewed_administrative_context(raw, historical)
        self.assertEqual(context["aihw"]["workbook_venomous_total"], 2887)
        self.assertEqual(context["aihw"]["narrative_venomous_total"], 2867)
        self.assertEqual(context["aihw"]["workbook_poisoning_or_toxic_effect"], 2173)
        self.assertEqual(context["aihw"]["narrative_poisoning_or_toxic_effect"], 2293)
        self.assertFalse(context["aihw"]["disagreements_resolved"])
        self.assertEqual(context["source"]["git_blob"], mod.ADMINISTRATIVE_ADDENDUM_BLOB)

        with self.assertRaises(ValueError):
            mod.reviewed_administrative_context(raw + b"changed", historical)
        historical["aihw"]["published_total"] = 12
        with self.assertRaises(ValueError):
            mod.reviewed_administrative_context(raw, historical)

    def test_avip_retains_exposure_selection_and_competing_definitions(self):
        mod = self.module()
        gold, replay = self.fixture()
        avip = mod.historical_evidence(gold, replay)["avip"]
        self.assertIn("external cause X20", avip["table_selection"])
        self.assertIn("venomous snakes and lizards", avip["table_selection"])
        self.assertIn("principal diagnosis", avip["definition_uncertainty"])
        self.assertIn("T63.0", avip["definition_uncertainty"])
        self.assertIn("not validated snake-only", avip["definition_uncertainty"])
        brief = mod.avip_brief(avip)
        self.assertIn(avip["table_selection"], brief)
        self.assertIn(avip["definition_uncertainty"], brief)
