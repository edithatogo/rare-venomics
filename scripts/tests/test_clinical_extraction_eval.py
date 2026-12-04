from __future__ import annotations

import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_extraction_eval import Document, Evidence, benchmark_digest, score


class ClinicalExtractionTests(unittest.TestCase):
    def setUp(self):
        self.docs = {
            "dev": Document("group0", "development", "A cough was reported."),
            "a": Document("group1", "evaluation", "No fever."),
            "b": Document("group2", "evaluation", "Headache was reported."),
            "c": Document("group2", "evaluation", "Fever is uncertain."),
        }
        self.fever = Evidence(0, 8, "No fever", "absent", "current", "patient")
        self.headache = Evidence(0, 8, "Headache", "present", "current", "patient")
        self.uncertain = Evidence(0, 18, "Fever is uncertain", "uncertain", "current", "patient")
        self.gold = {
            ("a", "fever"): self.fever,
            ("a", "headache"): None,
            ("b", "headache"): self.headache,
            ("b", "fever"): None,
            ("c", "fever"): self.uncertain,
        }
        self.pin = benchmark_digest(self.docs, self.gold)

    def test_exact_reference_and_locked_order(self):
        result = score(self.docs, self.gold, self.gold, self.pin)
        self.assertEqual(result["fever"]["tp"], 2)
        self.assertEqual(result["fever"]["correct_empty"], 1)
        self.assertEqual(result["fever"]["f1"], 1.0)
        self.assertEqual(result["headache"]["precision"], 1.0)
        self.assertEqual(
            benchmark_digest(
                dict(reversed(list(self.docs.items()))), dict(reversed(list(self.gold.items())))
            ),
            self.pin,
        )
        with self.assertRaisesRegex(ValueError, "benchmark digest"):
            score(self.docs, self.gold, self.gold, "0" * 64)
        changed = dict(self.gold)
        changed[("a", "fever")] = None
        with self.assertRaisesRegex(ValueError, "benchmark digest"):
            score(self.docs, changed, changed, self.pin)

    def test_errors_missing_and_abstention_are_not_dropped(self):
        predicted = {
            ("a", "fever"): replace(
                self.fever,
                start=3,
                literal="fever",
                assertion="present",
                time="historical",
                subject="other",
            ),
            ("a", "headache"): self.fever,
            ("b", "headache"): None,
            ("b", "fever"): None,
        }
        result = score(self.docs, self.gold, predicted, self.pin)
        fever = result["fever"]
        self.assertEqual((fever["tp"], fever["fp"], fever["fn"]), (0, 1, 2))
        self.assertEqual(
            (
                fever["span_errors"],
                fever["assertion_errors"],
                fever["time_errors"],
                fever["subject_errors"],
            ),
            (1, 1, 1, 1),
        )
        self.assertEqual((fever["missing"], fever["abstained"], fever["correct_empty"]), (1, 1, 1))
        self.assertEqual(fever["f1"], 0.0)
        self.assertEqual(result["headache"]["fn"], 1)
        self.assertEqual(result["headache"]["abstained"], 1)
        self.assertEqual(result["headache"]["fp"], 1)
        empty = score(self.docs, self.gold, {}, self.pin)
        self.assertIsNone(empty["fever"]["precision"])
        self.assertEqual(empty["fever"]["recall"], 0.0)
        self.assertEqual(empty["fever"]["missing"], 3)
        self.assertEqual(empty["fever"]["correct_empty"], 0)
        no_fact = {(doc, "unknown"): None for doc in ("a", "b", "c")}
        result = score(self.docs, no_fact, no_fact, benchmark_digest(self.docs, no_fact))
        self.assertIsNone(result["unknown"]["recall"])
        self.assertIsNone(result["unknown"]["f1"])

    def test_reference_and_predictions_fail_closed(self):
        for document in (
            Document("", "evaluation", "No fever."),
            Document("group0", "evaluation", "No fever."),
            Document("group1", "invalid", "No fever."),
            Document("group1", "evaluation", ""),
        ):
            with self.subTest(document=document), self.assertRaises(ValueError):
                benchmark_digest({**self.docs, "a": document}, self.gold)
        for documents in ({}, {"": self.docs["a"]}, {"dev": self.docs["dev"]}):
            with self.subTest(documents=documents), self.assertRaises(ValueError):
                benchmark_digest(documents, self.gold)
        for reference in (
            {},
            {**self.gold, ("a", ""): None},
            {**self.gold, ("dev", "fever"): None},
            {**self.gold, ("missing", "fever"): None},
        ):
            with self.subTest(reference=reference), self.assertRaises(ValueError):
                benchmark_digest(self.docs, reference)
        for bad in (
            replace(self.fever, start=-1),
            replace(self.fever, end=0),
            replace(self.fever, end=100),
            replace(self.fever, literal="false"),
            replace(self.fever, assertion="invalid"),
            replace(self.fever, time="invalid"),
            replace(self.fever, subject="invalid"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                score(self.docs, self.gold, {("a", "fever"): bad}, self.pin)
        with self.assertRaises(ValueError):
            score(self.docs, self.gold, {("a", "unregistered"): None}, self.pin)
        with self.assertRaises(ValueError):
            benchmark_digest(self.docs, {**self.gold, ("a", "fever"): replace(self.fever, end=0)})


if __name__ == "__main__":
    unittest.main()
