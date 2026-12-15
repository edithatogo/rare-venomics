"""Offline unit tests for T05 regulatory-model and structural-domain evaluation."""

from __future__ import annotations

import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import cast
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t05_regulatory_structure_eval as t05


def _make_reg_record(
    locus_id: str,
    gene_symbol: str,
    *,
    gc_bin: str = "mid_gc",
    tss_distance_bin: str = "promoter_proximal",
    predicted_regulatory_effect: float = 0.5,
    observed_expression_log2fc: float = 0.5,
    pairing_evidence_level: t05.PairingEvidenceLevel = "verified_participant",
) -> t05.RegulatoryRecord:
    return {
        "locus_id": locus_id,
        "gene_symbol": gene_symbol,
        "gc_bin": gc_bin,
        "tss_distance_bin": tss_distance_bin,
        "predicted_regulatory_effect": predicted_regulatory_effect,
        "observed_expression_log2fc": observed_expression_log2fc,
        "pairing_evidence_level": pairing_evidence_level,
    }


def _make_struct_annotation(
    gene_symbol: str,
    paralog_cluster_id: str,
    domain_ids: list[str],
    *,
    structure_source: t05.StructureSource = "experimental_pdb",
) -> t05.GeneStructureAnnotation:
    return {
        "gene_symbol": gene_symbol,
        "paralog_cluster_id": paralog_cluster_id,
        "domain_ids": domain_ids,
        "structure_source": structure_source,
    }


class T05RegulatoryValidationTests(unittest.TestCase):
    def test_valid_pairing_dispositions_and_unverified_hold(self) -> None:
        verified = [
            _make_reg_record("L1", "G1", pairing_evidence_level="verified_participant"),
            _make_reg_record("L2", "G2", pairing_evidence_level="verified_participant"),
        ]
        res_verified = t05.validate_regulatory_records(verified)
        self.assertTrue(res_verified["participant_level_inference_admitted"])
        self.assertEqual(res_verified["disposition"], "verified_participant_admitted")
        self.assertEqual(len(res_verified["admitted_records"]), 2)

        disease_only = [
            _make_reg_record("L3", "G3", pairing_evidence_level="disease_level_only"),
        ]
        res_disease = t05.validate_regulatory_records(disease_only)
        self.assertFalse(res_disease["participant_level_inference_admitted"])
        self.assertEqual(res_disease["disposition"], "disease_level_only_admitted")

        mixed = [
            _make_reg_record("L4", "G4", pairing_evidence_level="verified_participant"),
            _make_reg_record("L5", "G5", pairing_evidence_level="disease_level_only"),
        ]
        res_mixed = t05.validate_regulatory_records(mixed)
        self.assertFalse(res_mixed["participant_level_inference_admitted"])
        self.assertEqual(res_mixed["disposition"], "mixed_verified_and_disease_level_restricted")

        with_unverified = [
            _make_reg_record("L6", "G6", pairing_evidence_level="verified_participant"),
            _make_reg_record("L7", "G7", pairing_evidence_level="unverified_label_match"),
        ]
        with self.assertRaisesRegex(t05.FalsePairingError, "false pairing rejected"):
            t05.validate_regulatory_records(with_unverified)

        res_held = t05.validate_regulatory_records(
            with_unverified, reject_unverified_label_match=False
        )
        self.assertFalse(res_held["participant_level_inference_admitted"])
        self.assertEqual(res_held["disposition"], "held_unverified_label_match_excluded")
        self.assertEqual(len(res_held["admitted_records"]), 1)
        self.assertEqual(len(res_held["held_unverified_records"]), 1)

        all_unverified = [
            _make_reg_record("L8", "G8", pairing_evidence_level="unverified_label_match"),
        ]
        res_blocked = t05.validate_regulatory_records(
            all_unverified, reject_unverified_label_match=False
        )
        self.assertEqual(res_blocked["disposition"], "blocked_unverified_pairing")
        self.assertEqual(len(res_blocked["admitted_records"]), 0)
        self.assertFalse(res_blocked["participant_level_inference_admitted"])

    def test_fail_closed_validation_rejects_bad_inputs(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least one"):
            t05.validate_regulatory_records([])

        dup = [_make_reg_record("DUP1", "G1"), _make_reg_record("DUP1", "G2")]
        with self.assertRaisesRegex(ValueError, "Duplicate locus_id"):
            t05.validate_regulatory_records(dup)

        with self.assertRaisesRegex(ValueError, "non-empty string"):
            t05.validate_regulatory_records([_make_reg_record("   ", "G1")])

        for bad_val in (math.nan, math.inf, -math.inf):
            with self.assertRaisesRegex(ValueError, "must be finite"):
                t05.validate_regulatory_records(
                    [_make_reg_record("L1", "G1", predicted_regulatory_effect=bad_val)]
                )

        bad_bool = cast(t05.RegulatoryRecord, dict(_make_reg_record("L1", "G1")))
        bad_bool["predicted_regulatory_effect"] = cast(float, True)
        with self.assertRaisesRegex(ValueError, "finite real number"):
            t05.validate_regulatory_records([bad_bool])

        bad_str_num = cast(t05.RegulatoryRecord, dict(_make_reg_record("L1", "G1")))
        bad_str_num["observed_expression_log2fc"] = cast(float, "1.5")
        with self.assertRaisesRegex(ValueError, "finite real number"):
            t05.validate_regulatory_records([bad_str_num])

        bad_level = cast(t05.RegulatoryRecord, dict(_make_reg_record("L1", "G1")))
        bad_level["pairing_evidence_level"] = cast(t05.PairingEvidenceLevel, "guessed_pair")
        with self.assertRaisesRegex(ValueError, "pairing_evidence_level"):
            t05.validate_regulatory_records([bad_level])


class T05GroupedCvAndMatchedNullTests(unittest.TestCase):
    def test_grouped_gene_folds_zero_leakage_and_leakage_guard(self) -> None:
        records = [_make_reg_record(f"G{g}_L{k}", f"GENE_{g}") for g in range(6) for k in range(3)]
        folds = t05.make_grouped_gene_folds(records, n_splits=3)
        self.assertEqual(len(folds), 3)
        for fold in folds:
            self.assertEqual(set(fold["train_genes"]) & set(fold["test_genes"]), set())

        with self.assertRaisesRegex(ValueError, "at least 2"):
            t05.make_grouped_gene_folds(records, n_splits=1)

        with self.assertRaisesRegex(ValueError, "distinct genes"):
            t05.make_grouped_gene_folds(records[:6], n_splits=3)

        with self.assertRaisesRegex(t05.GeneLeakageError, "at least one fold"):
            t05.assert_no_gene_leakage(records, [])

        empty_fold: t05.GeneFoldSplit = {
            "fold_index": 0,
            "train_indices": [],
            "test_indices": [0],
            "train_genes": [],
            "test_genes": ["GENE_0"],
        }
        with self.assertRaisesRegex(t05.GeneLeakageError, "empty train or test"):
            t05.assert_no_gene_leakage(records, [empty_fold])

        shared_idx_fold: t05.GeneFoldSplit = {
            "fold_index": 0,
            "train_indices": [0, 1],
            "test_indices": [1, 2],
            "train_genes": ["GENE_0"],
            "test_genes": ["GENE_0"],
        }
        with self.assertRaisesRegex(t05.GeneLeakageError, "shares sample indices"):
            t05.assert_no_gene_leakage(records, [shared_idx_fold])

        leaked_gene_folds: list[t05.GeneFoldSplit] = [
            {
                "fold_index": 0,
                "train_indices": [0, 3, 4, 5],
                "test_indices": [1, 2],
                "train_genes": ["GENE_0", "GENE_1"],
                "test_genes": ["GENE_0"],
            },
            {
                "fold_index": 1,
                "train_indices": [1, 2],
                "test_indices": [0, 3, 4, 5],
                "train_genes": ["GENE_0"],
                "test_genes": ["GENE_0", "GENE_1"],
            },
        ]
        with self.assertRaisesRegex(t05.GeneLeakageError, "leaks genes"):
            t05.assert_no_gene_leakage(records[:6], leaked_gene_folds)

        incomplete_folds: list[t05.GeneFoldSplit] = [
            {
                "fold_index": 0,
                "train_indices": [3, 4, 5],
                "test_indices": [0, 1],
                "train_genes": ["GENE_1"],
                "test_genes": ["GENE_0"],
            }
        ]
        with self.assertRaisesRegex(t05.GeneLeakageError, "exactly once"):
            t05.assert_no_gene_leakage(records[:6], incomplete_folds)

    def test_matched_null_fallback_hierarchy_exact_gc_and_global(self) -> None:
        records = [
            # Shared exact strata across multiple genes
            _make_reg_record(
                "L0",
                "G0",
                gc_bin="low_gc",
                tss_distance_bin="proximal",
                predicted_regulatory_effect=-1.0,
                observed_expression_log2fc=-1.0,
            ),
            _make_reg_record(
                "L1",
                "G1",
                gc_bin="low_gc",
                tss_distance_bin="proximal",
                predicted_regulatory_effect=-0.9,
                observed_expression_log2fc=-1.1,
            ),
            _make_reg_record(
                "L2",
                "G2",
                gc_bin="mid_gc",
                tss_distance_bin="proximal",
                predicted_regulatory_effect=0.1,
                observed_expression_log2fc=0.2,
            ),
            _make_reg_record(
                "L3",
                "G3",
                gc_bin="mid_gc",
                tss_distance_bin="proximal",
                predicted_regulatory_effect=0.2,
                observed_expression_log2fc=0.3,
            ),
            # Unique (low_gc, rare_tss) in G4 -> falls back to low_gc mean
            _make_reg_record(
                "L4",
                "G4",
                gc_bin="low_gc",
                tss_distance_bin="rare_tss",
                predicted_regulatory_effect=-0.8,
                observed_expression_log2fc=-0.9,
            ),
            # Unique gc_bin (ultra_gc, distal) in G5 -> falls back to global mean
            _make_reg_record(
                "L5",
                "G5",
                gc_bin="ultra_gc",
                tss_distance_bin="distal",
                predicted_regulatory_effect=1.4,
                observed_expression_log2fc=1.5,
            ),
        ]
        result = t05.evaluate_regulatory_model_vs_matched_null(records, n_splits=3)
        self.assertEqual(result["status"], "evaluated")
        self.assertTrue(result["leakage_verified_zero"])
        fallbacks = result["matched_null_fallbacks"]
        self.assertGreater(fallbacks["exact_context"], 0)
        self.assertEqual(fallbacks["gc_bin_fallback"], 1)
        self.assertEqual(fallbacks["global_mean_fallback"], 1)
        self.assertEqual(
            fallbacks["exact_context"]
            + fallbacks["gc_bin_fallback"]
            + fallbacks["global_mean_fallback"],
            len(records),
        )

    def test_constant_values_ties_and_blocked_unverified_cohort(self) -> None:
        # Constant observed expression and single-element fold check
        const_records = [
            _make_reg_record(
                f"C{idx}",
                f"CG_{idx}",
                predicted_regulatory_effect=0.5,
                observed_expression_log2fc=1.0,
            )
            for idx in range(4)
        ]
        res_const = t05.evaluate_regulatory_model_vs_matched_null(const_records, n_splits=4)
        self.assertIsNone(res_const["r_squared"])
        self.assertIsNone(res_const["pearson_r"])
        self.assertIsNone(res_const["spearman_rho"])
        self.assertIsNone(res_const["relative_rmse_improvement_vs_matched_null"])
        self.assertFalse(res_const["adds_value_over_matched_null"])

        # Tie-aware Spearman rank correlation analytical check
        rho = t05._compute_spearman_rho([1.0, 2.0, 2.0, 4.0], [10.0, 20.0, 20.0, 40.0])
        self.assertIsNotNone(rho)
        assert rho is not None
        self.assertAlmostEqual(rho, 1.0, places=12)
        self.assertIsNone(t05._compute_spearman_rho([1.0], [1.0]))
        self.assertIsNone(t05._compute_pearson_r([1.0], [2.0]))

        # Negative thresholds rejected
        with self.assertRaisesRegex(ValueError, "must be >= 0"):
            t05.evaluate_regulatory_model_vs_matched_null(
                const_records, min_relative_rmse_improvement=-0.01
            )

        # All-unverified cohort held cleanly without running CV
        unverified = [
            _make_reg_record(
                f"U{idx}", f"UG_{idx}", pairing_evidence_level="unverified_label_match"
            )
            for idx in range(4)
        ]
        res_blocked = t05.evaluate_regulatory_model_vs_matched_null(
            unverified, reject_unverified_label_match=False
        )
        self.assertEqual(res_blocked["status"], "blocked_unverified_pairing")
        self.assertFalse(res_blocked["adds_value_over_matched_null"])
        self.assertFalse(res_blocked["participant_level_inference_admitted"])
        self.assertEqual(res_blocked["n_held_unverified"], 4)
        self.assertEqual(res_blocked["arms"], {})

    def test_gc_confounded_null_trap_and_true_signal_via_suite(self) -> None:
        suite = t05.run_qualification_suite(seed=20261215)
        reg_sig = suite["regulatory_scenarios"]["regulatory_true_signal_beats_matched_null"]
        reg_conf = suite["regulatory_scenarios"]["regulatory_gc_confounded_null_trap"]

        self.assertTrue(reg_sig["adds_value_over_matched_null"])
        assert reg_sig["delta_rmse_vs_matched_null"] is not None
        self.assertLess(reg_sig["delta_rmse_vs_matched_null"], 0.0)
        assert reg_sig["spearman_rho"] is not None
        self.assertGreater(reg_sig["spearman_rho"], 0.8)

        # Confounded model beats global null but does NOT add value over matched null
        assert reg_conf["delta_rmse_vs_global_null"] is not None
        self.assertLess(reg_conf["delta_rmse_vs_global_null"], 0.0)
        self.assertFalse(reg_conf["adds_value_over_matched_null"])
        self.assertFalse(reg_conf["participant_level_inference_admitted"])


class T05StructureEnrichmentTests(unittest.TestCase):
    def test_hypergeometric_and_bh_exact_math(self) -> None:
        # Exact manual calculation: N=20, K=5, n=4, k=3
        expected_p = (
            math.comb(5, 3) * math.comb(15, 1) + math.comb(5, 4) * math.comb(15, 0)
        ) / math.comb(20, 4)
        computed_p = t05.hypergeometric_one_sided_p(20, 5, 4, 3)
        self.assertAlmostEqual(computed_p, expected_p, places=12)
        self.assertEqual(t05.hypergeometric_one_sided_p(20, 5, 4, 0), 1.0)

        with self.assertRaisesRegex(ValueError, "population_size"):
            t05.hypergeometric_one_sided_p(0, 0, 0, 0)
        with self.assertRaisesRegex(ValueError, "population_successes"):
            t05.hypergeometric_one_sided_p(10, 12, 2, 1)
        with self.assertRaisesRegex(ValueError, "sample_size"):
            t05.hypergeometric_one_sided_p(10, 5, 12, 1)
        with self.assertRaisesRegex(ValueError, "outside valid hypergeometric"):
            t05.hypergeometric_one_sided_p(10, 5, 4, 5)

        # BH step-up with monotonicity clamping
        q_vals = t05.benjamini_hochberg_adjust([0.01, 0.04, 0.03, 0.50])
        self.assertAlmostEqual(q_vals[0], 0.04, places=12)
        self.assertAlmostEqual(q_vals[2], 0.04 * 4 / 3, places=12)
        self.assertAlmostEqual(q_vals[1], 0.04 * 4 / 3, places=12)
        self.assertAlmostEqual(q_vals[3], 0.50, places=12)

        with self.assertRaisesRegex(ValueError, "non-empty"):
            t05.benjamini_hochberg_adjust([])
        with self.assertRaisesRegex(ValueError, r"\[0, 1\]"):
            t05.benjamini_hochberg_adjust([-0.01, 0.2])
        with self.assertRaisesRegex(ValueError, r"\[0, 1\]"):
            t05.benjamini_hochberg_adjust([0.1, 1.01])

    def test_cluster_independence_guard_boundaries(self) -> None:
        empty_res = t05.gene_cluster_independence_guard({})
        self.assertTrue(empty_res["passed"])
        self.assertEqual(empty_res["status"], "no_hits")

        single_res = t05.gene_cluster_independence_guard({"G1": "C1"})
        self.assertTrue(single_res["passed"])
        self.assertEqual(single_res["status"], "independent_clusters")

        # Exactly at 0.50 threshold passes (strict > check)
        boundary_res = t05.gene_cluster_independence_guard(
            {"G1": "C1", "G2": "C1", "G3": "C2", "G4": "C3"},
            max_single_cluster_fraction=0.50,
        )
        self.assertTrue(boundary_res["passed"])
        self.assertAlmostEqual(boundary_res["max_cluster_fraction"], 0.50)

        # Exceeding 0.50 triggers held_clustered_paralogs
        collapsed_res = t05.gene_cluster_independence_guard(
            {"G1": "C1", "G2": "C1", "G3": "C1", "G4": "C2"},
            max_single_cluster_fraction=0.50,
        )
        self.assertFalse(collapsed_res["passed"])
        self.assertEqual(collapsed_res["status"], "held_clustered_paralogs")
        self.assertEqual(collapsed_res["dominant_cluster_id"], "C1")

        with self.assertRaisesRegex(ValueError, r"\(0, 1\]"):
            t05.gene_cluster_independence_guard({"G1": "C1"}, max_single_cluster_fraction=0.0)

    def test_enrichment_admitted_held_domain_level_and_null(self) -> None:
        # Build background with 30 genes:
        # 4 tandem paralogs in CL_TANDEM sharing DOM_TANDEM, plus 26 independent genes
        bg: list[t05.GeneStructureAnnotation] = [
            _make_struct_annotation(
                f"T_{idx}", "CL_TANDEM", ["DOM_TANDEM"], structure_source="unassigned"
            )
            for idx in range(4)
        ]
        for idx in range(26):
            doms = ["DOM_BG_A"] if idx < 13 else ["DOM_BG_B"]
            bg.append(
                _make_struct_annotation(
                    f"B_{idx}", f"CL_BG_{idx}", doms, structure_source="experimental_pdb"
                )
            )

        # Candidate set has 4 tandem + 6 diverse -> candidate max_cluster_fraction = 0.40 <= 0.50,
        # so candidate guard PASSES, yet DOM_TANDEM hits are 4/4 in CL_TANDEM -> held at domain!
        candidates_domain_collapse = [f"T_{idx}" for idx in range(4)] + [
            f"B_{idx}" for idx in range(6)
        ]
        res_dom_hold = t05.evaluate_structure_domain_enrichment(
            bg, candidates_domain_collapse, max_single_cluster_fraction=0.50
        )
        self.assertTrue(res_dom_hold["cluster_guard"]["passed"])
        self.assertEqual(res_dom_hold["status"], "held_clustered_paralogs")
        self.assertFalse(res_dom_hold["enrichment_admitted"])
        self.assertEqual(res_dom_hold["bh_summary"]["family_size"], 3)
        self.assertEqual(len(res_dom_hold["domain_results"]), 3)
        dom_tandem_row = next(
            row for row in res_dom_hold["domain_results"] if row["domain_id"] == "DOM_TANDEM"
        )
        self.assertTrue(dom_tandem_row["significant_bh"])
        self.assertIsNone(dom_tandem_row["odds_ratio"])
        self.assertFalse(dom_tandem_row["hit_cluster_guard"]["passed"])
        self.assertFalse(dom_tandem_row["admitted"])

        # Null enrichment case: balanced sample from DOM_BG_A and DOM_BG_B
        candidates_null = ["B_0", "B_1", "B_13", "B_14"]
        res_null = t05.evaluate_structure_domain_enrichment(bg, candidates_null)
        self.assertEqual(res_null["status"], "no_significant_enrichment")
        self.assertFalse(res_null["enrichment_admitted"])
        self.assertEqual(res_null["bh_summary"]["bh_significant_count"], 0)

    def test_enrichment_fail_closed_validation_errors(self) -> None:
        valid_bg = [
            _make_struct_annotation("G1", "C1", ["D1"]),
            _make_struct_annotation("G2", "C2", ["D2"]),
        ]
        with self.assertRaisesRegex(ValueError, "fdr_alpha"):
            t05.evaluate_structure_domain_enrichment(valid_bg, ["G1"], fdr_alpha=1.0)
        with self.assertRaisesRegex(ValueError, "max_single_cluster_fraction"):
            t05.evaluate_structure_domain_enrichment(
                valid_bg, ["G1"], max_single_cluster_fraction=1.5
            )
        with self.assertRaisesRegex(ValueError, "background_annotations must be non-empty"):
            t05.evaluate_structure_domain_enrichment([], ["G1"])
        with self.assertRaisesRegex(ValueError, "candidate_genes must be non-empty"):
            t05.evaluate_structure_domain_enrichment(valid_bg, [])
        with self.assertRaisesRegex(ValueError, "Duplicate gene_symbol"):
            t05.evaluate_structure_domain_enrichment([valid_bg[0], valid_bg[0]], ["G1"])

        bad_source = cast(t05.GeneStructureAnnotation, dict(valid_bg[0]))
        bad_source["structure_source"] = cast(t05.StructureSource, "predicted_toxin")
        with self.assertRaisesRegex(ValueError, "structure_source"):
            t05.evaluate_structure_domain_enrichment([bad_source], ["G1"])

        no_domains = [_make_struct_annotation("G1", "C1", [])]
        with self.assertRaisesRegex(ValueError, "at least one structural domain"):
            t05.evaluate_structure_domain_enrichment(no_domains, ["G1"])

        with self.assertRaisesRegex(ValueError, "Duplicate candidate gene"):
            t05.evaluate_structure_domain_enrichment(valid_bg, ["G1", "G1"])
        with self.assertRaisesRegex(ValueError, "not found in background"):
            t05.evaluate_structure_domain_enrichment(valid_bg, ["MISSING_GENE"])


class T05SuiteAndCliTests(unittest.TestCase):
    def test_suite_determinism_governance_flags_and_cli_overwrite_refusal(self) -> None:
        suite_a = t05.run_qualification_suite(seed=20261215)
        suite_b = t05.run_qualification_suite(seed=20261215)
        self.assertEqual(suite_a, suite_b)
        self.assertTrue(suite_a["all_checks_passed"])
        self.assertFalse(suite_a["promotes_t05_results"])
        self.assertFalse(suite_a["admits_real_cohorts"])
        self.assertEqual(
            suite_a["milestones"],
            ["T05.regulatory_model_eval", "T05.structure_context"],
        )

        with tempfile.TemporaryDirectory(prefix="t05-reg-struct-a-") as tmp_a:
            out_a = Path(tmp_a) / "bundle"
            buf_a = io.StringIO()
            with redirect_stdout(buf_a):
                code_a = t05.main(["--out-dir", str(out_a), "--seed", "20261215"])
            self.assertEqual(code_a, 0)
            receipt_a = json.loads(buf_a.getvalue())
            self.assertFalse(receipt_a["promotes_t05_results"])
            self.assertFalse(receipt_a["admits_real_cohorts"])
            self.assertTrue(receipt_a["all_checks_passed"])

            expected_files = {
                "t05-regulatory-structure-qualification.json",
                "method-spec.json",
                "README.md",
            }
            self.assertEqual({p.name for p in out_a.iterdir()}, expected_files)

            # Verify MD013 prose line length <= 80 on README.md
            readme_text = (out_a / "README.md").read_text(encoding="utf-8")
            for line in readme_text.splitlines():
                if not line.lstrip().startswith("|"):
                    self.assertLessEqual(len(line), 80, msg=f"MD013 line too long: {line!r}")

            # Strict overwrite refusal on existing directory
            with self.assertRaises(FileExistsError):
                t05.write_qualification_artifacts(out_a, seed=20261215)

            # Determinism across independent output directories
            with tempfile.TemporaryDirectory(prefix="t05-reg-struct-b-") as tmp_b:
                out_b = Path(tmp_b) / "bundle"
                receipt_b = t05.write_qualification_artifacts(out_b, seed=20261215)
                self.assertEqual(receipt_a["artifact_sha256"], receipt_b["artifact_sha256"])

    def test_write_artifacts_raises_if_qualification_check_fails(self) -> None:
        failing_suite = t05.run_qualification_suite(seed=20261215)
        failing_suite["all_checks_passed"] = False
        with (
            tempfile.TemporaryDirectory(prefix="t05-reg-struct-fail-") as tmp_dir,
            patch.object(t05, "run_qualification_suite", return_value=failing_suite),
            self.assertRaisesRegex(RuntimeError, "qualification checks failed"),
        ):
            t05.write_qualification_artifacts(Path(tmp_dir) / "bundle")


if __name__ == "__main__":
    unittest.main()
