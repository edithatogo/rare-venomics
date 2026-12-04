from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_extraction_baselines import LiteralRule, literal_baseline, structured_only
from clinical_extraction_eval import Document, Evidence, benchmark_digest, score


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.docs = {
            "dev": Document("d0", "development", "No fever."),
            "a": Document("d1", "evaluation", "No fever."),
            "b": Document("d2", "evaluation", "Headache was reported."),
            "c": Document("d3", "evaluation", "Fever is uncertain."),
            "d": Document("d4", "evaluation", "No fever. No fever."),
            "e": Document("d5", "evaluation", "No feverish sensation."),
        }
        self.units = {(name, "fever") for name in ("a", "b", "c", "d", "e")}
        self.absent = Evidence(0, 8, "No fever", "absent", "current", "patient")
        self.uncertain = Evidence(0, 18, "Fever is uncertain", "uncertain", "current", "patient")
        self.rules = {
            "fever": (
                LiteralRule("No fever", "absent", "current", "patient"),
                LiteralRule("Fever is uncertain", "uncertain", "current", "patient"),
            )
        }

    def test_structured_baseline_preserves_missing_and_explicit_empty(self):
        observations = {
            ("a", "fever"): self.absent,
            ("b", "fever"): None,
            ("dev", "fever"): self.absent,
        }
        result = structured_only(self.units, observations)
        self.assertEqual(result, {("a", "fever"): self.absent, ("b", "fever"): None})

    def test_literal_baseline_and_scoring(self):
        result = literal_baseline(self.docs, self.units, self.rules)
        self.assertEqual(
            result,
            {
                ("a", "fever"): self.absent,
                ("b", "fever"): None,
                ("c", "fever"): self.uncertain,
                ("d", "fever"): None,
                ("e", "fever"): None,
            },
        )
        gold = {
            ("a", "fever"): self.absent,
            ("b", "fever"): None,
            ("c", "fever"): self.uncertain,
            ("d", "fever"): self.absent,
            ("e", "fever"): None,
        }
        metrics = score(self.docs, gold, result, benchmark_digest(self.docs, gold))["fever"]
        self.assertEqual((metrics["tp"], metrics["fp"], metrics["fn"]), (2, 0, 1))
        self.assertEqual(metrics["abstained"], 3)
        self.assertEqual(metrics["recall"], 2 / 3)
        self.assertEqual(metrics["f1"], 0.8)
        self.assertEqual(literal_baseline(self.docs, self.units, {}), dict.fromkeys(self.units))

    def test_conflicting_rules_and_invalid_inputs(self):
        both = {
            "fever": (
                *self.rules["fever"],
                LiteralRule("fever", "present", "current", "patient"),
            )
        }
        self.assertIsNone(literal_baseline(self.docs, {("a", "fever")}, both)[("a", "fever")])
        with self.assertRaises(ValueError):
            literal_baseline(self.docs, {("dev", "fever")}, self.rules)
        with self.assertRaises(KeyError):
            literal_baseline(self.docs, {("missing", "fever")}, self.rules)
        with self.assertRaises(ValueError):
            literal_baseline(
                self.docs,
                self.units,
                {"fever": (LiteralRule(" ", "present", "unknown", "unknown"),)},
            )
