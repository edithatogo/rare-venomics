#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unit tests and branch-coverage suite for A05 hosted verification runner."""

from __future__ import annotations

import contextlib
import importlib.util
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
if str(SCRIPTS_DIR) not in sys.path:  # pragma: no branch
    sys.path.insert(0, str(SCRIPTS_DIR))

import a05_hosted_verification_runner as runner  # noqa: E402


def _write_script(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


class A05HostedVerificationRunnerTests(unittest.TestCase):
    def test_strict_json_helpers_and_promotion_scanner(self) -> None:
        parsed = runner.loads_strict_json('{"ok": true, "items": [1, 2]}')
        self.assertEqual(parsed, {"ok": True, "items": [1, 2]})
        for bad in ('{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}'):
            with self.assertRaises(ValueError):
                runner.loads_strict_json(bad)
        with self.assertRaises(ValueError):
            runner.dumps_strict_json({"x": float("nan")})

        checked, violations = runner.find_promotion_violations(
            {
                "promotes_a05": False,
                "nested": [
                    {"promotion_flag": True},
                    {"promotes_scientific_milestone": False},
                ],
            }
        )
        self.assertEqual(checked, 3)
        self.assertEqual(violations, ["promotion_flag_violation:nested[0].promotion_flag=True"])

    def test_validate_bounds_rejects_invalid_seed_and_iterations(self) -> None:
        runner.validate_bounds(0, 1)
        runner.validate_bounds(20261216, 10_000)
        for bad_seed in (-1, True, False):
            with self.assertRaises(ValueError):
                runner.validate_bounds(bad_seed, 10)
        for bad_iter in (0, -5, 10_001, True, False):
            with self.assertRaises(ValueError):
                runner.validate_bounds(0, bad_iter)

    def test_real_execution_mutation_fuzz_and_all_suites(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a05_real_suites_") as tmp_dir:
            root = Path(tmp_dir)

            rc_mut, rec_mut = runner.run_qualify(
                root / "mut_only",
                suite="mutation",
                seed=20261216,
                iterations=25,
                repo_root=REPO_ROOT,
            )
            self.assertEqual(rc_mut, 0)
            self.assertTrue(rec_mut["all_stages_passed"])
            self.assertTrue(rec_mut["strict_json_verified"])
            self.assertFalse(rec_mut["promotes_a05"])
            self.assertFalse(rec_mut["promotes_scientific_milestone"])
            self.assertTrue(rec_mut["mutation_summary"]["executed"])
            self.assertTrue(rec_mut["mutation_summary"]["passed"])
            self.assertTrue(rec_mut["mutation_summary"]["controls_passed"])
            self.assertEqual(rec_mut["mutation_summary"]["kill_rate"], 1.0)
            self.assertEqual(rec_mut["mutation_summary"]["killed_mutants"], 12)
            self.assertFalse(rec_mut["fuzz_summary"]["executed"])

            rc_fuzz, rec_fuzz = runner.run_qualify(
                root / "fuzz_only",
                suite="fuzz",
                seed=20261216,
                iterations=25,
                repo_root=REPO_ROOT,
            )
            self.assertEqual(rc_fuzz, 0)
            self.assertTrue(rec_fuzz["all_stages_passed"])
            self.assertFalse(rec_fuzz["mutation_summary"]["executed"])
            self.assertTrue(rec_fuzz["fuzz_summary"]["executed"])
            self.assertEqual(rec_fuzz["fuzz_summary"]["target_count"], 2)
            self.assertEqual(rec_fuzz["fuzz_summary"]["passed_target_count"], 2)
            self.assertEqual(rec_fuzz["fuzz_summary"]["total_crashes"], 0)
            self.assertEqual(rec_fuzz["fuzz_summary"]["total_non_finite_leakages"], 0)
            self.assertEqual(
                rec_fuzz["fuzz_summary"]["total_inputs_executed"],
                2 * (len(runner.EDGE_CASE_PAYLOADS) + 25),
            )

            rc_all, rec_all = runner.run_qualify(
                root / "all_suite",
                suite="all",
                seed=20261216,
                iterations=15,
                repo_root=REPO_ROOT,
            )
            self.assertEqual(rc_all, 0)
            self.assertTrue(rec_all["all_stages_passed"])
            self.assertEqual(len(rec_all["artifact_digests"]), 4)
            receipt_file = root / "all_suite" / runner.RECEIPT_FILENAME
            self.assertTrue(receipt_file.is_file())
            reloaded = runner.loads_strict_json(receipt_file.read_text(encoding="utf-8"))
            self.assertEqual(reloaded, rec_all)

    def test_hosted_receipts_require_the_checkout_and_complete_child_results(self) -> None:
        """The worker can exit successfully while its recorded counts disagree."""
        with tempfile.TemporaryDirectory(prefix="a05_records_") as tmp:
            root = Path(tmp)
            good = root / "reference"
            rc, result = runner.run_qualify(good, seed=17, iterations=5, repo_root=REPO_ROOT)
            self.assertEqual(rc, 0)
            samples = {
                Path(row["path"]).name: json.loads((good / row["path"]).read_bytes())
                for row in result["artifact_digests"]
            }
            run = "a05-mutation-suite.json"
            ctrl = "a05-verify-controls.json"
            worker = "fuzz_qualification_parsers.json"
            revision = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True
            ).strip()
            with self.subTest("checkout"):
                self.assertEqual(samples[run]["source_revision"], revision)

            cases: list[tuple[str, dict[str, object]]] = [
                (run, {"source_revision": "0" * 40}),
                (run, {"total_mutants": 0, "killed": 0, "mutants": []}),
                (run, {"mutants": None}),
                (run, {"mutants": [None] * 12}),
                (run, {"mutants": [samples[run]["mutants"][0]] * 12}),
                (run, {"total_mutants": 11, "killed": 11, "mutants": samples[run]["mutants"][:-1]}),
                (run, {"mutants": [{**m, "status": "survived"} for m in samples[run]["mutants"]]}),
                (
                    run,
                    {
                        "mutants": [
                            {**m, "mutated_sha256": "0" * 64} for m in samples[run]["mutants"]
                        ]
                    },
                ),
                (run, {"source_sha256_after": {}}),
                (run, {"survived": False}),
                (run, {"kill_rate": 10**400}),
                (run, {"admits_real_cohorts": True}),
                (run, {"honesty_boundary": {}}),
                (ctrl, {"total_mutants": 1}),
                (ctrl, {"killed": 1}),
                (ctrl, {"kill_rate": 1.0}),
                (run, {"all_controls_passed": True}),
                (worker, {"entrypoint": "TestOneInput"}),
                (worker, {"corpus_executed": True}),
                ("fuzz_intake_and_manifest_parsers.json", {"corpus_executed": False}),
                (ctrl, {"controls": {}}),
                (ctrl, {"controls": None}),
                (
                    ctrl,
                    {
                        "controls": {
                            **samples[ctrl]["controls"],
                            "surviving_mutant_flagged": {"passed": True},
                        }
                    },
                ),
                (worker, {"target": "other.py"}),
                (worker, {"entrypoint": None}),
                (worker, {"iterations": 6}),
                (worker, {"seed": True}),
                (worker, {"inputs_executed": 1}),
                (worker, {"crash_count": -1}),
                (worker, {"non_finite_leakage_count": -1}),
                (worker, {"crashes": [{}]}),
            ]
            original = subprocess.run

            def reply(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
                if args[0] == "git":
                    return original(args, **kwargs)
                output = Path(args[args.index("--output") + 1])
                output.write_text(json.dumps(records[output.name]), encoding="utf-8")
                return subprocess.CompletedProcess(args, 0, "", "")

            records = dict(samples)
            for index, (name, changes) in enumerate(cases):
                with self.subTest(filename=name, fields=list(changes)):
                    records = {**samples, name: {**samples[name], **changes}}
                    with patch.object(subprocess, "run", side_effect=reply):
                        rc, observed = runner.run_qualify(
                            root / str(index), seed=17, iterations=5, repo_root=REPO_ROOT
                        )
                    self.assertFalse(observed["all_stages_passed"])
                    self.assertEqual(rc, 1)
                    self.assertFalse(observed["promotes_a05"])
                    if name == ctrl:
                        self.assertEqual(observed["mutation_summary"]["total_mutants"], 12)
                        self.assertEqual(observed["mutation_summary"]["killed_mutants"], 12)

            records = samples
            with (
                patch.object(subprocess, "run", side_effect=reply),
                patch.object(runner.audit, "apply_in_memory_mutation", side_effect=ValueError),
            ):
                rc, observed = runner.run_qualify(
                    root / "changed_source",
                    suite="mutation",
                    seed=17,
                    iterations=5,
                    repo_root=REPO_ROOT,
                )
            self.assertEqual(rc, 1)
            self.assertIn(
                "inconsistent_statistical_results", str(observed["mutation_summary"]["violations"])
            )

    def test_invalid_git_identity_stops_the_statistical_worker(self) -> None:
        with patch.object(subprocess, "check_output", return_value="not-a-revision"):
            with self.assertRaisesRegex(ValueError, "Invalid Git revision"):
                runner._checkout_revision(REPO_ROOT)

    def test_receipt_json_rejects_duplicate_properties_and_overflow(self) -> None:
        for text in ('{"result":{"killed":0,"killed":12}}', '{"elapsed":1e900}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                runner.loads_strict_json(text)

    def test_custom_worker_can_run_without_git_or_a_revision_argument(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a05_custom_") as tmp:
            base = Path(tmp)
            repo = base / "source"
            spec = runner.MutationStepSpec(
                name="custom",
                script_relpath="scripts/custom.py",
                mode="run",
                output_filename="custom.json",
                required_true_flags=("all_checks_passed",),
            )
            _write_script(
                repo / spec.script_relpath,
                "import json,sys\nfrom pathlib import Path\n"
                "assert '--source-revision' not in sys.argv\n"
                "out = Path(sys.argv[sys.argv.index('--output')+1])\n"
                "out.write_text(json.dumps({'all_checks_passed': True}), encoding='utf-8')\n",
            )
            rc, outcome = runner.run_qualify(
                base / "out", suite="mutation", repo_root=repo, mutation_steps=(spec,)
            )
            self.assertEqual(rc, 0)
            self.assertTrue(outcome["mutation_summary"]["passed"])

    def test_unversioned_checkout_cannot_claim_a_historical_statistical_run(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a05_no_base_") as tmp:
            base = Path(tmp)
            repo = base / "source"
            spec = runner.DEFAULT_MUTATION_STEPS[1]
            _write_script(repo / spec.script_relpath, "raise AssertionError('should not run')\n")
            rc, outcome = runner.run_qualify(
                base / "out", suite="mutation", repo_root=repo, mutation_steps=(spec,)
            )
            self.assertEqual(rc, 1)
            self.assertIn("revision", str(outcome["mutation_summary"]["violations"]))

    def test_caller_cwd_outside_repo_root_with_relative_output_dir(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a05_outside_cwd_") as outside_dir:
            outside = Path(outside_dir).resolve()
            rel_out = Path("nested/rel_out")
            env = dict(os.environ)
            env["PYTHONWARNINGS"] = "error"
            env.pop("PYTHONPATH", None)
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "a05_hosted_verification_runner.py"),
                    "qualify",
                    "--output-dir",
                    str(rel_out),
                    "--suite",
                    "fuzz",
                    "--seed",
                    "42",
                    "--iterations",
                    "10",
                ],
                cwd=str(outside),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            expected_receipt = outside / rel_out / runner.RECEIPT_FILENAME
            self.assertTrue(expected_receipt.is_file())
            self.assertFalse((REPO_ROOT / rel_out).exists())
            parsed = runner.loads_strict_json(proc.stdout)
            self.assertIsInstance(parsed, dict)
            assert isinstance(parsed, dict)
            self.assertTrue(parsed["all_stages_passed"])

    def test_exit_zero_mutation_stage_with_failed_authoritative_flags_fails(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a05_mut_fail_") as tmp_dir:
            fake_repo = Path(tmp_dir) / "repo"
            out_base = Path(tmp_dir) / "out"

            cases: list[tuple[str, dict[str, object], tuple[str, ...], bool, str]] = [
                (
                    "controls_false",
                    {"all_controls_passed": False, "promotes_a05": False},
                    ("all_controls_passed",),
                    False,
                    "authoritative_flag_failed:all_controls_passed",
                ),
                (
                    "checks_false",
                    {
                        "all_controls_passed": True,
                        "all_checks_passed": False,
                        "promotes_a05": False,
                    },
                    ("all_controls_passed",),
                    False,
                    "authoritative_flag_failed:all_checks_passed",
                ),
                (
                    "kill_rate_low",
                    {
                        "all_killed": True,
                        "all_bytes_unchanged": True,
                        "status": "failed",
                        "kill_rate": 0.75,
                        "promotes_a05": False,
                    },
                    ("all_killed", "all_bytes_unchanged"),
                    True,
                    "authoritative_kill_rate_failed:0.75",
                ),
                (
                    "promotes_true",
                    {"all_controls_passed": True, "promotes_a05": True},
                    ("all_controls_passed",),
                    False,
                    "promotion_flag_violation:promotes_a05=True",
                ),
            ]
            for name, payload, req_flags, req_rate, expected_substr in cases:
                with self.subTest(case=name):
                    script_rel = f"scripts/{name}.py"
                    _write_script(
                        fake_repo / script_rel,
                        (
                            "import json, sys\n"
                            "from pathlib import Path\n"
                            "out = Path(sys.argv[sys.argv.index('--output') + 1])\n"
                            f"out.write_text(json.dumps({payload!r}), encoding='utf-8')\n"
                        ),
                    )
                    spec = runner.MutationStepSpec(
                        name=name,
                        script_relpath=script_rel,
                        mode="verify-controls",
                        output_filename=f"{name}.json",
                        required_true_flags=req_flags,
                        require_kill_rate_one=req_rate,
                    )
                    rc, receipt = runner.run_qualify(
                        out_base / name,
                        suite="mutation",
                        repo_root=fake_repo,
                        mutation_steps=(spec,),
                    )
                    self.assertEqual(rc, 1)
                    self.assertFalse(receipt["all_stages_passed"])
                    self.assertTrue(
                        any(
                            expected_substr in v for v in receipt["mutation_summary"]["violations"]
                        ),
                        receipt["mutation_summary"]["violations"],
                    )

    def test_mutation_stage_nonfinite_json_root_types_missing_and_errors(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a05_mut_edge_") as tmp_dir:
            fake_repo = Path(tmp_dir) / "repo"
            out_base = Path(tmp_dir) / "out"

            # Non-finite JSON emitted by exit-0 script
            _write_script(
                fake_repo / "scripts/nan_step.py",
                (
                    "import sys\n"
                    "from pathlib import Path\n"
                    "out = Path(sys.argv[sys.argv.index('--output') + 1])\n"
                    'out.write_text(\'{"all_controls_passed": true, "kill_rate": NaN}\', '
                    "encoding='utf-8')\n"
                ),
            )
            # Non-object JSON root
            _write_script(
                fake_repo / "scripts/list_step.py",
                (
                    "import sys\n"
                    "from pathlib import Path\n"
                    "out = Path(sys.argv[sys.argv.index('--output') + 1])\n"
                    "out.write_text('[1, 2, 3]', encoding='utf-8')\n"
                ),
            )
            # Symlink artifact emitted
            sentinel = Path(tmp_dir) / "outside.json"
            sentinel.write_text('{"all_controls_passed": true}', encoding="utf-8")
            _write_script(
                fake_repo / "scripts/symlink_step.py",
                (
                    "import os, sys\n"
                    "from pathlib import Path\n"
                    "out = Path(sys.argv[sys.argv.index('--output') + 1])\n"
                    f"os.symlink({str(sentinel)!r}, out)\n"
                ),
            )
            # Exit non-zero without writing artifact
            _write_script(
                fake_repo / "scripts/nonzero_step.py",
                "import sys\nsys.exit(3)\n",
            )

            specs = (
                runner.MutationStepSpec(
                    name="missing_script",
                    script_relpath="scripts/does_not_exist.py",
                    mode="verify-controls",
                    output_filename="missing.json",
                    required_true_flags=("all_controls_passed",),
                ),
                runner.MutationStepSpec(
                    name="nan_step",
                    script_relpath="scripts/nan_step.py",
                    mode="verify-controls",
                    output_filename="nan.json",
                    required_true_flags=("all_controls_passed",),
                ),
                runner.MutationStepSpec(
                    name="list_step",
                    script_relpath="scripts/list_step.py",
                    mode="verify-controls",
                    output_filename="list.json",
                    required_true_flags=("all_controls_passed",),
                ),
                runner.MutationStepSpec(
                    name="symlink_step",
                    script_relpath="scripts/symlink_step.py",
                    mode="verify-controls",
                    output_filename="sym.json",
                    required_true_flags=("all_controls_passed",),
                ),
                runner.MutationStepSpec(
                    name="nonzero_step",
                    script_relpath="scripts/nonzero_step.py",
                    mode="verify-controls",
                    output_filename="nz.json",
                    required_true_flags=("all_controls_passed",),
                ),
            )
            rc, receipt = runner.run_qualify(
                out_base / "edge_cases",
                suite="mutation",
                repo_root=fake_repo,
                mutation_steps=specs,
            )
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["all_stages_passed"])
            self.assertFalse(receipt["strict_json_verified"])
            viols = receipt["mutation_summary"]["violations"]
            self.assertTrue(any("missing_mutation_script" in v for v in viols))
            self.assertTrue(any("strict_json_error:" in v for v in viols))
            self.assertTrue(any("root_not_object" in v for v in viols))
            self.assertTrue(any("symlink_artifact:" in v for v in viols))
            self.assertTrue(any("nonzero_exit_code:3" in v for v in viols))
            self.assertTrue(any("missing_artifact:" in v for v in viols))

            # Empty steps fail closed
            rc_empty, rec_empty = runner.run_qualify(
                out_base / "empty_steps",
                suite="mutation",
                repo_root=fake_repo,
                mutation_steps=(),
            )
            self.assertEqual(rc_empty, 1)
            self.assertIn(
                "no_mutation_steps_configured", rec_empty["mutation_summary"]["violations"]
            )

            # Timeout and OSError handling
            for err in (subprocess.TimeoutExpired(["py"], 1.0), OSError("exec failed")):
                label = type(err).__name__
                with patch.object(subprocess, "run", side_effect=err):
                    rc_err, rec_err = runner.run_qualify(
                        out_base / f"err_{label}",
                        suite="mutation",
                        repo_root=fake_repo,
                        mutation_steps=(specs[1],),
                    )
                self.assertEqual(rc_err, 1)
                self.assertEqual(rec_err["mutation_summary"]["steps"][0]["status"], "error")
                self.assertIn(
                    f"step_execution_error:{label}",
                    rec_err["mutation_summary"]["steps"][0]["violations"],
                )

    def test_unhandled_fuzz_crash_fails_stage_and_exits_nonzero(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a05_fuzz_crash_") as tmp_dir:
            fake_repo = Path(tmp_dir) / "repo"
            out_dir = Path(tmp_dir) / "out"

            _write_script(
                fake_repo / "fuzz/fuzz_crashing_target.py",
                (
                    "def fuzz_one_input(data: bytes) -> None:\n"
                    "    if data == b'':\n"
                    "        raise RuntimeError('unhandled parser crash')\n"
                ),
            )
            rc, receipt = runner.run_qualify(
                out_dir,
                suite="fuzz",
                seed=7,
                iterations=5,
                repo_root=fake_repo,
            )
            self.assertEqual(rc, 1)
            self.assertFalse(receipt["all_stages_passed"])
            self.assertFalse(receipt["fuzz_summary"]["passed"])
            self.assertEqual(receipt["fuzz_summary"]["total_crashes"], 1)
            self.assertTrue(
                any("unhandled_fuzz_crashes:1" in v for v in receipt["fuzz_summary"]["violations"])
            )

    def test_fuzz_worker_testoneinput_nonfinite_corpus_and_error_paths(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a05_fuzz_worker_") as tmp_dir:
            fake_repo = Path(tmp_dir) / "repo"
            out_base = Path(tmp_dir) / "out"

            # Atheris-compatible TestOneInput returning finite JSON dict
            _write_script(
                fake_repo / "fuzz/fuzz_testoneinput_ok.py",
                (
                    "def TestOneInput(data: bytes) -> dict[str, int]:\n"
                    "    return {'len': len(data)}\n"
                ),
            )
            # Target leaking non-finite float in return value
            _write_script(
                fake_repo / "fuzz/fuzz_nonfinite_return.py",
                (
                    "def fuzz_one_input(data: bytes) -> dict[str, float]:\n"
                    "    return {'leaked': float('nan')}\n"
                ),
            )
            # Target with crashing run_deterministic_corpus
            _write_script(
                fake_repo / "fuzz/fuzz_crashing_corpus.py",
                (
                    "def fuzz_one_input(data: bytes) -> None:\n"
                    "    return None\n"
                    "def run_deterministic_corpus(n_mutations: int = 1, seed: int = 0):\n"
                    "    raise ZeroDivisionError('corpus boom')\n"
                ),
            )
            # Target missing entrypoint
            _write_script(
                fake_repo / "fuzz/fuzz_no_entrypoint.py",
                "VALUE = 1\n",
            )
            # Non-file directory matching fuzz_*.py ignored by discovery
            (fake_repo / "fuzz/fuzz_ignored_dir.py").mkdir(parents=True, exist_ok=True)

            discovered = runner.discover_fuzz_targets(fake_repo)
            self.assertEqual(
                [t.name for t in discovered],
                [
                    "fuzz_crashing_corpus",
                    "fuzz_no_entrypoint",
                    "fuzz_nonfinite_return",
                    "fuzz_testoneinput_ok",
                ],
            )

            rc_ok, rec_ok = runner.run_qualify(
                out_base / "ok_testoneinput",
                suite="fuzz",
                seed=11,
                iterations=6,
                repo_root=fake_repo,
                fuzz_targets=(
                    runner.FuzzTargetSpec("fuzz_testoneinput_ok", "fuzz/fuzz_testoneinput_ok.py"),
                ),
            )
            self.assertEqual(rc_ok, 0)
            self.assertEqual(rec_ok["fuzz_summary"]["targets"][0]["entrypoint"], "TestOneInput")

            rc_bad, rec_bad = runner.run_qualify(
                out_base / "bad_targets",
                suite="fuzz",
                seed=11,
                iterations=6,
                repo_root=fake_repo,
                fuzz_targets=(
                    runner.FuzzTargetSpec("fuzz_nonfinite_return", "fuzz/fuzz_nonfinite_return.py"),
                    runner.FuzzTargetSpec("fuzz_crashing_corpus", "fuzz/fuzz_crashing_corpus.py"),
                    runner.FuzzTargetSpec("fuzz_no_entrypoint", "fuzz/fuzz_no_entrypoint.py"),
                    runner.FuzzTargetSpec("fuzz_missing", "fuzz/fuzz_missing.py"),
                ),
            )
            self.assertEqual(rc_bad, 1)
            self.assertEqual(rec_bad["fuzz_summary"]["total_non_finite_leakages"], 1)
            self.assertEqual(rec_bad["fuzz_summary"]["total_crashes"], 1)
            viols = rec_bad["fuzz_summary"]["violations"]
            self.assertTrue(any("non_finite_json_leakage:1" in v for v in viols))
            self.assertTrue(any("no_fuzz_inputs_executed" in v for v in viols))

            # Direct worker tests: symlink output, existing output, spec=None
            real_out = out_base / "direct_worker.json"
            real_out.parent.mkdir(parents=True, exist_ok=True)
            real_out.write_text("{}", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                runner.run_fuzz_worker(
                    fake_repo / "fuzz/fuzz_testoneinput_ok.py",
                    seed=1,
                    iterations=1,
                    output_path=real_out,
                )
            sym_out = out_base / "sym_worker.json"
            os.symlink(real_out, sym_out)
            with self.assertRaises(ValueError):
                runner.run_fuzz_worker(
                    fake_repo / "fuzz/fuzz_testoneinput_ok.py",
                    seed=1,
                    iterations=1,
                    output_path=sym_out,
                )

            with patch.object(importlib.util, "spec_from_file_location", return_value=None):
                rc_nospec, rep_nospec = runner.run_fuzz_worker(
                    fake_repo / "fuzz/fuzz_testoneinput_ok.py",
                    seed=1,
                    iterations=1,
                    output_path=out_base / "nospec.json",
                )
            self.assertEqual(rc_nospec, 1)
            self.assertIn("Unable to load fuzz module spec", str(rep_nospec["error"]))

            # Missing fuzz dir returns empty discovery -> fails closed
            empty_repo = Path(tmp_dir) / "empty_repo"
            empty_repo.mkdir()
            self.assertEqual(runner.discover_fuzz_targets(empty_repo), ())
            rc_nofuzz, rec_nofuzz = runner.run_qualify(
                out_base / "no_fuzz",
                suite="fuzz",
                seed=1,
                iterations=1,
                repo_root=empty_repo,
            )
            self.assertEqual(rc_nofuzz, 1)
            self.assertIn("no_fuzz_targets_discovered", rec_nofuzz["fuzz_summary"]["violations"])

            # Timeout and OSError in fuzz stage
            for err in (subprocess.TimeoutExpired(["py"], 1.0), OSError("spawn failed")):
                label = type(err).__name__
                with patch.object(subprocess, "run", side_effect=err):
                    rc_ferr, rec_ferr = runner.run_qualify(
                        out_base / f"ferr_{label}",
                        suite="fuzz",
                        seed=1,
                        iterations=1,
                        repo_root=fake_repo,
                        fuzz_targets=(
                            runner.FuzzTargetSpec(
                                "fuzz_testoneinput_ok", "fuzz/fuzz_testoneinput_ok.py"
                            ),
                        ),
                    )
                self.assertEqual(rc_ferr, 1)
                self.assertEqual(rec_ferr["fuzz_summary"]["targets"][0]["status"], "error")

    def test_symlink_overwrite_non_dir_and_cli_main(self) -> None:
        with tempfile.TemporaryDirectory(prefix="a05_paths_cli_") as tmp_dir:
            root = Path(tmp_dir)
            real_dir = root / "real"
            real_dir.mkdir()
            sym_dir = root / "sym_dir"
            os.symlink(real_dir, sym_dir)
            with self.assertRaises(ValueError):
                runner.run_qualify(sym_dir, suite="fuzz", repo_root=REPO_ROOT)

            regular_file = root / "not_a_dir"
            regular_file.write_text("hi", encoding="utf-8")
            with self.assertRaises(ValueError):
                runner.run_qualify(regular_file, suite="fuzz", repo_root=REPO_ROOT)

            # Existing receipt refused
            existing_receipt_dir = root / "has_receipt"
            existing_receipt_dir.mkdir()
            (existing_receipt_dir / runner.RECEIPT_FILENAME).write_text("{}", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                runner.run_qualify(existing_receipt_dir, suite="fuzz", repo_root=REPO_ROOT)

            # Existing mutation or fuzz stage dir refused
            existing_mut = root / "has_mut_dir"
            (existing_mut / "mutation").mkdir(parents=True)
            with self.assertRaises(FileExistsError):
                runner.run_qualify(existing_mut, suite="mutation", repo_root=REPO_ROOT)

            existing_fuzz = root / "has_fuzz_dir"
            (existing_fuzz / "fuzz").mkdir(parents=True)
            with self.assertRaises(FileExistsError):
                runner.run_qualify(existing_fuzz, suite="fuzz", repo_root=REPO_ROOT)

            # CLI main(): qualify success, _fuzz-worker success, invalid bounds -> exit 2
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = runner.main(
                    [
                        "qualify",
                        "--output-dir",
                        str(root / "cli_qualify"),
                        "--suite",
                        "fuzz",
                        "--seed",
                        "5",
                        "--iterations",
                        "5",
                    ]
                )
            self.assertEqual(rc, 0)
            self.assertTrue(runner.loads_strict_json(buf.getvalue()))

            buf_w = io.StringIO()
            with contextlib.redirect_stdout(buf_w):
                rc_w = runner.main(
                    [
                        "_fuzz-worker",
                        "--target",
                        str(REPO_ROOT / "fuzz/fuzz_qualification_parsers.py"),
                        "--seed",
                        "5",
                        "--iterations",
                        "5",
                        "--output",
                        str(root / "cli_worker.json"),
                    ]
                )
            self.assertEqual(rc_w, 0)
            self.assertTrue(runner.loads_strict_json(buf_w.getvalue()))

            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc_bad = runner.main(
                    [
                        "qualify",
                        "--output-dir",
                        str(root / "cli_bad"),
                        "--seed",
                        "-1",
                    ]
                )
            self.assertEqual(rc_bad, 2)
            self.assertIn("seed must be an integer >= 0", err_buf.getvalue())

            # Default argv path (argv=None) via sys.argv patch
            buf_argv = io.StringIO()
            with patch.object(
                sys,
                "argv",
                [
                    "a05_hosted_verification_runner.py",
                    "qualify",
                    "--output-dir",
                    str(root / "cli_sys_argv"),
                    "--suite",
                    "fuzz",
                    "--iterations",
                    "3",
                ],
            ):
                with contextlib.redirect_stdout(buf_argv):
                    self.assertEqual(runner.main(), 0)

    def test_in_process_worker_and_remaining_branches(self) -> None:
        # Exercise mode == 1 truncation branch (idx=6) in-process
        payloads = runner.generate_fuzz_payloads(seed=123, iterations=10)
        self.assertEqual(len(payloads), len(runner.EDGE_CASE_PAYLOADS) + 10)

        # Optional authoritative flag present and True (not in required_true_flags)
        self.assertEqual(
            runner._validate_authoritative_flags(
                {"all_controls_passed": True, "all_checks_passed": True},
                required_true_flags=("all_controls_passed",),
                require_kill_rate_one=False,
            ),
            [],
        )

        with tempfile.TemporaryDirectory(prefix="a05_inproc_worker_") as tmp_dir:
            root = Path(tmp_dir)
            fake_repo = root / "repo"
            out_dir = root / "out"

            # Direct in-process worker on missing target
            rc_miss, rep_miss = runner.run_fuzz_worker(
                fake_repo / "fuzz/missing.py",
                seed=1,
                iterations=2,
                output_path=out_dir / "miss.json",
            )
            self.assertEqual(rc_miss, 1)
            self.assertIn("missing or symlinked", str(rep_miss["error"]))

            # Direct in-process worker on target without entrypoint
            no_entry = _write_script(fake_repo / "fuzz/fuzz_none.py", "X = 1\n")
            rc_none, rep_none = runner.run_fuzz_worker(
                no_entry,
                seed=1,
                iterations=2,
                output_path=out_dir / "none.json",
            )
            self.assertEqual(rc_none, 1)
            self.assertIn("neither fuzz_one_input nor TestOneInput", str(rep_none["error"]))

            # Direct in-process worker on TestOneInput returning finite dict
            t_ok = _write_script(
                fake_repo / "fuzz/fuzz_t_ok.py",
                "def TestOneInput(data: bytes) -> dict[str, int]:\n    return {'n': len(data)}\n",
            )
            rc_tok, rep_tok = runner.run_fuzz_worker(
                t_ok,
                seed=1,
                iterations=2,
                output_path=out_dir / "t_ok.json",
            )
            self.assertEqual(rc_tok, 0)
            self.assertEqual(rep_tok["entrypoint"], "TestOneInput")

            # Direct in-process worker on crashing fuzz_one_input
            t_crash = _write_script(
                fake_repo / "fuzz/fuzz_t_crash.py",
                "def fuzz_one_input(data: bytes) -> None:\n    raise RuntimeError('boom')\n",
            )
            rc_tc, rep_tc = runner.run_fuzz_worker(
                t_crash,
                seed=1,
                iterations=2,
                output_path=out_dir / "t_crash.json",
            )
            self.assertEqual(rc_tc, 1)
            self.assertEqual(rep_tc["crash_count"], 1)

            # Direct in-process worker on non-finite return value
            t_nf = _write_script(
                fake_repo / "fuzz/fuzz_t_nf.py",
                "def fuzz_one_input(data: bytes) -> dict[str, float]:\n"
                "    return {'v': float('inf')}\n",
            )
            rc_nf, rep_nf = runner.run_fuzz_worker(
                t_nf,
                seed=1,
                iterations=2,
                output_path=out_dir / "t_nf.json",
            )
            self.assertEqual(rc_nf, 1)
            self.assertEqual(rep_nf["non_finite_leakage_count"], 1)

            # Direct in-process worker on real target with run_deterministic_corpus
            rc_real, rep_real = runner.run_fuzz_worker(
                REPO_ROOT / "fuzz/fuzz_intake_and_manifest_parsers.py",
                seed=1,
                iterations=5,
                output_path=out_dir / "real_intake.json",
            )
            self.assertEqual(rc_real, 0)
            self.assertTrue(rep_real["corpus_executed"])

            # Direct in-process worker on crashing run_deterministic_corpus
            t_cc = _write_script(
                fake_repo / "fuzz/fuzz_t_cc.py",
                (
                    "def fuzz_one_input(data: bytes) -> None:\n"
                    "    return None\n"
                    "def run_deterministic_corpus(n_mutations: int = 1, seed: int = 0):\n"
                    "    raise ValueError('corpus crash')\n"
                ),
            )
            rc_cc, rep_cc = runner.run_fuzz_worker(
                t_cc,
                seed=1,
                iterations=2,
                output_path=out_dir / "t_cc.json",
            )
            self.assertEqual(rc_cc, 1)
            self.assertEqual(rep_cc["crash_count"], 1)

            # Parent fuzz stage when worker exits 0 without writing artifact
            fake_completed = subprocess.CompletedProcess([], 0, "", "")
            with patch.object(subprocess, "run", return_value=fake_completed):
                rc_noart, rec_noart = runner.run_qualify(
                    out_dir / "no_worker_art",
                    suite="fuzz",
                    seed=1,
                    iterations=1,
                    repo_root=fake_repo,
                    fuzz_targets=(runner.FuzzTargetSpec("fuzz_t_ok", "fuzz/fuzz_t_ok.py"),),
                )
            self.assertEqual(rc_noart, 1)
            self.assertTrue(
                any("missing_artifact:" in v for v in rec_noart["fuzz_summary"]["violations"])
            )

            # Parent fuzz stage when worker writes non-int numeric fields
            def _write_weird_worker(
                cmd: list[str], **_kwargs: object
            ) -> subprocess.CompletedProcess[str]:
                out_file = Path(cmd[cmd.index("--output") + 1])
                out_file.write_text(
                    json.dumps(
                        {
                            "all_checks_passed": True,
                            "entrypoint": None,
                            "inputs_executed": "bad",
                            "crash_count": True,
                            "non_finite_leakage_count": None,
                            "promotes_a05": False,
                        }
                    ),
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(cmd, 0, "", "")

            with patch.object(subprocess, "run", side_effect=_write_weird_worker):
                rc_weird, rec_weird = runner.run_qualify(
                    out_dir / "weird_worker",
                    suite="fuzz",
                    seed=1,
                    iterations=1,
                    repo_root=fake_repo,
                    fuzz_targets=(runner.FuzzTargetSpec("fuzz_t_ok", "fuzz/fuzz_t_ok.py"),),
                )
            self.assertEqual(rc_weird, 1)
            self.assertTrue(
                any("no_fuzz_inputs_executed" in v for v in rec_weird["fuzz_summary"]["violations"])
            )

    def test_structured_seeds_cycle_across_all_families_independently_of_mode(self) -> None:
        # 25 iterations yield 5 mode==1 rounds (one per structured seed family).
        payloads_25 = runner.generate_fuzz_payloads(seed=20261216, iterations=25)
        mutated_25 = [blob for cat, blob in payloads_25 if cat == "prng_mutated_json"]
        self.assertEqual(len(mutated_25), len(runner._STRUCTURED_SEEDS))
        for round_idx, seed_bytes in enumerate(runner._STRUCTURED_SEEDS):
            blob = mutated_25[round_idx]
            self.assertGreaterEqual(len(blob), 1)
            self.assertLessEqual(len(blob), len(seed_bytes))
            diff = sum(a != b for a, b in zip(blob, seed_bytes[: len(blob)], strict=True))
            self.assertLessEqual(diff, 1)

        # 50 iterations yield 10 mode==1 rounds so every family gets both full and truncated forms.
        payloads_50 = runner.generate_fuzz_payloads(seed=20261216, iterations=50)
        mutated_50 = [blob for cat, blob in payloads_50 if cat == "prng_mutated_json"]
        self.assertEqual(len(mutated_50), 2 * len(runner._STRUCTURED_SEEDS))
        matched_full_families: set[int] = set()
        for idx, seed_bytes in enumerate(runner._STRUCTURED_SEEDS):
            if any(
                len(blob) == len(seed_bytes)
                and sum(a != b for a, b in zip(blob, seed_bytes, strict=True)) <= 1
                for blob in mutated_50
            ):
                matched_full_families.add(idx)
        self.assertEqual(matched_full_families, set(range(len(runner._STRUCTURED_SEEDS))))


if __name__ == "__main__":
    unittest.main()
