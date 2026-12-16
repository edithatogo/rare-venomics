"""Offline unit and calibration tests for T02 DMR & pathway harness."""

from __future__ import annotations

import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t02_dmr_pathway_harness as t02


class Chi2AndStudentTTests(unittest.TestCase):
    def test_chi2_upper_tail_series_and_continued_fraction_exact_cases(self) -> None:
        self.assertEqual(t02.chi2_upper_tail(0.0, 4.0), 1.0)
        self.assertEqual(t02.chi2_upper_tail(float("inf"), 4.0), 0.0)
        # Series branch: z = x/2 < a + 1 = df/2 + 1
        self.assertAlmostEqual(
            t02.chi2_upper_tail(0.4, 1.0),
            math.erfc(math.sqrt(0.2)),
            places=13,
        )
        self.assertAlmostEqual(t02.chi2_upper_tail(1.5, 2.0), math.exp(-0.75), places=14)
        self.assertAlmostEqual(
            t02.chi2_upper_tail(2.0, 4.0),
            2.0 * math.exp(-1.0),
            places=14,
        )
        # Continued fraction branch: z >= a + 1
        self.assertAlmostEqual(
            t02.chi2_upper_tail(3.841458820694124, 1.0),
            0.05,
            places=12,
        )
        self.assertAlmostEqual(
            t02.chi2_upper_tail(5.991464547107979, 2.0),
            0.05,
            places=12,
        )
        self.assertAlmostEqual(t02.chi2_upper_tail(2500.0, 2.0), 0.0, places=15)

    def test_chi2_upper_tail_validation(self) -> None:
        for bad_x, bad_df in [
            (-1e-6, 2.0),
            (float("nan"), 2.0),
            (1.0, 0.0),
            (1.0, -3.0),
            (1.0, float("nan")),
            (1.0, float("inf")),
        ]:
            with self.assertRaises(ValueError):
                t02.chi2_upper_tail(bad_x, bad_df)
        with self.assertRaises(ValueError):
            t02.chi2_upper_tail(True, 2.0)  # type: ignore[arg-type]

    def test_student_t_two_sided_p_near_zero(self) -> None:
        t = 1e-9
        for df, expected in [
            (1.0, 1.0 - 2.0 * math.atan(t) / math.pi),
            (2.0, 1.0 - t / math.sqrt(t * t + 2.0)),
        ]:
            with self.subTest(df=df):
                actual = t02.student_t_two_sided_p(t, df)
                self.assertAlmostEqual(actual, expected, delta=math.ulp(expected))
                self.assertEqual(actual, t02.student_t_two_sided_p(-t, df))

    def test_student_t_two_sided_p_extreme_tails(self) -> None:
        # Reciprocal Cauchy identity avoids subtraction from one even at max float.
        for t in (1e200, sys.float_info.max):
            with self.subTest(t=t):
                expected = 2.0 * math.atan(1.0 / t) / math.pi
                actual = t02.student_t_two_sided_p(-t, 1.0)
                self.assertAlmostEqual(actual, expected, delta=expected * 2e-13)
        # df=2: rationalizing 1 - t/sqrt(t²+2) gives a leading term 1/t².
        self.assertAlmostEqual(t02.student_t_two_sided_p(1e155, 2.0), 1e-310, delta=2e-323)
        self.assertEqual(t02.student_t_two_sided_p(1e200, 2.0), 0.0)

    def test_student_t_two_sided_p_rejects_unsupported_df(self) -> None:
        for t in (0.0, 1.0):
            with self.subTest(t=t), self.assertRaisesRegex(ValueError, "df/2 underflows"):
                t02.student_t_two_sided_p(t, math.ulp(0.0))
        for df in (math.nextafter(1_000_000.0, math.inf), 1e17):
            for t in (0.0, 1.0, 2.0):
                with self.subTest(df=df, t=t), self.assertRaisesRegex(ValueError, "df exceeds"):
                    t02.student_t_two_sided_p(t, df)

    def test_student_t_two_sided_p_exact_identities(self) -> None:
        self.assertEqual(t02.student_t_two_sided_p(0.0, 10.0), 1.0)
        # df = 1 (Cauchy): p = 1 - (2/pi)*atan(|t|)
        t_val = 2.5
        self.assertAlmostEqual(
            t02.student_t_two_sided_p(t_val, 1.0),
            1.0 - (2.0 / math.pi) * math.atan(abs(t_val)),
            places=12,
        )
        # df = 2: p = 1 - |t| / sqrt(t^2 + 2)
        self.assertAlmostEqual(
            t02.student_t_two_sided_p(-1.7, 2.0),
            1.0 - 1.7 / math.sqrt(1.7 * 1.7 + 2.0),
            places=12,
        )
        # Large df approaches normal erfc(|t|/sqrt(2))
        self.assertAlmostEqual(
            t02.student_t_two_sided_p(1.959963984540054, 1_000_000.0),
            0.05,
            places=5,
        )
        # Extreme t_stat decays cleanly and underflows smoothly to 0.0
        self.assertLess(t02.student_t_two_sided_p(1e10, 10.0), 1e-90)
        self.assertEqual(t02.student_t_two_sided_p(1e100, 10.0), 0.0)
        with self.assertRaises(ValueError):
            t02.student_t_two_sided_p(float("inf"), 10.0)
        with self.assertRaises(ValueError):
            t02.student_t_two_sided_p(1.0, 0.0)


class ProbeBinningTests(unittest.TestCase):
    def test_spatial_clustering_and_missing_preservation(self) -> None:
        self.assertEqual(t02.bin_probes_to_regions([]), [])
        probes: list[dict[str, object]] = [
            {"probe_id": "p_chr10", "chrom": "chr10", "pos": 500, "pval": 0.1},
            {"probe_id": "p_chrX", "chrom": "chrX", "pos": 100, "pval": 0.2},
            {"probe_id": "p_2b", "chrom": "chr2", "pos": 2000, "pval": float("nan")},
            {"probe_id": "p_2a", "chrom": "chr2", "pos": 1000, "pval": 0.05},
            {"probe_id": "p_2c", "chrom": "chr2", "pos": 3001, "pval": 0.5, "masked": True},
            {"chrom": "chr2", "pos": 3200, "pval": None},
        ]
        bins = t02.bin_probes_to_regions(probes, max_gap_bp=1000)
        self.assertEqual([b["chrom"] for b in bins], ["chr2", "chr2", "chr10", "chrX"])
        self.assertEqual(bins[0]["region_id"], "chr2_region_000")
        self.assertEqual(bins[0]["observed_count"], 1)
        self.assertEqual(bins[0]["missing_count"], 1)
        self.assertEqual(bins[0]["missing_probe_ids"], ["p_2b"])
        self.assertFalse(bins[0]["imputed"])

        self.assertEqual(bins[1]["region_id"], "chr2_region_001")
        self.assertEqual(bins[1]["observed_count"], 0)
        self.assertEqual(bins[1]["missing_count"], 2)
        self.assertEqual(bins[1]["missing_probe_ids"], ["p_2c", "chr2:3200"])

        # Permutation invariance
        self.assertEqual(bins, t02.bin_probes_to_regions(list(reversed(probes)), max_gap_bp=1000))

    def test_binning_validation_rejects_bad_inputs(self) -> None:
        with self.assertRaises(ValueError):
            t02.bin_probes_to_regions([], max_gap_bp=-1)
        for bad_probe in [
            {"chrom": "", "pos": 10, "pval": 0.1},
            {"chrom": "chr1", "pos": -5, "pval": 0.1},
            {"chrom": "chr1", "pos": True, "pval": 0.1},
            {"chrom": "chr1", "pos": 10, "probe_id": "  ", "pval": 0.1},
            {"chrom": "chr1", "pos": 10, "masked": "yes", "pval": 0.1},
            {"chrom": "chr1", "pos": 10, "pval": 0.0},
            {"chrom": "chr1", "pos": 10, "pval": 1.2},
        ]:
            with self.assertRaises(ValueError):
                t02.bin_probes_to_regions([bad_probe])


class BrownAndCameraTests(unittest.TestCase):
    def test_brown_independent_positive_and_negative_correlation(self) -> None:
        res_indep = t02.brown_region_test(
            [0.01, 0.05, 0.2],
            [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        )
        self.assertAlmostEqual(res_indep["scale_c"], 1.0, places=12)
        self.assertAlmostEqual(res_indep["effective_df"], 6.0, places=12)
        self.assertAlmostEqual(res_indep["p_brown"], res_indep["p_fisher_naive"], places=12)

        res_pos = t02.brown_region_test(
            [0.01, 0.01, 0.01],
            [[1.0, 0.8, 0.64], [0.8, 1.0, 0.8], [0.64, 0.8, 1.0]],
        )
        self.assertGreater(res_pos["scale_c"], 1.0)
        self.assertGreater(res_pos["p_brown"], res_pos["p_fisher_naive"])

        res_neg = t02.brown_region_test([0.05, 0.05], [[1.0, -0.5], [-0.5, 1.0]])
        self.assertLess(res_neg["var_brown"], res_neg["var_independent"])
        self.assertLess(res_neg["p_brown"], res_neg["p_fisher_naive"])

    def test_brown_fail_closed_validation(self) -> None:
        with self.assertRaises(ValueError):
            t02.brown_region_test([], [])
        for bad_p in [0.0, -0.1, 1.1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                t02.brown_region_test([bad_p, 0.5], [[1.0, 0.0], [0.0, 1.0]])
        for bad_mat in [
            [[1.0, 0.0]],
            [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
            [[1.0, 1.01], [1.01, 1.0]],
            [[1.0, -1.01], [-1.01, 1.0]],
            [[0.9, 0.0], [0.0, 1.0]],
            [[1.0, 0.5], [0.2, 1.0]],
            [[1.0, float("nan")], [float("nan"), 1.0]],
        ]:
            with self.assertRaises(ValueError):
                t02.brown_region_test([0.2, 0.3], bad_mat)
        for non_psd in [
            [[1.0, -0.9, -0.9], [-0.9, 1.0, -0.9], [-0.9, -0.9, 1.0]],
            [[1.0, 0.9, 0.9], [0.9, 1.0, -0.9], [0.9, -0.9, 1.0]],
            [[1.0, 1.0, 0.0], [1.0, 1.0, 0.5], [0.0, 0.5, 1.0]],
        ]:
            with self.assertRaises(ValueError):
                t02.brown_region_test([0.2, 0.3, 0.4], non_psd)
        # Singular rank-1 and rank-2 (requiring pivot swap) PSD matrices are accepted
        rank1 = t02.brown_region_test([0.05, 0.05], [[1.0, 1.0], [1.0, 1.0]])
        self.assertAlmostEqual(rank1["p_brown"], 0.05, places=4)
        rank2 = t02.brown_region_test(
            [0.05, 0.05, 0.5],
            [[1.0, 1.0, 0.0], [1.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        )
        self.assertGreater(rank2["p_brown"], 0.0)

    def test_camera_competitive_test_rejects_non_integer_indices(self) -> None:
        for bad_index in (0.0, 1.5, "0", None, True):
            with self.subTest(index=bad_index), self.assertRaisesRegex(ValueError, "must be int"):
                t02.camera_competitive_test([1.0, 2.0, 3.0], [bad_index], 0.0)  # type: ignore[list-item]

    def test_camera_competitive_test_singular_and_near_singular_sets(self) -> None:
        for second in (3.0, math.nextafter(1.0, 2.0)):
            with self.subTest(second=second), self.assertRaisesRegex(ValueError, "constant"):
                t02.camera_competitive_test([1.0, second, -1.0, 1.0], [0, 1], 1.0)

        rho = math.nextafter(1.0, 0.0)
        result = t02.camera_competitive_test([1.0, 3.0, -1.0, 1.0], [0, 1], rho)
        # Both sums of squares are 2; below one both contribute, with two residual df.
        variance = 1.0 / (1.0 - rho) + 1.0
        expected = 2.0 / math.sqrt(variance * (1.0 + rho / 2.0))
        self.assertEqual(result["df"], 2)
        self.assertAlmostEqual(result["t_camera"], expected, delta=expected * 1e-14)

    def test_camera_rejects_overflow_instead_of_reporting_null(self) -> None:
        rho = math.nextafter(1.0, 0.0)
        values = [2.0**32 + 1, 2.0**32 - 1, 0.0]
        result = t02.camera_competitive_test(values, [0, 1], rho)
        self.assertAlmostEqual(result["p_camera"], 0.028116589332879065)
        scaled = [x * 2.0**490 for x in values]
        with self.assertRaisesRegex(ValueError, "CAMERA pooled variance"):
            t02.camera_competitive_test(scaled, [0, 1], rho)
        with self.assertRaisesRegex(ValueError, "Pooled sample variance"):
            t02.camera_competitive_test([1e154, -1e154, 0.0], [0, 1], 0.0)

    def test_camera_competitive_test_constant_group_rounding(self) -> None:
        repeated = [0.1] * 3
        rho = math.nextafter(1.0, 0.0)
        with self.assertRaisesRegex(ValueError, "Pooled sample variance"):
            t02.camera_competitive_test(repeated + [0.0, 0.0], [0, 1, 2], rho)
        with self.assertRaisesRegex(ValueError, "Pooled sample variance"):
            t02.camera_competitive_test([0.0, 0.0] + repeated, [0, 1], 1.0)

        # A varying pair with the same mean must give an exactly zero contrast.
        pair = [0.0, 0.2]
        for indices in ([0, 1, 2], [3, 4]):
            with self.subTest(indices=indices):
                result = t02.camera_competitive_test(repeated + pair, indices, rho)
                self.assertEqual(result["t_camera"], 0.0)
                self.assertEqual(result["t_naive"], 0.0)

    def test_camera_competitive_test_vif_and_validation(self) -> None:
        stats = [2.4, 2.1, 1.9, 2.2, 0.1, -0.2, 0.0, 0.3, -0.1, 0.2]
        res_zero = t02.camera_competitive_test(stats, [0, 1, 2, 3], 0.0)
        self.assertAlmostEqual(res_zero["vif"], 1.0, places=12)
        self.assertAlmostEqual(res_zero["t_camera"], res_zero["t_naive"], places=12)
        self.assertAlmostEqual(res_zero["p_camera"], res_zero["p_naive"], places=12)

        res_pos = t02.camera_competitive_test(stats, [0, 1, 2, 3], 0.25)
        self.assertAlmostEqual(res_pos["vif"], 1.75, places=12)
        self.assertLess(abs(res_pos["t_camera"]), abs(res_pos["t_naive"]))
        self.assertGreater(res_pos["p_camera"], res_pos["p_naive"])

        # Correlation correction for ss_in: m=100, N=200, rho=0.5 -> unbiased pooled_var=4.0
        m_large = 100
        rho_half = 0.5
        in_centered = [
            (-1.0 if i % 2 == 0 else 1.0) * math.sqrt(2.0 * (m_large - 1) / m_large)
            for i in range(m_large)
        ]
        in_shifted = [val + 1.0 for val in in_centered]
        out_centered = [
            (-1.0 if i % 2 == 0 else 1.0) * math.sqrt(4.0 * (m_large - 1) / m_large)
            for i in range(m_large)
        ]
        res_corr = t02.camera_competitive_test(
            in_shifted + out_centered, list(range(m_large)), rho_half
        )
        expected_vif = 1.0 + (m_large - 1) * rho_half
        expected_t_cam = 1.0 / (2.0 * math.sqrt(expected_vif / m_large + 1.0 / m_large))
        expected_t_naive = 1.0 / (math.sqrt(3.0) * math.sqrt(2.0 / m_large))
        self.assertAlmostEqual(res_corr["t_camera"], expected_t_cam, places=12)
        self.assertAlmostEqual(res_corr["t_naive"], expected_t_naive, places=12)

        # rho == 1.0 estimates sigma^2 from ss_out / (m2 - 1) when m2 >= 2
        res_perf = t02.camera_competitive_test([5.0, 5.0, 1.0, 3.0, 2.0], [0, 1], 1.0)
        self.assertEqual(res_perf["df"], 2)
        self.assertAlmostEqual(
            res_perf["t_camera"], 3.0 / math.sqrt(1.0 * (2.0 / 2.0 + 1.0 / 3.0)), places=12
        )
        with self.assertRaises(ValueError):
            t02.camera_competitive_test([5.0, 5.0, 1.0], [0, 1], 1.0)

        for bad_call in [
            lambda: t02.camera_competitive_test([1.0, 2.0], [0], 0.0),
            lambda: t02.camera_competitive_test([1.0, float("nan"), 3.0], [0], 0.0),
            lambda: t02.camera_competitive_test(stats, [], 0.0),
            lambda: t02.camera_competitive_test(stats, [True], 0.0),  # type: ignore[list-item]
            lambda: t02.camera_competitive_test(stats, [0, 0], 0.0),
            lambda: t02.camera_competitive_test(stats, [0, 99], 0.0),
            lambda: t02.camera_competitive_test(stats, list(range(len(stats))), 0.0),
            lambda: t02.camera_competitive_test(stats, [0, 1, 2], 1.2),
            lambda: t02.camera_competitive_test(stats, [0, 1, 2], -0.6),
            lambda: t02.camera_competitive_test([1.0, 1.0, 1.0, 1.0], [0, 1], 0.0),
        ]:
            with self.assertRaises(ValueError):
                bad_call()


class BenjaminiHochbergAndBundleTests(unittest.TestCase):
    def test_benjamini_hochberg_preserves_none_nan_and_step_up(self) -> None:
        empty = t02.benjamini_hochberg([])
        self.assertEqual(empty["family_size"], 0)
        self.assertEqual(empty["results"], [])

        summary = t02.benjamini_hochberg([0.04, None, 0.01, float("nan"), 0.04, 0.5])
        self.assertEqual(summary["family_size"], 6)
        self.assertEqual(summary["tested_count"], 4)
        self.assertEqual(summary["missing_count"], 2)
        entries = summary["results"]
        self.assertEqual(
            [e["disposition"] for e in entries],
            [
                "tested",
                "missing_none",
                "tested",
                "missing_nan",
                "tested",
                "tested",
            ],
        )
        self.assertIsNone(entries[1]["q_bh"])
        self.assertIsNone(entries[3]["q_bh"])
        # Sorted valid p-vals: 0.01 (rank 1 -> 0.06), 0.04 (rank 2 -> 0.12), 0.04 (rank 3 -> 0.08)
        self.assertAlmostEqual(entries[2]["q_bh"] or 0.0, 0.06, places=12)
        self.assertAlmostEqual(entries[0]["q_bh"] or 0.0, 0.08, places=12)
        self.assertAlmostEqual(entries[4]["q_bh"] or 0.0, 0.08, places=12)
        self.assertAlmostEqual(entries[5]["q_bh"] or 0.0, 0.75, places=12)

        for bad_p in [-0.01, 1.01, float("inf")]:
            with self.assertRaises(ValueError):
                t02.benjamini_hochberg([0.05, bad_p])

    def test_deterministic_qualification_bundle_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_a = Path(tmp) / "run_a"
            out_b = Path(tmp) / "run_b"
            self.assertEqual(t02.main(["--output", str(out_a)]), 0)
            self.assertEqual(t02.main(["--output", str(out_b)]), 0)

            for fname in ("calibration-suite.json", "falsification-checks.json", "README.md"):
                text_a = (out_a / fname).read_text(encoding="utf-8")
                text_b = (out_b / fname).read_text(encoding="utf-8")
                self.assertEqual(text_a, text_b)

            cal = json.loads((out_a / "calibration-suite.json").read_text(encoding="utf-8"))
            checks = json.loads((out_a / "falsification-checks.json").read_text(encoding="utf-8"))
            self.assertEqual(cal["scope"], t02.SCOPE_LABEL)
            self.assertFalse(cal["real_clinical_data"])
            self.assertFalse(cal["promotes_t02_results"])
            self.assertTrue(checks["all_passed"])
            for row in cal["chi2_benchmarks"]:
                self.assertLess(row["abs_error"], 1e-12)
            for line in (out_a / "README.md").read_text(encoding="utf-8").splitlines():
                if not line.lstrip().startswith("|"):
                    self.assertLessEqual(len(line), 80)


if __name__ == "__main__":
    unittest.main()
