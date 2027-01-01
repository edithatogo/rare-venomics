"""Check the optional model job in Strict without adding PyYAML to the CPU job."""

from __future__ import annotations

import shlex
import sys
import unittest
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[2]


class CpuWorkflowPins(unittest.TestCase):
    """Keep each Linux environment on the interpreter used for its wheel lock."""

    def test_setup_precedes_install_and_matches_the_selected_cpu_lock(self):
        reranker = "tools/triage-reranker/requirements-linux-x64-py312.lock"
        litert = "tools/biomed-litert/requirements-linux-x64-py312.lock"
        for filename, job, lock in (
            ("advisory-triage.yml", "development-evaluation", reranker),
            ("dense-retrieval.yml", "preflight", litert),
            ("dense-retrieval.yml", "evaluate", reranker),
        ):
            with self.subTest(filename=filename, job=job):
                source = ROOT / ".github/workflows" / filename
                steps = yaml.load(source.read_text(), Loader=yaml.BaseLoader)["jobs"][job]["steps"]
                [setup] = [
                    s for s in steps if s.get("uses", "").startswith("actions/setup-python@")
                ]
                self.assertNotIn("if", setup)
                self.assertEqual(setup["with"]["python-version"], "3.12.16")
                [install] = [s for s in steps if "python -m venv " in s.get("run", "")]
                self.assertLess(steps.index(setup), steps.index(install))
                self.assertTrue((ROOT / lock).is_file())
                command = install["run"]
                self.assertIn("--require-hashes", command)
                self.assertIn("--only-binary=:all:", command)
                if job == "preflight":
                    self.assertIn(f"lock={lock}", command.splitlines())
                    self.assertIn('-r "$lock"', command)
                else:
                    self.assertIn(f"-r {lock}", command)

    def test_both_workers_check_the_lock_used_for_install(self):
        reranker = "tools/triage-reranker/requirements-linux-x64-py312.lock"
        gliner = "tools/triage-gliner/requirements.txt"
        guard = "scripts/check_cpu_lock.py"
        for workflow, job, lock, creator, worker, operation in (
            (
                "advisory-triage",
                "development-evaluation",
                reranker,
                'python -m venv "$RUNNER_TEMP/advisory-triage-venv"',
                '"$RUNNER_TEMP/advisory-triage-venv/bin/python"',
                "-m pip install",
            ),
            (
                "dense-retrieval",
                "evaluate",
                reranker,
                'python -m venv "$RUNNER_TEMP/dense-runtime"',
                '"$RUNNER_TEMP/dense-runtime/bin/python"',
                "-m pip install",
            ),
            (
                "dense-retrieval",
                "preflight",
                '"$lock"',
                'python -m venv "$envdir"',
                '"$python"',
                "-I -m pip",
            ),
            (
                "a07-gliner-shadow",
                "gliner-cpu",
                gliner,
                'uv venv --python python "$RUNNER_TEMP/gliner-runtime"',
                '"$RUNNER_TEMP/gliner-runtime/bin/python"',
                "uv pip sync",
            ),
        ):
            with self.subTest(workflow=workflow, job=job):
                source = ROOT / ".github/workflows" / f"{workflow}.yml"
                doc = yaml.load(source.read_text(), Loader=yaml.BaseLoader)
                for event in ("push", "pull_request"):
                    self.assertIn(guard, doc["on"][event]["paths"])
                [step] = [
                    step for step in doc["jobs"][job]["steps"] if creator in step.get("run", "")
                ]
                self.assertNotIn("continue-on-error", step)
                lines = [line.strip() for line in step["run"].splitlines()]
                outer = lines.index(f"python -IBS {guard} {lock}")
                inner = lines.index(f"{worker} -IBS {guard} {lock}")
                first = next(i for i, line in enumerate(lines) if operation in line)
                self.assertLess(lines.index("set -euo pipefail"), outer)
                self.assertLess(outer, lines.index(creator))
                self.assertLess(lines.index(creator), inner)
                self.assertLess(inner, first)
                if workflow == "a07-gliner-shadow":
                    self.assertTrue(lines[first].startswith(f"uv pip sync --python {worker} "))
                    self.assertIn(gliner, lines[first + 1 :])
                else:
                    self.assertTrue(lines[first].startswith(f"{worker} {operation} "))
                    self.assertIn(f"-r {lock}", " ".join(lines[first:]))
                if job == "preflight":
                    self.assertIn('python="$envdir/bin/python"', lines[:inner])

    def test_worker_and_lock_rejections(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            import check_cpu_lock as cpu
        self.assertEqual(len(cpu.LOCKS), 3)
        version_info = namedtuple("VersionInfo", "major minor micro releaselevel serial")
        stable = version_info(3, 12, 16, "final", 0)
        for lock, (version, _) in cpu.LOCKS.items():
            with (
                self.subTest(lock=lock),
                patch.object(cpu.platform, "machine", return_value="x86_64"),
                patch.object(cpu.sys, "platform", "linux"),
                patch.object(cpu.sys, "version_info", stable),
            ):
                with (
                    patch.object(cpu.sys, "version_info", (3, 15, 3)),
                    self.assertRaisesRegex(ValueError, "requires"),
                ):
                    cpu.verify(lock)
                with (
                    patch.object(
                        cpu.sys, "version_info", stable._replace(releaselevel="candidate", serial=1)
                    ),
                    self.assertRaisesRegex(ValueError, "requires"),
                ):
                    cpu.verify(lock)
                if len(version) == 3:
                    with (
                        patch.object(cpu.sys, "version_info", (3, 12, 15)),
                        self.assertRaisesRegex(ValueError, "requires"),
                    ):
                        cpu.verify(lock)
                with (
                    patch.object(cpu.platform, "machine", return_value="aarch64"),
                    self.assertRaisesRegex(ValueError, "requires"),
                ):
                    cpu.verify(lock)
                with (
                    patch.object(cpu.sys, "platform", "darwin"),
                    self.assertRaisesRegex(ValueError, "requires"),
                ):
                    cpu.verify(lock)
                with (
                    patch.object(cpu.sys, "implementation", SimpleNamespace(name="other")),
                    self.assertRaisesRegex(ValueError, "requires"),
                ):
                    cpu.verify(lock)
                cpu.verify(lock)
                with (
                    patch.object(Path, "read_bytes", return_value=b"altered"),
                    self.assertRaisesRegex(ValueError, "SHA-256"),
                ):
                    cpu.verify(lock)
                with (
                    patch.object(Path, "is_symlink", return_value=True),
                    self.assertRaisesRegex(ValueError, "SHA-256"),
                ):
                    cpu.verify(lock)
                with (
                    patch.object(Path, "is_file", return_value=False),
                    self.assertRaisesRegex(ValueError, "SHA-256"),
                ):
                    cpu.verify(lock)
        with self.assertRaisesRegex(ValueError, "Unrecognized"):
            cpu.verify("requirements.txt")


class GLiNERWorkflowTests(unittest.TestCase):
    def test_python_matches_the_cpu_lock_before_install(self):
        workflow = ROOT / ".github/workflows/a07-gliner-shadow.yml"
        jobs = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)["jobs"]
        steps = jobs["gliner-cpu"]["steps"]
        [setup] = [s for s in steps if s.get("uses", "").startswith("actions/setup-python@")]
        self.assertEqual(setup["with"]["python-version"], "3.12")

        lock = ROOT / "tools/triage-gliner/requirements.txt"
        [compile_line] = [
            line
            for line in lock.read_text().splitlines()
            if line.startswith("#") and "uv pip compile" in line
        ]
        tokens = shlex.split(compile_line)
        versions = [
            token.split("=", 1)[1] if "=" in token else tokens[i + 1]
            for i, token in enumerate(tokens)
            if token.partition("=")[0] == "--python-version"
        ]
        self.assertEqual(versions, ["3.12"])

        test_file = "scripts/tests/test_triage_gliner_runtime.py"
        [check] = [s for s in steps if test_file in s.get("run", "")]
        [install] = [s for s in steps if "uv pip sync" in s.get("run", "")]
        self.assertLess(steps.index(setup), steps.index(check))
        self.assertLess(steps.index(check), steps.index(install))
        self.assertNotIn("if", check)
        self.assertNotIn("continue-on-error", check)
        command = shlex.split(check["run"], comments=True)
        self.assertEqual(command[:3], ["python", "-m", "unittest"])
        self.assertIn(test_file, command[3:])
        # A unittest filter can select valid tests while skipping the guard.
        for arg in command[3:]:
            if arg not in ("-v", "--verbose"):
                self.assertRegex(arg, r"^scripts/tests/test_[a-zA-Z0-9_]+\.py$")

        create = 'uv venv --python python "$RUNNER_TEMP/gliner-runtime"'
        sync = 'uv pip sync --python "$RUNNER_TEMP/gliner-runtime/bin/python"'
        commands = [line.strip() for line in install["run"].splitlines()]
        [sync_index] = [i for i, line in enumerate(commands) if line.startswith(sync)]
        self.assertLess(commands.index(create), sync_index)
