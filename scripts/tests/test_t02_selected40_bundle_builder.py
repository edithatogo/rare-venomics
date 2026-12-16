# SPDX-License-Identifier: Apache-2.0
"""Offline unit tests for T02 selected40 bundle builder and round-trip qualifier."""

from __future__ import annotations

import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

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


def _write_csv(
    path: Path, fieldnames: list[str], rows: list[dict[str, object]], delimiter: str = ","
) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter=delimiter)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: "" if row.get(k) is None else str(row[k]) for k in fieldnames})


def _make_standard_csv_inputs(root: Path) -> dict[str, Path]:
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
    _write_csv(
        rep_path,
        ["probe_id", "chrom", "pos", "pval", "effect", "masked", "gene_id"],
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
        row["synthetic_roundtrip_fixture"] = "false"
    _write_csv(
        sheet_path,
        [
            "sample_id",
            "cohort_id",
            "group",
            "access_class",
            "license_or_admission",
            "protocol_sha256",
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


def _make_json_inputs(root: Path) -> dict[str, Path]:
    disc_path = root / "disc.json"
    rep_path = root / "rep.json"
    reg_path = root / "regions.json"
    pw_path = root / "pathways.json"
    sheet_path = root / "samples.json"

    disc_payload = {
        "cohort_id": "GSE97362",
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
    rep_payload = [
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
    ]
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
        "synthetic_roundtrip_fixture": False,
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
            self.assertFalse(summary["promotes_t02_results"])
            self.assertFalse(summary["promotes_scientific_milestone"])

            receipt = builder.verify_strict_json_file(
                tmp_path / "csv_out" / builder.BUNDLE_RECEIPT_FILENAME
            )
            assert isinstance(receipt, dict)
            self.assertEqual(receipt["counts"]["total_unique_samples"], 40)
            self.assertEqual(receipt["counts"]["discovery_cases"], 11)
            self.assertEqual(receipt["counts"]["discovery_controls"], 11)
            self.assertEqual(receipt["counts"]["replication_cases"], 9)
            self.assertEqual(receipt["counts"]["replication_controls"], 9)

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

            # Also cover JSON regions/pathways wrapped in objects & CSV synthetic_roundtrip_fixture=true
            (json_dir / "regions_obj.json").write_text(
                json.dumps({"regions": json.loads((json_dir / "regions.json").read_text())}),
                encoding="utf-8",
            )
            sample_rows = _make_sample_rows()
            for r in sample_rows:
                r["synthetic_roundtrip_fixture"] = "true"
            _write_csv(
                json_dir / "samples_syn.csv",
                [
                    "sample_id",
                    "cohort_id",
                    "group",
                    "access_class",
                    "license_or_admission",
                    "synthetic_roundtrip_fixture",
                ],
                sample_rows,
            )
            syn_receipt = builder.build_bundle(
                discovery_export=j_inputs["discovery_export"],
                replication_export=j_inputs["replication_export"],
                regions_path=json_dir / "regions_obj.json",
                pathways_path=j_inputs["pathways"],
                sample_sheet_path=json_dir / "samples_syn.csv",
                output_dir=tmp_path / "json_out_2",
            )
            self.assertTrue(syn_receipt["synthetic_roundtrip_fixture"])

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

            def check_sheet(payload: object, name: str = "sheet.json") -> None:
                p = tmp_path / name
                p.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    builder._load_and_validate_sample_sheet(
                        p, expected_protocol_sha256=builder.EXPECTED_PROTOCOL_SHA256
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
                {"protocol_sha256": "a" * 64, "samples": _make_sample_rows()},
                "bad_proto.json",
            )
            # Protocol mismatch against caller override (valid expected vs different sheet not possible if expected==EXPECTED, cover mismatch branch directly)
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
            # Put a control before a case with same ID in GSE97362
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
                    expected_cases=11,
                    expected_controls=11,
                )

            # Duplicate probe_id, invalid pval, masked invalid pval, se <= 0, no genes
            def check_export(payload: object, name: str) -> None:
                p = tmp_path / name
                p.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    builder._load_cohort_export(
                        p,
                        label="disc",
                        expected_cohort_id="GSE97362",
                        expected_cases=11,
                        expected_controls=11,
                    )

            check_export("not-obj", "str_root.json")
            check_export([], "empty_arr.json")
            check_export(["bad"], "bad_arr_item.json")
            check_export({"cohort_id": "WRONG", "probes": []}, "wrong_cid.json")
            check_export({"cohort_id": "GSE97362", "probes": []}, "empty_probes.json")
            check_export({"cohort_id": "GSE97362", "probes": ["bad"]}, "bad_probe_item.json")
            check_export(
                [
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
                "dup_probe.json",
            )
            check_export(
                [
                    {
                        "probe_id": "cg1",
                        "chrom": "chr1",
                        "pos": 100,
                        "pval": 0.0,
                        "effect": 0.2,
                        "gene_id": "G1",
                    }
                ],
                "zero_pval.json",
            )
            check_export(
                [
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
                "masked_bad_pval.json",
            )
            check_export(
                [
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
                "zero_se.json",
            )
            check_export(
                [{"probe_id": "cg1", "chrom": "chr1", "pos": 100, "pval": 0.05, "effect": 0.2}],
                "no_genes.json",
            )

            # Explicit genes errors
            base_probes = [
                {"probe_id": "cg1", "chrom": "chr1", "pos": 100, "pval": 0.05, "effect": 0.2}
            ]
            check_export({"probes": base_probes, "genes": []}, "empty_genes.json")
            check_export({"probes": base_probes, "genes": ["bad"]}, "bad_gene_item.json")
            check_export(
                {
                    "probes": base_probes,
                    "genes": [{"gene_id": "G1", "stat": 1.0}, {"gene_id": "G1", "stat": 2.0}],
                },
                "dup_gene.json",
            )
            check_export(
                {
                    "probes": base_probes,
                    "genes": [{"gene_id": "G1", "stat": 1.0, "residuals": [1.0]}],
                },
                "short_res.json",
            )
            check_export(
                {
                    "probes": base_probes,
                    "genes": [
                        {"gene_id": "G1", "stat": 1.0, "residuals": [1.0, 2.0]},
                        {"gene_id": "G2", "stat": 2.0, "residuals": [1.0, 2.0, 3.0]},
                    ],
                },
                "mismatch_res.json",
            )

            # Regions negative controls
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

            # Pathways negative controls
            disc_genes: dict[str, builder.BundleGene] = {
                "G1": {"gene_id": "G1", "stat": 1.0, "residuals": None},
            }
            for name, payload in (
                ("pw_empty.json", []),
                ("pw_bad_item.json", ["bad"]),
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
                        "cohort_id": "GSE97362",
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
            parsed_cohort = builder._load_cohort_export(
                no_explicit_genes,
                label="disc",
                expected_cohort_id="GSE97362",
                expected_cases=11,
                expected_controls=11,
            )
            self.assertEqual(len(parsed_cohort["genes"]), 1)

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
