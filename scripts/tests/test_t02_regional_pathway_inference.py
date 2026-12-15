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
    def test_default_configs_are_frozen(self) -> None:
        reg = t02.DEFAULT_REGIONAL_CONFIG
        path = t02.DEFAULT_PATHWAY_CONFIG
        self.assertEqual(reg["bin_max_gap_bp"], 1000)
        self.assertEqual(reg["min_probes_per_bin"], 3)
        self.assertEqual(reg["ar1_rho"], 0.5)
        self.assertEqual(reg["bh_alpha"], 0.05)
        self.assertEqual(path["mean_inter_gene_corr"], 0.1)
        self.assertEqual(path["bh_alpha"], 0.05)

    def test_build_probe_list_preserves_missing_and_masked(self) -> None:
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
        self.assertFalse(probes[0]["masked"])
        self.assertIsNone(probes[1]["pval"])
        self.assertTrue(probes[1]["masked"])
        self.assertEqual(probes[2]["pval"], 0.05)
        self.assertFalse(probes[2]["masked"])

    def test_build_probe_list_rejects_bad_types(self) -> None:
        with self.assertRaises(ValueError):
            t02.build_probe_list([{"probe_id": "cg01", "chrom": "chr1", "pos": 100, "pval": True}])
        with self.assertRaises(ValueError):
            t02.build_probe_list([{"probe_id": "cg01", "chrom": "chr1", "pos": True, "pval": 0.05}])

    def test_regional_inference_preserves_held_bin_identities(self) -> None:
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
            },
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
        self.assertEqual(len(bins), 3)
        self.assertEqual(len(results), 3)
        self.assertTrue(all(item is None for item in results))
        self.assertEqual(bh["family_size"], 3)
        self.assertEqual(bh["tested_count"], 0)
        self.assertEqual(bh["missing_count"], 3)
        self.assertEqual(len(bh["results"]), 3)

    def test_regional_inference_mixed_held_and_qualified_alignment(self) -> None:
        """Held chr1 bin followed by qualified chr2 bin must align 1-to-1 with BH entries."""
        cpg_effects = [
            {
                "probe_id": "cg01",
                "chrom": "chr1",
                "pos": 1000,
                "pval": 0.02,
                "masked": False,
            },
            {
                "probe_id": "cg02",
                "chrom": "chr1",
                "pos": 1400,
                "pval": 0.03,
                "masked": False,
            },
            {
                "probe_id": "cg03",
                "chrom": "chr2",
                "pos": 5000,
                "pval": 0.001,
                "masked": False,
            },
            {
                "probe_id": "cg04",
                "chrom": "chr2",
                "pos": 5200,
                "pval": 0.002,
                "masked": False,
            },
            {
                "probe_id": "cg05",
                "chrom": "chr2",
                "pos": 5400,
                "pval": 0.003,
                "masked": False,
            },
        ]
        bins, results, bh = t02.run_regional_inference(cpg_effects)
        self.assertEqual(len(bins), 2)
        self.assertEqual(len(results), 2)
        self.assertEqual(len(bh["results"]), 2)
        self.assertEqual(bins[0]["chrom"], "chr1")
        self.assertIsNone(results[0])
        self.assertEqual(bh["results"][0]["index"], 0)
        self.assertEqual(bh["results"][0]["disposition"], "missing_none")
        self.assertIsNone(bh["results"][0]["q_bh"])
        self.assertEqual(bins[1]["chrom"], "chr2")
        self.assertIsNotNone(results[1])
        assert results[1] is not None
        self.assertEqual(bh["results"][1]["index"], 1)
        self.assertEqual(bh["results"][1]["disposition"], "tested")
        self.assertAlmostEqual(bh["results"][1]["p_raw"] or -1.0, results[1]["p_brown"])
        self.assertIsNotNone(bh["results"][1]["q_bh"])
        self.assertEqual(bh["family_size"], 2)
        self.assertEqual(bh["tested_count"], 1)
        self.assertEqual(bh["missing_count"], 1)

    def test_regional_inference_with_qualified_bins(self) -> None:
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
        self.assertIsNotNone(results[0])
        assert results[0] is not None
        self.assertIn("p_brown", results[0])
        self.assertEqual(bh["family_size"], 1)
        self.assertEqual(bh["tested_count"], 1)

    def test_pathway_inference_camera_and_bh(self) -> None:
        gene_stats = [2.4, 2.1, 1.9, 2.2, 0.1, -0.2, 0.0, 0.3, -0.1, 0.2]
        pathway_indices = [[0, 1, 2, 3], [4, 5, 6, 7, 8, 9]]
        results, bh_list = t02.run_pathway_inference(gene_stats, pathway_indices)
        self.assertEqual(len(results), 2)
        self.assertEqual(len(bh_list), 1)
        bh = bh_list[0]
        self.assertEqual(bh["family_size"], 2)
        self.assertEqual(bh["tested_count"], 2)

    def test_cli_honors_supplied_config_before_freezing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "custom.json"
            cfg_path.write_text(
                json.dumps(
                    {
                        "regional": {
                            "bin_max_gap_bp": 500,
                            "min_probes_per_bin": 4,
                            "ar1_rho": 0.8,
                            "bh_alpha": 0.1,
                        },
                        "pathway": {
                            "mean_inter_gene_corr": 0.25,
                            "bh_alpha": 0.1,
                        },
                    }
                ),
                encoding="utf-8",
            )
            out_dir = Path(tmp) / "freeze"
            rc = t02.main(["freeze", "--config", str(cfg_path), "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            frozen = json.loads((out_dir / "inference-config.json").read_text(encoding="utf-8"))
            self.assertEqual(frozen["config_origin"], "supplied_config")
            self.assertEqual(frozen["regional"]["ar1_rho"], 0.8)
            self.assertEqual(frozen["regional"]["bin_max_gap_bp"], 500)
            self.assertEqual(frozen["regional"]["min_probes_per_bin"], 4)
            self.assertEqual(frozen["regional"]["bh_alpha"], 0.1)
            self.assertEqual(frozen["pathway"]["mean_inter_gene_corr"], 0.25)
            spec = json.loads((out_dir / "method-spec.json").read_text(encoding="utf-8"))
            self.assertEqual(spec["regional_method"]["ar1_rho"], 0.8)
            self.assertIn("500 bp max gap", spec["regional_method"]["binning"])
            readme = (out_dir / "README.md").read_text(encoding="utf-8")
            self.assertIn("rho = 0.8", readme)
            self.assertIn("0.25", readme)

    def test_load_inference_config_partial_and_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            partial = Path(tmp) / "partial.json"
            partial.write_text(json.dumps({"regional": {"ar1_rho": 0.75}}), encoding="utf-8")
            reg, path = t02.load_inference_config(partial)
            self.assertEqual(reg["ar1_rho"], 0.75)
            self.assertEqual(reg["min_probes_per_bin"], 3)
            self.assertEqual(path["mean_inter_gene_corr"], 0.1)

            with self.assertRaises(FileNotFoundError):
                t02.load_inference_config(Path(tmp) / "missing.json")

            bad_cases: list[object] = [
                ["not", "an", "object"],
                {"unknown_section": {}},
                {"regional": "not_a_dict"},
                {"pathway": 123},
                {"regional": {"bad_key": 1}},
                {"pathway": {"bad_key": 1}},
                {"regional": {"bin_max_gap_bp": True}},
                {"regional": {"bin_max_gap_bp": -1}},
                {"regional": {"min_probes_per_bin": 0}},
                {"regional": {"ar1_rho": True}},
                {"regional": {"ar1_rho": float("nan")}},
                {"regional": {"ar1_rho": 1.0}},
                {"regional": {"bh_alpha": 0.0}},
                {"pathway": {"mean_inter_gene_corr": 1.0}},
                {"pathway": {"mean_inter_gene_corr": -1.0}},
            ]
            for idx, payload in enumerate(bad_cases):
                bad_path = Path(tmp) / f"bad_{idx}.json"
                bad_path.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError, msg=f"case {idx}: {payload!r}"):
                    t02.load_inference_config(bad_path)

    def test_cli_freezes_config_and_spec(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "freeze"
            rc = t02.main(["freeze", "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "inference-config.json").is_file())
            self.assertTrue((out_dir / "method-spec.json").is_file())
            self.assertTrue((out_dir / "README.md").is_file())

            config = json.loads((out_dir / "inference-config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["schema_version"], 1)
            self.assertEqual(config["config_origin"], "defaults")
            self.assertIn("regional", config)
            self.assertIn("pathway", config)

            spec = json.loads((out_dir / "method-spec.json").read_text(encoding="utf-8"))
            self.assertEqual(spec["frozen_protocol"], "86911df6")
            self.assertTrue(spec["requires_cohort_admission"])

            with self.assertRaises(FileExistsError):
                t02.main(["freeze", "--out-dir", str(out_dir)])

    def test_deterministic_freeze_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_a = Path(tmp) / "run_a"
            out_b = Path(tmp) / "run_b"
            self.assertEqual(t02.main(["freeze", "--out-dir", str(out_a)]), 0)
            self.assertEqual(t02.main(["freeze", "--out-dir", str(out_b)]), 0)
            for fname in ("inference-config.json", "method-spec.json", "README.md"):
                self.assertEqual(
                    (out_a / fname).read_text(encoding="utf-8"),
                    (out_b / fname).read_text(encoding="utf-8"),
                )

    def test_load_cpg_effects_not_implemented(self) -> None:
        with self.assertRaises(NotImplementedError):
            t02.load_cpg_effects(Path("/does/not/exist"))


if __name__ == "__main__":
    unittest.main()
