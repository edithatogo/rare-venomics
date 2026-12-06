"""Invented administrative notes only; no clinical data or model execution."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_extraction_baselines import LiteralRule, structured_only, supplemented_baseline
from clinical_extraction_eval import Document, Evidence, benchmark_digest, score


class IncrementalBaselineTests(unittest.TestCase):
    def test_add_only_missing_units_and_count_incremental_errors(self):
        documents = {
            "dev": Document("g0", "development", "Discharged home."),
            "a": Document("g1", "evaluation", "Observation planned. Discharged home."),
            "b": Document("g2", "evaluation", "Discharged home."),
            "c": Document("g3", "evaluation", "Discharged home."),
            "d": Document("g4", "evaluation", "Sibling: Discharged home."),
            "e": Document("g5", "evaluation", "Discharged home. Discharged home."),
        }
        units = {(name, "disposition") for name in ("a", "b", "c", "d", "e")}
        observations = {
            ("a", "disposition"): Evidence(
                21, 36, "Discharged home", "present", "current", "patient"
            ),
            ("b", "disposition"): None,
            ("dev", "disposition"): None,
        }
        before = observations.copy()
        rules = {
            "disposition": (
                LiteralRule("Observation planned", "uncertain", "current", "patient"),
                LiteralRule("Discharged home", "present", "current", "patient"),
            )
        }
        reference = {
            ("a", "disposition"): Evidence(
                21, 36, "Discharged home", "present", "current", "patient"
            ),
            ("b", "disposition"): Evidence(
                0, 15, "Discharged home", "present", "current", "patient"
            ),
            ("c", "disposition"): Evidence(
                0, 15, "Discharged home", "present", "current", "patient"
            ),
            ("d", "disposition"): None,
            ("e", "disposition"): Evidence(
                0, 15, "Discharged home", "present", "current", "patient"
            ),
        }
        pin = benchmark_digest(documents, reference)
        baseline = structured_only(units, observations)
        combined = supplemented_baseline(documents, units, observations, rules)
        self.assertEqual(observations, before)
        self.assertEqual(combined[("a", "disposition")], observations[("a", "disposition")])
        self.assertIsNone(combined[("b", "disposition")])
        self.assertIsNone(combined[("e", "disposition")])
        self.assertEqual(combined.keys(), units)
        prior = score(documents, reference, baseline, pin)["disposition"]
        after = score(documents, reference, combined, pin)["disposition"]
        self.assertEqual((prior["tp"], prior["fp"], prior["fn"]), (1, 0, 3))
        self.assertEqual((after["tp"], after["fp"], after["fn"]), (2, 1, 2))
        self.assertEqual((prior["missing"], after["missing"], after["abstained"]), (3, 0, 2))
        self.assertEqual(after["precision"], 2 / 3)
        self.assertEqual(after["recall"], 0.5)

    def test_only_locked_evaluation_units_and_no_reinterpretation(self):
        documents = {
            "a": Document("g1", "evaluation", "Discharged home."),
            "dev": Document("g0", "development", "Discharged home."),
        }
        observations = {("a", "disposition"): None, ("dev", "disposition"): None}
        rules = {"disposition": (LiteralRule("", "present", "current", "patient"),)}
        self.assertEqual(supplemented_baseline(documents, set(), observations, rules), {})
        self.assertEqual(
            supplemented_baseline(documents, {("a", "disposition")}, observations, rules),
            {("a", "disposition"): None},
        )
        with self.assertRaisesRegex(ValueError, "evaluation partition"):
            supplemented_baseline(documents, {("dev", "disposition")}, observations, rules)
        with self.assertRaises(KeyError):
            supplemented_baseline(documents, {("unknown", "disposition")}, {}, rules)


if __name__ == "__main__":
    unittest.main()
