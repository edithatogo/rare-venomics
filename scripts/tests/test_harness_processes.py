"""Invented unittest modules qualify process boundaries and coverage retention."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from coverage import CoverageData

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_harness_tests as harness


class HarnessProcessesTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.tests = self.root / "scripts/tests"
        self.tests.mkdir(parents=True)
        self.script = self.root / "scripts/run_harness_tests.py"
        shutil.copyfile(harness.__file__, self.script)
        self.events = self.root / "events.jsonl"
        self.coverage_file = self.root / ".coverage"
        configuration = self.root / ".coveragerc"
        configuration.write_text("[run]\nbranch = true\nsource = scripts\n", encoding="utf-8")
        self.environment = dict(os.environ)
        self.environment.update(
            PYTHONWARNINGS="error",
            COVERAGE_FILE=str(self.coverage_file),
            COVERAGE_RCFILE=str(configuration),
            HARNESS_FIXTURE_EVENTS=str(self.events),
        )

    def write_module(self, name: str, contents: str) -> None:
        (self.tests / f"{name}.py").write_text(textwrap.dedent(contents), encoding="utf-8")

    def write_case(self, name: str, action: str = "pass") -> None:
        self.write_module(
            name,
            f"""
            import json
            import os
            import unittest
            from pathlib import Path

            class InventedCase(unittest.TestCase):
                def test_marker(self):
                    with Path(os.environ["HARNESS_FIXTURE_EVENTS"]).open("a") as stream:
                        stream.write(json.dumps([{name!r}, os.getpid()]) + "\\n")
                    {action}
            """,
        )

    def run_script(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(self.script), *arguments],
            cwd=self.root,
            env=self.environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    def recorded_events(self) -> list[list[object]]:
        return [json.loads(line) for line in self.events.read_text().splitlines()]

    def test_process_isolation_preserves_private_stderr_and_executes_each_case_once(self) -> None:
        for name in harness.ISOLATED_MODULES:
            self.write_module(
                name,
                f"""
                import gc
                import json
                import os
                import unittest
                import warnings
                from pathlib import Path

                class InventedLegacyResource:
                    def __del__(self):
                        warnings.warn("invented legacy resource", ResourceWarning)

                class InventedCase(unittest.TestCase):
                    def test_resource(self):
                        gc.disable()
                        resource = InventedLegacyResource()
                        resource.cycle = resource
                        with Path(os.environ["HARNESS_FIXTURE_EVENTS"]).open("a") as stream:
                            stream.write(json.dumps([{name!r}, os.getpid()]) + "\\n")
                """,
            )
        self.write_module(
            "test_z_shared",
            """
            import gc
            import io
            import json
            import os
            import unittest
            from contextlib import redirect_stderr
            from pathlib import Path

            class InventedCase(unittest.TestCase):
                def record(self, name):
                    with Path(os.environ["HARNESS_FIXTURE_EVENTS"]).open("a") as stream:
                        stream.write(json.dumps([name, os.getpid()]) + "\\n")

                def test_first(self):
                    os.environ["HARNESS_SHARED_STATE"] = "preserved"
                    self.record("shared_first")

                def test_private_stderr(self):
                    self.maxDiff = None
                    self.assertEqual(os.environ["HARNESS_SHARED_STATE"], "preserved")
                    self.record("shared_second")
                    captured = io.StringIO()
                    with redirect_stderr(captured):
                        gc.collect()
                    self.assertEqual(captured.getvalue(), "")
            """,
        )
        baseline = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "scripts/tests", "-v"],
            cwd=self.root,
            env=self.environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertNotEqual(baseline.returncode, 0, baseline.stderr)
        self.assertIn("invented legacy resource", baseline.stderr)
        self.events.unlink()

        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ResourceWarning: invented legacy resource", result.stderr)
        events = self.recorded_events()
        self.assertCountEqual(
            [event[0] for event in events],
            [*harness.ISOLATED_MODULES, "shared_first", "shared_second"],
        )
        processes = dict(events)
        self.assertEqual(processes["shared_first"], processes["shared_second"])
        self.assertEqual(len(set(processes.values())), 3)

    def test_discovery_failure_does_not_skip_isolated_groups(self) -> None:
        self.write_module("test_broken", 'raise RuntimeError("invented import failure")\n')
        for name in harness.ISOLATED_MODULES:
            self.write_case(name)
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invented import failure", result.stderr)
        self.assertCountEqual(
            [event[0] for event in self.recorded_events()], harness.ISOLATED_MODULES
        )

    def test_abnormal_child_exit_does_not_skip_later_groups(self) -> None:
        self.write_case("test_shared_exit", "os._exit(7)")
        for name in harness.ISOLATED_MODULES:
            self.write_case(name)
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("shared: FAILED (7)", result.stdout)
        self.assertCountEqual(
            [event[0] for event in self.recorded_events()],
            ["test_shared_exit", *harness.ISOLATED_MODULES],
        )

    def test_coverage_retains_lines_from_all_three_processes(self) -> None:
        names = ("test_shared", *harness.ISOLATED_MODULES)
        for index, name in enumerate(names):
            helper = f"covered_fixture_{index}"
            self.write_module(helper, f"VALUE = {index}\n")
            self.write_case(name, f"from {helper} import VALUE; self.assertEqual(VALUE, {index})")
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = CoverageData(basename=str(self.coverage_file))
        data.read()
        for index in range(3):
            with self.subTest(group=index):
                self.assertIn(1, data.lines(str(self.tests / f"covered_fixture_{index}.py")) or [])

    def test_shared_discovery_excludes_only_exact_legacy_paths_before_import(self) -> None:
        for name in harness.ISOLATED_MODULES:
            self.write_module(name, 'raise RuntimeError("isolated import must not run here")')
        similar = harness.ISOLATED_MODULES[0] + "_fixture_extra"
        self.write_case(similar)
        nested = self.tests / "invented_harness_nested"
        nested.mkdir()
        (nested / "__init__.py").write_text("", encoding="utf-8")
        shutil.copyfile(self.tests / f"{similar}.py", nested / f"{harness.ISOLATED_MODULES[0]}.py")
        for name in (
            similar,
            "invented_harness_nested",
            f"invented_harness_nested.{harness.ISOLATED_MODULES[0]}",
        ):
            self.addCleanup(sys.modules.pop, name, None)
        output = io.StringIO()
        with (
            patch.object(harness, "ROOT", self.root),
            patch.object(sys, "path", list(sys.path)),
            patch.dict(os.environ, self.environment, clear=True),
            redirect_stderr(output),
        ):
            self.assertEqual(harness.main(["--group", "shared"]), 0, output.getvalue())
        self.assertEqual(len(self.recorded_events()), 2)
        self.assertNotIn("isolated import must not run here", output.getvalue())
        self.events.unlink()
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("isolated import must not run here", result.stderr)
        self.assertEqual(len(self.recorded_events()), 2)

    def test_isolated_import_failure_runs_once_and_later_groups_still_run(self) -> None:
        self.write_case("test_shared")
        self.write_case(harness.ISOLATED_MODULES[1])
        self.write_module(
            harness.ISOLATED_MODULES[0],
            """
            import json
            import os
            from pathlib import Path
            with Path(os.environ["HARNESS_FIXTURE_EVENTS"]).open("a") as stream:
                stream.write(json.dumps(["isolated_import", os.getpid()]) + "\\n")
            raise RuntimeError("invented isolated import failure")
            """,
        )
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invented isolated import failure", result.stderr)
        self.assertCountEqual(
            [event[0] for event in self.recorded_events()],
            ["test_shared", "isolated_import", harness.ISOLATED_MODULES[1]],
        )

    def test_isolated_load_tests_hooks_run_only_in_their_own_process(self) -> None:
        self.write_case("test_shared")
        for name in harness.ISOLATED_MODULES:
            self.write_case(name)
            path = self.tests / f"{name}.py"
            with path.open("a", encoding="utf-8") as stream:
                stream.write(
                    textwrap.dedent(
                        f"""

                        def load_tests(loader, tests, pattern):
                            with Path(os.environ["HARNESS_FIXTURE_EVENTS"]).open("a") as stream:
                                stream.write(json.dumps([{name + "_load"!r}, os.getpid()]) + "\\n")
                            return tests
                        """
                    )
                )
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        events = self.recorded_events()
        self.assertEqual(len(events), 5)
        processes = dict(events)
        for name in harness.ISOLATED_MODULES:
            self.assertEqual(processes[name], processes[name + "_load"])
            self.assertNotEqual(processes[name], processes["test_shared"])

    def test_child_entry_rejects_empty_discovery_and_retains_errors(self) -> None:
        output = io.StringIO()
        with (
            patch.object(harness, "ROOT", self.root),
            patch.object(sys, "path", list(sys.path)),
            redirect_stderr(output),
        ):
            self.assertEqual(harness.main(["--group", "shared"]), 1)
            self.assertEqual(harness.main(["--group", harness.ISOLATED_MODULES[0]]), 1)
            self.write_module(
                "test_unique_harness_import_failure", 'raise RuntimeError("fixture error")'
            )
            self.assertEqual(harness.main(["--group", "shared"]), 1)
        self.assertIn("No tests discovered", output.getvalue())
        self.assertIn("fixture error", output.getvalue())

    def test_parent_reports_spawn_errors_for_every_group(self) -> None:
        output, errors = io.StringIO(), io.StringIO()
        with (
            patch.object(harness, "ROOT", self.root),
            patch.object(sys, "executable", str(self.root / "missing-python")),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            self.assertEqual(harness.main([]), 1)
        self.assertEqual(errors.getvalue().count("FileNotFoundError"), 3)
        for group in ("shared", *harness.ISOLATED_MODULES):
            self.assertIn(f"{group}: FAILED", output.getvalue())

    def test_parent_returns_actual_group_outcomes(self) -> None:
        for name in ("test_shared_parent", *harness.ISOLATED_MODULES):
            self.write_case(name)
        with (
            patch.object(harness, "ROOT", self.root),
            patch.dict(os.environ, self.environment, clear=True),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(harness.main([]), 0)
            self.write_case(harness.ISOLATED_MODULES[0], 'self.fail("invented child failure")')
            self.assertEqual(harness.main([]), 1)
        self.assertEqual(len(self.recorded_events()), 6)


if __name__ == "__main__":
    unittest.main()
