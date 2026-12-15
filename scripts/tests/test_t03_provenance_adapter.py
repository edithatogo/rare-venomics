"""Offline unit tests for T03 provenance adapter, overlap graph, and N2 gate."""

from __future__ import annotations

import hashlib
import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t03_provenance_adapter as adapter  # noqa: E402


def _make_manifest(
    cohort_id: str = "COHORT_A",
    *,
    disease_label: str = "Sotos_NSD1",
    platform: str = "Illumina450K",
    tissue: str = "whole_blood",
    case_ids: list[str] | None = None,
    control_ids: list[str] | None = None,
    pooled_control: bool = False,
    parental_pool: bool = False,
    common_probe_count: int = 380000,
    total_probe_count: int = 450000,
) -> dict[str, object]:
    cases = case_ids if case_ids is not None else [f"{cohort_id}_CASE_{i:02d}" for i in range(6)]
    ctrls = (
        control_ids if control_ids is not None else [f"{cohort_id}_CTRL_{i:02d}" for i in range(6)]
    )
    return {
        "cohort_id": cohort_id,
        "disease_label": disease_label,
        "platform": platform,
        "tissue": tissue,
        "case_ids": cases,
        "control_ids": ctrls,
        "pooled_control": pooled_control,
        "parental_pool": parental_pool,
        "common_probe_count": common_probe_count,
        "total_probe_count": total_probe_count,
    }


def _make_concordance(
    *,
    n_tested_regions: int = 20,
    n_shared_concordant: int = 8,
    n_disease_divergent: int = 4,
    n_unresolved: int = 8,
    reference_region_coverage: float = 0.85,
    distinct_contribution_verified: bool = True,
    e5_e6_uncertainty_ready: bool = True,
    joint_contrast_covariance_verified: bool = True,
) -> dict[str, object]:
    return {
        "n_tested_regions": n_tested_regions,
        "n_shared_concordant": n_shared_concordant,
        "n_disease_divergent": n_disease_divergent,
        "n_unresolved": n_unresolved,
        "reference_region_coverage": reference_region_coverage,
        "distinct_contribution_verified": distinct_contribution_verified,
        "e5_e6_uncertainty_ready": e5_e6_uncertainty_ready,
        "joint_contrast_covariance_verified": joint_contrast_covariance_verified,
    }


class TestManifestValidation(unittest.TestCase):
    def test_valid_manifest_normalizes_and_sorts_ids(self) -> None:
        raw = _make_manifest(
            " COHORT_1 ",
            case_ids=[" C_2 ", "C_1"],
            control_ids=["CTRL_2", " CTRL_1 "],
            common_probe_count=360000,
            total_probe_count=450000,
        )
        result = adapter.validate_cohort_manifest(raw)
        self.assertEqual(result["cohort_id"], "COHORT_1")
        self.assertEqual(result["case_ids"], ["C_1", "C_2"])
        self.assertEqual(result["control_ids"], ["CTRL_1", "CTRL_2"])
        self.assertAlmostEqual(result["common_probe_coverage"], 0.8)

    def test_allows_empty_control_ids_for_uncontrolled_cohort(self) -> None:
        raw = _make_manifest("TBRS_2", case_ids=["T1", "T2"], control_ids=[])
        result = adapter.validate_cohort_manifest(raw)
        self.assertEqual(result["control_ids"], [])

    def test_rejects_non_mapping_and_key_mismatches(self) -> None:
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(cast(Any, ["not-a-mapping"]))
        missing = _make_manifest()
        del missing["tissue"]
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(missing)
        extra = _make_manifest()
        extra["unexpected_field"] = "bad"
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(extra)

    def test_rejects_invalid_strings_booleans_and_counts(self) -> None:
        for field in ("cohort_id", "disease_label", "platform", "tissue"):
            bad = _make_manifest()
            bad[field] = "   "
            with self.assertRaises(ValueError):
                adapter.validate_cohort_manifest(bad)

        for bool_field in ("pooled_control", "parental_pool"):
            bad = _make_manifest()
            bad[bool_field] = 1
            with self.assertRaises(ValueError):
                adapter.validate_cohort_manifest(bad)

        bad_neg = _make_manifest(common_probe_count=-1)
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(bad_neg)

        bad_bool_int = _make_manifest()
        bad_bool_int["common_probe_count"] = True
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(bad_bool_int)

        bad_total = _make_manifest(common_probe_count=0, total_probe_count=0)
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(bad_total)

        bad_exceeds = _make_manifest(common_probe_count=500000, total_probe_count=450000)
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(bad_exceeds)

    def test_rejects_bad_id_sequences_duplicates_and_within_cohort_overlap(self) -> None:
        bad_str_seq = _make_manifest()
        bad_str_seq["case_ids"] = "NOT_A_LIST"
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(bad_str_seq)

        empty_cases = _make_manifest(case_ids=[])
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(empty_cases)

        dup_cases = _make_manifest(case_ids=["S1", "S1"])
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(dup_cases)

        dup_ctrls = _make_manifest(control_ids=["C1", " C1 "])
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(dup_ctrls)

        overlap = _make_manifest(case_ids=["P1", "P2"], control_ids=["P2", "P3"])
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifest(overlap)

    def test_validate_cohort_manifests_collection_rules(self) -> None:
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifests(cast(Any, "not-a-sequence"))
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifests([])
        with self.assertRaises(ValueError):
            adapter.validate_cohort_manifests([_make_manifest("DUP"), _make_manifest("DUP")])

        ordered = adapter.validate_cohort_manifests([_make_manifest("B"), _make_manifest("A")])
        self.assertEqual([item["cohort_id"] for item in ordered], ["A", "B"])


class TestProvenanceDependencyGraph(unittest.TestCase):
    def test_threshold_validation_errors(self) -> None:
        base = [_make_manifest("A")]
        with self.assertRaises(ValueError):
            adapter.build_provenance_dependency_graph(base, min_cases_per_arm=0)
        with self.assertRaises(ValueError):
            adapter.build_provenance_dependency_graph(base, min_controls_per_arm=0)
        with self.assertRaises(ValueError):
            adapter.build_provenance_dependency_graph(base, min_common_probe_coverage=0.0)
        with self.assertRaises(ValueError):
            adapter.build_provenance_dependency_graph(base, min_common_probe_coverage=1.2)
        with self.assertRaises(ValueError):
            adapter.build_provenance_dependency_graph(base, min_common_probe_coverage=math.nan)
        with self.assertRaises(ValueError):
            adapter.build_provenance_dependency_graph(
                base, min_common_probe_coverage=cast(Any, True)
            )
        with self.assertRaises(ValueError):
            adapter.build_provenance_dependency_graph(base, reference_tissue="")
        with self.assertRaises(ValueError):
            adapter.build_provenance_dependency_graph(base, compatible_platforms=[])

    def test_clean_disjoint_cohorts_admitted_as_independent(self) -> None:
        graph = adapter.build_provenance_dependency_graph(
            [_make_manifest("COHORT_B"), _make_manifest("COHORT_A")]
        )
        self.assertFalse(graph["promotes_t03_results"])
        self.assertFalse(graph["admits_real_cohorts"])
        self.assertEqual(graph["independent_cohort_ids"], ["COHORT_A", "COHORT_B"])
        self.assertEqual(graph["blocked_cohort_ids"], [])
        self.assertEqual(graph["dependency_components"], [["COHORT_A"], ["COHORT_B"]])
        self.assertEqual(graph["summary"]["n_shared_control_participants"], 0)
        for assessment in graph["cohort_assessments"]:
            self.assertEqual(assessment["replication_label"], "independent_external_replication")
            self.assertTrue(assessment["admitted_as_independent_replication"])
            self.assertFalse(assessment["requires_joint_model"])

    def test_shared_controls_multi_hop_and_joint_model_requirement(self) -> None:
        ctrl_ab = [f"CTRL_AB_{i}" for i in range(5)]
        ctrl_bc = [f"CTRL_BC_{i}" for i in range(5)]
        manifests = [
            _make_manifest("C1", control_ids=ctrl_ab),
            _make_manifest("C2", control_ids=ctrl_ab + ctrl_bc),
            _make_manifest("C3", control_ids=ctrl_bc),
        ]
        graph = adapter.build_provenance_dependency_graph(manifests)
        self.assertEqual(graph["independent_cohort_ids"], [])
        self.assertEqual(graph["joint_model_required_cohort_ids"], ["C1", "C2", "C3"])
        self.assertEqual(graph["blocked_cohort_ids"], ["C1", "C2", "C3"])
        self.assertEqual(graph["dependency_components"], [["C1", "C2", "C3"]])
        self.assertEqual(graph["summary"]["n_shared_control_participants"], 10)
        for assessment in graph["cohort_assessments"]:
            self.assertEqual(assessment["replication_label"], "shared_control_joint_model_required")
            self.assertFalse(assessment["admitted_as_independent_replication"])
            self.assertTrue(assessment["requires_joint_model"])

    def test_shared_case_and_cross_role_and_compound_defects_blocked_ineligible(self) -> None:
        manifests = [
            _make_manifest(
                "COHORT_X",
                case_ids=["SHARED_CASE_1", "CROSS_P1", "X3", "X4", "X5"],
                control_ids=["XC1", "XC2", "XC3", "XC4", "XC5"],
            ),
            _make_manifest(
                "COHORT_Y",
                case_ids=["SHARED_CASE_1", "Y2", "Y3", "Y4", "Y5"],
                control_ids=["CROSS_P1", "YC2", "YC3", "YC4", "YC5"],
            ),
            _make_manifest(
                "COHORT_Z",
                tissue="dermal_fibroblast",
                platform="RRBS",
                common_probe_count=100000,
                total_probe_count=450000,
                control_ids=["XC1", "ZC2", "ZC3", "ZC4", "ZC5"],
            ),
        ]
        graph = adapter.build_provenance_dependency_graph(manifests)
        by_id = {item["cohort_id"]: item for item in graph["cohort_assessments"]}

        self.assertIn("shared_case_overlap", by_id["COHORT_X"]["blocking_reasons"])
        self.assertIn("cross_role_participant_overlap", by_id["COHORT_X"]["blocking_reasons"])
        self.assertIn("shared_control_overlap", by_id["COHORT_X"]["blocking_reasons"])
        self.assertEqual(by_id["COHORT_X"]["replication_label"], "blocked_ineligible")
        self.assertTrue(by_id["COHORT_X"]["requires_joint_model"])

        self.assertIn("shared_case_overlap", by_id["COHORT_Y"]["blocking_reasons"])
        self.assertIn("cross_role_participant_overlap", by_id["COHORT_Y"]["blocking_reasons"])
        self.assertEqual(by_id["COHORT_Y"]["replication_label"], "blocked_ineligible")

        z_reasons = set(by_id["COHORT_Z"]["blocking_reasons"])
        self.assertTrue(
            {
                "shared_control_overlap",
                "incompatible_tissue",
                "incompatible_platform",
                "low_common_probe_coverage",
            }.issubset(z_reasons)
        )
        self.assertEqual(by_id["COHORT_Z"]["replication_label"], "blocked_ineligible")

        overlap_kinds = {item["overlap_kind"] for item in graph["participant_overlaps"]}
        self.assertEqual(overlap_kinds, {"shared_control", "shared_case", "cross_role_participant"})

    def test_small_arms_and_pooled_parental_held_corroborative(self) -> None:
        manifests = [
            _make_manifest("TBRS_SMALL", case_ids=["T1", "T2"], control_ids=[]),
            _make_manifest(
                "EPIC_POOL",
                platform="IlluminaEPIC",
                case_ids=["E1", "E2", "E3"],
                control_ids=["EC1", "EC2", "EC3"],
                pooled_control=True,
                parental_pool=True,
            ),
        ]
        graph = adapter.build_provenance_dependency_graph(manifests)
        by_id = {item["cohort_id"]: item for item in graph["cohort_assessments"]}
        self.assertEqual(
            by_id["TBRS_SMALL"]["blocking_reasons"],
            ["insufficient_case_arm", "missing_native_controls"],
        )
        self.assertEqual(
            by_id["TBRS_SMALL"]["replication_label"], "corroborative_or_descriptive_only"
        )
        self.assertEqual(
            by_id["EPIC_POOL"]["blocking_reasons"],
            [
                "pooled_control_assay",
                "pooled_parental_dna",
                "insufficient_case_arm",
                "insufficient_control_arm",
            ],
        )
        self.assertEqual(
            by_id["EPIC_POOL"]["replication_label"], "corroborative_or_descriptive_only"
        )
        self.assertEqual(graph["independent_cohort_ids"], [])


class TestN2DecisionRubric(unittest.TestCase):
    def test_concordance_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            adapter.validate_concordance_evidence(cast(Any, []))
        missing = _make_concordance()
        del missing["n_unresolved"]
        with self.assertRaises(ValueError):
            adapter.validate_concordance_evidence(missing)
        extra = _make_concordance()
        extra["extra_key"] = 1
        with self.assertRaises(ValueError):
            adapter.validate_concordance_evidence(extra)
        bad_sum = _make_concordance(
            n_tested_regions=20,
            n_shared_concordant=10,
            n_disease_divergent=5,
            n_unresolved=10,
        )
        with self.assertRaises(ValueError):
            adapter.validate_concordance_evidence(bad_sum)
        bad_cov = _make_concordance(reference_region_coverage=1.5)
        with self.assertRaises(ValueError):
            adapter.validate_concordance_evidence(bad_cov)
        bad_flag = _make_concordance()
        bad_flag["distinct_contribution_verified"] = "yes"
        with self.assertRaises(ValueError):
            adapter.validate_concordance_evidence(bad_flag)

    def test_rejects_bad_graph_or_tampered_invariant(self) -> None:
        with self.assertRaises(ValueError):
            adapter.evaluate_n2_decision(cast(Any, "not-a-graph"), _make_concordance())

        graph = adapter.build_provenance_dependency_graph(
            [_make_manifest("TBRS", case_ids=["T1", "T2"], control_ids=[])]
        )
        graph["cohort_assessments"][0]["replication_label"] = "independent_external_replication"
        with self.assertRaises(ValueError):
            adapter.evaluate_n2_decision(graph, _make_concordance())

    def test_all_n2_dispositions_and_blocking_branches(self) -> None:
        clean_two = adapter.build_provenance_dependency_graph(
            [_make_manifest("IND_1"), _make_manifest("IND_2")]
        )
        shared_two = adapter.build_provenance_dependency_graph(
            [
                _make_manifest("SC_1", control_ids=["S0", "S1", "S2", "S3", "S4"]),
                _make_manifest("SC_2", control_ids=["S0", "S1", "S2", "S3", "S4"]),
            ]
        )
        corrob_only = adapter.build_provenance_dependency_graph(
            [_make_manifest("SMALL", case_ids=["A", "B"], control_ids=[])]
        )

        # 1. p2_combined_e5_e6
        res_p2 = adapter.evaluate_n2_decision(
            clean_two,
            _make_concordance(
                n_tested_regions=20,
                n_shared_concordant=7,
                n_disease_divergent=5,
                n_unresolved=8,
                distinct_contribution_verified=True,
                e5_e6_uncertainty_ready=True,
            ),
        )
        self.assertEqual(res_p2["disposition"], "p2_combined_e5_e6")
        self.assertTrue(res_p2["e5_e6_handoff_eligible"])
        self.assertFalse(res_p2["promotes_t03_results"])
        self.assertFalse(res_p2["admits_real_cohorts"])

        # 2. p1_extension
        res_p1 = adapter.evaluate_n2_decision(
            clean_two,
            _make_concordance(
                n_tested_regions=20,
                n_shared_concordant=8,
                n_disease_divergent=1,
                n_unresolved=11,
                distinct_contribution_verified=False,
                e5_e6_uncertainty_ready=False,
            ),
        )
        self.assertEqual(res_p1["disposition"], "p1_extension")
        self.assertFalse(res_p1["e5_e6_handoff_eligible"])

        # 3. supporting_context_only (shared control with verified joint covariance)
        res_sc_support = adapter.evaluate_n2_decision(
            shared_two,
            _make_concordance(joint_contrast_covariance_verified=True),
        )
        self.assertEqual(res_sc_support["disposition"], "supporting_context_only")
        self.assertEqual(
            res_sc_support["decision_reason"],
            "shared_control_joint_contrast_lacks_independent_replication",
        )

        # 4. supporting_context_only (clean independent but low concordant signal)
        res_weak_support = adapter.evaluate_n2_decision(
            clean_two,
            _make_concordance(
                n_tested_regions=20,
                n_shared_concordant=1,
                n_disease_divergent=4,
                n_unresolved=15,
                distinct_contribution_verified=False,
                e5_e6_uncertainty_ready=False,
            ),
        )
        self.assertEqual(res_weak_support["disposition"], "supporting_context_only")
        self.assertEqual(
            res_weak_support["decision_reason"],
            "insufficient_concordant_signal_for_p1_or_p2",
        )

        # 5. hold_or_stop (coverage / zero tested regions)
        res_zero = adapter.evaluate_n2_decision(
            clean_two,
            _make_concordance(
                n_tested_regions=0,
                n_shared_concordant=0,
                n_disease_divergent=0,
                n_unresolved=0,
                reference_region_coverage=0.0,
            ),
        )
        self.assertEqual(res_zero["disposition"], "hold_or_stop")
        self.assertEqual(res_zero["concordant_fraction"], 0.0)
        self.assertEqual(
            res_zero["decision_reason"], "insufficient_region_coverage_or_tested_family"
        )

        # 6. hold_or_stop (unmodeled shared-control covariance)
        res_unmodeled = adapter.evaluate_n2_decision(
            shared_two,
            _make_concordance(joint_contrast_covariance_verified=False),
        )
        self.assertEqual(res_unmodeled["disposition"], "hold_or_stop")
        self.assertEqual(res_unmodeled["decision_reason"], "unmodeled_shared_control_covariance")

        # 7. hold_or_stop (no eligible independent or joint-model cohorts)
        res_no_cohorts = adapter.evaluate_n2_decision(corrob_only, _make_concordance())
        self.assertEqual(res_no_cohorts["disposition"], "hold_or_stop")
        self.assertEqual(
            res_no_cohorts["decision_reason"], "no_eligible_independent_or_joint_cohorts"
        )

        # 8. hold_or_stop (all regions unresolved / non-significant)
        res_unresolved = adapter.evaluate_n2_decision(
            clean_two,
            _make_concordance(
                n_tested_regions=20,
                n_shared_concordant=0,
                n_disease_divergent=0,
                n_unresolved=20,
            ),
        )
        self.assertEqual(res_unresolved["disposition"], "hold_or_stop")
        self.assertEqual(res_unresolved["decision_reason"], "no_resolved_cross_disease_effects")

    def test_mixed_independent_and_shared_control_requires_covariance_verification(self) -> None:
        shared_ctrls = ["SC_CTRL_0", "SC_CTRL_1", "SC_CTRL_2", "SC_CTRL_3", "SC_CTRL_4"]
        mixed_graph = adapter.build_provenance_dependency_graph(
            [
                _make_manifest("IND_1"),
                _make_manifest("IND_2"),
                _make_manifest("SC_1", control_ids=shared_ctrls),
                _make_manifest("SC_2", control_ids=shared_ctrls),
            ]
        )
        self.assertEqual(mixed_graph["independent_cohort_ids"], ["IND_1", "IND_2"])
        self.assertEqual(mixed_graph["joint_model_required_cohort_ids"], ["SC_1", "SC_2"])
        self.assertEqual(mixed_graph["blocked_cohort_ids"], ["SC_1", "SC_2"])

        # Default P2-level concordance without verified joint covariance must hold fail-closed.
        res_p2_unverified = adapter.evaluate_n2_decision(
            mixed_graph,
            _make_concordance(joint_contrast_covariance_verified=False),
        )
        self.assertEqual(res_p2_unverified["disposition"], "hold_or_stop")
        self.assertEqual(
            res_p2_unverified["decision_reason"], "unmodeled_shared_control_covariance"
        )
        self.assertFalse(res_p2_unverified["e5_e6_handoff_eligible"])
        self.assertTrue(res_p2_unverified["independent_provenance_gate_passed"])
        self.assertFalse(res_p2_unverified["joint_covariance_gate_passed"])
        self.assertIn(
            "shared_control_joint_contrast_covariance_unverified",
            res_p2_unverified["blocking_notes"],
        )

        # P1-level concordance without verified joint covariance must also hold fail-closed.
        res_p1_unverified = adapter.evaluate_n2_decision(
            mixed_graph,
            _make_concordance(
                n_tested_regions=20,
                n_shared_concordant=8,
                n_disease_divergent=1,
                n_unresolved=11,
                distinct_contribution_verified=False,
                e5_e6_uncertainty_ready=False,
                joint_contrast_covariance_verified=False,
            ),
        )
        self.assertEqual(res_p1_unverified["disposition"], "hold_or_stop")
        self.assertEqual(
            res_p1_unverified["decision_reason"], "unmodeled_shared_control_covariance"
        )
        self.assertFalse(res_p1_unverified["e5_e6_handoff_eligible"])
        self.assertFalse(res_p1_unverified["joint_covariance_gate_passed"])

        # Once joint contrast covariance is verified, mixed graph with >=2 independent cohorts
        # qualifies cleanly with all gates consistent.
        res_verified = adapter.evaluate_n2_decision(
            mixed_graph,
            _make_concordance(joint_contrast_covariance_verified=True),
        )
        self.assertEqual(res_verified["disposition"], "p2_combined_e5_e6")
        self.assertTrue(res_verified["e5_e6_handoff_eligible"])
        self.assertTrue(res_verified["joint_covariance_gate_passed"])
        self.assertEqual(res_verified["blocking_notes"], [])

    def test_mixed_independent_and_blocked_cohorts_require_covariance_verification(self) -> None:
        shared_ctrls = ["BLK_CTRL_0", "BLK_CTRL_1", "BLK_CTRL_2", "BLK_CTRL_3", "BLK_CTRL_4"]
        # Blocked-ineligible cohorts carrying shared_control_overlap + incompatible_tissue
        # (n_joint == 0, requires_joint_model == True).
        mixed_compound_blocked = adapter.build_provenance_dependency_graph(
            [
                _make_manifest("IND_1"),
                _make_manifest("IND_2"),
                _make_manifest("BLK_SC_1", tissue="dermal_fibroblast", control_ids=shared_ctrls),
                _make_manifest("BLK_SC_2", tissue="dermal_fibroblast", control_ids=shared_ctrls),
            ]
        )
        self.assertEqual(mixed_compound_blocked["joint_model_required_cohort_ids"], [])
        self.assertEqual(mixed_compound_blocked["blocked_cohort_ids"], ["BLK_SC_1", "BLK_SC_2"])
        res_compound = adapter.evaluate_n2_decision(
            mixed_compound_blocked,
            _make_concordance(joint_contrast_covariance_verified=False),
        )
        self.assertEqual(res_compound["disposition"], "hold_or_stop")
        self.assertEqual(res_compound["decision_reason"], "unmodeled_shared_control_covariance")
        self.assertFalse(res_compound["e5_e6_handoff_eligible"])
        self.assertFalse(res_compound["joint_covariance_gate_passed"])

        # Mixed graph with independent cohorts plus a non-shared-control blocked cohort.
        mixed_corrob = adapter.build_provenance_dependency_graph(
            [
                _make_manifest("IND_1"),
                _make_manifest("IND_2"),
                _make_manifest("SMALL_TBRS", case_ids=["T1", "T2"], control_ids=[]),
            ]
        )
        res_corrob_unverified = adapter.evaluate_n2_decision(
            mixed_corrob,
            _make_concordance(joint_contrast_covariance_verified=False),
        )
        self.assertEqual(res_corrob_unverified["disposition"], "hold_or_stop")
        self.assertEqual(
            res_corrob_unverified["decision_reason"], "unmodeled_shared_control_covariance"
        )
        self.assertFalse(res_corrob_unverified["e5_e6_handoff_eligible"])
        self.assertFalse(res_corrob_unverified["joint_covariance_gate_passed"])

        res_corrob_verified = adapter.evaluate_n2_decision(
            mixed_corrob,
            _make_concordance(joint_contrast_covariance_verified=True),
        )
        self.assertEqual(res_corrob_verified["disposition"], "p2_combined_e5_e6")
        self.assertTrue(res_corrob_verified["e5_e6_handoff_eligible"])
        self.assertTrue(res_corrob_verified["joint_covariance_gate_passed"])


class TestQualificationSuiteAndCli(unittest.TestCase):
    def test_suite_deterministic_and_passes_all_scenarios(self) -> None:
        suite_a = adapter.run_qualification_suite(seed=20261215)
        suite_b = adapter.run_qualification_suite(seed=20261215)
        self.assertEqual(suite_a, suite_b)
        self.assertTrue(suite_a["all_checks_passed"])
        self.assertFalse(suite_a["promotes_t03_results"])
        self.assertFalse(suite_a["admits_real_cohorts"])
        self.assertEqual(
            list(suite_a["scenarios"].keys()),
            [
                "clean_independent_concordant",
                "shared_control_overlap",
                "small_arm_and_assay_defects",
                "divergent_distinct_transfer",
            ],
        )

        suite_other_seed = adapter.run_qualification_suite(seed=20261216)
        self.assertTrue(suite_other_seed["all_checks_passed"])
        self.assertNotEqual(
            suite_a["scenarios"]["clean_independent_concordant"]["provenance_graph"][
                "participant_nodes"
            ],
            suite_other_seed["scenarios"]["clean_independent_concordant"]["provenance_graph"][
                "participant_nodes"
            ],
        )

        with self.assertRaises(ValueError):
            adapter.run_qualification_suite(seed=-1)

    def test_method_spec_and_readme_md013(self) -> None:
        spec = adapter.build_method_spec()
        self.assertEqual(spec["work_package"], "WP-T03-PROVENANCE-ADAPTER-01")
        self.assertEqual(spec["milestones"], ["T03.results"])
        self.assertFalse(spec["promotes_t03_results"])
        self.assertFalse(spec["admits_real_cohorts"])

        readme = adapter.render_readme(adapter.run_qualification_suite(seed=20261215))
        for line_no, line in enumerate(readme.splitlines(), 1):
            self.assertLessEqual(
                len(line), 80, f"README line {line_no} exceeds 80 chars ({len(line)}): {line}"
            )

    def test_cli_artifact_generation_and_overwrite_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "qual-out"
            stdout_buf = io.StringIO()
            with redirect_stdout(stdout_buf):
                rc = adapter.main(["--out-dir", str(out_dir), "--seed", "20261215"])
            self.assertEqual(rc, 0)
            receipt = json.loads(stdout_buf.getvalue())
            self.assertTrue(receipt["all_checks_passed"])
            self.assertFalse(receipt["promotes_t03_results"])
            self.assertFalse(receipt["admits_real_cohorts"])

            for filename, expected_sha in receipt["artifact_sha256"].items():
                artifact_path = out_dir / filename
                self.assertTrue(artifact_path.is_file())
                actual_sha = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
                self.assertEqual(actual_sha, expected_sha)

            with self.assertRaises(FileExistsError):
                adapter.write_qualification_artifacts(out_dir, seed=20261215)

            symlink_target = Path(tmp) / "qual-symlink"
            symlink_target.symlink_to(out_dir)
            with self.assertRaises(FileExistsError):
                adapter.write_qualification_artifacts(symlink_target, seed=20261215)

            failing_suite = adapter.run_qualification_suite(seed=20261215)
            failing_suite["all_checks_passed"] = False
            fresh_dir = Path(tmp) / "qual-fail"
            with patch.object(adapter, "run_qualification_suite", return_value=failing_suite):
                with self.assertRaises(RuntimeError):
                    adapter.write_qualification_artifacts(fresh_dir, seed=20261215)
            self.assertFalse(fresh_dir.exists())


if __name__ == "__main__":
    unittest.main()
