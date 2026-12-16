"""Offline unit tests for T02 regional/pathway inference framework."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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

    def test_load_committed_frozen_config_artifact(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        artifact_path = (
            repo_root
            / "research"
            / "qualification"
            / "t02-regional-pathway-inference-2026-12-14"
            / "inference-config.json"
        )
        self.assertTrue(artifact_path.is_file())
        reg, path = t02.load_inference_config(artifact_path)
        self.assertEqual(reg, t02.DEFAULT_REGIONAL_CONFIG)
        self.assertEqual(path, t02.DEFAULT_PATHWAY_CONFIG)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "re_freeze"
            captured = io.StringIO()
            with contextlib.redirect_stdout(captured):
                rc = t02.main(["freeze", "--config", str(artifact_path), "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            re_frozen = out_dir / "inference-config.json"
            raw = json.loads(re_frozen.read_text(encoding="utf-8"))
            self.assertEqual(raw["schema_version"], 1)
            self.assertEqual(raw["config_origin"], "supplied_config")
            self.assertEqual(t02.load_inference_config(re_frozen), (reg, path))

    def test_load_inference_config_validates_metadata_envelope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            valid_cases: list[dict[str, object]] = [
                {
                    "schema_version": 1,
                    "scope": "T02 regional/pathway inference configuration freeze",
                    "config_origin": "defaults",
                    "regional": {"ar1_rho": 0.6},
                    "pathway": {"mean_inter_gene_corr": 0.2},
                },
                {"schema_version": 1, "regional": {"bin_max_gap_bp": 750}},
                {"scope": "custom freeze"},
                {"config_origin": "supplied_config"},
            ]
            for idx, payload in enumerate(valid_cases):
                ok_path = Path(tmp) / f"ok_{idx}.json"
                ok_path.write_text(json.dumps(payload), encoding="utf-8")
                reg, path = t02.load_inference_config(ok_path)
                self.assertIn("ar1_rho", reg)
                self.assertIn("mean_inter_gene_corr", path)

            bad_envelope_cases: list[dict[str, object]] = [
                {"schema_version": True},
                {"schema_version": False},
                {"schema_version": 0},
                {"schema_version": 2},
                {"schema_version": 1.0},
                {"schema_version": "1"},
                {"schema_version": None},
                {"scope": ""},
                {"scope": "   "},
                {"scope": 123},
                {"scope": None},
                {"config_origin": ""},
                {"config_origin": "   "},
                {"config_origin": ["defaults"]},
                {"config_origin": None},
                {
                    "schema_version": 1,
                    "scope": "T02 regional/pathway inference configuration freeze",
                    "config_origin": "defaults",
                    "unexpected_key": "rejected",
                },
            ]
            for idx, payload in enumerate(bad_envelope_cases):
                bad_path = Path(tmp) / f"bad_env_{idx}.json"
                bad_path.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError, msg=f"envelope case {idx}: {payload!r}"):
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


class T02CalibrationBoundaryTests(unittest.TestCase):
    def fixture_bundle(self, replication_direction: int = 1) -> t02.InferenceBundle:
        probes = [
            {
                "probe_id": f"invented-{i}",
                "chrom": "chr1" if i < 3 else "chr2",
                "pos": 100 + i * 100 if i < 3 else 10000 + i * 2000,
                "pval": 0.01 * (i + 1),
                "effect": -1.0 - i if i < 3 else 0.1 * i,
                "masked": False,
            }
            for i in range(6)
        ]
        pathways = {
            "invented-tested": {
                "name": "Invented tested set",
                "probe_indices": [0, 1, 2],
            },
            "invented-held": {"name": "Invented held set", "probe_indices": [3, 4]},
        }
        with (
            mock.patch.object(t02, "_validate_kabuki_completion"),
            mock.patch.object(t02, "_create_synthetic_discovery_probes", return_value=probes),
            mock.patch.object(t02, "_create_synthetic_pathway_membership", return_value=pathways),
            mock.patch.object(
                t02,
                "_load_replication_results",
                side_effect=lambda regions, sets: (
                    {
                        r: {"p_brown": 0.2, "effect_direction": replication_direction}
                        for r in regions
                    },
                    {p: {"p_camera": 0.3, "effect_direction": replication_direction} for p in sets},
                ),
            ),
        ):
            return t02.run_regional_pathway_analysis(Path("unused-invented-root"))

    def test_synthetic_fixture_never_promotes_scientific_results(self) -> None:
        with mock.patch.object(t02, "_validate_kabuki_completion"):
            bundle = t02.run_regional_pathway_analysis(Path("unused-invented-root"))
        self.assertFalse(bundle["promotes_t02_results"])
        report = t02.run_falsification_checks(bundle)
        self.assertFalse(report["promotes_t02_results"])
        self.assertFalse(bundle["real_clinical_data"])
        self.assertFalse(report["real_clinical_data"])
        self.assertTrue(report["all_passed"])
        check_by_name = {item["check"]: item for item in report["checks"]}
        self.assertTrue(check_by_name["brown_conservative_at_high_correlation"]["passed"])
        self.assertTrue(check_by_name["camera_conservative_at_high_correlation"]["passed"])
        qualifying_regions = [
            r for r in bundle["regions"] if r["disposition"] == "tested" and r["probe_count"] >= 10
        ]
        qualifying_pathways = [
            p
            for p in bundle["pathways"]
            if p["disposition"] == "tested" and p["mean_inter_gene_corr"] >= 0.15
        ]
        self.assertGreaterEqual(len(qualifying_regions), 1)
        self.assertGreaterEqual(len(qualifying_pathways), 1)
        readme = t02.render_readme(bundle, report)
        self.assertIn(
            "Brown and CAMERA conservatism vs naive verified on correlated controls.",
            readme,
        )

    def test_missing_correlation_controls_fail_conservatism_and_gate_readme(self) -> None:
        bundle = self.fixture_bundle()
        report = t02.run_falsification_checks(bundle)
        self.assertFalse(report["all_passed"])
        check_by_name = {item["check"]: item for item in report["checks"]}
        brown = check_by_name["brown_conservative_at_high_correlation"]
        camera = check_by_name["camera_conservative_at_high_correlation"]
        self.assertFalse(brown["passed"])
        self.assertFalse(camera["passed"])
        self.assertIn("Unavailable", brown["detail"])
        self.assertIn("Unavailable", camera["detail"])

        readme = t02.render_readme(bundle, report)
        self.assertNotIn("verified on correlated controls", readme)
        self.assertIn(
            "Conservatism checks incomplete (Brown: unverified; CAMERA: unverified).",
            readme,
        )

        # A held/NaN region with probe_count >= 10 must not vacuously satisfy Brown check.
        held_high_n = copy.deepcopy(bundle)
        held_high_n["regions"][1].update(
            {"probe_count": 12, "disposition": "held_insufficient_probes"}
        )
        held_report = t02.run_falsification_checks(held_high_n)
        held_checks = {item["check"]: item for item in held_report["checks"]}
        self.assertFalse(held_checks["brown_conservative_at_high_correlation"]["passed"])

        # Partial availability gates only the unexercised arm in README and keeps all_passed False.
        only_brown = copy.deepcopy(bundle)
        only_brown["regions"][0].update({"probe_count": 10, "p_brown": 0.2, "p_fisher_naive": 0.1})
        only_brown_report = t02.run_falsification_checks(only_brown)
        self.assertFalse(only_brown_report["all_passed"])
        self.assertIn(
            "Conservatism checks incomplete (Brown: passed; CAMERA: unverified).",
            t02.render_readme(only_brown, only_brown_report),
        )

        only_camera = copy.deepcopy(bundle)
        only_camera["pathways"][0].update(
            {"mean_inter_gene_corr": 0.2, "p_camera": 0.3, "p_naive": 0.1}
        )
        only_camera_report = t02.run_falsification_checks(only_camera)
        self.assertFalse(only_camera_report["all_passed"])
        self.assertIn(
            "Conservatism checks incomplete (Brown: unverified; CAMERA: passed).",
            t02.render_readme(only_camera, only_camera_report),
        )

    def test_unsigned_brown_result_does_not_invent_positive_direction(self) -> None:
        for direction in (-1, 1):
            with self.subTest(replication_direction=direction):
                bundle = self.fixture_bundle(direction)
                tested = [r for r in bundle["regions"] if r["disposition"] == "tested"]
                self.assertEqual(len(tested), 1)
                transfer = next(
                    r
                    for r in bundle["regional_transfer"]
                    if r["region_id"] == tested[0]["region_id"]
                )
                self.assertEqual(transfer["replication_p_brown"], 0.2)
                self.assertIsNone(transfer["same_direction"])
                self.assertEqual(transfer["direction_denominator"], 0)
                # The signed CAMERA statistic retains its valid synthetic comparison.
                self.assertEqual(bundle["pathway_transfer"][0]["same_direction"], direction < 0)
                self.assertEqual(bundle["pathway_transfer"][0]["direction_denominator"], 1)

    def test_scientific_execute_stops_before_reading_or_writing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "not-created"
            with mock.patch.object(t02, "run_regional_pathway_analysis") as analysis:
                with self.assertRaisesRegex(ValueError, "separate regional/pathway admission"):
                    t02.main(["execute", "--root", str(root), "--output", str(out_dir)])
                analysis.assert_not_called()
            self.assertFalse(out_dir.exists())
            self.assertEqual(list(root.iterdir()), [])

    def test_calibration_cli_is_deterministic_and_explicitly_nonpromoting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outputs = [root / "first", root / "second"]
            with mock.patch.object(t02, "_validate_kabuki_completion"):
                for out_dir in outputs:
                    captured = io.StringIO()
                    with contextlib.redirect_stdout(captured):
                        self.assertEqual(
                            t02.main(
                                [
                                    "calibrate",
                                    "--root",
                                    str(root),
                                    "--output",
                                    str(out_dir),
                                ]
                            ),
                            0,
                        )
                    summary = json.loads(captured.getvalue())
                    self.assertEqual(summary["scope"], "synthetic_method_calibration_only")
                    self.assertFalse(summary["promotes_t02_results"])
                    self.assertFalse(summary["real_clinical_data"])
                    self.assertTrue(summary["all_passed"])
                    report = json.loads((out_dir / "falsification-checks.json").read_text())
                    self.assertFalse(report["promotes_t02_results"])
                    self.assertFalse(report["real_clinical_data"])
                    self.assertEqual(report["passed_count"], report["total_count"])
                    check_names = {item["check"]: item["passed"] for item in report["checks"]}
                    self.assertTrue(check_names["brown_conservative_at_high_correlation"])
                    self.assertTrue(check_names["camera_conservative_at_high_correlation"])
                    regional_transfer = json.loads((out_dir / "regional-transfer.json").read_text())
                    self.assertTrue(all(r["same_direction"] is None for r in regional_transfer))
                    self.assertEqual(sum(r["direction_denominator"] for r in regional_transfer), 0)
                    readme = (out_dir / "README.md").read_text()
                    self.assertIn("Does not promote T02.results", readme)
                    self.assertIn("Regional direction is unavailable", readme)
                first_bytes = {p.name: p.read_bytes() for p in outputs[0].iterdir()}
                self.assertEqual(len(first_bytes), 8)
                self.assertEqual(
                    first_bytes, {p.name: p.read_bytes() for p in outputs[1].iterdir()}
                )
                with self.assertRaises(FileExistsError):
                    t02.main(["calibrate", "--root", str(root), "--output", str(outputs[0])])
                self.assertEqual(
                    first_bytes, {p.name: p.read_bytes() for p in outputs[0].iterdir()}
                )

    def test_held_rows_keep_full_family_and_transfer_alignment(self) -> None:
        bundle = self.fixture_bundle()
        self.assertEqual(bundle["regional_bh"]["family_size"], 4)
        self.assertEqual(bundle["regional_bh"]["tested_count"], 1)
        self.assertEqual(bundle["pathway_bh"]["family_size"], 2)
        self.assertEqual(bundle["pathway_bh"]["tested_count"], 1)
        for result_key, transfer_key, bh_key, id_key, p_key in (
            (
                "regions",
                "regional_transfer",
                "regional_bh",
                "region_id",
                "replication_p_brown",
            ),
            (
                "pathways",
                "pathway_transfer",
                "pathway_bh",
                "pathway_id",
                "replication_p_camera",
            ),
        ):
            rows, transfers, bh = (
                bundle[result_key],
                bundle[transfer_key],
                bundle[bh_key],
            )
            self.assertEqual(len(rows), len(transfers))
            self.assertEqual(len(rows), len(bh["results"]))
            for row, transfer, adjusted in zip(rows, transfers, bh["results"], strict=True):
                self.assertEqual(row[id_key], transfer[id_key])
                if row["disposition"] != "tested":
                    self.assertIsNone(transfer[p_key])
                    self.assertIsNone(transfer["same_direction"])
                    self.assertEqual(transfer["direction_denominator"], 0)
                    self.assertIsNone(adjusted["q_bh"])

    def test_completion_reference_requires_exact_invented_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                t02._validate_kabuki_completion(root)
            path = root / t02.KABUKI_COMPLETION_PATH
            path.parent.mkdir(parents=True)
            payload = b'{"invented_reference": true}\n'
            path.write_bytes(payload)
            with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                t02._validate_kabuki_completion(root)
            with mock.patch.object(
                t02, "KABUKI_COMPLETION_SHA256", hashlib.sha256(payload).hexdigest()
            ):
                self.assertEqual(
                    t02._validate_kabuki_completion(root), {"invented_reference": True}
                )
                path.write_bytes(b'{"invented_reference": false}\n')
                with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                    t02._validate_kabuki_completion(root)

    def test_invalid_scope_or_failed_falsification_cannot_write_artifacts(self) -> None:
        original = self.fixture_bundle()
        original["regions"][0].update({"probe_count": 10, "p_brown": 0.2, "p_fisher_naive": 0.1})
        original["pathways"][0].update(
            {"mean_inter_gene_corr": 0.2, "p_camera": 0.3, "p_naive": 0.1}
        )
        report = t02.run_falsification_checks(original)
        self.assertTrue(report["all_passed"])
        with tempfile.TemporaryDirectory() as tmp:
            for location, key, value in (
                ("bundle", "promotes_t02_results", True),
                ("bundle", "real_clinical_data", True),
                ("bundle", "scope", "scientific_execution"),
                ("report", "promotes_t02_results", True),
                ("report", "real_clinical_data", True),
                ("report", "scope", "scientific_execution"),
            ):
                with self.subTest(location=location, key=key):
                    bundle, altered_report = (
                        copy.deepcopy(original),
                        copy.deepcopy(report),
                    )
                    target = bundle if location == "bundle" else altered_report
                    target[key] = value
                    out_dir = Path(tmp) / f"{location}-{key}"
                    with self.assertRaises(ValueError):
                        t02.write_qualification_bundle(out_dir, bundle, altered_report)
                    self.assertFalse(out_dir.exists())
            broken = copy.deepcopy(original)
            broken["promotes_t02_results"] = True
            self.assertFalse(t02.run_falsification_checks(broken)["all_passed"])
            broken = copy.deepcopy(original)
            broken["regional_transfer"][0]["same_direction"] = True
            failed = t02.run_falsification_checks(broken)
            self.assertFalse(failed["all_passed"])
            out_dir = Path(tmp) / "failed"
            with self.assertRaises(RuntimeError):
                t02.write_qualification_bundle(out_dir, original, failed)
            self.assertFalse(out_dir.exists())

    def test_falsification_checks_detect_reversed_synthetic_comparisons(self) -> None:
        bundle = self.fixture_bundle()
        bundle["regions"][0].update({"probe_count": 10, "p_brown": 0.2, "p_fisher_naive": 0.1})
        bundle["pathways"][0].update({"mean_inter_gene_corr": 0.2, "p_camera": 0.3, "p_naive": 0.1})
        self.assertTrue(t02.run_falsification_checks(bundle)["all_passed"])
        bundle["regions"][0]["p_brown"] = 0.01
        bundle["pathways"][0]["p_camera"] = 0.01
        failures = {
            item["check"]
            for item in t02.run_falsification_checks(bundle)["checks"]
            if not item["passed"]
        }
        self.assertEqual(
            failures,
            {
                "brown_conservative_at_high_correlation",
                "camera_conservative_at_high_correlation",
            },
        )
        self.assertFalse(t02._expect_value_error(lambda: None))

    def test_strict_json_sanitizer_maps_non_finite_floats_to_null(self) -> None:
        payload = {
            "nan_val": float("nan"),
            "pos_inf": float("inf"),
            "neg_inf": float("-inf"),
            "finite": 0.25,
            "nested_list": [1, float("nan"), {"inner": float("inf")}],
            "nested_tuple": (float("-inf"), "ok", True, None),
        }
        serialized = t02._dumps_strict_json(payload, indent=2)

        def reject_constant(token: str) -> None:
            raise ValueError(f"Non-standard JSON constant: {token}")

        parsed = json.loads(serialized, parse_constant=reject_constant)
        self.assertIsNone(parsed["nan_val"])
        self.assertIsNone(parsed["pos_inf"])
        self.assertIsNone(parsed["neg_inf"])
        self.assertEqual(parsed["finite"], 0.25)
        self.assertEqual(parsed["nested_list"], [1, None, {"inner": None}])
        self.assertEqual(parsed["nested_tuple"], [None, "ok", True, None])

    def test_config_json_preserves_full_precision(self) -> None:
        payload = {
            "ar1_rho": 0.999999999,
            "mean_inter_gene_corr": 0.123456789012345,
            "nested": {"value": 1.23456789012345},
        }
        serialized = t02._dumps_config_json(payload, indent=2)

        def reject_constant(token: str) -> None:
            raise ValueError(f"Non-standard JSON constant: {token}")

        parsed = json.loads(serialized, parse_constant=reject_constant)
        self.assertEqual(parsed["ar1_rho"], 0.999999999)
        self.assertEqual(parsed["mean_inter_gene_corr"], 0.123456789012345)
        self.assertEqual(parsed["nested"]["value"], 1.23456789012345)

    def test_config_json_preserves_precision_in_nested_sequences(self) -> None:
        payload = {
            "nested": [
                {"value": 0.999999999, "not_measured": float("nan")},
                (float("inf"), float("-inf"), 1.23456789012345, True, None, "ok"),
            ]
        }
        serialized = t02._dumps_config_json(payload, indent=None)

        def reject_constant(token: str) -> None:
            raise ValueError(f"Non-standard JSON constant: {token}")

        parsed = json.loads(serialized, parse_constant=reject_constant)
        self.assertEqual(
            parsed,
            {
                "nested": [
                    {"value": 0.999999999, "not_measured": None},
                    [None, None, 1.23456789012345, True, None, "ok"],
                ]
            },
        )
        self.assertIs(parsed["nested"][1][3], True)

    def test_write_qualification_bundle_emits_strict_rfc8259_json(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        bundle = t02.run_regional_pathway_analysis(repo_root)
        report = t02.run_falsification_checks(bundle)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "strict-bundle"
            t02.write_qualification_bundle(out_dir, bundle, report)

            def reject_constant(token: str) -> None:
                raise ValueError(f"Non-standard JSON constant: {token}")

            for name in (
                "regional-results.json",
                "pathway-results.json",
                "regional-bh.json",
                "pathway-bh.json",
                "regional-transfer.json",
                "pathway-transfer.json",
                "falsification-checks.json",
            ):
                raw = (out_dir / name).read_text(encoding="utf-8")
                self.assertTrue(raw.endswith("\n"), f"{name} must end with newline")
                parsed = json.loads(raw, parse_constant=reject_constant)
                self.assertIsNotNone(parsed)

            regions = json.loads(
                (out_dir / "regional-results.json").read_text(encoding="utf-8"),
                parse_constant=reject_constant,
            )
            held = [row for row in regions if row["disposition"] == "held_insufficient_probes"]
            self.assertTrue(held)
            self.assertIsNone(held[0]["p_brown"])

    def test_empty_synthetic_correlation_helpers(self) -> None:
        self.assertEqual(t02._estimate_probe_correlation([]), [])
        self.assertEqual(t02._estimate_inter_gene_correlation([]), 0.0)


if __name__ == "__main__":
    unittest.main()
