"""Paired comparator regression tests on invented administrative documents."""

from __future__ import annotations

import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_extraction_eval import Document, Evidence, benchmark_digest, paired_score


class PairedTests(unittest.TestCase):
    def setUp(self):
        self.documents = {
            "dev": Document("development-group", "development", "Home."),
            "a": Document("g1", "evaluation", "Home."),
            "b": Document("g1", "evaluation", "Home."),
            "c": Document("g2", "evaluation", "Home."),
            "d": Document("g3", "evaluation", "Review pending."),
            "e": Document("g3", "evaluation", "Home."),
        }
        self.home = Evidence(0, 4, "Home", "present", "current", "patient")
        self.wrong = replace(self.home, subject="other")
        self.reference = {
            ("a", "disposition"): self.home,
            ("b", "disposition"): self.home,
            ("c", "disposition"): self.home,
            ("d", "disposition"): None,
            ("e", "disposition"): self.home,
            ("a", "transport"): None,
        }
        self.baseline = {
            ("a", "disposition"): self.home,
            ("c", "disposition"): self.home,
            ("e", "disposition"): self.wrong,
        }
        self.candidate = {
            ("a", "disposition"): self.home,
            ("b", "disposition"): self.home,
            ("c", "disposition"): None,
            ("d", "disposition"): None,
            ("e", "disposition"): self.wrong,
            ("a", "transport"): None,
        }
        self.pin = benchmark_digest(self.documents, self.reference)

    def test_paired_transitions_and_group_deletion_range(self):
        result = paired_score(
            self.documents, self.reference, self.baseline, self.candidate, self.pin
        )
        field = result["disposition"]
        self.assertEqual(field["units"], 5)
        self.assertEqual(field["declared_groups"], 3)
        self.assertEqual(
            (
                field["both_correct"],
                field["baseline_only_correct"],
                field["candidate_only_correct"],
                field["neither_correct"],
            ),
            (1, 1, 2, 1),
        )
        self.assertEqual(field["exact_agreement_delta"], 1 / 5)
        # Delete each whole group, not each individual document or unit.
        self.assertEqual(field["leave_one_group_out_delta_range"], (0.0, 0.5))
        self.assertEqual(field["baseline"]["missing"], 2)
        self.assertEqual(field["candidate"]["missing"], 0)
        self.assertEqual(field["candidate"]["correct_empty"], 1)
        self.assertEqual(field["candidate"]["subject_errors"], 1)
        self.assertEqual(field["candidate"]["fp"], 1)
        single = result["transport"]
        self.assertEqual(single["declared_groups"], 1)
        self.assertEqual(single["candidate_only_correct"], 1)
        self.assertEqual(single["exact_agreement_delta"], 1.0)
        self.assertIsNone(single["leave_one_group_out_delta_range"])

    def test_identical_predictions_and_input_order(self):
        result = paired_score(
            self.documents, self.reference, self.baseline, self.baseline, self.pin
        )
        field = result["disposition"]
        self.assertEqual(field["both_correct"], 2)
        self.assertEqual(field["neither_correct"], 3)
        self.assertEqual(field["exact_agreement_delta"], 0.0)
        self.assertEqual(field["leave_one_group_out_delta_range"], (0.0, 0.0))
        self.assertEqual(
            result,
            paired_score(
                dict(reversed(list(self.documents.items()))),
                dict(reversed(list(self.reference.items()))),
                dict(reversed(list(self.baseline.items()))),
                self.baseline,
                self.pin,
            ),
        )

    def test_existing_validation_and_locked_reference_remain_required(self):
        with self.assertRaisesRegex(ValueError, "benchmark digest"):
            paired_score(self.documents, self.reference, self.baseline, self.candidate, "0" * 64)
        with self.assertRaisesRegex(ValueError, "outside locked reference"):
            paired_score(
                self.documents, self.reference, {("dev", "disposition"): None}, {}, self.pin
            )
        with self.assertRaisesRegex(ValueError, "source literal mismatch"):
            paired_score(
                self.documents,
                self.reference,
                {},
                {("a", "disposition"): replace(self.home, literal="Bad")},
                self.pin,
            )


if __name__ == "__main__":
    unittest.main()
