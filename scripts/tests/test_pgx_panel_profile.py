"""Invented reference table shapes; no source labels or clinical data."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pgx_workbook_reference import profile_diplotypes


def header(gene):
    return {
        1: f"{gene} Diplotype",
        2: "Activity Score",
        3: "Coded Diplotype/Phenotype Summary",
        4: "EHR Priority Notation",
    }


class PanelProfile(unittest.TestCase):
    def test_supported_shapes_return_counts_not_values(self):
        for gene in ("CYP3A5", "TPMT", "NUDT15", "DPYD", "CYP2C19"):
            with self.subTest(gene=gene):
                receipt = profile_diplotypes(
                    [
                        (1, header(gene)),
                        (2, {1: "*1/*3", 2: "0", 3: f"{gene} invented"}),
                        (3, {1: "*1/*1", 3: f"{gene} unknown", 2: None}),
                    ],
                    gene,
                )
                self.assertEqual(receipt["status"], "simple_literal_shape_observed")
                self.assertEqual(receipt["rows"], 2)
                self.assertEqual(receipt["simple_pairs"], 2)
                self.assertEqual(receipt["activity_score_present_rows"], 1)
                self.assertFalse(receipt["native_support_admitted"])
                self.assertNotIn("invented", repr(receipt))
                self.assertNotIn("*1/*3", repr(receipt))

    def test_mixed_shapes_record_all_holds(self):
        receipt = profile_diplotypes(
            [
                (1, header("TPMT")),
                (2, {1: "*1/*3", 3: "TPMT invented"}),
                (3, {1: "*3/*1", 3: "OTHER invented", 5: "extra"}),
                (5, {1: "*1/.", 3: "TPMT "}),
                (6, {1: None, 3: None}),
                (7, {1: "other literal", 3: "TPMT invented"}),
                (8, {1: " ", 3: "TPMT invented"}),
            ],
            "TPMT",
        )
        self.assertEqual(receipt["status"], "held_non_simple_or_invalid_shape")
        self.assertEqual(receipt["rows"], 6)
        self.assertEqual(receipt["simple_pairs"], 2)
        self.assertEqual(receipt["non_simple_or_missing_pairs"], 4)
        self.assertEqual(receipt["missing_pairs"], 2)
        self.assertEqual(receipt["non_simple_two_token_pairs"], 1)
        self.assertEqual(receipt["non_simple_other_pairs"], 1)
        self.assertEqual(receipt["duplicate_simple_pairs"], 1)
        self.assertEqual(receipt["invalid_label_rows"], 3)
        self.assertEqual(receipt["unexpected_column_rows"], 1)
        self.assertEqual(receipt["noncontiguous_rows"], 1)

    def test_unselected_gene_bad_header_and_empty_table_rejected(self):
        for gene, rows in (
            (
                "bad/gene",
                [(1, header("bad/gene")), (2, {1: "*1/*1", 3: "bad/gene invented"})],
            ),
            ("TPMT", []),
            ("TPMT", [(1, header("NUDT15"))]),
            ("TPMT", [(1, header("TPMT"))]),
        ):
            with self.subTest(gene=gene, rows=rows), self.assertRaises(ValueError):
                profile_diplotypes(rows, gene)
