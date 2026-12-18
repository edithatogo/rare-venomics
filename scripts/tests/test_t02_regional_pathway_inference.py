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


class T02RealExecutionTests(unittest.TestCase):
    """Tests for the real execution functions (execute-real mode)."""

    def test_compute_ar1_correlation_matrix(self) -> None:
        positions = [0, 1, 2]
        rho = 0.5
        matrix = t02.compute_ar1_correlation_matrix(positions, rho)
        self.assertEqual(len(matrix), 3)
        self.assertEqual(len(matrix[0]), 3)
        # Diagonal should be 1.0
        for i in range(3):
            self.assertAlmostEqual(matrix[i][i], 1.0)
        # Off-diagonal should be rho^|i-j|
        self.assertAlmostEqual(matrix[0][1], 0.5)
        self.assertAlmostEqual(matrix[0][2], 0.25)
        self.assertAlmostEqual(matrix[1][2], 0.5)

    def test_compute_ar1_correlation_matrix_empty(self) -> None:
        matrix = t02.compute_ar1_correlation_matrix([], 0.5)
        self.assertEqual(matrix, [])

    def test_compute_ar1_correlation_matrix_single(self) -> None:
        matrix = t02.compute_ar1_correlation_matrix([100], 0.5)
        self.assertEqual(matrix, [[1.0]])

    def test_load_region_membership(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "regions.tsv"
            path.write_text(
                "region_id\tprobe_id\tchrom\tstart_bp\tend_bp\n"
                "region1\tcg01\tchr1\t1000\t2000\n"
                "region1\tcg02\tchr1\t1500\t2000\n"
                "region2\tcg03\tchr2\t5000\t6000\n",
                encoding="utf-8",
            )
            memberships = t02.load_region_membership(path)
            self.assertEqual(len(memberships), 2)
            # region1
            r1 = next(m for m in memberships if m["region_id"] == "region1")
            self.assertEqual(r1["chrom"], "chr1")
            self.assertEqual(r1["start_bp"], 1000)
            self.assertEqual(r1["end_bp"], 2000)
            self.assertEqual(r1["probe_ids"], ["cg01", "cg02"])
            # region2
            r2 = next(m for m in memberships if m["region_id"] == "region2")
            self.assertEqual(r2["chrom"], "chr2")
            self.assertEqual(r2["start_bp"], 5000)
            self.assertEqual(r2["end_bp"], 6000)
            self.assertEqual(r2["probe_ids"], ["cg03"])

    def test_load_region_membership_missing_column(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "regions.tsv"
            path.write_text("region_id\tprobe_id\tchrom\nregion1\tcg01\tchr1\n", encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                t02.load_region_membership(path)
            self.assertIn("start_bp", str(cm.exception))

    def test_load_pathway_membership(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pathways.tsv"
            path.write_text(
                "pathway_id\tpathway_name\tgene_id\n"
                "path1\tPathway One\tGENE1\n"
                "path1\tPathway One\tGENE2\n"
                "path2\tPathway Two\tGENE3\n",
                encoding="utf-8",
            )
            memberships = t02.load_pathway_membership(path)
            self.assertEqual(len(memberships), 2)
            p1 = next(m for m in memberships if m["pathway_id"] == "path1")
            self.assertEqual(p1["pathway_name"], "Pathway One")
            self.assertEqual(p1["gene_ids"], ["GENE1", "GENE2"])
            p2 = next(m for m in memberships if m["pathway_id"] == "path2")
            self.assertEqual(p2["pathway_name"], "Pathway Two")
            self.assertEqual(p2["gene_ids"], ["GENE3"])

    def test_load_gene_universe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "universe.tsv"
            path.write_text("gene_id\nGENE1\nGENE2\nGENE3\n", encoding="utf-8")
            universe = t02.load_gene_universe(path)
            self.assertEqual(universe, ["GENE1", "GENE2", "GENE3"])

    def test_load_gene_universe_no_header(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "universe.tsv"
            # Use gene names that don't start with "gene" to avoid header detection
            path.write_text("BRCA1\nTP53\nEGFR\n", encoding="utf-8")
            universe = t02.load_gene_universe(path)
            self.assertEqual(universe, ["BRCA1", "TP53", "EGFR"])

    def test_load_probe_to_gene(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mapping.tsv"
            path.write_text("probe_id\tgene_id\ncg01\tGENE1\ncg02\tGENE2\n", encoding="utf-8")
            mapping = t02.load_probe_to_gene(path)
            self.assertEqual(mapping, {"cg01": "GENE1", "cg02": "GENE2"})

    def test_load_probe_to_gene_no_header(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mapping.tsv"
            path.write_text("cg01\tGENE1\ncg02\tGENE2\n", encoding="utf-8")
            mapping = t02.load_probe_to_gene(path)
            self.assertEqual(mapping, {"cg01": "GENE1", "cg02": "GENE2"})

    def test_load_admitted_limma_results(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_path = Path(tmp) / "bundle"
            bundle_path.mkdir()
            results_path = bundle_path / "discovery-limma-results.tsv"
            results_path.write_text(
                "probe_id\tp\teffect\tordinary_se\tmoderated_se\tresidual_df\tmoderated_df\tbh\tci_lower\tci_upper\n"
                "cg01\t0.001\t0.5\t0.1\t0.08\t10.0\t12.0\t0.01\t0.3\t0.7\n"
                "cg02\t0.002\t-0.3\t0.15\t0.12\t10.0\t12.0\t0.02\t-0.6\t0.0\n",
                encoding="utf-8",
            )
            results = t02.load_admitted_limma_results(bundle_path, "discovery")
            self.assertEqual(len(results), 2)
            self.assertIn("cg01", results)
            self.assertIn("cg02", results)
            self.assertAlmostEqual(results["cg01"]["p"], 0.001)
            self.assertAlmostEqual(results["cg01"]["effect"], 0.5)
            self.assertAlmostEqual(results["cg01"]["bh"], 0.01)

    def test_load_admitted_limma_results_missing_column(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_path = Path(tmp) / "bundle"
            bundle_path.mkdir()
            results_path = bundle_path / "discovery-limma-results.tsv"
            results_path.write_text("probe_id\tp\ncg01\t0.001\n", encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                t02.load_admitted_limma_results(bundle_path, "discovery")
            self.assertIn("effect", str(cm.exception))

    def test_run_regional_inference_real_basic(self) -> None:
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
            "cg02": {
                "p": 0.002,
                "effect": -0.3,
                "ordinary_se": 0.15,
                "moderated_se": 0.12,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.02,
                "ci_lower": -0.6,
                "ci_upper": 0.0,
            },
            "cg03": {
                "p": 0.003,
                "effect": 0.2,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.03,
                "ci_lower": 0.0,
                "ci_upper": 0.4,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg02": {
                "p": 0.02,
                "effect": -0.2,
                "ordinary_se": 0.15,
                "moderated_se": 0.12,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.06,
                "ci_lower": -0.5,
                "ci_upper": 0.1,
            },
            "cg03": {
                "p": 0.03,
                "effect": 0.1,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.07,
                "ci_lower": -0.1,
                "ci_upper": 0.3,
            },
        }
        region_memberships = [
            {
                "region_id": "region1",
                "chrom": "chr1",
                "start_bp": 1000,
                "end_bp": 2000,
                "probe_ids": ["cg01", "cg02", "cg03"],
            },
        ]
        region_results, bh_summary = t02.run_regional_inference_real(
            discovery_results, replication_results, region_memberships, 0.5
        )
        self.assertEqual(len(region_results), 1)
        self.assertEqual(region_results[0]["region"], "region1")
        self.assertEqual(region_results[0]["status"], "tested")
        self.assertIsNotNone(region_results[0]["discovery"])
        self.assertIsNotNone(region_results[0]["replication"])
        self.assertIn("p_brown", region_results[0]["discovery"])
        self.assertIn("p_brown", region_results[0]["replication"])
        self.assertEqual(bh_summary["family_size"], 1)
        self.assertEqual(bh_summary["tested_count"], 1)

    def test_run_regional_inference_real_insufficient_probes(self) -> None:
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
            "cg02": {
                "p": 0.002,
                "effect": -0.3,
                "ordinary_se": 0.15,
                "moderated_se": 0.12,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.02,
                "ci_lower": -0.6,
                "ci_upper": 0.0,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg02": {
                "p": 0.02,
                "effect": -0.2,
                "ordinary_se": 0.15,
                "moderated_se": 0.12,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.06,
                "ci_lower": -0.5,
                "ci_upper": 0.1,
            },
        }
        region_memberships = [
            {
                "region_id": "region1",
                "chrom": "chr1",
                "start_bp": 1000,
                "end_bp": 2000,
                "probe_ids": ["cg01", "cg02"],
            },  # Only 2 probes
        ]
        region_results, bh_summary = t02.run_regional_inference_real(
            discovery_results, replication_results, region_memberships, 0.5
        )
        self.assertEqual(len(region_results), 1)
        self.assertEqual(region_results[0]["status"], "held_insufficient_common")
        self.assertIn("minimum 3 required", region_results[0]["reason"])
        self.assertEqual(bh_summary["family_size"], 1)
        self.assertEqual(bh_summary["tested_count"], 0)
        self.assertEqual(bh_summary["missing_count"], 1)

    def test_run_regional_inference_real_missing_probes(self) -> None:
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
        }
        region_memberships = [
            {
                "region_id": "region1",
                "chrom": "chr1",
                "start_bp": 1000,
                "end_bp": 2000,
                "probe_ids": ["cg01", "cg02", "cg03"],
            },  # cg02, cg03 missing
        ]
        region_results, bh_summary = t02.run_regional_inference_real(
            discovery_results, replication_results, region_memberships, 0.5
        )
        self.assertEqual(len(region_results), 1)
        self.assertEqual(region_results[0]["status"], "held_insufficient_common")
        self.assertIn("missing probes", region_results[0]["reason"])

    def test_run_pathway_inference_real_basic(self) -> None:
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
            "cg02": {
                "p": 0.002,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.02,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg03": {
                "p": 0.003,
                "effect": -0.3,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.03,
                "ci_lower": -0.5,
                "ci_upper": -0.1,
            },
            "cg04": {
                "p": 0.004,
                "effect": 0.2,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.04,
                "ci_lower": 0.0,
                "ci_upper": 0.4,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg02": {
                "p": 0.02,
                "effect": 0.3,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.06,
                "ci_lower": 0.1,
                "ci_upper": 0.5,
            },
            "cg03": {
                "p": 0.03,
                "effect": -0.2,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.07,
                "ci_lower": -0.4,
                "ci_upper": 0.0,
            },
            "cg04": {
                "p": 0.04,
                "effect": 0.1,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.08,
                "ci_lower": -0.1,
                "ci_upper": 0.3,
            },
        }
        pathway_memberships = [
            {"pathway_id": "path1", "pathway_name": "Pathway One", "gene_ids": ["GENE1", "GENE2"]},
        ]
        gene_universe = ["GENE1", "GENE2", "GENE3", "GENE4"]
        probe_to_gene = {"cg01": "GENE1", "cg02": "GENE1", "cg03": "GENE2", "cg04": "GENE3"}
        pathway_results, bh_summary = t02.run_pathway_inference_real(
            discovery_results,
            replication_results,
            pathway_memberships,
            gene_universe,
            probe_to_gene,
            0.01,
        )
        self.assertEqual(len(pathway_results), 1)
        self.assertEqual(pathway_results[0]["pathway"], "path1")
        self.assertEqual(pathway_results[0]["status"], "tested")
        self.assertIsNotNone(pathway_results[0]["discovery"])
        self.assertIsNotNone(pathway_results[0]["replication"])
        self.assertIn("p_camera", pathway_results[0]["discovery"])
        self.assertIn("p_camera", pathway_results[0]["replication"])
        self.assertEqual(bh_summary["family_size"], 1)
        self.assertEqual(bh_summary["tested_count"], 1)

    def test_run_pathway_inference_real_insufficient_genes(self) -> None:
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
        }
        pathway_memberships = [
            {
                "pathway_id": "path1",
                "pathway_name": "Pathway One",
                "gene_ids": ["GENE1"],
            },  # Only 1 gene
        ]
        gene_universe = ["GENE1", "GENE2"]
        probe_to_gene = {"cg01": "GENE1"}
        pathway_results, bh_summary = t02.run_pathway_inference_real(
            discovery_results,
            replication_results,
            pathway_memberships,
            gene_universe,
            probe_to_gene,
            0.01,
        )
        self.assertEqual(len(pathway_results), 1)
        self.assertEqual(pathway_results[0]["status"], "held_correlation_not_supplied")
        self.assertIn("minimum 2 required", pathway_results[0]["reason"])
        self.assertEqual(bh_summary["family_size"], 1)
        self.assertEqual(bh_summary["tested_count"], 0)

    def test_write_regional_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01},
                    "replication": {"p_brown": 0.05},
                    "bh_full_family": None,
                },
            ]
            bh_summary = {"family_size": 1, "tested_count": 1, "missing_count": 0, "results": []}
            t02.write_regional_receipt(region_results, bh_summary, out_dir)
            receipt_path = out_dir / "regional-receipt.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["schema_version"], 1)
            self.assertEqual(receipt["protocol_sha256"], t02.PROTOCOL_SHA256)
            self.assertEqual(len(receipt["region_family"]), 1)

    def test_write_pathway_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01},
                    "replication": {"p_camera": 0.05},
                    "bh_full_family": None,
                },
            ]
            bh_summary = {"family_size": 1, "tested_count": 1, "missing_count": 0, "results": []}
            t02.write_pathway_receipt(pathway_results, bh_summary, out_dir)
            receipt_path = out_dir / "pathway-receipt.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["schema_version"], 1)
            self.assertEqual(receipt["protocol_sha256"], t02.PROTOCOL_SHA256)
            self.assertEqual(len(receipt["pathway_family"]), 1)

    def test_write_transfer_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01, "fisher_stat": 10.0},
                    "replication": {"p_brown": 0.05, "fisher_stat": 8.0},
                    "bh_full_family": None,
                },
            ]
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01, "t_camera": 5.0},
                    "replication": {"p_camera": 0.05, "t_camera": 4.0},
                    "bh_full_family": None,
                },
            ]
            t02.write_transfer_receipt(region_results, pathway_results, out_dir)
            receipt_path = out_dir / "transfer-receipt.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["schema_version"], 1)
            self.assertEqual(len(receipt["region_transfer"]), 1)
            self.assertEqual(len(receipt["pathway_transfer"]), 1)

    def test_write_receiving_main_reconciliation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01},
                    "replication": {"p_brown": 0.05},
                    "bh_full_family": None,
                },
                {
                    "region": "region2",
                    "status": "held_insufficient_common",
                    "reason": "test",
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                },
            ]
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01},
                    "replication": {"p_camera": 0.05},
                    "bh_full_family": None,
                },
            ]
            t02.write_receiving_main_reconciliation(region_results, pathway_results, out_dir)
            receipt_path = out_dir / "receiving-main-reconciliation.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["schema_version"], 1)
            self.assertEqual(receipt["reconciliation"]["regions_tested"], 1)
            self.assertEqual(receipt["reconciliation"]["regions_held"], 1)
            self.assertEqual(receipt["reconciliation"]["pathways_tested"], 1)
            self.assertEqual(receipt["reconciliation"]["pathways_held"], 0)

    def test_load_admitted_limma_results_fallback_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_path = Path(tmp) / "bundle"
            bundle_path.mkdir()
            # Use fallback filename (no role prefix)
            results_path = bundle_path / "limma-results.tsv"
            results_path.write_text(
                "probe_id\tp\teffect\tordinary_se\tmoderated_se\tresidual_df\tmoderated_df\tbh\tci_lower\tci_upper\n"
                "cg01\t0.001\t0.5\t0.1\t0.08\t10.0\t12.0\t0.01\t0.3\t0.7\n",
                encoding="utf-8",
            )
            results = t02.load_admitted_limma_results(bundle_path, "discovery")
            self.assertEqual(len(results), 1)
            self.assertAlmostEqual(results["cg01"]["p"], 0.001)

    def test_load_admitted_limma_results_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_path = Path(tmp) / "bundle"
            bundle_path.mkdir()
            results_path = bundle_path / "discovery-limma-results.tsv"
            results_path.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                t02.load_admitted_limma_results(bundle_path, "discovery")
            self.assertIn("Empty limma results file", str(cm.exception))

    def test_load_region_membership_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "regions.tsv"
            path.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                t02.load_region_membership(path)
            self.assertIn("Empty region membership file", str(cm.exception))

    def test_load_pathway_membership_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pathways.tsv"
            path.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                t02.load_pathway_membership(path)
            self.assertIn("Empty pathway membership file", str(cm.exception))

    def test_load_pathway_membership_missing_column(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pathways.tsv"
            path.write_text("pathway_id\tpathway_name\npath1\tPathway One\n", encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                t02.load_pathway_membership(path)
            self.assertIn("gene_id", str(cm.exception))

    def test_run_regional_inference_real_bh_assignment(self) -> None:
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
            "cg02": {
                "p": 0.002,
                "effect": -0.3,
                "ordinary_se": 0.15,
                "moderated_se": 0.12,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.02,
                "ci_lower": -0.6,
                "ci_upper": 0.0,
            },
            "cg03": {
                "p": 0.003,
                "effect": 0.2,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.03,
                "ci_lower": 0.0,
                "ci_upper": 0.4,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg02": {
                "p": 0.02,
                "effect": -0.2,
                "ordinary_se": 0.15,
                "moderated_se": 0.12,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.06,
                "ci_lower": -0.5,
                "ci_upper": 0.1,
            },
            "cg03": {
                "p": 0.03,
                "effect": 0.1,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.07,
                "ci_lower": -0.1,
                "ci_upper": 0.3,
            },
        }
        region_memberships = [
            {
                "region_id": "region1",
                "chrom": "chr1",
                "start_bp": 1000,
                "end_bp": 2000,
                "probe_ids": ["cg01", "cg02", "cg03"],
            },
            {
                "region_id": "region2",
                "chrom": "chr1",
                "start_bp": 3000,
                "end_bp": 4000,
                "probe_ids": ["cg04", "cg05", "cg06"],
            },  # missing probes
        ]
        region_results, bh_summary = t02.run_regional_inference_real(
            discovery_results, replication_results, region_memberships, 0.5
        )
        self.assertEqual(len(region_results), 2)
        # region1 should be tested and have bh_full_family assigned
        r1 = next(r for r in region_results if r["region"] == "region1")
        self.assertEqual(r1["status"], "tested")
        self.assertIsNotNone(r1["bh_full_family"])
        self.assertEqual(r1["bh_full_family"]["family_size"], 2)
        # region2 should be held and not have bh_full_family
        r2 = next(r for r in region_results if r["region"] == "region2")
        self.assertEqual(r2["status"], "held_insufficient_common")
        self.assertIsNone(r2["bh_full_family"])

    def test_run_pathway_inference_real_bh_assignment(self) -> None:
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
            "cg02": {
                "p": 0.002,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.02,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg03": {
                "p": 0.003,
                "effect": -0.3,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.03,
                "ci_lower": -0.5,
                "ci_upper": -0.1,
            },
            "cg04": {
                "p": 0.004,
                "effect": 0.2,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.04,
                "ci_lower": 0.0,
                "ci_upper": 0.4,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg02": {
                "p": 0.02,
                "effect": 0.3,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.06,
                "ci_lower": 0.1,
                "ci_upper": 0.5,
            },
            "cg03": {
                "p": 0.03,
                "effect": -0.2,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.07,
                "ci_lower": -0.4,
                "ci_upper": 0.0,
            },
            "cg04": {
                "p": 0.04,
                "effect": 0.1,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.08,
                "ci_lower": -0.1,
                "ci_upper": 0.3,
            },
        }
        pathway_memberships = [
            {"pathway_id": "path1", "pathway_name": "Pathway One", "gene_ids": ["GENE1", "GENE2"]},
            {
                "pathway_id": "path2",
                "pathway_name": "Pathway Two",
                "gene_ids": ["GENE3"],
            },  # insufficient genes
        ]
        gene_universe = ["GENE1", "GENE2", "GENE3", "GENE4"]
        probe_to_gene = {"cg01": "GENE1", "cg02": "GENE1", "cg03": "GENE2", "cg04": "GENE3"}
        pathway_results, bh_summary = t02.run_pathway_inference_real(
            discovery_results,
            replication_results,
            pathway_memberships,
            gene_universe,
            probe_to_gene,
            0.01,
        )
        self.assertEqual(len(pathway_results), 2)
        p1 = next(p for p in pathway_results if p["pathway"] == "path1")
        self.assertEqual(p1["status"], "tested")
        self.assertIsNotNone(p1["bh_full_family"])
        self.assertEqual(p1["bh_full_family"]["family_size"], 2)
        p2 = next(p for p in pathway_results if p["pathway"] == "path2")
        self.assertEqual(p2["status"], "held_correlation_not_supplied")
        self.assertIsNone(p2["bh_full_family"])

    def test_write_regional_receipt_detailed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01},
                    "replication": {"p_brown": 0.05},
                    "bh_full_family": {
                        "family_size": 1,
                        "tested_count": 1,
                        "missing_count": 0,
                        "results": [],
                    },
                },
            ]
            bh_summary = {"family_size": 1, "tested_count": 1, "missing_count": 0, "results": []}
            t02.write_regional_receipt(region_results, bh_summary, out_dir)
            receipt_path = out_dir / "regional-receipt.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["scope"], t02.SCOPE_LABEL_REAL)
            self.assertEqual(receipt["protocol_sha256"], t02.PROTOCOL_SHA256)
            self.assertEqual(len(receipt["region_family"]), 1)
            self.assertEqual(receipt["region_family"][0]["region"], "region1")

    def test_write_pathway_receipt_detailed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01},
                    "replication": {"p_camera": 0.05},
                    "bh_full_family": {
                        "family_size": 1,
                        "tested_count": 1,
                        "missing_count": 0,
                        "results": [],
                    },
                },
            ]
            bh_summary = {"family_size": 1, "tested_count": 1, "missing_count": 0, "results": []}
            t02.write_pathway_receipt(pathway_results, bh_summary, out_dir)
            receipt_path = out_dir / "pathway-receipt.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["scope"], t02.SCOPE_LABEL_REAL)
            self.assertEqual(receipt["protocol_sha256"], t02.PROTOCOL_SHA256)
            self.assertEqual(len(receipt["pathway_family"]), 1)
            self.assertEqual(receipt["pathway_family"][0]["pathway"], "path1")

    def test_write_transfer_receipt_detailed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01, "fisher_stat": 10.0},
                    "replication": {"p_brown": 0.05, "fisher_stat": 8.0},
                    "bh_full_family": None,
                },
                {
                    "region": "region2",
                    "status": "held_insufficient_common",
                    "reason": "test",
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                },
            ]
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01, "t_camera": 5.0},
                    "replication": {"p_camera": 0.05, "t_camera": 4.0},
                    "bh_full_family": None,
                },
            ]
            t02.write_transfer_receipt(region_results, pathway_results, out_dir)
            receipt_path = out_dir / "transfer-receipt.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["schema_version"], 1)
            self.assertEqual(receipt["protocol_sha256"], t02.PROTOCOL_SHA256)
            self.assertEqual(len(receipt["region_transfer"]), 1)
            self.assertEqual(receipt["region_transfer"][0]["region"], "region1")
            self.assertEqual(receipt["region_transfer"][0]["discovery_selected"], 1)
            self.assertEqual(receipt["region_transfer"][0]["replication_eligible"], 1)
            # region2 is held, should not appear in transfer

    def test_write_receiving_main_reconciliation_detailed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01},
                    "replication": {"p_brown": 0.05},
                    "bh_full_family": None,
                },
                {
                    "region": "region2",
                    "status": "held_insufficient_common",
                    "reason": "test",
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                },
            ]
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01},
                    "replication": {"p_camera": 0.05},
                    "bh_full_family": None,
                },
            ]
            t02.write_receiving_main_reconciliation(region_results, pathway_results, out_dir)
            receipt_path = out_dir / "receiving-main-reconciliation.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["schema_version"], 1)
            self.assertEqual(receipt["scope"], t02.SCOPE_LABEL_REAL)
            self.assertEqual(receipt["protocol_sha256"], t02.PROTOCOL_SHA256)
            self.assertEqual(receipt["reconciliation"]["regions_tested"], 1)
            self.assertEqual(receipt["reconciliation"]["regions_held"], 1)
            self.assertEqual(receipt["reconciliation"]["pathways_tested"], 1)
            self.assertEqual(receipt["reconciliation"]["pathways_held"], 0)
            self.assertEqual(receipt["reconciliation"]["discovery_bh_significant_regions"], 1)
            self.assertEqual(receipt["reconciliation"]["replication_eligible_regions"], 1)

    def test_run_execute_real_mode_validation(self) -> None:
        import argparse

        # Test that execute-real mode validates admission contract
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "output"
            admission = root / "admission.tsv"
            admission.write_text("contract_id\twrong-contract\n", encoding="utf-8")
            args = argparse.Namespace(
                root=root,
                output=out_dir,
                admission=admission,
                admission_sha256="abc",
                n1_sha256="def",
                discovery_bundle=root / "discovery",
                replication_bundle=root / "replication",
                discovery_bundle_sha256="ghi",
                replication_bundle_sha256="jkl",
                region_membership=root / "regions.tsv",
                pathway_membership=root / "pathways.tsv",
                gene_universe=root / "universe.tsv",
                probe_to_gene=root / "mapping.tsv",
                ar1_rho=0.5,
                mean_inter_gene_corr=0.01,
            )
            with self.assertRaises(ValueError) as cm:
                t02.run_execute_real_mode(args)
            self.assertIn("Admission contract mismatch", str(cm.exception))

    def test_load_admitted_limma_results_both_paths_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_path = Path(tmp) / "bundle"
            bundle_path.mkdir()
            # Neither discovery-limma-results.tsv nor limma-results.tsv exists
            with self.assertRaises(FileNotFoundError) as cm:
                t02.load_admitted_limma_results(bundle_path, "discovery")
            self.assertIn("Admitted limma results not found", str(cm.exception))

    def test_run_regional_inference_real_bh_full_family_structure(self) -> None:
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
            "cg02": {
                "p": 0.002,
                "effect": -0.3,
                "ordinary_se": 0.15,
                "moderated_se": 0.12,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.02,
                "ci_lower": -0.6,
                "ci_upper": 0.0,
            },
            "cg03": {
                "p": 0.003,
                "effect": 0.2,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.03,
                "ci_lower": 0.0,
                "ci_upper": 0.4,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg02": {
                "p": 0.02,
                "effect": -0.2,
                "ordinary_se": 0.15,
                "moderated_se": 0.12,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.06,
                "ci_lower": -0.5,
                "ci_upper": 0.1,
            },
            "cg03": {
                "p": 0.03,
                "effect": 0.1,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.07,
                "ci_lower": -0.1,
                "ci_upper": 0.3,
            },
        }
        region_memberships = [
            {
                "region_id": "region1",
                "chrom": "chr1",
                "start_bp": 1000,
                "end_bp": 2000,
                "probe_ids": ["cg01", "cg02", "cg03"],
            },
        ]
        region_results, bh_summary = t02.run_regional_inference_real(
            discovery_results, replication_results, region_memberships, 0.5
        )
        r1 = region_results[0]
        self.assertEqual(r1["status"], "tested")
        self.assertIsNotNone(r1["bh_full_family"])
        bh_fam = r1["bh_full_family"]
        self.assertEqual(bh_fam["family_size"], 1)
        self.assertEqual(bh_fam["tested_count"], 1)
        self.assertEqual(bh_fam["missing_count"], 0)
        self.assertEqual(len(bh_fam["results"]), 1)
        self.assertEqual(bh_fam["results"][0]["disposition"], "tested")
        self.assertIsNotNone(bh_fam["results"][0]["q_bh"])

    def test_run_pathway_inference_real_bh_full_family_structure(self) -> None:
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
            "cg02": {
                "p": 0.002,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.02,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg03": {
                "p": 0.003,
                "effect": -0.3,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.03,
                "ci_lower": -0.5,
                "ci_upper": -0.1,
            },
            "cg04": {
                "p": 0.004,
                "effect": 0.2,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.04,
                "ci_lower": 0.0,
                "ci_upper": 0.4,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg02": {
                "p": 0.02,
                "effect": 0.3,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.06,
                "ci_lower": 0.1,
                "ci_upper": 0.5,
            },
            "cg03": {
                "p": 0.03,
                "effect": -0.2,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.07,
                "ci_lower": -0.4,
                "ci_upper": 0.0,
            },
            "cg04": {
                "p": 0.04,
                "effect": 0.1,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.08,
                "ci_lower": -0.1,
                "ci_upper": 0.3,
            },
        }
        pathway_memberships = [
            {"pathway_id": "path1", "pathway_name": "Pathway One", "gene_ids": ["GENE1", "GENE2"]},
        ]
        gene_universe = ["GENE1", "GENE2", "GENE3", "GENE4"]
        probe_to_gene = {"cg01": "GENE1", "cg02": "GENE1", "cg03": "GENE2", "cg04": "GENE3"}
        pathway_results, bh_summary = t02.run_pathway_inference_real(
            discovery_results,
            replication_results,
            pathway_memberships,
            gene_universe,
            probe_to_gene,
            0.01,
        )
        p1 = pathway_results[0]
        self.assertEqual(p1["status"], "tested")
        self.assertIsNotNone(p1["bh_full_family"])
        bh_fam = p1["bh_full_family"]
        self.assertEqual(bh_fam["family_size"], 1)
        self.assertEqual(bh_fam["tested_count"], 1)
        self.assertEqual(bh_fam["missing_count"], 0)
        self.assertEqual(len(bh_fam["results"]), 1)
        self.assertEqual(bh_fam["results"][0]["disposition"], "tested")
        self.assertIsNotNone(bh_fam["results"][0]["q_bh"])

    def test_write_transfer_receipt_direction_logic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            # Test same direction (both positive)
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01, "fisher_stat": 10.0},
                    "replication": {"p_brown": 0.05, "fisher_stat": 8.0},
                    "bh_full_family": None,
                },
            ]
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01, "t_camera": 5.0},
                    "replication": {"p_camera": 0.05, "t_camera": 4.0},
                    "bh_full_family": None,
                },
            ]
            t02.write_transfer_receipt(region_results, pathway_results, out_dir)
            import json

            receipt = json.loads((out_dir / "transfer-receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["region_transfer"][0]["same_direction"], 1)
            self.assertEqual(receipt["region_transfer"][0]["direction_denominator"], 1)
            self.assertEqual(receipt["pathway_transfer"][0]["same_direction"], 1)
            self.assertEqual(receipt["pathway_transfer"][0]["direction_denominator"], 1)

            # Test opposite direction
            out_dir2 = Path(tmp) / "output2"
            region_results2 = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01, "fisher_stat": 10.0},
                    "replication": {"p_brown": 0.05, "fisher_stat": -8.0},
                    "bh_full_family": None,
                },
            ]
            t02.write_transfer_receipt(region_results2, pathway_results, out_dir2)
            receipt2 = json.loads((out_dir2 / "transfer-receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt2["region_transfer"][0]["same_direction"], 0)

    def test_load_gene_universe_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "universe.tsv"
            path.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                t02.load_gene_universe(path)
            self.assertIn("Empty gene universe file", str(cm.exception))

    def test_load_probe_to_gene_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mapping.tsv"
            path.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError) as cm:
                t02.load_probe_to_gene(path)
            self.assertIn("Empty probe-to-gene mapping file", str(cm.exception))

    def test_load_probe_to_gene_malformed_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mapping.tsv"
            path.write_text("probe_id\tgene_id\ncg01\ncg02\tGENE2\n", encoding="utf-8")
            mapping = t02.load_probe_to_gene(path)
            # Malformed line (cg01 without gene_id) should be skipped
            self.assertEqual(mapping, {"cg02": "GENE2"})

    def test_write_regional_receipt_with_bh_family(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01},
                    "replication": {"p_brown": 0.05},
                    "bh_full_family": {
                        "family_size": 1,
                        "tested_count": 1,
                        "missing_count": 0,
                        "results": [{"disposition": "tested", "q_bh": 0.01}],
                    },
                },
            ]
            bh_summary = {
                "family_size": 1,
                "tested_count": 1,
                "missing_count": 0,
                "results": [{"disposition": "tested", "q_bh": 0.01}],
            }
            t02.write_regional_receipt(region_results, bh_summary, out_dir)
            receipt_path = out_dir / "regional-receipt.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["scope"], t02.SCOPE_LABEL_REAL)
            self.assertEqual(len(receipt["region_family"]), 1)
            self.assertIsNotNone(receipt["region_family"][0]["bh_full_family"])

    def test_write_pathway_receipt_with_bh_family(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01},
                    "replication": {"p_camera": 0.05},
                    "bh_full_family": {
                        "family_size": 1,
                        "tested_count": 1,
                        "missing_count": 0,
                        "results": [{"disposition": "tested", "q_bh": 0.01}],
                    },
                },
            ]
            bh_summary = {
                "family_size": 1,
                "tested_count": 1,
                "missing_count": 0,
                "results": [{"disposition": "tested", "q_bh": 0.01}],
            }
            t02.write_pathway_receipt(pathway_results, bh_summary, out_dir)
            receipt_path = out_dir / "pathway-receipt.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["scope"], t02.SCOPE_LABEL_REAL)
            self.assertEqual(len(receipt["pathway_family"]), 1)
            self.assertIsNotNone(receipt["pathway_family"][0]["bh_full_family"])

    def test_write_transfer_receipt_with_held_regions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01, "fisher_stat": 10.0},
                    "replication": {"p_brown": 0.05, "fisher_stat": 8.0},
                    "bh_full_family": None,
                },
                {
                    "region": "region2",
                    "status": "held_insufficient_common",
                    "reason": "test",
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                },
            ]
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01, "t_camera": 5.0},
                    "replication": {"p_camera": 0.05, "t_camera": 4.0},
                    "bh_full_family": None,
                },
            ]
            t02.write_transfer_receipt(region_results, pathway_results, out_dir)
            receipt_path = out_dir / "transfer-receipt.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            # Only tested regions should appear in transfer
            self.assertEqual(len(receipt["region_transfer"]), 1)
            self.assertEqual(receipt["region_transfer"][0]["region"], "region1")

    def test_write_receiving_main_reconciliation_held_pathways(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01},
                    "replication": {"p_brown": 0.05},
                    "bh_full_family": None,
                },
            ]
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01},
                    "replication": {"p_camera": 0.05},
                    "bh_full_family": None,
                },
                {
                    "pathway": "path2",
                    "status": "held_correlation_not_supplied",
                    "reason": "test",
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                },
            ]
            t02.write_receiving_main_reconciliation(region_results, pathway_results, out_dir)
            receipt_path = out_dir / "receiving-main-reconciliation.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["reconciliation"]["pathways_tested"], 1)
            self.assertEqual(receipt["reconciliation"]["pathways_held"], 1)

    def test_write_receiving_main_reconciliation_significant_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01},
                    "replication": {"p_brown": 0.05},
                    "bh_full_family": None,
                },  # significant
                {
                    "region": "region2",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.1},
                    "replication": {"p_brown": 0.05},
                    "bh_full_family": None,
                },  # not significant
                {
                    "region": "region3",
                    "status": "held_insufficient_common",
                    "reason": "test",
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                },
            ]
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01},
                    "replication": {"p_camera": 0.05},
                    "bh_full_family": None,
                },  # significant
                {
                    "pathway": "path2",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.1},
                    "replication": {"p_camera": 0.05},
                    "bh_full_family": None,
                },  # not significant
            ]
            t02.write_receiving_main_reconciliation(region_results, pathway_results, out_dir)
            import json

            receipt = json.loads(
                (out_dir / "receiving-main-reconciliation.json").read_text(encoding="utf-8")
            )
            self.assertEqual(receipt["reconciliation"]["discovery_bh_significant_regions"], 1)
            self.assertEqual(receipt["reconciliation"]["replication_eligible_regions"], 2)
            self.assertEqual(receipt["reconciliation"]["discovery_bh_significant_pathways"], 1)
            self.assertEqual(receipt["reconciliation"]["replication_eligible_pathways"], 2)

    def test_run_pathway_inference_real_gene_id_none_skipped(self) -> None:
        """Test that probes without gene mapping are skipped."""
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
            "cg02": {  # This probe has no gene mapping
                "p": 0.002,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.02,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg03": {  # Mapped to GENE2
                "p": 0.003,
                "effect": -0.3,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.03,
                "ci_lower": -0.5,
                "ci_upper": -0.1,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
            "cg02": {  # This probe has no gene mapping
                "p": 0.02,
                "effect": 0.3,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.06,
                "ci_lower": 0.1,
                "ci_upper": 0.5,
            },
            "cg03": {  # Mapped to GENE2
                "p": 0.03,
                "effect": -0.2,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.07,
                "ci_lower": -0.4,
                "ci_upper": 0.0,
            },
        }
        pathway_memberships = [
            {"pathway_id": "path1", "pathway_name": "Pathway One", "gene_ids": ["GENE1", "GENE2"]},
        ]
        gene_universe = ["GENE1", "GENE2", "GENE3", "GENE4", "GENE5"]
        # cg02 not in probe_to_gene -> should be skipped
        probe_to_gene = {"cg01": "GENE1", "cg03": "GENE2"}
        pathway_results, bh_summary = t02.run_pathway_inference_real(
            discovery_results,
            replication_results,
            pathway_memberships,
            gene_universe,
            probe_to_gene,
            0.01,
        )
        self.assertEqual(len(pathway_results), 1)
        self.assertEqual(pathway_results[0]["status"], "tested")
        # Only cg01 and cg03 should contribute to gene stats
        self.assertIsNotNone(pathway_results[0]["discovery"])

    def test_run_pathway_inference_real_complement_too_small(self) -> None:
        """Test pathway held when complement is too small."""
        discovery_results = {
            "cg01": {
                "p": 0.001,
                "effect": 0.5,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.01,
                "ci_lower": 0.3,
                "ci_upper": 0.7,
            },
        }
        replication_results = {
            "cg01": {
                "p": 0.01,
                "effect": 0.4,
                "ordinary_se": 0.1,
                "moderated_se": 0.08,
                "residual_df": 10.0,
                "moderated_df": 12.0,
                "bh": 0.05,
                "ci_lower": 0.2,
                "ci_upper": 0.6,
            },
        }
        # Pathway encompasses all but 1 gene in universe
        pathway_memberships = [
            {
                "pathway_id": "path1",
                "pathway_name": "Pathway One",
                "gene_ids": ["GENE1", "GENE2", "GENE3"],
            },
        ]
        gene_universe = ["GENE1", "GENE2", "GENE3", "GENE4"]
        probe_to_gene = {"cg01": "GENE1"}
        pathway_results, bh_summary = t02.run_pathway_inference_real(
            discovery_results,
            replication_results,
            pathway_memberships,
            gene_universe,
            probe_to_gene,
            0.01,
        )
        self.assertEqual(len(pathway_results), 1)
        self.assertEqual(pathway_results[0]["status"], "held_correlation_not_supplied")
        self.assertIn("complement too small", pathway_results[0]["reason"])
        self.assertEqual(bh_summary["tested_count"], 0)

    def test_write_transfer_receipt_direction_logic_opposite(self) -> None:
        """Test transfer receipt with opposite direction effects."""
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            # Region: discovery significant, replication significant, opposite direction
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.01, "fisher_stat": 10.0},
                    "replication": {"p_brown": 0.05, "fisher_stat": -8.0},
                    "bh_full_family": None,
                },
            ]
            # Pathway: discovery significant, replication significant, opposite direction
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.01, "t_camera": 5.0},
                    "replication": {"p_camera": 0.05, "t_camera": -4.0},
                    "bh_full_family": None,
                },
            ]
            t02.write_transfer_receipt(region_results, pathway_results, out_dir)
            receipt_path = out_dir / "transfer-receipt.json"
            self.assertTrue(receipt_path.is_file())
            import json

            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["region_transfer"][0]["same_direction"], 0)
            self.assertEqual(receipt["region_transfer"][0]["direction_denominator"], 1)
            self.assertEqual(receipt["pathway_transfer"][0]["same_direction"], 0)
            self.assertEqual(receipt["pathway_transfer"][0]["direction_denominator"], 1)

    def test_write_transfer_receipt_not_selected(self) -> None:
        """Test transfer receipt when discovery not significant (not selected)."""
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "output"
            # Region: discovery NOT significant (p > 0.05)
            region_results = [
                {
                    "region": "region1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_brown": 0.1, "fisher_stat": 2.0},
                    "replication": {"p_brown": 0.05, "fisher_stat": 8.0},
                    "bh_full_family": None,
                },
            ]
            pathway_results = [
                {
                    "pathway": "path1",
                    "status": "tested",
                    "reason": None,
                    "discovery": {"p_camera": 0.1, "t_camera": 1.5},
                    "replication": {"p_camera": 0.05, "t_camera": 4.0},
                    "bh_full_family": None,
                },
            ]
            t02.write_transfer_receipt(region_results, pathway_results, out_dir)
            import json

            receipt = json.loads((out_dir / "transfer-receipt.json").read_text(encoding="utf-8"))
            # Not selected -> direction_denominator = 0, same_direction = 0
            self.assertEqual(receipt["region_transfer"][0]["discovery_selected"], 0)
            self.assertEqual(receipt["region_transfer"][0]["replication_eligible"], 1)
            self.assertEqual(receipt["region_transfer"][0]["direction_denominator"], 0)
            self.assertEqual(receipt["region_transfer"][0]["same_direction"], 0)
            self.assertEqual(receipt["pathway_transfer"][0]["discovery_selected"], 0)
            self.assertEqual(receipt["pathway_transfer"][0]["direction_denominator"], 0)
            self.assertEqual(receipt["pathway_transfer"][0]["same_direction"], 0)

    def test_run_execute_real_mode_full_flow(self) -> None:
        """Test the full execute-real mode flow with valid inputs."""
        import argparse

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "output"
            admission = root / "admission.tsv"
            admission.write_text("contract_id\tkabuki-native-cpg-v1\n", encoding="utf-8")

            # Discovery bundle
            discovery_bundle = root / "discovery"
            discovery_bundle.mkdir()
            (discovery_bundle / "discovery-limma-results.tsv").write_text(
                "probe_id\tp\teffect\tordinary_se\tmoderated_se\tresidual_df\tmoderated_df\tbh\tci_lower\tci_upper\n"
                "cg01\t0.001\t0.5\t0.1\t0.08\t10.0\t12.0\t0.01\t0.3\t0.7\n"
                "cg02\t0.002\t-0.3\t0.15\t0.12\t10.0\t12.0\t0.02\t-0.6\t0.0\n"
                "cg03\t0.003\t0.2\t0.1\t0.08\t10.0\t12.0\t0.03\t0.0\t0.4\n",
                encoding="utf-8",
            )

            # Replication bundle
            replication_bundle = root / "replication"
            replication_bundle.mkdir()
            (replication_bundle / "replication-limma-results.tsv").write_text(
                "probe_id\tp\teffect\tordinary_se\tmoderated_se\tresidual_df\tmoderated_df\tbh\tci_lower\tci_upper\n"
                "cg01\t0.01\t0.4\t0.1\t0.08\t10.0\t12.0\t0.05\t0.2\t0.6\n"
                "cg02\t0.02\t-0.2\t0.15\t0.12\t10.0\t12.0\t0.06\t-0.5\t0.1\n"
                "cg03\t0.03\t0.1\t0.1\t0.08\t10.0\t12.0\t0.07\t-0.1\t0.3\n",
                encoding="utf-8",
            )

            # Region membership
            region_membership = root / "regions.tsv"
            region_membership.write_text(
                "region_id\tprobe_id\tchrom\tstart_bp\tend_bp\n"
                "region1\tcg01\tchr1\t1000\t2000\n"
                "region1\tcg02\tchr1\t1500\t2000\n"
                "region1\tcg03\tchr1\t2500\t3000\n",
                encoding="utf-8",
            )

            # Pathway membership
            pathway_membership = root / "pathways.tsv"
            pathway_membership.write_text(
                "pathway_id\tpathway_name\tgene_id\n"
                "path1\tPathway One\tGENE1\n"
                "path1\tPathway One\tGENE2\n",
                encoding="utf-8",
            )

            # Gene universe
            gene_universe = root / "universe.tsv"
            gene_universe.write_text("gene_id\nGENE1\nGENE2\nGENE3\n", encoding="utf-8")

            # Probe to gene mapping
            probe_to_gene = root / "mapping.tsv"
            probe_to_gene.write_text(
                "probe_id\tgene_id\ncg01\tGENE1\ncg02\tGENE1\ncg03\tGENE2\n",
                encoding="utf-8",
            )

            args = argparse.Namespace(
                root=root,
                output=out_dir,
                admission=admission,
                admission_sha256="abc",
                n1_sha256="def",
                discovery_bundle=discovery_bundle,
                replication_bundle=replication_bundle,
                discovery_bundle_sha256="ghi",
                replication_bundle_sha256="jkl",
                region_membership=region_membership,
                pathway_membership=pathway_membership,
                gene_universe=gene_universe,
                probe_to_gene=probe_to_gene,
                ar1_rho=0.5,
                mean_inter_gene_corr=0.01,
            )

            # This should run without raising
            rc = t02.run_execute_real_mode(args)
            self.assertEqual(rc, 0)

            # Verify all output files exist
            self.assertTrue((out_dir / "regional-receipt.json").is_file())
            self.assertTrue((out_dir / "pathway-receipt.json").is_file())
            self.assertTrue((out_dir / "transfer-receipt.json").is_file())
            self.assertTrue((out_dir / "receiving-main-reconciliation.json").is_file())
            self.assertTrue((out_dir / "inference-receipt.json").is_file())

            # Verify inference receipt promotes results
            import json

            receipt = json.loads((out_dir / "inference-receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["scope"], t02.SCOPE_LABEL_REAL)
            self.assertTrue(receipt["promotes_t02_results"])
            self.assertEqual(receipt["protocol_sha256"], t02.PROTOCOL_SHA256)
            self.assertEqual(receipt["admission_contract"], t02.ADMISSION_CONTRACT)

    def test_main_execute_real_branch(self) -> None:
        """Test main() dispatches to execute-real command."""

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "output"
            admission = root / "admission.tsv"
            admission.write_text("contract_id\tkabuki-native-cpg-v1\n", encoding="utf-8")

            discovery_bundle = root / "discovery"
            discovery_bundle.mkdir()
            (discovery_bundle / "discovery-limma-results.tsv").write_text(
                "probe_id\tp\teffect\tordinary_se\tmoderated_se\tresidual_df\tmoderated_df\tbh\tci_lower\tci_upper\n"
                "cg01\t0.001\t0.5\t0.1\t0.08\t10.0\t12.0\t0.01\t0.3\t0.7\n"
                "cg02\t0.002\t-0.3\t0.15\t0.12\t10.0\t12.0\t0.02\t-0.6\t0.0\n"
                "cg03\t0.003\t0.2\t0.1\t0.08\t10.0\t12.0\t0.03\t0.0\t0.4\n",
                encoding="utf-8",
            )

            replication_bundle = root / "replication"
            replication_bundle.mkdir()
            (replication_bundle / "replication-limma-results.tsv").write_text(
                "probe_id\tp\teffect\tordinary_se\tmoderated_se\tresidual_df\tmoderated_df\tbh\tci_lower\tci_upper\n"
                "cg01\t0.01\t0.4\t0.1\t0.08\t10.0\t12.0\t0.05\t0.2\t0.6\n"
                "cg02\t0.02\t-0.2\t0.15\t0.12\t10.0\t12.0\t0.06\t-0.5\t0.1\n"
                "cg03\t0.03\t0.1\t0.1\t0.08\t10.0\t12.0\t0.07\t-0.1\t0.3\n",
                encoding="utf-8",
            )

            region_membership = root / "regions.tsv"
            region_membership.write_text(
                "region_id\tprobe_id\tchrom\tstart_bp\tend_bp\n"
                "region1\tcg01\tchr1\t1000\t2000\n"
                "region1\tcg02\tchr1\t1500\t2000\n"
                "region1\tcg03\tchr1\t2500\t3000\n",
                encoding="utf-8",
            )

            pathway_membership = root / "pathways.tsv"
            pathway_membership.write_text(
                "pathway_id\tpathway_name\tgene_id\n"
                "path1\tPathway One\tGENE1\n"
                "path1\tPathway One\tGENE2\n",
                encoding="utf-8",
            )

            gene_universe = root / "universe.tsv"
            gene_universe.write_text("gene_id\nGENE1\nGENE2\nGENE3\n", encoding="utf-8")

            probe_to_gene = root / "mapping.tsv"
            probe_to_gene.write_text(
                "probe_id\tgene_id\ncg01\tGENE1\ncg02\tGENE1\ncg03\tGENE2\n",
                encoding="utf-8",
            )

            # Call main with execute-real args
            argv = [
                "execute-real",
                "--root",
                str(root),
                "--output",
                str(out_dir),
                "--admission",
                str(admission),
                "--admission-sha256",
                "abc",
                "--n1-sha256",
                "def",
                "--discovery-bundle",
                str(discovery_bundle),
                "--replication-bundle",
                str(replication_bundle),
                "--discovery-bundle-sha256",
                "ghi",
                "--replication-bundle-sha256",
                "jkl",
                "--region-membership",
                str(region_membership),
                "--pathway-membership",
                str(pathway_membership),
                "--gene-universe",
                str(gene_universe),
                "--probe-to-gene",
                str(probe_to_gene),
                "--ar1-rho",
                "0.5",
                "--mean-inter-gene-corr",
                "0.01",
            ]
            rc = t02.main(argv)
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "inference-receipt.json").is_file())


if __name__ == "__main__":
    unittest.main()
