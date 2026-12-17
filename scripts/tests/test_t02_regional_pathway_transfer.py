#!/usr/bin/env python3
"""Offline unit tests for T02 regional/pathway E2/E3 transfer."""

from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t02_regional_pathway_transfer as transfer


def _write_tsv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def _write_selection(path: Path, ids: list[str]) -> None:
    path.write_text("\n".join(ids) + "\n", encoding="utf-8")


class TestTransferFamily(unittest.TestCase):
    def test_transfer_family_basic(self) -> None:
        discovery = [
            {
                "region_id": "r1",
                "effect": 0.5,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
                "p": 0.001,
                "bh": 0.01,
            },
            {
                "region_id": "r2",
                "effect": -0.4,
                "ci_lower": -0.6,
                "ci_upper": -0.2,
                "p": 0.002,
                "bh": 0.02,
            },
            {
                "region_id": "r3",
                "effect": 0.1,
                "ci_lower": -0.1,
                "ci_upper": 0.3,
                "p": 0.02,
                "bh": 0.03,
            },
            {
                "region_id": "r4",
                "effect": 0.2,
                "ci_lower": 0.0,
                "ci_upper": 0.4,
                "p": 0.1,
                "bh": 0.2,
            },
            {
                "region_id": "r5",
                "effect": -0.1,
                "ci_lower": -0.3,
                "ci_upper": 0.1,
                "p": 0.3,
                "bh": 0.4,
            },
        ]
        replication = [
            {
                "region_id": "r1",
                "effect": 0.45,
                "ci_lower": 0.25,
                "ci_upper": 0.65,
                "p": 0.005,
                "bh": 0.02,
            },
            {
                "region_id": "r2",
                "effect": -0.35,
                "ci_lower": -0.55,
                "ci_upper": -0.15,
                "p": 0.01,
                "bh": 0.03,
            },
            {
                "region_id": "r3",
                "effect": 0.08,
                "ci_lower": -0.12,
                "ci_upper": 0.28,
                "p": 0.03,
                "bh": 0.04,
            },
            {
                "region_id": "r4",
                "effect": 0.15,
                "ci_lower": -0.05,
                "ci_upper": 0.35,
                "p": 0.2,
                "bh": 0.3,
            },
            {
                "region_id": "r5",
                "effect": -0.05,
                "ci_lower": -0.25,
                "ci_upper": 0.15,
                "p": 0.6,
                "bh": 0.7,
            },
        ]
        selected = ["r1", "r2", "r3"]
        rows, summary = transfer.transfer_family(discovery, replication, selected)
        self.assertEqual(len(rows), 3)
        self.assertEqual(summary["discovery_tested"], 5)
        self.assertEqual(summary["replication_tested"], 5)
        self.assertEqual(summary["discovery_selected"], 3)
        self.assertEqual(summary["replication_eligible"], 3)
        self.assertEqual(summary["replication_missing"], 0)
        self.assertEqual(summary["selected_family_bh_le_0_05"], 3)
        self.assertEqual(summary["same_direction"], 3)
        self.assertEqual(summary["opposite_direction"], 0)
        self.assertEqual(summary["zero_effect_pairs"], 0)
        self.assertEqual(summary["direction_denominator"], 3)
        self.assertEqual(summary["direction_agreement"], 1.0)
        self.assertEqual(summary["correlation"]["status"], "descriptive_only")
        self.assertEqual(summary["correlation"]["pairs"], 3)

    def test_transfer_family_missing_replication(self) -> None:
        discovery = [
            {
                "region_id": "r1",
                "effect": 0.5,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
                "p": 0.001,
                "bh": 0.01,
            },
            {
                "region_id": "r2",
                "effect": -0.4,
                "ci_lower": -0.6,
                "ci_upper": -0.2,
                "p": 0.002,
                "bh": 0.02,
            },
        ]
        replication = [
            {
                "region_id": "r1",
                "effect": 0.45,
                "ci_lower": 0.25,
                "ci_upper": 0.65,
                "p": 0.005,
                "bh": 0.02,
            },
        ]
        selected = ["r1", "r2"]
        rows, summary = transfer.transfer_family(discovery, replication, selected)
        self.assertEqual(len(rows), 2)
        self.assertEqual(summary["replication_eligible"], 1)
        self.assertEqual(summary["replication_missing"], 1)
        r1_row = next(r for r in rows if r["id"] == "r1")
        self.assertEqual(r1_row["replication_status"], "eligible")
        r2_row = next(r for r in rows if r["id"] == "r2")
        self.assertEqual(r2_row["replication_status"], "not_eligible")

    def test_transfer_family_opposite_direction(self) -> None:
        discovery = [
            {
                "region_id": "r1",
                "effect": 0.5,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
                "p": 0.001,
                "bh": 0.01,
            },
            {
                "region_id": "r2",
                "effect": -0.4,
                "ci_lower": -0.6,
                "ci_upper": -0.2,
                "p": 0.002,
                "bh": 0.02,
            },
        ]
        replication = [
            {
                "region_id": "r1",
                "effect": -0.3,
                "ci_lower": -0.5,
                "ci_upper": -0.1,
                "p": 0.01,
                "bh": 0.03,
            },
            {
                "region_id": "r2",
                "effect": 0.2,
                "ci_lower": 0.0,
                "ci_upper": 0.4,
                "p": 0.05,
                "bh": 0.1,
            },
        ]
        selected = ["r1", "r2"]
        rows, summary = transfer.transfer_family(discovery, replication, selected)
        self.assertEqual(summary["same_direction"], 0)
        self.assertEqual(summary["opposite_direction"], 2)
        self.assertEqual(summary["direction_agreement"], 0.0)

    def test_transfer_family_zero_effect(self) -> None:
        discovery = [
            {
                "region_id": "r1",
                "effect": 0.0,
                "ci_lower": -0.2,
                "ci_upper": 0.2,
                "p": 0.01,
                "bh": 0.02,
            },
        ]
        replication = [
            {
                "region_id": "r1",
                "effect": 0.1,
                "ci_lower": -0.1,
                "ci_upper": 0.3,
                "p": 0.3,
                "bh": 0.5,
            },
        ]
        selected = ["r1"]
        rows, summary = transfer.transfer_family(discovery, replication, selected)
        self.assertEqual(summary["zero_effect_pairs"], 1)
        self.assertEqual(summary["direction_denominator"], 0)
        self.assertIsNone(summary["direction_agreement"])

    def test_transfer_family_invalid_selection(self) -> None:
        discovery = [
            {
                "region_id": "r1",
                "effect": 0.5,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
                "p": 0.001,
                "bh": 0.01,
            },
        ]
        replication = [
            {
                "region_id": "r1",
                "effect": 0.45,
                "ci_lower": 0.25,
                "ci_upper": 0.65,
                "p": 0.005,
                "bh": 0.02,
            },
        ]
        selected = ["r2"]
        with self.assertRaises(ValueError) as cm:
            transfer.transfer_family(discovery, replication, selected)
        self.assertIn("selection differs", str(cm.exception))

    def test_transfer_family_duplicate_discovery(self) -> None:
        discovery = [
            {
                "region_id": "r1",
                "effect": 0.5,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
                "p": 0.001,
                "bh": 0.01,
            },
            {
                "region_id": "r1",
                "effect": 0.4,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
                "p": 0.002,
                "bh": 0.02,
            },
        ]
        replication = [
            {
                "region_id": "r1",
                "effect": 0.45,
                "ci_lower": 0.25,
                "ci_upper": 0.65,
                "p": 0.005,
                "bh": 0.02,
            },
        ]
        selected = ["r1"]
        with self.assertRaises(ValueError) as cm:
            transfer.transfer_family(discovery, replication, selected)
        self.assertIn("duplicate fitted feature", str(cm.exception))


class TestAdjustBH(unittest.TestCase):
    def test_adjust_bh_basic(self) -> None:
        pvals = [0.01, 0.02, 0.03, 0.04, 0.05]
        adjusted = transfer.adjust_bh(pvals)
        self.assertEqual(len(adjusted), 5)
        self.assertTrue(all(a >= p for a, p in zip(adjusted, pvals, strict=False)))
        # BH adjusted p-values are monotonic non-decreasing in original order
        self.assertTrue(all(adjusted[i] <= adjusted[i + 1] for i in range(len(adjusted) - 1)))

    def test_adjust_bh_ties(self) -> None:
        pvals = [0.01, 0.01, 0.02]
        adjusted = transfer.adjust_bh(pvals)
        self.assertEqual(adjusted[0], adjusted[1])

    def test_adjust_bh_invalid(self) -> None:
        with self.assertRaises(ValueError):
            transfer.adjust_bh([0.01, 1.5])
        with self.assertRaises(ValueError):
            transfer.adjust_bh([0.01, float("nan")])


class TestAverageRanks(unittest.TestCase):
    def test_average_ranks_basic(self) -> None:
        values = [1.0, 2.0, 3.0]
        ranks = transfer.average_ranks(values)
        self.assertEqual(ranks, [1.0, 2.0, 3.0])

    def test_average_ranks_ties(self) -> None:
        values = [1.0, 1.0, 2.0]
        ranks = transfer.average_ranks(values)
        self.assertEqual(ranks, [1.5, 1.5, 3.0])

    def test_average_ranks_invalid(self) -> None:
        with self.assertRaises(ValueError):
            transfer.average_ranks([1.0, float("nan")])


class TestCorrelations(unittest.TestCase):
    def test_correlations_basic(self) -> None:
        left = [1.0, 2.0, 3.0, 4.0, 5.0]
        right = [1.1, 2.1, 2.9, 4.1, 5.0]
        corr = transfer.correlations(left, right)
        self.assertEqual(corr["status"], "descriptive_only")
        self.assertEqual(corr["pairs"], 5)
        self.assertGreater(corr["pearson"], 0.9)
        self.assertGreater(corr["spearman"], 0.9)

    def test_correlations_few_pairs(self) -> None:
        left = [1.0, 2.0]
        right = [1.1, 2.1]
        corr = transfer.correlations(left, right)
        self.assertEqual(corr["status"], "undefined_fewer_than_three_pairs")
        self.assertEqual(corr["pairs"], 2)

    def test_correlations_constant(self) -> None:
        left = [1.0, 1.0, 1.0]
        right = [2.0, 3.0, 4.0]
        corr = transfer.correlations(left, right)
        self.assertEqual(corr["status"], "undefined_constant_effects")

    def test_correlations_invalid_length(self) -> None:
        left = [1.0, 2.0, 3.0]
        right = [1.1, 2.1]
        with self.assertRaises(ValueError) as cm:
            transfer.correlations(left, right)
        self.assertIn("invalid paired effects", str(cm.exception))

    def test_correlations_nonfinite(self) -> None:
        left = [1.0, 2.0, float("nan")]
        right = [1.1, 2.1, 3.1]
        with self.assertRaises(ValueError) as cm:
            transfer.correlations(left, right)
        self.assertIn("invalid paired effects", str(cm.exception))


class TestRunTransferIntegration(unittest.TestCase):
    def test_full_transfer_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Write synthetic discovery region results
            disc_regions = [
                {
                    "region_id": "r1",
                    "effect": 0.5,
                    "ci_lower": 0.3,
                    "ci_upper": 0.7,
                    "p": 0.001,
                    "bh": 0.01,
                },
                {
                    "region_id": "r2",
                    "effect": -0.4,
                    "ci_lower": -0.6,
                    "ci_upper": -0.2,
                    "p": 0.002,
                    "bh": 0.02,
                },
                {
                    "region_id": "r3",
                    "effect": 0.1,
                    "ci_lower": -0.1,
                    "ci_upper": 0.3,
                    "p": 0.2,
                    "bh": 0.3,
                },
            ]
            repl_regions = [
                {
                    "region_id": "r1",
                    "effect": 0.45,
                    "ci_lower": 0.25,
                    "ci_upper": 0.65,
                    "p": 0.005,
                    "bh": 0.02,
                },
                {
                    "region_id": "r2",
                    "effect": -0.35,
                    "ci_lower": -0.55,
                    "ci_upper": -0.15,
                    "p": 0.01,
                    "bh": 0.03,
                },
            ]
            disc_pathways = [
                {
                    "pathway_id": "p1",
                    "effect": 0.6,
                    "ci_lower": 0.4,
                    "ci_upper": 0.8,
                    "p": 0.0005,
                    "bh": 0.005,
                },
                {
                    "pathway_id": "p2",
                    "effect": -0.3,
                    "ci_lower": -0.5,
                    "ci_upper": -0.1,
                    "p": 0.005,
                    "bh": 0.02,
                },
            ]
            repl_pathways = [
                {
                    "pathway_id": "p1",
                    "effect": 0.55,
                    "ci_lower": 0.35,
                    "ci_upper": 0.75,
                    "p": 0.002,
                    "bh": 0.01,
                },
            ]
            _write_tsv(tmp_path / "disc_regions.tsv", disc_regions, list(disc_regions[0].keys()))
            _write_tsv(tmp_path / "repl_regions.tsv", repl_regions, list(repl_regions[0].keys()))
            _write_tsv(tmp_path / "disc_pathways.tsv", disc_pathways, list(disc_pathways[0].keys()))
            _write_tsv(tmp_path / "repl_pathways.tsv", repl_pathways, list(repl_pathways[0].keys()))
            _write_selection(tmp_path / "frozen_regions.txt", ["r1", "r2"])
            _write_selection(tmp_path / "frozen_pathways.txt", ["p1", "p2"])
            out_dir = tmp_path / "transfer_out"
            result = transfer.run_transfer(
                tmp_path / "disc_regions.tsv",
                tmp_path / "repl_regions.tsv",
                tmp_path / "disc_pathways.tsv",
                tmp_path / "repl_pathways.tsv",
                tmp_path / "frozen_regions.txt",
                tmp_path / "frozen_pathways.txt",
                out_dir,
            )
            self.assertEqual(result["scope"], transfer.SCOPE_LABEL)
            self.assertEqual(result["real_clinical_data"], False)
            self.assertEqual(result["promotes_t02_results"], False)
            self.assertIn("region_transfer", result)
            self.assertIn("pathway_transfer", result)
            self.assertIn("input_sha256", result)
            self.assertIn("output_sha256", result)
            self.assertTrue((out_dir / "region-transfer.tsv").exists())
            self.assertTrue((out_dir / "pathway-transfer.tsv").exists())
            self.assertTrue((out_dir / "transfer-receipt.json").exists())

    def test_load_results_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Missing required column
            bad_rows = [
                {"region_id": "r1", "effect": 0.5, "ci_lower": 0.3}
            ]  # missing ci_upper, p, bh
            _write_tsv(tmp_path / "bad.tsv", bad_rows, list(bad_rows[0].keys()))
            with self.assertRaises(ValueError) as cm:
                transfer.run_transfer(
                    tmp_path / "bad.tsv",
                    tmp_path / "bad.tsv",
                    tmp_path / "bad.tsv",
                    tmp_path / "bad.tsv",
                    tmp_path / "bad.txt",
                    tmp_path / "bad.txt",
                    tmp_path / "out",
                )
            self.assertIn("missing required columns", str(cm.exception))

    def test_load_results_numeric_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # NaN in effect
            bad_rows = [
                {
                    "region_id": "r1",
                    "effect": "nan",
                    "ci_lower": 0.3,
                    "ci_upper": 0.7,
                    "p": 0.001,
                    "bh": 0.01,
                }
            ]
            _write_tsv(tmp_path / "bad.tsv", bad_rows, list(bad_rows[0].keys()))
            with self.assertRaises(ValueError) as cm:
                transfer.run_transfer(
                    tmp_path / "bad.tsv",
                    tmp_path / "bad.tsv",
                    tmp_path / "bad.tsv",
                    tmp_path / "bad.tsv",
                    tmp_path / "bad.txt",
                    tmp_path / "bad.txt",
                    tmp_path / "out1",
                )
            self.assertIn("non-finite effect", str(cm.exception))

            # Inf in ci_upper
            bad_rows[0]["effect"] = 0.5
            bad_rows[0]["ci_upper"] = "inf"
            _write_tsv(tmp_path / "bad2.tsv", bad_rows, list(bad_rows[0].keys()))
            with self.assertRaises(ValueError) as cm:
                transfer.run_transfer(
                    tmp_path / "bad2.tsv",
                    tmp_path / "bad2.tsv",
                    tmp_path / "bad2.tsv",
                    tmp_path / "bad2.tsv",
                    tmp_path / "bad.txt",
                    tmp_path / "bad.txt",
                    tmp_path / "out2",
                )
            self.assertIn("non-finite ci_upper", str(cm.exception))

            # p out of bounds
            bad_rows[0]["ci_upper"] = 0.7
            bad_rows[0]["p"] = 1.5
            _write_tsv(tmp_path / "bad3.tsv", bad_rows, list(bad_rows[0].keys()))
            with self.assertRaises(ValueError) as cm:
                transfer.run_transfer(
                    tmp_path / "bad3.tsv",
                    tmp_path / "bad3.tsv",
                    tmp_path / "bad3.tsv",
                    tmp_path / "bad3.tsv",
                    tmp_path / "bad.txt",
                    tmp_path / "bad.txt",
                    tmp_path / "out3",
                )
            self.assertIn("p out of bounds [0,1]", str(cm.exception))

            # bh out of bounds (negative)
            bad_rows[0]["p"] = 0.001
            bad_rows[0]["bh"] = -0.1
            _write_tsv(tmp_path / "bad4.tsv", bad_rows, list(bad_rows[0].keys()))
            with self.assertRaises(ValueError) as cm:
                transfer.run_transfer(
                    tmp_path / "bad4.tsv",
                    tmp_path / "bad4.tsv",
                    tmp_path / "bad4.tsv",
                    tmp_path / "bad4.tsv",
                    tmp_path / "bad.txt",
                    tmp_path / "bad.txt",
                    tmp_path / "out4",
                )
            self.assertIn("bh out of bounds [0,1]", str(cm.exception))

    def test_load_results_empty_tsv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Empty TSV file
            (tmp_path / "empty.tsv").write_text("", encoding="utf-8")
            _write_tsv(
                tmp_path / "good.tsv",
                [
                    {
                        "region_id": "r1",
                        "effect": 0.5,
                        "ci_lower": 0.3,
                        "ci_upper": 0.7,
                        "p": 0.001,
                        "bh": 0.01,
                    }
                ],
                ["region_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_selection(tmp_path / "good.txt", ["r1"])
            with self.assertRaises(ValueError) as cm:
                transfer.run_transfer(
                    tmp_path / "empty.tsv",
                    tmp_path / "good.tsv",
                    tmp_path / "good.tsv",
                    tmp_path / "good.tsv",
                    tmp_path / "good.txt",
                    tmp_path / "good.txt",
                    tmp_path / "out",
                )
            self.assertIn("empty or invalid TSV", str(cm.exception))

    def test_load_results_missing_id_column(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Missing id column
            bad_rows = [
                {
                    "effect": 0.5,
                    "ci_lower": 0.3,
                    "ci_upper": 0.7,
                    "p": 0.001,
                    "bh": 0.01,
                }
            ]
            _write_tsv(tmp_path / "bad.tsv", bad_rows, list(bad_rows[0].keys()))
            _write_tsv(
                tmp_path / "good.tsv",
                [
                    {
                        "region_id": "r1",
                        "effect": 0.5,
                        "ci_lower": 0.3,
                        "ci_upper": 0.7,
                        "p": 0.001,
                        "bh": 0.01,
                    }
                ],
                ["region_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_selection(tmp_path / "good.txt", ["r1"])
            with self.assertRaises(ValueError) as cm:
                transfer.run_transfer(
                    tmp_path / "bad.tsv",
                    tmp_path / "good.tsv",
                    tmp_path / "good.tsv",
                    tmp_path / "good.tsv",
                    tmp_path / "good.txt",
                    tmp_path / "good.txt",
                    tmp_path / "out",
                )
            self.assertIn("missing id column", str(cm.exception))

    def test_load_results_invalid_conversion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Invalid value (non-numeric string)
            bad_rows = [
                {
                    "region_id": "r1",
                    "effect": "not_a_number",
                    "ci_lower": 0.3,
                    "ci_upper": 0.7,
                    "p": 0.001,
                    "bh": 0.01,
                }
            ]
            _write_tsv(tmp_path / "bad.tsv", bad_rows, list(bad_rows[0].keys()))
            _write_tsv(
                tmp_path / "good.tsv",
                [
                    {
                        "region_id": "r1",
                        "effect": 0.5,
                        "ci_lower": 0.3,
                        "ci_upper": 0.7,
                        "p": 0.001,
                        "bh": 0.01,
                    }
                ],
                ["region_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_selection(tmp_path / "good.txt", ["r1"])
            with self.assertRaises(ValueError) as cm:
                transfer.run_transfer(
                    tmp_path / "bad.tsv",
                    tmp_path / "good.tsv",
                    tmp_path / "good.tsv",
                    tmp_path / "good.tsv",
                    tmp_path / "good.txt",
                    tmp_path / "good.txt",
                    tmp_path / "out",
                )
            self.assertIn("invalid effect", str(cm.exception))

    def test_load_selection_duplicate_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _write_tsv(
                tmp_path / "good_regions.tsv",
                [
                    {
                        "region_id": "r1",
                        "effect": 0.5,
                        "ci_lower": 0.3,
                        "ci_upper": 0.7,
                        "p": 0.001,
                        "bh": 0.01,
                    },
                    {
                        "region_id": "r2",
                        "effect": 0.5,
                        "ci_lower": 0.3,
                        "ci_upper": 0.7,
                        "p": 0.001,
                        "bh": 0.01,
                    },
                ],
                ["region_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_tsv(
                tmp_path / "good_pathways.tsv",
                [
                    {
                        "pathway_id": "p1",
                        "effect": 0.5,
                        "ci_lower": 0.3,
                        "ci_upper": 0.7,
                        "p": 0.001,
                        "bh": 0.01,
                    },
                ],
                ["pathway_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            # Duplicate ids in region selection file
            _write_selection(tmp_path / "bad_regions.txt", ["r1", "r1"])
            _write_selection(tmp_path / "good_regions.txt", ["r1"])
            _write_selection(tmp_path / "good_pathways.txt", ["p1"])
            with self.assertRaises(ValueError) as cm:
                transfer.run_transfer(
                    tmp_path / "good_regions.tsv",
                    tmp_path / "good_regions.tsv",
                    tmp_path / "good_pathways.tsv",
                    tmp_path / "good_pathways.tsv",
                    tmp_path / "bad_regions.txt",
                    tmp_path / "good_pathways.txt",
                    tmp_path / "out",
                )
            self.assertIn("duplicate ids in selection file", str(cm.exception))

    def test_empty_selection_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Empty selection file should be allowed when discovery has no BH <= 0.05
            (tmp_path / "empty.txt").write_text("", encoding="utf-8")
            _write_tsv(
                tmp_path / "disc.tsv",
                [
                    {
                        "region_id": "r1",
                        "effect": 0.5,
                        "ci_lower": 0.3,
                        "ci_upper": 0.7,
                        "p": 0.1,
                        "bh": 0.2,  # > 0.05, so not selected
                    }
                ],
                ["region_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_tsv(
                tmp_path / "repl.tsv",
                [
                    {
                        "region_id": "r1",
                        "effect": 0.45,
                        "ci_lower": 0.25,
                        "ci_upper": 0.65,
                        "p": 0.005,
                        "bh": 0.02,
                    }
                ],
                ["region_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_tsv(
                tmp_path / "disc_p.tsv",
                [
                    {
                        "pathway_id": "p1",
                        "effect": 0.6,
                        "ci_lower": 0.4,
                        "ci_upper": 0.8,
                        "p": 0.1,
                        "bh": 0.2,  # > 0.05, so not selected
                    }
                ],
                ["pathway_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_tsv(
                tmp_path / "repl_p.tsv",
                [
                    {
                        "pathway_id": "p1",
                        "effect": 0.55,
                        "ci_lower": 0.35,
                        "ci_upper": 0.75,
                        "p": 0.002,
                        "bh": 0.01,
                    }
                ],
                ["pathway_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            # Should not raise an error
            result = transfer.run_transfer(
                tmp_path / "disc.tsv",
                tmp_path / "repl.tsv",
                tmp_path / "disc_p.tsv",
                tmp_path / "repl_p.tsv",
                tmp_path / "empty.txt",
                tmp_path / "empty.txt",
                tmp_path / "out",
            )
            self.assertEqual(
                result["region_transfer"]["status"], "empty_selection_no_selected_family_test"
            )
            self.assertEqual(
                result["pathway_transfer"]["status"], "empty_selection_no_selected_family_test"
            )

    def test_main_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _write_tsv(
                tmp_path / "disc_regions.tsv",
                [
                    {
                        "region_id": "r1",
                        "effect": 0.5,
                        "ci_lower": 0.3,
                        "ci_upper": 0.7,
                        "p": 0.001,
                        "bh": 0.01,
                    },
                    {
                        "region_id": "r2",
                        "effect": -0.4,
                        "ci_lower": -0.6,
                        "ci_upper": -0.2,
                        "p": 0.002,
                        "bh": 0.02,
                    },
                ],
                ["region_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_tsv(
                tmp_path / "repl_regions.tsv",
                [
                    {
                        "region_id": "r1",
                        "effect": 0.45,
                        "ci_lower": 0.25,
                        "ci_upper": 0.65,
                        "p": 0.005,
                        "bh": 0.02,
                    },
                    {
                        "region_id": "r2",
                        "effect": -0.35,
                        "ci_lower": -0.55,
                        "ci_upper": -0.15,
                        "p": 0.01,
                        "bh": 0.03,
                    },
                ],
                ["region_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_tsv(
                tmp_path / "disc_pathways.tsv",
                [
                    {
                        "pathway_id": "p1",
                        "effect": 0.6,
                        "ci_lower": 0.4,
                        "ci_upper": 0.8,
                        "p": 0.0005,
                        "bh": 0.005,
                    },
                ],
                ["pathway_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_tsv(
                tmp_path / "repl_pathways.tsv",
                [
                    {
                        "pathway_id": "p1",
                        "effect": 0.55,
                        "ci_lower": 0.35,
                        "ci_upper": 0.75,
                        "p": 0.002,
                        "bh": 0.01,
                    },
                ],
                ["pathway_id", "effect", "ci_lower", "ci_upper", "p", "bh"],
            )
            _write_selection(tmp_path / "frozen_regions.txt", ["r1", "r2"])
            _write_selection(tmp_path / "frozen_pathways.txt", ["p1"])
            out_dir = tmp_path / "transfer_out"
            argv = [
                "--discovery-regions",
                str(tmp_path / "disc_regions.tsv"),
                "--replication-regions",
                str(tmp_path / "repl_regions.tsv"),
                "--discovery-pathways",
                str(tmp_path / "disc_pathways.tsv"),
                "--replication-pathways",
                str(tmp_path / "repl_pathways.tsv"),
                "--frozen-region-selection",
                str(tmp_path / "frozen_regions.txt"),
                "--frozen-pathway-selection",
                str(tmp_path / "frozen_pathways.txt"),
                "--out-dir",
                str(out_dir),
            ]
            self.assertEqual(transfer.main(argv), 0)
            self.assertTrue((out_dir / "region-transfer.tsv").exists())
            self.assertTrue((out_dir / "pathway-transfer.tsv").exists())
            self.assertTrue((out_dir / "transfer-receipt.json").exists())


if __name__ == "__main__":
    unittest.main()
