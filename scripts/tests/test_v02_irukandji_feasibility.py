"""Offline unit tests for V02 Irukandji taxonomic, Darwin Core, and power feasibility gate."""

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
import v02_irukandji_feasibility as v02


def _rec(
    record_id: str = "REC-001",
    reported_taxon: str = "Alatina alata",
    **overrides: object,
) -> dict[str, object]:
    base: dict[str, object] = {
        "record_id": record_id,
        "reported_taxon": reported_taxon,
        "life_stage": "adult",
        "material_entity_id": f"MAT-{record_id}",
        "occurrence_id": f"OCC-{record_id}",
        "event_id": f"EVT-{record_id}",
        "voucher_or_genetic_verified": True,
        "clinical_outcome_linked": True,
        "outcome_severe": False,
    }
    base.update(overrides)
    return base


class TaxonCanonicalizationTests(unittest.TestCase):
    def test_historical_synonyms_and_raw_literal_preservation(self) -> None:
        moseri = v02.canonicalize_taxon("  Alatina   moseri ")
        self.assertEqual(moseri["reported_taxon"], "  Alatina   moseri ")
        self.assertEqual(moseri["canonical_taxon"], "Alatina alata")
        self.assertEqual(moseri["taxon_rank"], "species")
        self.assertTrue(moseri["is_synonym_mapped"])
        self.assertEqual(moseri["reported_aphia_id"], 289382)
        self.assertEqual(moseri["canonical_aphia_id"], 289378)
        self.assertEqual(moseri["worms_disposition"], "unaccepted_junior_synonym")

        mordens = v02.canonicalize_taxon("Alatina mordens")
        self.assertEqual(mordens["reported_taxon"], "Alatina mordens")
        self.assertEqual(mordens["canonical_taxon"], "Alatina alata")
        self.assertTrue(mordens["is_synonym_mapped"])
        self.assertEqual(mordens["reported_aphia_id"], 289381)
        self.assertEqual(mordens["canonical_aphia_id"], 289378)
        self.assertEqual(mordens["worms_disposition"], "unaccepted_synonym_via_a_moseri")

        alata = v02.canonicalize_taxon("Alatina alata")
        self.assertEqual(alata["canonical_taxon"], "Alatina alata")
        self.assertFalse(alata["is_synonym_mapped"])
        self.assertEqual(alata["worms_disposition"], "accepted")

    def test_genus_only_unidentified_binomial_and_invalid_taxon(self) -> None:
        genus = v02.canonicalize_taxon("Morbakka sp.")
        self.assertEqual(genus["reported_taxon"], "Morbakka sp.")
        self.assertEqual(genus["canonical_taxon"], "Morbakka sp.")
        self.assertEqual(genus["taxon_rank"], "genus_only")
        self.assertFalse(genus["is_synonym_mapped"])

        unid = v02.canonicalize_taxon("unidentified")
        self.assertEqual(unid["taxon_rank"], "unidentified")
        self.assertEqual(unid["canonical_taxon"], "unidentified")

        carukia = v02.canonicalize_taxon("Carukia barnesi")
        self.assertEqual(carukia["taxon_rank"], "species")
        self.assertEqual(carukia["canonical_taxon"], "Carukia barnesi")
        self.assertIsNone(carukia["reported_aphia_id"])

        for bad in ("", "   ", "Alatina alata var. extra", "123 456"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    v02.canonicalize_taxon(bad)


class RecordValidationTests(unittest.TestCase):
    def test_valid_records_and_duplicate_material_entity_consistency(self) -> None:
        rows = v02.validate_specimen_records(
            [
                _rec("R1", "Alatina moseri", material_entity_id="MAT-SHARED", outcome_severe=True),
                _rec("R2", "Alatina alata", material_entity_id="MAT-SHARED", outcome_severe=True),
                _rec(
                    "R3",
                    "Morbakka sp.",
                    material_entity_id=None,
                    occurrence_id=None,
                    event_id=None,
                    voucher_or_genetic_verified=False,
                    clinical_outcome_linked=False,
                    outcome_severe=None,
                ),
            ]
        )
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["reported_taxon"], "Alatina moseri")
        self.assertIsNone(rows[2]["material_entity_id"])

    def test_fail_closed_validation_rejections(self) -> None:
        with self.assertRaises(ValueError):
            v02.validate_specimen_records([])

        with self.assertRaises(ValueError):
            v02.validate_specimen_records(["not-a-mapping"])  # type: ignore[list-item]

        bad_key_row: dict[object, object] = {**_rec("R1"), 123: "bad"}
        with self.assertRaises(ValueError):
            v02.validate_specimen_records([bad_key_row])  # type: ignore[list-item]

        missing_key = _rec("R1")
        del missing_key["event_id"]
        extra_key = {**_rec("R1"), "unexpected": 1}
        for bad_row in (
            missing_key,
            extra_key,
            _rec("   "),
            _rec(record_id=123),
            _rec("R1", reported_taxon=""),
            _rec("R1", life_stage="juvenile"),
            _rec("R1", life_stage=99),
            _rec("R1", material_entity_id="   "),
            _rec("R1", material_entity_id=42),
            _rec("R1", occurrence_id=""),
            _rec("R1", event_id=False),
            _rec("R1", voucher_or_genetic_verified=1),
            _rec("R1", clinical_outcome_linked="true"),
            _rec("R1", outcome_severe=1),
            _rec("R1", clinical_outcome_linked=True, outcome_severe=None),
            _rec("R1", clinical_outcome_linked=False, outcome_severe=True),
        ):
            with self.subTest(bad_row=bad_row):
                with self.assertRaises(ValueError):
                    v02.validate_specimen_records([bad_row])

        with self.assertRaises(ValueError):
            v02.validate_specimen_records([_rec("DUP"), _rec("DUP")])

        with self.assertRaises(ValueError):
            v02.validate_specimen_records(
                [
                    _rec("R1", "Alatina alata", material_entity_id="MAT-1", outcome_severe=True),
                    _rec("R2", "Alatina alata", material_entity_id="MAT-1", outcome_severe=False),
                ]
            )


class TaxonomicAndLinkageAuditTests(unittest.TestCase):
    def test_taxonomic_audit_separates_tiers_and_blocks_synonym_inflation(self) -> None:
        validated = v02.validate_specimen_records(
            [
                _rec("R1", "Alatina moseri", voucher_or_genetic_verified=True),
                _rec("R2", "Alatina mordens", voucher_or_genetic_verified=True),
                _rec("R3", "Carukia barnesi", voucher_or_genetic_verified=False),
                _rec("R4", "Morbakka sp.", voucher_or_genetic_verified=False),
                _rec("R5", "unidentified", voucher_or_genetic_verified=False),
            ]
        )
        audit = v02.audit_taxonomic_deduplication(validated)
        self.assertEqual(
            audit["raw_reported_taxon_labels"],
            [
                "Alatina mordens",
                "Alatina moseri",
                "Carukia barnesi",
                "Morbakka sp.",
                "unidentified",
            ],
        )
        self.assertEqual(audit["canonical_species_labels"], ["Alatina alata", "Carukia barnesi"])
        self.assertTrue(audit["synonym_pseudo_arm_inflation_detected"])
        self.assertEqual(
            audit["collapsed_synonym_groups"],
            {"Alatina alata": ["Alatina mordens", "Alatina moseri"]},
        )
        self.assertEqual(audit["voucher_verified_species_records"], ["R1", "R2"])
        self.assertEqual(audit["unverified_species_records"], ["R3"])
        self.assertEqual(audit["genus_only_records"], ["R4"])
        self.assertEqual(audit["unidentified_records"], ["R5"])

    def test_darwin_core_audit_detects_conflation_and_duplicate_material_entities(self) -> None:
        validated = v02.validate_specimen_records(
            [
                _rec("R1", material_entity_id="MAT-1", occurrence_id="OCC-1", event_id="EVT-1"),
                _rec("R2", material_entity_id="MAT-1", occurrence_id="OCC-2", event_id="EVT-2"),
                _rec("R3", material_entity_id="OCC-3", occurrence_id="OCC-3", event_id="EVT-3"),
                _rec("R4", material_entity_id="EVT-1", occurrence_id="OCC-4", event_id="EVT-4"),
                _rec(
                    "R5",
                    material_entity_id=None,
                    occurrence_id=None,
                    event_id=None,
                    clinical_outcome_linked=False,
                    outcome_severe=None,
                ),
            ]
        )
        audit = v02.audit_darwin_core_linkage(validated)
        self.assertFalse(audit["dwc_separation_preserved"])
        self.assertEqual(audit["conflated_dwc_id_records"], ["R3", "R4"])
        self.assertEqual(audit["duplicate_material_entity_records"], ["R2"])
        self.assertEqual(audit["unique_material_entity_count"], 3)
        self.assertEqual(audit["records_with_distinct_dwc_ids"], 2)
        self.assertAlmostEqual(audit["dwc_linkage_completeness_rate"], 0.4)


class ExactTwoProportionPowerTests(unittest.TestCase):
    def test_fisher_exact_two_sided_p_known_values_and_errors(self) -> None:
        self.assertAlmostEqual(v02.fisher_exact_two_sided_p(5, 5, 0, 5), 2.0 / 252.0, places=12)
        self.assertAlmostEqual(v02.fisher_exact_two_sided_p(0, 0, 0, 5), 1.0, places=12)
        self.assertAlmostEqual(v02.fisher_exact_two_sided_p(2, 4, 2, 4), 1.0, places=12)

        for args in (
            (-1, 5, 0, 5),
            (6, 5, 0, 5),
            (0, 5, 6, 5),
            (True, 5, 0, 5),
            (0, 600, 0, 500),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    v02.fisher_exact_two_sided_p(*args)  # type: ignore[arg-type]

    def test_exact_power_and_mde_edge_cases_and_monotonicity(self) -> None:
        self.assertEqual(v02.exact_two_proportion_power(0, 10, 0.2, 0.5), 0.0)
        self.assertEqual(v02.exact_two_proportion_power(2, 2, 0.2, 0.9, alpha=0.05), 0.0)
        self.assertAlmostEqual(
            v02.exact_two_proportion_power(10, 10, 0.0, 1.0, alpha=0.05), 1.0, places=12
        )

        pwr_small = v02.exact_two_proportion_power(10, 10, 0.2, 0.45, alpha=0.05)
        pwr_large = v02.exact_two_proportion_power(70, 70, 0.2, 0.45, alpha=0.05)
        self.assertLess(pwr_small, 0.30)
        self.assertGreater(pwr_large, 0.85)

        self.assertEqual(v02.exact_two_proportion_mde(0, 10, 0.2), (None, "unattainable"))
        self.assertEqual(v02.exact_two_proportion_mde(2, 2, 0.2), (None, "unattainable"))
        self.assertEqual(
            v02.exact_two_proportion_mde(10, 10, 1.0, direction="increase"),
            (None, "unattainable"),
        )
        self.assertEqual(
            v02.exact_two_proportion_mde(10, 10, 0.0, direction="decrease"),
            (None, "unattainable"),
        )

        up_mde, up_dir = v02.exact_two_proportion_mde(68, 68, 0.20, direction="increase")
        self.assertEqual(up_dir, "increase")
        self.assertIsNotNone(up_mde)
        assert up_mde is not None
        self.assertLess(up_mde, 0.25)
        self.assertGreaterEqual(
            v02.exact_two_proportion_power(68, 68, 0.20, 0.20 + up_mde), 0.80 - 1e-6
        )

        dn_mde, dn_dir = v02.exact_two_proportion_mde(68, 68, 0.80, direction="decrease")
        self.assertEqual(dn_dir, "decrease")
        self.assertIsNotNone(dn_mde)
        assert dn_mde is not None
        self.assertAlmostEqual(dn_mde, up_mde, places=5)

    def test_power_and_mde_invalid_parameter_rejections(self) -> None:
        with self.assertRaises(ValueError):
            v02.exact_two_proportion_power(600, 500, 0.2, 0.5)
        with self.assertRaises(ValueError):
            v02.exact_two_proportion_power(10, 10, 0.2, 0.5, alpha=0.0)
        with self.assertRaises(ValueError):
            v02.exact_two_proportion_power(10, 10, -0.1, 0.5)
        with self.assertRaises(ValueError):
            v02.exact_two_proportion_power(10, 10, 0.2, 1.2)
        with self.assertRaises(ValueError):
            v02.exact_two_proportion_power(10, 10, math.nan, 0.5)
        with self.assertRaises(ValueError):
            v02.exact_two_proportion_power(10, 10, True, 0.5)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            v02.exact_two_proportion_mde(10, 10, 0.2, target_power=1.0)
        with self.assertRaises(ValueError):
            v02.exact_two_proportion_mde(10, 10, 0.2, direction="both")  # type: ignore[arg-type]


class FeasibilityEvaluationTests(unittest.TestCase):
    def test_parameter_validation_and_decrease_direction_and_polyp_exclusion(self) -> None:
        sample = [
            _rec("R1", "Alatina alata", life_stage="adult"),
            _rec("R2", "Alatina alata", life_stage="polyp"),
            _rec("R3", "Alatina alata", life_stage="medusa"),
            _rec("R4", "Alatina alata", life_stage="medusa", material_entity_id="MAT-R3"),
        ]
        res = v02.evaluate_irukandji_feasibility(
            sample,
            comparator_mode="life_stage",
            baseline_severe_rate=0.85,
            target_risk_difference=0.25,
        )
        self.assertEqual(res["disposition"], "held_insufficient_comparator_evidence")
        self.assertEqual(res["power_audit"]["alternative_severe_rate"], 0.60)
        self.assertEqual(res["power_audit"]["arm_a_n"], 1)
        self.assertEqual(res["power_audit"]["arm_b_n"], 1)

        bad_kwargs: list[dict[str, object]] = [
            {"comparator_mode": "invalid_mode"},
            {"alpha": 1.0},
            {"target_power": 0.0},
            {"baseline_severe_rate": 1.5},
            {"target_risk_difference": 0.0},
            {"max_acceptable_mde": 0.0},
            {"min_linkage_completeness": 1.5},
            {"baseline_severe_rate": 0.5, "target_risk_difference": 0.6},
        ]
        for kwargs in bad_kwargs:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    v02.evaluate_irukandji_feasibility(sample, **kwargs)  # type: ignore[arg-type]

    def test_qualification_suite_determinism_and_governance_flags(self) -> None:
        run_a = v02.run_qualification_suite(seed=20261215)
        run_b = v02.run_qualification_suite(seed=20261215)
        self.assertEqual(run_a, run_b)
        self.assertTrue(run_a["all_checks_passed"])
        self.assertFalse(run_a["promotes_v02_milestones"])
        self.assertFalse(run_a["admits_clinical_linkage"])

        s1 = run_a["scenarios"]["synonym_inflation_and_genus_only_blocked"]["evaluation"]
        self.assertEqual(s1["disposition"], "held_insufficient_comparator_evidence")
        self.assertEqual(len(s1["comparator_arms"]), 1)
        self.assertEqual(s1["comparator_arms"][0]["arm_label"], "Alatina alata")
        self.assertIn("Alatina moseri", s1["taxonomic_audit"]["raw_reported_taxon_labels"])
        self.assertIn("Alatina mordens", s1["taxonomic_audit"]["raw_reported_taxon_labels"])
        self.assertEqual(len(s1["taxonomic_audit"]["genus_only_records"]), 12)

        s2 = run_a["scenarios"]["unlinked_specimen_event_and_dwc_conflation_blocked"]["evaluation"]
        self.assertEqual(s2["disposition"], "held_unlinked_specimen_event")
        self.assertFalse(s2["linkage_audit"]["dwc_separation_preserved"])

    def test_artifact_writing_overwrite_refusal_cli_and_md013(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "v02-out"
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = v02.main(["--out-dir", str(out_dir), "--seed", "20261215"])
            self.assertEqual(code, 0)
            receipt = json.loads(buf.getvalue())
            self.assertFalse(receipt["promotes_v02_milestones"])
            self.assertFalse(receipt["admits_clinical_linkage"])
            self.assertTrue(receipt["all_checks_passed"])

            for name in ("v02-irukandji-feasibility.json", "method-spec.json", "README.md"):
                self.assertTrue((out_dir / name).is_file())

            readme_lines = (out_dir / "README.md").read_text(encoding="utf-8").splitlines()
            for line_no, line in enumerate(readme_lines, 1):
                self.assertLessEqual(
                    len(line), 80, f"README line {line_no} exceeds 80 chars: {line!r}"
                )

            with self.assertRaises(FileExistsError):
                v02.write_qualification_artifacts(out_dir, seed=20261215)

            failing_suite = v02.run_qualification_suite(seed=20261215)
            failing_suite["all_checks_passed"] = False
            with patch.object(v02, "run_qualification_suite", return_value=failing_suite):
                with self.assertRaises(RuntimeError):
                    v02.write_qualification_artifacts(Path(tmp) / "v02-fail")

    def test_committed_artifacts_match_deterministic_generation(self) -> None:
        committed_dir = v02.ROOT / v02.OUT_DIR_DEFAULT
        with tempfile.TemporaryDirectory() as tmp:
            fresh_dir = Path(tmp) / "fresh"
            v02.write_qualification_artifacts(fresh_dir, seed=v02.QUALIFICATION_SEED)
            for name in ("v02-irukandji-feasibility.json", "method-spec.json", "README.md"):
                self.assertEqual(
                    (committed_dir / name).read_bytes(),
                    (fresh_dir / name).read_bytes(),
                    f"Committed artifact drifted from deterministic output: {name}",
                )


if __name__ == "__main__":
    unittest.main()
