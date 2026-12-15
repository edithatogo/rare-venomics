#!/usr/bin/env python3
"""Unit tests for the offline T07.04 blinded cross-backend parity audit."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t07_backend_parity_audit as audit_mod  # noqa: E402

PROTOCOL_SHA = "a" * 64
MATRIX_SHA = "b" * 64


def _make_metadata(
    role: str,
    *,
    protocol_sha: str = PROTOCOL_SHA,
    matrix_sha: str = MATRIX_SHA,
    blinded: object = True,
) -> dict[str, object]:
    return {
        "backend_id": f"{role}_backend_v1",
        "backend_role": role,
        "protocol_sha256": protocol_sha,
        "matrix_sha256": matrix_sha,
        "blinded_comparison": blinded,
    }


def _make_valid_rows() -> list[dict[str, object]]:
    p_values = [0.001, 0.01, 0.25, 0.25, 0.80]
    q_values = audit_mod.benjamini_hochberg(p_values)
    effects = [0.85, -0.55, 0.12, 0.12, 0.0]
    ordinary_ses = [0.20, 0.18, 0.22, 0.22, 0.25]
    moderated_ses = [0.19, 0.175, 0.21, 0.21, 0.23]
    rows: list[dict[str, object]] = []
    for idx, (eff, ose, mse, p_val, q_val) in enumerate(
        zip(effects, ordinary_ses, moderated_ses, p_values, q_values, strict=True)
    ):
        rows.append(
            {
                "feature_id": f"cg_{idx:03d}",
                "effect": eff,
                "ordinary_se": ose,
                "moderated_se": mse,
                "df_total": 22.5,
                "p_value": p_val,
                "q_bh": q_val,
            }
        )
    return rows


class TestValidationFailClosed(unittest.TestCase):
    def test_metadata_validation_errors(self) -> None:
        base = _make_metadata("reference")
        missing = dict(base)
        missing.pop("matrix_sha256")
        with self.assertRaises(ValueError):
            audit_mod.validate_backend_metadata(missing, expected_role="reference")

        extra = dict(base, extra_field="x")
        with self.assertRaises(ValueError):
            audit_mod.validate_backend_metadata(extra, expected_role="reference")

        wrong_role = dict(base, backend_role="candidate")
        with self.assertRaises(ValueError):
            audit_mod.validate_backend_metadata(wrong_role, expected_role="reference")

        bad_id = dict(base, backend_id=" spaced ")
        with self.assertRaises(ValueError):
            audit_mod.validate_backend_metadata(bad_id, expected_role="reference")

        bad_sha = dict(base, protocol_sha256="z" * 64)
        with self.assertRaises(ValueError):
            audit_mod.validate_backend_metadata(bad_sha, expected_role="reference")

        short_sha = dict(base, matrix_sha256="abcd")
        with self.assertRaises(ValueError):
            audit_mod.validate_backend_metadata(short_sha, expected_role="reference")

        unblinded = _make_metadata("reference", blinded=False)
        with self.assertRaises(ValueError):
            audit_mod.validate_backend_metadata(unblinded, expected_role="reference")

        nonbool_blinded = _make_metadata("reference", blinded=1)
        with self.assertRaises(ValueError):
            audit_mod.validate_backend_metadata(nonbool_blinded, expected_role="reference")

    def test_cross_backend_metadata_digest_mismatch(self) -> None:
        rows = _make_valid_rows()
        ref_meta = _make_metadata("reference")
        cand_meta_proto = _make_metadata("candidate", protocol_sha="c" * 64)
        with self.assertRaisesRegex(ValueError, "protocol_sha256"):
            audit_mod.audit_backend_parity(
                rows,
                rows,
                reference_metadata=ref_meta,
                candidate_metadata=cand_meta_proto,
            )

        cand_meta_mat = _make_metadata("candidate", matrix_sha="d" * 64)
        with self.assertRaisesRegex(ValueError, "matrix_sha256"):
            audit_mod.audit_backend_parity(
                rows,
                rows,
                reference_metadata=ref_meta,
                candidate_metadata=cand_meta_mat,
            )

    def test_thresholds_validation_errors(self) -> None:
        t = audit_mod.default_thresholds()
        bad_alpha = copy.deepcopy(t)
        bad_alpha["alpha"] = 0.0
        with self.assertRaises(ValueError):
            audit_mod.validate_thresholds(bad_alpha)

        bad_rel_floor = copy.deepcopy(t)
        bad_rel_floor["rel_floor"] = -1e-12
        with self.assertRaises(ValueError):
            audit_mod.validate_thresholds(bad_rel_floor)

        bad_tol_keys = copy.deepcopy(t)
        del bad_tol_keys["abs_tol"]["q_bh"]  # type: ignore[misc]
        with self.assertRaises(ValueError):
            audit_mod.validate_thresholds(bad_tol_keys)

        bad_neg_tol = copy.deepcopy(t)
        bad_neg_tol["rel_tol"]["effect"] = -0.1
        with self.assertRaises(ValueError):
            audit_mod.validate_thresholds(bad_neg_tol)

        bad_sp_p = copy.deepcopy(t)
        bad_sp_p["min_spearman_p_value"] = 1.5
        with self.assertRaises(ValueError):
            audit_mod.validate_thresholds(bad_sp_p)

        bad_sp_e = copy.deepcopy(t)
        bad_sp_e["min_spearman_effect"] = -1.5
        with self.assertRaises(ValueError):
            audit_mod.validate_thresholds(bad_sp_e)

        bad_mismatch = copy.deepcopy(t)
        bad_mismatch["max_bh_mismatch_count"] = -1
        with self.assertRaises(ValueError):
            audit_mod.validate_thresholds(bad_mismatch)

        bool_mismatch = copy.deepcopy(t)
        bool_mismatch["max_bh_mismatch_count"] = True  # type: ignore[assignment]
        with self.assertRaises(ValueError):
            audit_mod.validate_thresholds(bool_mismatch)

    def test_summary_table_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            audit_mod.validate_summary_table([], table_label="reference")

        rows = _make_valid_rows()
        missing_col = [dict(rows[0])]
        missing_col[0].pop("q_bh")
        with self.assertRaises(ValueError):
            audit_mod.validate_summary_table(missing_col, table_label="reference")

        dup_rows = [dict(rows[0]), dict(rows[0])]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit_mod.validate_summary_table(dup_rows, table_label="reference")

        bad_cases: list[tuple[str, object]] = [
            ("feature_id", ""),
            ("feature_id", " cg_001"),
            ("effect", math.nan),
            ("effect", math.inf),
            ("effect", -math.inf),
            ("effect", True),
            ("effect", "0.5"),
            ("ordinary_se", 0.0),
            ("ordinary_se", -0.1),
            ("moderated_se", 0.0),
            ("df_total", 0.0),
            ("df_total", -5.0),
            ("p_value", -0.001),
            ("p_value", 1.0001),
            ("q_bh", -1e-9),
            ("q_bh", 1.1),
        ]
        for field, bad_val in bad_cases:
            mutated = copy.deepcopy(rows)
            mutated[0][field] = bad_val
            with self.subTest(field=field, bad_val=bad_val):
                with self.assertRaises(ValueError):
                    audit_mod.validate_summary_table(mutated, table_label="reference")

    def test_table_sha256_invariant_to_row_order(self) -> None:
        rows = _make_valid_rows()
        t1 = audit_mod.validate_summary_table(rows, table_label="reference")
        t2 = audit_mod.validate_summary_table(list(reversed(rows)), table_label="reference")
        self.assertEqual(t1["table_sha256"], t2["table_sha256"])


class TestStatisticalPrimitives(unittest.TestCase):
    def test_benjamini_hochberg_exact_and_ties(self) -> None:
        with self.assertRaises(ValueError):
            audit_mod.benjamini_hochberg([])
        with self.assertRaises(ValueError):
            audit_mod.benjamini_hochberg([0.1, 1.2])

        p_vals = [0.01, 0.04, 0.04, 0.50]
        q_vals = audit_mod.benjamini_hochberg(p_vals)
        # Sorted: 0.01 (k=1 -> 0.04), 0.04 (k=2 -> 0.08), 0.04 (k=3 -> 0.05333), 0.50 (k=4 -> 0.50)
        # Monotonicity pulls k=2 down to 0.053333...
        expected = [0.04, 0.04 * 4 / 3, 0.04 * 4 / 3, 0.50]
        for obs, exp in zip(q_vals, expected, strict=True):
            self.assertAlmostEqual(obs, exp, places=15)

    def test_spearman_ties_and_edge_cases(self) -> None:
        with self.assertRaises(ValueError):
            audit_mod.spearman_rank_correlation([1.0, 2.0], [1.0])

        rho_single, tx, ty = audit_mod.spearman_rank_correlation([0.5], [0.5])
        self.assertIsNone(rho_single)
        self.assertEqual((tx, ty), (0, 0))

        rho_const, tx_c, ty_c = audit_mod.spearman_rank_correlation(
            [1.0, 1.0, 1.0],
            [1.0, 2.0, 3.0],
        )
        self.assertIsNone(rho_const)
        self.assertEqual((tx_c, ty_c), (3, 0))

        # Exact midranks: [10, 20, 20, 40] -> [1.0, 2.5, 2.5, 4.0]
        ranks, tied = audit_mod.average_ranks_with_ties([20.0, 40.0, 10.0, 20.0])
        self.assertEqual(ranks, [2.5, 4.0, 1.0, 2.5])
        self.assertEqual(tied, 2)

        rho_pos, _, _ = audit_mod.spearman_rank_correlation(
            [1.0, 2.0, 2.0, 4.0],
            [10.0, 20.0, 20.0, 40.0],
        )
        self.assertAlmostEqual(rho_pos or 0.0, 1.0, places=15)

        rho_neg, _, _ = audit_mod.spearman_rank_correlation(
            [1.0, 2.0, 3.0, 4.0],
            [4.0, 3.0, 2.0, 1.0],
        )
        self.assertAlmostEqual(rho_neg or 0.0, -1.0, places=15)


class TestParityDispositions(unittest.TestCase):
    def test_parity_qualified_permuted_order_and_zero_sig_jaccard(self) -> None:
        rows = _make_valid_rows()
        # Permuted candidate order with identical values passes parity.
        res = audit_mod.audit_backend_parity(
            rows,
            list(reversed(rows)),
            reference_metadata=_make_metadata("reference"),
            candidate_metadata=_make_metadata("candidate"),
        )
        self.assertEqual(res["disposition"], "parity_qualified")
        self.assertTrue(res["candidate_admitted"])
        self.assertFalse(res["fallback_to_candidate_permitted"])
        self.assertFalse(res["universe_audit"]["row_order_identical"])
        self.assertTrue(res["universe_audit"]["universe_exact_match"])
        self.assertEqual(res["blocking_reasons"], [])

        # All-null table where both significance sets are empty -> Jaccard == 1.0.
        null_p = [0.40, 0.55, 0.70, 0.85]
        null_q = audit_mod.benjamini_hochberg(null_p)
        null_rows = [
            {
                "feature_id": f"cg_null_{idx}",
                "effect": 0.05 * (idx - 1),
                "ordinary_se": 0.25,
                "moderated_se": 0.22,
                "df_total": 20.0,
                "p_value": p_val,
                "q_bh": q_val,
            }
            for idx, (p_val, q_val) in enumerate(zip(null_p, null_q, strict=True))
        ]
        null_res = audit_mod.audit_backend_parity(
            null_rows,
            null_rows,
            reference_metadata=_make_metadata("reference"),
            candidate_metadata=_make_metadata("candidate"),
        )
        self.assertEqual(null_res["disposition"], "parity_qualified")
        assert null_res["bh_concordance"] is not None
        self.assertEqual(null_res["bh_concordance"]["union_count"], 0)
        self.assertEqual(null_res["bh_concordance"]["jaccard"], 1.0)

    def test_universe_mismatch_variants(self) -> None:
        rows = _make_valid_rows()
        ref_meta = _make_metadata("reference")
        cand_meta = _make_metadata("candidate")

        # Missing feature only
        res_missing = audit_mod.audit_backend_parity(
            rows,
            rows[:-1],
            reference_metadata=ref_meta,
            candidate_metadata=cand_meta,
        )
        self.assertEqual(res_missing["disposition"], "held_universe_mismatch")
        self.assertEqual(res_missing["universe_audit"]["missing_in_candidate"], ["cg_004"])
        self.assertEqual(res_missing["universe_audit"]["extra_in_candidate"], [])
        self.assertIsNone(res_missing["metric_summaries"])
        self.assertFalse(res_missing["candidate_admitted"])

        # Extra feature only
        extra_row = copy.deepcopy(rows[0])
        extra_row["feature_id"] = "cg_999"
        res_extra = audit_mod.audit_backend_parity(
            rows,
            [*rows, extra_row],
            reference_metadata=ref_meta,
            candidate_metadata=cand_meta,
        )
        self.assertEqual(res_extra["disposition"], "held_universe_mismatch")
        self.assertEqual(res_extra["universe_audit"]["missing_in_candidate"], [])
        self.assertEqual(res_extra["universe_audit"]["extra_in_candidate"], ["cg_999"])
        self.assertFalse(res_extra["fallback_to_candidate_permitted"])

    def test_held_tolerance_exceeded_all_failure_channels(self) -> None:
        rows = _make_valid_rows()
        ref_meta = _make_metadata("reference")
        cand_meta = _make_metadata("candidate")

        # Chunk-local BH mismatch (q_bh inconsistent with candidate p_values)
        bad_bh = copy.deepcopy(rows)
        bad_bh[2]["q_bh"] = 0.01  # disagrees with full-family BH and also flips significance
        res_bh = audit_mod.audit_backend_parity(
            rows,
            bad_bh,
            reference_metadata=ref_meta,
            candidate_metadata=cand_meta,
        )
        self.assertEqual(res_bh["disposition"], "held_tolerance_exceeded")
        assert res_bh["bh_concordance"] is not None
        self.assertFalse(res_bh["bh_concordance"]["global_bh_consistency_passed"])
        self.assertTrue(any("BH significance-set" in r for r in res_bh["blocking_reasons"]))
        self.assertTrue(any("global BH consistency" in r for r in res_bh["blocking_reasons"]))

        # Sign flip and inverted effect ranks
        sign_flip = copy.deepcopy(rows)
        sign_flip[0]["effect"] = -float(rows[0]["effect"])
        sign_flip[1]["effect"] = -float(rows[1]["effect"])
        res_sign = audit_mod.audit_backend_parity(
            rows,
            sign_flip,
            reference_metadata=ref_meta,
            candidate_metadata=cand_meta,
        )
        self.assertEqual(res_sign["disposition"], "held_tolerance_exceeded")
        assert res_sign["rank_and_sign_concordance"] is not None
        self.assertEqual(res_sign["rank_and_sign_concordance"]["sign_mismatch_count"], 2)
        self.assertFalse(res_sign["rank_and_sign_concordance"]["spearman_effect_passed"])
        self.assertFalse(res_sign["rank_and_sign_concordance"]["sign_concordance_passed"])

        # Constant p_values -> undefined Spearman (None) fails closed
        const_rows = copy.deepcopy(rows)
        for item in const_rows:
            item["p_value"] = 0.25
            item["q_bh"] = 0.25
        res_const = audit_mod.audit_backend_parity(
            const_rows,
            const_rows,
            reference_metadata=ref_meta,
            candidate_metadata=cand_meta,
        )
        self.assertEqual(res_const["disposition"], "held_tolerance_exceeded")
        assert res_const["rank_and_sign_concordance"] is not None
        self.assertIsNone(res_const["rank_and_sign_concordance"]["spearman_p_value"])
        self.assertFalse(res_const["rank_and_sign_concordance"]["spearman_p_passed"])

    def test_held_fdr_boundary_discordance_gained_and_lost(self) -> None:
        # 5 features: feature 0 has q_bh = 0.0499998 (p = 0.0499998 / 5 = 0.00999996)
        p_ref = [0.00999996, 0.20, 0.40, 0.60, 0.80]
        q_ref = audit_mod.benjamini_hochberg(p_ref)
        ref_rows = [
            {
                "feature_id": f"cg_b_{idx}",
                "effect": 0.5 - 0.1 * idx,
                "ordinary_se": 0.2,
                "moderated_se": 0.19,
                "df_total": 20.0,
                "p_value": p_val,
                "q_bh": q_val,
            }
            for idx, (p_val, q_val) in enumerate(zip(p_ref, q_ref, strict=True))
        ]
        # Push p_cand[0] up by 8e-8 -> q_cand[0] = 0.0500002 (within tol, crosses alpha=0.05)
        p_cand = [0.01000004, 0.20, 0.40, 0.60, 0.80]
        q_cand = audit_mod.benjamini_hochberg(p_cand)
        cand_rows = copy.deepcopy(ref_rows)
        for idx, (p_val, q_val) in enumerate(zip(p_cand, q_cand, strict=True)):
            cand_rows[idx]["p_value"] = p_val
            cand_rows[idx]["q_bh"] = q_val

        res_lost = audit_mod.audit_backend_parity(
            ref_rows,
            cand_rows,
            reference_metadata=_make_metadata("reference"),
            candidate_metadata=_make_metadata("candidate"),
        )
        self.assertEqual(res_lost["disposition"], "held_fdr_boundary_discordance")
        self.assertFalse(res_lost["candidate_admitted"])
        assert res_lost["bh_concordance"] is not None
        self.assertEqual(res_lost["bh_concordance"]["lost_in_candidate"], ["cg_b_0"])
        self.assertEqual(res_lost["bh_concordance"]["gained_in_candidate"], [])

        # Reverse direction: gained in candidate
        res_gained = audit_mod.audit_backend_parity(
            cand_rows,
            ref_rows,
            reference_metadata=_make_metadata("reference"),
            candidate_metadata=_make_metadata("candidate"),
        )
        self.assertEqual(res_gained["disposition"], "held_fdr_boundary_discordance")
        assert res_gained["bh_concordance"] is not None
        self.assertEqual(res_gained["bh_concordance"]["gained_in_candidate"], ["cg_b_0"])
        self.assertEqual(res_gained["bh_concordance"]["lost_in_candidate"], [])

    def test_held_fdr_boundary_discordance_within_bh_tolerance(self) -> None:
        ref_rows: list[dict[str, object]] = [
            {
                "feature_id": "cg_edge_0",
                "effect": 0.42,
                "ordinary_se": 0.20,
                "moderated_se": 0.19,
                "df_total": 20.0,
                "p_value": 0.0249999999,
                "q_bh": 0.0499999998,
            },
            {
                "feature_id": "cg_edge_1",
                "effect": 0.05,
                "ordinary_se": 0.20,
                "moderated_se": 0.19,
                "df_total": 20.0,
                "p_value": 0.8,
                "q_bh": 0.8,
            },
        ]
        # Recomputed candidate q_bh[0] is 0.0500000002 (> alpha=0.05), while exported q_bh[0]
        # is 0.0499999999 (<= alpha=0.05) within max_bh_internal_abs_diff (3e-10 <= 1e-9).
        cand_rows = copy.deepcopy(ref_rows)
        cand_rows[0]["p_value"] = 0.0250000001
        cand_rows[0]["q_bh"] = 0.0499999999

        ref_meta = _make_metadata("reference")
        cand_meta = _make_metadata("candidate")

        res = audit_mod.audit_backend_parity(
            ref_rows,
            cand_rows,
            reference_metadata=ref_meta,
            candidate_metadata=cand_meta,
        )
        self.assertEqual(res["disposition"], "held_fdr_boundary_discordance")
        self.assertFalse(res["candidate_admitted"])
        self.assertFalse(res["fallback_to_candidate_permitted"])
        assert res["bh_concordance"] is not None
        bh = res["bh_concordance"]
        self.assertTrue(bh["global_bh_consistency_passed"])
        self.assertTrue(bh["exported_significance_concordance_passed"])
        self.assertEqual(bh["mismatch_count"], 0)
        self.assertEqual(bh["jaccard"], 1.0)
        self.assertFalse(bh["recomputed_significance_concordance_passed"])
        self.assertEqual(bh["recomputed_mismatch_count"], 1)
        self.assertEqual(bh["recomputed_jaccard"], 0.0)
        self.assertEqual(bh["recomputed_gained_in_candidate"], [])
        self.assertEqual(bh["recomputed_lost_in_candidate"], ["cg_edge_0"])
        self.assertFalse(bh["exported_vs_recomputed_classification_consistent"])
        self.assertEqual(bh["reference_exported_vs_recomputed_mismatch_features"], [])
        self.assertEqual(bh["candidate_exported_vs_recomputed_mismatch_features"], ["cg_edge_0"])
        self.assertFalse(bh["significance_concordance_passed"])
        self.assertTrue(any("recomputed significance-set" in r for r in res["blocking_reasons"]))
        self.assertTrue(any("exported-versus-recomputed" in r for r in res["blocking_reasons"]))

        # Symmetric case: reference exported q_bh crosses alpha within BH tolerance.
        res_sym = audit_mod.audit_backend_parity(
            cand_rows,
            ref_rows,
            reference_metadata=ref_meta,
            candidate_metadata=cand_meta,
        )
        self.assertEqual(res_sym["disposition"], "held_fdr_boundary_discordance")
        assert res_sym["bh_concordance"] is not None
        self.assertEqual(res_sym["bh_concordance"]["recomputed_gained_in_candidate"], ["cg_edge_0"])
        self.assertEqual(
            res_sym["bh_concordance"]["reference_exported_vs_recomputed_mismatch_features"],
            ["cg_edge_0"],
        )

        # Paired same-direction boundary error: both exported and recomputed sets agree
        # across backends, yet exported q_bh contradicts recomputed classification at alpha.
        res_both = audit_mod.audit_backend_parity(
            cand_rows,
            cand_rows,
            reference_metadata=ref_meta,
            candidate_metadata=cand_meta,
        )
        self.assertEqual(res_both["disposition"], "held_fdr_boundary_discordance")
        assert res_both["bh_concordance"] is not None
        self.assertTrue(res_both["bh_concordance"]["exported_significance_concordance_passed"])
        self.assertTrue(res_both["bh_concordance"]["recomputed_significance_concordance_passed"])
        self.assertFalse(
            res_both["bh_concordance"]["exported_vs_recomputed_classification_consistent"]
        )
        self.assertFalse(res_both["bh_concordance"]["significance_concordance_passed"])


class TestQualificationSuiteAndCLI(unittest.TestCase):
    def test_deterministic_qualification_suite(self) -> None:
        s1 = audit_mod.run_qualification_suite(seed=20261215)
        s2 = audit_mod.run_qualification_suite(seed=20261215)
        self.assertEqual(s1, s2)
        self.assertTrue(s1["all_checks_passed"])
        self.assertFalse(s1["promotes_t07_results"])
        self.assertFalse(s1["admits_real_cohorts"])
        self.assertEqual(len(s1["scenarios"]), 4)
        dispositions = {item["observed_disposition"] for item in s1["scenarios"].values()}
        self.assertEqual(
            dispositions,
            {
                "parity_qualified",
                "held_tolerance_exceeded",
                "held_fdr_boundary_discordance",
                "held_universe_mismatch",
            },
        )

    def test_cli_artifact_writing_overwrite_refusal_and_md013(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "t07-parity-out"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = audit_mod.main(["--out-dir", str(out_dir), "--seed", "20261215"])
            self.assertEqual(rc, 0)
            receipt = json.loads(buf.getvalue())
            self.assertTrue(receipt["all_checks_passed"])
            self.assertFalse(receipt["promotes_t07_results"])
            self.assertFalse(receipt["admits_real_cohorts"])

            for fname, expected_sha in receipt["artifact_sha256"].items():
                path = out_dir / fname
                self.assertTrue(path.is_file())
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected_sha)

            # Verify MD013 <= 80 chars on every line of generated README.md
            readme_lines = (out_dir / "README.md").read_text(encoding="utf-8").splitlines()
            for line_no, line in enumerate(readme_lines, 1):
                self.assertLessEqual(
                    len(line),
                    80,
                    f"README line {line_no} exceeds 80 chars: {line!r}",
                )

            # Overwrite refusal on existing directory
            with self.assertRaises(FileExistsError):
                audit_mod.write_qualification_artifacts(out_dir, seed=20261215)

            # Overwrite refusal on symlink target
            symlink_dir = Path(tmp) / "t07-symlink"
            symlink_dir.symlink_to(out_dir)
            with self.assertRaises(FileExistsError):
                audit_mod.write_qualification_artifacts(symlink_dir, seed=20261215)

            # Failed qualification suite raises RuntimeError without creating out_dir
            failed_dir = Path(tmp) / "t07-failed"
            fake_suite = audit_mod.run_qualification_suite(seed=20261215)
            fake_suite["all_checks_passed"] = False
            with mock.patch.object(audit_mod, "run_qualification_suite", return_value=fake_suite):
                with self.assertRaises(RuntimeError):
                    audit_mod.write_qualification_artifacts(failed_dir, seed=20261215)
            self.assertFalse(failed_dir.exists())

    def test_committed_artifacts_match_deterministic_generation(self) -> None:
        committed_dir = audit_mod.ROOT / audit_mod.OUT_DIR_DEFAULT
        self.assertTrue(committed_dir.is_dir())
        with tempfile.TemporaryDirectory() as tmp:
            fresh_dir = Path(tmp) / "fresh"
            receipt = audit_mod.write_qualification_artifacts(
                fresh_dir,
                seed=audit_mod.QUALIFICATION_SEED,
            )
            for fname, fresh_sha in receipt["artifact_sha256"].items():
                committed_path = committed_dir / fname
                self.assertTrue(committed_path.is_file(), f"Missing committed artifact: {fname}")
                committed_sha = hashlib.sha256(committed_path.read_bytes()).hexdigest()
                self.assertEqual(committed_sha, fresh_sha, f"Artifact drift detected in {fname}")


if __name__ == "__main__":
    unittest.main()
