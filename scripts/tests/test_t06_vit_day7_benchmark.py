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

    def test_additional_error_branches_and_odd_pair_median(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            s = root / "s.csv"
            m = root / "m.csv"
            s.write_text(
                "assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,Day7\n"
                "B1,P2,baseline\nB2,P2,Day7\nC1,P3,baseline\nC2,P3,Day7\n",
                encoding="utf-8",
            )
            m.write_text(
                "gene_symbol,A1,A2,B1,B2,C1,C2\nG1,1.0,2.0,3.0,3.0,5.0,4.0\n",
                encoding="utf-8",
            )
            res = vit.run_day7_benchmark(s, m, expected_pairs=3, expected_matrix_sha256=None)
            self.assertEqual(res["genes"][0]["median_diff"], "0")

            bad_val = root / "bad_val.csv"
            bad_val.write_text("gene_symbol,A1,A2\nG1,abc,2.0\n", encoding="utf-8")
            s1 = root / "s1.csv"
            s1.write_text(
                "assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,Day7\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "Invalid decimal"):
                vit.run_day7_benchmark(s1, bad_val, expected_pairs=1, expected_matrix_sha256=None)

            no_hdr = root / "no_hdr.csv"
            no_hdr.write_text("A1,A2\n1,2\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "gene_symbol"):
                vit.run_day7_benchmark(s1, no_hdr, expected_pairs=1, expected_matrix_sha256=None)

            miss_col = root / "miss_col.csv"
            miss_col.write_text("gene_symbol,A1\nG1,1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Missing paired"):
                vit.run_day7_benchmark(s1, miss_col, expected_pairs=1, expected_matrix_sha256=None)

            dup_gene = root / "dup_gene.csv"
            dup_gene.write_text("gene_symbol,A1,A2\nG1,1,2\nG1,3,4\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate gene_symbol"):
                vit.run_day7_benchmark(s1, dup_gene, expected_pairs=1, expected_matrix_sha256=None)

            empty_m = root / "empty_m.csv"
            empty_m.write_text("gene_symbol,A1,A2\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "zero gene rows"):
                vit.run_day7_benchmark(s1, empty_m, expected_pairs=1, expected_matrix_sha256=None)

            s_bad_visit = root / "s_bad_visit.csv"
            s_bad_visit.write_text("assay_id,person_id,visit\nA1,P1,other\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Invalid sample metadata"):
                vit.run_day7_benchmark(
                    s_bad_visit, m, expected_pairs=1, expected_matrix_sha256=None
                )

            s_dup_visit = root / "s_dup_visit.csv"
            s_dup_visit.write_text(
                "assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,baseline\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "Duplicate baseline"):
                vit.run_day7_benchmark(
                    s_dup_visit, m, expected_pairs=1, expected_matrix_sha256=None
                )

            self.assertEqual(vit.main(["--verify-controls"]), 0)
            with self.assertRaises(SystemExit):
                vit.main([])


if __name__ == "__main__":
    unittest.main()
