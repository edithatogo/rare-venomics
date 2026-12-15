#!/usr/bin/env python3
"""Unit tests for the offline T05.04/T05.05 E6 escalation-gate harness."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = str(Path(__file__).resolve().parents[1])
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import t05_e6_escalation_gate as mod  # noqa: E402


def _make_record(
    record_id: str,
    fold_id: str,
    units: list[str],
    y_true: float,
    pred_e4_e5: float,
    pred_e6: float,
    se_e4_e5: float = 1.0,
    se_e6: float = 1.0,
) -> dict[str, object]:
    return {
        "record_id": record_id,
        "fold_id": fold_id,
        "family_or_participant_ids": units,
        "y_true": y_true,
        "pred_e4_e5": pred_e4_e5,
        "pred_e6": pred_e6,
        "se_e4_e5": se_e4_e5,
        "se_e6": se_e6,
    }


def _approved_governance() -> dict[str, object]:
    return {
        "independent_testable_prediction_specified": True,
        "feasible_perturbation_assay_plan": True,
        "separate_governance_signoff": True,
        "causal_claim_restricted_pending_perturbation": True,
        "perturbation_plan_id": "SYNTH-PLAN-99",
    }


def _make_controlled_fold_records(
    fold_specs: list[tuple[float, float, float, float]],
    *,
    prefix: str = "c",
) -> list[dict[str, object]]:
    """Create 2 observations per fold with exact controlled residuals and SEs.

    Each tuple is (err_base, err_e6, se_base, se_e6).
    """
    rows: list[dict[str, object]] = []
    for f_idx, (err_b, err_e, se_b, se_e) in enumerate(fold_specs):
        fold_id = f"fold_{f_idx:02d}"
        for obs_idx, sign in enumerate((1.0, -1.0)):
            y_val = 2.0 * sign + 0.5 * f_idx
            rows.append(
                _make_record(
                    f"{prefix}_r{f_idx}_{obs_idx}",
                    fold_id,
                    [f"{prefix}_fam_{f_idx}_{obs_idx}"],
                    y_true=y_val,
                    pred_e4_e5=y_val - err_b,
                    pred_e6=y_val - err_e,
                    se_e4_e5=se_b,
                    se_e6=se_e,
                )
            )
    return rows


class TestValidationAndMetrics(unittest.TestCase):
    def test_validate_paired_oof_records_happy_path_and_determinism(self) -> None:
        r1 = _make_record("r2", "fold_1", ["p2", "f2"], 1.0, 0.5, 0.8, 1.0, 0.9)
        r2 = _make_record("r1", "fold_0", ["p1", "f1"], -1.0, -0.4, -0.9, 1.1, 0.8)
        d_a = mod.validate_paired_oof_records([r1, r2])
        d_b = mod.validate_paired_oof_records([r2, r1])
        self.assertEqual(d_a["dataset_sha256"], d_b["dataset_sha256"])
        self.assertEqual(d_a["fold_ids"], ["fold_0", "fold_1"])
        self.assertEqual(d_a["n_observations"], 2)
        self.assertEqual(d_a["n_unique_family_or_participant_ids"], 4)
        self.assertTrue(d_a["folds_disjoint_verified"])
        self.assertEqual(d_a["records"][0]["family_or_participant_ids"], ["f1", "p1"])

    def test_validate_rejects_fold_leakage(self) -> None:
        r1 = _make_record("r1", "fold_0", ["fam_shared", "p1"], 1.0, 0.8, 0.9)
        r2 = _make_record("r2", "fold_1", ["fam_shared", "p2"], 2.0, 1.8, 1.9)
        with self.assertRaises(mod.FoldLeakageError):
            mod.validate_paired_oof_records([r1, r2])

    def test_validate_rejects_bad_structure_and_values(self) -> None:
        base = [
            _make_record("r1", "fold_0", ["p1"], 1.0, 0.8, 0.9),
            _make_record("r2", "fold_1", ["p2"], 2.0, 1.8, 1.9),
        ]
        # Empty / string sequence / non-mapping row
        with self.assertRaises(ValueError):
            mod.validate_paired_oof_records([])
        with self.assertRaises(ValueError):
            mod.validate_paired_oof_records("bad")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            mod.validate_paired_oof_records(["not_a_dict"])  # type: ignore[list-item]

        # Duplicate record_id and blank record_id
        with self.assertRaises(ValueError):
            mod.validate_paired_oof_records([base[0], {**base[1], "record_id": "r1"}])
        with self.assertRaises(ValueError):
            mod.validate_paired_oof_records([{**base[0], "record_id": "  "}, base[1]])

        # Bad family_or_participant_ids
        for bad_units in ("p1", [], [""], ["p1", "p1"], 123):
            with self.assertRaises(ValueError):
                mod.validate_paired_oof_records(
                    [{**base[0], "family_or_participant_ids": bad_units}, base[1]]
                )

        # Non-finite, bool-as-number, and non-positive SE
        for field, bad_val in [
            ("y_true", True),
            ("y_true", float("nan")),
            ("pred_e4_e5", float("inf")),
            ("pred_e6", -float("inf")),
            ("se_e4_e5", 0.0),
            ("se_e4_e5", -0.5),
            ("se_e6", 0.0),
            ("se_e6", False),
        ]:
            with self.assertRaises(ValueError):
                mod.validate_paired_oof_records([{**base[0], field: bad_val}, base[1]])

        # Fewer than 2 distinct folds
        with self.assertRaises(ValueError):
            mod.validate_paired_oof_records([base[0], {**base[1], "fold_id": "fold_0"}])

    def test_metrics_exact_and_edge_cases(self) -> None:
        y = [1.0, 3.0]
        pred = [1.0, 5.0]
        se = [1.0, 2.0]
        self.assertAlmostEqual(mod.compute_rmse(y, pred), math.sqrt(2.0), places=12)
        # mean=2, tss=2, rss=4 -> r2 = 1 - 2 = -1
        r2 = mod.compute_r_squared(y, pred)
        self.assertIsNotNone(r2)
        assert r2 is not None
        self.assertAlmostEqual(r2, -1.0, places=12)
        # Constant y -> None
        self.assertIsNone(mod.compute_r_squared([5.0, 5.0], [5.0, 5.1]))
        # Gaussian log score
        expected_ls = 0.5 * (
            -0.5 * (math.log(2.0 * math.pi) + 0.0 + 0.0)
            + -0.5 * (math.log(2.0 * math.pi) + 2.0 * math.log(2.0) + 1.0)
        )
        self.assertAlmostEqual(mod.compute_gaussian_log_score(y, pred, se), expected_ls, places=12)

        # Invalid metric inputs
        with self.assertRaises(ValueError):
            mod.compute_rmse([], [])
        with self.assertRaises(ValueError):
            mod.compute_rmse([1.0], [1.0, 2.0])
        with self.assertRaises(ValueError):
            mod.compute_r_squared([], [])
        with self.assertRaises(ValueError):
            mod.compute_gaussian_log_score([1.0], [1.0], [1.0, 2.0])
        with self.assertRaises(ValueError):
            mod.compute_gaussian_log_score([1.0], [1.0], [0.0])
        with self.assertRaises(ValueError):
            mod.compute_gaussian_log_score([1.0], [1.0], [float("nan")])


class TestSignFlipAndBH(unittest.TestCase):
    def test_exact_sign_flip_known_values(self) -> None:
        res_hi = mod.paired_sign_flip_pvalue([0.2, 0.3, 0.4, 0.5], higher_is_better=True)
        self.assertEqual(res_hi["method"], "exact_sign_flip")
        self.assertEqual(res_hi["n_permutations"], 16)
        self.assertAlmostEqual(res_hi["p_value_two_sided"], 2.0 / 16.0, places=12)
        self.assertAlmostEqual(res_hi["p_value_one_sided_improvement"], 1.0 / 16.0, places=12)

        res_lo = mod.paired_sign_flip_pvalue([-0.2, -0.3, -0.4, -0.5], higher_is_better=False)
        self.assertAlmostEqual(res_lo["p_value_two_sided"], 2.0 / 16.0, places=12)
        self.assertAlmostEqual(res_lo["p_value_one_sided_improvement"], 1.0 / 16.0, places=12)

        zeros = mod.paired_sign_flip_pvalue([0.0, 0.0, 0.0], higher_is_better=True)
        self.assertEqual(zeros["p_value_two_sided"], 1.0)
        self.assertEqual(zeros["p_value_one_sided_improvement"], 1.0)

    def test_monte_carlo_sign_flip_deterministic_and_zero_branch(self) -> None:
        deltas = [0.25 + 0.01 * i for i in range(14)]
        mc1 = mod.paired_sign_flip_pvalue(
            deltas,
            higher_is_better=True,
            exact_max_folds=12,
            n_mc_permutations=500,
            seed=42,
        )
        mc2 = mod.paired_sign_flip_pvalue(
            deltas,
            higher_is_better=True,
            exact_max_folds=12,
            n_mc_permutations=500,
            seed=42,
        )
        self.assertEqual(mc1, mc2)
        self.assertEqual(mc1["method"], "monte_carlo_sign_flip")
        self.assertEqual(mc1["n_permutations"], 500)
        self.assertGreaterEqual(mc1["p_value_two_sided"], 1.0 / 501.0)
        self.assertLess(mc1["p_value_two_sided"], 0.05)

        mc_zero = mod.paired_sign_flip_pvalue(
            [0.0] * 14,
            higher_is_better=True,
            exact_max_folds=12,
            n_mc_permutations=200,
            seed=7,
        )
        self.assertEqual(mc_zero["method"], "monte_carlo_sign_flip")
        self.assertEqual(mc_zero["p_value_two_sided"], 1.0)

        mc_bal = mod.paired_sign_flip_pvalue(
            [0.2, -0.2] * 7,
            higher_is_better=True,
            exact_max_folds=12,
            n_mc_permutations=200,
            seed=11,
        )
        self.assertGreater(mc_bal["p_value_two_sided"], 0.5)
        self.assertGreater(mc_bal["p_value_one_sided_improvement"], 0.25)

    def test_sign_flip_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            mod.paired_sign_flip_pvalue([0.1], higher_is_better=True)
        with self.assertRaises(ValueError):
            mod.paired_sign_flip_pvalue([0.1, 0.2], higher_is_better=True, exact_max_folds=1)
        with self.assertRaises(ValueError):
            mod.paired_sign_flip_pvalue([0.1, 0.2], higher_is_better=True, n_mc_permutations=0)
        with self.assertRaises(ValueError):
            mod.paired_sign_flip_pvalue([0.1, float("nan")], higher_is_better=True)

    def test_benjamini_hochberg_exact_and_validation(self) -> None:
        qs = mod.benjamini_hochberg_adjust([0.04, 0.01, 0.03, 1.0])
        # Sorted: 0.01 (r=1)->0.04, 0.03 (r=2)->0.06, 0.04 (r=3)->0.053333, 1.0 (r=4)->1.0
        # Backward min: r=3 -> 0.053333, r=2 -> 0.053333, r=1 -> 0.04
        self.assertAlmostEqual(qs[1], 0.04, places=12)
        self.assertAlmostEqual(qs[2], 0.04 * 4.0 / 3.0, places=12)
        self.assertAlmostEqual(qs[0], 0.04 * 4.0 / 3.0, places=12)
        self.assertAlmostEqual(qs[3], 1.0, places=12)

        with self.assertRaises(ValueError):
            mod.benjamini_hochberg_adjust([])
        with self.assertRaises(ValueError):
            mod.benjamini_hochberg_adjust([-0.01])
        with self.assertRaises(ValueError):
            mod.benjamini_hochberg_adjust([1.01])

    def test_held_contrasts_preserved_in_bh_family_flips_decision(self) -> None:
        # 7 folds: 6 positive improvements + 1 tiny negative -> exact two-sided p = 14/128?
        # Even cleaner: 6 folds, all 6 improve -> exact two-sided p = 2/64 = 0.03125.
        # With family size 1 -> q = 0.03125 <= 0.05 (qualified!).
        # Adding 1 held contrast -> family size 2 -> q = 0.0625 > 0.05 (blocked!).
        specs = [(1.0, 0.70, 1.0, 0.70) for _ in range(6)]
        rows = _make_controlled_fold_records(specs, prefix="bh")
        single = [
            {
                "contrast_id": "c1",
                "endpoint_name": "Primary",
                "hold_status": "evaluable",
                "records": rows,
            }
        ]
        res_single = mod.evaluate_escalation_gate(single, _approved_governance())
        self.assertAlmostEqual(res_single["contrasts"][0]["p_value_gate"], 2.0 / 64.0, places=12)
        self.assertAlmostEqual(res_single["contrasts"][0]["q_bh_gate"], 2.0 / 64.0, places=12)
        self.assertEqual(res_single["escalation_gate_status"], "admitted_escalation_qualified")

        with_held = [
            *single,
            {
                "contrast_id": "c2_held",
                "endpoint_name": "Held unpaired",
                "hold_status": "held_unpaired_cohort",
                "hold_reason": "Unpaired cohort preserved in BH family",
                "records": rows,  # supplied records still validated fail-closed
            },
        ]
        res_held = mod.evaluate_escalation_gate(with_held, _approved_governance())
        self.assertEqual(res_held["bh_summary"]["family_size"], 2)
        self.assertEqual(res_held["bh_summary"]["held_preserved_count"], 1)
        self.assertAlmostEqual(res_held["contrasts"][0]["q_bh_gate"], 4.0 / 64.0, places=12)
        self.assertIsNotNone(res_held["contrasts"][1]["dataset_sha256"])
        self.assertEqual(res_held["escalation_gate_status"], "held_insufficient_incremental_gain")
        self.assertEqual(res_held["t05_05_disposition"], "supporting_evidence_only")


class TestEscalationGateAndGovernance(unittest.TestCase):
    def test_each_missing_governance_flag_blocks_escalation(self) -> None:
        specs = [(1.0, 0.65, 1.0, 0.65) for _ in range(8)]
        contrasts = [
            {
                "contrast_id": "c_strong",
                "endpoint_name": "Strong gain",
                "hold_status": "evaluable",
                "records": _make_controlled_fold_records(specs, prefix="gov"),
            }
        ]
        for flag_key, bad_val in [
            ("independent_testable_prediction_specified", False),
            ("feasible_perturbation_assay_plan", False),
            ("separate_governance_signoff", False),
            ("causal_claim_restricted_pending_perturbation", False),
            ("perturbation_plan_id", None),
        ]:
            gov = {**_approved_governance(), flag_key: bad_val}
            res = mod.evaluate_escalation_gate(contrasts, gov)
            self.assertEqual(res["escalation_gate_status"], "held_no_causal_perturbation_plan")
            self.assertFalse(res["escalation_permitted"])
            self.assertEqual(res["t05_05_disposition"], "combine_with_e4_e5_p2")
            self.assertTrue(any(flag_key in msg for msg in res["blocking_reasons"]))

    def test_governance_and_threshold_fail_closed_validation(self) -> None:
        with self.assertRaises(ValueError):
            mod.validate_perturbation_governance("bad")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            mod.validate_perturbation_governance(
                {**_approved_governance(), "separate_governance_signoff": "yes"}
            )
        with self.assertRaises(ValueError):
            mod.validate_perturbation_governance(
                {**_approved_governance(), "perturbation_plan_id": "   "}
            )

        specs = [(1.0, 0.7, 1.0, 0.7) for _ in range(8)]
        contrasts = [
            {
                "contrast_id": "c1",
                "endpoint_name": "E1",
                "hold_status": "evaluable",
                "records": _make_controlled_fold_records(specs),
            }
        ]
        # Custom valid thresholds
        custom = {**mod.default_thresholds(), "min_relative_rmse_gain": 0.10}
        res = mod.evaluate_escalation_gate(contrasts, _approved_governance(), thresholds=custom)
        self.assertEqual(res["thresholds"]["min_relative_rmse_gain"], 0.10)

        # Invalid thresholds
        with self.assertRaises(ValueError):
            mod.evaluate_escalation_gate(
                contrasts,
                _approved_governance(),
                thresholds={**mod.default_thresholds(), "bh_alpha": 1.5},
            )
        with self.assertRaises(ValueError):
            mod.evaluate_escalation_gate(
                contrasts,
                _approved_governance(),
                thresholds={**mod.default_thresholds(), "min_log_score_gain": -0.1},
            )

    def test_contrast_list_fail_closed_errors(self) -> None:
        gov = _approved_governance()
        valid_rows = _make_controlled_fold_records([(1.0, 0.8, 1.0, 0.8)] * 4)
        base_c = {
            "contrast_id": "c1",
            "endpoint_name": "E1",
            "hold_status": "evaluable",
            "records": valid_rows,
        }
        with self.assertRaises(ValueError):
            mod.evaluate_escalation_gate([], gov)
        with self.assertRaises(ValueError):
            mod.evaluate_escalation_gate("bad", gov)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            mod.evaluate_escalation_gate(["bad"], gov)  # type: ignore[list-item]
        with self.assertRaises(ValueError):
            mod.evaluate_escalation_gate([base_c, base_c], gov)
        with self.assertRaises(ValueError):
            mod.evaluate_escalation_gate([{**base_c, "hold_status": "unknown_status"}], gov)
        with self.assertRaises(ValueError):
            mod.evaluate_escalation_gate([{**base_c, "records": "not_seq"}], gov)
        with self.assertRaises(ValueError):
            mod.evaluate_escalation_gate(
                [{**base_c, "hold_status": "held_governance_boundary", "records": []}],
                gov,
            )

    def test_all_held_family_and_miscalibrated_negative_transfer(self) -> None:
        all_held = [
            {
                "contrast_id": "h1",
                "endpoint_name": "Held 1",
                "hold_status": "held_insufficient_support",
                "hold_reason": "Only 3 Sotos cases",
                "records": [],
            }
        ]
        res_held = mod.evaluate_escalation_gate(all_held, _approved_governance())
        self.assertEqual(res_held["bh_summary"]["evaluable_count"], 0)
        self.assertEqual(res_held["escalation_gate_status"], "held_insufficient_incremental_gain")
        self.assertEqual(res_held["t05_05_disposition"], "stop_e6")

        # Overconfident miscalibrated SE degrades log-score despite identical RMSE -> negative transfer
        bad_se = _make_controlled_fold_records([(1.0, 1.0, 1.0, 0.25)] * 8, prefix="se")
        res_se = mod.evaluate_escalation_gate(
            [
                {
                    "contrast_id": "c_miscal",
                    "endpoint_name": "Miscalibrated SE",
                    "hold_status": "evaluable",
                    "records": bad_se,
                }
            ],
            _approved_governance(),
        )
        self.assertEqual(res_se["escalation_gate_status"], "held_negative_transfer")
        self.assertEqual(res_se["t05_05_disposition"], "stop_e6")

    def test_constant_outcome_and_zero_baseline_rmse_edge_case(self) -> None:
        rows = [
            _make_record("r1", "fold_0", ["u1"], 1.0, 1.0, 1.0, 0.5, 0.5),
            _make_record("r2", "fold_1", ["u2"], 1.0, 1.0, 1.0, 0.5, 0.5),
        ]
        res = mod.evaluate_escalation_gate(
            [
                {
                    "contrast_id": "c_zero",
                    "endpoint_name": "Zero variance",
                    "hold_status": "evaluable",
                    "records": rows,
                }
            ],
            _approved_governance(),
        )
        c0 = res["contrasts"][0]
        self.assertIsNone(c0["relative_rmse_improvement"])
        self.assertIsNone(c0["delta_r_squared"])
        self.assertEqual(res["escalation_gate_status"], "held_insufficient_incremental_gain")
        self.assertEqual(res["t05_05_disposition"], "stop_e6")
        self.assertEqual(mod._fmt_optional(None), "null")

    def test_unequal_fold_sizes_deterioration_not_qualified_as_gain(self) -> None:
        """Regression test for Simpson's-like sign reversal across unequal fold sizes.

        12 disjoint folds with y_true=0 and se=1: 11 singleton folds worsen
        (pred_e4_e5=1, pred_e6=2) while one 1,000-record fold improves
        (pred_e4_e5=2, pred_e6=1). Pooled RMSE and log-score improve, but the
        tested fold-level estimands worsen with two-sided q=26/4096 (~0.00635)
        and one-sided improvement p=4095/4096 (~0.99976).
        """
        rows: list[dict[str, object]] = []
        for f_idx in range(11):
            rows.append(
                _make_record(
                    f"single_{f_idx:02d}",
                    f"fold_{f_idx:02d}",
                    [f"unit_s_{f_idx:02d}"],
                    y_true=0.0,
                    pred_e4_e5=1.0,
                    pred_e6=2.0,
                    se_e4_e5=1.0,
                    se_e6=1.0,
                )
            )
        for obs_idx in range(1000):
            rows.append(
                _make_record(
                    f"large_{obs_idx:04d}",
                    "fold_11",
                    [f"unit_l_{obs_idx:04d}"],
                    y_true=0.0,
                    pred_e4_e5=2.0,
                    pred_e6=1.0,
                    se_e4_e5=1.0,
                    se_e6=1.0,
                )
            )
        res = mod.evaluate_escalation_gate(
            [
                {
                    "contrast_id": "c_unequal_deterioration",
                    "endpoint_name": "Unequal-fold Simpson reversal",
                    "hold_status": "evaluable",
                    "records": rows,
                }
            ],
            _approved_governance(),
        )
        c0 = res["contrasts"][0]
        assert c0["delta_rmse"] is not None
        assert c0["delta_log_score"] is not None
        assert c0["mean_fold_delta_rmse"] is not None
        assert c0["mean_fold_delta_log_score"] is not None
        assert c0["rmse_sign_flip"] is not None
        assert c0["log_score_sign_flip"] is not None
        # Pooled observation-level metrics appear improved while fold estimands worsen
        self.assertLess(c0["delta_rmse"], 0.0)
        self.assertGreater(c0["delta_log_score"], 0.0)
        self.assertAlmostEqual(c0["mean_fold_delta_rmse"], 10.0 / 12.0, places=12)
        self.assertAlmostEqual(c0["mean_fold_delta_log_score"], -1.25, places=12)
        self.assertAlmostEqual(c0["q_bh_gate"], 26.0 / 4096.0, places=12)
        self.assertAlmostEqual(
            c0["rmse_sign_flip"]["p_value_one_sided_improvement"], 4095.0 / 4096.0, places=12
        )
        self.assertAlmostEqual(
            c0["log_score_sign_flip"]["p_value_one_sided_improvement"], 4095.0 / 4096.0, places=12
        )
        self.assertTrue(c0["negative_transfer_detected"])
        self.assertFalse(c0["bh_significant_incremental_gain"])
        self.assertFalse(c0["supporting_directional_gain"])
        self.assertEqual(res["escalation_gate_status"], "held_negative_transfer")
        self.assertFalse(res["escalation_permitted"])
        self.assertFalse(res["statistically_qualified_incremental_gain"])
        self.assertEqual(res["t05_05_disposition"], "stop_e6")

        # Non-significant fold-level deterioration with pooled improvement must also not
        # qualify or become supporting evidence (8 folds: 7 singleton worsen, 1 large improves)
        rows_nonsig: list[dict[str, object]] = [
            _make_record(
                f"ns_single_{f_idx:02d}",
                f"fold_{f_idx:02d}",
                [f"ns_u_{f_idx:02d}"],
                y_true=0.0,
                pred_e4_e5=1.0,
                pred_e6=2.0,
                se_e4_e5=1.0,
                se_e6=1.0,
            )
            for f_idx in range(7)
        ] + [
            _make_record(
                f"ns_large_{obs_idx:04d}",
                "fold_07",
                [f"ns_l_{obs_idx:04d}"],
                y_true=0.0,
                pred_e4_e5=2.0,
                pred_e6=1.0,
                se_e4_e5=1.0,
                se_e6=1.0,
            )
            for obs_idx in range(1000)
        ]
        res_ns = mod.evaluate_escalation_gate(
            [
                {
                    "contrast_id": "c_unequal_nonsig",
                    "endpoint_name": "Non-significant unequal-fold reversal",
                    "hold_status": "evaluable",
                    "records": rows_nonsig,
                }
            ],
            _approved_governance(),
        )
        c_ns = res_ns["contrasts"][0]
        self.assertFalse(c_ns["negative_transfer_detected"])
        self.assertFalse(c_ns["bh_significant_incremental_gain"])
        self.assertFalse(c_ns["supporting_directional_gain"])
        self.assertEqual(res_ns["escalation_gate_status"], "held_insufficient_incremental_gain")
        self.assertFalse(res_ns["escalation_permitted"])
        self.assertEqual(res_ns["t05_05_disposition"], "stop_e6")

        # Mirror-image reversal: fold-level improves significantly while pooled mildly degrades
        # must neither qualify escalation nor falsely trigger BH-significant negative transfer
        rows_mirror: list[dict[str, object]] = [
            _make_record(
                f"mir_single_{f_idx:02d}",
                f"fold_{f_idx:02d}",
                [f"mir_u_{f_idx:02d}"],
                y_true=0.0,
                pred_e4_e5=2.0,
                pred_e6=1.0,
                se_e4_e5=1.0,
                se_e6=1.0,
            )
            for f_idx in range(11)
        ] + [
            _make_record(
                f"mir_large_{obs_idx:04d}",
                "fold_11",
                [f"mir_l_{obs_idx:04d}"],
                y_true=0.0,
                pred_e4_e5=1.0,
                pred_e6=1.01,
                se_e4_e5=1.0,
                se_e6=1.0,
            )
            for obs_idx in range(1000)
        ]
        res_mir = mod.evaluate_escalation_gate(
            [
                {
                    "contrast_id": "c_unequal_mirror",
                    "endpoint_name": "Mirror unequal-fold reversal",
                    "hold_status": "evaluable",
                    "records": rows_mirror,
                }
            ],
            _approved_governance(),
        )
        c_mir = res_mir["contrasts"][0]
        self.assertFalse(c_mir["negative_transfer_detected"])
        self.assertFalse(c_mir["bh_significant_incremental_gain"])
        self.assertFalse(c_mir["supporting_directional_gain"])
        self.assertEqual(res_mir["escalation_gate_status"], "held_insufficient_incremental_gain")
        self.assertFalse(res_mir["escalation_permitted"])
        self.assertEqual(res_mir["t05_05_disposition"], "stop_e6")


class TestQualificationSuiteAndArtifacts(unittest.TestCase):
    def test_qualification_suite_deterministic_and_non_promoting(self) -> None:
        s1 = mod.run_qualification_suite(seed=20261215)
        s2 = mod.run_qualification_suite(seed=20261215)
        self.assertEqual(s1, s2)
        self.assertTrue(s1["all_checks_passed"])
        self.assertFalse(s1["promotes_t05_results"])
        self.assertFalse(s1["admits_real_cohorts"])
        self.assertEqual(s1["milestones"], ["T05.results"])
        self.assertEqual(len(s1["scenarios"]), 5)

        readme = mod.render_readme(s1)
        for line_no, line in enumerate(readme.splitlines(), 1):
            self.assertLessEqual(
                len(line),
                80,
                f"README line {line_no} exceeds 80 chars ({len(line)}): {line}",
            )

    def test_write_artifacts_overwrite_refusal_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "bundle"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = mod.main(["--out-dir", str(out_dir), "--seed", "20261215"])
            self.assertEqual(rc, 0)
            receipt = json.loads(buf.getvalue())
            self.assertTrue(receipt["all_checks_passed"])
            self.assertFalse(receipt["promotes_t05_results"])
            self.assertFalse(receipt["admits_real_cohorts"])
            for filename, expected_sha in receipt["artifact_sha256"].items():
                actual_sha = hashlib.sha256((out_dir / filename).read_bytes()).hexdigest()
                self.assertEqual(actual_sha, expected_sha)

            # Overwrite refusal on existing directory
            with self.assertRaises(FileExistsError):
                mod.write_qualification_artifacts(out_dir, seed=20261215)

            # Overwrite refusal on symlink
            sym_path = Path(tmp) / "sym_bundle"
            sym_path.symlink_to(out_dir)
            with self.assertRaises(FileExistsError):
                mod.write_qualification_artifacts(sym_path, seed=20261215)

            # Failed check raises RuntimeError before creating out_dir
            fail_dir = Path(tmp) / "failed_bundle"
            fake_suite = {**mod.run_qualification_suite(seed=20261215), "all_checks_passed": False}
            with (
                mock.patch.object(mod, "run_qualification_suite", return_value=fake_suite),
                self.assertRaises(RuntimeError),
            ):
                mod.write_qualification_artifacts(fail_dir, seed=20261215)
            self.assertFalse(fail_dir.exists())


if __name__ == "__main__":
    unittest.main()
