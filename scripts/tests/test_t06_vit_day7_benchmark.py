"""Offline unit tests for fail-closed T06 VIT Day7 benchmark."""

from __future__ import annotations

import hashlib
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

    def test_workbook_and_axis_validation_and_fail_closed_guards(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            wb = root / "source.xlsx"
            wb.write_bytes(b"synthetic-xlsx-bytes")
            wb_sha = hashlib.sha256(b"synthetic-xlsx-bytes").hexdigest()

            s = root / "s.csv"
            m = root / "m.csv"
            s.write_text("assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,Day7\n", encoding="utf-8")
            m.write_text("gene_symbol,A1,A2\nG1,1.0,2.0\n", encoding="utf-8")

            # Valid separate workbook pin + CSV + gene axis
            res = vit.run_day7_benchmark(
                s,
                m,
                expected_pairs=1,
                expected_gene_count=1,
                expected_genes=["G1"],
                source_workbook=wb,
                expected_workbook_sha256=wb_sha,
            )
            self.assertEqual(res["source_workbook_sha256"], wb_sha)

            # Missing workbook when pin active is rejected
            with self.assertRaisesRegex(ValueError, "source_workbook is required"):
                vit.run_day7_benchmark(s, m, expected_pairs=1, expected_gene_count=1)

            # Wrong workbook digest rejected
            with self.assertRaisesRegex(ValueError, "Source digest mismatch"):
                vit.run_day7_benchmark(
                    s,
                    m,
                    expected_pairs=1,
                    expected_gene_count=1,
                    source_workbook=wb,
                    expected_workbook_sha256="0" * 64,
                )

            # Truncated gene count rejected
            with self.assertRaisesRegex(ValueError, "Expected 18763 gene rows"):
                vit.run_day7_benchmark(
                    s,
                    m,
                    expected_pairs=1,
                    source_workbook=wb,
                    expected_workbook_sha256=wb_sha,
                )

            # Gene axis order mismatch rejected
            with self.assertRaisesRegex(ValueError, "Observed gene axis"):
                vit.run_day7_benchmark(
                    s,
                    m,
                    expected_pairs=1,
                    expected_gene_count=1,
                    expected_genes=["G_OTHER"],
                    expected_workbook_sha256=None,
                )

            # Odd pair count median + wrong pair count
            with self.assertRaises(ValueError):
                vit.run_day7_benchmark(
                    s, m, expected_pairs=12, expected_gene_count=1, expected_workbook_sha256=None
                )

            s3 = root / "s3.csv"
            s3.write_text(
                "assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,Day7\n"
                "B1,P2,baseline\nB2,P2,Day7\nC1,P3,baseline\nC2,P3,Day7\n",
                encoding="utf-8",
            )
            m3 = root / "m3.csv"
            m3.write_text(
                "gene_symbol,A1,A2,B1,B2,C1,C2\nG1,1.0,2.0,3.0,3.0,5.0,4.0\n", encoding="utf-8"
            )
            self.assertEqual(
                vit.run_day7_benchmark(
                    s3, m3, expected_pairs=3, expected_gene_count=1, expected_workbook_sha256=None
                )["genes"][0]["median_diff"],
                "0",
            )

            for bad_csv, msg in [
                ("gene_symbol,A1,A2\nG1,NaN,2.0\n", "Non-finite"),
                ("gene_symbol,A1,A2\nG1,,2.0\n", "Missing numeric"),
                ("gene_symbol,A1,A2\nG1,abc,2.0\n", "Invalid decimal"),
                ("A1,A2\n1,2\n", "gene_symbol"),
                ("gene_symbol,A1\nG1,1\n", "Missing paired"),
                ("gene_symbol,A1,A2\nG1,1,2\nG1,3,4\n", "duplicate gene_symbol"),
                ("gene_symbol,A1,A2\n", "zero gene rows"),
            ]:
                p = root / "bad.csv"
                p.write_text(bad_csv, encoding="utf-8")
                with self.subTest(msg=msg), self.assertRaisesRegex(ValueError, msg):
                    vit.run_day7_benchmark(
                        s,
                        p,
                        expected_pairs=1,
                        expected_gene_count=None,
                        expected_workbook_sha256=None,
                    )

            for bad_s, msg in [
                ("assay_id,person_id,visit\nA1,P1,baseline\nA1,P1,Day7\n", "Duplicate assay_id"),
                ("assay_id,person_id,visit\nA1,P1,other\n", "Invalid sample metadata"),
                (
                    "assay_id,person_id,visit\nA1,P1,baseline\nA2,P1,baseline\n",
                    "Duplicate baseline",
                ),
            ]:
                sp = root / "bads.csv"
                sp.write_text(bad_s, encoding="utf-8")
                with self.subTest(msg=msg), self.assertRaisesRegex(ValueError, msg):
                    vit.run_day7_benchmark(
                        sp,
                        m,
                        expected_pairs=1,
                        expected_gene_count=None,
                        expected_workbook_sha256=None,
                    )

            self.assertEqual(vit.main(["--verify-controls"]), 0)
            with self.assertRaises(SystemExit):
                vit.main([])


if __name__ == "__main__":
    unittest.main()
