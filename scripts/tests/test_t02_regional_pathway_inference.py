"""Offline unit tests for T02 regional/pathway inference framework."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t02_regional_pathway_inference as t02


class T02RegionalPathwayInferenceTests(unittest.TestCase):
    def test_default_configs_are_frozen(self):
        reg = t02.DEFAULT_REGIONAL_CONFIG
        path = t02.DEFAULT_PATHWAY_CONFIG
        self.assertEqual(reg["bin_max_gap_bp"], 1000)
        self.assertEqual(reg["min_probes_per_bin"], 3)
        self.assertEqual(reg["ar1_rho"], 0.5)
        self.assertEqual(reg["bh_alpha"], 0.05)
        self.assertEqual(path["mean_inter_gene_corr"], 0.1)
        self.assertEqual(path["bh_alpha"], 0.05)

    def test_build_probe_list_preserves_missing_and_masked(self):
        cpg_effects = [
            {
                "probe_id": "cg01",
                "chrom": "chr1",
                "pos": 1000,
                "pval": 0.01,
                "effect": 0.5,
                "se": 0.1,
                "masked": False,
            },
            {
                "probe_id": "cg02",
                "chrom": "chr1",
                "pos": 1500,
                "pval": None,
                "effect": 0.2,
                "se": 0.15,
                "masked": True,
            },
            {
                "probe_id": "cg03",
                "chrom": "chr1",
                "pos": 2500,
                "pval": 0.05,
                "effect": -0.3,
                "se": 0.12,
                "masked": False,
            },
        ]
        probes = t02.build_probe_list(cpg_effects)
        self.assertEqual(len(probes), 3)
        self.assertEqual(probes[0]["pval"], 0.01)
        self.assertEqual(probes[0]["masked"], False)
        self.assertIsNone(probes[1]["pval"])
        self.assertTrue(probes[1]["masked"])
        self.assertEqual(probes[2]["pval"], 0.05)
        self.assertFalse(probes[2]["masked"])

    def test_regional_inference_binning_and_bh(self):
        # Synthetic CpG effects for testing
        cpg_effects = [
            {
                "probe_id": "cg01",
                "chrom": "chr1",
                "pos": 1000,
                "pval": 0.001,
                "effect": 0.5,
                "se": 0.1,
                "masked": False,
            },
            {
                "probe_id": "cg02",
                "chrom": "chr1",
                "pos": 1500,
                "pval": 0.002,
                "effect": 0.4,
                "se": 0.1,
                "masked": False,
            },
            {
                "probe_id": "cg03",
                "chrom": "chr1",
                "pos": 3000,
                "pval": 0.003,
                "effect": 0.3,
                "se": 0.1,
                "masked": False,
            },  # >1kb gap -> new bin
            {
                "probe_id": "cg04",
                "chrom": "chr2",
                "pos": 100,
                "pval": None,
                "effect": 0.1,
                "se": 0.1,
                "masked": True,
            },
            {
                "probe_id": "cg05",
                "chrom": "chr2",
                "pos": 700,
                "pval": 0.4,
                "effect": -0.1,
                "se": 0.1,
                "masked": False,
            },
        ]
        bins, results, bh = t02.run_regional_inference(cpg_effects)
        # chr1: 1000-1500 (2 probes, <3 min), 3000-3000 (1 probe); chr2: 100-700 (2 probes, 1 masked)
        # Only bins with >=3 observed probes qualify; none do here
        self.assertEqual(len(bins), 0)
        self.assertEqual(len(results), 0)
        # BH should still run on all bins (including unqualified)
        self.assertEqual(bh["family_size"], 3)  # 3 bins total
        self.assertEqual(bh["tested_count"], 0)
        self.assertEqual(bh["missing_count"], 3)

    def test_regional_inference_with_qualified_bins(self):
        # Create a bin with 3+ probes
        cpg_effects = [
            {
                "probe_id": f"cg{i:02d}",
                "chrom": "chr1",
                "pos": 1000 + i * 200,
                "pval": 0.01 * (i + 1),
                "effect": 0.5 - i * 0.05,
                "se": 0.1,
                "masked": False,
            }
            for i in range(5)
        ]
        bins, results, bh = t02.run_regional_inference(cpg_effects)
        self.assertEqual(len(bins), 1)
        self.assertEqual(bins[0]["observed_count"], 5)
        self.assertEqual(len(results), 1)
        self.assertIn("p_brown", results[0])
        self.assertEqual(bh["family_size"], 1)
        self.assertEqual(bh["tested_count"], 1)

    def test_pathway_inference_camera_and_bh(self):
        gene_stats = [2.4, 2.1, 1.9, 2.2, 0.1, -0.2, 0.0, 0.3, -0.1, 0.2]
        pathway_indices = [[0, 1, 2, 3], [4, 5, 6, 7, 8, 9]]
        results, bh_list = t02.run_pathway_inference(gene_stats, pathway_indices)
        self.assertEqual(len(results), 2)
        self.assertEqual(len(bh_list), 1)
        bh = bh_list[0]
        self.assertEqual(bh["family_size"], 2)
        self.assertEqual(bh["tested_count"], 2)

    def test_cli_freezes_config_and_spec(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "freeze"
            rc = t02.main(["--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "inference-config.json").is_file())
            self.assertTrue((out_dir / "method-spec.json").is_file())
            self.assertTrue((out_dir / "README.md").is_file())

            config = json.loads((out_dir / "inference-config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["schema_version"], 1)
            self.assertIn("regional", config)
            self.assertIn("pathway", config)

            spec = json.loads((out_dir / "method-spec.json").read_text(encoding="utf-8"))
            self.assertEqual(spec["frozen_protocol"], "86911df6")
            self.assertTrue(spec["requires_cohort_admission"])

            readme = (out_dir / "README.md").read_text(encoding="utf-8")
            self.assertIn("Brown correlated Fisher", readme)
            self.assertIn("CAMERA VIF-adjusted", readme)

    def test_deterministic_freeze_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_a = Path(tmp) / "run_a"
            out_b = Path(tmp) / "run_b"
            self.assertEqual(t02.main(["--out-dir", str(out_a)]), 0)
            self.assertEqual(t02.main(["--out-dir", str(out_b)]), 0)
            for fname in ("inference-config.json", "method-spec.json", "README.md"):
                self.assertEqual(
                    (out_a / fname).read_text(encoding="utf-8"),
                    (out_b / fname).read_text(encoding="utf-8"),
                )

    def test_load_cpg_effects_not_implemented(self):
        with self.assertRaises(NotImplementedError):
            t02.load_cpg_effects(Path("/does/not/exist"))


if __name__ == "__main__":
    unittest.main()
