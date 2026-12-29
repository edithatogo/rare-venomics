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

    def test_flat_suite_partitions_before_import_and_merges_all_worker_coverage(self) -> None:
        shared = ("test_a", "test_e", "test_f", "test_l", "test_m", "test_q", "test_r", "test_z")
        names = (*shared, *harness.ISOLATED_MODULES)
        for name in names:
            self.write_case(name)
            with (self.tests / f"{name}.py").open("a") as stream:
                stream.write(
                    'with Path(os.environ["HARNESS_FIXTURE_EVENTS"]).open("a") as stream:\n'
                    f'    stream.write(json.dumps(["import_{name}", os.getpid()]) + "\\n")\n'
                )
        previous = CoverageData(basename=str(self.coverage_file))
        previous.add_arcs({"earlier.py": {(-1, 1), (1, -1)}})
        previous.write()
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        events = self.recorded_events()
        self.assertCountEqual(
            [event[0] for event in events], [*names, *(f"import_{name}" for name in names)]
        )
        processes = dict(events)
        self.assertEqual(len(set(processes.values())), 6)
        for left, right in zip(shared[::2], shared[1::2], strict=True):
            self.assertEqual(processes[left], processes[right])
        data = CoverageData(basename=str(self.coverage_file))
        data.read()
        self.assertIn(1, data.lines("earlier.py") or [])
        for name in names:
            self.assertEqual(processes[name], processes[f"import_{name}"])
            self.assertTrue(data.arcs(str(self.tests / f"{name}.py")))

        self.events.unlink()
        self.write_case("test_f", "os._exit(7)")
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("shared-f: FAILED (7)", result.stdout)
        self.assertIn("test_z", dict(self.recorded_events()))
        self.assertIn(harness.ISOLATED_MODULES[-1], dict(self.recorded_events()))

    def test_worker_timeout_and_missing_coverage_cannot_pass(self) -> None:
        errors = io.StringIO()

        def no_execution(group, directory, deadline):
            if group == "shared":
                data = CoverageData(basename=directory / group)
                data.add_arcs({})
                data.touch_file(str(self.script))
                data.write()
            return 0

        with patch.object(harness, "ROOT", self.root), redirect_stderr(errors):
            with patch.object(
                harness.subprocess, "run", side_effect=subprocess.TimeoutExpired("test", 1)
            ):
                self.assertEqual(harness.run_worker("shared", self.root, 0), 124)
            with (
                patch.dict(os.environ, self.environment, clear=True),
                patch.object(harness, "run_worker", side_effect=no_execution),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(harness.main([]), 1)
        self.assertIn("timed out", errors.getvalue())
        self.assertEqual(errors.getvalue().count("No coverage"), 3)

    def test_publisher_workers_agree_on_inventory_and_run_every_case_once(self) -> None:
        publisher = self.root / "tools/hf-release/tests"
        publisher.mkdir(parents=True)
        module = publisher / "test_checks.py"
        module.write_text(
            "import json, os, unittest\nfrom pathlib import Path\n"
            "class Checks(unittest.TestCase):\n"
            + "".join(
                f"    def test_{i}(self):\n"
                '        with Path(os.environ["HARNESS_FIXTURE_EVENTS"]).open("a") as out:\n'
                f'            out.write(json.dumps([{i}, os.getpid()]) + "\\n")\n'
                for i in range(11)
            ),
            encoding="utf-8",
        )
        errors = io.StringIO()
        with (
            patch.object(harness, "ROOT", self.root),
            patch.dict(os.environ, self.environment, clear=True),
            redirect_stdout(io.StringIO()),
            redirect_stderr(errors),
        ):
            self.assertEqual(harness.main(["--publisher"]), 0, errors.getvalue())
        events = self.recorded_events()
        self.assertCountEqual([case for case, _ in events], range(11))
        self.assertEqual(len({pid for _, pid in events}), 4)

        with module.open("a", encoding="utf-8") as out:
            out.write(
                'if Path(os.environ["COVERAGE_FILE"]).name == "publisher-1":\n'
                "    del Checks.test_0\n"
            )
        with (
            patch.object(harness, "ROOT", self.root),
            patch.dict(os.environ, self.environment, clear=True),
            redirect_stdout(io.StringIO()),
            redirect_stderr(errors),
        ):
            self.assertEqual(harness.main(["--publisher"]), 1)
        self.assertIn("discovery differed", errors.getvalue())

    def test_zero_exit_and_early_stop_cannot_supply_completion(self) -> None:
        publisher = self.root / "tools/hf-release/tests"
        publisher.mkdir(parents=True)
        (publisher / "test_early.py").write_text(
            "import unittest\nclass Checks(unittest.TestCase):\n"
            "    @classmethod\n"
            "    def setUpClass(cls): raise SystemExit(0)\n"
            + "".join(f"    def test_{i}(self): pass\n" for i in range(8)),
            encoding="utf-8",
        )
        result = self.run_script("--publisher")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No completion receipt", result.stderr)
        self.write_module(
            "test_stop",
            """
            import unittest
            class Stop(unittest.TestCase):
                def run(self, result):
                    super().run(result)
                    result.stop()
                def test_first(self): pass
                def test_second(self): pass
            """,
        )
        self.addCleanup(sys.modules.pop, "test_stop", None)
        receipt = self.root / "completion.json"
        with (
            patch.object(harness, "ROOT", self.root),
            patch.object(sys, "path", list(sys.path)),
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(harness.run_group("shared", receipt), 1)
        self.assertFalse(receipt.exists())

    def test_publisher_discovery_errors_and_case_failures_are_retained(self) -> None:
        publisher = self.root / "tools/hf-release/tests"
        publisher.mkdir(parents=True)
        (publisher / "test_broken.py").write_text('raise ImportError("fixture import error")\n')
        (publisher / "test_groups.py").write_text(
            "import unittest\nclass Tests(unittest.TestCase):\n"
            "    def test_a(self): self.fail('fixture failure')\n"
            "    def test_b(self): pass\n"
            "    def test_c(self): pass\n"
        )
        result = self.run_script("--publisher")
        self.assertEqual(result.returncode, 1)
        self.assertIn("fixture import error", result.stderr)
        self.assertIn("fixture failure", result.stderr)
        self.assertIn("publisher-3: passed (0)", result.stdout)
        errors = io.StringIO()
        with (
            patch.object(harness, "ROOT", self.root),
            patch.object(sys, "path", list(sys.path)),
            patch.dict(os.environ, self.environment, clear=True),
            redirect_stderr(errors),
        ):
            self.addCleanup(sys.modules.pop, "test_groups", None)
            self.assertEqual(harness.main(["--group", "publisher-0"]), 1)
        self.assertIn("fixture import error", errors.getvalue())

    def test_shared_discovery_excludes_only_exact_legacy_paths_before_import(self) -> None:
        for name in harness.ISOLATED_MODULES:
            self.write_module(name, 'raise RuntimeError("isolated import must not run here")')
        similar = harness.ISOLATED_MODULES[0] + "_fixture_extra"
        self.write_case(similar)
        nested = self.tests / "invented_harness_nested"
        nested.mkdir()
        (nested / "__init__.py").write_text("", encoding="utf-8")
        with patch.object(harness, "ROOT", self.root):
            self.assertEqual(harness.shared_groups(), ("shared",))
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
