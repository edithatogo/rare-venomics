"""Synthetic categorical designs and deliberately unresolved biological links."""

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from study_design import build_design


def fixture():
    rows = []
    for disease in ("control", "Kabuki"):
        for platform in ("HM450", "EPIC"):
            for replicate in range(2):
                index = len(rows)
                rows.append(
                    {
                        "assay_id": f"synthetic-assay-{index}",
                        "cohort_id": "synthetic-cohort",
                        "participant_id": f"synthetic-person-{index}",
                        "specimen_id": f"synthetic-specimen-{index}",
                        "family_id": None,
                        "independent_unit": f"synthetic-unit-{index}",
                        "unit_basis": "verified_participant",
                        "disease": disease,
                        "platform": platform,
                        "batch": "synthetic-batch",
                        "tissue": "blood",
                        "measurement": "DNA_methylation",
                        "covariates": {"sex": "f" if replicate else "m"},
                        "reasons": [],
                    }
                )
    return rows, {
        "id": "synthetic-study",
        "factors": {"disease": ["control", "Kabuki"], "platform": ["HM450", "EPIC"]},
        "terms": [["disease"], ["platform"]],
        "required_factors": ["disease", "platform"],
        "contrasts": [{"id": "Kabuki-minus-control", "weights": {"disease=Kabuki": 1}}],
        "allowed_unit_bases": ["verified_participant"],
        "minimum_residual_df": 1,
        "holds": [],
    }


class StudyDesign(unittest.TestCase):
    def test_balanced_disease_and_platform_positive_control(self):
        rows, spec = fixture()
        result = build_design(rows, spec)
        self.assertTrue(result["ready"])
        self.assertFalse(result["scientific_admission"])
        self.assertEqual(result["columns"], ["intercept", "disease=Kabuki", "platform=EPIC"])
        self.assertEqual((result["rank"], result["residual_df"]), (3, 5))
        self.assertEqual(result["contrasts"][0]["vector"], [0, 1, 0])
        self.assertTrue(result["contrasts"][0]["estimable"])
        self.assertEqual(result["independent_unit_count"], 8)
        self.assertFalse(result["exclusions"])
        self.assertFalse(result["missing_combinations"])
        self.assertTrue(all(cell["mean_estimable"] for cell in result["factor_combinations"]))

    def test_disease_confounded_with_platform_is_rejected(self):
        rows, spec = fixture()
        for row in rows:
            row["platform"] = "EPIC" if row["disease"] == "Kabuki" else "HM450"
        result = build_design(rows, spec)
        self.assertFalse(result["ready"])
        self.assertFalse(result["contrasts"][0]["estimable"])
        self.assertEqual(result["rank"], 2)
        self.assertIn("rank_deficient", result["reasons"])
        self.assertIn("non_estimable_contrast:Kabuki-minus-control", result["reasons"])
        self.assertEqual(len(result["missing_combinations"]), 2)
        self.assertEqual(len(result["non_estimable_combinations"]), 2)

    def test_omitting_a_varying_technical_factor_cannot_make_a_ready_design(self):
        rows, spec = fixture()
        spec["terms"] = [["disease"]]
        for factor in ("batch", "tissue"):
            for i, row in enumerate(rows):
                row[factor] = str(i % 2)
        result = build_design(rows, spec)
        self.assertFalse(result["ready"])
        for factor in ("platform", "batch", "tissue"):
            self.assertIn(f"unmodelled_varying_factor:{factor}", result["reasons"])

    def test_single_level_interaction_does_not_adjust_for_varying_platform(self):
        rows, spec = fixture()
        for row in rows:
            row["platform"] = "EPIC" if row["disease"] == "Kabuki" else "HM450"
        spec["factors"]["tissue"] = ["blood"]
        spec["terms"] = [["disease"], ["platform", "tissue"]]
        result = build_design(rows, spec)
        self.assertEqual(result["columns"], ["intercept", "disease=Kabuki"])
        self.assertFalse(result["ready"])
        self.assertIn("unmodelled_varying_factor:platform", result["reasons"])
        # A real platform main effect must expose the aliased disease contrast.
        spec["terms"].append(["platform"])
        adjusted = build_design(rows, spec)
        self.assertFalse(adjusted["ready"])
        self.assertFalse(adjusted["contrasts"][0]["estimable"])
        self.assertNotIn("unmodelled_varying_factor:platform", adjusted["reasons"])

    def test_collapsed_interaction_cannot_hide_confounded_platform(self):
        rows, spec = fixture()
        for row in rows:
            row["platform"] = "EPIC" if row["disease"] == "Kabuki" else "HM450"
        spec["factors"]["tissue"] = ["blood"]
        spec["terms"] = [["disease"], ["platform", "tissue"]]
        result = build_design(rows, spec)
        self.assertEqual(result["columns"], ["intercept", "disease=Kabuki"])
        self.assertEqual((result["rank"], result["residual_df"]), (2, 6))
        self.assertTrue(result["contrasts"][0]["estimable"])
        self.assertFalse(result["ready"])
        self.assertEqual(result["reasons"], ["unmodelled_varying_factor:platform"])

    def test_nonempty_interactions_do_not_replace_technical_main_effects(self):
        for factor in ("platform", "batch", "tissue"):
            for confounded in (False, True):
                with self.subTest(factor=factor, confounded=confounded):
                    rows, spec = fixture()
                    for row in rows:
                        other_level = (
                            row["disease"] == "Kabuki" if confounded else row["platform"] == "EPIC"
                        )
                        row.update(platform="HM450", batch="one-batch", tissue="blood")
                        row[factor] = "other" if other_level else "reference"
                    spec["factors"] = {
                        "disease": ["control", "Kabuki"],
                        factor: ["reference", "other"],
                        "sex": ["f", "m"],
                    }
                    spec["required_factors"] = ["disease", factor, "sex"]
                    spec["terms"] = [["disease"], ["sex"], [factor, "sex"]]
                    result = build_design(rows, spec)
                    self.assertIn(f"{factor}=other:sex=m", result["columns"])
                    self.assertEqual((result["rank"], result["residual_df"]), (4, 4))
                    self.assertTrue(result["contrasts"][0]["estimable"])
                    self.assertFalse(result["ready"])
                    self.assertEqual(result["reasons"], [f"unmodelled_varying_factor:{factor}"])

    def test_explicit_main_effects_and_interaction_are_supported(self):
        rows, spec = fixture()
        spec["terms"].append(["disease", "platform"])
        result = build_design(rows, spec)
        self.assertTrue(result["ready"])
        self.assertFalse(result["scientific_admission"])
        self.assertIn("disease=Kabuki:platform=EPIC", result["columns"])
        self.assertEqual((result["rank"], result["residual_df"]), (4, 4))
        self.assertTrue(result["contrasts"][0]["estimable"])
        self.assertTrue(all(cell["mean_estimable"] for cell in result["factor_combinations"]))

    def test_all_repeated_samples_are_held_without_arbitrary_selection(self):
        rows, spec = fixture()
        for field in ("independent_unit", "participant_id", "specimen_id"):
            rows[1][field] = rows[0][field]
        result = build_design(rows, spec)
        self.assertEqual(result["candidate_declared_unit_count"], 7)
        self.assertEqual(result["independent_unit_count"], 6)
        self.assertEqual(result["repeated_row_count"], 2)
        self.assertEqual(len(result["repeated_groups"]), 3)
        self.assertEqual(
            [item["assay_id"] for item in result["exclusions"]],
            [rows[0]["assay_id"], rows[1]["assay_id"]],
        )
        self.assertTrue(all(len(item["reasons"]) == 3 for item in result["exclusions"]))

    def test_different_unit_names_do_not_hide_one_person_specimen_or_family(self):
        for field in ("participant_id", "specimen_id", "family_id"):
            rows, spec = fixture()
            rows[0][field] = rows[1][field] = "synthetic-shared-identity"
            result = build_design(rows, spec)
            self.assertEqual(result["candidate_declared_unit_count"], 8)
            self.assertEqual(result["independent_unit_count"], 6)
            self.assertNotIn("candidate_independent_unit_count", result)
            self.assertEqual(result["repeated_row_count"], 2)
            self.assertEqual(len(result["exclusions"]), 2)
            self.assertTrue(
                all(
                    f"repeated_{field}_requires_selection_or_model" in item["reasons"]
                    for item in result["exclusions"]
                )
            )

    def test_transitive_known_links_hold_the_whole_affected_component(self):
        rows, spec = fixture()
        rows[1]["participant_id"] = rows[0]["participant_id"]
        rows[2]["specimen_id"] = rows[1]["specimen_id"]
        rows[3]["family_id"] = rows[2]["family_id"] = "synthetic-family"
        result = build_design(rows, spec)
        self.assertEqual(result["repeated_row_count"], 4)
        self.assertEqual(len(result["eligible_rows"]), 4)

    def test_uncertain_links_remain_excluded_and_do_not_turn_into_matches(self):
        rows, spec = fixture()
        rows[0].update(
            independent_unit=None, participant_id=None, specimen_id=None, reasons=["uncertain_link"]
        )
        result = build_design(rows, spec)
        self.assertEqual(result["exclusions"][0]["assay_id"], rows[0]["assay_id"])
        self.assertIn("uncertain_link", result["exclusions"][0]["reasons"])
        self.assertIn("independent_unit_unresolved", result["exclusions"][0]["reasons"])
        self.assertEqual(result["repeated_groups"], [])
        self.assertEqual(result["independent_unit_count"], 7)

    def test_unapproved_unit_basis_is_excluded(self):
        rows, spec = fixture()
        rows[0]["unit_basis"] = "inferred_from_label"
        result = build_design(rows, spec)
        self.assertEqual(result["exclusions"][0]["reasons"], ["unit_basis_not_allowed"])

    def test_exact_fractional_contrast_weights(self):
        rows, spec = fixture()
        spec["contrasts"][0]["weights"] = {"disease=Kabuki": 0.5}
        result = build_design(rows, spec)
        self.assertTrue(result["contrasts"][0]["estimable"])
        self.assertEqual(result["contrasts"][0]["vector"], [0, 0.5, 0])

    def test_missing_cell_can_be_estimable_under_additive_model(self):
        rows, spec = fixture()
        rows = [
            row for row in rows if not (row["disease"] == "Kabuki" and row["platform"] == "EPIC")
        ]
        result = build_design(rows, spec)
        self.assertTrue(result["ready"])
        self.assertEqual(len(result["missing_combinations"]), 1)
        self.assertTrue(result["missing_combinations"][0]["mean_estimable"])
        self.assertEqual(result["non_estimable_combinations"], [])
        spec["terms"].append(["disease", "platform"])
        interaction = build_design(rows, spec)
        self.assertFalse(interaction["ready"])
        self.assertFalse(interaction["missing_combinations"][0]["mean_estimable"])
        self.assertIn("disease=Kabuki:platform=EPIC", interaction["columns"])

    def test_deficient_nuisance_does_not_mean_every_contrast_is_non_estimable(self):
        rows, spec = fixture()
        spec["factors"]["batch"] = ["b0", "b1"]
        spec["terms"].append(["batch"])
        for row in rows:
            row["batch"] = "b1" if row["platform"] == "EPIC" else "b0"
        result = build_design(rows, spec)
        self.assertTrue(result["contrasts"][0]["estimable"])
        self.assertFalse(result["ready"])
        self.assertIn("rank_deficient", result["reasons"])

    def test_absent_declared_levels_are_not_dropped(self):
        rows, spec = fixture()
        spec["factors"]["disease"].append("Sotos")
        result = build_design(rows, spec)
        index = result["columns"].index("disease=Sotos")
        self.assertTrue(all(row[index] == 0 for row in result["matrix"]))
        self.assertFalse(result["ready"])
        self.assertEqual(len(result["missing_combinations"]), 2)

    def test_missing_factors_and_unknown_levels_have_explicit_exclusions(self):
        rows, spec = fixture()
        rows[0]["disease"] = None
        rows[1]["platform"] = "unreviewed-platform"
        result = build_design(rows, spec)
        self.assertEqual(result["exclusions"][0]["reasons"], ["missing_factor:disease"])
        self.assertEqual(result["exclusions"][1]["reasons"], ["undeclared_factor_level:platform"])

    def test_nested_covariates_and_explicit_null_are_distinct(self):
        rows, spec = fixture()
        spec["factors"]["sex"] = ["f", "m"]
        spec["terms"].append(["sex"])
        self.assertTrue(build_design(rows, spec)["ready"])
        rows[0]["sex"] = None
        result = build_design(rows, spec)
        self.assertIn("missing_factor:sex", result["exclusions"][0]["reasons"])

    def test_empty_inputs_and_unresolved_specification_are_held(self):
        rows, spec = fixture()
        spec["factors"]["batch"] = []
        result = build_design(rows, spec)
        self.assertFalse(result["ready"])
        self.assertIn("factor_levels_unresolved:batch", result["reasons"])
        empty = build_design([], {"id": "empty"})
        self.assertFalse(empty["ready"])
        self.assertEqual(empty["matrix"], [])
        self.assertEqual(empty["columns"], ["intercept"])
        self.assertIn("factor_specification_missing", empty["reasons"])
        self.assertIn("no_requested_contrasts", empty["reasons"])

    def test_no_residual_degrees_of_freedom_is_held(self):
        rows, spec = fixture()
        result = build_design([rows[0], rows[2], rows[4]], spec)
        self.assertEqual(result["residual_df"], 0)
        self.assertFalse(result["ready"])
        self.assertIn("insufficient_residual_df", result["reasons"])

    def test_six_individual_rows_and_a_pool_cannot_meet_five_residual_df(self):
        all_rows, spec = fixture()
        rows = all_rows[:3] + all_rows[4:7]
        for row in all_rows:
            row["platform"] = "HM450"
        spec["factors"]["platform"] = ["HM450"]
        spec["minimum_residual_df"] = 5
        pooled = copy.deepcopy(all_rows[0])
        pooled.update(
            assay_id="synthetic-pooled-parental",
            participant_id=None,
            specimen_id=None,
            independent_unit=None,
            unit_basis=None,
            reasons=["pooled_parental_assay_not_an_independent_unit"],
        )

        result = build_design([*rows, pooled], spec)
        self.assertEqual(len(result["eligible_rows"]), 6)
        self.assertEqual(result["independent_unit_count"], 6)
        self.assertEqual(result["columns"], ["intercept", "disease=Kabuki"])
        self.assertEqual((result["rank"], result["residual_df"]), (2, 4))
        self.assertTrue(result["contrasts"][0]["estimable"])
        self.assertFalse(result["ready"])
        self.assertFalse(result["scientific_admission"])
        self.assertEqual(result["reasons"], ["insufficient_residual_df"])
        self.assertEqual(len(result["exclusions"]), 1)
        self.assertEqual(result["exclusions"][0]["assay_id"], pooled["assay_id"])
        self.assertIn(
            "pooled_parental_assay_not_an_independent_unit",
            result["exclusions"][0]["reasons"],
        )
        self.assertIn("independent_unit_unresolved", result["exclusions"][0]["reasons"])

        # A distinct synthetic individual, rather than the pool, reaches the floor.
        boundary = build_design([*rows, all_rows[3]], spec)
        self.assertEqual(boundary["independent_unit_count"], 7)
        self.assertEqual((boundary["rank"], boundary["residual_df"]), (2, 5))
        self.assertTrue(boundary["ready"])
        self.assertFalse(boundary["scientific_admission"])
        self.assertEqual(boundary["exclusions"], [])

    def test_preexisting_study_holds_are_retained(self):
        rows, spec = fixture()
        spec["holds"] = ["n1_not_frozen"]
        result = build_design(rows, spec)
        self.assertFalse(result["ready"])
        self.assertIn("n1_not_frozen", result["reasons"])

    def test_requested_partial_cell_does_not_impute_missing_factors(self):
        rows, spec = fixture()
        spec["requested_cells"] = [{"disease": "Kabuki"}]
        result = build_design(rows, spec)
        self.assertIsNone(result["factor_combinations"][0]["mean_estimable"])
        self.assertIn("partial_factor_cell", result["factor_combinations"][0]["reasons"])

    def test_input_permutation_is_deterministic_and_input_is_not_mutated(self):
        rows, spec = fixture()
        del spec["terms"]
        before = copy.deepcopy((rows, spec))
        result = build_design(rows, spec)
        self.assertEqual((rows, spec), before)
        spec["factors"] = dict(reversed(list(spec["factors"].items())))
        self.assertEqual(
            json.dumps(result, sort_keys=True),
            json.dumps(build_design(list(reversed(rows)), spec), sort_keys=True),
        )

    def test_technical_unknowns_and_optional_missing_factors_do_not_form_levels(self):
        rows, spec = fixture()
        spec["factors"]["optional"] = ["known"]
        rows[0]["batch"] = None
        result = build_design(rows, spec)
        self.assertTrue(result["ready"])
        self.assertFalse(result["missing_combinations"] == [])


class Rejections(unittest.TestCase):
    def test_malformed_specs(self):
        mutations = [
            lambda s: s.update(id=""),
            lambda s: s.update(factors=[]),
            lambda s: s.update(factors={"bad-name": ["a"]}),
            lambda s: s.update(factors={"disease": "Kabuki"}),
            lambda s: s["factors"].update(disease=["control", "control"]),
            lambda s: s["factors"].update(disease=[" control"]),
            lambda s: s.update(terms="disease"),
            lambda s: s.update(terms=[[]]),
            lambda s: s.update(terms=[["unknown"]]),
            lambda s: s.update(terms=[["disease"], ["disease"]]),
            lambda s: s.update(required_factors=["unknown"]),
            lambda s: s.update(minimum_residual_df=True),
            lambda s: s.update(minimum_residual_df=0),
            lambda s: s.update(allowed_unit_bases="verified_participant"),
        ]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                rows, spec = fixture()
                mutate(spec)
                with self.assertRaises(ValueError):
                    build_design(rows, spec)

    def test_malformed_contrasts(self):
        variants = [
            "contrast",
            [None],
            [{"id": "bad", "weights": {}, "extra": True}],
            [{"id": "bad", "weights": {}}],
            [{"id": "bad", "weights": {"unknown": 1}}],
            [{"id": "bad", "weights": []}],
        ]
        variants.extend(
            [
                [{"id": "bad", "weights": {"disease=Kabuki": value}}]
                for value in [True, "1", float("nan"), float("inf"), 1e7]
            ]
        )
        variants.append([{"id": "same", "weights": {"disease=Kabuki": 1}}] * 2)
        for value in variants:
            with self.subTest(value=value):
                rows, spec = fixture()
                spec["contrasts"] = value
                with self.assertRaises(ValueError):
                    build_design(rows, spec)

    def test_malformed_rows(self):
        for mutate in [
            lambda r: r.append(r[0]),
            lambda r: r.append(None),
            lambda r: r[0].update(assay_id="x\ny"),
            lambda r: r[0].update(covariates=[]),
            lambda r: r[0].update(participant_id=False),
            lambda r: r[0].update(platform=42),
            lambda r: r[0].update(reasons=["duplicate", "duplicate"]),
        ]:
            rows, spec = fixture()
            mutate(rows)
            with self.assertRaises(ValueError):
                build_design(rows, spec)
        for rows, spec in [(None, {}), ([], None)]:
            with self.assertRaises(ValueError):
                build_design(rows, spec)

    def test_malformed_requested_cells(self):
        for cells in [
            "bad",
            [None],
            [{}],
            [{"unknown": "x"}],
            [{"disease": "unknown"}],
            [{"disease": "Kabuki"}] * 2,
        ]:
            rows, spec = fixture()
            spec["requested_cells"] = cells
            with self.assertRaises(ValueError):
                build_design(rows, spec)

    def test_bounded_columns_terms_levels_cells_and_contrasts(self):
        variants = [
            {"factors": {f"f{i}": ["a"] for i in range(257)}},
            {"factors": {"disease": [str(i) for i in range(257)]}},
            {"terms": [["disease"]] * 257},
            {"contrasts": [{"id": "x", "weights": {"disease=Kabuki": 1}}] * 257},
            {"requested_cells": [{"disease": "Kabuki"}] * 257},
            {
                "factors": {"a": [str(i) for i in range(20)], "b": [str(i) for i in range(20)]},
                "terms": [["a", "b"]],
                "required_factors": [],
                "contrasts": [],
            },
            {
                "factors": {"a": [str(i) for i in range(20)], "b": [str(i) for i in range(20)]},
                "terms": [["a"], ["b"]],
                "required_factors": [],
                "contrasts": [],
            },
        ]
        for update in variants:
            rows, spec = fixture()
            spec.update(update)
            with self.assertRaises(ValueError):
                build_design(rows, spec)


if __name__ == "__main__":
    unittest.main()
