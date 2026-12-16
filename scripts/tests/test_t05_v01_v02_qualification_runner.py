#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for scripts/t05_v01_v02_qualification_runner.py."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t05_v01_v02_qualification_runner as runner  # noqa: E402


def _write_json(path: Path, payload: object) -> str:
    raw = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _valid_manifest() -> dict[str, object]:
    return {
        "schema_version": 1,
        "manifest_id": "t05-v01-v02-public-manifest-001",
        "tracks": ["t05", "v01", "v02"],
        "access_tier": "public",
        "public_only": True,
        "contains_private_clinical_narratives": False,
        "contains_patient_level_records": False,
        "contains_restricted_human_data": False,
        "license": "CC-BY-4.0",
        "provenance": {
            "repository": "https://github.com/edithatogo/rare-venomics",
            "curated_by": "rare-venomics-qualification",
        },
        "sources": [
            {
                "source_id": "pubmed-public-snapshot-001",
                "license": "CC0-1.0",
                "provenance": "NCBI PubMed public summary metadata",
                "access_tier": "public",
            },
            {
                "source_id": "eatlas-public-occurrence-001",
                "license": "CC-BY-4.0",
                "provenance": {"portal": "eAtlas", "record_class": "occurrence"},
                "access_tier": "public",
            },
        ],
    }


def _create_fake_stage_script(repo_dir: Path, rel_path: str, body: str) -> None:
    target = repo_dir / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(body, encoding="utf-8")


class TestQualifySubcommand(unittest.TestCase):
    """Tests covering qualify execution, strict JSON, promotion guards, and errors."""

    def test_select_stages_filtering(self) -> None:
        all_stages = runner.select_stages("all")
        t05_stages = runner.select_stages("t05")
        v_stages = runner.select_stages("v01_v02")
        self.assertEqual(len(all_stages), 9)
        self.assertEqual(len(t05_stages), 4)
        self.assertEqual(len(v_stages), 5)
        self.assertTrue(all(s.suite == "t05" for s in t05_stages))
        self.assertTrue(all(s.suite == "v01_v02" for s in v_stages))

    def test_qualify_real_suite_t05_v01_v02_and_all(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            t05_dir = tmp_path / "t05_out"
            t05_receipt = runner.run_qualify(t05_dir, suite="t05", repo_root=REPO_ROOT)
            self.assertTrue(t05_receipt["all_stages_passed"])
            self.assertEqual(t05_receipt["stage_count"], 4)
            self.assertEqual(t05_receipt["passed_stage_count"], 4)
            self.assertEqual(t05_receipt["failed_stage_count"], 0)
            self.assertFalse(t05_receipt["promotes_t05_results"])
            self.assertFalse(t05_receipt["promotes_scientific_milestone"])
            self.assertTrue((t05_dir / runner.QUALIFICATION_RECEIPT_FILENAME).is_file())

            v_dir = tmp_path / "v01_v02_out"
            v_receipt = runner.run_qualify(v_dir, suite="v01_v02", repo_root=REPO_ROOT)
            self.assertTrue(v_receipt["all_stages_passed"])
            self.assertEqual(v_receipt["stage_count"], 5)
            self.assertEqual(v_receipt["passed_stage_count"], 5)
            self.assertFalse(v_receipt["promotes_v01_results"])
            self.assertFalse(v_receipt["promotes_v02_results"])

            all_dir = tmp_path / "all_out"
            stdout_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf):
                rc = runner.main(
                    [
                        "qualify",
                        "--output-dir",
                        str(all_dir),
                        "--suite",
                        "all",
                        "--repo-root",
                        str(REPO_ROOT),
                    ]
                )
            self.assertEqual(rc, 0)
            summary = json.loads(stdout_buf.getvalue())
            self.assertTrue(summary["all_stages_passed"])
            self.assertEqual(summary["stage_count"], 9)
            receipt_data = json.loads(
                (all_dir / runner.QUALIFICATION_RECEIPT_FILENAME).read_text(encoding="utf-8")
            )
            self.assertEqual(receipt_data["passed_stage_count"], 9)
            self.assertTrue(receipt_data["strict_json_verified"])
            self.assertTrue(receipt_data["non_promotion_verified"])
            for stage in receipt_data["stages"]:
                self.assertTrue(stage["passed"])
                self.assertGreater(stage["json_files_verified"], 0)
                self.assertGreater(len(stage["artifacts"]), 0)
                for art in stage["artifacts"]:
                    self.assertRegex(art["sha256"], r"^[0-9a-f]{64}$")
                    self.assertGreater(art["bytes"], 0)

    def test_qualify_subprocess_failure_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_repo = tmp_path / "repo"
            _create_fake_stage_script(
                fake_repo,
                "scripts/fail_stage.py",
                "import sys\nprint('boom on stderr', file=sys.stderr)\nsys.exit(2)\n",
            )
            spec = runner.StageSpec(
                stage_id="fail_stage",
                suite="t05",
                track="t05",
                script_rel_path="scripts/fail_stage.py",
                cli_style="out_dir",
            )
            out_dir = tmp_path / "out"
            receipt = runner.run_qualify(
                out_dir,
                suite="t05",
                repo_root=fake_repo,
                stage_specs=(spec,),
            )
            self.assertFalse(receipt["all_stages_passed"])
            self.assertEqual(receipt["failed_stage_count"], 1)
            self.assertEqual(receipt["stages"][0]["returncode"], 2)
            self.assertIn("boom on stderr", receipt["stages"][0]["error"] or "")

    def test_qualify_timeout_and_oserror_handling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_repo = tmp_path / "repo"
            _create_fake_stage_script(
                fake_repo,
                "scripts/dummy_stage.py",
                "import sys\nsys.exit(0)\n",
            )
            spec = runner.StageSpec(
                stage_id="dummy_stage",
                suite="t05",
                track="t05",
                script_rel_path="scripts/dummy_stage.py",
                cli_style="out_dir",
            )

            with mock.patch.object(
                subprocess,
                "run",
                side_effect=subprocess.TimeoutExpired(cmd=["python3"], timeout=5),
            ):
                res_timeout = runner.run_stage(
                    spec,
                    tmp_path / "timeout_out",
                    fake_repo,
                    timeout_seconds=5,
                )
            self.assertFalse(res_timeout["passed"])
            self.assertIsNone(res_timeout["returncode"])
            self.assertIn("timed out", res_timeout["error"] or "")

            with mock.patch.object(
                subprocess,
                "run",
                side_effect=OSError("exec format error"),
            ):
                res_oserr = runner.run_stage(
                    spec,
                    tmp_path / "oserr_out",
                    fake_repo,
                )
            self.assertFalse(res_oserr["passed"])
            self.assertIsNone(res_oserr["returncode"])
            self.assertIn("exec format error", res_oserr["error"] or "")

    def test_qualify_rejects_nonfinite_json_and_promotion_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_repo = tmp_path / "repo"
            _create_fake_stage_script(
                fake_repo,
                "scripts/nan_stage.py",
                (
                    "import argparse\n"
                    "from pathlib import Path\n"
                    "p = argparse.ArgumentParser()\n"
                    "p.add_argument('--out-dir', type=Path, required=True)\n"
                    "a = p.parse_args()\n"
                    "a.out_dir.mkdir(parents=True)\n"
                    '(a.out_dir / "bad.json").write_text(\'{"score": NaN}\\n\', encoding="utf-8")\n'
                ),
            )
            _create_fake_stage_script(
                fake_repo,
                "scripts/promo_stage.py",
                (
                    "import argparse, json\n"
                    "from pathlib import Path\n"
                    "p = argparse.ArgumentParser()\n"
                    "p.add_argument('--out-dir', type=Path, required=True)\n"
                    "a = p.parse_args()\n"
                    "a.out_dir.mkdir(parents=True)\n"
                    "payload = {'nested': [{'promotes_t05_results': True}], 'promotes_count': 3}\n"
                    "(a.out_dir / 'promo.json').write_text(json.dumps(payload), encoding='utf-8')\n"
                ),
            )
            specs = (
                runner.StageSpec(
                    stage_id="nan_stage",
                    suite="t05",
                    track="t05",
                    script_rel_path="scripts/nan_stage.py",
                    cli_style="out_dir",
                ),
                runner.StageSpec(
                    stage_id="promo_stage",
                    suite="t05",
                    track="t05",
                    script_rel_path="scripts/promo_stage.py",
                    cli_style="out_dir",
                ),
            )
            out_dir = tmp_path / "out"
            receipt = runner.run_qualify(
                out_dir,
                suite="t05",
                repo_root=fake_repo,
                stage_specs=specs,
            )
            self.assertFalse(receipt["all_stages_passed"])
            self.assertFalse(receipt["strict_json_verified"])
            self.assertFalse(receipt["non_promotion_verified"])
            self.assertFalse(receipt["stages"][0]["strict_json_passed"])
            self.assertIn("NaN", receipt["stages"][0]["error"] or "")
            self.assertTrue(receipt["stages"][1]["strict_json_passed"])
            self.assertEqual(
                receipt["stages"][1]["promotion_violations"],
                ["promo_stage/promo.json:nested[0].promotes_t05_results=true"],
            )

    def test_qualify_edge_cases_and_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_repo = tmp_path / "repo"
            fake_repo.mkdir()

            # Missing script
            missing_spec = runner.StageSpec(
                stage_id="missing_stage",
                suite="t05",
                track="t05",
                script_rel_path="scripts/does_not_exist.py",
                cli_style="out_dir",
            )
            res_missing = runner.run_stage(missing_spec, tmp_path / "o1", fake_repo)
            self.assertFalse(res_missing["passed"])
            self.assertIn("not found", res_missing["error"] or "")

            # Existing stage directory refused
            _create_fake_stage_script(
                fake_repo,
                "scripts/empty_stage.py",
                (
                    "import argparse\n"
                    "from pathlib import Path\n"
                    "p = argparse.ArgumentParser()\n"
                    "p.add_argument('--out-dir', type=Path, required=True)\n"
                    "a = p.parse_args()\n"
                    "a.out_dir.mkdir(parents=True)\n"
                    "(a.out_dir / 'sub').mkdir()\n"
                    "(a.out_dir / 'README.md').write_text('no json\\n', encoding='utf-8')\n"
                ),
            )
            empty_spec = runner.StageSpec(
                stage_id="empty_stage",
                suite="t05",
                track="t05",
                script_rel_path="scripts/empty_stage.py",
                cli_style="out_dir",
            )
            out_existing = tmp_path / "o2"
            (out_existing / "empty_stage").mkdir(parents=True)
            res_existing = runner.run_stage(empty_spec, out_existing, fake_repo)
            self.assertFalse(res_existing["passed"])
            self.assertIn("existing stage directory", res_existing["error"] or "")

            # Zero JSON artifacts emitted + non-file subdirectory skipped
            out_zero_json = tmp_path / "o3"
            out_zero_json.mkdir()
            res_zero = runner.run_stage(empty_spec, out_zero_json, fake_repo)
            self.assertFalse(res_zero["passed"])
            self.assertIn("zero JSON artifacts", res_zero["error"] or "")

            # Missing stage output directory & symlink artifact in inspect_stage_artifacts
            _, _, missing_errs, _ = runner.inspect_stage_artifacts(tmp_path / "absent", tmp_path)
            self.assertTrue(missing_errs)

            sym_stage = tmp_path / "sym_stage"
            sym_stage.mkdir()
            target_file = tmp_path / "target.txt"
            target_file.write_text("hi", encoding="utf-8")
            (sym_stage / "link.json").symlink_to(target_file)
            _, _, sym_errs, _ = runner.inspect_stage_artifacts(sym_stage, tmp_path)
            self.assertTrue(any("Symlink artifact rejected" in err for err in sym_errs))

            # Output dir guard: existing file, symlink, and existing receipt
            file_path = tmp_path / "not_a_dir"
            file_path.write_text("x", encoding="utf-8")
            with self.assertRaises(ValueError):
                runner.run_qualify(file_path, suite="t05", repo_root=fake_repo)

            sym_dir = tmp_path / "sym_dir"
            sym_dir.symlink_to(out_zero_json)
            with self.assertRaises(ValueError):
                runner.run_qualify(sym_dir, suite="t05", repo_root=fake_repo)

            existing_receipt_dir = tmp_path / "has_receipt"
            existing_receipt_dir.mkdir()
            (existing_receipt_dir / runner.QUALIFICATION_RECEIPT_FILENAME).write_text(
                "{}", encoding="utf-8"
            )
            with self.assertRaises(FileExistsError):
                runner.run_qualify(existing_receipt_dir, suite="t05", repo_root=fake_repo)

            # _build_stage_env with empty vs populated PYTHONPATH
            with mock.patch.dict(os.environ, {"PYTHONPATH": ""}, clear=False):
                env1 = runner._build_stage_env(fake_repo)
                self.assertEqual(env1["PYTHONPATH"], str(fake_repo / "scripts"))
            with mock.patch.dict(os.environ, {"PYTHONPATH": "/custom/lib"}, clear=False):
                env2 = runner._build_stage_env(fake_repo)
                self.assertIn("/custom/lib", env2["PYTHONPATH"])

            # CLI failure exit codes (non-positive timeout and failing qualify)
            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                rc_bad_timeout = runner.main(
                    [
                        "qualify",
                        "--output-dir",
                        str(tmp_path / "bad_t"),
                        "--timeout-seconds",
                        "0",
                    ]
                )
            self.assertEqual(rc_bad_timeout, 1)
            self.assertIn("timeout-seconds", stderr_buf.getvalue())

            stdout_fail = io.StringIO()
            with (
                mock.patch.object(runner, "STAGE_SPECS", (missing_spec,)),
                contextlib.redirect_stdout(stdout_fail),
            ):
                rc_fail = runner.main(
                    [
                        "qualify",
                        "--output-dir",
                        str(tmp_path / "cli_fail"),
                        "--suite",
                        "t05",
                        "--repo-root",
                        str(fake_repo),
                    ]
                )
            self.assertEqual(rc_fail, 1)

            # Default repo_root path in run_qualify
            with mock.patch.object(runner, "run_stage") as mock_stage:
                mock_stage.return_value = {
                    "stage_id": "t05_cross_modal_baselines",
                    "suite": "t05",
                    "track": "t05",
                    "script": "scripts/t05_cross_modal_baselines.py",
                    "command": ["python3"],
                    "output_dir": "t05_cross_modal_baselines",
                    "passed": True,
                    "returncode": 0,
                    "error": None,
                    "json_files_verified": 1,
                    "strict_json_passed": True,
                    "promotion_violations": [],
                    "artifacts": [],
                }
                rec_default_root = runner.run_qualify(
                    tmp_path / "default_root",
                    suite="t05",
                    stage_specs=(runner.STAGE_SPECS[0],),
                )
                self.assertTrue(rec_default_root["all_stages_passed"])


class TestCheckManifestSubcommand(unittest.TestCase):
    """Tests covering check-manifest admission and fail-closed rejection cases."""

    def test_valid_public_manifest_admitted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / "manifest.json"
            digest = _write_json(manifest_path, _valid_manifest())
            out_dir = tmp_path / "out"

            stdout_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf):
                rc = runner.main(
                    [
                        "check-manifest",
                        "--manifest",
                        str(manifest_path),
                        "--expected-sha256",
                        digest.upper(),
                        "--output-dir",
                        str(out_dir),
                    ]
                )
            self.assertEqual(rc, 0)
            summary = json.loads(stdout_buf.getvalue())
            self.assertTrue(summary["admitted_for_hosted_execution"])
            self.assertEqual(summary["violation_count"], 0)
            self.assertFalse(summary["promotes_scientific_milestone"])

            receipt = json.loads(
                (out_dir / runner.MANIFEST_RECEIPT_FILENAME).read_text(encoding="utf-8")
            )
            self.assertTrue(receipt["sha256_verified"])
            self.assertTrue(receipt["strict_json_verified"])
            self.assertEqual(receipt["tracks"], ["t05", "v01", "v02"])
            self.assertEqual(receipt["violations"], [])

    def test_valid_manifest_with_singular_track_and_duplicate_dedup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            payload = _valid_manifest()
            del payload["tracks"]
            payload["track"] = "v01"
            manifest_path = tmp_path / "single_track.json"
            digest = _write_json(manifest_path, payload)
            receipt = runner.run_check_manifest(manifest_path, digest, tmp_path / "out1")
            self.assertTrue(receipt["admitted_for_hosted_execution"])
            self.assertEqual(receipt["tracks"], ["v01"])

            payload2 = _valid_manifest()
            payload2["tracks"] = ["t05", "t05"]
            manifest_path2 = tmp_path / "dup_track.json"
            digest2 = _write_json(manifest_path2, payload2)
            receipt2 = runner.run_check_manifest(manifest_path2, digest2, tmp_path / "out2")
            self.assertTrue(receipt2["admitted_for_hosted_execution"])
            self.assertEqual(receipt2["tracks"], ["t05"])

    def test_sha256_mismatch_and_malformed_hex_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / "manifest.json"
            _write_json(manifest_path, _valid_manifest())

            # SHA-256 mismatch
            out1 = tmp_path / "mismatch"
            stdout_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf):
                rc = runner.main(
                    [
                        "check-manifest",
                        "--manifest",
                        str(manifest_path),
                        "--expected-sha256",
                        "0" * 64,
                        "--output-dir",
                        str(out1),
                    ]
                )
            self.assertEqual(rc, 1)
            receipt1 = json.loads(
                (out1 / runner.MANIFEST_RECEIPT_FILENAME).read_text(encoding="utf-8")
            )
            self.assertFalse(receipt1["admitted_for_hosted_execution"])
            self.assertFalse(receipt1["sha256_verified"])
            self.assertTrue(any("SHA-256 mismatch" in v for v in receipt1["violations"]))

            # Malformed hex
            out2 = tmp_path / "bad_hex"
            receipt2 = runner.run_check_manifest(manifest_path, "not-valid-hex", out2)
            self.assertFalse(receipt2["admitted_for_hosted_execution"])
            self.assertTrue(any("64-character hexadecimal" in v for v in receipt2["violations"]))

    def test_missing_manifest_nonfinite_json_and_non_object_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # Missing file
            r_missing = runner.run_check_manifest(
                tmp_path / "absent.json", "a" * 64, tmp_path / "o1"
            )
            self.assertFalse(r_missing["admitted_for_hosted_execution"])
            self.assertIsNone(r_missing["actual_sha256"])

            # Non-finite JSON
            nan_path = tmp_path / "nan.json"
            raw_nan = b'{"score": Infinity}\n'
            nan_path.write_bytes(raw_nan)
            r_nan = runner.run_check_manifest(
                nan_path, hashlib.sha256(raw_nan).hexdigest(), tmp_path / "o2"
            )
            self.assertFalse(r_nan["admitted_for_hosted_execution"])
            self.assertFalse(r_nan["strict_json_verified"])
            self.assertTrue(any("Infinity" in v for v in r_nan["violations"]))

            # Non-object JSON root
            arr_path = tmp_path / "array.json"
            digest_arr = _write_json(arr_path, ["t05"])
            r_arr = runner.run_check_manifest(arr_path, digest_arr, tmp_path / "o3")
            self.assertFalse(r_arr["admitted_for_hosted_execution"])
            self.assertTrue(any("root must be an object" in v for v in r_arr["violations"]))

            # Existing receipt refused
            with self.assertRaises(FileExistsError):
                runner.run_check_manifest(arr_path, digest_arr, tmp_path / "o3")

    def test_private_clinical_narratives_and_restricted_human_data_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            payload = _valid_manifest()
            payload["access_tier"] = "restricted"
            payload["public_only"] = False
            payload["contains_private_clinical_narratives"] = True
            payload["contains_patient_level_records"] = True
            payload["contains_restricted_human_data"] = True
            payload["promotes_t05_results"] = True
            payload["notes"] = "Includes private clinical narrative and dbGaP_controlled notes"
            manifest_path = tmp_path / "private.json"
            digest = _write_json(manifest_path, payload)

            receipt = runner.run_check_manifest(manifest_path, digest, tmp_path / "out")
            self.assertFalse(receipt["admitted_for_hosted_execution"])
            joined = " | ".join(receipt["violations"])
            self.assertIn("access_tier", joined)
            self.assertIn("public_only", joined)
            self.assertIn("contains_private_clinical_narratives", joined)
            self.assertIn("contains_patient_level_records", joined)
            self.assertIn("contains_restricted_human_data", joined)
            self.assertIn("private clinical narrative", joined)
            self.assertIn("dbgap_controlled", joined)
            self.assertIn("promotion flag violation", joined.lower())

    def test_missing_license_provenance_sources_and_invalid_track_scope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # Invalid tracks, bad top-level license/provenance, malformed sources
            payload: dict[str, object] = {
                "tracks": ["t05", "t02"],
                "access_tier": "public",
                "public_only": True,
                "contains_private_clinical_narratives": False,
                "contains_patient_level_records": False,
                "contains_restricted_human_data": False,
                "license": "Proprietary",
                "provenance": {},
                "sources": [
                    "not-a-dict",
                    {
                        "source_id": "",
                        "license": 123,
                        "provenance": 456,
                        "access_tier": "private",
                    },
                ],
            }
            p1 = tmp_path / "bad_meta.json"
            d1 = _write_json(p1, payload)
            r1 = runner.run_check_manifest(p1, d1, tmp_path / "o1")
            self.assertFalse(r1["admitted_for_hosted_execution"])
            joined1 = " | ".join(r1["violations"])
            self.assertIn("Invalid track scope", joined1)
            self.assertIn("Top-level license", joined1)
            self.assertIn("Top-level provenance", joined1)
            self.assertIn("sources[0] must be a JSON object", joined1)
            self.assertIn("sources[1].source_id", joined1)
            self.assertIn("sources[1].license", joined1)
            self.assertIn("sources[1].provenance", joined1)
            self.assertIn("sources[1].access_tier", joined1)

            # Missing track/tracks and empty sources list
            payload2 = _valid_manifest()
            del payload2["tracks"]
            payload2["sources"] = []
            p2 = tmp_path / "no_tracks.json"
            d2 = _write_json(p2, payload2)
            r2 = runner.run_check_manifest(p2, d2, tmp_path / "o2")
            self.assertFalse(r2["admitted_for_hosted_execution"])
            joined2 = " | ".join(r2["violations"])
            self.assertIn("declare track or tracks", joined2)
            self.assertIn("sources must be a non-empty JSON array", joined2)

            # Empty tracks array
            payload3 = _valid_manifest()
            payload3["tracks"] = []
            p3 = tmp_path / "empty_tracks.json"
            d3 = _write_json(p3, payload3)
            r3 = runner.run_check_manifest(p3, d3, tmp_path / "o3")
            self.assertFalse(r3["admitted_for_hosted_execution"])
            self.assertTrue(
                any("tracks must be a non-empty JSON array" in v for v in r3["violations"])
            )

            # String provenance on top-level
            payload4 = _valid_manifest()
            payload4["provenance"] = "Curated public release"
            p4 = tmp_path / "str_prov.json"
            d4 = _write_json(p4, payload4)
            r4 = runner.run_check_manifest(p4, d4, tmp_path / "o4")
            self.assertTrue(r4["admitted_for_hosted_execution"])


if __name__ == "__main__":
    unittest.main()
