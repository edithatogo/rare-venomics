"""Offline unit tests for fail-closed T06 VIT Day7 benchmark."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t06_vit_day7_benchmark as vit


class T06VitBenchmarkTests(unittest.TestCase):
    def test_synthetic_controls_and_cli_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            rc = vit.main(["--verify-controls", "--work-dir", folder])
            self.assertEqual(rc, 0)

    def test_fail_closed_guards_reject_bad_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            s = root / "s.csv"
            m = root / "m.csv"
            s.write_text("assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,Day7\n", encoding="utf-8")
            m.write_text("gene_symbol,A1,A2\nG1,1.0,2.0\n", encoding="utf-8")

            with self.assertRaises(ValueError):
                vit.run_day7_benchmark(s, m, expected_pairs=1, expected_matrix_sha256="0" * 64)

            with self.assertRaises(ValueError):
                vit.run_day7_benchmark(s, m, expected_pairs=12, expected_matrix_sha256=None)

            m.write_text("gene_symbol,A1,A2\nG1,NaN,2.0\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                vit.run_day7_benchmark(s, m, expected_pairs=1, expected_matrix_sha256=None)

            m.write_text("gene_symbol,A1,A2\nG1,,2.0\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                vit.run_day7_benchmark(s, m, expected_pairs=1, expected_matrix_sha256=None)

            s_dup = root / "s_dup.csv"
            s_dup.write_text(
                "assay_id,person_id,visit\nA1,P1,baseline\nA1,P1,Day7\n", encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                vit.run_day7_benchmark(s_dup, m, expected_pairs=1, expected_matrix_sha256=None)


if __name__ == "__main__":
    unittest.main()
