# SPDX-License-Identifier: Apache-2.0
"""Offline tests for synthetic T02 qualification and the empirical admission boundary."""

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
import t02_regional_pathway_runner as runner

REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_valid_bundle(
    *,
    include_residuals: bool = True,
    discovery_probe_effects: list[float] | None = None,
    replication_shift: float = 0.0,
) -> dict[str, object]:
    effects = discovery_probe_effects or [0.80, 0.72, 0.65, 0.58, -0.40, -0.35, -0.30, 0.15]
    disc_probes: list[dict[str, object]] = [
        {
            "probe_id": "cg000001",
            "chrom": "chr1",
            "pos": 1000,
            "pval": 0.0005,
            "effect": effects[0],
            "masked": False,
        },
        {
            "probe_id": "cg000002",
            "chrom": "chr1",
            "pos": 1300,
            "pval": 0.0010,
            "effect": effects[1],
            "masked": False,
        },
        {
            "probe_id": "cg000003",
            "chrom": "chr1",
            "pos": 1600,
            "pval": 0.0020,
            "effect": effects[2],
            "masked": False,
        },
        {
            "probe_id": "cg000004",
            "chrom": "chr1",
            "pos": 1900,
            "pval": 0.0030,
            "effect": effects[3],
            "masked": False,
        },
        {
            "probe_id": "cg000005",
            "chrom": "chr2",
            "pos": 5000,
            "pval": 0.0100,
            "effect": effects[4],
            "masked": False,
        },
        {
            "probe_id": "cg000006",
            "chrom": "chr2",
            "pos": 5400,
            "pval": 0.0200,
            "effect": effects[5],
            "masked": False,
        },
        {
            "probe_id": "cg000007",
            "chrom": "chr2",
            "pos": 5800,
            "pval": 0.0300,
            "effect": effects[6],
            "masked": False,
        },
        {
            "probe_id": "cg000008",
            "chrom": "chr3",
            "pos": 9000,
            "pval": 0.2500,
            "effect": effects[7],
            "masked": False,
        },
        {
            "probe_id": "cg000009",
            "chrom": "chr3",
            "pos": 9200,
            "pval": None,
            "effect": 0.05,
            "masked": True,
        },
    ]

    rep_probes: list[dict[str, object]] = [
        {
            "probe_id": "cg000001",
            "chrom": "chr1",
            "pos": 1000,
            "pval": 0.0004,
            "effect": 0.75 + replication_shift,
        },
        {
            "probe_id": "cg000002",
            "chrom": "chr1",
            "pos": 1300,
            "pval": 0.0008,
            "effect": 0.70 + replication_shift,
        },
        {
            "probe_id": "cg000003",
            "chrom": "chr1",
            "pos": 1600,
            "pval": 0.0012,
            "effect": 0.60 + replication_shift,
        },
        {
            "probe_id": "cg000004",
            "chrom": "chr1",
            "pos": 1900,
            "pval": 0.0025,
            "effect": 0.55 + replication_shift,
        },
        {
            "probe_id": "cg000005",
            "chrom": "chr2",
            "pos": 5000,
            "pval": 0.4000,
            "effect": -0.10 - replication_shift,
        },
        {
            "probe_id": "cg000006",
            "chrom": "chr2",
            "pos": 5400,
            "pval": 0.5000,
            "effect": -0.05 - replication_shift,
        },
        {
            "probe_id": "cg000007",
            "chrom": "chr2",
            "pos": 5800,
            "pval": 0.6000,
            "effect": -0.02 - replication_shift,
        },
    ]

    disc_genes: list[dict[str, object]] = [
        {"gene_id": "G1", "stat": 3.4},
        {"gene_id": "G2", "stat": 3.1},
        {"gene_id": "G3", "stat": 2.9},
        {"gene_id": "G4", "stat": 2.7},
        {"gene_id": "G5", "stat": -2.8},
        {"gene_id": "G6", "stat": -2.4},
        {"gene_id": "G7", "stat": -2.1},
        {"gene_id": "G8", "stat": 0.2},
        {"gene_id": "G9", "stat": -0.1},
        {"gene_id": "G10", "stat": 0.3},
    ]
    rep_genes: list[dict[str, object]] = [
        {"gene_id": "G1", "stat": 3.2 + replication_shift},
        {"gene_id": "G2", "stat": 2.8 + replication_shift},
        {"gene_id": "G3", "stat": 2.5 + replication_shift},
        {"gene_id": "G4", "stat": 2.3 + replication_shift},
        {"gene_id": "G5", "stat": 1.8 - replication_shift},
        {"gene_id": "G6", "stat": 1.5 - replication_shift},
        {"gene_id": "G7", "stat": 1.3 - replication_shift},
        {"gene_id": "G8", "stat": -0.3},
        {"gene_id": "G9", "stat": -0.2},
        {"gene_id": "G10", "stat": -0.1},
    ]
    if include_residuals:
        residual_patterns = [
            [1.0, 2.0, 3.0, 4.0],
            [1.1, 2.1, 2.9, 4.2],
            [0.9, 1.8, 3.1, 3.8],
            [1.0, 1.9, 2.8, 4.1],
            [-1.0, -0.5, 0.5, 1.0],
            [-0.9, -0.4, 0.6, 0.9],
            [-1.1, -0.6, 0.4, 1.1],
            [0.2, -0.4, 0.6, -0.3],
            [-0.5, 0.3, -0.2, 0.4],
            [0.1, 0.4, -0.5, 0.2],
        ]
        for gene, pattern in zip(disc_genes, residual_patterns, strict=True):
            gene["residuals"] = list(pattern)
        for gene, pattern in zip(rep_genes, residual_patterns, strict=True):
            gene["residuals"] = [val + replication_shift for val in pattern]

    pathways: list[dict[str, object]] = [
        {
            "pathway_id": "R-HSA-000001",
            "pathway_name": "Chromatin Remodeling",
            "gene_ids": ["G1", "G2", "G3", "G4", "G1"],
        },
        {
            "pathway_id": "R-HSA-000002",
            "pathway_name": "Developmental Signaling",
            "gene_ids": ["G5", "G6", "G7"],
        },
        {
            "pathway_id": "R-HSA-000003",
            "pathway_name": "Too Small Pathway",
            "gene_ids": ["G8", "G9"],
        },
    ]

    return {
        "schema_version": 1,
        "synthetic_roundtrip_fixture": True,
        "cohort_admission_approved": True,
        "protocol_sha256": runner.EXPECTED_PROTOCOL_SHA256,
        "pathways": pathways,
        "discovery": {
            "cohort_id": "GSE97362",
            "cases": 11,
            "controls": 11,
            "probes": disc_probes,
            "genes": disc_genes,
        },
        "replication": {
            "cohort_id": "GSE116300",
            "cases": 9,
            "controls": 9,
            "probes": rep_probes,
            "genes": rep_genes,
        },
    }


def _write_bundle(tmp_path: Path, payload: object, name: str = "bundle.json") -> tuple[Path, str]:
    bundle_path = tmp_path / name
    text = json.dumps(payload, indent=2) + "\n"
    bundle_path.write_text(text, encoding="utf-8")
    digest = hashlib.sha256(bundle_path.read_bytes()).hexdigest()
    return bundle_path, digest


class T02RegionalPathwayRunnerTests(unittest.TestCase):
    def test_empirical_admission_rejects_before_read_output_or_numerics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle_path, bundle_sha = _write_bundle(root, _make_valid_bundle())
            output = root / "held-output"
            with (
                mock.patch.object(Path, "read_bytes") as read_bytes,
                mock.patch.object(runner, "_require_fresh_out_dir") as prepare_output,
                mock.patch.object(runner, "_execute_cohort_inference") as numerical,
            ):
                for path, digest in (
                    (bundle_path, bundle_sha),
                    (root / "missing.json", "not-a-digest"),
                ):
                    with self.assertRaisesRegex(ValueError, "separate verified regional/pathway"):
                        runner.run_execute_admitted(path, digest, output)
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    status = runner.main(
                        [
                            "execute-admitted",
                            "--cohort-bundle",
                            str(bundle_path),
                            "--expected-sha256",
                            bundle_sha,
                            "--out-dir",
                            str(output),
                        ]
                    )
                self.assertEqual(status, 1)
                self.assertIn("execution is held", stderr.getvalue())
                read_bytes.assert_not_called()
                prepare_output.assert_not_called()
                numerical.assert_not_called()
            self.assertFalse(output.exists())

    def test_synthetic_qualification_requires_explicit_fixture_identity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for index, marker in enumerate((None, False, 0, 1, "true")):
                bundle = _make_valid_bundle()
                if marker is None:
                    bundle.pop("synthetic_roundtrip_fixture")
                else:
                    bundle["synthetic_roundtrip_fixture"] = marker
                path, digest = _write_bundle(root, bundle, f"unqualified-{index}.json")
                output = root / f"output-{index}"
                with (
                    mock.patch.object(runner, "_execute_cohort_inference") as numerical,
                    self.assertRaisesRegex(ValueError, "requires synthetic_roundtrip_fixture"),
                ):
                    runner.run_qualify_synthetic(path, digest, output)
                numerical.assert_not_called()
                self.assertFalse(output.exists())

    def test_strict_json_helpers_and_sanitization(self) -> None:
        sanitized = runner.sanitize_json_value(
            {
                "nan_val": float("nan"),
                "pos_inf": float("inf"),
                "neg_inf": float("-inf"),
                "finite": 1.25,
                "nested": [float("nan"), (float("inf"), "ok", 7)],
            }
        )
        self.assertEqual(
            sanitized,
            {
                "nan_val": None,
                "pos_inf": None,
                "neg_inf": None,
                "finite": 1.25,
                "nested": [None, [None, "ok", 7]],
            },
        )
        encoded = runner.dumps_strict_json({"x": float("nan"), "y": 2.5}, indent=None)
        self.assertEqual(encoded, '{"x": null, "y": 2.5}')

        for bad in ('{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}'):
            with self.assertRaises(ValueError):
                runner.loads_strict_json(bad)

        with tempfile.TemporaryDirectory() as tmp:
            bad_file = Path(tmp) / "bad.json"
            bad_file.write_text('{"x": NaN}\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                runner.verify_strict_json_file(bad_file)

    def test_qualify_end_to_end_and_refuses_existing_out_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "qualify-out"
            stdout_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf):
                rc = runner.main(["qualify", "--out-dir", str(out_dir), "--root", str(REPO_ROOT)])
            self.assertEqual(rc, 0)

            summary = json.loads(stdout_buf.getvalue())
            self.assertEqual(summary["mode"], "qualify")
            self.assertFalse(summary["promotes_t02_results"])
            self.assertEqual(summary["protocol_sha256"], runner.EXPECTED_PROTOCOL_SHA256)

            receipt_path = out_dir / "qualification-receipt.json"
            self.assertTrue(receipt_path.is_file())
            receipt = runner.verify_strict_json_file(receipt_path)
            assert isinstance(receipt, dict)
            self.assertEqual(receipt["mode"], "qualify")
            self.assertFalse(receipt["promotes_t02_results"])
            self.assertFalse(receipt["real_clinical_data"])
            self.assertEqual(receipt["protocol_sha256"], runner.EXPECTED_PROTOCOL_SHA256)
            self.assertTrue(receipt["strict_json_verified"])
            self.assertGreater(receipt["json_files_verified"], 0)
            self.assertEqual(receipt["file_count"], len(receipt["files"]))
            paths = {entry["path"] for entry in receipt["files"]}
            self.assertIn("freeze/inference-config.json", paths)
            self.assertIn("freeze/method-spec.json", paths)
            self.assertIn("calibration/falsification-checks.json", paths)
            for entry in receipt["files"]:
                disk_path = out_dir / entry["path"]
                raw = disk_path.read_bytes()
                self.assertEqual(entry["bytes"], len(raw))
                self.assertEqual(entry["sha256"], hashlib.sha256(raw).hexdigest())

            # Refuses existing --out-dir cleanly (both API and CLI).
            with self.assertRaises(FileExistsError):
                runner.run_qualify(out_dir, root=REPO_ROOT)

            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                rc_dup = runner.main(["qualify", "--out-dir", str(out_dir)])
            self.assertEqual(rc_dup, 1)
            self.assertIn("existing output directory", stderr_buf.getvalue())

            # Default root auto-detection also works when --root is omitted.
            out_dir_default = Path(tmp) / "qualify-default-root"
            receipt_default = runner.run_qualify(out_dir_default)
            self.assertEqual(receipt_default["mode"], "qualify")

    def test_qualify_synthetic_end_to_end_and_discovery_only_locking(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bundle_a = _make_valid_bundle(include_residuals=True, replication_shift=0.0)
            path_a, sha_a = _write_bundle(tmp_path, bundle_a, "bundle_a.json")
            out_a = tmp_path / "run-a"

            stdout_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf):
                rc = runner.main(
                    [
                        "qualify-synthetic",
                        "--cohort-bundle",
                        str(path_a),
                        "--expected-sha256",
                        sha_a.upper(),
                        "--out-dir",
                        str(out_a),
                    ]
                )
            self.assertEqual(rc, 0)
            cli_out = json.loads(stdout_buf.getvalue())
            self.assertEqual(cli_out["mode"], "qualify-synthetic")
            self.assertEqual(cli_out["result_scope"], "synthetic_qualification_only")
            self.assertTrue(cli_out["synthetic_roundtrip_fixture"])
            self.assertFalse(cli_out["scientific_admission"])
            self.assertFalse(cli_out["promotes_t02_results"])
            self.assertEqual(cli_out["cohort_bundle_sha256"], sha_a)

            manifest_a = runner.verify_strict_json_file(out_a / "execution-manifest.json")
            assert isinstance(manifest_a, dict)
            self.assertFalse(manifest_a["promotes_t02_results"])
            self.assertEqual(manifest_a["mode"], "qualify-synthetic")
            self.assertEqual(manifest_a["result_scope"], "synthetic_qualification_only")
            self.assertTrue(manifest_a["synthetic_roundtrip_fixture"])
            self.assertFalse(manifest_a["scientific_admission"])
            self.assertTrue(manifest_a["requires_independent_receiving"])
            self.assertEqual(manifest_a["discovery_cohort"]["cohort_id"], "GSE97362")
            self.assertEqual(manifest_a["discovery_cohort"]["cases"], 11)
            self.assertEqual(manifest_a["discovery_cohort"]["controls"], 11)
            self.assertEqual(manifest_a["replication_cohort"]["cohort_id"], "GSE116300")
            self.assertEqual(manifest_a["replication_cohort"]["cases"], 9)
            self.assertEqual(manifest_a["replication_cohort"]["controls"], 9)
            self.assertEqual(manifest_a["file_count"], 4)
            for entry in manifest_a["files"]:
                raw = (out_a / entry["path"]).read_bytes()
                self.assertEqual(entry["bytes"], len(raw))
                self.assertEqual(entry["sha256"], hashlib.sha256(raw).hexdigest())

            frozen_a_bytes = (out_a / "frozen-discovery-config.json").read_bytes()
            frozen_a = json.loads(frozen_a_bytes.decode("utf-8"))
            self.assertGreaterEqual(frozen_a["regional"]["ar1_rho"], 0.0)
            self.assertLessEqual(frozen_a["regional"]["ar1_rho"], 0.99)
            self.assertGreaterEqual(frozen_a["pathway"]["mean_inter_gene_corr"], 0.0)
            self.assertLessEqual(frozen_a["pathway"]["mean_inter_gene_corr"], 0.99)
            self.assertEqual(
                frozen_a["inter_gene_corr_estimation_method"],
                "discovery_pathway_residual_pairwise_pearson",
            )

            transfer_a = json.loads((out_a / "transfer-receipt.json").read_text(encoding="utf-8"))
            self.assertFalse(transfer_a["promotes_t02_results"])
            self.assertTrue(transfer_a["requires_independent_receiving"])
            self.assertEqual(transfer_a["summary"]["matched_tested_regions"], 2)
            self.assertEqual(transfer_a["summary"]["nominal_replicated_regions"], 1)
            self.assertEqual(transfer_a["summary"]["bh_replicated_regions"], 1)
            self.assertEqual(transfer_a["summary"]["matched_tested_pathways"], 2)
            self.assertEqual(transfer_a["summary"]["pathway_direction_denominator"], 2)
            self.assertEqual(transfer_a["summary"]["pathway_same_direction_count"], 1)
            self.assertAlmostEqual(transfer_a["summary"]["pathway_direction_concordance"], 0.5)
            for reg_entry in transfer_a["regional_transfer"]:
                self.assertIsNone(reg_entry["same_direction"])
                self.assertEqual(reg_entry["direction_denominator"], 0)

            # Mutate ONLY replication probes & genes substantially; frozen config MUST stay byte-identical!
            bundle_b = copy.deepcopy(bundle_a)
            rep = bundle_b["replication"]
            assert isinstance(rep, dict)
            for probe in rep["probes"]:
                probe["effect"] = -5.0 * float(probe["effect"])
                probe["pval"] = 0.99
            for idx, gene in enumerate(rep["genes"]):
                gene["stat"] = (-1.0 if idx % 2 == 0 else 1.0) * (idx + 0.5)
                gene["residuals"] = [(-1.0) ** (idx + k) * (k + 1.0) for k in range(4)]

            path_b, sha_b = _write_bundle(tmp_path, bundle_b, "bundle_b.json")
            out_b = tmp_path / "run-b"
            runner.run_qualify_synthetic(path_b, sha_b, out_b)

            frozen_b_bytes = (out_b / "frozen-discovery-config.json").read_bytes()
            self.assertEqual(frozen_a_bytes, frozen_b_bytes)
            self.assertNotEqual(
                (out_a / "replication-results.json").read_bytes(),
                (out_b / "replication-results.json").read_bytes(),
            )

    def test_qualify_synthetic_icc_fallback_and_clamping_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Without residuals -> uses ICC estimator.
            bundle = _make_valid_bundle(include_residuals=False)
            bundle_path, sha = _write_bundle(tmp_path, bundle)
            out_dir = tmp_path / "icc-run"
            manifest = runner.run_qualify_synthetic(bundle_path, sha, out_dir)
            frozen = json.loads(
                (out_dir / "frozen-discovery-config.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                frozen["inter_gene_corr_estimation_method"],
                "discovery_pathway_stat_icc",
            )
            self.assertGreater(manifest["frozen_pathway_config"]["mean_inter_gene_corr"], 0.0)
            self.assertLessEqual(manifest["frozen_pathway_config"]["mean_inter_gene_corr"], 0.99)

            # Single eligible pathway (< 2 groups) -> ICC returns 0.0, and zero jointly tested
            # pathways yields pathway_direction_concordance = None.
            bundle_one = _make_valid_bundle(include_residuals=False)
            bundle_one["pathways"] = [
                {
                    "pathway_id": "R-HSA-SMALL",
                    "pathway_name": "Small",
                    "gene_ids": ["G1", "G2"],
                }
            ]
            # Also make discovery probe effects constant so lag-1 correlation falls back to 0.0.
            disc_one = bundle_one["discovery"]
            assert isinstance(disc_one, dict)
            for probe in disc_one["probes"]:
                probe["effect"] = 1.0
            path_one, sha_one = _write_bundle(tmp_path, bundle_one, "one.json")
            out_one = tmp_path / "one-run"
            runner.run_qualify_synthetic(path_one, sha_one, out_one)
            frozen_one = json.loads(
                (out_one / "frozen-discovery-config.json").read_text(encoding="utf-8")
            )
            self.assertEqual(frozen_one["regional"]["ar1_rho"], 0.0)
            self.assertEqual(frozen_one["pathway"]["mean_inter_gene_corr"], 0.0)
            transfer_one = json.loads(
                (out_one / "transfer-receipt.json").read_text(encoding="utf-8")
            )
            self.assertIsNone(transfer_one["summary"]["pathway_direction_concordance"])

            # Constant gene stats across 2 pathways -> denom == 0 in ICC -> 0.0.
            const_genes: list[runner.ValidatedGene] = [
                {"gene_id": f"G{i}", "stat": 1.0, "residuals": None} for i in range(1, 7)
            ]
            const_pathways: list[runner.ValidatedPathway] = [
                {"pathway_id": "P1", "pathway_name": "P1", "gene_ids": ["G1", "G2", "G3"]},
                {"pathway_id": "P2", "pathway_name": "P2", "gene_ids": ["G4", "G5", "G6"]},
            ]
            icc_val, method = runner.estimate_discovery_inter_gene_corr(const_genes, const_pathways)
            self.assertEqual(icc_val, 0.0)
            self.assertEqual(method, "discovery_pathway_stat_icc")

            # Constant residuals -> pair_corrs empty -> 0.0.
            const_res_genes: list[runner.ValidatedGene] = [
                {"gene_id": f"G{i}", "stat": float(i), "residuals": [1.0, 1.0, 1.0]}
                for i in range(1, 5)
            ]
            res_val, res_method = runner.estimate_discovery_inter_gene_corr(
                const_res_genes,
                [{"pathway_id": "P1", "pathway_name": "P1", "gene_ids": ["G1", "G2", "G3"]}],
            )
            self.assertEqual(res_val, 0.0)
            self.assertEqual(res_method, "discovery_pathway_residual_pairwise_pearson")

            # Short sequence in _pearson_corr returns None.
            self.assertIsNone(runner._pearson_corr([1.0], [2.0]))  # pyright: ignore[reportPrivateUsage]
            # Clamping bounds check.
            self.assertEqual(runner._clamp_corr(-0.5), 0.0)  # pyright: ignore[reportPrivateUsage]
            self.assertEqual(runner._clamp_corr(1.0), 0.99)  # pyright: ignore[reportPrivateUsage]

    def test_negative_controls_admission_hashes_and_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            valid = _make_valid_bundle()
            valid_path, valid_sha = _write_bundle(tmp_path, valid, "valid.json")

            # Invalid SHA-256 format.
            with self.assertRaises(ValueError):
                runner.run_qualify_synthetic(valid_path, "not-a-hex-digest", tmp_path / "o1")

            # SHA-256 mismatch.
            wrong_sha = "0" * 64
            with self.assertRaises(ValueError):
                runner.run_qualify_synthetic(valid_path, wrong_sha, tmp_path / "o2")

            # Missing cohort bundle file.
            with self.assertRaises(FileNotFoundError):
                runner.run_qualify_synthetic(tmp_path / "missing.json", valid_sha, tmp_path / "o3")

            # Protocol mismatch via CLI parameter.
            with self.assertRaises(ValueError):
                runner.run_qualify_synthetic(
                    valid_path,
                    valid_sha,
                    tmp_path / "o4",
                    protocol_sha256="1" * 64,
                )

            # Existing output directory / symlink refused.
            existing = tmp_path / "exists"
            existing.mkdir()
            with self.assertRaises(FileExistsError):
                runner.run_qualify_synthetic(valid_path, valid_sha, existing)

            link_out = tmp_path / "link-out"
            link_out.symlink_to(tmp_path / "dangling-target")
            with self.assertRaises(FileExistsError):
                runner.run_qualify_synthetic(valid_path, valid_sha, link_out)

            # Unapproved admission (False, 1, missing).
            for bad_approval in (False, 1, "true", None):
                bad_bundle = copy.deepcopy(valid)
                if bad_approval is None:
                    del bad_bundle["cohort_admission_approved"]
                else:
                    bad_bundle["cohort_admission_approved"] = bad_approval
                p, s = _write_bundle(tmp_path, bad_bundle, f"unapproved_{bad_approval}.json")
                with self.assertRaises(ValueError):
                    runner.run_qualify_synthetic(p, s, tmp_path / f"out_unapp_{bad_approval}")

            # Bundle protocol mismatch.
            bad_proto = copy.deepcopy(valid)
            bad_proto["protocol_sha256"] = "f" * 64
            p, s = _write_bundle(tmp_path, bad_proto, "bad_proto.json")
            with self.assertRaises(ValueError):
                runner.run_qualify_synthetic(p, s, tmp_path / "out_proto")

            # Non-object root JSON.
            p_arr, s_arr = _write_bundle(tmp_path, [1, 2, 3], "arr.json")
            with self.assertRaises(ValueError):
                runner.run_qualify_synthetic(p_arr, s_arr, tmp_path / "out_arr")

            # CLI error path returns exit code 1.
            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                rc_err = runner.main(
                    [
                        "qualify-synthetic",
                        "--cohort-bundle",
                        str(valid_path),
                        "--expected-sha256",
                        wrong_sha,
                        "--out-dir",
                        str(tmp_path / "out_cli_err"),
                    ]
                )
            self.assertEqual(rc_err, 1)
            self.assertIn("SHA-256 mismatch", stderr_buf.getvalue())

    def test_negative_controls_cohort_counts_probes_genes_pathways_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            base = _make_valid_bundle()

            mutations: list[tuple[str, object]] = []

            # Wrong discovery cohort id and sample counts.
            b_disc_id = copy.deepcopy(base)
            b_disc_id["discovery"]["cohort_id"] = "GSE00000"  # type: ignore[index]
            mutations.append(("disc_id", b_disc_id))

            b_disc_cases = copy.deepcopy(base)
            b_disc_cases["discovery"]["cases"] = 10  # type: ignore[index]
            mutations.append(("disc_cases", b_disc_cases))

            b_disc_bool = copy.deepcopy(base)
            b_disc_bool["discovery"]["controls"] = True  # type: ignore[index]
            mutations.append(("disc_bool", b_disc_bool))

            # Wrong replication cohort id and sample counts.
            b_rep_id = copy.deepcopy(base)
            b_rep_id["replication"]["cohort_id"] = "GSE97362"  # type: ignore[index]
            mutations.append(("rep_id", b_rep_id))

            b_rep_cases = copy.deepcopy(base)
            b_rep_cases["replication"]["cases"] = 11  # type: ignore[index]
            mutations.append(("rep_cases", b_rep_cases))

            b_rep_ctrls = copy.deepcopy(base)
            b_rep_ctrls["replication"]["controls"] = 8  # type: ignore[index]
            mutations.append(("rep_ctrls", b_rep_ctrls))

            # Malformed pathways (empty, duplicate pathway_id, blank name).
            b_empty_pw = copy.deepcopy(base)
            b_empty_pw["pathways"] = []
            mutations.append(("empty_pw", b_empty_pw))

            b_dup_pw = copy.deepcopy(base)
            b_dup_pw["pathways"] = [
                {"pathway_id": "P1", "pathway_name": "A", "gene_ids": ["G1"]},
                {"pathway_id": "P1", "pathway_name": "B", "gene_ids": ["G2"]},
            ]
            mutations.append(("dup_pw", b_dup_pw))

            b_blank_pw = copy.deepcopy(base)
            b_blank_pw["pathways"] = [
                {"pathway_id": "   ", "pathway_name": "A", "gene_ids": ["G1"]}
            ]
            mutations.append(("blank_pw", b_blank_pw))

            # Malformed probes (duplicate id, negative pos, bad masked, pval <= 0, pval > 1, bool effect).
            b_dup_probe = copy.deepcopy(base)
            b_dup_probe["discovery"]["probes"].append(  # type: ignore[index]
                dict(b_dup_probe["discovery"]["probes"][0])  # type: ignore[index]
            )
            mutations.append(("dup_probe", b_dup_probe))

            b_neg_pos = copy.deepcopy(base)
            b_neg_pos["discovery"]["probes"][0]["pos"] = -1  # type: ignore[index]
            mutations.append(("neg_pos", b_neg_pos))

            b_bad_masked = copy.deepcopy(base)
            b_bad_masked["discovery"]["probes"][0]["masked"] = "no"  # type: ignore[index]
            mutations.append(("bad_masked", b_bad_masked))

            b_pval_zero = copy.deepcopy(base)
            b_pval_zero["discovery"]["probes"][0]["pval"] = 0.0  # type: ignore[index]
            mutations.append(("pval_zero", b_pval_zero))

            b_pval_high = copy.deepcopy(base)
            b_pval_high["discovery"]["probes"][0]["pval"] = 1.5  # type: ignore[index]
            mutations.append(("pval_high", b_pval_high))

            b_bool_eff = copy.deepcopy(base)
            b_bool_eff["discovery"]["probes"][0]["effect"] = True  # type: ignore[index]
            mutations.append(("bool_eff", b_bool_eff))

            # Malformed genes (duplicate id, short residuals, mismatched residual length).
            b_dup_gene = copy.deepcopy(base)
            b_dup_gene["discovery"]["genes"].append(  # type: ignore[index]
                dict(b_dup_gene["discovery"]["genes"][0])  # type: ignore[index]
            )
            mutations.append(("dup_gene", b_dup_gene))

            b_short_res = copy.deepcopy(base)
            b_short_res["discovery"]["genes"][0]["residuals"] = [1.0]  # type: ignore[index]
            mutations.append(("short_res", b_short_res))

            b_mismatch_res = copy.deepcopy(base)
            b_mismatch_res["discovery"]["genes"][1]["residuals"] = [1.0, 2.0]  # type: ignore[index]
            mutations.append(("mismatch_res", b_mismatch_res))

            for label, payload in mutations:
                p, s = _write_bundle(tmp_path, payload, f"bad_{label}.json")
                out_dir = tmp_path / f"out_{label}"
                with self.subTest(case=label):
                    with self.assertRaises(ValueError):
                        runner.run_qualify_synthetic(p, s, out_dir)
                    self.assertFalse(out_dir.exists())

            # Non-finite JSON literal inside bundle rejected fail-closed.
            nan_bundle_path = tmp_path / "nan_bundle.json"
            nan_text = json.dumps(base).replace("0.0005", "NaN", 1)
            nan_bundle_path.write_text(nan_text, encoding="utf-8")
            nan_sha = hashlib.sha256(nan_bundle_path.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                runner.run_qualify_synthetic(nan_bundle_path, nan_sha, tmp_path / "out_nan")

            # Direct non-finite float rejection helper test.
            with self.assertRaises(ValueError):
                runner._require_finite_float(float("inf"), "x")  # pyright: ignore[reportPrivateUsage]

            # Invalid CLI arguments raise SystemExit(2).
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    runner.main(["unknown-subcommand"])
            self.assertEqual(ctx.exception.code, 2)

    def synthetic_results(self, bundle):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path, sha = _write_bundle(folder, bundle)
            out = folder / "out"
            runner.run_qualify_synthetic(path, sha, out)
            return tuple(
                json.loads((out / (name + ".json")).read_bytes())
                for name in (
                    "frozen-discovery-config",
                    "discovery-results",
                    "replication-results",
                    "transfer-receipt",
                )
            )

    def test_predeclared_measured_universe_excludes_replicate_only_genes_and_is_order_invariant(
        self,
    ):
        bundle = _make_valid_bundle(include_residuals=True)
        bundle["pathways"][0]["gene_ids"].append("only-in-replication")
        frozen, discovery, replication, transfer = self.synthetic_results(bundle)
        bundle["replication"]["genes"].append({"gene_id": "only-in-replication", "stat": 1e12})
        for side in ("discovery", "replication"):
            bundle[side]["genes"].reverse()
            bundle[side]["probes"].reverse()
        for item in bundle["pathways"]:
            item["gene_ids"].reverse()
        frozen2, discovery2, replication2, transfer2 = self.synthetic_results(bundle)
        self.assertEqual(frozen, frozen2)
        self.assertEqual(len(frozen["frozen_gene_ids"]), 10)
        self.assertEqual(frozen["frozen_pathways"][0]["gene_ids"], ["G1", "G2", "G3", "G4"])
        self.assertEqual(discovery, discovery2)
        self.assertEqual({**replication, "excluded_extra_gene_count": 1}, replication2)
        self.assertEqual(transfer, transfer2)
        self.assertFalse(transfer["promotes_t02_results"])

    def test_missing_measured_member_or_complement_holds_full_family(self):
        for lost in ("G1", "G10"):
            with self.subTest(lost=lost):
                bundle = _make_valid_bundle(include_residuals=True)
                genes = bundle["replication"]["genes"]
                genes[:] = [gene for gene in genes if gene["gene_id"] != lost]
                genes.append({"gene_id": "replacement", "stat": 1.2})
                _, discovery, rep, transfer = self.synthetic_results(bundle)
                self.assertEqual([lost], rep["missing_frozen_gene_ids"])
                self.assertEqual(2, discovery["pathway_bh"]["tested_count"])
                self.assertEqual(3, rep["pathway_bh"]["family_size"])
                self.assertEqual(3, rep["pathway_bh"]["missing_count"])
                for i, row in enumerate(rep["pathways"]):
                    self.assertEqual(
                        "held_missing_frozen_genes" if i < 2 else "held_insufficient_genes",
                        row["disposition"],
                    )
                    self.assertEqual(10, row["gene_count"])
                    self.assertEqual(int(lost == "G1" and i == 0), row["missing_set_size"])
                    self.assertEqual(1, row["missing_set_size"] + row["missing_complement_size"])
                    for key in ("t_camera", "p_camera", "p_naive", "q_bh"):
                        self.assertIsNone(row[key])
                self.assertEqual(0, transfer["summary"]["matched_tested_pathways"])
                self.assertIsNone(transfer["summary"]["pathway_direction_concordance"])

    def test_changed_locus_and_duplicate_markers_cannot_run(self):
        for field, value in (("chrom", "chr9"), ("pos", 1234)):
            with self.subTest(field=field):
                bundle = _make_valid_bundle(include_residuals=True)
                bundle["replication"]["probes"][1][field] = value
                with self.assertRaisesRegex(ValueError, "coordinate"):
                    self.synthetic_results(bundle)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            runner.loads_strict_json(
                '{"x":{"synthetic_roundtrip_fixture":false,"synthetic_roundtrip_fixture":true}}'
            )

    def test_zero_direction_does_not_remove_a_test_or_enter_the_direction_denominator(self):
        _, disc, rep, initial = self.synthetic_results(_make_valid_bundle(include_residuals=True))
        self.assertEqual(2, initial["summary"]["pathway_direction_denominator"])
        for d, r in ((0.0, -2.0), (-2.0, -0.0), (0.0, 0.0)):
            for cohort, t in ((disc, d), (rep, r)):
                cohort["pathways"][0].update(t_camera=t, p_camera=0.001, q_bh=0.002)
            transfer = runner.build_transfer_receipt(disc, rep, bh_alpha=0.05)
            self.assertEqual(2, transfer["summary"]["matched_tested_pathways"])
            self.assertEqual(1, transfer["summary"]["pathway_direction_denominator"])
            entry = transfer["pathway_transfer"][0]
            self.assertIsNone(entry["same_direction"])
            self.assertFalse(entry["replicated_bh"])
            self.assertFalse(entry["replicated_nominal"])
        for key in ("regions", "pathways"):
            reordered = copy.deepcopy(rep)
            reordered[key].reverse()
            with self.assertRaisesRegex(ValueError, "family mismatch"):
                runner.build_transfer_receipt(disc, reordered, bh_alpha=0.05)

    def test_p1_frozen_discovery_regions_preserved_under_replication_probe_loss(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bundle = _make_valid_bundle(include_residuals=True)
            rep = bundle["replication"]
            assert isinstance(rep, dict)
            rep_probes = rep["probes"]
            assert isinstance(rep_probes, list)
            # Drop endpoint probe cg000004 from chr1:1000-1900 (leaving 3 of 4 probes) and drop
            # cg000006/cg000007 from chr2:5000-5800 (leaving 1 of 3 probes -> held_missing_probes).
            rep["probes"] = [
                p for p in rep_probes if p["probe_id"] not in {"cg000004", "cg000006", "cg000007"}
            ]
            # Add extra replication-only probes on chr4 to prove replication is never re-binned.
            rep["probes"].extend(
                [
                    {
                        "probe_id": "cg999901",
                        "chrom": "chr4",
                        "pos": 1000,
                        "pval": 1e-5,
                        "effect": 0.9,
                    },
                    {
                        "probe_id": "cg999902",
                        "chrom": "chr4",
                        "pos": 1200,
                        "pval": 1e-5,
                        "effect": 0.9,
                    },
                    {
                        "probe_id": "cg999903",
                        "chrom": "chr4",
                        "pos": 1400,
                        "pval": 1e-5,
                        "effect": 0.9,
                    },
                ]
            )

            bundle_path, sha = _write_bundle(tmp_path, bundle, "p1_probe_loss.json")
            out_dir = tmp_path / "p1_out"
            runner.run_qualify_synthetic(bundle_path, sha, out_dir)

            frozen = json.loads(
                (out_dir / "frozen-discovery-config.json").read_text(encoding="utf-8")
            )
            frozen_ids = [r["region_id"] for r in frozen["frozen_regions"]]
            self.assertEqual(frozen_ids, ["chr1:1000-1900", "chr2:5000-5800", "chr3:9000-9200"])
            self.assertEqual(
                frozen["frozen_regions"][0]["probe_ids"],
                ["cg000001", "cg000002", "cg000003", "cg000004"],
            )

            rep_out = json.loads((out_dir / "replication-results.json").read_text(encoding="utf-8"))
            self.assertEqual(rep_out["total_regions"], 3)
            self.assertEqual(rep_out["tested_regions"], 1)
            self.assertEqual(rep_out["held_regions"], 2)
            self.assertEqual(rep_out["regional_bh"]["family_size"], 3)
            self.assertEqual(rep_out["regional_bh"]["tested_count"], 1)
            self.assertEqual(rep_out["regional_bh"]["missing_count"], 2)
            rep_by_id = {row["region_id"]: row for row in rep_out["regions"]}
            self.assertEqual(list(rep_by_id.keys()), frozen_ids)

            chr1_rep = rep_by_id["chr1:1000-1900"]
            self.assertEqual(chr1_rep["status"], "tested")
            self.assertEqual(chr1_rep["discovery_probe_count"], 4)
            self.assertEqual(chr1_rep["replication_probe_count"], 3)
            self.assertEqual(chr1_rep["missing_probe_ids"], ["cg000004"])
            self.assertIsNotNone(chr1_rep["p_value"])
            self.assertIsNotNone(chr1_rep["bh_q_value"])

            chr2_rep = rep_by_id["chr2:5000-5800"]
            self.assertEqual(chr2_rep["status"], "held_missing_probes")
            self.assertIsNone(chr2_rep["p_value"])
            self.assertIsNone(chr2_rep["bh_q_value"])
            self.assertEqual(chr2_rep["discovery_probe_count"], 3)
            self.assertEqual(chr2_rep["replication_probe_count"], 1)
            self.assertEqual(chr2_rep["missing_probe_ids"], ["cg000006", "cg000007"])

            transfer = json.loads((out_dir / "transfer-receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(transfer["summary"]["total_regions"], 3)
            self.assertEqual(transfer["summary"]["tested_regions"], 1)
            self.assertEqual(transfer["summary"]["held_regions"], 2)
            self.assertEqual(transfer["summary"]["matched_tested_regions"], 1)
            tr_by_id = {row["region_id"]: row for row in transfer["regional_transfer"]}
            self.assertEqual(tr_by_id["chr1:1000-1900"]["status"], "tested")
            self.assertEqual(tr_by_id["chr1:1000-1900"]["discovery_probe_count"], 4)
            self.assertEqual(tr_by_id["chr1:1000-1900"]["replication_probe_count"], 3)
            self.assertEqual(tr_by_id["chr1:1000-1900"]["missing_probe_ids"], ["cg000004"])
            self.assertTrue(tr_by_id["chr1:1000-1900"]["replicated_nominal"])
            self.assertTrue(tr_by_id["chr1:1000-1900"]["replicated_bh"])

            self.assertEqual(tr_by_id["chr2:5000-5800"]["status"], "held_missing_probes")
            self.assertIsNone(tr_by_id["chr2:5000-5800"]["p_value"])
            self.assertIsNone(tr_by_id["chr2:5000-5800"]["bh_q_value"])
            self.assertEqual(tr_by_id["chr2:5000-5800"]["discovery_probe_count"], 3)
            self.assertEqual(tr_by_id["chr2:5000-5800"]["replication_probe_count"], 1)
            self.assertFalse(tr_by_id["chr2:5000-5800"]["replicated_nominal"])
            self.assertFalse(tr_by_id["chr2:5000-5800"]["replicated_bh"])

            # Case B: discovery-held region (masked probe -> 2 of 3 observed) tested in replication.
            bundle_disc_held = _make_valid_bundle(include_residuals=True)
            disc_dh = bundle_disc_held["discovery"]
            rep_dh = bundle_disc_held["replication"]
            assert isinstance(disc_dh, dict) and isinstance(rep_dh, dict)
            disc_dh["probes"].append(
                {
                    "probe_id": "cg000010",
                    "chrom": "chr3",
                    "pos": 9400,
                    "pval": 0.2,
                    "effect": 0.1,
                    "masked": False,
                }
            )
            rep_dh["probes"].extend(
                [
                    {
                        "probe_id": "cg000008",
                        "chrom": "chr3",
                        "pos": 9000,
                        "pval": 1e-5,
                        "effect": 0.6,
                    },
                    {
                        "probe_id": "cg000009",
                        "chrom": "chr3",
                        "pos": 9200,
                        "pval": 1e-5,
                        "effect": 0.6,
                    },
                    {
                        "probe_id": "cg000010",
                        "chrom": "chr3",
                        "pos": 9400,
                        "pval": 1e-5,
                        "effect": 0.6,
                    },
                ]
            )
            p_dh, s_dh = _write_bundle(tmp_path, bundle_disc_held, "p1_disc_held.json")
            out_dh = tmp_path / "p1_dh_out"
            runner.run_qualify_synthetic(p_dh, s_dh, out_dh)
            tr_dh = json.loads((out_dh / "transfer-receipt.json").read_text(encoding="utf-8"))
            chr3_tr = {r["region_id"]: r for r in tr_dh["regional_transfer"]}["chr3:9000-9400"]
            self.assertEqual(chr3_tr["status"], "held_discovery_insufficient_probes")
            self.assertFalse(chr3_tr["replicated_nominal"])
            self.assertFalse(chr3_tr["replicated_bh"])

    def test_p2_background_only_missing_residuals_preserve_residual_camera_corr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bundle = _make_valid_bundle(include_residuals=True)
            disc = bundle["discovery"]
            assert isinstance(disc, dict)
            # Remove residuals ONLY from background-only gene G10.
            for gene in disc["genes"]:
                if gene["gene_id"] == "G10":
                    del gene["residuals"]

            path_bg, sha_bg = _write_bundle(tmp_path, bundle, "p2_bg_missing.json")
            out_bg = tmp_path / "p2_bg_out"
            runner.run_qualify_synthetic(path_bg, sha_bg, out_bg)
            frozen_bg = json.loads(
                (out_bg / "frozen-discovery-config.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                frozen_bg["inter_gene_corr_estimation_method"],
                "discovery_pathway_residual_pairwise_pearson",
            )
            self.assertAlmostEqual(frozen_bg["pathway"]["mean_inter_gene_corr"], 0.99, places=6)

            # Removing residuals on an eligible pathway member (G1) falls back to statistic ICC.
            bundle_member_missing = copy.deepcopy(bundle)
            disc_mm = bundle_member_missing["discovery"]
            assert isinstance(disc_mm, dict)
            for gene in disc_mm["genes"]:
                if gene["gene_id"] == "G1":
                    del gene["residuals"]
            path_mm, sha_mm = _write_bundle(tmp_path, bundle_member_missing, "p2_mm_missing.json")
            out_mm = tmp_path / "p2_mm_out"
            runner.run_qualify_synthetic(path_mm, sha_mm, out_mm)
            frozen_mm = json.loads(
                (out_mm / "frozen-discovery-config.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                frozen_mm["inter_gene_corr_estimation_method"],
                "discovery_pathway_stat_icc",
            )

    def test_p3_replication_requires_discovery_support_and_pathway_direction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bundle = _make_valid_bundle(include_residuals=True)
            disc = bundle["discovery"]
            rep = bundle["replication"]
            pathways = bundle["pathways"]
            assert isinstance(disc, dict) and isinstance(rep, dict) and isinstance(pathways, list)

            # Make chr1:1000-1900 NON-significant in discovery but strongly significant in replication.
            for probe in disc["probes"]:
                if probe["chrom"] == "chr1":
                    probe["pval"] = 0.70
                elif probe["chrom"] == "chr2":
                    probe["pval"] = 1e-5
            for probe in rep["probes"]:
                if probe["chrom"] in {"chr1", "chr2"}:
                    probe["pval"] = 1e-5

            # Build low-correlation residual vectors (orthogonal/uncorrelated -> mean corr = 0.0)
            # so CAMERA has strong statistical power on tested pathways.
            orth_res = [
                [1.0, -1.0, 0.0, 0.0, 0.0, 0.0],
                [0.0, 0.0, 1.0, -1.0, 0.0, 0.0],
                [0.0, 0.0, 0.0, 0.0, 1.0, -1.0],
                [1.0, 1.0, -1.0, -1.0, 0.0, 0.0],
            ]
            # Pathway 1 (G1..G4): discovery non-significant, replication strongly negative.
            # Pathway 2 (G5..G7): discovery strongly negative, replication strongly positive (opposite!).
            # Pathway 4 (G11..G13): discovery strongly positive, replication strongly positive (true rep!).
            # Background genes (G8..G10, G14..G35): near-zero stats in both cohorts.
            bg_disc = [
                {"gene_id": f"G{idx}", "stat": 0.1 if idx % 2 == 0 else -0.1}
                for idx in range(14, 36)
            ]
            bg_rep = [
                {"gene_id": f"G{idx}", "stat": 0.1 if idx % 2 == 0 else -0.1}
                for idx in range(14, 36)
            ]
            disc_genes = [
                {"gene_id": "G1", "stat": 0.1, "residuals": orth_res[0]},
                {"gene_id": "G2", "stat": -0.1, "residuals": orth_res[1]},
                {"gene_id": "G3", "stat": 0.05, "residuals": orth_res[2]},
                {"gene_id": "G4", "stat": -0.05, "residuals": orth_res[3]},
                {"gene_id": "G5", "stat": -12.0, "residuals": orth_res[0]},
                {"gene_id": "G6", "stat": -12.2, "residuals": orth_res[1]},
                {"gene_id": "G7", "stat": -11.8, "residuals": orth_res[2]},
                {"gene_id": "G8", "stat": 0.1, "residuals": orth_res[0]},
                {"gene_id": "G9", "stat": -0.1, "residuals": orth_res[1]},
                {"gene_id": "G10", "stat": 0.0},
                {"gene_id": "G11", "stat": 12.0, "residuals": orth_res[0]},
                {"gene_id": "G12", "stat": 12.2, "residuals": orth_res[1]},
                {"gene_id": "G13", "stat": 11.8, "residuals": orth_res[2]},
                *bg_disc,
            ]
            rep_genes = [
                {"gene_id": "G1", "stat": -12.5},
                {"gene_id": "G2", "stat": -12.7},
                {"gene_id": "G3", "stat": -12.3},
                {"gene_id": "G4", "stat": -12.6},
                {"gene_id": "G5", "stat": 12.0},
                {"gene_id": "G6", "stat": 12.1},
                {"gene_id": "G7", "stat": 11.9},
                {"gene_id": "G8", "stat": 0.1},
                {"gene_id": "G9", "stat": -0.1},
                {"gene_id": "G10", "stat": 0.0},
                {"gene_id": "G11", "stat": 12.1},
                {"gene_id": "G12", "stat": 12.3},
                {"gene_id": "G13", "stat": 11.9},
                *bg_rep,
            ]
            disc["genes"] = disc_genes
            rep["genes"] = rep_genes
            pathways.append(
                {
                    "pathway_id": "R-HSA-000004",
                    "pathway_name": "True Replicated Pathway",
                    "gene_ids": ["G11", "G12", "G13"],
                }
            )

            path_p3, sha_p3 = _write_bundle(tmp_path, bundle, "p3_support.json")
            out_p3 = tmp_path / "p3_out"
            runner.run_qualify_synthetic(path_p3, sha_p3, out_p3)
            transfer = json.loads((out_p3 / "transfer-receipt.json").read_text(encoding="utf-8"))

            reg_by_id = {r["region_id"]: r for r in transfer["regional_transfer"]}
            # chr1: replication-only significant -> NOT replicated!
            self.assertGreaterEqual(reg_by_id["chr1:1000-1900"]["discovery_p_brown"], 0.05)
            self.assertLess(reg_by_id["chr1:1000-1900"]["replication_p_brown"], 0.05)
            self.assertFalse(reg_by_id["chr1:1000-1900"]["replicated_nominal"])
            self.assertFalse(reg_by_id["chr1:1000-1900"]["replicated_bh"])
            # chr2: discovery + replication significant -> replicated!
            self.assertTrue(reg_by_id["chr2:5000-5800"]["replicated_nominal"])
            self.assertTrue(reg_by_id["chr2:5000-5800"]["replicated_bh"])

            pw_by_id = {p["pathway_id"]: p for p in transfer["pathway_transfer"]}
            # R-HSA-000001: replication-only significant -> NOT replicated!
            pw1 = pw_by_id["R-HSA-000001"]
            self.assertGreaterEqual(pw1["discovery_p_camera"], 0.05)
            self.assertLess(pw1["replication_p_camera"], 0.05)
            self.assertFalse(pw1["replicated_nominal"])
            self.assertFalse(pw1["replicated_bh"])
            # R-HSA-000002: discovery + replication significant but opposite direction -> NOT replicated!
            pw2 = pw_by_id["R-HSA-000002"]
            self.assertLess(pw2["discovery_p_camera"], 0.05)
            self.assertLess(pw2["replication_p_camera"], 0.05)
            self.assertFalse(pw2["same_direction"])
            self.assertFalse(pw2["replicated_nominal"])
            self.assertFalse(pw2["replicated_bh"])
            # R-HSA-000004: discovery + replication BH-significant and same direction -> replicated!
            pw4 = pw_by_id["R-HSA-000004"]
            self.assertLess(pw4["discovery_q_bh"], 0.05)
            self.assertLess(pw4["replication_q_bh"], 0.05)
            self.assertTrue(pw4["same_direction"])
            self.assertTrue(pw4["replicated_nominal"])
            self.assertTrue(pw4["replicated_bh"])

            self.assertEqual(transfer["summary"]["nominal_replicated_regions"], 1)
            self.assertEqual(transfer["summary"]["bh_replicated_regions"], 1)
            self.assertEqual(transfer["summary"]["nominal_replicated_pathways"], 1)
            self.assertEqual(transfer["summary"]["bh_replicated_pathways"], 1)


if __name__ == "__main__":
    unittest.main()
