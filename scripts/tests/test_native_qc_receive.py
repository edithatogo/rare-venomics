"""Independent fixtures for the selected technical QC exchange."""

import gzip
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native_qc_receive import reconcile_technical_qc


class NativeQCReceiving(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.denominator = self.root / "denominator.txt"
        self.export = self.root / "native.tsv.gz"
        self.ids = [f"cg{i:08d}" for i in range(1, 6)]
        self.denominator.write_text("\n".join(self.ids) + "\n", encoding="utf-8")
        self.header = (
            "Probe_ID\tlegacy_p\tcorrected_p\tlegacy_beta\tcorrected_beta\t"
            "legacy_mask\tcorrected_mask"
        )
        self.rows = [
            [self.ids[0], ".05", ".05", ".3", ".4", "FALSE", "FALSE"],
            [self.ids[1], ".06", ".01", "NA", ".2", "TRUE", "FALSE"],
            [self.ids[2], ".01", ".01", ".5", "NA", "FALSE", "TRUE"],
            [self.ids[3], "NA", "NA", ".5", "NA", "FALSE", "TRUE"],
            [self.ids[4], ".01", ".01", "0", "1", "FALSE", "FALSE"],
            ["control", ".01", ".01", ".5", ".5", "FALSE", "FALSE"],
        ]
        self.expected = {
            "manifest_probes": 6,
            "fixed_denominator": 5,
            "legacy_valid": 2,
            "corrected_valid": 2,
            "eligible_gained": 1,
            "eligible_lost": 1,
        }
        self.write_export()

    def write_export(self):
        text = self.header + "\n" + "".join("\t".join(row) + "\n" for row in self.rows)
        self.export.write_bytes(gzip.compress(text.encode(), mtime=0))

    @staticmethod
    def pin(path):
        return {
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }

    def receive(self, expected=None, export_pin=None):
        return reconcile_technical_qc(
            self.denominator,
            self.export,
            self.pin(self.denominator),
            self.pin(self.export) if export_pin is None else export_pin,
            self.expected if expected is None else expected,
        )

    def test_matches_independent_counts_and_keeps_threshold_unaccepted(self):
        result = self.receive()
        self.assertEqual(result["counts"], self.expected)
        self.assertEqual(result["corrected_valid_fraction"], 0.4)
        self.assertFalse(result["candidate_95pct_met"])
        self.assertFalse(result["scientific_admitted"])
        self.assertFalse(result["sample_policy_accepted"])
        self.rows.reverse()
        self.write_export()
        self.assertEqual(self.receive()["counts"], self.expected)

    def test_threshold_met_does_not_admit(self):
        for row in self.rows:
            row[1:] = [".05", ".05", ".5", ".5", "FALSE", "FALSE"]
        self.write_export()
        expected = {
            **self.expected,
            "legacy_valid": 5,
            "corrected_valid": 5,
            "eligible_gained": 0,
            "eligible_lost": 0,
        }
        result = self.receive(expected=expected)
        self.assertTrue(result["candidate_95pct_met"])
        self.assertFalse(result["sample_policy_accepted"])

    def test_bad_denominator_rejected_even_with_matching_pins(self):
        for ids in ([], self.ids[::-1], [self.ids[0], self.ids[0]], ["not-a-cpg"]):
            with self.subTest(ids=ids):
                self.denominator.write_text("\n".join(ids) + "\n", encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.receive()

    def test_incomplete_duplicate_and_malformed_rows(self):
        original = [row[:] for row in self.rows]
        for rows in (
            original[1:],
            [*original, original[0]],
            [["", *original[0][1:]], *original[1:]],
            [original[0][:-1], *original[1:]],
        ):
            with self.subTest(rows=len(rows)):
                self.rows = rows
                self.write_export()
                with self.assertRaises(ValueError):
                    self.receive()
        self.rows = original
        self.header = self.header.replace("corrected_p", "incorrect_p")
        self.write_export()
        with self.assertRaises(ValueError):
            self.receive()

    def test_bad_observation_tokens_are_rejected(self):
        original = self.rows[0][:]
        for column, token in (
            (1, "-0.01"),
            (2, "Inf"),
            (3, "1.01"),
            (4, "NaN"),
            (5, "unknown"),
            (6, "TRUE"),
        ):
            with self.subTest(column=column, token=token):
                self.rows[0] = original[:]
                self.rows[0][column] = token
                self.write_export()
                with self.assertRaises(ValueError):
                    self.receive()

    def test_bad_oracle_or_stale_pin_rejected(self):
        for expected in (
            {},
            {**self.expected, "corrected_valid": 3},
            {**self.expected, "eligible_gained": True},
        ):
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                self.receive(expected=expected)
        pin = self.pin(self.export)
        self.rows.reverse()
        self.write_export()
        with self.assertRaises(ValueError):
            self.receive(export_pin=pin)
