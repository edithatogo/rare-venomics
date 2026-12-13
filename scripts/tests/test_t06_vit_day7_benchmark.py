"""Invented-fixture regressions for the synthetic-only T06 helper."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from decimal import ROUND_DOWN, Overflow, Underflow, localcontext
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t06_vit_day7_benchmark as vit

SAMPLES = "assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,Day7\nB1,P2,baseline\nB2,P2,Day7\n"
MATRIX = "gene_symbol,A1,A2,B1,B2\nG1,10,12.5,5,4\nG2,1,1,2,3\n"


class T06VitBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def run_fixture(self, samples=SAMPLES, matrix=MATRIX, **overrides):
        sample_path, matrix_path = self.root / "samples.csv", self.root / "matrix.csv"
        sample_path.write_text(samples, encoding="utf-8")
        matrix_path.write_text(matrix, encoding="utf-8")
        kwargs = {
            "expected_sample_sha256": hashlib.sha256(samples.encode()).hexdigest(),
            "expected_matrix_sha256": hashlib.sha256(matrix.encode()).hexdigest(),
            "expected_pairs": 2,
            "expected_genes": ["G1", "G2"],
        }
        kwargs.update(overrides)
        return vit.summarize_synthetic_csv(sample_path, matrix_path, **kwargs)

    def test_nonzero_arithmetic_scope_and_preserved_controls(self):
        result = self.run_fixture()
        self.assertEqual(
            result["genes"],
            [
                {
                    "gene_symbol": "G1",
                    "n_pairs": 2,
                    "median_diff": "0.75",
                    "mean_diff": "0.75",
                    "n_positive": 1,
                    "n_negative": 1,
                    "n_zero": 0,
                },
                {
                    "gene_symbol": "G2",
                    "n_pairs": 2,
                    "median_diff": "0.5",
                    "mean_diff": "0.5",
                    "n_positive": 1,
                    "n_negative": 0,
                    "n_zero": 1,
                },
            ],
        )
        self.assertFalse(result["source_export_qualified"])
        self.assertFalse(result["real_source_run"])
        self.assertEqual(result["scope"], "caller_declared_synthetic_fixture")
        controls = vit.verify_synthetic_controls(self.root / "controls")
        for key in (
            "known_nonzero_arithmetic_passed",
            "equal_visits_zero_passed",
            "visit_swap_sign_reversal_passed",
            "column_permutation_invariance_passed",
        ):
            self.assertIs(controls[key], True)
        self.assertEqual(controls["fixtures"]["forward"]["genes"], result["genes"])

    def test_odd_median_and_labelled_sample_permutation(self):
        result = self.run_fixture(
            samples=SAMPLES + "C1,P3,baseline\nC2,P3,Day7\n",
            matrix="gene_symbol,A1,A2,B1,B2,C1,C2\nG1,1,2,3,3,5,4\n",
            expected_pairs=3,
            expected_genes=["G1"],
        )
        self.assertEqual(result["genes"][0]["median_diff"], "0")
        reordered = (
            "visit,person_id,assay_id\nDay7,P2,B2\nbaseline,P1,A1\nDay7,P1,A2\nbaseline,P2,B1\n"
        )
        self.assertEqual(self.run_fixture(samples=reordered)["genes"], self.run_fixture()["genes"])

    def test_both_pins_are_mandatory_and_bind_actual_bytes(self):
        for key in ("expected_sample_sha256", "expected_matrix_sha256"):
            for bad_pin in (None, "", "Z" * 64, "0" * 64):
                with self.subTest(key=key, pin=bad_pin), self.assertRaises(ValueError):
                    self.run_fixture(**{key: bad_pin})
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            self.run_fixture(
                samples=SAMPLES.replace("P1", "P9"),
                expected_sample_sha256=hashlib.sha256(SAMPLES.encode()).hexdigest(),
            )
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            self.run_fixture(
                matrix=MATRIX.replace("12.5", "22.5"),
                expected_matrix_sha256=hashlib.sha256(MATRIX.encode()).hexdigest(),
            )

    def test_closed_header_and_row_contracts(self):
        bad_samples = [
            "",
            SAMPLES.replace("assay_id,person_id,visit", "assay_id,person_id,person_id"),
            SAMPLES.replace("assay_id,person_id,visit", "assay_id,,visit"),
            SAMPLES.replace("assay_id,person_id,visit", "assay_id, person_id,visit"),
            SAMPLES.replace("person_id", "unknown"),
            SAMPLES.replace("A1,P1,baseline", "A1,P1,baseline,extra"),
            SAMPLES.replace("A1,P1,baseline", "A1,P1"),
            SAMPLES.replace("assay_id,person_id,visit", "assay_id,person_id,visit,extra"),
        ]
        for index, samples in enumerate(bad_samples):
            with self.subTest(sample=index), self.assertRaises(ValueError):
                self.run_fixture(samples=samples)
        bad_matrices = [
            "",
            MATRIX.replace("gene_symbol,A1,A2,B1,B2", "gene_symbol,A1,A2,B1,A2"),
            MATRIX.replace("gene_symbol,A1,A2,B1,B2", "gene_symbol,A1,A2,B1,unknown"),
            "gene_symbol,A1,A2,B1,B2,extra\nG1,10,12.5,5,4,99\nG2,1,1,2,3,99\n",
            "gene_symbol,A1,A2,B1\nG1,10,12.5,5\nG2,1,1,2\n",
            MATRIX.replace("G1,10,12.5,5,4", "G1,10,12.5,5,4,99"),
            MATRIX.replace("G1,10,12.5,5,4", "G1,10,12.5,5"),
        ]
        for index, matrix in enumerate(bad_matrices):
            with self.subTest(matrix=index), self.assertRaises(ValueError):
                self.run_fixture(matrix=matrix)

    def test_no_silent_person_exclusions_or_duplicate_keys(self):
        cases = [
            (SAMPLES + "C1,P3,baseline\n", "Every declared person"),
            (SAMPLES + "C1,P3,baseline\nC2,P3,Day7\n", "Expected 2"),
            (SAMPLES.replace("A2,P1,Day7", "A1,P1,Day7"), "Duplicate assay_id"),
            (SAMPLES.replace("A2,P1,Day7", "A2,P1,baseline"), "Duplicate baseline"),
            (SAMPLES.replace("A2,P1,Day7", "A2,P1,unknown"), "Invalid sample"),
            (SAMPLES.replace("A2,P1,Day7", "A2,,Day7"), "Invalid sample"),
            (SAMPLES.replace("A2,P1,Day7", " A2,P1,Day7"), "Invalid sample"),
            ("assay_id,person_id,visit\n", "Expected 2"),
        ]
        for samples, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                self.run_fixture(samples=samples)

    def test_exact_gene_axis_and_valid_numeric_cells(self):
        for genes in (
            [],
            ["G1", "G1"],
            [""],
            [" G1"],
            [None],
            "G1",
            ["G2", "G1"],
            ["G1"],
            ["G1", "G2", "G3"],
        ):
            with self.subTest(genes=genes), self.assertRaises(ValueError):
                self.run_fixture(expected_genes=genes)
        for pairs in (0, -1, True, 1.0, 1):
            with self.subTest(pairs=pairs), self.assertRaises(ValueError):
                self.run_fixture(expected_pairs=pairs)
        for matrix in (
            MATRIX.replace("G2,1,1,2,3", "G1,1,1,2,3"),
            MATRIX.replace("G2,1,1,2,3\n", ""),
            MATRIX + "G3,1,2,3,4\n",
            "gene_symbol,A1,A2,B1,B2\n",
        ):
            with self.subTest(matrix=matrix), self.assertRaisesRegex(ValueError, "gene axis"):
                self.run_fixture(matrix=matrix)
        for value, message in (
            ("", "Missing numeric"),
            ("abc", "Invalid decimal"),
            ("NaN", "Non-finite"),
            ("Infinity", "Non-finite"),
        ):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, message):
                self.run_fixture(matrix=MATRIX.replace("12.5", value))

    def test_legacy_entry_rejects_before_file_access_and_cli_is_synthetic_only(self):
        with patch.object(Path, "read_bytes", side_effect=AssertionError("Unexpected input read")):
            with self.assertRaisesRegex(ValueError, "not admitted"):
                vit.run_day7_benchmark(Path("unread-samples.csv"), Path("unread-matrix.csv"))
        for arguments in (
            ["--verify-controls", "--work-dir", str(self.root / "cli")],
            ["--verify-controls"],
        ):
            output = StringIO()
            with redirect_stdout(output):
                self.assertEqual(vit.main(arguments), 0)
            self.assertFalse(json.loads(output.getvalue())["real_source_run"])
        with self.assertRaises(SystemExit):
            vit.main([])

    def test_nonzero_control_detects_wrong_arithmetic(self):
        original = vit.summarize_synthetic_csv

        def wrong_mean(*args, **kwargs):
            result = original(*args, **kwargs)
            for gene in result["genes"]:
                gene["mean_diff"] = "0"
            return result

        with patch.object(vit, "summarize_synthetic_csv", side_effect=wrong_mean):
            with self.assertRaisesRegex(ValueError, "control failed"):
                vit.verify_synthetic_controls(self.root / "wrong")

    def test_ambient_decimal_settings_cannot_change_or_overflow_results(self):
        expected = self.run_fixture()["genes"]
        with localcontext() as context:
            context.prec = 1
            context.rounding = ROUND_DOWN
            context.Emax = 0
            context.Emin = 0
            context.traps[Overflow] = False
            context.traps[Underflow] = False
            self.assertEqual(self.run_fixture()["genes"], expected)
            self.assertTrue(
                vit.verify_synthetic_controls(self.root / "ambient")[
                    "visit_swap_sign_reversal_passed"
                ]
            )

    def test_finite_values_cannot_silently_overflow_or_underflow(self):
        for value in ("1e9999999", "1e-9999999"):
            with self.subTest(value=value), localcontext() as context:
                context.traps[Overflow] = False
                context.traps[Underflow] = False
                with self.assertRaisesRegex(ValueError, "exceeded declared bounds"):
                    self.run_fixture(
                        samples="assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,Day7\n",
                        matrix=f"gene_symbol,A1,A2\nG1,0,{value}\n",
                        expected_pairs=1,
                        expected_genes=["G1"],
                    )


if __name__ == "__main__":
    unittest.main()
