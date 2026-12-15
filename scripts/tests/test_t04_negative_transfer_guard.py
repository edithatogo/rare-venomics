"""Unit tests for scripts/t04_negative_transfer_guard.py."""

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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import t04_negative_transfer_guard as guard


def _valid_sources() -> list[dict[str, object]]:
    return [
        {
            "source": "go",
            "release_version": "go-2026-11",
            "release_sha256": hashlib.sha256(b"go-2026-11").hexdigest(),
            "frozen_before_holdout": True,
        },
        {
            "source": "reactome",
            "release_version": "reactome-v98",
            "release_sha256": hashlib.sha256(b"reactome-v98").hexdigest(),
            "frozen_before_holdout": True,
        },
        {
            "source": "regulatory",
            "release_version": "encode-r4",
            "release_sha256": hashlib.sha256(b"encode-r4").hexdigest(),
            "frozen_before_holdout": True,
        },
    ]


def _valid_nodes() -> list[dict[str, object]]:
    return [
        {"node_id": "root_shared", "source": "go", "tags": ["frozen_root"], "parents": []},
        {
            "node_id": "mid_left",
            "source": "go",
            "tags": ["curated"],
            "parents": ["root_shared"],
        },
        {
            "node_id": "mid_right",
            "source": "reactome",
            "tags": ["curated"],
            "parents": ["root_shared"],
        },
        {
            "node_id": "leaf_diamond",
            "source": "go",
            "tags": ["merged_clean"],
            "parents": ["mid_left", "mid_right"],
        },
        {
            "node_id": "reg_clean",
            "source": "regulatory",
            "tags": ["ccre"],
            "parents": ["root_shared"],
        },
    ]


def _valid_edges() -> list[dict[str, object]]:
    return [
        {
            "edge_id": "e_go_1",
            "source": "go",
            "release_version": "go-2026-11",
            "module_id": "M_POS",
            "entity_id": "E1",
            "relation": "annotated_to",
            "weight": 1.0,
            "provenance_node_id": "leaf_diamond",
            "provenance_tags": ["pre_holdout"],
        },
        {
            "edge_id": "e_go_2",
            "source": "go",
            "release_version": "go-2026-11",
            "module_id": "M_POS",
            "entity_id": "E2",
            "relation": "annotated_to",
            "weight": 1.0,
            "provenance_node_id": "leaf_diamond",
            "provenance_tags": ["pre_holdout"],
        },
        {
            "edge_id": "e_rx_1",
            "source": "reactome",
            "release_version": "reactome-v98",
            "module_id": "R_POS",
            "entity_id": "E1",
            "relation": "pathway_member",
            "weight": 1.0,
            "provenance_node_id": "mid_right",
            "provenance_tags": ["pre_holdout"],
        },
        {
            "edge_id": "e_rx_2",
            "source": "reactome",
            "release_version": "reactome-v98",
            "module_id": "R_POS",
            "entity_id": "E2",
            "relation": "pathway_member",
            "weight": 1.0,
            "provenance_node_id": "mid_right",
            "provenance_tags": ["pre_holdout"],
        },
        {
            "edge_id": "e_reg_1",
            "source": "regulatory",
            "release_version": "encode-r4",
            "module_id": "C_POS",
            "entity_id": "E1",
            "relation": "cis_regulates",
            "weight": 1.0,
            "provenance_node_id": "reg_clean",
            "provenance_tags": ["pre_holdout"],
        },
        {
            "edge_id": "e_reg_2",
            "source": "regulatory",
            "release_version": "encode-r4",
            "module_id": "C_POS",
            "entity_id": "E2",
            "relation": "cis_regulates",
            "weight": 1.0,
            "provenance_node_id": "reg_clean",
            "provenance_tags": ["pre_holdout"],
        },
    ]


def _small_cohort() -> list[dict[str, object]]:
    return [
        {
            "study_id": "S1",
            "disease": "D1",
            "entity_id": "E1",
            "region_id": "R1",
            "effect": 1.10,
            "se": 0.15,
            "n_cases": 15,
            "n_controls": 15,
        },
        {
            "study_id": "S2",
            "disease": "D2",
            "entity_id": "E2",
            "region_id": "R1",
            "effect": 1.05,
            "se": 0.15,
            "n_cases": 15,
            "n_controls": 15,
        },
        {
            "study_id": "S3",
            "disease": "D3",
            "entity_id": "E_UNLINKED",
            "region_id": "R1",
            "effect": -0.90,
            "se": 0.18,
            "n_cases": 12,
            "n_controls": 12,
        },
    ]


class TestValidationAndOutcomeEdgeGuard(unittest.TestCase):
    def test_primitive_validators_reject_invalid_values(self) -> None:
        with self.assertRaises(ValueError):
            guard._require_nonempty_str("   ", "x")
        with self.assertRaises(ValueError):
            guard._require_nonempty_str(123, "x")
        with self.assertRaises(ValueError):
            guard._require_finite_float(True, "x")
        with self.assertRaises(ValueError):
            guard._require_finite_float(math.nan, "x")
        with self.assertRaises(ValueError):
            guard._require_finite_float("1.0", "x")
        with self.assertRaises(ValueError):
            guard._require_positive_int(True, "x")
        with self.assertRaises(ValueError):
            guard._require_positive_int(0, "x")
        with self.assertRaises(ValueError):
            guard._require_bool("true", "x")
        with self.assertRaises(ValueError):
            guard._require_str_list("not_a_list", "x")
        self.assertEqual(guard._require_str_list(("a", "b"), "x"), ["a", "b"])

    def test_source_node_edge_and_study_schema_errors(self) -> None:
        with self.assertRaises(ValueError):
            guard.validate_prior_sources([])
        bad_src = _valid_sources()
        bad_src[0]["source"] = "unknown_db"
        with self.assertRaises(ValueError):
            guard.validate_prior_sources(bad_src)
        dup_src = _valid_sources()
        dup_src.append(dict(dup_src[0]))
        with self.assertRaises(ValueError):
            guard.validate_prior_sources(dup_src)

        bad_sha_src = _valid_sources()
        bad_sha_src[0]["release_sha256"] = "not-a-sha256"
        _, sha_violations = guard.validate_prior_sources(bad_sha_src)
        self.assertEqual(sha_violations[0]["violation_type"], "unversioned_source")

        dup_nodes = _valid_nodes()
        dup_nodes.append(dict(dup_nodes[0]))
        with self.assertRaises(ValueError):
            guard.validate_provenance_nodes(dup_nodes)

        dup_edges = _valid_edges()
        dup_edges.append(dict(dup_edges[0]))
        with self.assertRaises(ValueError):
            guard.validate_prior_edges(dup_edges)

        bad_edge_src = _valid_edges()
        bad_edge_src[0]["source"] = "hpo_unregistered"
        with self.assertRaises(ValueError):
            guard.validate_prior_edges(bad_edge_src)

        bad_edge_wt = _valid_edges()
        bad_edge_wt[0]["weight"] = 0.0
        with self.assertRaises(ValueError):
            guard.validate_prior_edges(bad_edge_wt)

        with self.assertRaises(ValueError):
            guard.validate_study_rows([])
        dup_rows = _small_cohort()
        dup_rows.append(dict(dup_rows[0]))
        with self.assertRaises(ValueError):
            guard.validate_study_rows(dup_rows)
        bad_se = _small_cohort()
        bad_se[0]["se"] = -0.1
        with self.assertRaises(ValueError):
            guard.validate_study_rows(bad_se)

    def test_clean_diamond_dag_passes_guard(self) -> None:
        audit = guard.enforce_outcome_edge_exclusion(
            _valid_sources(),
            _valid_nodes(),
            _valid_edges(),
        )
        self.assertTrue(audit["passed"])
        self.assertFalse(audit["fail_closed"])
        self.assertFalse(audit["cycle_detected"])
        self.assertEqual(audit["direct_leak_count"], 0)
        self.assertEqual(audit["transitive_leak_count"], 0)
        self.assertEqual(audit["edge_count"], 6)

    def test_direct_edge_tag_and_direct_node_leakage_fail_closed(self) -> None:
        edges = _valid_edges()
        edges[0]["provenance_tags"] = ["held_out_disease_outcome"]
        with self.assertRaises(guard.OutcomeEdgeLeakageError):
            guard.enforce_outcome_edge_exclusion(_valid_sources(), _valid_nodes(), edges)

        audit_node_tag = guard.audit_prior_graph(
            _valid_sources(),
            _valid_nodes(),
            _valid_edges(),
            restricted_outcome_tags=("merged_clean",),
        )
        self.assertTrue(audit_node_tag["fail_closed"])
        self.assertEqual(audit_node_tag["direct_leak_count"], 2)

        audit_node_id = guard.audit_prior_graph(
            _valid_sources(),
            _valid_nodes(),
            _valid_edges(),
            restricted_outcome_nodes=("leaf_diamond",),
        )
        self.assertTrue(audit_node_id["fail_closed"])
        self.assertEqual(audit_node_id["direct_leak_count"], 2)

    def test_transitive_leak_cycle_missing_nodes_and_release_mismatch(self) -> None:
        nodes = _valid_nodes()
        nodes.extend(
            [
                {
                    "node_id": "outcome_root",
                    "source": "evaluation_outcome",
                    "tags": ["held_out_disease_outcome"],
                    "parents": [],
                },
                {
                    "node_id": "agg_hop",
                    "source": "aggregator",
                    "tags": ["aggregated"],
                    "parents": ["outcome_root"],
                },
                {
                    "node_id": "leaky_leaf",
                    "source": "go",
                    "tags": ["imported"],
                    "parents": ["agg_hop"],
                },
            ]
        )
        edges = _valid_edges()
        edges[0]["provenance_node_id"] = "leaky_leaf"
        audit_trans = guard.audit_prior_graph(_valid_sources(), nodes, edges)
        self.assertTrue(audit_trans["fail_closed"])
        self.assertEqual(audit_trans["transitive_leak_count"], 1)
        self.assertEqual(audit_trans["violating_edge_ids"], ["e_go_1"])

        # Transitive match by restricted_outcome_nodes
        audit_trans_node = guard.audit_prior_graph(
            _valid_sources(),
            nodes,
            edges,
            restricted_outcome_tags=("unused_tag",),
            restricted_outcome_nodes=("outcome_root",),
        )
        self.assertEqual(audit_trans_node["transitive_leak_count"], 1)

        # Provenance cycle + missing parent node
        cyc_nodes = _valid_nodes()
        cyc_nodes.extend(
            [
                {"node_id": "c1", "source": "go", "tags": ["t"], "parents": ["c2"]},
                {"node_id": "c2", "source": "go", "tags": ["t"], "parents": ["c1", "ghost_parent"]},
            ]
        )
        audit_cyc = guard.audit_prior_graph(_valid_sources(), cyc_nodes, _valid_edges())
        self.assertTrue(audit_cyc["cycle_detected"])
        vtypes = {v["violation_type"] for v in audit_cyc["violations"]}
        self.assertIn("provenance_cycle", vtypes)
        self.assertIn("unknown_provenance_node", vtypes)

        # Missing edge provenance node, unregistered source, and release mismatch
        subset_sources = [s for s in _valid_sources() if s["source"] != "regulatory"]
        bad_edges = _valid_edges()
        bad_edges[0]["release_version"] = "go-stale-version"
        bad_edges[1]["provenance_node_id"] = "missing_prov"
        audit_mismatch = guard.audit_prior_graph(subset_sources, _valid_nodes(), bad_edges)
        mismatch_types = {v["violation_type"] for v in audit_mismatch["violations"]}
        self.assertIn("release_mismatch", mismatch_types)
        self.assertIn("unknown_provenance_node", mismatch_types)


class TestAblationsAndNegativeTransferDetector(unittest.TestCase):
    def test_paule_mandel_edge_cases(self) -> None:
        self.assertEqual(guard._tau_squared_paule_mandel([0.5], [0.1]), 0.0)
        self.assertEqual(guard._tau_squared_paule_mandel([0.5, 0.51], [0.2, 0.2]), 0.0)
        tau_het = guard._tau_squared_paule_mandel([1.2, -1.1, 0.9, -0.8], [0.1, 0.1, 0.1, 0.1])
        self.assertGreater(tau_het, 0.5)
        tau_one_iter = guard._tau_squared_paule_mandel(
            [1.2, -1.1, 0.9, -0.8], [0.1, 0.1, 0.1, 0.1], max_iter=1
        )
        self.assertGreater(tau_one_iter, 0.0)

    def test_ablation_parameter_and_overlap_guards(self) -> None:
        with self.assertRaises(ValueError):
            guard.run_source_removal_ablation(
                "bad_sd",
                _small_cohort(),
                _valid_sources(),
                _valid_nodes(),
                _valid_edges(),
                expected_negative_transfer=False,
                prior_null_sd=0.0,
            )
        with self.assertRaises(ValueError):
            guard.run_source_removal_ablation(
                "bad_tau",
                _small_cohort(),
                _valid_sources(),
                _valid_nodes(),
                _valid_edges(),
                expected_negative_transfer=False,
                single_neighbor_tau_sd=-0.1,
            )
        with self.assertRaises(ValueError):
            guard.run_source_removal_ablation(
                "one_study",
                _small_cohort()[:1],
                _valid_sources(),
                _valid_nodes(),
                _valid_edges(),
                expected_negative_transfer=False,
            )

        # Shared overlap_group across all studies leaves zero independent training studies
        overlap_rows = _small_cohort()
        for row in overlap_rows:
            row["overlap_group"] = "SHARED_CTRL_POOL"
        with self.assertRaises(ValueError):
            guard.run_source_removal_ablation(
                "shared_overlap",
                overlap_rows,
                _valid_sources(),
                _valid_nodes(),
                _valid_edges(),
                expected_negative_transfer=False,
            )

    def test_single_neighbor_and_unlinked_abstention_paths(self) -> None:
        report = guard.run_source_removal_ablation(
            "small_mixed",
            _small_cohort(),
            _valid_sources(),
            _valid_nodes(),
            _valid_edges(),
            expected_negative_transfer=False,
        )
        full_arm = report["arms"]["full_prior"]
        self.assertAlmostEqual(full_arm["linked_holdout_fraction"], 2.0 / 3.0)
        unlinked_pred = next(p for p in full_arm["predictions"] if p["study_id"] == "S3")
        self.assertEqual(unlinked_pred["linked_training_studies"], 0)
        self.assertEqual(unlinked_pred["pred_mean"], 0.0)
        self.assertEqual(unlinked_pred["shrinkage_weight"], 0.0)
        linked_pred = next(p for p in full_arm["predictions"] if p["study_id"] == "S1")
        self.assertEqual(linked_pred["linked_training_studies"], 1)
        self.assertGreater(linked_pred["pred_mean"], 0.5)

    def test_lps_only_degradation_triggers_negative_transfer(self) -> None:
        # Prior predicts slightly closer mean on average but severely under-dispersed variance
        rows: list[dict[str, object]] = [
            {
                "study_id": "A1",
                "disease": "D1",
                "entity_id": "E1",
                "region_id": "R1",
                "effect": 1.00,
                "se": 0.05,
                "n_cases": 20,
                "n_controls": 20,
            },
            {
                "study_id": "A2",
                "disease": "D2",
                "entity_id": "E2",
                "region_id": "R1",
                "effect": 0.55,
                "se": 0.05,
                "n_cases": 20,
                "n_controls": 20,
            },
        ]
        report = guard.run_source_removal_ablation(
            "lps_only_case",
            rows,
            _valid_sources(),
            _valid_nodes(),
            _valid_edges(),
            expected_negative_transfer=True,
            prior_null_sd=1.0,
            single_neighbor_tau_sd=0.01,
        )
        # Complete pooling or single-neighbor with tiny tau has tight variance and bad LPS
        full_arm = report["arms"]["full_prior"]
        self.assertTrue(full_arm["negative_transfer_detected"])
        self.assertIn("lps_degraded_vs_unpooled_baseline", full_arm["negative_transfer_reasons"])
        self.assertLess(full_arm["delta_rmse_vs_unpooled"], 0.0)
        self.assertNotIn(
            "rmse_degraded_vs_unpooled_baseline", full_arm["negative_transfer_reasons"]
        )

    def test_multi_region_stratification_isolates_baselines_and_neighbors(self) -> None:
        r1_rows: list[dict[str, object]] = [
            {
                "study_id": "S1",
                "disease": "D1",
                "entity_id": "E1",
                "region_id": "R1",
                "effect": 1.0,
                "se": 0.15,
                "n_cases": 15,
                "n_controls": 15,
            },
            {
                "study_id": "S2",
                "disease": "D2",
                "entity_id": "E2",
                "region_id": "R1",
                "effect": 1.0,
                "se": 0.15,
                "n_cases": 15,
                "n_controls": 15,
            },
        ]
        r2_rows: list[dict[str, object]] = [
            {
                "study_id": "S1",
                "disease": "D1",
                "entity_id": "E1",
                "region_id": "R2",
                "effect": -1.0,
                "se": 0.15,
                "n_cases": 15,
                "n_controls": 15,
            },
            {
                "study_id": "S2",
                "disease": "D2",
                "entity_id": "E2",
                "region_id": "R2",
                "effect": -1.0,
                "se": 0.15,
                "n_cases": 15,
                "n_controls": 15,
            },
        ]
        single_region = guard.run_source_removal_ablation(
            "single_region_r1",
            r1_rows,
            _valid_sources(),
            _valid_nodes(),
            _valid_edges(),
            expected_negative_transfer=True,
        )
        multi_region = guard.run_source_removal_ablation(
            "multi_region_r1_r2",
            [*r1_rows, *r2_rows],
            _valid_sources(),
            _valid_nodes(),
            _valid_edges(),
            expected_negative_transfer=True,
        )

        for arm_name in (
            "complete_pooling_baseline",
            "data_only_hierarchical_baseline",
            "full_prior",
        ):
            r1_single = {p["study_id"]: p for p in single_region["arms"][arm_name]["predictions"]}
            r1_multi = {
                p["study_id"]: p
                for p in multi_region["arms"][arm_name]["predictions"]
                if p["region_id"] == "R1"
            }
            r2_multi = {
                p["study_id"]: p
                for p in multi_region["arms"][arm_name]["predictions"]
                if p["region_id"] == "R2"
            }
            self.assertEqual(set(r1_multi), {"S1", "S2"})
            self.assertEqual(set(r2_multi), {"S1", "S2"})
            for sid in ("S1", "S2"):
                self.assertAlmostEqual(
                    r1_multi[sid]["pred_mean"], r1_single[sid]["pred_mean"], places=12
                )
                self.assertAlmostEqual(
                    r1_multi[sid]["pred_sd"], r1_single[sid]["pred_sd"], places=12
                )
                self.assertEqual(
                    r1_multi[sid]["linked_training_studies"],
                    r1_single[sid]["linked_training_studies"],
                )
            if arm_name == "complete_pooling_baseline":
                for sid in ("S1", "S2"):
                    self.assertAlmostEqual(r1_multi[sid]["pred_mean"], 1.0, places=12)
                    self.assertAlmostEqual(r2_multi[sid]["pred_mean"], -1.0, places=12)
            elif arm_name == "full_prior":
                for sid in ("S1", "S2"):
                    self.assertGreater(r1_multi[sid]["pred_mean"], 0.5)
                    self.assertLess(r2_multi[sid]["pred_mean"], -0.5)
                    self.assertEqual(r1_multi[sid]["linked_training_studies"], 1)
                    self.assertEqual(r2_multi[sid]["linked_training_studies"], 1)

        # Orphan region present in only one study must fail closed
        orphan_rows = [
            *r1_rows,
            {
                "study_id": "S1",
                "disease": "D1",
                "entity_id": "E1",
                "region_id": "R_ORPHAN",
                "effect": 0.5,
                "se": 0.15,
                "n_cases": 15,
                "n_controls": 15,
            },
        ]
        with self.assertRaises(ValueError):
            guard.run_source_removal_ablation(
                "orphan_region",
                orphan_rows,
                _valid_sources(),
                _valid_nodes(),
                _valid_edges(),
                expected_negative_transfer=False,
            )

    def test_negative_transfer_triggered_against_simple_baselines_all_equal_one(self) -> None:
        rows: list[dict[str, object]] = [
            {
                "study_id": "S1",
                "disease": "D1",
                "entity_id": "E1",
                "region_id": "R1",
                "effect": 1.0,
                "se": 0.15,
                "n_cases": 15,
                "n_controls": 15,
            },
            {
                "study_id": "S2",
                "disease": "D2",
                "entity_id": "E2",
                "region_id": "R1",
                "effect": 1.0,
                "se": 0.15,
                "n_cases": 15,
                "n_controls": 15,
            },
            {
                "study_id": "S3",
                "disease": "D3",
                "entity_id": "E_UNLINKED",
                "region_id": "R1",
                "effect": 1.0,
                "se": 0.15,
                "n_cases": 15,
                "n_controls": 15,
            },
        ]
        report = guard.run_source_removal_ablation(
            "all_equal_one_simple_baseline_dominance",
            rows,
            _valid_sources(),
            _valid_nodes(),
            _valid_edges(),
            expected_negative_transfer=True,
        )
        full_arm = report["arms"]["full_prior"]
        self.assertLess(full_arm["delta_rmse_vs_unpooled"], 0.0)
        self.assertGreater(full_arm["delta_lps_vs_unpooled"], 0.0)
        self.assertGreater(full_arm["delta_rmse_vs_complete_pooling"], 0.0)
        self.assertLess(full_arm["delta_lps_vs_complete_pooling"], 0.0)
        self.assertGreater(full_arm["delta_rmse_vs_data_only"], 0.0)
        self.assertLess(full_arm["delta_lps_vs_data_only"], 0.0)
        self.assertTrue(full_arm["negative_transfer_detected"])
        self.assertTrue(report["negative_transfer_detected"])
        self.assertTrue(report["guard_check_passed"])
        self.assertNotIn(
            "rmse_degraded_vs_unpooled_baseline", full_arm["negative_transfer_reasons"]
        )
        self.assertNotIn("lps_degraded_vs_unpooled_baseline", full_arm["negative_transfer_reasons"])
        self.assertIn(
            "rmse_degraded_vs_complete_pooling_baseline",
            full_arm["negative_transfer_reasons"],
        )
        self.assertIn(
            "lps_degraded_vs_complete_pooling_baseline",
            full_arm["negative_transfer_reasons"],
        )
        self.assertIn(
            "rmse_degraded_vs_data_only_hierarchical_baseline",
            full_arm["negative_transfer_reasons"],
        )
        self.assertIn(
            "lps_degraded_vs_data_only_hierarchical_baseline",
            full_arm["negative_transfer_reasons"],
        )

    def test_full_suite_determinism_and_regime_separation(self) -> None:
        rep1 = guard.run_negative_transfer_guard_suite(seed=20261215)
        rep2 = guard.run_negative_transfer_guard_suite(seed=20261215)
        self.assertEqual(rep1, rep2)
        self.assertTrue(rep1["all_checks_passed"])
        self.assertFalse(rep1["admits_real_cohorts"])
        self.assertFalse(rep1["promotes_t04"])
        self.assertFalse(rep1["promotes_t04_results"])

        by_regime = {r["regime"]: r for r in rep1["regimes"]}
        well = by_regime["well_specified_multi_source"]
        self.assertFalse(well["negative_transfer_detected"])
        self.assertLess(
            well["arms"]["full_prior"]["rmse"],
            well["arms"]["unpooled_baseline"]["rmse"],
        )
        self.assertGreater(
            well["arms"]["full_prior"]["mean_lps"],
            well["arms"]["unpooled_baseline"]["mean_lps"],
        )
        self.assertGreaterEqual(well["arms"]["full_prior"]["coverage_95"], 0.85)
        self.assertTrue(all(not c["harmful_source_flagged"] for c in well["source_contributions"]))

        poison = by_regime["poisoned_regulatory_source"]
        self.assertTrue(poison["negative_transfer_detected"])
        self.assertFalse(poison["arms"]["drop_regulatory"]["negative_transfer_detected"])
        reg_contrib = next(c for c in poison["source_contributions"] if c["source"] == "regulatory")
        self.assertTrue(reg_contrib["harmful_source_flagged"])

        adv = by_regime["adversarial_misspecified_prior"]
        self.assertTrue(adv["negative_transfer_detected"])
        for arm_name in ("full_prior", "drop_go", "drop_reactome", "drop_regulatory"):
            self.assertTrue(adv["arms"][arm_name]["negative_transfer_detected"])
            self.assertGreater(
                adv["arms"][arm_name]["rmse"],
                adv["arms"]["no_prior_baseline"]["rmse"],
            )


class TestCliAndReadmeContract(unittest.TestCase):
    def test_cli_stdout_output_readme_and_overwrite_refusal(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = guard.main(["--seed", "20261215"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["all_checks_passed"])
        self.assertFalse(parsed["admits_real_cohorts"])
        self.assertFalse(parsed["promotes_t04"])

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_json = root / "receipt.json"
            out_md = root / "README.md"

            buf_files = io.StringIO()
            with contextlib.redirect_stdout(buf_files):
                rc2 = guard.main(
                    ["--output", str(out_json), "--readme-out", str(out_md), "--seed", "20261215"]
                )
            self.assertEqual(rc2, 0)
            summary = json.loads(buf_files.getvalue())
            self.assertEqual(summary["status"], "t04_negative_transfer_guard_complete")
            self.assertTrue(out_json.is_file())
            self.assertTrue(out_md.is_file())

            # Overwrite refusal for --output and --readme-out
            with self.assertRaises(FileExistsError):
                guard.main(["--output", str(out_json)])
            with self.assertRaises(FileExistsError):
                guard.main(["--readme-out", str(out_md)])

            # Verify MD013 <= 80 chars on all lines, MD022 heading spacing, MD047 trailing LF
            md_text = out_md.read_text(encoding="utf-8")
            self.assertTrue(md_text.endswith("\n"))
            self.assertFalse(md_text.endswith("\n\n"))
            md_lines = md_text.splitlines()
            for idx, line in enumerate(md_lines, 1):
                self.assertLessEqual(
                    len(line),
                    80,
                    f"README line {idx} exceeds 80 chars ({len(line)}): {line}",
                )
                if line.startswith("#"):
                    if idx > 1:
                        self.assertEqual(md_lines[idx - 2], "", f"MD022 before line {idx}")
                    if idx < len(md_lines):
                        self.assertEqual(md_lines[idx], "", f"MD022 after line {idx}")


if __name__ == "__main__":
    unittest.main()
