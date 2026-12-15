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

        s7 = run_a["scenarios"]["shared_occurrence_event_pseudoreplication_blocked"]["evaluation"]
        self.assertEqual(s7["disposition"], "held_insufficient_comparator_evidence")
        self.assertEqual(s7["linkage_audit"]["independent_biological_unit_count"], 2)
        self.assertEqual(s7["power_audit"]["arm_a_n"], 1)
        self.assertEqual(s7["power_audit"]["arm_b_n"], 1)
        self.assertEqual(s7["power_audit"]["achieved_power"], 0.0)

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

    def test_shared_occurrence_and_event_pseudoreplication_regression_68_per_species(self) -> None:
        records: list[dict[str, object]] = []
        for idx in range(1, 69):
            records.append(
                _rec(
                    f"A-{idx:03d}",
                    "Alatina alata",
                    material_entity_id=f"MAT-A-{idx:03d}",
                    occurrence_id="OCC-SHARED-A",
                    event_id="EVT-SHARED-A",
                    outcome_severe=False,
                )
            )
            records.append(
                _rec(
                    f"B-{idx:03d}",
                    "Carukia barnesi",
                    material_entity_id=f"MAT-B-{idx:03d}",
                    occurrence_id="OCC-SHARED-B",
                    event_id="EVT-SHARED-B",
                    outcome_severe=True,
                )
            )

        res = v02.evaluate_irukandji_feasibility(records, comparator_mode="identified_species")
        self.assertEqual(res["disposition"], "held_insufficient_comparator_evidence")
        self.assertEqual(res["linkage_audit"]["unique_material_entity_count"], 136)
        self.assertEqual(res["linkage_audit"]["unique_occurrence_count"], 2)
        self.assertEqual(res["linkage_audit"]["unique_event_count"], 2)
        self.assertEqual(res["linkage_audit"]["independent_biological_unit_count"], 2)
        self.assertEqual(res["linkage_audit"]["multi_specimen_cluster_count"], 2)
        self.assertEqual(len(res["linkage_audit"]["clustered_specimen_records"]), 136)
        self.assertTrue(res["linkage_audit"]["biological_unit_resolution_preserved"])
        self.assertEqual(res["power_audit"]["arm_a_n"], 1)
        self.assertEqual(res["power_audit"]["arm_b_n"], 1)
        self.assertEqual(res["power_audit"]["achieved_power"], 0.0)
        self.assertIsNone(res["power_audit"]["mde"])
        self.assertEqual(res["power_audit"]["mde_direction"], "unattainable")
        self.assertAlmostEqual(res["power_audit"]["observed_fisher_exact_p"] or 0.0, 1.0, places=12)
        self.assertFalse(res["power_audit"]["power_gate_passed"])
        self.assertIn("specimen_clustering_reduced_independent_units", res["blocking_reasons"])

        # Reversed record order must yield identical arm and power summaries.
        rev = v02.evaluate_irukandji_feasibility(
            list(reversed(records)), comparator_mode="identified_species"
        )
        self.assertEqual(rev["comparator_arms"], res["comparator_arms"])
        self.assertEqual(rev["power_audit"], res["power_audit"])

    def test_shared_occurrence_only_shared_event_only_and_transitive_clustering(self) -> None:
        # 68 distinct material IDs & event IDs sharing one occurrence_id per species.
        occ_shared = [
            _rec(
                f"OA-{i:03d}",
                "Alatina alata",
                material_entity_id=f"MAT-OA-{i:03d}",
                occurrence_id="OCC-ONLY-A",
                event_id=f"EVT-OA-{i:03d}",
                outcome_severe=False,
            )
            for i in range(1, 69)
        ] + [
            _rec(
                f"OB-{i:03d}",
                "Carukia barnesi",
                material_entity_id=f"MAT-OB-{i:03d}",
                occurrence_id="OCC-ONLY-B",
                event_id=f"EVT-OB-{i:03d}",
                outcome_severe=True,
            )
            for i in range(1, 69)
        ]
        res_occ = v02.evaluate_irukandji_feasibility(occ_shared)
        self.assertEqual(res_occ["disposition"], "held_insufficient_comparator_evidence")
        self.assertEqual(res_occ["power_audit"]["arm_a_n"], 1)
        self.assertEqual(res_occ["power_audit"]["arm_b_n"], 1)
        self.assertEqual(res_occ["power_audit"]["achieved_power"], 0.0)

        # 68 distinct material IDs & occurrence IDs sharing one event_id per species.
        evt_shared = [
            _rec(
                f"EA-{i:03d}",
                "Alatina alata",
                material_entity_id=f"MAT-EA-{i:03d}",
                occurrence_id=f"OCC-EA-{i:03d}",
                event_id="EVT-ONLY-A",
                outcome_severe=False,
            )
            for i in range(1, 69)
        ] + [
            _rec(
                f"EB-{i:03d}",
                "Carukia barnesi",
                material_entity_id=f"MAT-EB-{i:03d}",
                occurrence_id=f"OCC-EB-{i:03d}",
                event_id="EVT-ONLY-B",
                outcome_severe=True,
            )
            for i in range(1, 69)
        ]
        res_evt = v02.evaluate_irukandji_feasibility(evt_shared)
        self.assertEqual(res_evt["disposition"], "held_insufficient_comparator_evidence")
        self.assertEqual(res_evt["power_audit"]["arm_a_n"], 1)
        self.assertEqual(res_evt["power_audit"]["arm_b_n"], 1)

        # Transitive chain via shared occurrence then shared event collapses to 1 unit.
        chain = [
            _rec(
                "C1",
                "Alatina alata",
                material_entity_id="MAT-C1",
                occurrence_id="OCC-C1",
                event_id="EVT-C1",
            ),
            _rec(
                "C2",
                "Alatina moseri",
                material_entity_id="MAT-C2",
                occurrence_id="OCC-C1",
                event_id="EVT-C2",
            ),
            _rec(
                "C3",
                "Alatina mordens",
                material_entity_id="MAT-C3",
                occurrence_id="OCC-C3",
                event_id="EVT-C2",
            ),
            _rec(
                "C4",
                "Carukia barnesi",
                material_entity_id="MAT-C4",
                occurrence_id="OCC-C4",
                event_id="EVT-C4",
            ),
        ]
        res_chain = v02.evaluate_irukandji_feasibility(chain)
        self.assertEqual(res_chain["linkage_audit"]["independent_biological_unit_count"], 2)
        self.assertEqual(res_chain["power_audit"]["arm_a_n"], 1)
        self.assertEqual(res_chain["power_audit"]["arm_b_n"], 1)
        arm_by_label = {arm["arm_label"]: arm for arm in res_chain["comparator_arms"]}
        self.assertEqual(
            arm_by_label["Alatina alata"]["source_reported_taxa"],
            ["Alatina alata", "Alatina mordens", "Alatina moseri"],
        )

    def test_unresolved_clusters_occurrence_event_conflation_and_unverified_tiers(self) -> None:
        # Conflicting outcomes inside one shared occurrence/event cluster must be held.
        conflict_outcome = [
            _rec(
                "U1",
                "Alatina alata",
                material_entity_id="MAT-U1",
                occurrence_id="OCC-U1",
                event_id="EVT-U1",
                outcome_severe=False,
            ),
            _rec(
                "U2",
                "Alatina alata",
                material_entity_id="MAT-U2",
                occurrence_id="OCC-U1",
                event_id="EVT-U1",
                outcome_severe=True,
            ),
            _rec("U3", "Carukia barnesi", outcome_severe=True),
        ]
        res_u = v02.evaluate_irukandji_feasibility(conflict_outcome)
        self.assertEqual(res_u["disposition"], "held_unlinked_specimen_event")
        self.assertFalse(res_u["linkage_audit"]["biological_unit_resolution_preserved"])
        self.assertEqual(res_u["linkage_audit"]["unresolved_biological_unit_records"], ["U1", "U2"])
        self.assertIn("unresolved_biological_unit_cluster", res_u["blocking_reasons"])
        self.assertEqual(res_u["power_audit"]["arm_a_n"], 1)
        self.assertEqual(res_u["power_audit"]["arm_b_n"], 0)

        # Cross-species shared event + mixed complete/incomplete cluster + unverified/unidentified.
        mixed = [
            _rec(
                "M1",
                "Alatina alata",
                material_entity_id="MAT-M1",
                occurrence_id="OCC-M1",
                event_id="EVT-MIX",
            ),
            _rec(
                "M2",
                "Carukia barnesi",
                material_entity_id="MAT-M2",
                occurrence_id="OCC-M2",
                event_id="EVT-MIX",
            ),
            _rec(
                "M3",
                "Alatina alata",
                material_entity_id="MAT-M3",
                occurrence_id="OCC-INC",
                event_id="EVT-M3",
            ),
            _rec(
                "M4",
                "Alatina alata",
                material_entity_id="MAT-M4",
                occurrence_id="OCC-INC",
                event_id=None,
            ),
            _rec("M5", "Carukia barnesi", voucher_or_genetic_verified=False),
            _rec("M6", "unidentified", voucher_or_genetic_verified=False),
            _rec(
                "M7",
                "Alatina alata",
                clinical_outcome_linked=False,
                outcome_severe=None,
            ),
        ]
        res_mixed = v02.evaluate_irukandji_feasibility(mixed)
        self.assertEqual(res_mixed["disposition"], "held_unlinked_specimen_event")
        self.assertEqual(
            res_mixed["linkage_audit"]["unresolved_biological_unit_records"],
            ["M1", "M2", "M3", "M4"],
        )
        self.assertEqual(res_mixed["comparator_arms"], [])

        # Conflated occurrence_id == event_id triggers DwC separation failure.
        occ_evt_conflated = [
            _rec(
                "CE1",
                "Alatina alata",
                material_entity_id="MAT-CE1",
                occurrence_id="SHARED-ID",
                event_id="SHARED-ID",
            ),
            _rec("CE2", "Carukia barnesi"),
        ]
        res_ce = v02.evaluate_irukandji_feasibility(occ_evt_conflated)
        self.assertEqual(res_ce["disposition"], "held_unlinked_specimen_event")
        self.assertFalse(res_ce["linkage_audit"]["dwc_separation_preserved"])
        self.assertEqual(res_ce["linkage_audit"]["conflated_dwc_id_records"], ["CE1"])
        self.assertIn("dwc_triad_identifiers_conflated", res_ce["blocking_reasons"])

    def test_valid_68_independent_exposures_with_multi_specimen_subsamples_admitted(self) -> None:
        # 68 truly independent occurrences/events per species, with 2 consistent specimens
        # on the first exposure of each species -> still counted as 68 vs 68 (not 69 vs 69).
        records: list[dict[str, object]] = []
        for idx in range(1, 69):
            records.append(
                _rec(
                    f"VA-{idx:03d}",
                    "Alatina alata",
                    material_entity_id=f"MAT-VA-{idx:03d}",
                    occurrence_id=f"OCC-VA-{idx:03d}",
                    event_id=f"EVT-VA-{idx:03d}",
                    outcome_severe=(idx <= 14),
                )
            )
            records.append(
                _rec(
                    f"VB-{idx:03d}",
                    "Carukia barnesi",
                    material_entity_id=f"MAT-VB-{idx:03d}",
                    occurrence_id=f"OCC-VB-{idx:03d}",
                    event_id=f"EVT-VB-{idx:03d}",
                    outcome_severe=(idx <= 34),
                )
            )
        records.append(
            _rec(
                "VA-001-DUP",
                "Alatina moseri",
                material_entity_id="MAT-VA-001-SUB",
                occurrence_id="OCC-VA-001",
                event_id="EVT-VA-001",
                outcome_severe=True,
            )
        )
        records.append(
            _rec(
                "VB-001-DUP",
                "Carukia barnesi",
                material_entity_id="MAT-VB-001-SUB",
                occurrence_id="OCC-VB-001",
                event_id="EVT-VB-001",
                outcome_severe=True,
            )
        )
        res = v02.evaluate_irukandji_feasibility(records)
        self.assertEqual(res["disposition"], "admitted_comparator_feasible")
        self.assertEqual(res["linkage_audit"]["unique_material_entity_count"], 138)
        self.assertEqual(res["linkage_audit"]["independent_biological_unit_count"], 136)
        self.assertEqual(res["linkage_audit"]["multi_specimen_cluster_count"], 2)
        self.assertEqual(res["power_audit"]["arm_a_n"], 68)
        self.assertEqual(res["power_audit"]["arm_b_n"], 68)


if __name__ == "__main__":
    unittest.main()
