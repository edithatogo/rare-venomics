#!/usr/bin/env python3
"""Unit tests for the offline T07.04 moderated linear-model inference parity harness."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, cast

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t07_inference_parity_audit as mod  # noqa: E402


class TestSpecialFunctions(unittest.TestCase):
    """Verify pure-Python special functions used by Smyth (2004) fitFDist and Student-t."""

    def test_digamma_known_values_and_errors(self) -> None:
        euler_gamma = 0.5772156649015329
        self.assertAlmostEqual(mod.digamma(1.0), -euler_gamma, places=12)
        self.assertAlmostEqual(mod.digamma(2.0), 1.0 - euler_gamma, places=12)
        self.assertAlmostEqual(mod.digamma(0.5), -euler_gamma - 2.0 * math.log(2.0), places=12)
        # Recurrence relation psi(x + 1) - psi(x) == 1/x
        for x in (0.25, 1.5, 7.9, 8.0, 25.0):
            self.assertAlmostEqual(mod.digamma(x + 1.0) - mod.digamma(x), 1.0 / x, places=13)
        for bad in (0.0, -1.0, math.nan, math.inf, True):
            with self.assertRaises(ValueError):
                mod.digamma(cast(float, bad))

    def test_trigamma_known_values_and_errors(self) -> None:
        self.assertAlmostEqual(mod.trigamma(1.0), (math.pi**2) / 6.0, places=13)
        self.assertAlmostEqual(mod.trigamma(0.5), (math.pi**2) / 2.0, places=13)
        for x in (0.3, 2.0, 8.0, 30.0):
            self.assertAlmostEqual(
                mod.trigamma(x) - mod.trigamma(x + 1.0), 1.0 / (x * x), places=13
            )
        for bad in (0.0, -2.0, math.nan, math.inf, False):
            with self.assertRaises(ValueError):
                mod.trigamma(cast(float, bad))

    def test_tetragamma_recurrence_and_errors(self) -> None:
        for x in (0.5, 3.0, 12.0):
            self.assertAlmostEqual(
                mod.tetragamma(x) - mod.tetragamma(x + 1.0), -2.0 / (x**3), places=12
            )
            eps = 1e-6
            fd = (mod.trigamma(x + eps) - mod.trigamma(x - eps)) / (2.0 * eps)
            self.assertAlmostEqual(mod.tetragamma(x), fd, places=6)
        for bad in (0.0, -0.5, math.nan, math.inf):
            with self.assertRaises(ValueError):
                mod.tetragamma(bad)

    def test_inv_trigamma_all_regimes_and_errors(self) -> None:
        self.assertAlmostEqual(mod.inv_trigamma(1e8), 1e-4, places=12)
        self.assertAlmostEqual(mod.inv_trigamma(1e-8), 1e8 + 0.5, places=6)
        for target in (1e-4, 0.01, 0.25, 1.0, 4.0, 50.0, 1e4):
            sol = mod.inv_trigamma(target)
            self.assertAlmostEqual(mod.trigamma(sol), target, delta=1e-11 * target)
        for bad in (0.0, -1.0, math.nan, math.inf):
            with self.assertRaises(ValueError):
                mod.inv_trigamma(bad)

    def test_regularized_incomplete_beta_and_student_t(self) -> None:
        self.assertEqual(mod._clamp_nonzero(0.0), 1e-300)
        self.assertEqual(mod._clamp_nonzero(2.5), 2.5)
        self.assertIsNone(mod._decode_pos_float_or_inf("not_a_number"))
        self.assertEqual(mod.regularized_incomplete_beta(0.0, 2.0, 3.0), 0.0)
        self.assertEqual(mod.regularized_incomplete_beta(1.0, 2.0, 3.0), 1.0)
        self.assertAlmostEqual(mod.regularized_incomplete_beta(0.3, 1.0, 1.0), 0.3, places=14)
        self.assertAlmostEqual(mod.regularized_incomplete_beta(0.25, 2.0, 1.0), 0.0625, places=14)
        self.assertAlmostEqual(
            mod.regularized_incomplete_beta(0.8, 1.0, 2.0), 1.0 - 0.2 * 0.2, places=14
        )
        with self.assertRaises(ValueError):
            mod.regularized_incomplete_beta(-0.1, 1.0, 1.0)
        with self.assertRaises(ValueError):
            mod.regularized_incomplete_beta(1.1, 1.0, 1.0)
        with self.assertRaises(ValueError):
            mod.regularized_incomplete_beta(0.5, 0.0, 1.0)
        with self.assertRaises(ValueError):
            mod.regularized_incomplete_beta(0.5, 1.0, -1.0)

        # Two-sided Student-t p-values
        self.assertEqual(mod.student_t_two_sided_pvalue(0.0, 10.0), 1.0)
        self.assertAlmostEqual(
            mod.student_t_two_sided_pvalue(1.959963984540054, math.inf), 0.05, places=12
        )
        # df = 1 (Cauchy): P(|T| >= t) = 1 - (2/pi) * atan(|t|)
        self.assertAlmostEqual(mod.student_t_two_sided_pvalue(1.0, 1.0), 0.5, places=13)
        # df = 2: P(|T| >= t) = 1 - |t| / sqrt(2 + t^2)
        t_val = 2.0
        self.assertAlmostEqual(
            mod.student_t_two_sided_pvalue(t_val, 2.0),
            1.0 - t_val / math.sqrt(2.0 + t_val * t_val),
            places=13,
        )
        with self.assertRaises(ValueError):
            mod.student_t_two_sided_pvalue(math.nan, 10.0)
        with self.assertRaises(ValueError):
            mod.student_t_two_sided_pvalue(1.0, 0.0)
        with self.assertRaises(ValueError):
            mod.student_t_two_sided_pvalue(1.0, True)


class TestCoreEngineAndValidation(unittest.TestCase):
    """Test QR decomposition, fitFDist, df_pooled capping, BH FDR, and input guards."""

    def test_qr_zero_and_pivoted_matrices(self) -> None:
        zero_qr = mod._qr_decompose([[0.0, 0.0], [0.0, 0.0]])
        self.assertEqual(zero_qr.rank, 0)
        # Matrix whose second column has larger norm triggers column pivot swap
        mat = [[1.0, 10.0], [1.0, -10.0], [1.0, 10.0], [1.0, -10.0]]
        qr = mod._qr_decompose(mat)
        self.assertEqual(qr.rank, 2)
        self.assertEqual(qr.perm[0], 1)

    def test_fit_f_dist_boundaries_and_validation(self) -> None:
        # All-zero variances exercise median == 0 floor branch and d0 == inf
        prior_zero = mod.fit_f_dist([0.0, 0.0, 0.0, 0.0], [10.0, 10.0, 10.0, 10.0])
        self.assertTrue(prior_zero.d0_is_infinite)
        self.assertGreater(prior_zero.s0_sq, 0.0)

        with self.assertRaises(ValueError):
            mod.fit_f_dist([0.1, 0.2], [5.0])
        with self.assertRaises(ValueError):
            mod.fit_f_dist([0.1], [5.0])
        with self.assertRaises(ValueError):
            mod.fit_f_dist([-0.1, 0.2], [5.0, 5.0])
        with self.assertRaises(ValueError):
            mod.fit_f_dist([0.1, 0.2], [0.0, 5.0])

    def test_df_total_pooled_cap_infinite_and_finite_d0(self) -> None:
        # Infinite d0 constant-variance fixture: df_pooled = 40 * 20 = 800
        sids_cv, design_cv, contrast_cv, feats_cv = mod._generate_homogeneous_infinite_d0_dataset(
            seed=mod.DEFAULT_SEED
        )
        res_cv = mod.fit_moderated_linear_model(
            sids_cv, design_cv, contrast_cv, feats_cv, design_sample_ids=sids_cv
        )
        self.assertTrue(res_cv.prior.d0_is_infinite)
        for row in res_cv.features:
            self.assertEqual(row.df_total, 800.0)
        # Probe 1 must match capped Student-t(df=800) p-value (~3.464930e-05), not normal tail
        probe0 = res_cv.features[0]
        self.assertEqual(probe0.feature_id, "cg_constvar_0001")
        self.assertIsNotNone(probe0.p_value)
        self.assertAlmostEqual(float(probe0.p_value or 0.0), 3.464929856069681e-05, delta=1e-12)

        # Finite d0 where df_residual + d0 > df_pooled must also cap df_total at df_pooled
        sids, design, contrast = mod._build_synthetic_design(8)
        full_qr = mod._qr_decompose(design)
        # Construct 3 active probes (df_residual = 4 each -> df_pooled = 12) whose log-variance
        # spread slightly exceeds trigamma(2), yielding a large finite d0 > 12.
        raw_eps = [1.0, -1.0, 0.5, -0.5, -0.7, 0.7, -0.2, 0.2]
        beta_eps, s2_eps, _ = mod._solve_ols_and_contrast_se(full_qr, design, raw_eps, contrast)
        orth = [raw_eps[i] - sum(design[i][j] * beta_eps[j] for j in range(4)) for i in range(8)]
        # log(s2) variance for [s, s*exp(a), s*exp(-a)] is a^2; trigamma(2) ~= 0.644934
        # Choosing a = sqrt(0.66) yields ev ~= 0.015 -> d0 ~= 133 >> df_pooled = 12
        a = math.sqrt(0.66)
        targets = [1.0, math.exp(a), math.exp(-a)]
        feats_finite_cap: list[tuple[str, list[float | None]]] = []
        for idx, target_s2 in enumerate(targets):
            scale = math.sqrt(target_s2 / s2_eps)
            vals: list[float | None] = [design[i][1] * 0.5 + orth[i] * scale for i in range(8)]
            feats_finite_cap.append((f"p_cap_{idx}", vals))
        res_cap = mod.fit_moderated_linear_model(
            sids, design, contrast, feats_finite_cap, design_sample_ids=sids
        )
        self.assertFalse(res_cap.prior.d0_is_infinite)
        self.assertGreater(res_cap.prior.d0 + 4.0, 12.0)
        for row in res_cap.features:
            self.assertEqual(row.df_total, 12.0)

    def test_benjamini_hochberg_full_family(self) -> None:
        self.assertEqual(mod.benjamini_hochberg_full_family([], 5), {})
        q = mod.benjamini_hochberg_full_family([("a", 0.01), ("b", 0.04), ("c", 0.03)], n_family=6)
        # Ordered: a (0.01 * 6 / 1 = 0.06), c (0.03 * 6 / 2 = 0.09), b (0.04 * 6 / 3 = 0.08)
        # Backward cummin turns c from 0.09 -> 0.08!
        self.assertAlmostEqual(q["a"], 0.06, places=14)
        self.assertAlmostEqual(q["c"], 0.08, places=14)
        self.assertAlmostEqual(q["b"], 0.08, places=14)
        with self.assertRaises(ValueError):
            mod.benjamini_hochberg_full_family([("a", 0.01), ("b", 0.02)], n_family=1)
        with self.assertRaises(ValueError):
            mod.benjamini_hochberg_full_family([], n_family=0)

    def test_fit_moderated_linear_model_input_guards(self) -> None:
        sids, design, contrast = mod._build_synthetic_design(8)
        feats: list[tuple[str, list[float | None]]] = [
            ("p1", [1.0, 1.2, 0.9, 1.1, 2.0, 2.1, 1.9, 2.2]),
            ("p2", [0.5, 0.6, 0.4, 0.7, 0.8, 0.9, 0.7, 0.6]),
        ]
        res = mod.fit_moderated_linear_model(sids, design, contrast, feats, design_sample_ids=sids)
        self.assertEqual(res.n_active, 2)
        self.assertEqual(res.bh_denominator, 2)

        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model([], design, contrast, feats)
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(["", *sids[1:]], design, contrast, feats)
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model([sids[0], *sids[:-1]], design, contrast, feats)
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(
                sids, design, contrast, feats, design_sample_ids=list(reversed(sids))
            )
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(sids, design[:-1], contrast, feats)
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(sids, [[] for _ in sids], contrast, feats)
        with self.assertRaises(ValueError):
            bad_ragged = copy.deepcopy(design)
            bad_ragged[1].pop()
            mod.fit_moderated_linear_model(sids, bad_ragged, contrast, feats)
        with self.assertRaises(ValueError):
            bad_nan = copy.deepcopy(design)
            bad_nan[0][0] = math.nan
            mod.fit_moderated_linear_model(sids, bad_nan, contrast, feats)
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(sids, design, [0.0, 1.0], feats)
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(sids, design, [0.0, math.inf, 0.0, 0.0], feats)
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(sids, design, [0.0, 0.0, 0.0, 0.0], feats)
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(
                sids[:4], design[:4], contrast, [("p1", [1.0, 2.0, 3.0, 4.0])]
            )
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(sids, design, contrast, [])
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(sids, design, contrast, [("", [1.0] * 8)])
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(
                sids, design, contrast, [("p1", [1.0] * 8), ("p1", [2.0] * 8)]
            )
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(sids, design, contrast, [("p1", [1.0] * 7)])
        with self.assertRaises(ValueError):
            mod.fit_moderated_linear_model(sids, design, contrast, [("p1", [math.nan] + [1.0] * 7)])
        with self.assertRaises(ValueError):
            # Only 1 active probe -> insufficient for fit_f_dist
            mod.fit_moderated_linear_model(
                sids,
                design,
                contrast,
                [
                    ("p1", [1.0, 1.2, 0.9, 1.1, 2.0, 2.1, 1.9, 2.2]),
                    ("p2", [1.0, 2.0, None, None, None, None, None, None]),
                ],
            )


class TestParityComparator(unittest.TestCase):
    """Test tolerance validation, Spearman edge cases, and comparator fail-closed checks."""

    def setUp(self) -> None:
        sids, design, contrast, feats = mod._generate_heterogeneous_dataset(seed=mod.DEFAULT_SEED)
        self.ref_dict = mod.fit_moderated_linear_model(
            sids, design, contrast, feats, design_sample_ids=sids
        ).to_dict()

    def test_tolerance_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            mod.ParityTolerances(max_abs_logfc=-1e-5).validate()
        with self.assertRaises(ValueError):
            mod.ParityTolerances(max_abs_df_total=-1.0).validate()
        with self.assertRaises(ValueError):
            mod.ParityTolerances(min_spearman_t=1.5).validate()
        with self.assertRaises(ValueError):
            mod.ParityTolerances(alpha=0.0).validate()
        with self.assertRaises(ValueError):
            mod.ParityTolerances(top_k=0).validate()
        with self.assertRaises(ValueError):
            mod.ParityTolerances(top_k=cast(int, True)).validate()

    def test_spearman_edge_cases(self) -> None:
        self.assertEqual(mod.spearman_correlation([1.0], [1.0]), 1.0)
        self.assertEqual(mod.spearman_correlation([1.0], [2.0]), 0.0)
        self.assertEqual(mod.spearman_correlation([5.0, 5.0, 5.0], [2.0, 2.0, 2.0]), 1.0)
        self.assertEqual(mod.spearman_correlation([5.0, 5.0, 5.0], [1.0, 2.0, 3.0]), 0.0)
        self.assertAlmostEqual(
            mod.spearman_correlation([1.0, 2.0, 2.0, 4.0], [4.0, 2.0, 2.0, 1.0]), -1.0, places=12
        )

    def test_malformed_payload_violations(self) -> None:
        # Invalid prior / bh_denominator / features list
        bad_ref: dict[str, Any] = {
            "prior": "not_a_dict",
            "bh_denominator": 0,
            "features": [],
        }
        bad_cand: dict[str, Any] = {
            "prior": {"d0": -1.0, "d0_is_infinite": False, "s0_sq": 0.0},
            "bh_denominator": True,
            "features": ["not_a_row", {"feature_id": ""}],
        }
        out = mod.compare_engine_outputs(bad_ref, bad_cand)
        self.assertEqual(out["disposition"], "parity_failed")
        codes = {v["code"] for v in out["violations"]}
        self.assertTrue(
            {
                "invalid_prior",
                "invalid_prior_d0",
                "invalid_prior_s0_sq",
                "invalid_bh_denominator",
                "invalid_features_list",
                "invalid_feature_row",
                "invalid_feature_id",
                "no_matched_active_probes",
            }
            <= codes
        )

    def test_prior_and_row_level_violations(self) -> None:
        # Reference bh_denominator mismatch + d0 flag mismatch + d0 infinity mismatch + s0_sq breach
        ref_bad = copy.deepcopy(self.ref_dict)
        ref_bad["bh_denominator"] = 10
        cand_bad = copy.deepcopy(self.ref_dict)
        cand_bad["prior"]["d0"] = "inf"
        cand_bad["prior"]["d0_is_infinite"] = False
        cand_bad["prior"]["s0_sq"] = float(cand_bad["prior"]["s0_sq"]) * 1.5
        out = mod.compare_engine_outputs(ref_bad, cand_bad)
        codes = {v["code"] for v in out["violations"]}
        self.assertIn("bh_denominator_mismatch", codes)
        self.assertIn("inconsistent_d0_flag", codes)
        self.assertIn("d0_infinity_mismatch", codes)
        self.assertIn("s0_sq_rel_error", out["failing_metrics"])
        self.assertIn("d0_rel_error", out["failing_metrics"])

        # Finite d0 relative error breach
        cand_d0_drift = copy.deepcopy(self.ref_dict)
        cand_d0_drift["prior"]["d0"] = float(cand_d0_drift["prior"]["d0"]) * 1.05
        out_d0 = mod.compare_engine_outputs(self.ref_dict, cand_d0_drift)
        self.assertIn("d0_rel_error", out_d0["failing_metrics"])

    def test_status_and_field_validity_violations(self) -> None:
        ref_mod = copy.deepcopy(self.ref_dict)
        cand_mod = copy.deepcopy(self.ref_dict)
        ref_feats = cast(list[dict[str, Any]], ref_mod["features"])
        cand_feats = cast(list[dict[str, Any]], cand_mod["features"])

        # Invalid status on reference[0] and candidate[1]
        ref_feats[0]["status"] = "unknown"
        cand_feats[1]["status"] = "bogus"
        # Non-finite active value on candidate[2]
        cand_feats[2]["logfc"] = None
        # Non-positive s2_post on candidate[3]
        cand_feats[3]["s2_post"] = 0.0
        # Out-of-bounds p_value on candidate[4]
        cand_feats[4]["p_value"] = 1.5
        # Invalid df_residual (non-integer), non-positive stdev_unscaled, negative s2_residual,
        # and non-positive df_total on active rows
        cand_feats[5]["df_residual"] = 18.5
        cand_feats[6]["stdev_unscaled"] = 0.0
        cand_feats[7]["s2_residual"] = -1.0
        cand_feats[8]["df_total"] = -1.0
        # Held probe carrying non-null metric and missing hold_reason on candidate
        for row in cand_feats:
            if row["status"] == mod.HELD_STATUS:
                row["hold_reason"] = None
                row["logfc"] = 0.01
                break

        out = mod.compare_engine_outputs(ref_mod, cand_mod)
        codes = {v["code"] for v in out["violations"]}
        self.assertTrue(
            {
                "invalid_status",
                "non_finite_active_value",
                "non_positive_s2_post",
                "invalid_probability",
                "invalid_df_residual",
                "non_positive_stdev_unscaled",
                "negative_s2_residual",
                "non_positive_df_total",
                "missing_hold_reason",
                "held_probe_non_null_metric",
            }
            <= codes
        )

    def test_corrupt_and_drifted_uncertainty_df_fields_fail_closed(self) -> None:
        # Individual corruption cases explicitly required to fail closed
        cases: list[tuple[str, Any, str]] = [
            ("df_total", -1.0, "non_positive_df_total"),
            ("df_residual", None, "non_finite_active_value"),
            ("s2_residual", -1.0, "negative_s2_residual"),
            ("stdev_unscaled", None, "non_finite_active_value"),
        ]
        for field, bad_val, expected_code in cases:
            cand = copy.deepcopy(self.ref_dict)
            for row in cast(list[dict[str, Any]], cand["features"]):
                if row["status"] == mod.ACTIVE_STATUS:
                    row[field] = bad_val
            out = mod.compare_engine_outputs(self.ref_dict, cand)
            self.assertFalse(out["parity_qualified"], msg=f"Failed to reject {field}={bad_val!r}")
            codes = {v["code"] for v in out["violations"]}
            self.assertIn(expected_code, codes)

        # Combined corruption on all active rows (exact Codex P2 repro)
        cand_all = copy.deepcopy(self.ref_dict)
        for row in cast(list[dict[str, Any]], cand_all["features"]):
            if row["status"] == mod.ACTIVE_STATUS:
                row["df_total"] = -1
                row["df_residual"] = None
                row["s2_residual"] = -1
                row["stdev_unscaled"] = None
        out_all = mod.compare_engine_outputs(self.ref_dict, cand_all)
        self.assertFalse(out_all["parity_qualified"])
        self.assertEqual(out_all["disposition"], "parity_failed")

        # Domain-valid but drifted values on each of the 4 fields must breach parity tolerances
        drift_cases: list[tuple[str, float, str]] = [
            ("df_residual", 1.0, "max_abs_df_residual"),
            ("df_total", 1e-3, "max_abs_df_total"),
            ("s2_residual", 1e-3, "max_abs_s2_residual"),
            ("stdev_unscaled", 1e-3, "max_abs_stdev_unscaled"),
        ]
        for field, delta, metric_name in drift_cases:
            cand_drift = copy.deepcopy(self.ref_dict)
            first_active = next(
                row
                for row in cast(list[dict[str, Any]], cand_drift["features"])
                if row["status"] == mod.ACTIVE_STATUS
            )
            first_active[field] = float(first_active[field]) + delta
            out_drift = mod.compare_engine_outputs(self.ref_dict, cand_drift)
            self.assertFalse(out_drift["parity_qualified"])
            self.assertIn(metric_name, out_drift["failing_metrics"])

        # Exercise _make_uncapped_infinite_df_candidate on a payload that also has held probes
        uncapped_with_held = mod._make_uncapped_infinite_df_candidate(self.ref_dict)
        out_uncapped = mod.compare_engine_outputs(self.ref_dict, uncapped_with_held)
        self.assertFalse(out_uncapped["parity_qualified"])

    def test_empty_rejection_sets_and_rank_discordance(self) -> None:
        # Force all q_bh = 1.0 to exercise empty rejection set (Jaccard = 1.0)
        ref_empty = copy.deepcopy(self.ref_dict)
        cand_empty = copy.deepcopy(self.ref_dict)
        for row in cast(list[dict[str, Any]], ref_empty["features"]):
            if row["status"] == mod.ACTIVE_STATUS:
                row["q_bh"] = 1.0
        for row in cast(list[dict[str, Any]], cand_empty["features"]):
            if row["status"] == mod.ACTIVE_STATUS:
                row["q_bh"] = 1.0
        out_empty = mod.compare_engine_outputs(ref_empty, cand_empty)
        self.assertTrue(out_empty["parity_qualified"])
        self.assertEqual(out_empty["metrics"]["rejection_jaccard_at_alpha"], 1.0)

        # Flip signs of t_stat and invert p_value/q_bh to breach spearman, top_k, and Jaccard
        cand_flip = copy.deepcopy(self.ref_dict)
        for row in cast(list[dict[str, Any]], cand_flip["features"]):
            if row["status"] == mod.ACTIVE_STATUS:
                row["t_stat"] = -float(row["t_stat"])
                row["p_value"] = 1.0 - float(row["p_value"])
                row["q_bh"] = 1.0
        out_flip = mod.compare_engine_outputs(self.ref_dict, cand_flip)
        self.assertFalse(out_flip["parity_qualified"])
        self.assertIn("spearman_t", out_flip["failing_metrics"])
        self.assertIn("top_k_concordance", out_flip["failing_metrics"])
        self.assertIn("rejection_jaccard_at_alpha", out_flip["failing_metrics"])


class TestQualificationSuiteAndCLI(unittest.TestCase):
    """Test pinned native-limma qualification suite and qualify/compare CLI subcommands."""

    def test_qualification_suite_deterministic_and_non_promoting(self) -> None:
        run1 = mod.run_qualification_suite(seed=mod.DEFAULT_SEED)
        run2 = mod.run_qualification_suite(seed=mod.DEFAULT_SEED)
        self.assertEqual(
            json.dumps(run1, sort_keys=True, allow_nan=False),
            json.dumps(run2, sort_keys=True, allow_nan=False),
        )
        self.assertTrue(run1["qualification_passed"])
        self.assertFalse(run1["promotes_t07"])
        self.assertFalse(run1["promotes_milestones"])
        self.assertFalse(run1["admits_real_cohorts"])
        self.assertTrue(run1["positive_controls"]["all_positive_controls_passed"])
        self.assertEqual(run1["positive_controls"]["control_count"], 4)
        self.assertTrue(run1["negative_controls"]["all_negative_controls_passed"])
        self.assertEqual(run1["negative_controls"]["control_count"], 9)

        # Verify tight parity (<= 1e-12) against pinned native R limma oracle on both fixtures
        pc_controls = run1["positive_controls"]["controls"]
        for key in (
            "native_limma_parity_heterogeneous_prior",
            "native_limma_parity_homogeneous_infinite_d0",
        ):
            metrics = pc_controls[key]["comparison"]["metrics"]
            for m_key in (
                "max_abs_df_residual",
                "max_abs_logfc",
                "max_abs_stdev_unscaled",
                "max_abs_s2_residual",
                "max_abs_s2_post",
                "max_abs_df_total",
                "max_abs_t",
                "max_abs_p",
                "max_abs_q",
                "d0_rel_error",
                "s0_sq_rel_error",
            ):
                self.assertLessEqual(float(metrics[m_key]), 1e-12, msg=f"{key}.{m_key}")

    def test_pinned_limma_fixture_validation_and_drift_detection(self) -> None:
        base_doc = json.loads(mod.DEFAULT_LIMMA_FIXTURES_PATH.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            missing_path = root / "missing.json"
            with self.assertRaises(ValueError):
                mod.run_qualification_suite(fixtures_path=missing_path)

            # SHA-256 pin mismatch fails closed
            with self.assertRaises(ValueError):
                mod.run_qualification_suite(expected_fixtures_sha256="0" * 64)

            # Non-object JSON fails closed
            not_obj = root / "not_obj.json"
            not_obj.write_text("[1, 2]", encoding="utf-8")
            with self.assertRaises(ValueError):
                mod._load_pinned_limma_fixtures(not_obj, None)

            # Missing fixtures key fails closed
            no_fix = root / "no_fix.json"
            no_fix.write_text('{"seed": 20261215}', encoding="utf-8")
            with self.assertRaises(ValueError):
                mod._load_pinned_limma_fixtures(no_fix, None)

            # Missing one fixture entry fails closed
            half_fix = root / "half_fix.json"
            half_fix.write_text('{"fixtures": {"heterogeneous_finite_d0": {}}}', encoding="utf-8")
            with self.assertRaises(ValueError):
                mod._load_pinned_limma_fixtures(half_fix, None)

            # Seed mismatch fails closed
            with self.assertRaises(ValueError):
                mod.run_qualification_suite(seed=mod.DEFAULT_SEED + 1)

            # Heterogeneous input SHA mismatch fails closed
            bad_het_sha_doc = copy.deepcopy(base_doc)
            bad_het_sha_doc["fixtures"]["heterogeneous_finite_d0"]["input_sha256"] = "0" * 64
            bad_het_sha_path = root / "bad_het_sha.json"
            bad_het_sha_path.write_text(json.dumps(bad_het_sha_doc), encoding="utf-8")
            with self.assertRaises(ValueError):
                mod.run_qualification_suite(
                    fixtures_path=bad_het_sha_path, expected_fixtures_sha256=None
                )

            # Constant-variance input SHA mismatch fails closed
            bad_cv_sha_doc = copy.deepcopy(base_doc)
            bad_cv_sha_doc["fixtures"]["homogeneous_constvar_infinite_d0"]["input_sha256"] = (
                "0" * 64
            )
            bad_cv_sha_path = root / "bad_cv_sha.json"
            bad_cv_sha_path.write_text(json.dumps(bad_cv_sha_doc), encoding="utf-8")
            with self.assertRaises(ValueError):
                mod.run_qualification_suite(
                    fixtures_path=bad_cv_sha_path, expected_fixtures_sha256=None
                )

            # Drifted native limma oracle (simulating Python engine drift) MUST fail qualification
            drifted_doc = copy.deepcopy(base_doc)
            drifted_doc["fixtures"]["heterogeneous_finite_d0"]["reference_output"]["features"][0][
                "p_value"
            ] = 0.5
            drifted_path = root / "drifted_oracle.json"
            raw_drifted = json.dumps(drifted_doc).encode("utf-8")
            drifted_path.write_bytes(raw_drifted)
            drifted_sha = hashlib.sha256(raw_drifted).hexdigest()
            drifted_report = mod.run_qualification_suite(
                fixtures_path=drifted_path, expected_fixtures_sha256=drifted_sha
            )
            self.assertFalse(drifted_report["qualification_passed"])
            self.assertFalse(
                drifted_report["positive_controls"]["controls"][
                    "native_limma_parity_heterogeneous_prior"
                ]["passed"]
            )

    def test_cli_qualify_and_overwrite_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "qual"
            rc1 = mod.main(["qualify", "--out-dir", str(out_dir)])
            self.assertEqual(rc1, 0)
            receipt_path = out_dir / "receipt.json"
            self.assertTrue(receipt_path.is_file())
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertTrue(receipt["qualification_passed"])

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                rc2 = mod.main(["qualify", "--out-dir", str(out_dir)])
            self.assertEqual(rc2, 2)
            self.assertIn("Refusing to overwrite", stderr.getvalue())

            rc3 = mod.main(["qualify", "--out-dir", str(out_dir), "--overwrite"])
            self.assertEqual(rc3, 0)

    def test_cli_compare_pass_fail_and_overwrite_refusal(self) -> None:
        sids, design, contrast, feats = mod._generate_heterogeneous_dataset(seed=mod.DEFAULT_SEED)
        ref_dict = mod.fit_moderated_linear_model(
            sids, design, contrast, feats, design_sample_ids=sids
        ).to_dict()
        drifted = copy.deepcopy(ref_dict)
        cast(list[dict[str, Any]], drifted["features"])[0]["logfc"] = 99.0

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            ref_path = root / "ref.json"
            cand_ok_path = root / "cand_ok.json"
            cand_bad_path = root / "cand_bad.json"
            not_obj_path = root / "not_obj.json"
            ref_path.write_text(json.dumps(ref_dict), encoding="utf-8")
            cand_ok_path.write_text(json.dumps(ref_dict), encoding="utf-8")
            cand_bad_path.write_text(json.dumps(drifted), encoding="utf-8")
            not_obj_path.write_text("[1, 2, 3]", encoding="utf-8")

            out_dir = root / "cmp"
            rc_ok = mod.main(
                [
                    "compare",
                    "--reference-json",
                    str(ref_path),
                    "--candidate-json",
                    str(cand_ok_path),
                    "--out-dir",
                    str(out_dir),
                ]
            )
            self.assertEqual(rc_ok, 0)
            cmp_receipt = json.loads(
                (out_dir / "comparison-receipt.json").read_text(encoding="utf-8")
            )
            self.assertEqual(cmp_receipt["comparison"]["disposition"], "parity_qualified")

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                rc_refuse = mod.main(
                    [
                        "compare",
                        "--reference-json",
                        str(ref_path),
                        "--candidate-json",
                        str(cand_ok_path),
                        "--out-dir",
                        str(out_dir),
                    ]
                )
            self.assertEqual(rc_refuse, 2)

            rc_fail = mod.main(
                [
                    "compare",
                    "--reference-json",
                    str(ref_path),
                    "--candidate-json",
                    str(cand_bad_path),
                    "--out-dir",
                    str(out_dir),
                    "--overwrite",
                ]
            )
            self.assertEqual(rc_fail, 1)
            cmp_fail = json.loads((out_dir / "comparison-receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(cmp_fail["comparison"]["disposition"], "parity_failed")

            with self.assertRaises(ValueError):
                mod._load_json_object(not_obj_path)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
