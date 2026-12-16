#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Comprehensive unit and negative-control tests for colab_compute_dispatch."""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, cast
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import colab_compute_dispatch as dispatch  # noqa: E402


class StrictJsonTests(unittest.TestCase):
    """Verify strict RFC 8259 JSON parsing and serialization."""

    def test_loads_rejects_non_finite_constants_and_duplicate_keys(self) -> None:
        for bad in ('{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}'):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "Non-RFC-8259"):
                    dispatch.loads_strict_json(bad)

        with self.assertRaisesRegex(ValueError, "Duplicate JSON object key"):
            dispatch.loads_strict_json('{"a": 1, "a": 2}')

    def test_dumps_rejects_nan_and_supports_compact_and_pretty(self) -> None:
        compact = dispatch.dumps_strict_json({"b": 1, "a": 2}, indent=None)
        self.assertEqual(compact, '{"a":2,"b":1}')
        pretty = dispatch.dumps_strict_json({"a": 1}, indent=2)
        self.assertIn('\n  "a": 1\n', pretty)

        with self.assertRaises(ValueError):
            dispatch.dumps_strict_json({"x": float("nan")})
        with self.assertRaises(ValueError):
            dispatch.dumps_strict_json({"x": float("inf")}, indent=None)


class ProfileAndWorkloadValidationTests(unittest.TestCase):
    """Verify allowlisted workloads, profiles, and fail-closed rejections."""

    def test_all_allowlisted_profiles_and_workloads_succeed(self) -> None:
        expected_profiles: dict[str, tuple[list[str], str, str, str]] = {
            "cpu-highmem": (["--high-mem"], "VARIANT_CPU", "NONE", "SHAPE_HIGHMEM"),
            "cuda-t4": (["--gpu", "T4"], "VARIANT_GPU", "T4", "SHAPE_STANDARD"),
            "cuda-l4": (["--gpu", "L4"], "VARIANT_GPU", "L4", "SHAPE_STANDARD"),
            "cuda-a100": (["--gpu", "A100"], "VARIANT_GPU", "A100", "SHAPE_STANDARD"),
            "tpu-v5e1": (["--tpu", "v5e1"], "VARIANT_TPU", "V5E1", "SHAPE_STANDARD"),
        }
        self.assertEqual(set(dispatch.ALLOWED_PROFILES), set(expected_profiles))
        self.assertEqual(
            set(dispatch.ALLOWED_WORKLOADS),
            {
                "t02-regional-resampling",
                "t03-t04-hierarchical-calibration",
                "t05-cross-modal-baselines",
                "t06-pgx-replay-qc",
                "v01-model-smoke",
            },
        )

        for workload_id in sorted(dispatch.ALLOWED_WORKLOADS):
            for profile_id, (flags, variant, accel, shape) in expected_profiles.items():
                with self.subTest(workload=workload_id, profile=profile_id):
                    plan = dispatch.build_dispatch_plan(
                        workload=workload_id,
                        profile=profile_id,
                        repo_root=REPO_ROOT,
                    )
                    self.assertEqual(plan["cli_package"], "google-colab-cli==0.8.1")
                    self.assertEqual(plan["profile"]["cli_flags"], flags)
                    self.assertEqual(plan["profile"]["variant"], variant)
                    self.assertEqual(plan["profile"]["accelerator"], accel)
                    self.assertEqual(plan["profile"]["shape"], shape)
                    self.assertIs(plan["provider_enforced_cu_cap"], False)
                    self.assertEqual(plan["parallel_runtimes"], 1)
                    self.assertIs(plan["automatic_fallback"], False)
                    self.assertIs(plan["automatic_retry"], False)
                    self.assertIs(plan["promotes_scientific_milestone"], False)
                    self.assertEqual(plan["cleanup_argv"], ["colab", "delete", "--all", "--yes"])
                    self.assertEqual(plan["invocation_argv"][:2], ["colab", "run"])
                    self.assertEqual(
                        plan["plan_sha256"],
                        dispatch.compute_payload_sha256(plan),
                    )
                    self.assertIs(plan["repo_context"]["execution_profiles_verified"], True)
                    self.assertIs(plan["repo_context"]["workload_script_verified"], True)

    def test_profile_rejections(self) -> None:
        for bad_profile in ("cuda-h100", "H100", "gpu-h100"):
            with self.subTest(profile=bad_profile):
                with self.assertRaisesRegex(ValueError, "48650524191"):
                    dispatch.validate_profile(bad_profile)

        with self.assertRaisesRegex(ValueError, "Unknown or unapproved Colab profile"):
            dispatch.validate_profile("cuda-v100")

        with self.assertRaisesRegex(ValueError, "non-empty string"):
            dispatch.validate_profile("   ")

        with self.assertRaisesRegex(ValueError, "non-empty string"):
            dispatch.validate_profile(cast(Any, 123))

    def test_extra_cli_flag_rules(self) -> None:
        spec = dispatch.validate_profile("cpu-highmem", extra_cli_flags=("--high-mem",))
        self.assertEqual(spec.shape, "SHAPE_HIGHMEM")

        with self.assertRaisesRegex(ValueError, "cannot be combined with TPU"):
            dispatch.validate_profile("tpu-v5e1", extra_cli_flags=("--high-mem",))

        with self.assertRaisesRegex(ValueError, "not permitted for standard-shape"):
            dispatch.validate_profile("cuda-t4", extra_cli_flags=("--high-mem",))

        with self.assertRaisesRegex(ValueError, "Unsupported extra Colab CLI flag"):
            dispatch.validate_profile("cpu-highmem", extra_cli_flags=("--privileged",))

    def test_workload_rejections(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown or unapproved workload"):
            dispatch.validate_workload("private-cohort-fit")
        with self.assertRaisesRegex(ValueError, "non-empty string"):
            dispatch.validate_workload(cast(Any, None))

    def test_limit_and_boolean_policy_rejections(self) -> None:
        for bad_cu in (0.0, -0.5, 5.001, float("nan"), float("inf"), float("-inf")):
            with self.subTest(max_cu=bad_cu):
                with self.assertRaisesRegex(ValueError, "max_cu_estimate"):
                    dispatch.build_dispatch_plan(
                        workload="t02-regional-resampling",
                        profile="cpu-highmem",
                        max_cu_estimate=bad_cu,
                    )

        for bad_cu_type in (True, "5.0"):
            with self.subTest(max_cu_type=bad_cu_type):
                with self.assertRaisesRegex(ValueError, "max_cu_estimate"):
                    dispatch.build_dispatch_plan(
                        workload="t02-regional-resampling",
                        profile="cpu-highmem",
                        max_cu_estimate=cast(Any, bad_cu_type),
                    )

        for bad_timeout in (59, 1801):
            with self.subTest(timeout=bad_timeout):
                with self.assertRaisesRegex(ValueError, "timeout_seconds"):
                    dispatch.build_dispatch_plan(
                        workload="t02-regional-resampling",
                        profile="cpu-highmem",
                        timeout_seconds=bad_timeout,
                    )

        for bad_timeout_type in (True, 900.5):
            with self.subTest(timeout_type=bad_timeout_type):
                with self.assertRaisesRegex(ValueError, "timeout_seconds"):
                    dispatch.build_dispatch_plan(
                        workload="t02-regional-resampling",
                        profile="cpu-highmem",
                        timeout_seconds=cast(Any, bad_timeout_type),
                    )

        for bad_parallel in (0, 2):
            with self.subTest(parallel=bad_parallel):
                with self.assertRaisesRegex(ValueError, "parallel_runtimes"):
                    dispatch.build_dispatch_plan(
                        workload="t02-regional-resampling",
                        profile="cpu-highmem",
                        parallel_runtimes=bad_parallel,
                    )

        for bad_parallel_type in (True, "1"):
            with self.subTest(parallel_type=bad_parallel_type):
                with self.assertRaisesRegex(ValueError, "parallel_runtimes"):
                    dispatch.build_dispatch_plan(
                        workload="t02-regional-resampling",
                        profile="cpu-highmem",
                        parallel_runtimes=cast(Any, bad_parallel_type),
                    )

        with self.assertRaisesRegex(ValueError, "allow_fallback"):
            dispatch.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                allow_fallback=True,
            )
        with self.assertRaisesRegex(ValueError, "allow_fallback"):
            dispatch.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                allow_fallback=cast(Any, 0),
            )

        with self.assertRaisesRegex(ValueError, "allow_retry"):
            dispatch.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                allow_retry=True,
            )
        with self.assertRaisesRegex(ValueError, "allow_retry"):
            dispatch.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                allow_retry=cast(Any, 0),
            )


class InputManifestEligibilityTests(unittest.TestCase):
    """Verify privacy and data-rights manifest gate."""

    def test_none_manifest_returns_builtin_scope(self) -> None:
        info = dispatch.validate_input_eligibility(None)
        self.assertIs(info["manifest_provided"], False)
        self.assertIs(info["public_eligible"], True)
        self.assertEqual(info["restricted_markers_found"], 0)

    def test_valid_public_manifest_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "valid.json"
            payload = {
                "public_eligible": True,
                "dataset": "synthetic-bench",
                "count": 42,
                "nested": {"tags": ["synthetic", "public-benchmark"], "flags": [True, 1]},
            }
            manifest.write_text(dispatch.dumps_strict_json(payload) + "\n", encoding="utf-8")
            info = dispatch.validate_input_eligibility(manifest)
            self.assertIs(info["manifest_provided"], True)
            self.assertEqual(info["manifest_name"], "valid.json")
            self.assertEqual(info["restricted_markers_found"], 0)
            self.assertGreater(info["checked_string_count"], 0)

    def test_missing_directory_symlink_and_non_dict_manifests_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with self.assertRaisesRegex(ValueError, "does not exist"):
                dispatch.validate_input_eligibility(tmp_path / "missing.json")
            with self.assertRaisesRegex(ValueError, "not a regular file"):
                dispatch.validate_input_eligibility(tmp_path)

            real_file = tmp_path / "real.json"
            real_file.write_text('{"public_eligible": true}\n', encoding="utf-8")
            link = tmp_path / "link.json"
            os.symlink(real_file, link)
            with self.assertRaisesRegex(ValueError, "must not be a symlink"):
                dispatch.validate_input_eligibility(link)

            arr_file = tmp_path / "array.json"
            arr_file.write_text("[1, 2, 3]\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must be a JSON object"):
                dispatch.validate_input_eligibility(arr_file)

    def test_public_eligible_must_be_boolean_true(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            for idx, payload in enumerate(
                (
                    {},
                    {"public_eligible": False},
                    {"public_eligible": "true"},
                    {"public_eligible": 1},
                )
            ):
                manifest = tmp_path / f"bad_{idx}.json"
                manifest.write_text(dispatch.dumps_strict_json(payload) + "\n", encoding="utf-8")
                with self.subTest(payload=payload):
                    with self.assertRaisesRegex(ValueError, "public_eligible"):
                        dispatch.validate_input_eligibility(manifest)

    def test_all_restricted_markers_rejected_across_values_lists_and_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cases: list[tuple[str, dict[str, Any]]] = [
                ("restricted", {"public_eligible": True, "path": "/data/Restricted/file.csv"}),
                (
                    "clinical_narrative",
                    {"public_eligible": True, "tags": ["clinical-narrative"]},
                ),
                ("patient_text", {"public_eligible": True, "notes": "Contains patient text"}),
                ("dbgap", {"public_eligible": True, "source": "dbGaP phs000001"}),
                (
                    "controlled_access",
                    {"public_eligible": True, "nested": {"tier": "controlled access"}},
                ),
                ("private_export", {"public_eligible": True, "private_export": "yes"}),
                (
                    "personal_genotype",
                    {"public_eligible": True, "items": [{"kind": "personal-genotype"}]},
                ),
            ]
            for idx, (marker, payload) in enumerate(cases):
                manifest = tmp_path / f"marker_{idx}.json"
                manifest.write_text(dispatch.dumps_strict_json(payload) + "\n", encoding="utf-8")
                with self.subTest(marker=marker):
                    with self.assertRaisesRegex(ValueError, marker):
                        dispatch.validate_input_eligibility(manifest)


class RepoContextAndWriterTests(unittest.TestCase):
    """Verify execution-profiles.json checks and safe plan writer."""

    def test_verify_execution_profiles_failure_modes(self) -> None:
        profile_spec = dispatch.ALLOWED_PROFILES["cpu-highmem"]
        workload_spec = dispatch.ALLOWED_WORKLOADS["t02-regional-resampling"]

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with self.assertRaisesRegex(ValueError, "does not exist"):
                dispatch.verify_execution_profiles_file(
                    tmp_path / "missing", profile_spec, workload_spec
                )

            profiles_path = tmp_path / dispatch.EXECUTION_PROFILES_REL_PATH
            profiles_path.parent.mkdir(parents=True, exist_ok=True)
            script_path = tmp_path / workload_spec.script_path
            script_path.parent.mkdir(parents=True, exist_ok=True)

            # Non-dict JSON
            profiles_path.write_text("[]\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must be a JSON object"):
                dispatch.verify_execution_profiles_file(tmp_path, profile_spec, workload_spec)

            # automatic_fallback != false
            profiles_path.write_text(
                dispatch.dumps_strict_json({"automatic_fallback": True, "automatic_retry": False}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "automatic_fallback=false"):
                dispatch.verify_execution_profiles_file(tmp_path, profile_spec, workload_spec)

            # automatic_retry != false
            profiles_path.write_text(
                dispatch.dumps_strict_json({"automatic_fallback": False, "automatic_retry": True}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "automatic_retry=false"):
                dispatch.verify_execution_profiles_file(tmp_path, profile_spec, workload_spec)

            # profiles not a list
            profiles_path.write_text(
                dispatch.dumps_strict_json(
                    {
                        "automatic_fallback": False,
                        "automatic_retry": False,
                        "profiles": "invalid",
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "'profiles' list"):
                dispatch.verify_execution_profiles_file(tmp_path, profile_spec, workload_spec)

            # mapped execution profile id missing (with non-dict and non-str entries)
            profiles_path.write_text(
                dispatch.dumps_strict_json(
                    {
                        "automatic_fallback": False,
                        "automatic_retry": False,
                        "profiles": ["skip-me", {"id": 99}, {"id": "cpu"}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "not found"):
                dispatch.verify_execution_profiles_file(tmp_path, profile_spec, workload_spec)

            # valid profiles, missing script
            profiles_path.write_text(
                dispatch.dumps_strict_json(
                    {
                        "automatic_fallback": False,
                        "automatic_retry": False,
                        "profiles": [{"id": "cpu-highmem"}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "workload script missing"):
                dispatch.verify_execution_profiles_file(tmp_path, profile_spec, workload_spec)

            # symlinked workload script rejected
            dummy = tmp_path / "dummy.py"
            dummy.write_text("# dummy\n", encoding="utf-8")
            os.symlink(dummy, script_path)
            with self.assertRaisesRegex(ValueError, "workload script missing"):
                dispatch.verify_execution_profiles_file(tmp_path, profile_spec, workload_spec)

    def test_write_dispatch_plan_guards(self) -> None:
        plan = dispatch.build_dispatch_plan(
            workload="v01-model-smoke",
            profile="cuda-l4",
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_file = tmp_path / "nested" / "plan.json"
            dispatch.write_dispatch_plan(plan, out_file)
            reloaded = dispatch.loads_strict_json(out_file.read_text(encoding="utf-8"))
            self.assertEqual(reloaded["plan_sha256"], plan["plan_sha256"])

            with self.assertRaisesRegex(ValueError, "existing directory"):
                dispatch.write_dispatch_plan(plan, tmp_path)

            link = tmp_path / "plan-link.json"
            os.symlink(out_file, link)
            with self.assertRaisesRegex(ValueError, "must not be a symlink"):
                dispatch.write_dispatch_plan(plan, link)


class ControlsAndCliTests(unittest.TestCase):
    """Verify built-in control suite and CLI subcommands."""

    def test_verify_controls_passes_and_detects_unexpected_success(self) -> None:
        report = dispatch.run_verify_controls(repo_root=REPO_ROOT)
        self.assertIs(report["all_passed"], True)
        self.assertEqual(report["passed_count"], report["total_count"])
        self.assertGreaterEqual(report["total_count"], 8)

        # Verify negative-control failure path when build_dispatch_plan stops rejecting
        real_builder = dispatch.build_dispatch_plan

        def _permissive_builder(**kwargs: Any) -> dict[str, Any]:
            if kwargs.get("profile") == "cuda-h100":
                return real_builder(workload="t02-regional-resampling", profile="cpu-highmem")
            return real_builder(**kwargs)

        with mock.patch.object(dispatch, "build_dispatch_plan", side_effect=_permissive_builder):
            bad_report = dispatch.run_verify_controls()
        self.assertIs(bad_report["all_passed"], False)
        failed = [c for c in bad_report["controls"] if not c["passed"]]
        self.assertEqual(len(failed), 1)
        self.assertEqual(failed[0]["error"], "unexpectedly_succeeded")

    def test_cli_plan_and_verify_controls_subcommands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest = tmp_path / "manifest.json"
            manifest.write_text(
                dispatch.dumps_strict_json({"public_eligible": True, "kind": "synthetic"}) + "\n",
                encoding="utf-8",
            )
            out_plan = tmp_path / "plan.json"

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                rc = dispatch.main(
                    [
                        "plan",
                        "--workload",
                        "t06-pgx-replay-qc",
                        "--profile",
                        "cpu-highmem",
                        "--high-mem",
                        "--max-cu",
                        "3.5",
                        "--timeout-seconds",
                        "600",
                        "--input-manifest",
                        str(manifest),
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out",
                        str(out_plan),
                    ]
                )
            self.assertEqual(rc, 0)
            emitted = dispatch.loads_strict_json(stdout.getvalue())
            self.assertEqual(emitted["workload"]["id"], "t06-pgx-replay-qc")
            self.assertTrue(out_plan.is_file())

            # Negative CLI calls exit 2 with structured JSON error
            for bad_args in (
                [
                    "plan",
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "H100",
                    "--out",
                    str(tmp_path / "fail1.json"),
                ],
                [
                    "plan",
                    "--workload",
                    "t05-cross-modal-baselines",
                    "--profile",
                    "tpu-v5e1",
                    "--high-mem",
                    "--out",
                    str(tmp_path / "fail2.json"),
                ],
                [
                    "plan",
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "cpu-highmem",
                    "--allow-fallback",
                    "--out",
                    str(tmp_path / "fail3.json"),
                ],
                [
                    "plan",
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "cpu-highmem",
                    "--allow-retry",
                    "--out",
                    str(tmp_path / "fail4.json"),
                ],
                [
                    "plan",
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "cpu-highmem",
                    "--parallel-runtimes",
                    "2",
                    "--out",
                    str(tmp_path / "fail5.json"),
                ],
            ):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    bad_rc = dispatch.main(bad_args)
                self.assertEqual(bad_rc, 2)
                err_obj = dispatch.loads_strict_json(stderr.getvalue())
                self.assertEqual(err_obj["status"], "rejected")

            # verify-controls CLI without --out and with --out
            stdout_ctrl = io.StringIO()
            with contextlib.redirect_stdout(stdout_ctrl):
                rc_ctrl = dispatch.main(["verify-controls"])
            self.assertEqual(rc_ctrl, 0)
            self.assertIs(dispatch.loads_strict_json(stdout_ctrl.getvalue())["all_passed"], True)

            ctrl_out = tmp_path / "controls.json"
            stdout_ctrl2 = io.StringIO()
            with contextlib.redirect_stdout(stdout_ctrl2):
                rc_ctrl2 = dispatch.main(
                    ["verify-controls", "--repo-root", str(REPO_ROOT), "--out", str(ctrl_out)]
                )
            self.assertEqual(rc_ctrl2, 0)
            self.assertTrue(ctrl_out.is_file())

            # verify-controls CLI returns 1 when all_passed is False
            stdout_fail = io.StringIO()
            with (
                mock.patch.object(
                    dispatch,
                    "run_verify_controls",
                    return_value={"all_passed": False, "controls": []},
                ),
                contextlib.redirect_stdout(stdout_fail),
            ):
                rc_fail = dispatch.main(["verify-controls"])
            self.assertEqual(rc_fail, 1)

    def test_script_entrypoint_subprocess(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "colab_compute_dispatch.py"),
                "verify-controls",
                "--repo-root",
                str(REPO_ROOT),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = dispatch.loads_strict_json(proc.stdout)
        self.assertIs(payload["all_passed"], True)


if __name__ == "__main__":
    unittest.main()
