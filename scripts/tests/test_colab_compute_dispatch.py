#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for scripts/colab_compute_dispatch.py."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import colab_compute_dispatch as ccd

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestStrictJsonAndHelpers(unittest.TestCase):
    """Test RFC 8259 JSON parsing/serialization and runtime type helpers."""

    def test_strict_json_roundtrip_and_rejections(self) -> None:
        text = ccd.dumps_strict_json({"b": 1, "a": [2, 3]}, indent=None)
        self.assertEqual(text, '{"a":[2,3],"b":1}')
        parsed = ccd.loads_strict_json(text)
        self.assertEqual(parsed, {"a": [2, 3], "b": 1})

        pretty = ccd.dumps_strict_json({"ok": True}, indent=2)
        self.assertIn("\n", pretty)

        for bad in ("NaN", "Infinity", "-Infinity"):
            with self.assertRaises(ValueError):
                ccd.loads_strict_json(f'{{"x": {bad}}}')

        with self.assertRaises(ValueError):
            ccd.loads_strict_json('{"dup": 1, "dup": 2}')

        with self.assertRaises(ValueError):
            ccd.dumps_strict_json({"x": float("nan")})

    def test_runtime_scalar_validators(self) -> None:
        with self.assertRaises(ValueError):
            ccd.validate_workload("   ")
        with self.assertRaises(ValueError):
            ccd.validate_workload(123)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            ccd.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                max_cu_estimate=True,  # type: ignore[arg-type]
            )
        with self.assertRaises(ValueError):
            ccd.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                max_cu_estimate=math.nan,
            )
        with self.assertRaises(ValueError):
            ccd.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                max_cu_estimate=math.inf,
            )
        with self.assertRaises(ValueError):
            ccd.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                timeout_seconds=True,  # type: ignore[arg-type]
            )
        with self.assertRaises(ValueError):
            ccd.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                allow_fallback="no",  # type: ignore[arg-type]
            )

    def test_session_name_and_launcher_path_validation(self) -> None:
        self.assertEqual(
            ccd.validate_session_name(
                None,
                workload_id="t02-regional-resampling",
                profile_id="cpu-highmem",
            ),
            "rv-colab-t02-regional-resampling-cpu-highmem",
        )
        self.assertEqual(
            ccd.validate_session_name(
                "rv-gh-12345-1",
                workload_id="t02-regional-resampling",
                profile_id="cpu-highmem",
            ),
            "rv-gh-12345-1",
        )
        for bad_session in ("", "   ", "-leading-dash", "has space", "bad;cmd", "a" * 129):
            with self.assertRaises(ValueError):
                ccd.validate_session_name(
                    bad_session,
                    workload_id="t02-regional-resampling",
                    profile_id="cpu-highmem",
                )

        self.assertEqual(ccd.validate_launcher_path(None), "colab-launcher.py")
        self.assertEqual(ccd.validate_launcher_path(Path("/tmp/run.py")), "/tmp/run.py")
        for bad_launcher in ("", "python3", "/tmp/run.sh", "-bad.py"):
            with self.assertRaises(ValueError):
                ccd.validate_launcher_path(bad_launcher)


class TestAllowlistsAndNegativeControls(unittest.TestCase):
    """Test allowlisted workloads, profiles, CLI syntax, and fail-closed rejections."""

    def test_all_allowlisted_profiles_and_workloads(self) -> None:
        expected_flags: dict[str, list[str]] = {
            "cpu-highmem": ["--high-mem"],
            "cuda-t4": ["--gpu", "T4"],
            "cuda-l4": ["--gpu", "L4"],
            "cuda-a100": ["--gpu", "A100"],
            "tpu-v5e1": ["--tpu", "v5e1"],
        }
        for profile_id, flags in expected_flags.items():
            plan = ccd.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile=profile_id,
                max_cu_estimate=5.0,
                timeout_seconds=900,
                repo_root=REPO_ROOT,
            )
            session = plan["session_name"]
            self.assertEqual(session, f"rv-colab-t02-regional-resampling-{profile_id}")
            self.assertEqual(plan["cli_package"], "google-colab-cli==0.8.1")
            self.assertEqual(plan["cli_auth_mode"], "adc")
            self.assertEqual(plan["profile"]["cli_flags"], flags)
            self.assertEqual(plan["provider_enforced_cu_cap"], False)
            self.assertEqual(plan["parallel_runtimes"], 1)
            self.assertEqual(plan["automatic_fallback"], False)
            self.assertEqual(plan["automatic_retry"], False)
            self.assertEqual(plan["promotes_scientific_milestone"], False)
            self.assertEqual(plan["plan_sha256"], ccd.compute_payload_sha256(plan))
            self.assertEqual(
                plan["invocation_argv"],
                [
                    "colab",
                    "--auth",
                    "adc",
                    "run",
                    "--session",
                    session,
                    *flags,
                    "--timeout",
                    "900",
                    "colab-launcher.py",
                ],
            )
            self.assertNotIn("python3", plan["invocation_argv"])
            self.assertNotIn("--", plan["invocation_argv"])
            self.assertTrue(plan["invocation_argv"][-1].endswith(".py"))
            self.assertEqual(
                plan["cleanup_argv"],
                ["colab", "--auth", "adc", "stop", "--session", session],
            )
            self.assertNotIn("delete", plan["cleanup_argv"])
            self.assertNotIn("--yes", plan["cleanup_argv"])
            self.assertNotIn("--all", plan["cleanup_argv"])
            self.assertIsInstance(plan["launcher_sha256"], str)
            self.assertEqual(len(plan["launcher_sha256"]), 64)
            self.assertTrue(plan["repo_context"]["repo_root_verified"])
            self.assertTrue(plan["repo_context"]["bundled_modules_verified"])

        for workload_id in ccd.ALLOWED_WORKLOADS:
            plan = ccd.build_dispatch_plan(
                workload=workload_id,
                profile="cpu-highmem",
                max_cu_estimate=1.0,
                timeout_seconds=60,
                repo_root=REPO_ROOT,
            )
            self.assertEqual(plan["workload"]["id"], workload_id)
            self.assertTrue(plan["workload"]["public_only"])
            self.assertFalse(plan["workload"]["allows_clinical_narratives"])
            self.assertGreaterEqual(len(plan["bundled_modules"]), 1)

    def test_cpu_highmem_accepts_explicit_high_mem_flag(self) -> None:
        spec = ccd.validate_profile("cpu-highmem", extra_cli_flags=("--high-mem",))
        self.assertEqual(spec.shape, "SHAPE_HIGHMEM")

    def test_ineligible_and_unknown_profiles_rejected(self) -> None:
        for bad_profile in ("cuda-h100", "H100", "gpu-h100"):
            with self.assertRaisesRegex(ValueError, "ineligible"):
                ccd.build_dispatch_plan(workload="v01-model-smoke", profile=bad_profile)

        with self.assertRaisesRegex(ValueError, "Unknown or unapproved Colab profile"):
            ccd.build_dispatch_plan(workload="v01-model-smoke", profile="cuda-v100")

        with self.assertRaisesRegex(ValueError, "TPU"):
            ccd.build_dispatch_plan(
                workload="t05-cross-modal-baselines",
                profile="tpu-v5e1",
                extra_cli_flags=("--high-mem",),
            )

        with self.assertRaisesRegex(ValueError, "standard-shape"):
            ccd.build_dispatch_plan(
                workload="t05-cross-modal-baselines",
                profile="cuda-t4",
                extra_cli_flags=("--high-mem",),
            )

        with self.assertRaisesRegex(ValueError, "Unsupported extra Colab CLI flag"):
            ccd.validate_profile("cpu-highmem", extra_cli_flags=("--keep",))

    def test_bounds_and_forbidden_switches_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown or unapproved workload"):
            ccd.build_dispatch_plan(workload="nonexistent-workload", profile="cpu-highmem")

        for bad_cu in (0.0, -1.0, 5.01, 10.0):
            with self.assertRaisesRegex(ValueError, "max_cu_estimate"):
                ccd.build_dispatch_plan(
                    workload="t02-regional-resampling",
                    profile="cpu-highmem",
                    max_cu_estimate=bad_cu,
                )

        for bad_timeout in (0, 59, 1801, 3600):
            with self.assertRaisesRegex(ValueError, "timeout_seconds"):
                ccd.build_dispatch_plan(
                    workload="t02-regional-resampling",
                    profile="cpu-highmem",
                    timeout_seconds=bad_timeout,
                )

        for bad_parallel in (0, 2, -1):
            with self.assertRaisesRegex(ValueError, "parallel_runtimes"):
                ccd.build_dispatch_plan(
                    workload="t02-regional-resampling",
                    profile="cpu-highmem",
                    parallel_runtimes=bad_parallel,
                )

        with self.assertRaisesRegex(ValueError, "allow_fallback"):
            ccd.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                allow_fallback=True,
            )

        with self.assertRaisesRegex(ValueError, "allow_retry"):
            ccd.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cpu-highmem",
                allow_retry=True,
            )


class TestBundledLauncherAndRemoteIsolation(unittest.TestCase):
    """Test self-contained remote bootstrap launcher generation and isolated execution."""

    def test_render_bootstrap_launcher_validation_errors(self) -> None:
        wspec = ccd.ALLOWED_WORKLOADS["t02-regional-resampling"]
        pspec = ccd.ALLOWED_PROFILES["cpu-highmem"]
        with self.assertRaisesRegex(ValueError, "must not be empty"):
            ccd.render_bootstrap_launcher(
                workload_spec=wspec,
                profile_spec=pspec,
                session_name="rv-test",
                bundled_sources=(),
            )
        with self.assertRaisesRegex(ValueError, "missing from bundled modules"):
            ccd.render_bootstrap_launcher(
                workload_spec=wspec,
                profile_spec=pspec,
                session_name="rv-test",
                bundled_sources=[("scripts/other.py", b"print(1)\n", "0" * 64)],
            )

    def test_emit_launcher_requires_repo_root_and_rejects_bad_targets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with self.assertRaisesRegex(ValueError, "requires repo_root"):
                ccd.build_dispatch_plan(
                    workload="t02-regional-resampling",
                    profile="cpu-highmem",
                    emit_launcher=tmp_path / "colab-launcher.py",
                )

            target = tmp_path / "real.py"
            target.write_text("print(1)\n", encoding="utf-8")
            link = tmp_path / "link.py"
            link.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "symlink"):
                ccd.write_bootstrap_launcher("print(1)\n", link)

            dir_as_py = tmp_path / "dir.py"
            dir_as_py.mkdir()
            with self.assertRaisesRegex(ValueError, "existing directory"):
                ccd.write_bootstrap_launcher("print(1)\n", dir_as_py)

    def _run_in_isolated_empty_dir(
        self,
        launcher_path: Path,
        extra_args: list[str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory(prefix="rv-isolated-colab-vm-") as empty_dir:
            env = dict(os.environ)
            env["PYTHONPATH"] = ""
            env["PYTHONWARNINGS"] = "error"
            cmd = [sys.executable, str(launcher_path), *(extra_args or [])]
            return subprocess.run(
                cmd,
                cwd=empty_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=120,
            )

    def test_t03_t04_launcher_bundles_harness_and_runs_in_isolated_temp_dir(self) -> None:
        with tempfile.TemporaryDirectory(prefix="rv-bundle-t04-") as tmp:
            launcher = Path(tmp) / "colab-launcher.py"
            plan = ccd.build_dispatch_plan(
                workload="t03-t04-hierarchical-calibration",
                profile="cpu-highmem",
                session_name="rv-gh-999-1",
                repo_root=REPO_ROOT,
                emit_launcher=launcher,
            )
            self.assertTrue(launcher.is_file())
            self.assertEqual(
                plan["invocation_argv"],
                [
                    "colab",
                    "--auth",
                    "adc",
                    "run",
                    "--session",
                    "rv-gh-999-1",
                    "--high-mem",
                    "--timeout",
                    "900",
                    str(launcher),
                ],
            )
            self.assertEqual(
                plan["cleanup_argv"],
                ["colab", "--auth", "adc", "stop", "--session", "rv-gh-999-1"],
            )
            bundled_paths = [entry["path"] for entry in plan["bundled_modules"]]
            self.assertEqual(
                bundled_paths,
                [
                    "scripts/t02_dmr_pathway_harness.py",
                    "scripts/t04_hierarchical_calibration.py",
                ],
            )
            actual_sha = hashlib.sha256(launcher.read_bytes()).hexdigest()
            self.assertEqual(plan["launcher_sha256"], actual_sha)

            # Determinism check: regenerating yields identical SHA-256
            launcher2 = Path(tmp) / "colab-launcher-2.py"
            plan2 = ccd.build_dispatch_plan(
                workload="t03-t04-hierarchical-calibration",
                profile="cpu-highmem",
                session_name="rv-gh-999-1",
                repo_root=REPO_ROOT,
                emit_launcher=launcher2,
            )
            self.assertEqual(plan["launcher_sha256"], plan2["launcher_sha256"])

            # --check-bundle self-verification in isolated empty temp dir
            check_res = self._run_in_isolated_empty_dir(launcher, ["--check-bundle"])
            self.assertEqual(check_res.returncode, 0, msg=check_res.stderr)
            check_doc = ccd.loads_strict_json(check_res.stdout)
            self.assertEqual(check_doc["status"], "bundle_verified")
            self.assertEqual(check_doc["verified_modules"], plan["bundled_modules"])

            # Full remote-isolated execution with PYTHONPATH="" outside repo
            run_res = self._run_in_isolated_empty_dir(launcher)
            self.assertEqual(run_res.returncode, 0, msg=run_res.stderr)
            self.assertIn("t04_offline_calibration_complete", run_res.stdout)

    def test_t02_launcher_bundles_harness_and_runs_in_isolated_temp_dir(self) -> None:
        with tempfile.TemporaryDirectory(prefix="rv-bundle-t02-") as tmp:
            launcher = Path(tmp) / "colab-launcher.py"
            plan = ccd.build_dispatch_plan(
                workload="t02-regional-resampling",
                profile="cuda-t4",
                session_name="rv-gh-1000-1",
                repo_root=REPO_ROOT,
                emit_launcher=launcher,
            )
            bundled_paths = [entry["path"] for entry in plan["bundled_modules"]]
            self.assertEqual(bundled_paths, ["scripts/t02_dmr_pathway_harness.py"])

            check_res = self._run_in_isolated_empty_dir(launcher, ["--check-bundle"])
            self.assertEqual(check_res.returncode, 0, msg=check_res.stderr)

            run_res = self._run_in_isolated_empty_dir(launcher)
            self.assertEqual(run_res.returncode, 0, msg=run_res.stderr)
            self.assertIn("all_passed", run_res.stdout)

    def test_tampered_launcher_fails_sha256_check(self) -> None:
        with tempfile.TemporaryDirectory(prefix="rv-bundle-tamper-") as tmp:
            launcher = Path(tmp) / "colab-launcher.py"
            plan = ccd.build_dispatch_plan(
                workload="v01-model-smoke",
                profile="cpu-highmem",
                repo_root=REPO_ROOT,
                emit_launcher=launcher,
            )
            expected_digest = plan["bundled_modules"][0]["sha256"]
            corrupted_digest = ("0" if expected_digest[0] != "0" else "1") + expected_digest[1:]
            tampered_text = launcher.read_text(encoding="utf-8").replace(
                expected_digest,
                corrupted_digest,
                1,
            )
            launcher.write_text(tampered_text, encoding="utf-8")
            res = self._run_in_isolated_empty_dir(launcher, ["--check-bundle"])
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("SHA-256 mismatch", res.stderr)


class TestInputManifestGate(unittest.TestCase):
    """Test data-rights and privacy manifest screening."""

    def test_no_manifest_and_valid_public_manifest(self) -> None:
        none_res = ccd.validate_input_eligibility(None)
        self.assertFalse(none_res["manifest_provided"])
        self.assertTrue(none_res["public_eligible"])

        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "public.json"
            manifest.write_text(
                ccd.dumps_strict_json(
                    {
                        "public_eligible": True,
                        "source": "synthetic-benchmark",
                        "nested": {"tags": ["open", "aggregate"], "count": 42},
                    }
                ),
                encoding="utf-8",
            )
            ok = ccd.validate_input_eligibility(manifest)
            self.assertTrue(ok["manifest_provided"])
            self.assertEqual(ok["manifest_name"], "public.json")
            self.assertEqual(ok["restricted_markers_found"], 0)
            self.assertGreater(ok["checked_string_count"], 0)

    def test_manifest_rejects_restricted_markers_and_bad_structures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # Non-existent file
            with self.assertRaisesRegex(ValueError, "does not exist"):
                ccd.validate_input_eligibility(tmp_path / "missing.json")

            # Symlink rejected
            target = tmp_path / "target.json"
            target.write_text('{"public_eligible": true}', encoding="utf-8")
            link = tmp_path / "link.json"
            link.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "symlink"):
                ccd.validate_input_eligibility(link)

            # Non-object JSON
            arr_file = tmp_path / "arr.json"
            arr_file.write_text("[1, 2, 3]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "JSON object"):
                ccd.validate_input_eligibility(arr_file)

            # public_eligible not strictly True
            for bad_flag in (False, "true", 1, None):
                f = tmp_path / "flag.json"
                f.write_text(json.dumps({"public_eligible": bad_flag}), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "public_eligible"):
                    ccd.validate_input_eligibility(f)

            # Every restricted marker rejected (including hyphen/space variants and keys)
            marker_samples = [
                ("restricted", {"public_eligible": True, "tier": "RESTRICTED-tier"}),
                ("clinical_narrative", {"public_eligible": True, "field": "Clinical Narrative"}),
                ("patient_text", {"public_eligible": True, "path": "/data/patient-text.tsv"}),
                ("dbgap", {"public_eligible": True, "tags": ["dbGaP_phs000001"]}),
                ("controlled_access", {"public_eligible": True, "controlled-access": "yes"}),
                ("private_export", {"public_eligible": True, "nested": {"k": "private export"}}),
                ("personal_genotype", {"public_eligible": True, "items": ["personal_genotype"]}),
            ]
            for marker, payload in marker_samples:
                f = tmp_path / f"bad-{marker}.json"
                f.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, marker):
                    ccd.validate_input_eligibility(f)


class TestRepoContextAndIO(unittest.TestCase):
    """Test execution-profiles.json verification and output file safety."""

    def test_verify_execution_profiles_failure_modes(self) -> None:
        pspec = ccd.ALLOWED_PROFILES["cpu-highmem"]
        wspec = ccd.ALLOWED_WORKLOADS["v01-model-smoke"]

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with self.assertRaisesRegex(ValueError, "Repository root"):
                ccd.verify_execution_profiles_file(tmp_path / "nope", pspec, wspec)

            ep_path = tmp_path / ccd.EXECUTION_PROFILES_REL_PATH
            ep_path.parent.mkdir(parents=True, exist_ok=True)

            # Non-object execution-profiles.json
            ep_path.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "JSON object"):
                ccd.verify_execution_profiles_file(tmp_path, pspec, wspec)

            # automatic_fallback != False
            ep_path.write_text(
                json.dumps({"automatic_fallback": True, "automatic_retry": False, "profiles": []}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "automatic_fallback=false"):
                ccd.verify_execution_profiles_file(tmp_path, pspec, wspec)

            # automatic_retry != False
            ep_path.write_text(
                json.dumps({"automatic_fallback": False, "automatic_retry": True, "profiles": []}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "automatic_retry=false"):
                ccd.verify_execution_profiles_file(tmp_path, pspec, wspec)

            # profiles not a list
            ep_path.write_text(
                json.dumps({"automatic_fallback": False, "automatic_retry": False, "profiles": {}}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "profiles"):
                ccd.verify_execution_profiles_file(tmp_path, pspec, wspec)

            # Mapped profile missing (and ignore non-dict / non-str entries cleanly)
            ep_path.write_text(
                json.dumps(
                    {
                        "automatic_fallback": False,
                        "automatic_retry": False,
                        "profiles": ["skip", {"id": 99}, {"id": "cpu"}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "not found"):
                ccd.verify_execution_profiles_file(tmp_path, pspec, wspec)

            # Profile present but bundled workload script missing
            ep_path.write_text(
                json.dumps(
                    {
                        "automatic_fallback": False,
                        "automatic_retry": False,
                        "profiles": [{"id": "cpu-highmem"}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "does not exist"):
                ccd.verify_execution_profiles_file(tmp_path, pspec, wspec)

    def test_write_dispatch_plan_safety(self) -> None:
        plan = ccd.build_dispatch_plan(workload="v01-model-smoke", profile="cpu-highmem")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            target = tmp_path / "real.json"
            target.write_text("{}", encoding="utf-8")
            link = tmp_path / "out-link.json"
            link.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "symlink"):
                ccd.write_dispatch_plan(plan, link)

            with self.assertRaisesRegex(ValueError, "existing directory"):
                ccd.write_dispatch_plan(plan, tmp_path)

            nested_out = tmp_path / "sub" / "plan.json"
            written = ccd.write_dispatch_plan(plan, nested_out)
            self.assertEqual(written, nested_out)
            loaded = ccd.loads_strict_json(nested_out.read_text(encoding="utf-8"))
            self.assertEqual(loaded["plan_sha256"], plan["plan_sha256"])


class TestCliAndControls(unittest.TestCase):
    """Test CLI plan/verify-controls subcommands and control failure paths."""

    def _run_main(self, argv: list[str]) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            rc = ccd.main(argv)
        return rc, out_buf.getvalue(), err_buf.getvalue()

    def test_cli_plan_auto_emits_launcher_with_repo_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "dispatch-plan.json"
            expected_launcher = Path(tmp) / "colab-launcher.py"
            rc, stdout, stderr = self._run_main(
                [
                    "plan",
                    "--workload",
                    "t03-t04-hierarchical-calibration",
                    "--profile",
                    "cpu-highmem",
                    "--high-mem",
                    "--max-cu",
                    "3.5",
                    "--timeout-seconds",
                    "600",
                    "--session-name",
                    "rv-gh-42-1",
                    "--repo-root",
                    str(REPO_ROOT),
                    "--out",
                    str(out_file),
                ]
            )
            self.assertEqual(rc, 0, msg=stderr)
            self.assertEqual(stderr, "")
            self.assertTrue(expected_launcher.is_file())
            parsed = ccd.loads_strict_json(stdout)
            self.assertEqual(parsed["session_name"], "rv-gh-42-1")
            self.assertEqual(parsed["launcher_path"], str(expected_launcher))
            self.assertEqual(parsed["limits"]["max_cu_estimate"], 3.5)
            self.assertEqual(parsed["invocation_argv"][-1], str(expected_launcher))
            self.assertEqual(
                parsed["cleanup_argv"],
                ["colab", "--auth", "adc", "stop", "--session", "rv-gh-42-1"],
            )
            on_disk = ccd.loads_strict_json(out_file.read_text(encoding="utf-8"))
            self.assertEqual(on_disk["plan_sha256"], parsed["plan_sha256"])

    def test_cli_plan_without_repo_root_and_explicit_emit_launcher(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "dispatch-plan.json"
            rc, stdout, stderr = self._run_main(
                [
                    "plan",
                    "--workload",
                    "v01-model-smoke",
                    "--profile",
                    "cuda-l4",
                    "--out",
                    str(out_file),
                ]
            )
            self.assertEqual(rc, 0, msg=stderr)
            parsed = ccd.loads_strict_json(stdout)
            self.assertFalse(parsed["repo_context"]["repo_root_verified"])
            self.assertEqual(parsed["bundled_modules"], [])
            self.assertIsNone(parsed["launcher_sha256"])

            custom_launcher = Path(tmp) / "custom-launcher.py"
            rc_explicit, stdout_explicit, stderr_explicit = self._run_main(
                [
                    "plan",
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "tpu-v5e1",
                    "--repo-root",
                    str(REPO_ROOT),
                    "--emit-launcher",
                    str(custom_launcher),
                    "--out",
                    str(Path(tmp) / "tpu-plan.json"),
                ]
            )
            self.assertEqual(rc_explicit, 0, msg=stderr_explicit)
            self.assertTrue(custom_launcher.is_file())
            parsed_explicit = ccd.loads_strict_json(stdout_explicit)
            self.assertEqual(parsed_explicit["launcher_path"], str(custom_launcher))

            # --emit-launcher without --repo-root fails closed
            rc_fail, _, stderr_fail = self._run_main(
                [
                    "plan",
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "cpu-highmem",
                    "--emit-launcher",
                    str(Path(tmp) / "should-not-exist.py"),
                    "--out",
                    str(Path(tmp) / "fail-plan.json"),
                ]
            )
            self.assertEqual(rc_fail, 2)
            self.assertIn("requires repo_root", stderr_fail)

    def test_cli_plan_rejections_return_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "rejected.json"
            for bad_args in (
                ["--workload", "t02-regional-resampling", "--profile", "cuda-h100"],
                ["--workload", "t02-regional-resampling", "--profile", "tpu-v5e1", "--high-mem"],
                [
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "cpu-highmem",
                    "--max-cu",
                    "9",
                ],
                [
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "cpu-highmem",
                    "--allow-fallback",
                ],
                [
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "cpu-highmem",
                    "--allow-retry",
                ],
                [
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "cpu-highmem",
                    "--parallel-runtimes",
                    "2",
                ],
                [
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "cpu-highmem",
                    "--session-name=-bad",
                ],
                [
                    "--workload",
                    "t02-regional-resampling",
                    "--profile",
                    "cpu-highmem",
                    "--session-name",
                    "bad;cmd",
                ],
            ):
                rc, stdout, stderr = self._run_main(["plan", *bad_args, "--out", str(out_file)])
                self.assertEqual(rc, 2)
                self.assertEqual(stdout, "")
                err_doc = ccd.loads_strict_json(stderr)
                self.assertEqual(err_doc["status"], "rejected")

    def test_cli_verify_controls_with_and_without_out(self) -> None:
        rc1, out1, err1 = self._run_main(["verify-controls"])
        self.assertEqual(rc1, 0, msg=err1)
        rep1 = ccd.loads_strict_json(out1)
        self.assertTrue(rep1["all_passed"])
        self.assertEqual(rep1["total_count"], 9)

        with tempfile.TemporaryDirectory() as tmp:
            report_path = Path(tmp) / "controls.json"
            rc2, out2, err2 = self._run_main(
                ["verify-controls", "--repo-root", str(REPO_ROOT), "--out", str(report_path)]
            )
            self.assertEqual(rc2, 0, msg=err2)
            rep2 = ccd.loads_strict_json(out2)
            self.assertTrue(rep2["all_passed"])
            self.assertTrue(report_path.is_file())

    def test_verify_controls_detects_unexpected_negative_success(self) -> None:
        real_builder = ccd.build_dispatch_plan

        def _permissive_builder(**kwargs: Any) -> dict[str, Any]:
            if kwargs.get("profile") == "cuda-h100":
                return real_builder(workload="t02-regional-resampling", profile="cpu-highmem")
            return real_builder(**kwargs)

        with mock.patch.object(ccd, "build_dispatch_plan", side_effect=_permissive_builder):
            rc, out, _ = self._run_main(["verify-controls"])
        self.assertEqual(rc, 1)
        rep = ccd.loads_strict_json(out)
        self.assertFalse(rep["all_passed"])
        failed = [c for c in rep["controls"] if not c["passed"]]
        self.assertEqual(len(failed), 1)
        self.assertEqual(failed[0]["error"], "unexpectedly_succeeded")


if __name__ == "__main__":
    unittest.main()
