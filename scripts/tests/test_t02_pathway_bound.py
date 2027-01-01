"""Check the fixed synthetic pathway calculation and its limits."""

from __future__ import annotations

import hashlib
import json
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import t02_pathway_bound as bound

ROOT = Path(__file__).resolve().parents[2]
SUPPLEMENT = ROOT / "research/qualification/t02-synthetic-dependence-2026-12-31"
ORIGINAL = ROOT / "research/qualification/t02-discovery-null-2026-12-27"


class FixedPathwayBoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = bound.compute()

    def test_exact_receipt_and_scope(self):
        raw = (SUPPLEMENT / "fixed-icc.json").read_bytes()
        self.assertEqual(
            hashlib.sha256(raw).hexdigest(),
            "a7fbb0d95d694f1a9ad21df15b940b63f0bfa43bed45bca452c4ca22249cdfcb",
        )
        self.assertEqual((json.dumps(self.result, indent=2, sort_keys=True) + "\n").encode(), raw)
        self.assertEqual(self.result["scope"], "synthetic_complete_null_fixed_assumptions")
        self.assertIs(self.result["scientific_admission"], False)
        self.assertEqual([self.result[k] for k in ("tested", "held", "planned")], [4, 1, 5])
        self.assertEqual(Fraction(self.result["single_test_cutoff"]), Fraction(1, 100))
        self.assertEqual(Fraction(self.result["family_level"]), Fraction(1, 20))

    def test_link_to_the_existing_fixed_drift_design(self):
        design = (ORIGINAL / "design.md").read_bytes()
        self.assertEqual(
            hashlib.sha256(design).hexdigest(),
            "eca39fc8bb376598615d404537c80bbaae44a6a0ec5e989b0efc32ae7e1370a7",
        )
        report = json.loads((ORIGINAL / "synthetic.json").read_bytes())
        (drift,) = [r for r in report["rows"] if r["scenario"]["name"] == "drift"]
        self.assertEqual(report["scope"], "synthetic_complete_null")
        self.assertIs(report["scientific_admission"], False)
        self.assertEqual(report["alpha"], 0.05)
        self.assertEqual(drift["scenario"]["discovery"][1], 0.05)
        self.assertEqual(drift["scenario"]["replication"][1], 0.35)
        self.assertIn("discovery_generating", drift["results"])

    def test_all_cases_and_nested_enclosures(self):
        cases = [("0", "0"), ("1/5", "1/5"), ("1/20", "1/20"), ("7/20", "7/20"), ("7/20", "1/20")]
        rows = self.result["rows"]
        self.assertEqual(
            [(r["true_correlation"], r["fixed_assumption"], r["intervals"]) for r in rows],
            [(*case, grid) for case in cases for grid in (2048, 4096)],
        )
        for coarse, fine in zip(rows[::2], rows[1::2], strict=True):
            lower, upper = Fraction(fine["lower"]), Fraction(fine["upper"])
            self.assertLess(Fraction(coarse["lower"]), lower)
            self.assertLess(lower, upper)
            self.assertLess(upper, Fraction(coarse["upper"]))
            self.assertLess(upper - lower, Fraction(1, 1000))
            is_drift = fine["true_correlation"] != fine["fixed_assumption"]
            for row in (coarse, fine):
                self.assertIs(row["lower_exceeds_family_level"], is_drift)
                self.assertEqual(Fraction(row["lower"]) > Fraction(1, 20), is_drift)
            if fine["true_correlation"] == "0":
                self.assertLess(lower, Fraction(1, 100))
                self.assertLess(Fraction(1, 100), upper)

    def test_critical_value_and_rounding(self):
        lo, hi = map(Fraction, self.result["squared_t_cutoff"])
        self.assertLess(bound.t_equation(lo), 0)
        self.assertGreater(bound.t_equation(hi), 0)
        self.assertEqual(hi - lo, Fraction(1, 10**12))
        for x in (Fraction(1, 3), Fraction(7, 20), lo, hi):
            self.assertLessEqual(Fraction(bound.display(x, False)), x)
            self.assertGreaterEqual(Fraction(bound.display(x, True)), x)
        with self.assertRaises(ValueError):
            bound.root_bracket(lambda x: x + 1, Fraction(1))

    def test_reject_unplanned_inputs_and_inconsistent_results(self):
        with self.assertRaisesRegex(ValueError, "fixed scenario"):
            bound.weights(Fraction(7, 20), Fraction(1, 4), Fraction(8), True)
        with self.assertRaisesRegex(ValueError, "fixed grid"):
            bound.enclosure(Fraction(0), Fraction(0), 2047, (), ())
        with (
            patch.object(
                bound,
                "enclosure",
                return_value=(Fraction(1, 50), Fraction(1, 50) + Fraction(1, 10000)),
            ),
            self.assertRaisesRegex(ValueError, "independence"),
        ):
            bound.compute()
        with (
            patch.object(
                bound,
                "enclosure",
                side_effect=[
                    (Fraction(99, 10000), Fraction(101, 10000)),
                    (Fraction(98, 10000), Fraction(101, 10000)),
                ],
            ),
            self.assertRaisesRegex(ValueError, "grid refinement"),
        ):
            bound.compute()
