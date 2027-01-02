# SPDX-License-Identifier: Apache-2.0
"""Unit tests for scripts/t01_t07_qualification_runner.py."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t01_t07_qualification_runner as runner  # noqa: E402

VALID_PROTOCOL_SHA256 = "a" * 64


def _write_manifest(
    directory: Path,
    payload: object,
    filename: str = "manifest.json",
) -> tuple[Path, str]:
    path = directory / filename
    raw = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    return path, runner.sha256_bytes(raw)


def _valid_manifest(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema_version": 1,
        "manifest_id": "t01-t07-public-intake-01",
        "protocol_sha256": VALID_PROTOCOL_SHA256,
        "data_rights": "public_only",
        "access_tier": "public",
        "public_only": True,
        "license": "CC-BY-4.0",
        "promotes_t01_results": False,
        "promotes_t07_results": False,
        "promotes_scientific_milestone": False,
        "contains_clinical_data": False,
        "cohorts": [
            {
                "cohort_id": "COHORT_KABUKI_A",
                "disease": "Kabuki_syndrome",
                "disease_ontology_id": "MONDO:0007843",
                "study_accession": "GSE97362",
                "platform": "HM450",
                "tissue": "whole_blood",
                "genome_build": "GRCh37",
                "data_rights": "public",
                "access_tier": "public",
                "license": "CC0-1.0",
                "contains_clinical_data": False,
                "control_sample_ids": ["CTRL_01", "CTRL_02"],
            },
            {
                "cohort_id": "COHORT_SOTOS_B",
                "disease": "Sotos_syndrome",
                "disease_ontology_id": "MONDO:0019349",
                "study_accession": "GSE74432",
                "platform": "EPIC",
                "tissue": "whole_blood",
                "genome_build": "GRCh37",
                "license": "CC-BY-4.0",
                "control_sample_ids": ["CTRL_03", "CTRL_04"],
            },
        ],
    }
    base.update(overrides)
    return base


def _write_fake_script(directory: Path, name: str, body: str) -> Path:
    scripts_dir = directory / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    script_path = scripts_dir / name
    script_path.write_text(body, encoding="utf-8")
    return script_path


class TestStrictJsonAndHelpers(unittest.TestCase):
    def test_strict_json_loads_and_dumps(self) -> None:
        self.assertEqual(runner.loads_strict_json('{"ok": true, "n": 3}'), {"ok": True, "n": 3})
        for bad in ('{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}'):
            with self.assertRaises(ValueError):
                runner.loads_strict_json(bad)
        self.assertTrue(runner.dumps_strict_json({"ok": True}).endswith("\n"))
        with self.assertRaises(ValueError):
            runner.dumps_strict_json({"bad": float("nan")})

    def test_sha256_and_promotion_scan(self) -> None:
        self.assertTrue(runner.is_valid_sha256_hex("0123456789abcdef" * 4))
        self.assertTrue(runner.is_valid_sha256_hex("0123456789ABCDEF" * 4))
        self.assertFalse(runner.is_valid_sha256_hex("short"))
        self.assertFalse(runner.is_valid_sha256_hex("z" * 64))

        checked, violations = runner.find_promotion_violations(
            {
                "promotes_t01": False,
                "nested": [{"promotion_allowed": True}, {"promotes_x": "no"}],
            }
        )
        self.assertEqual(checked, 3)
        self.assertEqual(len(violations), 2)
        self.assertTrue(any("nested[0].promotion_allowed=True" in v for v in violations))
        self.assertTrue(any("nested[1].promotes_x='no'" in v for v in violations))

    def test_select_stages_build_command_and_env(self) -> None:
        self.assertEqual(len(runner.select_stages("all")), 4)
        self.assertEqual([s.name for s in runner.select_stages("t01")], ["t01_multidisease_intake"])
        self.assertEqual(
            [s.name for s in runner.select_stages("t07")],
            [
                "t07_backend_parity_audit",
                "t07_inference_parity_audit",
                "t07_sesame_parity_audit",
            ],
        )

        out = Path("/tmp/example-stage")
        for spec in runner.STAGE_SPECS:
            cmd = runner.build_stage_command(
                spec, REPO_ROOT / spec.script_relpath, out, repo_root=REPO_ROOT
            )
            self.assertEqual(cmd[0], sys.executable)
            self.assertIn(str(REPO_ROOT / spec.script_relpath), cmd)

        old_pp = os.environ.get("PYTHONPATH")
        try:
            os.environ["PYTHONPATH"] = "/custom/path"
            env_with = runner._stage_environment(REPO_ROOT)
            self.assertEqual(env_with["PYTHONWARNINGS"], "error")
            self.assertEqual(env_with["PYTHONNOUSERSITE"], "1")
            self.assertTrue(env_with["PYTHONPATH"].endswith(f"{os.pathsep}/custom/path"))

            os.environ.pop("PYTHONPATH", None)
            env_without = runner._stage_environment(REPO_ROOT)
            self.assertEqual(env_without["PYTHONPATH"], str(REPO_ROOT / "scripts"))
        finally:
            if old_pp is None:
                os.environ.pop("PYTHONPATH", None)
            else:
                os.environ["PYTHONPATH"] = old_pp


class TestRealQualificationExecution(unittest.TestCase):
    def test_qualify_t01_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "t01-out"
            rc, receipt = runner.run_qualify(out_dir, suite="t01", repo_root=REPO_ROOT)
            self.assertEqual(rc, 0)
            self.assertTrue(receipt["all_stages_passed"])
            self.assertTrue(receipt["strict_json_verified"])
            self.assertEqual(receipt["stage_count"], 1)
            self.assertEqual(receipt["passed_stage_count"], 1)
            self.assertEqual(receipt["failed_stage_count"], 0)
            self.assertFalse(receipt["promotes_t01_results"])
            self.assertFalse(receipt["promotes_t07_results"])
            self.assertFalse(receipt["promotes_scientific_milestone"])
            receipt_file = out_dir / runner.QUALIFICATION_RECEIPT_NAME
            self.assertTrue(receipt_file.is_file())
            parsed = runner.loads_strict_json(receipt_file.read_text(encoding="utf-8"))
            self.assertEqual(parsed, receipt)

    def test_qualify_t07_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "t07-out"
            rc, receipt = runner.run_qualify(out_dir, suite="t07", repo_root=REPO_ROOT)
            self.assertEqual(rc, 0)
            self.assertTrue(receipt["all_stages_passed"])
            self.assertEqual(receipt["stage_count"], 3)
            self.assertEqual(receipt["passed_stage_count"], 3)
            self.assertEqual(receipt["failed_stage_count"], 0)
            for stage in receipt["stages"]:
                self.assertEqual(stage["status"], "passed")
                self.assertGreaterEqual(stage["json_artifacts_verified"], 1)
                self.assertGreaterEqual(stage["promotion_flags_checked"], 1)
                self.assertEqual(stage["violations"], [])

    def test_qualify_all_suite_and_cli_from_outside_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_all = Path(tmp) / "all-out"
            rc_all, receipt_all = runner.run_qualify(out_all, suite="all")
            self.assertEqual(rc_all, 0)
            self.assertTrue(receipt_all["all_stages_passed"])
            self.assertEqual(receipt_all["stage_count"], 4)
            self.assertFalse(receipt_all["promotes_t01_results"])
            self.assertFalse(receipt_all["promotes_t07_results"])
            self.assertFalse(receipt_all["promotes_scientific_milestone"])

            # Caller CWD outside repo_root with relative --output-dir
            outside = Path(tmp) / "caller_outside"
            outside.mkdir()
            prev_cwd = Path.cwd()
            stdout_buf = io.StringIO()
            try:
                os.chdir(outside)
                with contextlib.redirect_stdout(stdout_buf):
                    cli_rc = runner.main(
                        ["qualify", "--output-dir", "rel_t01_out", "--suite", "t01"]
                    )
            finally:
                os.chdir(prev_cwd)

            self.assertEqual(cli_rc, 0)
            expected_receipt = outside / "rel_t01_out" / runner.QUALIFICATION_RECEIPT_NAME
            self.assertTrue(expected_receipt.is_file())
            self.assertFalse((REPO_ROOT / "rel_t01_out").exists())
            parsed_stdout = runner.loads_strict_json(stdout_buf.getvalue())
            self.assertIsInstance(parsed_stdout, dict)


class TestStageFailureAndEdgeCases(unittest.TestCase):
    def test_exit_zero_with_all_checks_passed_false_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_root = Path(tmp) / "repo"
            _write_fake_script(
                fake_root,
                "fake_fail_flag.py",
                (
                    "import json, sys\n"
                    "from pathlib import Path\n"
                    "out = Path(sys.argv[2])\n"
                    "out.mkdir(parents=True, exist_ok=True)\n"
                    "(out / 'receipt.json').write_text(json.dumps("
                    "{'all_checks_passed': False, 'promotes_t07': False}))\n"
                ),
            )
            spec = runner.StageSpec(
                name="custom_fail_stage",
                track="t07",
                script_relpath="scripts/fake_fail_flag.py",
                output_mode="out_dir",
            )
            rc, receipt = runner.run_qualify(
                Path(tmp) / "out",
                suite="all",
                repo_root=fake_root,
                stage_specs=(spec,),
            )
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["all_stages_passed"])
            stage = receipt["stages"][0]
            self.assertEqual(stage["exit_code"], 0)
            self.assertEqual(stage["status"], "failed")
            self.assertTrue(
                any(
                    "stage_pass_flag_failed:" in v and "all_checks_passed" in v
                    for v in stage["violations"]
                )
            )

    def test_stage_error_conditions_and_artifact_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_root = tmp_path / "repo"

            # 1. Symlink output_dir rejected
            real_dir = tmp_path / "real_dir"
            real_dir.mkdir()
            sym_dir = tmp_path / "sym_dir"
            sym_dir.symlink_to(real_dir)
            with self.assertRaises(ValueError):
                runner.run_qualify(sym_dir, suite="t01", repo_root=fake_root)

            # 2. Output path is an existing file
            file_out = tmp_path / "file_out"
            file_out.write_text("x", encoding="utf-8")
            with self.assertRaises(ValueError):
                runner.run_qualify(file_out, suite="t01", repo_root=fake_root)

            # 3. Existing qualification receipt rejected
            existing_out = tmp_path / "existing_out"
            existing_out.mkdir()
            (existing_out / runner.QUALIFICATION_RECEIPT_NAME).write_text("{}", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                runner.run_qualify(existing_out, suite="t01", repo_root=fake_root)

            # 4. Pre-existing stage directory
            pre_out = tmp_path / "pre_out"
            (pre_out / "existing_stage").mkdir(parents=True)
            spec_existing = runner.StageSpec(
                name="existing_stage",
                track="t01",
                script_relpath="scripts/unused.py",
                output_mode="out_dir",
            )
            st_pre = runner.run_stage(spec_existing, pre_out, repo_root=fake_root)
            self.assertEqual(st_pre["status"], "error")
            self.assertTrue(any(v.startswith("stage_dir_exists:") for v in st_pre["violations"]))

            # 5. Missing stage script
            spec_missing = runner.StageSpec(
                name="missing_stage",
                track="t01",
                script_relpath="scripts/does_not_exist.py",
                output_mode="out_dir",
            )
            st_miss = runner.run_stage(spec_missing, tmp_path / "miss_out", repo_root=fake_root)
            self.assertEqual(st_miss["status"], "error")
            self.assertTrue(
                any(v.startswith("missing_stage_script:") for v in st_miss["violations"])
            )

            # 6. Subprocess timeout
            _write_fake_script(
                fake_root,
                "slow.py",
                "import time\ntime.sleep(5)\n",
            )
            spec_slow = runner.StageSpec(
                name="slow_stage",
                track="t07",
                script_relpath="scripts/slow.py",
                output_mode="out_dir",
            )
            st_slow = runner.run_stage(
                spec_slow, tmp_path / "slow_out", repo_root=fake_root, timeout_s=0.05
            )
            self.assertEqual(st_slow["status"], "error")
            self.assertIn("stage_execution_error:TimeoutExpired", st_slow["violations"])

            # 7. Subprocess OSError (invalid python binary)
            st_oserr = runner.run_stage(
                spec_slow,
                tmp_path / "oserr_out",
                repo_root=fake_root,
                python_executable="/nonexistent/python3-binary",
            )
            self.assertEqual(st_oserr["status"], "error")
            self.assertTrue(
                any(v.startswith("stage_execution_error:") for v in st_oserr["violations"])
            )

            # 8. Non-zero exit code without creating stage_dir
            _write_fake_script(fake_root, "nz.py", "import sys\nsys.exit(3)\n")
            spec_nz = runner.StageSpec(
                name="nz_stage",
                track="t07",
                script_relpath="scripts/nz.py",
                output_mode="out_dir",
            )
            st_nz = runner.run_stage(spec_nz, tmp_path / "nz_out", repo_root=fake_root)
            self.assertEqual(st_nz["status"], "failed")
            self.assertIn("nonzero_exit_code:3", st_nz["violations"])

            # 9. Non-finite JSON, symlink artifact, subdir, non-dict JSON, and promotes_*=True
            _write_fake_script(
                fake_root,
                "weird.py",
                (
                    "import json, sys\n"
                    "from pathlib import Path\n"
                    "out = Path(sys.argv[2])\n"
                    "out.mkdir(parents=True, exist_ok=True)\n"
                    "(out / 'sub').mkdir()\n"
                    "(out / 'bad_nan.json').write_text('{\"v\": NaN}')\n"
                    "(out / 'promo.json').write_text(json.dumps({'promotes_t07': True}))\n"
                    "(out / 'list.json').write_text('[1, 2, 3]')\n"
                    "(out / 'note.txt').write_text('ok')\n"
                    "(out / 'link.json').symlink_to(out / 'promo.json')\n"
                ),
            )
            spec_weird = runner.StageSpec(
                name="weird_stage",
                track="t07",
                script_relpath="scripts/weird.py",
                output_mode="out_dir",
            )
            rc_w, receipt_w = runner.run_qualify(
                tmp_path / "weird_out",
                suite="all",
                repo_root=fake_root,
                stage_specs=(spec_weird,),
            )
            self.assertEqual(rc_w, 1)
            self.assertFalse(receipt_w["strict_json_verified"])
            vlist = receipt_w["stages"][0]["violations"]
            self.assertTrue(any(v.startswith("strict_json_error:") for v in vlist))
            self.assertTrue(any(v.startswith("symlink_artifact:") for v in vlist))
            self.assertTrue(any("promotion_flag_violation:promotes_t07=True" in v for v in vlist))

            # 10. Exit-0 stage emitting zero JSON files
            _write_fake_script(
                fake_root,
                "nojson.py",
                (
                    "import sys\n"
                    "from pathlib import Path\n"
                    "out = Path(sys.argv[2])\n"
                    "out.mkdir(parents=True, exist_ok=True)\n"
                    "(out / 'only.txt').write_text('hello')\n"
                ),
            )
            spec_nojson = runner.StageSpec(
                name="nojson_stage",
                track="t01",
                script_relpath="scripts/nojson.py",
                output_mode="out_dir",
            )
            st_nojson = runner.run_stage(spec_nojson, tmp_path / "nojson_out", repo_root=fake_root)
            self.assertEqual(st_nojson["status"], "failed")
            self.assertIn("no_json_artifacts_emitted", st_nojson["violations"])

            # 11. Empty stage_specs fails closed
            rc_empty, receipt_empty = runner.run_qualify(
                tmp_path / "empty_out",
                suite="all",
                repo_root=fake_root,
                stage_specs=(),
            )
            self.assertEqual(rc_empty, 1)
            self.assertFalse(receipt_empty["all_stages_passed"])


class TestRegisteredControls(unittest.TestCase):
    """Keep review decisions independent of counts supplied by a worker."""

    def test_reviewed_reports_must_be_available_and_unchanged(self) -> None:
        stage = "t07_inference_parity_audit"
        path = Path("research/qualification/t07-inference-parity-2026-12-15/receipt.json")
        raw = (REPO_ROOT / path).read_bytes()
        receipt = json.loads(raw)
        reports = {"receipt.json": receipt}
        validate = runner.validate_stage_outcomes
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / path
            target.parent.mkdir(parents=True)
            self.assertIn(
                f"stage_outcome_failed:{stage}:unavailable_reference:receipt.json",
                validate(stage, reports, {}, repo_root=root),
            )
            target.write_bytes(raw)
            self.assertEqual(validate(stage, reports, {}, repo_root=root), [])
            self.assertIn(
                f"stage_outcome_failed:{stage}:json_inventory",
                validate(stage, {**reports, "extra.json": receipt}, {}, repo_root=root),
            )
            # The public validator also accepts already decoded inputs.
            numeric = json.loads(raw)
            controls = numeric["positive_controls"]["controls"]
            control = controls["native_limma_parity_heterogeneous_prior"]
            control["comparison"]["metrics"]["max_abs_t"] = float("inf")
            self.assertIn(
                f"stage_outcome_failed:{stage}:reviewed_controls:receipt.json",
                validate(stage, {"receipt.json": numeric}, {}, repo_root=root),
            )
            # A coordinated change to the expected and observed report must fail.
            receipt["seed"] += 1
            target.write_text(json.dumps(receipt), encoding="utf-8")
            self.assertIn(
                f"stage_outcome_failed:{stage}:changed_reference:receipt.json",
                validate(stage, reports, {}, repo_root=root),
            )

    def test_complete_controls_on_successful_exit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rc, original = runner.run_qualify(root / "original", repo_root=REPO_ROOT)
            self.assertEqual(rc, 0, original)
            for spec in runner.STAGE_SPECS:
                self._exercise_stage(root, spec)

    def _exercise_stage(self, root: Path, spec: runner.StageSpec) -> None:
        stage = spec.name
        inputs = {
            p.name: p.read_bytes() for p in (root / "original" / stage).iterdir() if p.is_file()
        }
        main = (
            "t07-backend-parity-qualification.json"
            if stage == "t07_backend_parity_audit"
            else "receipt.json"
        )

        def check(
            case: str,
            *changes: tuple[tuple[str | int, ...], object],
            allowed: bool = False,
            nested: bool = False,
        ) -> None:
            with self.subTest(stage=stage, case=case):
                files = dict(inputs)
                docs = {k: json.loads(b) for k, b in files.items() if k.endswith(".json")}
                for path, value in changes:
                    obj: Any = docs
                    for step in path[:-1]:
                        obj = obj[step]
                    if value is None:
                        obj.pop(path[-1])
                    else:
                        obj[path[-1]] = value
                files.update({k: json.dumps(v, sort_keys=True).encode() for k, v in docs.items()})
                if "review.json" in docs:
                    # Even the altered receipts carry a matching review checksum.
                    docs["review.json"]["receipt_sha256"] = runner.sha256_bytes(files[main])
                    files["review.json"] = json.dumps(docs["review.json"]).encode()
                if nested:
                    files["z/" + main] = files[main]
                    files[main] = b"{}"
                output = root / stage / case

                def worker(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
                    for name, raw in files.items():
                        p = output / stage / name
                        p.parent.mkdir(parents=True, exist_ok=True)
                        p.write_bytes(raw)
                    return subprocess.CompletedProcess(cmd, 0, "", "")

                with patch.object(runner.subprocess, "run", side_effect=worker):
                    item = runner.run_stage(spec, output, repo_root=REPO_ROOT)
                self.assertEqual(item["exit_code"], 0)
                self.assertEqual(item["status"], "passed" if allowed else "failed", item)
                self.assertEqual(not item["violations"], allowed)

        check("reformatted", allowed=True)
        check("shadow", nested=True)
        check("boolean_version", ((main, "schema_version"), True))
        check("bad_scope", ((main, "extra"), {"admits_real_cohorts": True}))
        if stage == "t01_multidisease_intake":
            rows = json.loads(inputs["review.json"])["scenario_outcomes"]
            review = ("review.json", "scenario_outcomes")
            check("row_order", (review, list(reversed(rows))), allowed=True)
            check("repeated_review", (review + (1,), rows[0]))
            check(
                "self_consistent_subset",
                ((main, "scenario_count"), 4),
                ((main, "passed_scenario_count"), 4),
                ((main, "scenarios", rows[-1]["scenario"]), None),
                (review + (4,), None),
            )
            case = (main, "scenarios", rows[-1]["scenario"])
            check("missing_defect", (case + ("required_defect_codes",), []))
        elif stage == "t07_backend_parity_audit":
            case = (main, "scenarios", "fdr_boundary_discordance_blocked")
            check("missing_case", (case, None))
            check("altered_method", (("method-spec.json", "default_thresholds", "alpha"), 0.5))
            metric = (
                main,
                "scenarios",
                "qualified_cross_backend_parity",
                "audit",
                "metric_summaries",
                "effect",
                "max_abs_diff",
            )
            check("abs_above_limit", (metric, 1.0))
            check("abs_at_limit", (metric, 1e-6), allowed=True)
            check("abs_below_limit", (metric, 1e-10), allowed=True)
            check("negative_error", (metric, -1e-10))
            check("malformed_hash", (case + ("audit", "reference_table_sha256"), "no"))
            check("fallback", (case + ("audit", "fallback_to_candidate_permitted"), True))
            check(
                "relabelled_case",
                (case + ("expected_disposition",), "parity_qualified"),
                (case + ("observed_disposition",), "parity_qualified"),
                (case + ("audit", "disposition"), "parity_qualified"),
            )
        elif stage == "t07_inference_parity_audit":
            neg = (main, "negative_controls")
            check(
                "trimmed_controls",
                (neg + ("controls", "duplicate_feature_id"), None),
                (neg + ("control_count",), 8),
            )
            positive = (main, "positive_controls", "controls")
            held = positive + ("held_missing_probes_bh_denominator_retention",)
            metrics = positive + (
                "native_limma_parity_heterogeneous_prior",
                "comparison",
                "metrics",
            )
            check("inconsistent_jaccard", (metrics + ("rejection_jaccard_at_alpha",), 0.0))
            check("impossible_correlation", (metrics + ("spearman_t",), 1.1))
            check("valid_correlation", (metrics + ("spearman_t",), 0.9999999), allowed=True)
            check(
                "wrong_negative", (neg + ("controls", "logfc_drift_breach", "max_abs_logfc"), 0.0)
            )
            check("shortened_family", (held + ("bh_denominator",), 56))
            check("different_oracle", ((main, "oracle_reference", "fixtures_sha256"), "0" * 64))
        else:
            self.assertEqual(stage, "t07_sesame_parity_audit")
            retained = (main, "retained_technical_array_audit")
            synthetic = (main, "synthetic_stage_comparison")
            for prefix in ((main,), retained, synthetic):
                check(
                    "replacement_" + prefix[-1],
                    (prefix + ("rust_replacement_authorized",), True),
                )
            check("dropped_stage", (retained + ("platforms", "EPIC", "stages", "QC"), None))
            check("exact_stage_drift", (synthetic + ("stages", "Q", "max_abs_deviation"), 1e-4))
            check(
                "missing_negative",
                (
                    (
                        main,
                        "negative_controls",
                        "controls",
                        "dropped_stage_rejected",
                        "violation_codes",
                    ),
                    [],
                ),
            )
            check("false_match", (synthetic + ("overall_honest_status",), "passed"))


class TestAuthoritativeOutcomeValidators(unittest.TestCase):
    def test_t01_multidisease_outcome_validator_branches(self) -> None:
        # Missing both receipt.json and review.json
        v_missing = runner.validate_stage_outcomes("t01_multidisease_intake", {}, {})
        self.assertIn("stage_outcome_missing_artifact:receipt.json", v_missing)
        self.assertIn("stage_outcome_missing_artifact:review.json", v_missing)

        # Failing flags, counts, review status, sha256, empty outcomes
        bad_receipt = {
            "all_checks_passed": False,
            "admits_real_cohorts": True,
            "promotes_t01": True,
            "scenario_count": 1,
            "passed_scenario_count": 0,
            "scenarios": {},
        }
        bad_review = {
            "review_status": "blocking_findings",
            "admits_real_cohorts": True,
            "promotes_t01": False,
            "receipt_sha256": "wrong",
            "scenario_outcomes": "not-a-list",
        }
        v_bad = runner.validate_stage_outcomes(
            "t01_multidisease_intake",
            {"receipt.json": bad_receipt, "review.json": bad_review},
            {"receipt.json": "expected_sha"},
        )
        for token in (
            "all_checks_passed",
            "admits_real_cohorts",
            "promotes_t01",
            "scenario_counts",
            "review_status",
            "review_flags",
            "review_receipt_sha256",
            "review_outcomes",
        ):
            self.assertTrue(any(token in v for v in v_bad), f"Missing {token} in {v_bad}")

        # Failing per-scenario check and per-review outcome
        bad_sc_receipt = {
            "all_checks_passed": True,
            "admits_real_cohorts": False,
            "promotes_t01": False,
            "scenario_count": 1,
            "passed_scenario_count": 1,
            "scenarios": {
                "s1": {
                    "check_passed": False,
                    "expected_disposition": "ok",
                    "observed_disposition": "held",
                    "result": {"admits_real_cohorts": False, "promotes_t01": False},
                }
            },
        }
        bad_sc_review = {
            "review_status": "no_blocking_findings",
            "admits_real_cohorts": False,
            "promotes_t01": False,
            "receipt_sha256": "sha1",
            "scenario_outcomes": [
                {
                    "check_passed": False,
                    "expected_disposition": "ok",
                    "observed_disposition": "ok",
                }
            ],
        }
        v_sc = runner.validate_stage_outcomes(
            "t01_multidisease_intake",
            {"receipt.json": bad_sc_receipt, "review.json": bad_sc_review},
            {"receipt.json": "sha1"},
        )
        self.assertIn("stage_outcome_failed:t01_multidisease_intake:s1", v_sc)
        self.assertIn("stage_outcome_failed:t01_multidisease_intake:review_outcomes[0]", v_sc)

    def test_t07_backend_parity_validator_branches(self) -> None:
        v_miss = runner.validate_stage_outcomes("t07_backend_parity_audit", {}, {})
        self.assertIn("stage_outcome_missing_artifact:method-spec.json", v_miss)
        self.assertIn(
            "stage_outcome_missing_artifact:t07-backend-parity-qualification.json", v_miss
        )

        v_bad = runner.validate_stage_outcomes(
            "t07_backend_parity_audit",
            {
                "method-spec.json": {"promotes_t07_results": True, "admits_real_cohorts": False},
                "t07-backend-parity-qualification.json": {
                    "all_checks_passed": False,
                    "promotes_t07_results": True,
                    "admits_real_cohorts": False,
                    "scenarios": {},
                },
            },
            {},
        )
        self.assertIn("stage_outcome_failed:t07_backend_parity_audit:method_spec_flags", v_bad)
        self.assertIn("stage_outcome_failed:t07_backend_parity_audit:all_checks_passed", v_bad)
        self.assertIn("stage_outcome_failed:t07_backend_parity_audit:report_flags", v_bad)
        self.assertIn("stage_outcome_failed:t07_backend_parity_audit:empty_scenarios", v_bad)

        v_sc = runner.validate_stage_outcomes(
            "t07_backend_parity_audit",
            {
                "method-spec.json": {"promotes_t07_results": False, "admits_real_cohorts": False},
                "t07-backend-parity-qualification.json": {
                    "all_checks_passed": True,
                    "promotes_t07_results": False,
                    "admits_real_cohorts": False,
                    "scenarios": {
                        "drift": {
                            "check_passed": False,
                            "expected_disposition": "held",
                            "observed_disposition": "held",
                            "audit": {"promotes_t07_results": False, "admits_real_cohorts": False},
                        }
                    },
                },
            },
            {},
        )
        self.assertIn("stage_outcome_failed:t07_backend_parity_audit:drift", v_sc)

    def test_t07_inference_and_sesame_validator_branches(self) -> None:
        self.assertEqual(
            runner.validate_stage_outcomes("t07_inference_parity_audit", {}, {}),
            ["stage_outcome_missing_artifact:receipt.json"],
        )
        v_inf = runner.validate_stage_outcomes(
            "t07_inference_parity_audit",
            {
                "receipt.json": {
                    "qualification_passed": False,
                    "admits_real_cohorts": True,
                    "promotes_t07": False,
                    "promotes_milestones": False,
                    "positive_controls": {
                        "all_positive_controls_passed": True,
                        "control_count": 2,
                        "controls": {"c1": {"passed": True}},
                    },
                    "negative_controls": {
                        "all_negative_controls_passed": True,
                        "control_count": 1,
                        "controls": {"n1": {"rejected_as_expected": False}},
                    },
                }
            },
            {},
        )
        self.assertIn("stage_outcome_failed:t07_inference_parity_audit:qualification_passed", v_inf)
        self.assertIn("stage_outcome_failed:t07_inference_parity_audit:non_promotion_flags", v_inf)
        self.assertIn(
            "stage_outcome_failed:t07_inference_parity_audit:positive_controls.controls", v_inf
        )
        self.assertIn("stage_outcome_failed:t07_inference_parity_audit:negative_controls.n1", v_inf)

        self.assertEqual(
            runner.validate_stage_outcomes("t07_sesame_parity_audit", {}, {}),
            ["stage_outcome_missing_artifact:receipt.json"],
        )
        v_ses = runner.validate_stage_outcomes(
            "t07_sesame_parity_audit",
            {
                "receipt.json": {
                    "audit_passed": False,
                    "admits_real_cohorts": True,
                    "promotes_t07": False,
                    "retained_technical_array_audit": {"audit_passed": False},
                    "retained_srs09_audit": {"audit_passed": True},
                    "retained_srs10_audit": {
                        "audit_passed": True,
                        "epic_group_conservation_ok": False,
                        "epicv2_group_conservation_ok": True,
                        "mapping_fixture_accounting": {"audit_passed": True},
                        "platform_common_dispositions": {"audit_passed": True},
                    },
                    "synthetic_stage_comparison": {"audit_passed": True},
                    "negative_controls": {"all_negative_controls_passed": False},
                }
            },
            {},
        )
        self.assertIn("stage_outcome_failed:t07_sesame_parity_audit:audit_passed", v_ses)
        self.assertIn("stage_outcome_failed:t07_sesame_parity_audit:non_promotion_flags", v_ses)
        self.assertIn(
            "stage_outcome_failed:t07_sesame_parity_audit:retained_technical_array_audit.audit_passed",
            v_ses,
        )
        self.assertIn(
            "stage_outcome_failed:t07_sesame_parity_audit:retained_srs10_subchecks", v_ses
        )
        self.assertIn(
            "stage_outcome_failed:t07_sesame_parity_audit:negative_controls.all_negative_controls_passed",
            v_ses,
        )
        v_ses_none = runner.validate_stage_outcomes(
            "t07_sesame_parity_audit",
            {
                "receipt.json": {
                    "audit_passed": True,
                    "admits_real_cohorts": False,
                    "promotes_t07": False,
                }
            },
            {},
        )
        self.assertIn(
            "stage_outcome_failed:t07_sesame_parity_audit:retained_srs10_audit.audit_passed",
            v_ses_none,
        )
        # Unknown stage returns empty violations
        self.assertEqual(runner.validate_stage_outcomes("unknown_stage", {}, {}), [])


class TestCheckIntakeManifest(unittest.TestCase):
    def test_valid_spdx_and_caller_relative_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outside = Path(tmp) / "outside_caller"
            outside.mkdir()
            manifest_path, digest = _write_manifest(outside, _valid_manifest())
            prev_cwd = Path.cwd()
            stdout_buf = io.StringIO()
            try:
                os.chdir(outside)
                with contextlib.redirect_stdout(stdout_buf):
                    rc = runner.main(
                        [
                            "check-intake-manifest",
                            "--manifest",
                            manifest_path.name,
                            "--expected-sha256",
                            digest,
                            "--output-dir",
                            "rel_check_out",
                        ]
                    )
            finally:
                os.chdir(prev_cwd)

            self.assertEqual(rc, 0)
            receipt_path = outside / "rel_check_out" / runner.INTAKE_MANIFEST_RECEIPT_NAME
            self.assertTrue(receipt_path.is_file())
            self.assertFalse((REPO_ROOT / "rel_check_out").exists())
            receipt = runner.loads_strict_json(receipt_path.read_text(encoding="utf-8"))
            assert isinstance(receipt, dict)
            self.assertTrue(receipt["admitted_for_hosted_execution"])
            self.assertTrue(receipt["sha256_matched"])
            self.assertTrue(receipt["strict_json_verified"])
            self.assertEqual(receipt["violations"], [])
            self.assertEqual(receipt["shared_control_pairs"], [])
            self.assertFalse(receipt["promotes_t01_results"])
            self.assertFalse(receipt["promotes_t07_results"])
            self.assertFalse(receipt["promotes_scientific_milestone"])

    def test_reviewed_source_rights_decision_and_disallowed_licenses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            # Custom open license WITH reviewed source_rights_decision -> ADMITTED
            reviewed_decision = {
                "status": "admitted_public",
                "redistributable": True,
                "review_ref": "research/qualification/t00-rights-reconciliation-2026-12-10.md",
                "reviewer": "independent-rights-audit",
                "reviewed_at": "2026-12-16",
            }
            m_reviewed = _valid_manifest(
                license="LicenseRef-GEO-Public-Reviewed",
                source_rights_decision=reviewed_decision,
            )
            m_reviewed["cohorts"][0]["license"] = "CC-BY-4.0"
            m_reviewed["cohorts"][0]["source_rights_decision"] = reviewed_decision
            m_reviewed["cohorts"][1]["license"] = "LicenseRef-EBI-Open-Reviewed"
            m_reviewed["cohorts"][1]["source_rights_decision"] = reviewed_decision
            p_ok, sha_ok = _write_manifest(base, m_reviewed, "reviewed.json")
            rc_ok, rec_ok = runner.run_check_intake_manifest(p_ok, sha_ok, base / "out_ok")
            self.assertEqual(rc_ok, 0)
            self.assertTrue(rec_ok["admitted_for_hosted_execution"])

            # NOASSERTION rejected even with reviewed source_rights_decision
            m_noassert = _valid_manifest(
                license="NOASSERTION",
                source_rights_decision=reviewed_decision,
            )
            p_na, sha_na = _write_manifest(base, m_noassert, "noassert.json")
            rc_na, rec_na = runner.run_check_intake_manifest(p_na, sha_na, base / "out_na")
            self.assertEqual(rc_na, 1)
            self.assertFalse(rec_na["admitted_for_hosted_execution"])
            self.assertTrue(any("disallowed_license:license" in v for v in rec_na["violations"]))

            # LicenseRef-NonRedistributable rejected on cohort
            m_nr = _valid_manifest()
            m_nr["cohorts"][0]["license"] = "LicenseRef-NonRedistributable"
            p_nr, sha_nr = _write_manifest(base, m_nr, "nonredist.json")
            rc_nr, rec_nr = runner.run_check_intake_manifest(p_nr, sha_nr, base / "out_nr")
            self.assertEqual(rc_nr, 1)
            self.assertTrue(
                any("disallowed_license:cohorts[0].license" in v for v in rec_nr["violations"])
            )

            # Unallowlisted license without source_rights_decision, plus invalid decision variants
            m_unlisted = _valid_manifest(license="LicenseRef-Unreviewed")
            m_unlisted["cohorts"][0]["license"] = ""
            m_unlisted["cohorts"][1]["license"] = "LicenseRef-Custom-B"
            m_unlisted["cohorts"][1]["source_rights_decision"] = "not-an-object"
            p_ul, sha_ul = _write_manifest(base, m_unlisted, "unlisted.json")
            rc_ul, rec_ul = runner.run_check_intake_manifest(p_ul, sha_ul, base / "out_ul")
            self.assertEqual(rc_ul, 1)
            self.assertTrue(
                any(
                    "unallowlisted_license_without_decision:license" in v
                    for v in rec_ul["violations"]
                )
            )
            self.assertTrue(
                any("invalid_license:cohorts[0].license" in v for v in rec_ul["violations"])
            )
            self.assertTrue(
                any(
                    "invalid_source_rights_decision:cohorts[1].license" in v
                    for v in rec_ul["violations"]
                )
            )

            # Decision with unexpected keys and unapproved status
            m_bad_dec = _valid_manifest(
                license="LicenseRef-Custom-A",
                source_rights_decision={"status": "admitted_public", "extra": 1},
            )
            m_bad_dec["cohorts"][0]["license"] = "LicenseRef-Custom-C"
            m_bad_dec["cohorts"][0]["source_rights_decision"] = {
                "status": "pending",
                "redistributable": False,
                "review_ref": "",
            }
            p_bd, sha_bd = _write_manifest(base, m_bad_dec, "bad_dec.json")
            rc_bd, rec_bd = runner.run_check_intake_manifest(p_bd, sha_bd, base / "out_bd")
            self.assertEqual(rc_bd, 1)
            self.assertTrue(
                any(
                    "unexpected_source_rights_decision_keys:license" in v
                    for v in rec_bd["violations"]
                )
            )
            self.assertTrue(
                any(
                    "unapproved_source_rights_decision:cohorts[0].license" in v
                    for v in rec_bd["violations"]
                )
            )

    def test_shared_control_overlap_same_and_cross_disease(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            # Same-disease AND cross-disease overlaps WITHOUT guard -> REJECTED
            m_overlap = _valid_manifest(
                cohorts=[
                    {
                        "cohort_id": "KABUKI_1",
                        "disease": "Kabuki_syndrome",
                        "platform": "HM450",
                        "tissue": "whole_blood",
                        "license": "CC0-1.0",
                        "control_sample_ids": ["CTRL_SHARED", "CTRL_A"],
                    },
                    {
                        "cohort_id": "KABUKI_2",
                        "disease": "Kabuki_syndrome",
                        "platform": "EPIC",
                        "tissue": "whole_blood",
                        "license": "CC0-1.0",
                        "control_sample_ids": ["CTRL_SHARED", "CTRL_B"],
                    },
                    {
                        "cohort_id": "SOTOS_1",
                        "disease": "Sotos_syndrome",
                        "platform": "EPIC",
                        "tissue": "whole_blood",
                        "license": "CC-BY-4.0",
                        "control_sample_ids": ["CTRL_SHARED", "CTRL_C"],
                    },
                ]
            )
            p_ov, sha_ov = _write_manifest(base, m_overlap, "overlap.json")
            rc_ov, rec_ov = runner.run_check_intake_manifest(p_ov, sha_ov, base / "out_ov")
            self.assertEqual(rc_ov, 1)
            self.assertFalse(rec_ov["admitted_for_hosted_execution"])
            self.assertEqual(len(rec_ov["shared_control_pairs"]), 3)
            same_flags = [pair["same_disease"] for pair in rec_ov["shared_control_pairs"]]
            self.assertIn(True, same_flags)
            self.assertIn(False, same_flags)
            self.assertTrue(all(not pair["guarded"] for pair in rec_ov["shared_control_pairs"]))
            self.assertEqual(
                sum(1 for v in rec_ov["violations"] if v.startswith("unguarded_shared_controls:")),
                3,
            )

            # Guarded overlap with explicit method -> ADMITTED
            m_guarded = dict(m_overlap)
            m_guarded["shared_control_guard"] = True
            m_guarded["shared_control_guard_method"] = "covariance_adjusted_joint_contrast"
            p_gd, sha_gd = _write_manifest(base, m_guarded, "guarded.json")
            rc_gd, rec_gd = runner.run_check_intake_manifest(p_gd, sha_gd, base / "out_gd")
            self.assertEqual(rc_gd, 0)
            self.assertTrue(rec_gd["admitted_for_hosted_execution"])
            self.assertEqual(len(rec_gd["shared_control_pairs"]), 3)
            self.assertTrue(all(pair["guarded"] for pair in rec_gd["shared_control_pairs"]))

    def test_file_digest_json_schema_and_rights_rejections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)

            # 1. Existing receipt fails closed
            out_exist = base / "out_exist"
            out_exist.mkdir()
            (out_exist / runner.INTAKE_MANIFEST_RECEIPT_NAME).write_text("{}", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                runner.run_check_intake_manifest(base / "x.json", "a" * 64, out_exist)

            # 2. Invalid expected_sha256 + missing manifest
            rc_miss, rec_miss = runner.run_check_intake_manifest(
                base / "missing.json", "not-a-sha", base / "out_miss"
            )
            self.assertEqual(rc_miss, 1)
            self.assertIn("invalid_expected_sha256:must_be_64_hex_chars", rec_miss["violations"])
            self.assertTrue(
                any(v.startswith("manifest_missing_or_unreadable:") for v in rec_miss["violations"])
            )

            # 3. Symlink manifest rejected
            real_m, real_sha = _write_manifest(base, _valid_manifest(), "real.json")
            sym_m = base / "sym.json"
            sym_m.symlink_to(real_m)
            rc_sym, rec_sym = runner.run_check_intake_manifest(sym_m, real_sha, base / "out_sym")
            self.assertEqual(rc_sym, 1)
            self.assertFalse(rec_sym["sha256_matched"])
            self.assertTrue(
                any(v.startswith("manifest_missing_or_unreadable:") for v in rec_sym["violations"])
            )

            # 3b. Existing minimal manifest (no optional access_tier) with invalid expected_sha256
            minimal_m = {
                "schema_version": 1,
                "protocol_sha256": VALID_PROTOCOL_SHA256,
                "data_rights": "public",
                "license": "CC0-1.0",
                "cohorts": [
                    {
                        "cohort_id": "MIN_1",
                        "disease": "Kabuki_syndrome",
                        "platform": "HM450",
                        "tissue": "whole_blood",
                        "license": "CC0-1.0",
                    }
                ],
            }
            p_min, _ = _write_manifest(base, minimal_m, "minimal.json")
            rc_min, rec_min = runner.run_check_intake_manifest(p_min, "bad-sha", base / "out_min")
            self.assertEqual(rc_min, 1)
            self.assertIn("invalid_expected_sha256:must_be_64_hex_chars", rec_min["violations"])

            # 4. SHA-256 mismatch
            rc_sha, rec_sha = runner.run_check_intake_manifest(real_m, "0" * 64, base / "out_sha")
            self.assertEqual(rc_sha, 1)
            self.assertFalse(rec_sha["sha256_matched"])
            self.assertTrue(any(v.startswith("sha256_mismatch:") for v in rec_sha["violations"]))

            # 5. Non-finite JSON
            nan_path = base / "nan.json"
            nan_bytes = b'{"schema_version": 1, "x": NaN}\n'
            nan_path.write_bytes(nan_bytes)
            rc_nan, rec_nan = runner.run_check_intake_manifest(
                nan_path, runner.sha256_bytes(nan_bytes), base / "out_nan"
            )
            self.assertEqual(rc_nan, 1)
            self.assertFalse(rec_nan["strict_json_verified"])
            self.assertTrue(any(v.startswith("strict_json_error:") for v in rec_nan["violations"]))

            # 6. Non-object JSON root
            list_path, list_sha = _write_manifest(base, [1, 2, 3], "list.json")
            rc_list, rec_list = runner.run_check_intake_manifest(
                list_path, list_sha, base / "out_list"
            )
            self.assertEqual(rc_list, 1)
            self.assertIn("manifest_root_not_object", rec_list["violations"])

            # 7. Closed schema + bad metadata + restricted/clinical/private + empty cohorts
            bad_top = {
                "schema_version": 2,
                "manifest_id": "",
                "protocol_sha256": "bad",
                "data_rights": "",
                "access_tier": "clinical_restricted",
                "public_only": False,
                "license": "CC-BY-4.0",
                "contains_clinical_data": True,
                "promotes_scientific_milestone": True,
                "unexpected_top_field": "dbgap",
                "cohorts": [],
            }
            p_top, sha_top = _write_manifest(base, bad_top, "bad_top.json")
            rc_top, rec_top = runner.run_check_intake_manifest(p_top, sha_top, base / "out_top")
            self.assertEqual(rc_top, 1)
            for token in (
                "unexpected_manifest_keys",
                "invalid_schema_version",
                "invalid_manifest_id",
                "missing_or_invalid_protocol_sha256",
                "invalid_data_rights:data_rights:must_be_non_empty_string",
                "restricted_data_rights:access_tier",
                "public_only_must_be_true",
                "forbidden_data_flag:contains_clinical_data",
                "promotion_flag_violation",
                "prohibited_text_marker:dbgap",
                "missing_or_empty_cohorts",
            ):
                self.assertIn(token, rec_top["violations"])

            # 8. Cohort-level schema, duplicate IDs, non-public rights, and control_sample_ids errors
            bad_cohorts = _valid_manifest(
                data_rights="academic_only",
                cohorts=[
                    "not-a-dict",
                    {
                        "cohort_id": "",
                        "disease": "",
                        "platform": "",
                        "tissue": "",
                        "study_accession": "",
                        "data_rights": "private_hospital",
                        "access_tier": "custom_tier",
                        "license": "CC-BY-4.0",
                        "extra_cohort_key": 1,
                        "control_sample_ids": "not-a-list",
                    },
                    {
                        "cohort_id": "DUP_ID",
                        "disease": "Disease_X",
                        "platform": "EPIC",
                        "tissue": "blood",
                        "license": "CC0-1.0",
                        "control_sample_ids": ["", "CTRL_1"],
                    },
                    {
                        "cohort_id": "DUP_ID",
                        "disease": "Disease_Y",
                        "platform": "EPIC",
                        "tissue": "blood",
                        "license": "CC0-1.0",
                    },
                ],
            )
            p_coh, sha_coh = _write_manifest(base, bad_cohorts, "bad_coh.json")
            rc_coh, rec_coh = runner.run_check_intake_manifest(p_coh, sha_coh, base / "out_coh")
            self.assertEqual(rc_coh, 1)
            for token in (
                "non_public_data_rights:data_rights",
                "cohort_not_object:cohorts[0]",
                "unexpected_cohort_keys:cohorts[1]",
                "missing_cohort_id:cohorts[1]",
                "missing_cohort_disease:cohorts[1]",
                "missing_cohort_platform:cohorts[1]",
                "missing_cohort_tissue:cohorts[1]",
                "invalid_cohort_study_accession:cohorts[1]",
                "restricted_data_rights:cohorts[1].data_rights",
                "non_public_data_rights:cohorts[1].access_tier",
                "invalid_control_sample_ids:cohorts[1]:must_be_list",
                "invalid_control_sample_id:cohorts[2][0]:must_be_non_empty_string",
                "duplicate_cohort_id:cohorts[3]",
            ):
                self.assertIn(token, rec_coh["violations"])


class TestWorkflowPathFilters(unittest.TestCase):
    def test_retained_t07_inputs_included_in_push_and_pr_path_filters(self) -> None:
        workflow_text = (REPO_ROOT / ".github/workflows/t01-t07-qualification.yml").read_text(
            encoding="utf-8"
        )
        section_paths: dict[str, list[str]] = {"push": [], "pull_request": []}
        active_event: str | None = None
        in_paths = False
        for raw_line in workflow_text.splitlines():
            stripped = raw_line.strip()
            if raw_line.startswith("  push:"):
                active_event = "push"
                in_paths = False
            elif raw_line.startswith("  pull_request:"):
                active_event = "pull_request"
                in_paths = False
            elif raw_line.startswith("  ") and not raw_line.startswith("    "):
                active_event = None
                in_paths = False
            elif active_event is not None and raw_line.startswith("    paths:"):
                in_paths = True
            elif active_event is not None and in_paths:
                if raw_line.startswith("      - "):
                    section_paths[active_event].append(stripped[2:].strip())
                else:
                    in_paths = False

        self.assertEqual(section_paths["push"], section_paths["pull_request"])
        for event_name, paths in section_paths.items():
            for source in (
                "research/qualification/t01-multidisease-intake-2026-12-15/receipt.json",
                "research/qualification/t01-multidisease-intake-2026-12-15/review.json",
                "research/qualification/t07-backend-parity-2026-12-15/method-spec.json",
                "research/qualification/t07-backend-parity-2026-12-15/"
                "t07-backend-parity-qualification.json",
                "research/qualification/t07-inference-parity-2026-12-15/receipt.json",
                "research/qualification/t07-sesame-parity-audit-2026-12-15/receipt.json",
            ):
                self.assertIn(source, paths, f"Missing {source} in {event_name}.paths")
            self.assertIn(
                "research/qualification/t07-inference-parity-2026-12-15/limma_reference_fixtures.json",
                paths,
                f"Missing limma fixtures path in {event_name}.paths",
            )
            self.assertIn(
                "research/qualification/rare-disease-foundations-2026-12-14/**",
                paths,
                f"Missing rare-disease-foundations retained input glob in {event_name}.paths",
            )


if __name__ == "__main__":
    unittest.main()
