"""Offline unit tests for T06 clinical susceptibility feasibility qualification."""

from __future__ import annotations

import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t06_susceptibility_feasibility as t06


def _arm(
    study_id: str = "STU-01",
    arm_id: str = "arm_a",
    **overrides: object,
) -> dict[str, object]:
    base: dict[str, object] = {
        "study_id": study_id,
        "arm_id": arm_id,
        "host_organism": "human_patient",
        "exposure_class": "toxic_envenomation",
        "has_linked_genotype": True,
        "has_linked_exposure": True,
        "has_linked_clinical_outcome": True,
        "n_cases": 400,
        "n_controls": 800,
        "minor_allele_frequency": 0.25,
        "ancestry_strata_count": 1,
        "batch_confounded": False,
        "contains_personal_genotype": False,
        "contains_clinical_advice": False,
        "contains_toxin_activity_prediction": False,
    }
    base.update(overrides)
    return base


class T06StudyArmValidationTests(unittest.TestCase):
    def test_valid_arm_round_trip(self) -> None:
        arms = t06.validate_study_arms([_arm()])
        self.assertEqual(len(arms), 1)
        self.assertEqual(arms[0]["host_organism"], "human_patient")
        self.assertEqual(arms[0]["exposure_class"], "toxic_envenomation")
        self.assertFalse(arms[0]["contains_personal_genotype"])
        self.assertFalse(arms[0]["contains_clinical_advice"])
        self.assertFalse(arms[0]["contains_toxin_activity_prediction"])

    def test_rejects_empty_records_and_duplicate_keys(self) -> None:
        with self.assertRaises(ValueError):
            t06.validate_study_arms([])
        with self.assertRaises(ValueError):
            t06.validate_study_arms([_arm("S1", "a1"), _arm("S1", "a1")])

    def test_issue_117_safety_guard_rejections(self) -> None:
        for guard in (
            "contains_personal_genotype",
            "contains_clinical_advice",
            "contains_toxin_activity_prediction",
        ):
            with self.subTest(guard=guard):
                with self.assertRaises(t06.SafetyViolationError) as context:
                    t06.validate_study_arms([_arm(**{guard: True})])
                self.assertIn(guard, str(context.exception))

        with self.assertRaises(t06.SafetyViolationError) as multi_ctx:
            t06.validate_study_arms(
                [
                    _arm(
                        contains_personal_genotype=True,
                        contains_clinical_advice=True,
                        contains_toxin_activity_prediction=True,
                    )
                ]
            )
        message = str(multi_ctx.exception)
        self.assertIn("contains_personal_genotype", message)
        self.assertIn("contains_clinical_advice", message)
        self.assertIn("contains_toxin_activity_prediction", message)

    def test_fail_closed_field_type_and_domain_checks(self) -> None:
        bad_payloads: list[dict[str, object]] = [
            _arm(study_id="   "),
            _arm(arm_id=123),
            _arm(host_organism="reptile_model"),
            _arm(host_organism=None),
            _arm(exposure_class="dietary_exposure"),
            _arm(exposure_class=42),
            _arm(has_linked_genotype="yes"),
            _arm(has_linked_exposure=1),
            _arm(has_linked_clinical_outcome=None),
            _arm(n_cases=0),
            _arm(n_cases=True),
            _arm(n_controls=-5),
            _arm(minor_allele_frequency=0.0),
            _arm(minor_allele_frequency=0.51),
            _arm(minor_allele_frequency=float("nan")),
            _arm(minor_allele_frequency=True),
            _arm(minor_allele_frequency="0.2"),
            _arm(ancestry_strata_count=0),
            _arm(batch_confounded="false"),
            _arm(contains_personal_genotype="false"),
        ]
        for index, payload in enumerate(bad_payloads):
            with self.subTest(case=index):
                with self.assertRaises(ValueError):
                    t06.validate_study_arms([payload])


class T06SpeciesAndExposureSeparationTests(unittest.TestCase):
    def test_clean_human_patient_envenomation_passes(self) -> None:
        audit = t06.audit_species_and_exposure_separation([_arm("S1", "a1"), _arm("S1", "a2")])
        self.assertTrue(audit["separation_passed"])
        self.assertEqual(audit["blocking_reasons"], [])
        self.assertEqual(audit["host_organisms"], ["human_patient"])
        self.assertEqual(audit["exposure_classes"], ["toxic_envenomation"])
        self.assertTrue(audit["all_human_patients"])
        self.assertTrue(audit["all_linked_genotype_exposure_outcome"])
        self.assertTrue(audit["safety_boundaries_preserved"])

    def test_blocks_cross_species_and_non_patient_cohorts(self) -> None:
        audit = t06.audit_species_and_exposure_separation(
            [
                _arm("S1", "patient", host_organism="human_patient"),
                _arm("S1", "mouse", host_organism="mouse_host"),
                _arm("S1", "cell", host_organism="human_cell_line"),
                _arm("S1", "snake", host_organism="venomous_animal_specimen"),
            ]
        )
        self.assertFalse(audit["separation_passed"])
        self.assertIn("held_cross_species_pooling", audit["blocking_reasons"])
        self.assertIn("held_non_patient_cohort", audit["blocking_reasons"])

        mouse_only = t06.audit_species_and_exposure_separation(
            [_arm("S2", "mouse_only", host_organism="mouse_host")]
        )
        self.assertNotIn("held_cross_species_pooling", mouse_only["blocking_reasons"])
        self.assertIn("held_non_patient_cohort", mouse_only["blocking_reasons"])

    def test_blocks_vit_allergy_vs_envenomation_and_unlinked_data(self) -> None:
        mixed = t06.audit_species_and_exposure_separation(
            [
                _arm("S1", "envenomation_arm", exposure_class="toxic_envenomation"),
                _arm("S1", "vit", exposure_class="venom_immunotherapy_allergy"),
            ]
        )
        self.assertFalse(mixed["separation_passed"])
        self.assertEqual(mixed["blocking_reasons"], ["held_exposure_class_conflation"])

        vit_only = t06.audit_species_and_exposure_separation(
            [_arm("S2", "vit", exposure_class="venom_immunotherapy_allergy")]
        )
        self.assertEqual(vit_only["blocking_reasons"], ["held_exposure_class_conflation"])

        unlinked = t06.audit_species_and_exposure_separation(
            [
                _arm("S3", "u1", has_linked_genotype=False),
                _arm("S3", "u2", has_linked_clinical_outcome=False),
            ]
        )
        self.assertFalse(unlinked["all_linked_genotype_exposure_outcome"])
        self.assertEqual(unlinked["blocking_reasons"], ["held_unlinked_genotype_exposure_outcome"])

    def test_rejects_invalid_target_exposure_class(self) -> None:
        with self.assertRaises(ValueError):
            t06.audit_species_and_exposure_separation(
                [_arm()],
                target_exposure_class="invalid_class",  # type: ignore[arg-type]
            )


class T06PowerAndIdentifiabilityTests(unittest.TestCase):
    def test_normal_cdf_and_quantile_accuracy_and_validation(self) -> None:
        self.assertAlmostEqual(t06.standard_normal_cdf(0.0), 0.5, places=12)
        self.assertAlmostEqual(t06.standard_normal_quantile(0.5), 0.0, places=12)
        self.assertAlmostEqual(t06.standard_normal_quantile(0.975), 1.95996398454, places=8)
        self.assertAlmostEqual(t06.standard_normal_quantile(0.025), -1.95996398454, places=8)
        z_gwas = t06.standard_normal_quantile(1.0 - 5e-8 / 2.0)
        self.assertAlmostEqual(z_gwas, 5.4513103786, places=6)
        self.assertAlmostEqual(t06.standard_normal_cdf(z_gwas), 1.0 - 2.5e-8, places=12)

        with self.assertRaises(ValueError):
            t06.standard_normal_cdf(float("nan"))
        with self.assertRaises(ValueError):
            t06.standard_normal_cdf(True)
        for bad_prob in (0.0, 1.0, -0.1, float("inf"), True):
            with self.assertRaises(ValueError):
                t06.standard_normal_quantile(bad_prob)

    def test_exact_analytic_power_and_mdor_consistency(self) -> None:
        n_cases = 500
        n_controls = 1000
        maf = 0.25
        alpha = 0.05
        n_variants = 100
        target_power = 0.80
        assumed_or = 2.0

        result = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(n_cases=n_cases, n_controls=n_controls, minor_allele_frequency=maf)],
            alpha=alpha,
            n_variants_tested=n_variants,
            target_power=target_power,
            assumed_odds_ratio=assumed_or,
        )
        expected_se = math.sqrt((1.0 / n_cases + 1.0 / n_controls) / (2.0 * maf * (1.0 - maf)))
        expected_bonf = alpha / n_variants
        z_alpha = t06.standard_normal_quantile(1.0 - expected_bonf / 2.0)
        z_power = t06.standard_normal_quantile(target_power)
        expected_mdor = math.exp((z_alpha + z_power) * expected_se)

        self.assertAlmostEqual(result["log_or_se"], expected_se, places=12)
        self.assertAlmostEqual(result["bonferroni_alpha"], expected_bonf, places=12)
        self.assertIsNotNone(result["minimum_detectable_odds_ratio"])
        assert result["minimum_detectable_odds_ratio"] is not None
        self.assertAlmostEqual(result["minimum_detectable_odds_ratio"], expected_mdor, places=10)
        self.assertEqual(result["disposition"], "admitted_feasibility_qualified")
        self.assertFalse(result["promotes_t06_milestones"])
        self.assertTrue(result["safety_boundaries_preserved"])

        at_mdor = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(n_cases=n_cases, n_controls=n_controls, minor_allele_frequency=maf)],
            alpha=alpha,
            n_variants_tested=n_variants,
            target_power=target_power,
            assumed_odds_ratio=expected_mdor,
        )
        self.assertAlmostEqual(at_mdor["achieved_power"], target_power, places=6)

    def test_power_and_mdor_monotonicity(self) -> None:
        small = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(n_cases=50, n_controls=100, minor_allele_frequency=0.15)],
            n_variants_tested=100,
        )
        large = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(n_cases=500, n_controls=1000, minor_allele_frequency=0.15)],
            n_variants_tested=100,
        )
        self.assertLess(small["achieved_power"], large["achieved_power"])
        self.assertGreater(
            small["minimum_detectable_odds_ratio"], large["minimum_detectable_odds_ratio"]
        )
        self.assertEqual(small["disposition"], "held_underpowered")
        self.assertEqual(large["disposition"], "admitted_feasibility_qualified")

        low_maf = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(n_cases=200, n_controls=400, minor_allele_frequency=0.05)],
            n_variants_tested=50,
        )
        high_maf = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(n_cases=200, n_controls=400, minor_allele_frequency=0.40)],
            n_variants_tested=50,
        )
        self.assertLess(low_maf["achieved_power"], high_maf["achieved_power"])
        self.assertGreater(
            low_maf["minimum_detectable_odds_ratio"], high_maf["minimum_detectable_odds_ratio"]
        )

        few_variants = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(n_cases=200, n_controls=400, minor_allele_frequency=0.20)],
            n_variants_tested=10,
        )
        many_variants = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(n_cases=200, n_controls=400, minor_allele_frequency=0.20)],
            n_variants_tested=10000,
        )
        self.assertGreater(few_variants["achieved_power"], many_variants["achieved_power"])
        self.assertLess(
            few_variants["minimum_detectable_odds_ratio"],
            many_variants["minimum_detectable_odds_ratio"],
        )

    def test_batch_and_population_stratification_identifiability_gates(self) -> None:
        batch_bad = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(batch_confounded=True)]
        )
        self.assertFalse(batch_bad["identifiable"])
        self.assertEqual(batch_bad["disposition"], "held_confounded_or_unlinked")
        self.assertIn("held_batch_confounded", batch_bad["identifiability_flags"])

        unadjusted_strata = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(ancestry_strata_count=4)],
            ancestry_adjustment_applied=False,
        )
        self.assertFalse(unadjusted_strata["identifiable"])
        self.assertEqual(unadjusted_strata["disposition"], "held_confounded_or_unlinked")
        self.assertIn(
            "held_unadjusted_population_stratification",
            unadjusted_strata["identifiability_flags"],
        )

        adjusted_strata = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm(ancestry_strata_count=4)],
            ancestry_adjustment_applied=True,
        )
        self.assertTrue(adjusted_strata["identifiable"])
        self.assertEqual(adjusted_strata["disposition"], "admitted_feasibility_qualified")

    def test_heterogeneous_two_arm_preserves_within_arm_information(self) -> None:
        result = t06.evaluate_susceptibility_power_and_identifiability(
            [
                _arm(
                    "HET-01",
                    "arm_a",
                    n_cases=1000,
                    n_controls=10,
                    minor_allele_frequency=0.01,
                    ancestry_strata_count=2,
                ),
                _arm(
                    "HET-01",
                    "arm_b",
                    n_cases=10,
                    n_controls=1000,
                    minor_allele_frequency=0.49,
                    ancestry_strata_count=2,
                ),
            ],
            alpha=0.05,
            n_variants_tested=100,
            target_power=0.80,
            assumed_odds_ratio=2.0,
            ancestry_adjustment_applied=True,
        )
        info_a = (2.0 * 0.01 * 0.99) / (1.0 / 1000.0 + 1.0 / 10.0)
        info_b = (2.0 * 0.49 * 0.51) / (1.0 / 10.0 + 1.0 / 1000.0)
        expected_se = 1.0 / math.sqrt(info_a + info_b)

        self.assertAlmostEqual(result["total_fisher_information"], info_a + info_b, places=10)
        self.assertAlmostEqual(result["log_or_se"], expected_se, places=10)
        self.assertLess(result["achieved_power"], 0.10)
        self.assertAlmostEqual(result["achieved_power"], 0.028158, places=4)
        self.assertTrue(result["identifiable"])
        self.assertEqual(result["disposition"], "held_underpowered")
        self.assertFalse(result["mdor_unrepresentable"])

    def test_sparse_rare_allele_unrepresentable_mdor_avoids_overflow(self) -> None:
        clean = t06.evaluate_susceptibility_power_and_identifiability(
            [_arm("SPARSE-01", "clean", n_cases=10, n_controls=20, minor_allele_frequency=1e-6)],
            alpha=0.05,
            n_variants_tested=100,
            target_power=0.80,
            assumed_odds_ratio=2.0,
        )
        self.assertIsNone(clean["minimum_detectable_odds_ratio"])
        self.assertTrue(clean["mdor_unrepresentable"])
        self.assertGreater(clean["minimum_detectable_log_or"], t06.MAX_REPRESENTABLE_LOG_OR)
        self.assertTrue(clean["identifiable"])
        self.assertEqual(clean["disposition"], "held_underpowered")

        confounded = t06.evaluate_susceptibility_power_and_identifiability(
            [
                _arm(
                    "SPARSE-02",
                    "confounded_unlinked",
                    n_cases=10,
                    n_controls=20,
                    minor_allele_frequency=1e-6,
                    has_linked_exposure=False,
                    batch_confounded=True,
                )
            ],
            alpha=0.05,
            n_variants_tested=100,
            target_power=0.80,
            assumed_odds_ratio=2.0,
        )
        self.assertIsNone(confounded["minimum_detectable_odds_ratio"])
        self.assertTrue(confounded["mdor_unrepresentable"])
        self.assertFalse(confounded["identifiable"])
        self.assertEqual(confounded["disposition"], "held_confounded_or_unlinked")
        self.assertIn(
            "held_unlinked_genotype_exposure_outcome",
            confounded["identifiability_flags"],
        )
        self.assertIn("held_batch_confounded", confounded["identifiability_flags"])

    def test_invalid_power_parameters_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            t06.evaluate_susceptibility_power_and_identifiability([_arm()], alpha=0.0)
        with self.assertRaises(ValueError):
            t06.evaluate_susceptibility_power_and_identifiability([_arm()], alpha=True)
        with self.assertRaises(ValueError):
            t06.evaluate_susceptibility_power_and_identifiability([_arm()], n_variants_tested=0)
        with self.assertRaises(ValueError):
            t06.evaluate_susceptibility_power_and_identifiability([_arm()], target_power=1.0)
        with self.assertRaises(ValueError):
            t06.evaluate_susceptibility_power_and_identifiability([_arm()], assumed_odds_ratio=1.0)
        with self.assertRaises(ValueError):
            t06.evaluate_susceptibility_power_and_identifiability(
                [_arm()],
                ancestry_adjustment_applied="yes",  # type: ignore[arg-type]
            )
        with self.assertRaises(ValueError):
            t06.evaluate_susceptibility_power_and_identifiability(
                [_arm()], alpha=0.5, n_variants_tested=1, target_power=0.4
            )


class T06SuiteAndCliTests(unittest.TestCase):
    def test_qualification_suite_deterministic_and_passes(self) -> None:
        first = t06.run_qualification_suite(seed=20261215)
        second = t06.run_qualification_suite(seed=20261215)
        self.assertEqual(first, second)
        self.assertTrue(first["all_checks_passed"])
        self.assertFalse(first["promotes_t06_milestones"])
        self.assertTrue(first["safety_boundaries_preserved"])
        self.assertFalse(first["admits_clinical_cohorts"])
        self.assertEqual(len(first["safety_guard_checks"]), 3)
        self.assertTrue(all(item["rejected"] for item in first["safety_guard_checks"]))

        with self.assertRaises(ValueError):
            t06.run_qualification_suite(seed=True)

    def test_cli_determinism_readme_md013_and_overwrite_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_a = Path(tmp_dir) / "run_a"
            out_b = Path(tmp_dir) / "run_b"

            buf_a = io.StringIO()
            with redirect_stdout(buf_a):
                rc_a = t06.main(["--out-dir", str(out_a), "--seed", "20261215"])
            self.assertEqual(rc_a, 0)
            receipt_a = json.loads(buf_a.getvalue())

            buf_b = io.StringIO()
            with redirect_stdout(buf_b):
                rc_b = t06.main(["--out-dir", str(out_b), "--seed", "20261215"])
            self.assertEqual(rc_b, 0)
            receipt_b = json.loads(buf_b.getvalue())

            self.assertEqual(receipt_a["artifact_sha256"], receipt_b["artifact_sha256"])
            self.assertFalse(receipt_a["promotes_t06_milestones"])
            self.assertTrue(receipt_a["safety_boundaries_preserved"])
            self.assertEqual(
                set(receipt_a["artifact_sha256"].keys()),
                {"t06-susceptibility-feasibility.json", "method-spec.json", "README.md"},
            )

            readme_lines = (out_a / "README.md").read_text(encoding="utf-8").splitlines()
            for line in readme_lines:
                if not line.startswith("|"):
                    self.assertLessEqual(len(line), 80, f"MD013 violation: {line}")

            with self.assertRaises(FileExistsError):
                t06.write_qualification_artifacts(out_a, seed=20261215)

    def test_write_artifacts_fails_closed_if_suite_fails(self) -> None:
        failing_suite = t06.run_qualification_suite(seed=20261215)
        failing_suite["all_checks_passed"] = False
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = Path(tmp_dir) / "should_not_create"
            with patch.object(t06, "run_qualification_suite", return_value=failing_suite):
                with self.assertRaises(RuntimeError):
                    t06.write_qualification_artifacts(target, seed=20261215)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
