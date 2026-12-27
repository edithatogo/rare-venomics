# SPDX-License-Identifier: Apache-2.0
"""Offline unit tests for T02 selected40 bundle builder and round-trip qualifier."""

from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t02_selected40_bundle_builder as builder

REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_sample_rows(
    *,
    disc_cases: int = 11,
    disc_controls: int = 11,
    rep_cases: int = 9,
    rep_controls: int = 9,
    access_class: str = "public_geo",
    license_or_admission: str = "geo_reviewed_public_admission",
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for idx in range(1, disc_cases + 1):
        rows.append(
            {
                "sample_id": f"GSM_D_CASE_{idx:02d}",
                "cohort_id": "GSE97362",
                "group": "case",
                "access_class": access_class,
                "license_or_admission": license_or_admission,
            }
        )
    for idx in range(1, disc_controls + 1):
        rows.append(
            {
                "sample_id": f"GSM_D_CTRL_{idx:02d}",
                "cohort_id": "GSE97362",
                "group": "control",
                "access_class": access_class,
                "license_or_admission": license_or_admission,
            }
        )
    for idx in range(1, rep_cases + 1):
        rows.append(
            {
                "sample_id": f"GSM_R_CASE_{idx:02d}",
                "cohort_id": "GSE116300",
                "group": "case",
                "access_class": access_class,
                "license_or_admission": license_or_admission,
            }
        )
    for idx in range(1, rep_controls + 1):
        rows.append(
            {
                "sample_id": f"GSM_R_CTRL_{idx:02d}",
                "cohort_id": "GSE116300",
                "group": "native_control",
                "access_class": access_class,
                "license_or_admission": license_or_admission,
            }
        )
    return rows


DISC_CASE_IDS: list[str] = [f"GSM_D_CASE_{idx:02d}" for idx in range(1, 12)]
DISC_CTRL_IDS: list[str] = [f"GSM_D_CTRL_{idx:02d}" for idx in range(1, 12)]
REP_CASE_IDS: list[str] = [f"GSM_R_CASE_{idx:02d}" for idx in range(1, 10)]
REP_CTRL_IDS: list[str] = [f"GSM_R_CTRL_{idx:02d}" for idx in range(1, 10)]


def _make_provenance_meta(
    *,
    cohort_id: str = "GSE97362",
    synthetic: bool = False,
) -> dict[str, object]:
    if cohort_id == "GSE97362":
        cases, ctrls = DISC_CASE_IDS, DISC_CTRL_IDS
    else:
        cases, ctrls = REP_CASE_IDS, REP_CTRL_IDS
    return {
        "cohort_id": cohort_id,
        "protocol_sha256": builder.EXPECTED_PROTOCOL_SHA256,
        "cases": len(cases),
        "controls": len(ctrls),
        "cohort_admission_approved": True,
        "synthetic_roundtrip_fixture": synthetic,
        "access_class": "public_geo",
        "license_or_admission": "geo_reviewed_public_admission",
        "case_sample_ids": list(cases),
        "control_sample_ids": list(ctrls),
    }


def _write_csv(
    path: Path, fieldnames: list[str], rows: list[dict[str, object]], delimiter: str = ","
) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter=delimiter)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: "" if row.get(k) is None else str(row[k]) for k in fieldnames})


def _make_standard_csv_inputs(root: Path, *, synthetic: bool = False) -> dict[str, Path]:
    disc_path = root / "disc.csv"
    rep_path = root / "rep.tsv"
    reg_path = root / "regions.csv"
    pw_path = root / "pathways.tsv"
    sheet_path = root / "samples.csv"

    disc_rows: list[dict[str, object]] = [
        {
            "probe_id": "cg01",
            "chrom": "1",
            "pos": 1000,
            "pval": 0.001,
            "effect": 0.6,
            "t_stat": 3.1,
            "masked": "false",
            "gene_id": "G1",
        },
        {
            "probe_id": "cg02",
            "chrom": "chr1",
            "pos": 1200,
            "pval": 0.002,
            "effect": 0.5,
            "t_stat": 2.9,
            "masked": "0",
            "gene_id": "G2",
        },
        {
            "probe_id": "cg03",
            "chrom": "chr1",
            "pos": 1500,
            "pval": 0.003,
            "effect": 0.4,
            "t_stat": 2.6,
            "masked": "no",
            "gene_id": "G3",
        },
        {
            "probe_id": "cg04",
            "chrom": "chr2",
            "pos": 5000,
            "pval": 0.04,
            "effect": -0.3,
            "t_stat": -1.8,
            "masked": "",
            "gene_id": "G4",
        },
        {
            "probe_id": "cg05",
            "chrom": "chr2",
            "pos": 5200,
            "pval": 0.05,
            "effect": -0.2,
            "t_stat": -1.5,
            "masked": "false",
            "gene_id": "G5",
        },
        {
            "probe_id": "cg06",
            "chrom": "chr2",
            "pos": 5400,
            "pval": 0.5,
            "effect": 0.05,
            "t_stat": 0.2,
            "masked": "true",
            "gene_id": "G6",
        },
    ]
    _write_csv(
        disc_path,
        ["probe_id", "chrom", "pos", "pval", "effect", "t_stat", "masked", "gene_id"],
        disc_rows,
        ",",
    )
    disc_sidecar = _make_provenance_meta(cohort_id="GSE97362", synthetic=synthetic)
    disc_sidecar["export_sha256"] = hashlib.sha256(disc_path.read_bytes()).hexdigest()
    disc_path.with_name(disc_path.name + builder.PROVENANCE_SIDECAR_SUFFIX).write_text(
        json.dumps(disc_sidecar) + "\n", encoding="utf-8"
    )

    rep_all_ids = ";".join(REP_CASE_IDS + REP_CTRL_IDS)
    rep_rows: list[dict[str, object]] = [
        {
            "probe_id": "cg01",
            "chrom": "chr1",
            "pos": 1000,
            "pval": 0.002,
            "effect": 0.55,
            "masked": "false",
            "gene_id": "G1",
        },
        {
            "probe_id": "cg02",
            "chrom": "chr1",
            "pos": 1200,
            "pval": 0.004,
            "effect": 0.45,
            "masked": "false",
            "gene_id": "G2",
        },
        {
            "probe_id": "cg03",
            "chrom": "chr1",
            "pos": 1500,
            "pval": 0.006,
            "effect": 0.35,
            "masked": "false",
            "gene_id": "G3",
        },
        {
            "probe_id": "cg04",
            "chrom": "chr2",
            "pos": 5000,
            "pval": 0.08,
            "effect": -0.25,
            "masked": "false",
            "gene_id": "G4",
        },
        {
            "probe_id": "cg05",
            "chrom": "chr2",
            "pos": 5200,
            "pval": "",
            "effect": -0.1,
            "masked": "yes",
            "gene_id": "G5",
        },
    ]
    for row in rep_rows:
        row["geo_accession"] = "GSE116300"
        row["protocol_sha256"] = builder.EXPECTED_PROTOCOL_SHA256
        row["cases"] = 9
        row["controls"] = 9
        row["cohort_admission_approved"] = "true"
        row["synthetic_roundtrip_fixture"] = "true" if synthetic else "false"
        row["sample_ids"] = rep_all_ids
    _write_csv(
        rep_path,
        [
            "probe_id",
            "chrom",
            "pos",
            "pval",
            "effect",
            "masked",
            "gene_id",
            "geo_accession",
            "protocol_sha256",
            "cases",
            "controls",
            "cohort_admission_approved",
            "synthetic_roundtrip_fixture",
            "sample_ids",
        ],
        rep_rows,
        "\t",
    )

    _write_csv(
        reg_path,
        ["region_id", "chrom", "start_bp", "end_bp", "probe_ids"],
        [
            {
                "region_id": "r1",
                "chrom": "chr1",
                "start_bp": 1000,
                "end_bp": 1500,
                "probe_ids": "cg01;cg02;cg03",
            },
            {
                "region_id": "r2",
                "chrom": "2",
                "start_bp": 5000,
                "end_bp": 5400,
                "probe_ids": "cg04|cg05|cg06",
            },
        ],
        ",",
    )
    _write_csv(
        pw_path,
        ["pathway_id", "pathway_name", "gene_ids", "probe_ids"],
        [
            {
                "pathway_id": "P1",
                "pathway_name": "Pathway One",
                "gene_ids": "G1;G2;G3;G1",
                "probe_ids": "cg01;cg02;cg03",
            },
            {
                "pathway_id": "P2",
                "pathway_name": "Pathway Two",
                "gene_ids": "G4|G5",
                "probe_ids": "",
            },
        ],
        "\t",
    )

    sample_rows = _make_sample_rows()
    for row in sample_rows:
        row["protocol_sha256"] = builder.EXPECTED_PROTOCOL_SHA256
        row["cohort_admission_approved"] = "true"
        row["synthetic_roundtrip_fixture"] = "true" if synthetic else "false"
    _write_csv(
        sheet_path,
        [
            "sample_id",
            "cohort_id",
            "group",
            "access_class",
            "license_or_admission",
            "protocol_sha256",
            "cohort_admission_approved",
            "synthetic_roundtrip_fixture",
        ],
        sample_rows,
        ",",
    )
    return {
        "discovery_export": disc_path,
        "replication_export": rep_path,
        "regions": reg_path,
        "pathways": pw_path,
        "sample_sheet": sheet_path,
    }


def _make_json_inputs(root: Path, *, synthetic: bool = False) -> dict[str, Path]:
    disc_path = root / "disc.json"
    rep_path = root / "rep.json"
    reg_path = root / "regions.json"
    pw_path = root / "pathways.json"
    sheet_path = root / "samples.json"

    disc_payload: dict[str, object] = {
        **_make_provenance_meta(cohort_id="GSE97362", synthetic=synthetic),
        "probes": [
            {
                "probe_id": "cg01",
                "chrom": "chr1",
                "pos": 1000,
                "pval": 0.001,
                "effect": 0.6,
                "masked": False,
            },
            {
                "probe_id": "cg02",
                "chrom": "chr1",
                "pos": 1200,
                "pval": 0.002,
                "effect": 0.5,
                "masked": False,
            },
            {
                "probe_id": "cg03",
                "chrom": "chr1",
                "pos": 1500,
                "pval": 0.003,
                "effect": 0.4,
                "masked": False,
            },
            {
                "probe_id": "cg04",
                "chrom": "chr2",
                "pos": 5000,
                "pval": 0.04,
                "effect": -0.3,
                "masked": False,
            },
        ],
        "genes": [
            {"gene_id": "G1", "stat": 3.1, "residuals": [1.0, 2.0, 3.0]},
            {"gene_id": "G2", "stat": 2.9, "residuals": [1.1, 2.1, 2.9]},
            {"gene_id": "G3", "stat": 2.6, "residuals": [0.9, 1.9, 3.1]},
            {"gene_id": "G4", "stat": -1.8, "residuals": None},
        ],
    }
    rep_payload: dict[str, object] = {
        "geo_accession": "GSE116300",
        "protocol_sha256": builder.EXPECTED_PROTOCOL_SHA256,
        "cases": 9,
        "controls": 9,
        "cohort_admission_approved": True,
        "synthetic_roundtrip_fixture": synthetic,
        "sample_ids": REP_CASE_IDS + REP_CTRL_IDS,
        "probes": [
            {
                "probe_id": "cg01",
                "chrom": "chr1",
                "pos": 1000,
                "pval": 0.002,
                "effect": 0.55,
                "se": 0.2,
                "gene_id": "G1",
            },
            {
                "probe_id": "cg02",
                "chrom": "chr1",
                "pos": 1200,
                "pval": 0.004,
                "effect": 0.45,
                "se": 0.2,
                "gene_id": "G2",
            },
            {
                "probe_id": "cg03",
                "chrom": "chr1",
                "pos": 1500,
                "pval": 0.006,
                "effect": 0.35,
                "se": 0.2,
                "gene_id": "G3",
            },
            {
                "probe_id": "cg04",
                "chrom": "chr2",
                "pos": 5000,
                "pval": 0.08,
                "effect": -0.25,
                "se": 0.2,
                "gene_id": "G4",
            },
        ],
    }
    reg_payload = [
        {
            "region_id": "r1",
            "chrom": "chr1",
            "start": 1000,
            "end": 1500,
            "probe_ids": ["cg01", "cg02", "cg03"],
        },
    ]
    pw_payload = [
        {"pathway_id": "P1", "pathway_name": "Pathway One", "gene_ids": ["G1", "G2", "G3"]},
    ]
    sheet_samples = _make_sample_rows()
    for row in sheet_samples:
        del row["access_class"]
        del row["license_or_admission"]
    sheet_payload = {
        "protocol_sha256": builder.EXPECTED_PROTOCOL_SHA256,
        "cohort_admission_approved": True,
        "access_class": "public",
        "license_or_admission": "CC-BY-4.0",
        "synthetic_roundtrip_fixture": synthetic,
        "samples": sheet_samples,
    }

    disc_path.write_text(json.dumps(disc_payload) + "\n", encoding="utf-8")
    rep_path.write_text(json.dumps(rep_payload) + "\n", encoding="utf-8")
    reg_path.write_text(json.dumps(reg_payload) + "\n", encoding="utf-8")
    pw_path.write_text(json.dumps(pw_payload) + "\n", encoding="utf-8")
    sheet_path.write_text(json.dumps(sheet_payload) + "\n", encoding="utf-8")

    return {
        "discovery_export": disc_path,
        "replication_export": rep_path,
        "regions": reg_path,
        "pathways": pw_path,
        "sample_sheet": sheet_path,
    }


class T02Selected40BundleBuilderTests(unittest.TestCase):
    def test_verify_roundtrip_end_to_end_real_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "roundtrip-out"
            stdout_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf):
                rc = builder.main(["verify-roundtrip", "--output-dir", str(out_dir)])
            self.assertEqual(rc, 0)

            summary = json.loads(stdout_buf.getvalue())
            self.assertEqual(summary["mode"], "verify-roundtrip")
            self.assertTrue(summary["all_checks_passed"])
            self.assertEqual(summary["runner_exit_code"], 0)
            self.assertTrue(summary["synthetic_roundtrip_fixture"])
            self.assertFalse(summary["promotes_t02_results"])
            self.assertFalse(summary["promotes_scientific_milestone"])

            receipt_path = out_dir / builder.ROUNDTRIP_RECEIPT_FILENAME
            self.assertTrue(receipt_path.is_file())
            receipt = builder.verify_strict_json_file(receipt_path)
            assert isinstance(receipt, dict)
            self.assertTrue(receipt["all_checks_passed"])
            self.assertTrue(receipt["synthetic_roundtrip_fixture"])
            self.assertFalse(receipt["promotes_t02_results"])
            self.assertFalse(receipt["promotes_scientific_milestone"])
            self.assertEqual(receipt["protocol_sha256"], builder.EXPECTED_PROTOCOL_SHA256)
            self.assertGreaterEqual(receipt["frozen_region_count"], 3)
            self.assertGreaterEqual(receipt["held_missing_probes_region_count"], 1)
            self.assertGreaterEqual(receipt["json_files_verified"], 5)

            sealed_bundle = builder.verify_strict_json_file(
                out_dir / "bundle" / builder.BUNDLE_FILENAME
            )
            assert isinstance(sealed_bundle, dict)
            self.assertTrue(sealed_bundle["synthetic_roundtrip_fixture"])
            runner_manifest = json.loads(
                (out_dir / "qualify-synthetic" / "execution-manifest.json").read_text()
            )
            self.assertEqual(runner_manifest["mode"], "qualify-synthetic")
            self.assertEqual(runner_manifest["result_scope"], "synthetic_qualification_only")
            self.assertTrue(runner_manifest["synthetic_roundtrip_fixture"])
            self.assertFalse(runner_manifest["scientific_admission"])
            sealed_receipt = builder.verify_strict_json_file(
                out_dir / "bundle" / builder.BUNDLE_RECEIPT_FILENAME
            )
            assert isinstance(sealed_receipt, dict)
            self.assertTrue(sealed_receipt["synthetic_roundtrip_fixture"])
            self.assertIn("discovery_export_provenance", sealed_receipt["input_digests"])
            self.assertIn("replication_export_provenance", sealed_receipt["input_digests"])

            # Verify repo_root explicit path + runner_environment with pre-existing PYTHONPATH
            out_dir_2 = Path(tmp) / "roundtrip-out-2"
            old_pp = os.environ.get("PYTHONPATH")
            os.environ["PYTHONPATH"] = "/tmp/custom_extra"
            try:
                rc2, rt2 = builder.run_verify_roundtrip(out_dir_2, repo_root=REPO_ROOT)
            finally:
                if old_pp is None:
                    os.environ.pop("PYTHONPATH", None)
                else:
                    os.environ["PYTHONPATH"] = old_pp
            self.assertEqual(rc2, 0)
            self.assertTrue(rt2["all_checks_passed"])

    def test_sealed_replay_rejects_changed_statistics_with_rebuilt_evidence(self):
        original = builder.subprocess.run

        def altered(cmd, **kwargs):
            result = original(cmd, **kwargs)
            self.assertEqual(result.returncode, 0)
            folder = Path(cmd[cmd.index("--out-dir") + 1])
            reports = {
                name: json.loads((folder / name).read_bytes())
                for name in builder.REQUIRED_RUNNER_FILES
            }
            discovery = reports["discovery-results.json"]
            regions = discovery["regions"]
            regions[0]["p_brown"] = regions[0]["p_value"] = 0.47
            adjusted = builder.benjamini_hochberg([r["p_brown"] for r in regions])
            for row, bh in zip(regions, adjusted["results"], strict=True):
                row["q_bh"] = row["bh_q_value"] = bh["q_bh"]
            discovery["regional_bh"] = adjusted
            reports["transfer-receipt.json"] = builder.build_transfer_receipt(
                discovery, reports["replication-results.json"], bh_alpha=0.05
            )
            self.assertTrue(builder._competitive_family_matches(reports))
            manifest = reports["execution-manifest.json"]
            for info in manifest["files"]:
                path = folder / info["path"]
                if path.name in {"discovery-results.json", "transfer-receipt.json"}:
                    raw = (json.dumps(reports[path.name], indent=2) + "\n").encode()
                    path.write_bytes(raw)
                    info.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            (folder / "execution-manifest.json").write_text(json.dumps(manifest))
            return result

        with tempfile.TemporaryDirectory() as tmp, patch.object(builder.subprocess, "run", altered):
            rc, receipt = builder.run_verify_roundtrip(Path(tmp) / "verify", repo_root=REPO_ROOT)
            self.assertNotEqual(0, rc)
            self.assertEqual(
                ["sealed_fixture_replay"],
                [c["check"] for c in receipt["checks"] if not c["passed"]],
            )

    def test_shifted_probe_preserves_size_but_breaks_frozen_membership(self):
        original = builder.subprocess.run

        def shift(cmd, **kwargs):
            result = original(cmd, **kwargs)
            self.assertEqual(result.returncode, 0)
            path = Path(cmd[cmd.index("--out-dir") + 1]) / "frozen-discovery-config.json"
            record = json.loads(path.read_bytes())
            record["frozen_regions"][0]["probe_positions"][1] += 1
            path.write_text(json.dumps(record), encoding="utf-8")
            return result

        with tempfile.TemporaryDirectory() as tmp, patch.object(builder.subprocess, "run", shift):
            rc, receipt = builder.run_verify_roundtrip(Path(tmp) / "shifted", repo_root=REPO_ROOT)
            self.assertNotEqual(0, rc)
            self.assertIn(
                "discovery_frozen_region_membership",
                {c["check"] for c in receipt["checks"] if not c["passed"]},
            )

    def test_roundtrip_receiver_requires_every_measured_member_and_full_denominator(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "check"
            rc, receipt = builder.run_verify_roundtrip(out, repo_root=REPO_ROOT)
            self.assertEqual(0, rc)
            self.assertIn(
                "discovery_frozen_competitive_family",
                {x["check"] for x in receipt["checks"] if x["passed"]},
            )

            def outputs():
                return {
                    name: json.loads((out / "qualify-synthetic" / name).read_bytes())
                    for name in builder.REQUIRED_RUNNER_FILES
                }

            self.assertTrue(builder._competitive_family_matches(outputs()))
            observed = outputs()
            self.assertEqual(
                [r["status"] for r in observed["replication-results.json"]["regions"]],
                [
                    "tested",
                    "held_missing_probes",
                    "tested",
                    "held_insufficient_probes",
                    "held_insufficient_probes",
                ],
            )
            self.assertEqual(
                [r["status"] for r in observed["transfer-receipt.json"]["regional_transfer"]][-2:],
                ["held_discovery_insufficient_probes"] * 2,
            )
            corrupt = outputs()
            for key, value in (
                ("present_probe_ids", ["cg00000006"]),
                ("start_bp", 0),
                ("observed_count", 9),
            ):
                changed = outputs()
                changed["discovery-results.json"]["regions"][0][key] = value
                self.assertFalse(builder._competitive_family_matches(changed))
            corrupt["discovery-results.json"]["pathways"].pop()
            self.assertFalse(builder._competitive_family_matches(corrupt))
            corrupt = outputs()
            corrupt["replication-results.json"]["regions"].reverse()
            self.assertFalse(builder._competitive_family_matches(corrupt))
            corrupt = outputs()
            corrupt["replication-results.json"]["regions"][1]["missing_probe_ids"] = []
            self.assertFalse(builder._competitive_family_matches(corrupt))
            corrupt = outputs()
            corrupt["discovery-results.json"]["regional_bh"]["results"][0]["q_bh"] = 0.0
            self.assertFalse(builder._competitive_family_matches(corrupt))
            corrupt = outputs()
            corrupt["discovery-results.json"]["pathway_bh"]["results"] = []
            self.assertFalse(builder._competitive_family_matches(corrupt))
            corrupt = outputs()
            corrupt["transfer-receipt.json"]["summary"]["pathway_direction_denominator"] = 1
            self.assertFalse(builder._competitive_family_matches(corrupt))
            corrupt = outputs()
            corrupt["transfer-receipt.json"]["pathway_transfer"][0]["replication_p_camera"] = 0.02
            self.assertFalse(builder._competitive_family_matches(corrupt))
            corrupt = outputs()
            corrupt["transfer-receipt.json"]["regional_transfer"].pop()
            self.assertFalse(builder._competitive_family_matches(corrupt))
            corrupt = outputs()
            rows = corrupt["discovery-results.json"]["pathways"]
            rows[1] = rows[0]
            self.assertFalse(builder._competitive_family_matches(corrupt))
            for key, value in (
                ("frozen-discovery-config.json", "gene"),
                ("frozen-discovery-config.json", "subset"),
                ("replication-results.json", "missing"),
                ("replication-results.json", "p"),
                ("replication-results.json", "size"),
                ("discovery-results.json", "denominator"),
                ("transfer-receipt.json", "direction"),
            ):
                with self.subTest(key=key, value=value):
                    altered = outputs()
                    record = altered[key]
                    if value == "gene":
                        record["frozen_gene_ids"].remove("G6")
                    elif value == "subset":
                        record["frozen_pathways"].pop()
                    elif value == "missing":
                        record["missing_frozen_gene_ids"] = []
                    elif value == "p":
                        record["pathways"][0]["p_camera"] = 0.01
                    elif value == "size":
                        record["pathway_bh"] = None
                    elif value == "denominator":
                        record["pathway_bh"]["family_size"] = 2
                    else:
                        record["pathway_transfer"][0]["same_direction"] = True
                    self.assertFalse(builder._competitive_family_matches(altered))
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            builder.loads_strict_json('{"consent":true,"consent":false}')

    def test_build_bundle_csv_tsv_and_json_and_caller_relative_outside_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            csv_dir = tmp_path / "csv_inputs"
            csv_dir.mkdir()
            inputs = _make_standard_csv_inputs(csv_dir)

            # Invoke with caller-relative paths from a directory outside repo_root
            orig_cwd = Path.cwd()
            os.chdir(tmp_path)
            try:
                stdout_buf = io.StringIO()
                with contextlib.redirect_stdout(stdout_buf):
                    rc = builder.main(
                        [
                            "build-bundle",
                            "--discovery-export",
                            "csv_inputs/disc.csv",
                            "--replication-export",
                            "csv_inputs/rep.tsv",
                            "--regions",
                            "csv_inputs/regions.csv",
                            "--pathways",
                            "csv_inputs/pathways.tsv",
                            "--sample-sheet",
                            "csv_inputs/samples.csv",
                            "--output-dir",
                            "csv_out",
                        ]
                    )
            finally:
                os.chdir(orig_cwd)
            self.assertEqual(rc, 0)
            summary = json.loads(stdout_buf.getvalue())
            self.assertEqual(summary["mode"], "build-bundle")
            self.assertFalse(summary["synthetic_roundtrip_fixture"])
            self.assertFalse(summary["promotes_t02_results"])
            self.assertFalse(summary["promotes_scientific_milestone"])

            receipt = builder.verify_strict_json_file(
                tmp_path / "csv_out" / builder.BUNDLE_RECEIPT_FILENAME
            )
            assert isinstance(receipt, dict)
            self.assertFalse(receipt["synthetic_roundtrip_fixture"])
            self.assertEqual(receipt["counts"]["total_unique_samples"], 40)
            self.assertEqual(receipt["counts"]["discovery_cases"], 11)
            self.assertEqual(receipt["counts"]["discovery_controls"], 11)
            self.assertEqual(receipt["counts"]["replication_cases"], 9)
            self.assertEqual(receipt["counts"]["replication_controls"], 9)
            self.assertTrue(receipt["admission_checks"]["cohort_export_provenance_bound"])
            self.assertTrue(receipt["admission_checks"]["cohort_sample_ids_bound"])
            self.assertTrue(receipt["admission_checks"]["non_synthetic_policy_enforced"])
            self.assertIn("discovery_export_provenance", receipt["input_digests"])
            self.assertNotIn("replication_export_provenance", receipt["input_digests"])

            # Refusing to overwrite existing bundle file
            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                rc_dup = builder.main(
                    [
                        "build-bundle",
                        "--discovery-export",
                        str(inputs["discovery_export"]),
                        "--replication-export",
                        str(inputs["replication_export"]),
                        "--regions",
                        str(inputs["regions"]),
                        "--pathways",
                        str(inputs["pathways"]),
                        "--sample-sheet",
                        str(inputs["sample_sheet"]),
                        "--output-dir",
                        str(tmp_path / "csv_out"),
                    ]
                )
            self.assertEqual(rc_dup, 1)
            self.assertIn("Refusing to overwrite", stderr_buf.getvalue())

            # JSON input mode (including explicit genes with residuals and top-level sheet rights)
            json_dir = tmp_path / "json_inputs"
            json_dir.mkdir()
            j_inputs = _make_json_inputs(json_dir)
            j_receipt = builder.build_bundle(
                discovery_export=j_inputs["discovery_export"],
                replication_export=j_inputs["replication_export"],
                regions_path=j_inputs["regions"],
                pathways_path=j_inputs["pathways"],
                sample_sheet_path=j_inputs["sample_sheet"],
                output_dir=tmp_path / "json_out",
            )
            self.assertFalse(j_receipt["synthetic_roundtrip_fixture"])
            self.assertEqual(j_receipt["counts"]["discovery_genes"], 4)
            self.assertEqual(j_receipt["counts"]["replication_genes"], 4)

            # Synthetic opt-in via --allow-synthetic-roundtrip with wrapped regions/pathways JSON
            syn_dir = tmp_path / "syn_inputs"
            syn_dir.mkdir()
            s_inputs = _make_standard_csv_inputs(syn_dir, synthetic=True)
            (syn_dir / "regions_obj.json").write_text(
                json.dumps(
                    {
                        "protocol_sha256": builder.EXPECTED_PROTOCOL_SHA256,
                        "synthetic_roundtrip_fixture": True,
                        "regions": [
                            {
                                "region_id": "r1",
                                "chrom": "chr1",
                                "start": 1000,
                                "end": 1500,
                                "probe_ids": ["cg01", "cg02", "cg03"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            (syn_dir / "pathways_obj.json").write_text(
                json.dumps(
                    {
                        "synthetic_roundtrip_fixture": True,
                        "pathways": [
                            {
                                "pathway_id": "P1",
                                "pathway_name": "Pathway One",
                                "gene_ids": ["G1", "G2", "G3"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            stdout_syn = io.StringIO()
            with contextlib.redirect_stdout(stdout_syn):
                rc_syn = builder.main(
                    [
                        "build-bundle",
                        "--discovery-export",
                        str(s_inputs["discovery_export"]),
                        "--replication-export",
                        str(s_inputs["replication_export"]),
                        "--regions",
                        str(syn_dir / "regions_obj.json"),
                        "--pathways",
                        str(syn_dir / "pathways_obj.json"),
                        "--sample-sheet",
                        str(s_inputs["sample_sheet"]),
                        "--output-dir",
                        str(tmp_path / "syn_out"),
                        "--allow-synthetic-roundtrip",
                    ]
                )
            self.assertEqual(rc_syn, 0)
            syn_summary = json.loads(stdout_syn.getvalue())
            self.assertTrue(syn_summary["synthetic_roundtrip_fixture"])
            syn_bundle = builder.verify_strict_json_file(
                tmp_path / "syn_out" / builder.BUNDLE_FILENAME
            )
            assert isinstance(syn_bundle, dict)
            self.assertTrue(syn_bundle["synthetic_roundtrip_fixture"])

            # Wrapped regions JSON object without optional protocol_sha256 field
            reg_no_proto = json_dir / "regions_no_proto.json"
            reg_no_proto.write_text(
                json.dumps(
                    {
                        "regions": [
                            {
                                "region_id": "r1",
                                "chrom": "chr1",
                                "start": 1000,
                                "end": 1500,
                                "probe_ids": ["cg01", "cg02", "cg03"],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            j_receipt_2 = builder.build_bundle(
                discovery_export=j_inputs["discovery_export"],
                replication_export=j_inputs["replication_export"],
                regions_path=reg_no_proto,
                pathways_path=j_inputs["pathways"],
                sample_sheet_path=j_inputs["sample_sheet"],
                output_dir=tmp_path / "json_out_2",
            )
            self.assertFalse(j_receipt_2["synthetic_roundtrip_fixture"])

    def test_cohort_export_provenance_binding_and_synthetic_isolation(self) -> None:
        """Regression tests for Codex P1: reject contradictory/unbound/synthetic exports."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            def run_mutated_disc_json(
                name: str,
                mutate: dict[str, object],
                *,
                remove_keys: tuple[str, ...] = (),
                allow_synthetic: bool = False,
                synthetic_base: bool = False,
            ) -> None:
                case_dir = tmp_path / name
                case_dir.mkdir()
                inputs = _make_json_inputs(case_dir, synthetic=synthetic_base)
                disc_obj = json.loads(inputs["discovery_export"].read_text(encoding="utf-8"))
                for key in remove_keys:
                    disc_obj.pop(key, None)
                disc_obj.update(mutate)
                inputs["discovery_export"].write_text(json.dumps(disc_obj), encoding="utf-8")
                with self.assertRaises(ValueError):
                    builder.build_bundle(
                        discovery_export=inputs["discovery_export"],
                        replication_export=inputs["replication_export"],
                        regions_path=inputs["regions"],
                        pathways_path=inputs["pathways"],
                        sample_sheet_path=inputs["sample_sheet"],
                        output_dir=case_dir / "out",
                        allow_synthetic_roundtrip=allow_synthetic,
                    )

            # Exact Codex P1 attack: valid selected40 sample sheet + contradictory discovery JSON
            run_mutated_disc_json(
                "codex_p1_combined",
                {
                    "protocol_sha256": "a" * 64,
                    "cases": 1,
                    "controls": 1,
                    "cohort_admission_approved": False,
                    "synthetic_roundtrip_fixture": True,
                },
            )
            # Isolated single-field contradictions & omissions
            run_mutated_disc_json("bad_proto", {"protocol_sha256": "b" * 64})
            run_mutated_disc_json("missing_proto", {}, remove_keys=("protocol_sha256",))
            run_mutated_disc_json("bad_cohort_id", {"cohort_id": "GSE116300"})
            run_mutated_disc_json("bad_geo_accession", {"geo_accession": "GSE99999"})
            run_mutated_disc_json("missing_cohort_and_geo", {}, remove_keys=("cohort_id",))
            run_mutated_disc_json("bad_cases_1", {"cases": 1})
            run_mutated_disc_json("bad_controls_1", {"controls": 1})
            run_mutated_disc_json("missing_cases", {}, remove_keys=("cases",))
            run_mutated_disc_json("unapproved_false", {"cohort_admission_approved": False})
            run_mutated_disc_json("unapproved_str", {"cohort_admission_approved": "true"})
            run_mutated_disc_json(
                "missing_approved", {}, remove_keys=("cohort_admission_approved",)
            )
            run_mutated_disc_json("synthetic_in_standard", {"synthetic_roundtrip_fixture": True})
            run_mutated_disc_json("is_synthetic_in_standard", {"is_synthetic": True})
            run_mutated_disc_json("promotes_t02_true", {"promotes_t02_results": True})
            run_mutated_disc_json(
                "promotes_milestone_true", {"promotes_scientific_milestone": True}
            )
            run_mutated_disc_json(
                "non_synthetic_with_opt_in",
                {"synthetic_roundtrip_fixture": False},
                allow_synthetic=True,
                synthetic_base=True,
            )
            run_mutated_disc_json(
                "omitted_synthetic_with_opt_in",
                {},
                remove_keys=("synthetic_roundtrip_fixture",),
                allow_synthetic=True,
                synthetic_base=True,
            )
            run_mutated_disc_json(
                "is_synthetic_without_fixture_flag",
                {"is_synthetic": True, "synthetic_roundtrip_fixture": False},
                allow_synthetic=True,
                synthetic_base=True,
            )
            run_mutated_disc_json(
                "mismatched_case_ids",
                {"case_sample_ids": ["GSM_WRONG_01"] + DISC_CASE_IDS[1:]},
            )
            run_mutated_disc_json(
                "mismatched_ctrl_ids",
                {"control_sample_ids": ["GSM_WRONG_01"] + DISC_CTRL_IDS[1:]},
            )
            run_mutated_disc_json(
                "duplicate_case_ids",
                {"case_sample_ids": [DISC_CASE_IDS[0]] + DISC_CASE_IDS[:-1]},
            )
            run_mutated_disc_json(
                "only_case_ids_without_ctrl_ids",
                {},
                remove_keys=("control_sample_ids",),
            )
            run_mutated_disc_json(
                "missing_all_sample_ids",
                {},
                remove_keys=("case_sample_ids", "control_sample_ids"),
            )
            run_mutated_disc_json(
                "mismatched_combined_sample_ids",
                {"sample_ids": ["GSM_WRONG_01"] + DISC_CASE_IDS[1:] + DISC_CTRL_IDS},
                remove_keys=("case_sample_ids", "control_sample_ids"),
            )

            # Standard build-bundle rejects synthetic_roundtrip_fixture=true on sample sheet
            syn_sheet_dir = tmp_path / "syn_sheet_blocked"
            syn_sheet_dir.mkdir()
            syn_inputs = _make_json_inputs(syn_sheet_dir, synthetic=True)
            with self.assertRaises(ValueError):
                builder.build_bundle(
                    discovery_export=syn_inputs["discovery_export"],
                    replication_export=syn_inputs["replication_export"],
                    regions_path=syn_inputs["regions"],
                    pathways_path=syn_inputs["pathways"],
                    sample_sheet_path=syn_inputs["sample_sheet"],
                    output_dir=syn_sheet_dir / "out",
                )

            # CSV/TSV sidecar and inline provenance negative controls
            csv_dir = tmp_path / "csv_neg"
            csv_dir.mkdir()
            c_inputs = _make_standard_csv_inputs(csv_dir)
            disc_csv = c_inputs["discovery_export"]
            sidecar_path = disc_csv.with_name(disc_csv.name + builder.PROVENANCE_SIDECAR_SUFFIX)

            # 1) Mismatched export_sha256 in sidecar
            bad_sha_sc = json.loads(sidecar_path.read_text(encoding="utf-8"))
            bad_sha_sc["export_sha256"] = "0" * 64
            sidecar_path.write_text(json.dumps(bad_sha_sc), encoding="utf-8")
            with self.assertRaises(ValueError):
                builder.build_bundle(
                    discovery_export=c_inputs["discovery_export"],
                    replication_export=c_inputs["replication_export"],
                    regions_path=c_inputs["regions"],
                    pathways_path=c_inputs["pathways"],
                    sample_sheet_path=c_inputs["sample_sheet"],
                    output_dir=csv_dir / "out_bad_sha",
                )

            # 2) Non-object JSON sidecar
            sidecar_path.write_text("[]\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                builder.build_bundle(
                    discovery_export=c_inputs["discovery_export"],
                    replication_export=c_inputs["replication_export"],
                    regions_path=c_inputs["regions"],
                    pathways_path=c_inputs["pathways"],
                    sample_sheet_path=c_inputs["sample_sheet"],
                    output_dir=csv_dir / "out_arr_sc",
                )

            # 3) Symlink sidecar rejected
            real_sc = csv_dir / "real_sc.json"
            good_sc = _make_provenance_meta(cohort_id="GSE97362")
            good_sc["export_sha256"] = hashlib.sha256(disc_csv.read_bytes()).hexdigest()
            real_sc.write_text(json.dumps(good_sc), encoding="utf-8")
            sidecar_path.unlink()
            sidecar_path.symlink_to(real_sc)
            with self.assertRaises(ValueError):
                builder.build_bundle(
                    discovery_export=c_inputs["discovery_export"],
                    replication_export=c_inputs["replication_export"],
                    regions_path=c_inputs["regions"],
                    pathways_path=c_inputs["pathways"],
                    sample_sheet_path=c_inputs["sample_sheet"],
                    output_dir=csv_dir / "out_sym_sc",
                )

            # 4) Bare CSV without sidecar and without inline provenance columns rejected
            sidecar_path.unlink()
            with self.assertRaises(ValueError):
                builder.build_bundle(
                    discovery_export=c_inputs["discovery_export"],
                    replication_export=c_inputs["replication_export"],
                    regions_path=c_inputs["regions"],
                    pathways_path=c_inputs["pathways"],
                    sample_sheet_path=c_inputs["sample_sheet"],
                    output_dir=csv_dir / "out_bare_csv",
                )

            # 5) Valid sidecar + contradictory inline column in CSV row rejected
            contra_dir = tmp_path / "csv_contra"
            contra_dir.mkdir()
            contra_inputs = _make_standard_csv_inputs(contra_dir, synthetic=True)
            contra_disc = contra_inputs["discovery_export"]
            # Rewrite CSV adding a contradictory synthetic_roundtrip_fixture=false column
            lines = contra_disc.read_text(encoding="utf-8").splitlines()
            updated_lines = [lines[0] + ",synthetic_roundtrip_fixture"] + [
                line + ",false" for line in lines[1:]
            ]
            contra_disc.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")
            contra_sc_path = contra_disc.with_name(
                contra_disc.name + builder.PROVENANCE_SIDECAR_SUFFIX
            )
            contra_sc = json.loads(contra_sc_path.read_text(encoding="utf-8"))
            contra_sc["export_sha256"] = hashlib.sha256(contra_disc.read_bytes()).hexdigest()
            contra_sc_path.write_text(json.dumps(contra_sc), encoding="utf-8")
            with self.assertRaises(ValueError):
                builder.build_bundle(
                    discovery_export=contra_inputs["discovery_export"],
                    replication_export=contra_inputs["replication_export"],
                    regions_path=contra_inputs["regions"],
                    pathways_path=contra_inputs["pathways"],
                    sample_sheet_path=contra_inputs["sample_sheet"],
                    output_dir=contra_dir / "out",
                    allow_synthetic_roundtrip=True,
                )

            # 6) Inline CSV cohort_admission_approved=false rejected
            rep_bad_dir = tmp_path / "csv_rep_unapproved"
            rep_bad_dir.mkdir()
            rb_inputs = _make_standard_csv_inputs(rep_bad_dir)
            rb_text = rb_inputs["replication_export"].read_text(encoding="utf-8")
            rb_inputs["replication_export"].write_text(
                rb_text.replace("\ttrue\t", "\tfalse\t", 1), encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                builder.build_bundle(
                    discovery_export=rb_inputs["discovery_export"],
                    replication_export=rb_inputs["replication_export"],
                    regions_path=rb_inputs["regions"],
                    pathways_path=rb_inputs["pathways"],
                    sample_sheet_path=rb_inputs["sample_sheet"],
                    output_dir=rep_bad_dir / "out",
                )

    def test_symlink_and_path_safety_rejections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            real_dir = tmp_path / "real"
            real_dir.mkdir()
            real_file = real_dir / "a.json"
            real_file.write_text("{}", encoding="utf-8")

            link_file = tmp_path / "link.json"
            link_file.symlink_to(real_file)

            link_dir = tmp_path / "link_dir"
            link_dir.symlink_to(real_dir)

            # Direct absolute symlink file
            with self.assertRaises(ValueError):
                builder._resolve_input_file(link_file, label="input")

            # Absolute path traversing symlinked directory segment
            with self.assertRaises(ValueError):
                builder._resolve_input_file(link_dir / "a.json", label="input")

            # Relative path traversing symlinked directory segment
            orig_cwd = Path.cwd()
            os.chdir(tmp_path)
            try:
                with self.assertRaises(ValueError):
                    builder._resolve_input_file(Path("link_dir/a.json"), label="input")
                with self.assertRaises(ValueError):
                    builder._resolve_input_file(Path("link.json"), label="input")
            finally:
                os.chdir(orig_cwd)

            # Missing input file
            with self.assertRaises(FileNotFoundError):
                builder._resolve_input_file(tmp_path / "missing.csv", label="input")

            # Output dir symlink or existing regular file
            with self.assertRaises(ValueError):
                builder._prepare_output_dir(link_dir)
            with self.assertRaises(ValueError):
                builder._prepare_output_dir(real_file)

    def test_strict_json_and_primitive_parsers(self) -> None:
        for bad in ('{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}'):
            with self.assertRaises(ValueError):
                builder.loads_strict_json(bad)

        with self.assertRaises(ValueError):
            builder._validate_protocol_sha256("not-hex")
        with self.assertRaises(ValueError):
            builder._validate_protocol_sha256("0" * 64)
        with self.assertRaises(ValueError):
            builder._require_non_empty_str("   ", "f")
        with self.assertRaises(ValueError):
            builder._normalize_chrom("chr99", "chrom")

        with self.assertRaises(ValueError):
            builder._parse_non_negative_int(True, "pos")
        with self.assertRaises(ValueError):
            builder._parse_non_negative_int("12.5", "pos")
        with self.assertRaises(ValueError):
            builder._parse_non_negative_int(1.5, "pos")
        with self.assertRaises(ValueError):
            builder._parse_non_negative_int(-1, "pos")

        with self.assertRaises(ValueError):
            builder._parse_finite_float(False, "x")
        with self.assertRaises(ValueError):
            builder._parse_finite_float("", "x")
        with self.assertRaises(ValueError):
            builder._parse_finite_float("abc", "x")
        with self.assertRaises(ValueError):
            builder._parse_finite_float([], "x")
        for non_finite in (float("nan"), float("inf"), float("-inf"), "NaN", "inf"):
            with self.assertRaises(ValueError):
                builder._parse_finite_float(non_finite, "x")

        self.assertTrue(builder._parse_bool("1", "b"))
        self.assertFalse(builder._parse_bool(None, "b", default=False))
        with self.assertRaises(ValueError):
            builder._parse_bool("maybe", "b")
        with self.assertRaises(ValueError):
            builder._parse_bool(123, "b")

        with self.assertRaises(ValueError):
            builder._parse_delimited_ids("", "ids")
        with self.assertRaises(ValueError):
            builder._parse_delimited_ids(";;", "ids")
        with self.assertRaises(ValueError):
            builder._parse_delimited_ids(123, "ids")

    def test_sample_sheet_admission_negative_controls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            def check_sheet(
                payload: object, name: str = "sheet.json", *, allow_synthetic: bool = False
            ) -> None:
                p = tmp_path / name
                p.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    builder._load_and_validate_sample_sheet(
                        p,
                        expected_protocol_sha256=builder.EXPECTED_PROTOCOL_SHA256,
                        allow_synthetic_roundtrip=allow_synthetic,
                    )

            # Malformed JSON roots and samples arrays
            check_sheet([], "list_root.json")
            check_sheet({"samples": []}, "empty_samples.json")
            check_sheet({"samples": ["bad"]}, "bad_item.json")
            check_sheet(
                {"cohort_admission_approved": False, "samples": _make_sample_rows()},
                "unapproved.json",
            )
            check_sheet(
                {"promotes_t02_results": True, "samples": _make_sample_rows()},
                "promo_sheet.json",
            )
            check_sheet(
                {"protocol_sha256": "a" * 64, "samples": _make_sample_rows()},
                "bad_proto.json",
            )
            # Row-level cohort_admission_approved=false in JSON sample sheet
            bad_row_app = _make_sample_rows()
            bad_row_app[0]["cohort_admission_approved"] = False
            check_sheet({"samples": bad_row_app}, "row_unapproved_json.json")

            # Row-level cohort_admission_approved=false in CSV sample sheet
            bad_csv_app_rows = _make_sample_rows()
            for r in bad_csv_app_rows:
                r["cohort_admission_approved"] = "true"
            bad_csv_app_rows[0]["cohort_admission_approved"] = "false"
            bad_csv_app = tmp_path / "row_unapproved.csv"
            _write_csv(
                bad_csv_app,
                [
                    "sample_id",
                    "cohort_id",
                    "group",
                    "access_class",
                    "license_or_admission",
                    "cohort_admission_approved",
                ],
                bad_csv_app_rows,
            )
            with self.assertRaises(ValueError):
                builder._load_and_validate_sample_sheet(
                    bad_csv_app, expected_protocol_sha256=builder.EXPECTED_PROTOCOL_SHA256
                )

            # Protocol mismatch against caller override
            p_proto = tmp_path / "proto_ok.json"
            p_proto.write_text(
                json.dumps(
                    {
                        "protocol_sha256": builder.EXPECTED_PROTOCOL_SHA256,
                        "samples": _make_sample_rows(),
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                builder._load_and_validate_sample_sheet(p_proto, expected_protocol_sha256="b" * 64)

            # Wrong discovery counts (10+11) and wrong replication counts (8+9)
            check_sheet({"samples": _make_sample_rows(disc_cases=10)}, "disc_10_11.json")
            check_sheet({"samples": _make_sample_rows(rep_cases=8)}, "rep_8_9.json")

            # Unknown cohort_id and invalid group
            bad_cohort = _make_sample_rows()
            bad_cohort[0]["cohort_id"] = "GSE99999"
            check_sheet({"samples": bad_cohort}, "unknown_cohort.json")

            bad_group = _make_sample_rows()
            bad_group[0]["group"] = "unknown_arm"
            check_sheet({"samples": bad_group}, "bad_group.json")

            # Intra-cohort case/control overlap (case first then control, and control first then case)
            overlap_1 = _make_sample_rows()
            overlap_1[11]["sample_id"] = overlap_1[0]["sample_id"]
            check_sheet({"samples": overlap_1}, "overlap_cc1.json")

            overlap_2 = list(reversed(_make_sample_rows()))
            gse97 = [r for r in overlap_2 if r["cohort_id"] == "GSE97362"]
            ctrl_row = next(r for r in gse97 if r["group"] == "control")
            case_row = next(r for r in gse97 if r["group"] == "case")
            case_row["sample_id"] = ctrl_row["sample_id"]
            check_sheet({"samples": overlap_2}, "overlap_cc2.json")

            # Duplicate case and duplicate control sample IDs
            dup_case = _make_sample_rows()
            dup_case[1]["sample_id"] = dup_case[0]["sample_id"]
            check_sheet({"samples": dup_case}, "dup_case.json")

            dup_ctrl = _make_sample_rows()
            dup_ctrl[12]["sample_id"] = dup_ctrl[11]["sample_id"]
            check_sheet({"samples": dup_ctrl}, "dup_ctrl.json")

            # Cross-cohort shared sample ID between GSE97362 and GSE116300
            cross = _make_sample_rows()
            cross[22]["sample_id"] = cross[0]["sample_id"]
            check_sheet({"samples": cross}, "cross_overlap.json")

            # Restricted / private / non-public access class & rejected / unknown licenses
            check_sheet(
                {"samples": _make_sample_rows(access_class="restricted_dbgap")}, "restricted.json"
            )
            check_sheet(
                {"samples": _make_sample_rows(access_class="internal_custom")}, "nonpublic.json"
            )
            check_sheet(
                {"samples": _make_sample_rows(license_or_admission="proprietary")}, "prop_lic.json"
            )
            check_sheet(
                {"samples": _make_sample_rows(license_or_admission="custom-other")},
                "unknown_lic.json",
            )
            check_sheet(
                {"contains_phi": True, "samples": _make_sample_rows()},
                "phi_flag.json",
            )

            # Missing access_class / license_or_admission when no top-level defaults
            no_acc = _make_sample_rows()
            del no_acc[0]["access_class"]
            check_sheet({"samples": no_acc}, "no_acc.json")

            no_lic = _make_sample_rows()
            del no_lic[0]["license_or_admission"]
            check_sheet({"samples": no_lic}, "no_lic.json")

    def test_cohort_export_regions_and_pathways_negative_controls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            disc_case_set = frozenset(DISC_CASE_IDS)
            disc_ctrl_set = frozenset(DISC_CTRL_IDS)

            # Unsupported extension, empty CSV, missing header, extra column, missing column, missing required column
            bad_ext = tmp_path / "data.txt"
            bad_ext.write_text("a,b\n1,2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                builder._read_tabular_rows(bad_ext, label="bad")

            empty_csv = tmp_path / "empty.csv"
            empty_csv.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError):
                builder._read_tabular_rows(empty_csv, label="empty")

            header_only = tmp_path / "header_only.csv"
            header_only.write_text("probe_id,chrom,pos,pval,effect\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                builder._read_tabular_rows(header_only, label="header_only")

            extra_col = tmp_path / "extra.csv"
            extra_col.write_text("a,b\n1,2,3\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                builder._read_tabular_rows(extra_col, label="extra")

            short_row = tmp_path / "short.csv"
            short_row.write_text("a,b\n1\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                builder._read_tabular_rows(short_row, label="short")

            missing_cols = tmp_path / "missing_cols.csv"
            missing_cols.write_text("probe_id,chrom\ncg1,chr1\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                builder._load_cohort_export(
                    missing_cols,
                    label="disc",
                    expected_cohort_id="GSE97362",
                    expected_case_ids=disc_case_set,
                    expected_control_ids=disc_ctrl_set,
                    expected_protocol_sha256=builder.EXPECTED_PROTOCOL_SHA256,
                )

            def check_export(payload: object, name: str) -> None:
                p = tmp_path / name
                p.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    builder._load_cohort_export(
                        p,
                        label="disc",
                        expected_cohort_id="GSE97362",
                        expected_case_ids=disc_case_set,
                        expected_control_ids=disc_ctrl_set,
                        expected_protocol_sha256=builder.EXPECTED_PROTOCOL_SHA256,
                    )

            valid_meta = _make_provenance_meta(cohort_id="GSE97362")
            check_export("not-obj", "str_root.json")
            check_export([], "empty_arr.json")
            check_export(
                [{"probe_id": "cg1", "chrom": "chr1", "pos": 100, "pval": 0.01, "effect": 0.2}],
                "bare_arr.json",
            )
            check_export({**valid_meta, "cohort_id": "WRONG", "probes": []}, "wrong_cid.json")
            check_export({**valid_meta, "probes": []}, "empty_probes.json")
            check_export({**valid_meta, "probes": ["bad"]}, "bad_probe_item.json")
            check_export(
                {
                    **valid_meta,
                    "probes": [
                        {
                            "probe_id": "cg1",
                            "chrom": "chr1",
                            "pos": 100,
                            "pval": 0.01,
                            "effect": 0.2,
                            "gene_id": "G1",
                        },
                        {
                            "probe_id": "cg1",
                            "chrom": "chr1",
                            "pos": 200,
                            "pval": 0.02,
                            "effect": 0.3,
                            "gene_id": "G1",
                        },
                    ],
                },
                "dup_probe.json",
            )
            check_export(
                {
                    **valid_meta,
                    "probes": [
                        {
                            "probe_id": "cg1",
                            "chrom": "chr1",
                            "pos": 100,
                            "pval": 0.0,
                            "effect": 0.2,
                            "gene_id": "G1",
                        }
                    ],
                },
                "zero_pval.json",
            )
            check_export(
                {
                    **valid_meta,
                    "probes": [
                        {
                            "probe_id": "cg1",
                            "chrom": "chr1",
                            "pos": 100,
                            "pval": 1.5,
                            "effect": 0.2,
                            "masked": True,
                            "gene_id": "G1",
                        }
                    ],
                },
                "masked_bad_pval.json",
            )
            check_export(
                {
                    **valid_meta,
                    "probes": [
                        {
                            "probe_id": "cg1",
                            "chrom": "chr1",
                            "pos": 100,
                            "pval": 0.05,
                            "effect": 0.2,
                            "se": 0.0,
                            "gene_id": "G1",
                        }
                    ],
                },
                "zero_se.json",
            )
            check_export(
                {
                    **valid_meta,
                    "probes": [
                        {
                            "probe_id": "cg1",
                            "chrom": "chr1",
                            "pos": 100,
                            "pval": 0.05,
                            "effect": 0.2,
                        }
                    ],
                },
                "no_genes.json",
            )

            # Explicit genes errors
            base_probes = [
                {"probe_id": "cg1", "chrom": "chr1", "pos": 100, "pval": 0.05, "effect": 0.2}
            ]
            check_export({**valid_meta, "probes": base_probes, "genes": []}, "empty_genes.json")
            check_export(
                {**valid_meta, "probes": base_probes, "genes": ["bad"]}, "bad_gene_item.json"
            )
            check_export(
                {
                    **valid_meta,
                    "probes": base_probes,
                    "genes": [{"gene_id": "G1", "stat": 1.0}, {"gene_id": "G1", "stat": 2.0}],
                },
                "dup_gene.json",
            )
            check_export(
                {
                    **valid_meta,
                    "probes": base_probes,
                    "genes": [{"gene_id": "G1", "stat": 1.0, "residuals": [1.0]}],
                },
                "short_res.json",
            )
            check_export(
                {
                    **valid_meta,
                    "probes": base_probes,
                    "genes": [
                        {"gene_id": "G1", "stat": 1.0, "residuals": [1.0, 2.0]},
                        {"gene_id": "G2", "stat": 2.0, "residuals": [1.0, 2.0, 3.0]},
                    ],
                },
                "mismatch_res.json",
            )

            # Regions negative controls (including wrapper protocol/synthetic mismatch)
            disc_probes: dict[str, builder.BundleProbe] = {
                "cg1": {
                    "probe_id": "cg1",
                    "chrom": "chr1",
                    "pos": 1000,
                    "pval": 0.01,
                    "masked": False,
                    "effect": 0.5,
                },
                "cg2": {
                    "probe_id": "cg2",
                    "chrom": "chr2",
                    "pos": 2000,
                    "pval": 0.02,
                    "masked": False,
                    "effect": 0.4,
                },
            }
            for name, payload in (
                ("reg_empty.json", []),
                ("reg_bad_item.json", ["bad"]),
                (
                    "reg_bad_proto.json",
                    {
                        "protocol_sha256": "c" * 64,
                        "regions": [
                            {
                                "region_id": "r1",
                                "chrom": "chr1",
                                "start": 900,
                                "end": 1100,
                                "probe_ids": ["cg1"],
                            }
                        ],
                    },
                ),
                (
                    "reg_syn_blocked.json",
                    {
                        "synthetic_roundtrip_fixture": True,
                        "regions": [
                            {
                                "region_id": "r1",
                                "chrom": "chr1",
                                "start": 900,
                                "end": 1100,
                                "probe_ids": ["cg1"],
                            }
                        ],
                    },
                ),
                (
                    "reg_dup.json",
                    [
                        {
                            "region_id": "r1",
                            "chrom": "chr1",
                            "start": 900,
                            "end": 1100,
                            "probe_ids": ["cg1"],
                        },
                        {
                            "region_id": "r1",
                            "chrom": "chr1",
                            "start": 900,
                            "end": 1100,
                            "probe_ids": ["cg1"],
                        },
                    ],
                ),
                (
                    "reg_end_lt_start.json",
                    [
                        {
                            "region_id": "r1",
                            "chrom": "chr1",
                            "start": 1200,
                            "end": 1100,
                            "probe_ids": ["cg1"],
                        }
                    ],
                ),
                (
                    "reg_dup_pid.json",
                    [
                        {
                            "region_id": "r1",
                            "chrom": "chr1",
                            "start": 900,
                            "end": 1100,
                            "probe_ids": ["cg1", "cg1"],
                        }
                    ],
                ),
                (
                    "reg_missing_pid.json",
                    [
                        {
                            "region_id": "r1",
                            "chrom": "chr1",
                            "start": 900,
                            "end": 1100,
                            "probe_ids": ["cg999"],
                        }
                    ],
                ),
                (
                    "reg_chrom_mismatch.json",
                    [
                        {
                            "region_id": "r1",
                            "chrom": "chr1",
                            "start": 900,
                            "end": 2500,
                            "probe_ids": ["cg2"],
                        }
                    ],
                ),
                (
                    "reg_pos_outside.json",
                    [
                        {
                            "region_id": "r1",
                            "chrom": "chr1",
                            "start": 1050,
                            "end": 1100,
                            "probe_ids": ["cg1"],
                        }
                    ],
                ),
            ):
                rp = tmp_path / name
                rp.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    builder._load_and_validate_regions(rp, discovery_probes=disc_probes)

            reg_no_start = tmp_path / "reg_no_start.csv"
            reg_no_start.write_text(
                "region_id,chrom,end,probe_ids\nr1,chr1,1100,cg1\n", encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                builder._load_and_validate_regions(reg_no_start, discovery_probes=disc_probes)

            reg_no_end = tmp_path / "reg_no_end.csv"
            reg_no_end.write_text(
                "region_id,chrom,start,probe_ids\nr1,chr1,900,cg1\n", encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                builder._load_and_validate_regions(reg_no_end, discovery_probes=disc_probes)

            # Pathways negative controls (including wrapper protocol/synthetic mismatch)
            disc_genes: dict[str, builder.BundleGene] = {
                "G1": {"gene_id": "G1", "stat": 1.0, "residuals": None},
            }
            for name, payload in (
                ("pw_empty.json", []),
                ("pw_bad_item.json", ["bad"]),
                (
                    "pw_bad_proto.json",
                    {
                        "protocol_sha256": "d" * 64,
                        "pathways": [{"pathway_id": "P1", "pathway_name": "A", "gene_ids": ["G1"]}],
                    },
                ),
                (
                    "pw_syn_blocked.json",
                    {
                        "synthetic_roundtrip_fixture": True,
                        "pathways": [{"pathway_id": "P1", "pathway_name": "A", "gene_ids": ["G1"]}],
                    },
                ),
                (
                    "pw_dup.json",
                    [
                        {"pathway_id": "P1", "pathway_name": "A", "gene_ids": ["G1"]},
                        {"pathway_id": "P1", "pathway_name": "B", "gene_ids": ["G1"]},
                    ],
                ),
                (
                    "pw_missing_gene.json",
                    [{"pathway_id": "P1", "pathway_name": "A", "gene_ids": ["G_MISSING"]}],
                ),
                (
                    "pw_missing_probe.json",
                    [
                        {
                            "pathway_id": "P1",
                            "pathway_name": "A",
                            "gene_ids": ["G1"],
                            "probe_ids": ["cg_missing"],
                        }
                    ],
                ),
            ):
                pp = tmp_path / name
                pp.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    builder._load_and_validate_pathways(
                        pp, discovery_genes=disc_genes, discovery_probes=disc_probes
                    )

            # JSON object export without explicit genes derives gene stats from probes
            no_explicit_genes = tmp_path / "dict_no_genes.json"
            no_explicit_genes.write_text(
                json.dumps(
                    {
                        **valid_meta,
                        "probes": [
                            {
                                "probe_id": "cg1",
                                "chrom": "chr1",
                                "pos": 100,
                                "pval": 0.01,
                                "effect": 0.4,
                                "gene_id": "G1",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            parsed_cohort, sidecar_used = builder._load_cohort_export(
                no_explicit_genes,
                label="disc",
                expected_cohort_id="GSE97362",
                expected_case_ids=disc_case_set,
                expected_control_ids=disc_ctrl_set,
                expected_protocol_sha256=builder.EXPECTED_PROTOCOL_SHA256,
            )
            self.assertEqual(len(parsed_cohort["genes"]), 1)
            self.assertIsNone(sidecar_used)

    def test_verify_roundtrip_downstream_failure_controls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # Case 1: Mock runner exits non-zero and creates no output directory
            fail_runner = tmp_path / "fail_runner.py"
            fail_runner.write_text(
                "import sys\nprint('simulated failure', file=sys.stderr)\nsys.exit(2)\n",
                encoding="utf-8",
            )
            rc1, rt1 = builder.run_verify_roundtrip(
                tmp_path / "rt_fail_exit",
                repo_root=REPO_ROOT,
                runner_script=fail_runner,
            )
            self.assertEqual(rc1, 1)
            self.assertFalse(rt1["all_checks_passed"])
            self.assertEqual(rt1["runner_exit_code"], 2)
            self.assertFalse(rt1["promotes_t02_results"])
            self.assertFalse(rt1["promotes_scientific_milestone"])

            # Case 2: Mock runner exits 0 but emits promotes_t02_results: true, NaN JSON, non-object JSON,
            # a symlink, missing execution-manifest.json, and malformed rows inside out_dir
            bad_runner = tmp_path / "bad_runner.py"
            bad_runner.write_text(
                """import argparse, json, pathlib
p = argparse.ArgumentParser()
p.add_argument("cmd")
p.add_argument("--cohort-bundle")
p.add_argument("--expected-sha256")
p.add_argument("--out-dir")
p.add_argument("--protocol-sha256")
args = p.parse_args()
out = pathlib.Path(args.out_dir)
out.mkdir(parents=True, exist_ok=False)
(out / "subdir").mkdir()
(out / "note.txt").write_text("ok\\n", encoding="utf-8")
(out / "link.json").symlink_to(out / "note.txt")
(out / "bad_nan.json").write_text('{"x": NaN}\\n', encoding="utf-8")
(out / "array_root.json").write_text('[1, 2, 3]\\n', encoding="utf-8")
(out / "frozen-discovery-config.json").write_text(json.dumps({"promotes_t02_results": False, "frozen_regions": ["not-dict", {"probe_ids": "not-list"}]}), encoding="utf-8")
(out / "discovery-results.json").write_text(json.dumps({"promotes_t02_results": True}), encoding="utf-8")
(out / "replication-results.json").write_text(json.dumps({"promotes_t02_results": False, "regions": ["not-dict", {"status": "tested"}]}), encoding="utf-8")
(out / "transfer-receipt.json").write_text(json.dumps({"promotes_t02_results": False, "regional_transfer": ["not-dict", {"status": "tested"}]}), encoding="utf-8")
""",
                encoding="utf-8",
            )
            rc2, rt2 = builder.run_verify_roundtrip(
                tmp_path / "rt_bad_outputs",
                repo_root=REPO_ROOT,
                runner_script=bad_runner,
            )
            self.assertEqual(rc2, 1)
            self.assertFalse(rt2["all_checks_passed"])
            self.assertFalse(rt2["strict_json_verified"])
            checks_by_name: dict[str, Any] = {c["check"]: c["passed"] for c in rt2["checks"]}
            self.assertFalse(checks_by_name["required_runner_outputs_present"])
            self.assertFalse(checks_by_name["non_promotion_preserved"])
            self.assertFalse(checks_by_name["execution_manifest_provenance"])
            self.assertFalse(checks_by_name["discovery_frozen_region_membership"])
            self.assertFalse(checks_by_name["explicit_held_missing_probes_preserved"])
            self.assertFalse(checks_by_name["no_symlink_outputs"])


if __name__ == "__main__":
    unittest.main()
