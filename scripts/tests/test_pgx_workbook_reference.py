"""Invented worksheet rows; no patient or source data."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pgx_workbook_reference import project_diplotypes

HEADER = {
    1: "CYP3A5 Diplotype",
    2: "Activity Score",
    3: "Coded Diplotype/Phenotype Summary",
    4: "EHR Priority Notation",
}


class WorkbookReference(unittest.TestCase):
    def test_projection_preserves_literal_labels_and_allele_counts(self):
        result = project_diplotypes(
            [
                (1, HEADER),
                (2, {1: "*3/*1", 3: "CYP3A5 Invented A"}),
                (3, {1: "*1/*1", 3: "CYP3A5 Indeterminate"}),
            ]
        )
        self.assertEqual(
            result,
            {
                "gene": "CYP3A5",
                "version": "2026-10-26",
                "diplotypes": [
                    {
                        "diplotype": "*3/*1",
                        "diplotypekey": {"*3": 1, "*1": 1},
                        "phenotype": "Invented A",
                        "source_label": "CYP3A5 Invented A",
                    },
                    {
                        "diplotype": "*1/*1",
                        "diplotypekey": {"*1": 2},
                        "phenotype": "Indeterminate",
                        "source_label": "CYP3A5 Indeterminate",
                    },
                ],
            },
        )

    def test_invalid_header_or_empty_body_rejected(self):
        for rows in (
            [],
            [(1, HEADER)],
            [(1, {**HEADER, 3: "Other"}), (2, {1: "*1/*1", 3: "CYP3A5 Invented A"})],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                project_diplotypes(rows)

    def test_malformed_rows_rejected(self):
        for invalid in (
            {1: "*1/.", 3: "CYP3A5 Invented A"},
            {1: "*1/*1", 3: None},
            {1: "*1/*1", 3: " "},
            {1: "*1/*1", 3: "CYP3A5 "},
            {1: "*1/*1", 3: "Invented A"},
            {1: "*1/*1", 3: "OTHER Invented A"},
            {1: "*1/*1", 3: "CYP3A5 Invented A", 5: "Extra"},
            {1: None, 3: "CYP3A5 Invented A"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                project_diplotypes([(1, HEADER), (2, invalid)])

    def test_duplicates_and_noncontiguous_rows_rejected(self):
        first = (2, {1: "*1/*3", 3: "CYP3A5 Invented A"})
        for second in (
            (3, {1: "*3/*1", 3: "CYP3A5 Invented B"}),
            (4, {1: "*1/*1", 3: "CYP3A5 Invented B"}),
        ):
            with self.subTest(second=second), self.assertRaises(ValueError):
                project_diplotypes([(1, HEADER), first, second])
