"""Offline unit tests for T05 cross-modal baselines and ontology ablation harness."""

from __future__ import annotations

import io
import json
import math
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import cast
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t05_cross_modal_baselines as t05


def _make_record(
    record_id: str,
    participant_id: str,
    *,
    family_id: str | None = None,
    disease_label: str = "synthetic_disease",
    modality_present: t05.ModalityLabel = "both",
    pairing_status: t05.PairingStatus = "paired",
    methylation_features: list[float] | None = None,
    ontology_features: list[float] | None = None,
    expression_target: float | None = 1.0,
) -> t05.CrossModalRecord:
    meth = [0.5, -0.2] if methylation_features is None else methylation_features
    ont = [0.1, 0.3] if ontology_features is None else ontology_features
    return {
        "record_id": record_id,
        "participant_id": participant_id,
        "family_id": family_id,
        "disease_label": disease_label,
        "modality_present": modality_present,
        "pairing_status": pairing_status,
        "methylation_features": meth,
        "ontology_features": ont,
        "expression_target": expression_target,
    }


class T05FrozenMappingTests(unittest.TestCase):
    def test_mapping_fingerprint_deterministic_and_sensitive(self) -> None:
        table = t05.default_synthetic_mapping_table()
        fp_forward = t05.compute_frozen_mapping_fingerprint(table)
        fp_reversed = t05.compute_frozen_mapping_fingerprint(list(reversed(table)))
        self.assertEqual(fp_forward, fp_reversed)
        self.assertEqual(fp_forward["entry_count"], len(table))
        self.assertEqual(len(fp_forward["sha256"]), 64)

        modified = [dict(row) for row in table]
        modified[0]["ontology_version"] = "OLS4-2026-12-15-changed"
        fp_changed = t05.compute_frozen_mapping_fingerprint(cast(list[t05.MappingEntry], modified))
        self.assertNotEqual(fp_forward["sha256"], fp_changed["sha256"])

    def test_mapping_fingerprint_rejects_invalid_and_duplicate_entries(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least one entry"):
            t05.compute_frozen_mapping_fingerprint([])
        table = t05.default_synthetic_mapping_table()
        with self.assertRaisesRegex(ValueError, "Duplicate frozen mapping"):
            t05.compute_frozen_mapping_fingerprint([table[0], table[0]])
        bad_entry: t05.MappingEntry = {
            "gene_id": "   ",
            "transcript_id": "ENST1",
            "genome_build": "GRCh38",
            "tissue_context": "UBERON:0000178",
            "ontology_version": "v1",
        }
        with self.assertRaisesRegex(ValueError, "non-empty string"):
            t05.compute_frozen_mapping_fingerprint([bad_entry])


class T05PairingAndHoldoutGuardTests(unittest.TestCase):
    def test_partition_separates_paired_and_unpaired_without_pooling(self) -> None:
        records = [_make_record(f"P{i}", f"PART{i}", family_id=f"FAM{i // 2}") for i in range(10)]
        records.append(
            _make_record(
                "U_M1",
                "UNP1",
                modality_present="methylation",
                pairing_status="unpaired",
                methylation_features=[0.2, 0.4],
                expression_target=None,
            )
        )
        records.append(
            _make_record(
                "U_E1",
                "UNP2",
                modality_present="expression",
                pairing_status="unpaired",
                methylation_features=[],
                expression_target=0.8,
            )
        )
        records.append(
            _make_record(
                "UNRES1",
                "UNP3",
                modality_present="both",
                pairing_status="unresolved",
            )
        )
        part = t05.partition_pairing_records(
            records, min_paired_participants=10, min_paired_groups=5
        )
        self.assertTrue(part["sample_wise_inference_admitted"])
        self.assertEqual(part["disposition"], "paired_holdout_eligible")
        self.assertEqual(part["paired_participant_count"], 10)
        self.assertEqual(part["paired_family_count"], 5)
        self.assertEqual(part["unpaired_record_count"], 2)
        self.assertEqual(part["unresolved_record_count"], 1)
        self.assertEqual(len(part["genuinely_paired"]), 10)
        self.assertEqual(len(part["independent_unpaired"]), 3)

    def test_partition_insufficient_paired_groups_and_invalid_thresholds(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least 2"):
            t05.partition_pairing_records([], min_paired_participants=1)
        with self.assertRaisesRegex(ValueError, "at least 2"):
            t05.partition_pairing_records([], min_paired_groups=1)

        few = [_make_record(f"R{i}", f"P{i}", family_id="FAM_ONE") for i in range(4)]
        part = t05.partition_pairing_records(few, min_paired_participants=4, min_paired_groups=2)
        self.assertFalse(part["sample_wise_inference_admitted"])
        self.assertEqual(part["disposition"], "insufficient_paired_groups")

        empty_part = t05.partition_pairing_records([])
        self.assertFalse(empty_part["sample_wise_inference_admitted"])
        self.assertEqual(empty_part["disposition"], "disease_level_only_unpaired_blocked")

    def test_partition_fail_closed_validation(self) -> None:
        base = _make_record("R1", "P1")
        with self.assertRaisesRegex(ValueError, "Duplicate record_id"):
            t05.partition_pairing_records([base, base])

        with self.assertRaisesRegex(ValueError, "non-empty string"):
            t05.partition_pairing_records([_make_record("R1", "P1", family_id="   ")])

        with self.assertRaisesRegex(ValueError, "Invalid modality_present"):
            bad_mod = dict(base)
            bad_mod["modality_present"] = "proteomics"
            t05.partition_pairing_records([cast(t05.CrossModalRecord, bad_mod)])

        with self.assertRaisesRegex(ValueError, "Invalid pairing_status"):
            bad_stat = dict(base)
            bad_stat["pairing_status"] = "assumed"
            t05.partition_pairing_records([cast(t05.CrossModalRecord, bad_stat)])

        for bad_val in (math.nan, math.inf, -math.inf, True):
            with self.subTest(bad_val=bad_val), self.assertRaisesRegex(ValueError, "finite"):
                t05.partition_pairing_records(
                    [_make_record("R1", "P1", methylation_features=[cast(float, bad_val), 0.1])]
                )

        with self.assertRaisesRegex(ValueError, "without methylation_features"):
            t05.partition_pairing_records([_make_record("R1", "P1", methylation_features=[])])

        with self.assertRaisesRegex(ValueError, "expression-only modality with methylation"):
            t05.partition_pairing_records(
                [
                    _make_record(
                        "R1",
                        "P1",
                        modality_present="expression",
                        pairing_status="unpaired",
                        methylation_features=[0.1],
                        expression_target=1.0,
                    )
                ]
            )

        with self.assertRaisesRegex(ValueError, "without expression_target"):
            t05.partition_pairing_records([_make_record("R1", "P1", expression_target=None)])

        with self.assertRaisesRegex(ValueError, "methylation-only modality with expression"):
            t05.partition_pairing_records(
                [
                    _make_record(
                        "R1",
                        "P1",
                        modality_present="methylation",
                        pairing_status="unpaired",
                        methylation_features=[0.2],
                        expression_target=1.0,
                    )
                ]
            )

        with self.assertRaisesRegex(ValueError, "without modality_present='both'"):
            t05.partition_pairing_records(
                [
                    _make_record(
                        "R1",
                        "P1",
                        modality_present="methylation",
                        pairing_status="paired",
                        methylation_features=[0.2],
                        expression_target=None,
                    )
                ]
            )

        with self.assertRaisesRegex(ValueError, "Duplicate participant_id"):
            t05.partition_pairing_records([_make_record("R1", "P1"), _make_record("R2", "P1")])

        unpaired_rec = _make_record(
            "R_U",
            "P1",
            modality_present="methylation",
            pairing_status="unpaired",
            methylation_features=[0.1],
            expression_target=None,
        )
        paired_rec = _make_record("R_P", "P1")
        with self.assertRaisesRegex(ValueError, "Conflicting paired/unpaired"):
            t05.partition_pairing_records([unpaired_rec, paired_rec])
        with self.assertRaisesRegex(ValueError, "Conflicting paired/unpaired"):
            t05.partition_pairing_records([paired_rec, unpaired_rec])

        with self.assertRaisesRegex(ValueError, "Duplicate unpaired"):
            t05.partition_pairing_records(
                [
                    unpaired_rec,
                    _make_record(
                        "R_U2",
                        "P1",
                        modality_present="methylation",
                        pairing_status="unpaired",
                        methylation_features=[0.2],
                        expression_target=None,
                    ),
                ]
            )

        with self.assertRaisesRegex(ValueError, "Inconsistent feature dimensions"):
            t05.partition_pairing_records(
                [
                    _make_record("R1", "P1", methylation_features=[0.1, 0.2]),
                    _make_record("R2", "P2", methylation_features=[0.1]),
                ]
            )

    def test_grouped_kfold_zero_leakage_and_family_fallback(self) -> None:
        records = [
            _make_record("R1", "P1", family_id="FAM_A"),
            _make_record("R2", "P2", family_id="FAM_A"),
            _make_record("R3", "P3", family_id="FAM_B"),
            _make_record("R4", "P4", family_id="FAM_B"),
            _make_record("R5", "P5", family_id=None),
            _make_record("R6", "P6", family_id=None),
        ]
        splits = t05.build_grouped_kfold_splits(records, n_splits=3)
        self.assertEqual(len(splits), 3)
        self.assertEqual(splits, t05.build_grouped_kfold_splits(records, n_splits=3))
        for fold in splits:
            self.assertEqual(set(fold["train_groups"]) & set(fold["test_groups"]), set())
        t05.assert_zero_holdout_leakage(records, splits)

    def test_grouped_kfold_error_and_leakage_detection_branches(self) -> None:
        records = [
            _make_record("R1", "P1", family_id="FAM_A"),
            _make_record("R2", "P2", family_id="FAM_A"),
            _make_record("R3", "P3", family_id="FAM_B"),
            _make_record("R4", "P4", family_id="FAM_C"),
        ]
        with self.assertRaisesRegex(ValueError, "at least 2"):
            t05.build_grouped_kfold_splits(records, n_splits=1)
        with self.assertRaisesRegex(ValueError, "Need at least"):
            t05.build_grouped_kfold_splits(records[:2], n_splits=3)
        with self.assertRaisesRegex(ValueError, "Not enough distinct"):
            t05.build_grouped_kfold_splits(records, n_splits=4)

        with self.assertRaisesRegex(ValueError, "empty record sequence"):
            t05.assert_zero_holdout_leakage([], [])
        with self.assertRaisesRegex(ValueError, "at least 2 splits"):
            t05.assert_zero_holdout_leakage(records, [])

        # Empty train/test branch
        bad_empty: list[t05.FoldSplit] = [
            {
                "fold_index": 0,
                "train_indices": [],
                "test_indices": [0, 1, 2, 3],
                "train_groups": [],
                "test_groups": [],
            },
            {
                "fold_index": 1,
                "train_indices": [0, 1],
                "test_indices": [2, 3],
                "train_groups": [],
                "test_groups": [],
            },
        ]
        with self.assertRaisesRegex(ValueError, "non-empty train and test"):
            t05.assert_zero_holdout_leakage(records, bad_empty)

        # Duplicate indices within fold
        bad_dup: list[t05.FoldSplit] = [
            {
                "fold_index": 0,
                "train_indices": [0, 0, 1],
                "test_indices": [2, 3],
                "train_groups": [],
                "test_groups": [],
            },
            {
                "fold_index": 1,
                "train_indices": [2, 3],
                "test_indices": [0, 1],
                "train_groups": [],
                "test_groups": [],
            },
        ]
        with self.assertRaisesRegex(ValueError, "duplicate record indices"):
            t05.assert_zero_holdout_leakage(records, bad_dup)

        # Direct index overlap between train and test
        bad_overlap: list[t05.FoldSplit] = [
            {
                "fold_index": 0,
                "train_indices": [0, 1, 2],
                "test_indices": [2, 3],
                "train_groups": [],
                "test_groups": [],
            },
            {
                "fold_index": 1,
                "train_indices": [2, 3],
                "test_indices": [0, 1],
                "train_groups": [],
                "test_groups": [],
            },
        ]
        with self.assertRaisesRegex(t05.HoldoutLeakageError, "shares record indices"):
            t05.assert_zero_holdout_leakage(records, bad_overlap)

        # Incomplete partition of records
        bad_partition: list[t05.FoldSplit] = [
            {
                "fold_index": 0,
                "train_indices": [0, 1],
                "test_indices": [2],
                "train_groups": [],
                "test_groups": [],
            },
            {
                "fold_index": 1,
                "train_indices": [2, 3],
                "test_indices": [0, 1],
                "train_groups": [],
                "test_groups": [],
            },
        ]
        with self.assertRaisesRegex(ValueError, "does not partition all"):
            t05.assert_zero_holdout_leakage(records, bad_partition)

        # Family leakage across folds (R1 and R2 share FAM_A)
        bad_family: list[t05.FoldSplit] = [
            {
                "fold_index": 0,
                "train_indices": [0, 2],
                "test_indices": [1, 3],
                "train_groups": [],
                "test_groups": [],
            },
            {
                "fold_index": 1,
                "train_indices": [1, 3],
                "test_indices": [0, 2],
                "train_groups": [],
                "test_groups": [],
            },
        ]
        with self.assertRaisesRegex(t05.HoldoutLeakageError, "Family/group leakage"):
            t05.assert_zero_holdout_leakage(records, bad_family)

        # Participant leakage across folds
        dup_participant = [
            _make_record("R1", "P_SAME", family_id="FAM_1"),
            _make_record("R2", "P_SAME", family_id="FAM_2"),
            _make_record("R3", "P3", family_id="FAM_3"),
            _make_record("R4", "P4", family_id="FAM_4"),
        ]
        bad_part: list[t05.FoldSplit] = [
            {
                "fold_index": 0,
                "train_indices": [0, 2],
                "test_indices": [1, 3],
                "train_groups": [],
                "test_groups": [],
            },
            {
                "fold_index": 1,
                "train_indices": [1, 3],
                "test_indices": [0, 2],
                "train_groups": [],
                "test_groups": [],
            },
        ]
        with self.assertRaisesRegex(t05.HoldoutLeakageError, "Participant leakage"):
            t05.assert_zero_holdout_leakage(dup_participant, bad_part)

        # Misassigned test coverage across folds (same test set twice)
        bad_cov: list[t05.FoldSplit] = [
            {
                "fold_index": 0,
                "train_indices": [0, 1],
                "test_indices": [2, 3],
                "train_groups": [],
                "test_groups": [],
            },
            {
                "fold_index": 1,
                "train_indices": [0, 1],
                "test_indices": [2, 3],
                "train_groups": [],
                "test_groups": [],
            },
        ]
        with self.assertRaisesRegex(ValueError, "exactly one test fold"):
            t05.assert_zero_holdout_leakage(records, bad_cov)


class T05LinearAlgebraRidgeAndMetricsTests(unittest.TestCase):
    def test_solve_linear_system_pivoting_exact_and_errors(self) -> None:
        # Requires row swap (0 on leading diagonal) and exact solution
        sol = t05.solve_linear_system([[0.0, 2.0], [3.0, 0.0]], [8.0, 9.0])
        self.assertAlmostEqual(sol[0], 3.0, places=12)
        self.assertAlmostEqual(sol[1], 4.0, places=12)

        # Diagonal system exercises zero elimination factor skip
        diag_sol = t05.solve_linear_system([[2.0, 0.0], [0.0, 5.0]], [6.0, 15.0])
        self.assertAlmostEqual(diag_sol[0], 3.0, places=12)
        self.assertAlmostEqual(diag_sol[1], 3.0, places=12)

        with self.assertRaisesRegex(ValueError, "non-empty"):
            t05.solve_linear_system([], [])
        with self.assertRaisesRegex(ValueError, "RHS length"):
            t05.solve_linear_system([[1.0]], [1.0, 2.0])
        with self.assertRaisesRegex(ValueError, "Matrix row"):
            t05.solve_linear_system([[1.0, 2.0], [3.0]], [1.0, 2.0])
        with self.assertRaisesRegex(ValueError, "Singular linear system"):
            t05.solve_linear_system([[1.0, 1.0], [2.0, 2.0]], [1.0, 2.0])

    def test_ridge_1d_analytical_and_constant_collinear_features(self) -> None:
        # Analytical 1D Ridge on centered x = [-1, 1], y = [1, 5] => y_mean=3, y_c=[-2, 2]
        # standardized z = [-1, 1], z^T z = 2, z^T y_c = 4 => w = 4 / (2 + alpha)
        model_1d = t05.fit_ridge_regression([[-1.0], [1.0]], [1.0, 5.0], alpha=2.0)
        self.assertAlmostEqual(model_1d["intercept"], 3.0, places=12)
        self.assertAlmostEqual(model_1d["coefficients"][0], 1.0, places=12)
        preds = t05.predict_ridge_regression(model_1d, [[-1.0], [0.0], [1.0]])
        self.assertAlmostEqual(preds[0], 2.0, places=12)
        self.assertAlmostEqual(preds[1], 3.0, places=12)
        self.assertAlmostEqual(preds[2], 4.0, places=12)

        # Constant + collinear features handled without singularity
        feats = [
            [1.0, 5.0, 1.0],
            [2.0, 5.0, 2.0],
            [3.0, 5.0, 3.0],
            [4.0, 5.0, 4.0],
        ]
        targets = [2.0, 4.0, 6.0, 8.0]
        model = t05.fit_ridge_regression(feats, targets, alpha=0.5)
        self.assertEqual(model["constant_feature_indices"], [1])
        self.assertEqual(model["coefficients"][1], 0.0)
        # Shifted constant feature at test time does not perturb prediction
        p1 = t05.predict_ridge_regression(model, [[2.5, 5.0, 2.5]])
        p2 = t05.predict_ridge_regression(model, [[2.5, 999.0, 2.5]])
        self.assertAlmostEqual(p1[0], p2[0], places=12)

        with self.assertRaisesRegex(ValueError, "strictly positive"):
            t05.fit_ridge_regression(feats, targets, alpha=0.0)
        with self.assertRaisesRegex(ValueError, "at least 2"):
            t05.fit_ridge_regression([[1.0]], [1.0])
        with self.assertRaisesRegex(ValueError, "identical length"):
            t05.fit_ridge_regression(feats, [1.0, 2.0])
        with self.assertRaisesRegex(ValueError, "at least 1 column"):
            t05.fit_ridge_regression([[], []], [1.0, 2.0])
        with self.assertRaisesRegex(ValueError, "Feature row"):
            t05.fit_ridge_regression([[1.0, 2.0], [3.0]], [1.0, 2.0])
        with self.assertRaisesRegex(ValueError, "Feature row"):
            t05.predict_ridge_regression(model, [[1.0]])

    def test_metrics_and_tie_aware_spearman(self) -> None:
        self.assertAlmostEqual(t05.compute_rmse([1.0, 3.0], [1.0, 5.0]), math.sqrt(2.0), places=12)
        self.assertAlmostEqual(
            t05.compute_r_squared([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]) or 0.0, 1.0, places=12
        )
        self.assertIsNone(t05.compute_r_squared([2.0, 2.0, 2.0], [1.0, 2.0, 3.0]))

        self.assertIsNone(t05.compute_pearson_r([1.0], [1.0]))
        self.assertIsNone(t05.compute_pearson_r([2.0, 2.0, 2.0], [1.0, 2.0, 3.0]))
        self.assertAlmostEqual(
            t05.compute_pearson_r([1.0, 2.0, 3.0], [2.0, 4.0, 6.0]) or 0.0, 1.0, places=12
        )
        self.assertAlmostEqual(
            t05.compute_pearson_r([1.0, 2.0, 3.0], [6.0, 4.0, 2.0]) or 0.0, -1.0, places=12
        )

        # Exact tie-aware midranks
        self.assertEqual(t05.average_ranks([10.0, 20.0, 20.0, 30.0]), [1.0, 2.5, 2.5, 4.0])
        self.assertEqual(t05.average_ranks([5.0, 5.0, 5.0]), [2.0, 2.0, 2.0])
        self.assertIsNone(t05.compute_spearman_rho([1.0], [1.0]))
        self.assertIsNone(t05.compute_spearman_rho([5.0, 5.0, 5.0], [1.0, 2.0, 3.0]))
        rho_tied = t05.compute_spearman_rho([10.0, 20.0, 20.0, 30.0], [1.0, 2.0, 4.0, 3.0])
        expected_rho = t05.compute_pearson_r([1.0, 2.5, 2.5, 4.0], [1.0, 2.0, 4.0, 3.0])
        self.assertEqual(rho_tied, expected_rho)

        with self.assertRaisesRegex(ValueError, "equal length"):
            t05.compute_rmse([1.0], [1.0, 2.0])
        with self.assertRaisesRegex(ValueError, "equal length"):
            t05.compute_r_squared([], [])
        with self.assertRaisesRegex(ValueError, "equal length"):
            t05.compute_pearson_r([1.0], [1.0, 2.0])
        with self.assertRaisesRegex(ValueError, "equal length"):
            t05.compute_spearman_rho([1.0], [1.0, 2.0])

        self.assertEqual(t05._sample_sd([4.2]), 0.0)
        self.assertGreater(t05._sample_sd([1.0, 3.0]), 0.0)
        self.assertEqual(t05._fmt_metric(None), "n/a")


class T05AblationSuiteAndCLITests(unittest.TestCase):
    def test_paired_null_produces_no_spurious_gain(self) -> None:
        rng = random.Random(999)
        records = [
            _make_record(
                f"NULL_{i}",
                f"NP_{i}",
                family_id=f"NFAM_{i // 2}",
                methylation_features=[rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0)],
                ontology_features=[rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0)],
                expression_target=rng.gauss(0.0, 1.0),
            )
            for i in range(40)
        ]
        result = t05.evaluate_cross_modal_ablation(
            records,
            t05.default_synthetic_mapping_table(),
            scenario_name="paired_pure_null",
            n_splits=5,
            alpha=1.0,
        )
        self.assertEqual(result["status"], "evaluated")
        self.assertFalse(result["ontology_adds_information"])

    def test_evaluate_rejects_empty_ontology_and_unknown_scenario(self) -> None:
        records = [
            _make_record(
                f"E_{i}",
                f"EP_{i}",
                family_id=f"EFAM_{i}",
                methylation_features=[float(i)],
                ontology_features=[],
                expression_target=float(i),
            )
            for i in range(10)
        ]
        with self.assertRaisesRegex(ValueError, "non-empty ontology_features"):
            t05.evaluate_cross_modal_ablation(
                records,
                t05.default_synthetic_mapping_table(),
                scenario_name="missing_ontology",
            )
        with self.assertRaisesRegex(ValueError, "Unknown paired scenario"):
            t05._build_paired_scenario("nonexistent_regime", random.Random(1))

    def test_qualification_suite_all_four_regimes(self) -> None:
        suite = t05.run_qualification_suite()
        self.assertTrue(suite["all_checks_passed"])
        self.assertFalse(suite["admits_private_cohorts"])
        self.assertFalse(suite["promotes_t05_results"])
        self.assertEqual(
            list(suite["scenarios"].keys()),
            [
                "paired_concordant_signal",
                "paired_molecular_only_no_ontology_gain",
                "paired_additive_ontology_gain",
                "unpaired_independent_null",
            ],
        )
        concordant = suite["scenarios"]["paired_concordant_signal"]
        self.assertEqual(
            concordant["disposition"], "no_incremental_ontology_gain_over_molecular_baseline"
        )
        mol_only = suite["scenarios"]["paired_molecular_only_no_ontology_gain"]
        self.assertEqual(mol_only["disposition"], "negative_transfer_prefer_single_modality")
        additive = suite["scenarios"]["paired_additive_ontology_gain"]
        self.assertEqual(additive["disposition"], "ontology_adds_independent_information")
        unpaired = suite["scenarios"]["unpaired_independent_null"]
        self.assertEqual(unpaired["status"], "blocked_unpaired_or_insufficient_groups")

    def test_cli_determinism_md013_and_overwrite_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            out1 = root / "run1"
            out2 = root / "run2"

            buf1 = io.StringIO()
            with redirect_stdout(buf1):
                rc1 = t05.main(["--out-dir", str(out1)])
            self.assertEqual(rc1, 0)
            receipt1 = json.loads(buf1.getvalue())
            self.assertTrue(receipt1["all_checks_passed"])
            self.assertFalse(receipt1["admits_private_cohorts"])
            self.assertFalse(receipt1["promotes_t05_results"])

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = t05.main(["--out-dir", str(out2)])
            self.assertEqual(rc2, 0)
            receipt2 = json.loads(buf2.getvalue())
            self.assertEqual(receipt1["artifact_sha256"], receipt2["artifact_sha256"])

            for fname in ("baseline-qualification.json", "method-spec.json", "README.md"):
                self.assertEqual((out1 / fname).read_bytes(), (out2 / fname).read_bytes())

            # Enforce MD013 (<=80 chars on prose lines) on generated README
            readme_text = (out1 / "README.md").read_text(encoding="utf-8")
            self.assertIn("offline synthetic qualification only", readme_text)
            self.assertIn("T05.results", readme_text)
            for line_no, line in enumerate(readme_text.splitlines(), start=1):
                if line.lstrip().startswith("|"):
                    continue
                self.assertLessEqual(
                    len(line), 80, f"README line {line_no} exceeds 80 chars: {line!r}"
                )

            # Refuse existing directory, existing file, and dangling symlink
            existing_file = root / "file.txt"
            existing_file.write_text("keep", encoding="utf-8")
            dangling = root / "dangling"
            dangling.symlink_to(root / "absent", target_is_directory=True)
            for target in (out1, existing_file, dangling):
                with self.subTest(target=target), self.assertRaises(FileExistsError):
                    t05.write_qualification_artifacts(target)
            self.assertEqual(existing_file.read_text(encoding="utf-8"), "keep")

            # Fail-closed if qualification check fails
            failed_suite = t05.run_qualification_suite()
            failed_suite["all_checks_passed"] = False
            with (
                patch.object(t05, "run_qualification_suite", return_value=failed_suite),
                self.assertRaisesRegex(RuntimeError, "qualification checks failed"),
            ):
                t05.write_qualification_artifacts(root / "should_fail")
            self.assertFalse((root / "should_fail").exists())


if __name__ == "__main__":
    unittest.main()
