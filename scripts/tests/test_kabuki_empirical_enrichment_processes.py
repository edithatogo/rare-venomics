"""Exercise invented process groups only on Linux GitHub Actions runners."""

import contextlib
import json
import os
import signal
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import kabuki_empirical_enrichment as empirical  # noqa: E402

CHILD = """
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

root = Path(sys.argv[1])
mode = sys.argv[2]
role = sys.argv[3] if len(sys.argv) > 3 else "child"
os.umask(0o077)
if os.environ.get("RUSTUP_AUTO_INSTALL") != "0":
    raise RuntimeError("private commands must not auto-install a toolchain")

def term(_signum, _frame):
    (root / f"{role}.term").write_text("cleanup observed\\n", encoding="utf-8")

signal.signal(signal.SIGINT, signal.SIG_IGN)
signal.signal(signal.SIGTERM, term)
(root / f"{role}.pid").write_text(str(os.getpid()), encoding="utf-8")
print("invented private stdout", flush=True)
print("invented private stderr", file=sys.stderr, flush=True)
if mode in ("success", "nonzero"):
    raise SystemExit(0 if mode == "success" else 7)
if role == "child":
    grandchild = subprocess.Popen(
        [sys.executable, __file__, str(root), "block", "grandchild"]
    )
    deadline = time.monotonic() + 5
    while not (root / "grandchild.pid").exists():
        if time.monotonic() >= deadline:
            grandchild.kill()
            grandchild.wait(timeout=2)
            raise RuntimeError("invented grandchild did not start")
        time.sleep(0.01)
    (root / "ready").write_text("ready\\n", encoding="utf-8")
time.sleep(60)
"""

CONTROLLER = """
import json
import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from kabuki_empirical_enrichment import run_private

root = Path(sys.argv[2])
mode = sys.argv[3]
role = sys.argv[4]
child_environment = None
if mode.startswith("environment-"):
    mode = mode.removeprefix("environment-")
    child_environment = {"LD_LIBRARY_PATH": str(root)}
parent_environment = dict(os.environ)
os.umask(0o077)
folder = root / role
folder.mkdir(mode=0o700)
(root / f"{role}.pid").write_text(str(os.getpid()), encoding="utf-8")
for signum in (signal.SIGINT, signal.SIGTERM):
    signal.signal(signum, signal.SIG_IGN)
if mode == "nested":
    command = [sys.executable, __file__, sys.argv[1], str(root), "block", "inner"]
    seconds, grace = 30, 15
else:
    child_mode = mode if mode in ("success", "nonzero") else "block"
    command = [sys.executable, str(root / "child.py"), str(root), child_mode]
    seconds = 2 if mode == "timeout" else 20
    grace = 1 if mode == "timeout" or role == "inner" else 2
outcome = {"exception": None}
try:
    overrides = {} if child_environment is None else {"child_environment": child_environment}
    run_private(command, folder, "invented", seconds,
                termination_grace_seconds=grace, **overrides)
except BaseException as exc:
    outcome["exception"] = type(exc).__name__
finally:
    outcome["handlers_restored"] = all(
        signal.getsignal(signum) == signal.SIG_IGN
        for signum in (signal.SIGINT, signal.SIGTERM)
    )
    (root / f"{role}-result.json").write_text(json.dumps(outcome), encoding="utf-8")
    if child_environment is not None:
        (root / f"{role}-environment.json").write_text(
            json.dumps({"unchanged": dict(os.environ) == parent_environment}), encoding="utf-8"
        )
"""


@unittest.skipUnless(
    sys.platform == "linux" and os.environ.get("GITHUB_ACTIONS") == "true",
    "Invented process controls run only on Linux GitHub Actions",
)
class EmpiricalProcessControls(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.controllers = []
        self.cases = []
        self.addCleanup(self.cleanup_processes)

    @staticmethod
    def running(pid):
        try:
            status = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
        except FileNotFoundError:
            return False
        # A killed grandchild may briefly remain a zombie until init reaps it.
        return status.rsplit(")", 1)[1].split()[0] != "Z"

    @staticmethod
    def kill_group(pid):
        with contextlib.suppress(ProcessLookupError):
            # The leader may already have exited while its grandchild remains.
            os.killpg(pid, signal.SIGKILL)

    def cleanup_processes(self):
        # These IDs come only from subprocesses and marker files created by this test.
        for controller in self.controllers:
            self.kill_group(controller.pid)
        for folder in self.cases:
            for name in ("outer.pid", "inner.pid", "child.pid"):
                marker = folder / name
                if marker.exists():
                    with contextlib.suppress(ValueError):
                        self.kill_group(int(marker.read_text(encoding="utf-8")))
        for controller in self.controllers:
            controller.wait(timeout=3)

    def start(self, mode, name=None):
        folder = self.root / (name or mode)
        folder.mkdir(mode=0o700)
        self.cases.append(folder)
        for filename, source in (("child.py", CHILD), ("controller.py", CONTROLLER)):
            (folder / filename).write_text(textwrap.dedent(source), encoding="utf-8")
        controller = subprocess.Popen(
            [
                sys.executable,
                str(folder / "controller.py"),
                str(SCRIPTS),
                str(folder),
                mode,
                "outer",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env={**os.environ, "RUSTUP_AUTO_INSTALL": "1"},
        )
        self.controllers.append(controller)
        return folder, controller

    def wait_for(self, path, controller, seconds=6):
        deadline = time.monotonic() + seconds
        while not path.exists():
            self.assertIsNone(controller.poll(), f"controller exited before {path.name}")
            self.assertLess(time.monotonic(), deadline, f"deadline waiting for {path.name}")
            time.sleep(0.02)

    def finish(self, folder, controller, exception, status, exit_code):
        self.assertEqual(controller.wait(timeout=12), 0)
        result = json.loads((folder / "outer-result.json").read_text(encoding="utf-8"))
        self.assertEqual(result, {"exception": exception, "handlers_restored": True})
        receipt_path = folder / "outer/invented-execution.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(receipt["status"], status)
        self.assertEqual(receipt["exit_code"], exit_code)
        self.assertLess(receipt["elapsed_seconds"], 12)
        for path in (
            receipt_path,
            folder / "outer/invented.stdout",
            folder / "outer/invented.stderr",
        ):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        return receipt

    def assert_group_stopped(self, folder):
        pids = [
            int((folder / f"{name}.pid").read_text(encoding="utf-8"))
            for name in ("child", "grandchild")
        ]
        deadline = time.monotonic() + 3
        while any(self.running(pid) for pid in pids) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse(any(self.running(pid) for pid in pids), "invented descendant remains live")

    def test_success_and_nonzero_have_private_execution_evidence(self):
        for mode, exception, status, exit_code in (
            ("success", None, "succeeded", 0),
            ("nonzero", "ValueError", "failed", 7),
        ):
            with self.subTest(mode=mode):
                folder, controller = self.start(mode)
                receipt = self.finish(folder, controller, exception, status, exit_code)
                self.assertEqual(receipt["command"][0], sys.executable)
                self.assertEqual(receipt["timeout_seconds"], 20)
                for name in ("stdout", "stderr"):
                    self.assertEqual(
                        (folder / f"outer/invented.{name}").read_text(),
                        f"invented private {name}\n",
                    )

    def test_timeout_kills_resistant_child_and_grandchild(self):
        folder, controller = self.start("timeout")
        self.wait_for(folder / "ready", controller)
        receipt = self.finish(folder, controller, "TimeoutExpired", "timed_out", -signal.SIGKILL)
        self.assertEqual(receipt["timeout_seconds"], 2)
        self.assertEqual(receipt["termination_grace_seconds"], 1)
        self.assertTrue((folder / "child.term").exists())
        self.assertTrue((folder / "grandchild.term").exists())
        self.assert_group_stopped(folder)

    def test_sigint_and_sigterm_interrupt_without_leaving_descendants(self):
        for signum in (signal.SIGINT, signal.SIGTERM):
            with self.subTest(signal=signum):
                folder, controller = self.start("block", signum.name)
                self.wait_for(folder / "ready", controller)
                os.kill(controller.pid, signum)
                self.finish(folder, controller, "KeyboardInterrupt", "interrupted", -signal.SIGKILL)
                self.assert_group_stopped(folder)

    def test_repeated_cancellation_during_cleanup_is_ignored(self):
        folder, controller = self.start("block", "repeated")
        self.wait_for(folder / "ready", controller)
        os.kill(controller.pid, signal.SIGTERM)
        self.wait_for(folder / "child.term", controller)
        os.kill(controller.pid, signal.SIGINT)
        os.kill(controller.pid, signal.SIGTERM)
        self.finish(folder, controller, "KeyboardInterrupt", "interrupted", -signal.SIGKILL)
        self.assert_group_stopped(folder)

    def test_outer_cancellation_allows_nested_cleanup_to_finish(self):
        folder, controller = self.start("nested")
        self.wait_for(folder / "ready", controller)
        os.kill(controller.pid, signal.SIGTERM)
        outer = self.finish(folder, controller, "KeyboardInterrupt", "interrupted", 0)
        self.assertEqual(outer["termination_grace_seconds"], 15)
        inner_result = json.loads((folder / "inner-result.json").read_text(encoding="utf-8"))
        self.assertEqual(
            inner_result, {"exception": "KeyboardInterrupt", "handlers_restored": True}
        )
        inner = json.loads((folder / "inner/invented-execution.json").read_text(encoding="utf-8"))
        self.assertEqual(inner["status"], "interrupted")
        self.assertEqual(inner["exit_code"], -signal.SIGKILL)
        self.assertEqual(inner["termination_grace_seconds"], 1)
        self.assert_group_stopped(folder)

    def test_child_environment_is_explicit_and_does_not_leak_to_the_next_child(self):
        inherited = self.root / "inherited"
        captured = self.root / "captured"
        inherited.mkdir()
        captured.mkdir()
        observed_value = f"{captured}:{inherited}:{captured}"
        override = {"LD_LIBRARY_PATH": observed_value}
        command = [
            sys.executable,
            "-c",
            "import json,os; print(json.dumps({k:os.environ.get(k) for k in "
            "('LD_LIBRARY_PATH','RUSTUP_AUTO_INSTALL','KABUKI_INVENTED_ENV')}))",
        ]
        with (
            patch.dict(
                os.environ,
                {
                    "LD_LIBRARY_PATH": str(inherited),
                    "RUSTUP_AUTO_INSTALL": "1",
                    "KABUKI_INVENTED_ENV": "inherited-value",
                },
            ),
            patch.object(empirical.subprocess, "Popen", wraps=subprocess.Popen) as spawn,
        ):
            original = dict(os.environ)
            for label, kwargs, expected_value in (
                ("explicit", {"child_environment": override}, observed_value),
                ("default", {}, str(inherited)),
            ):
                folder = self.root / label
                folder.mkdir(mode=0o700)
                empirical.run_private(command, folder, label, 5, **kwargs)
                self.assertTrue(dict(os.environ) == original, "parent environment changed")
                self.assertEqual(override, {"LD_LIBRARY_PATH": observed_value})
                self.assertTrue(
                    spawn.call_args.kwargs["env"]
                    == {**original, "LD_LIBRARY_PATH": expected_value, "RUSTUP_AUTO_INSTALL": "0"},
                    "child environment differs from the exact permitted overlay",
                )
                observed = json.loads((folder / f"{label}.stdout").read_text())
                self.assertEqual(
                    observed,
                    {
                        "LD_LIBRARY_PATH": expected_value,
                        "RUSTUP_AUTO_INSTALL": "0",
                        "KABUKI_INVENTED_ENV": "inherited-value",
                    },
                )
                receipt = json.loads((folder / f"{label}-execution.json").read_text())
                self.assertEqual(receipt["status"], "succeeded")
                self.assertEqual(receipt["exit_code"], 0)
                self.assertTrue("environment" not in receipt, "receipt contains environment data")
                self.assertTrue(
                    "child_environment" not in receipt, "receipt contains child environment data"
                )
            self.assertEqual(spawn.call_count, 2)

    def test_child_environment_rejects_unknown_keys_and_unbounded_values_before_spawn(self):
        valid = str(self.root)
        invalid = [
            [],
            [("LD_LIBRARY_PATH", valid)],
            {},
            {"PATH": valid},
            {"LD_LIBRARY_PATH": valid, "LD_PRELOAD": valid},
            {"LD_LIBRARY_PATH": valid, "RUSTUP_AUTO_INSTALL": "1"},
            {"LD_LIBRARY_PATH": None},
            {"LD_LIBRARY_PATH": 1},
            {"LD_LIBRARY_PATH": False},
            {"LD_LIBRARY_PATH": ""},
            {"LD_LIBRARY_PATH": "/" + "x" * 4096},
            {"LD_LIBRARY_PATH": "/" + "\N{LATIN SMALL LETTER E WITH ACUTE}" * 2048},
            *({"LD_LIBRARY_PATH": valid + character} for character in ("\x00", "\n", "\t", "\x7f")),
        ]
        before = dict(os.environ)
        for index, value in enumerate(invalid):
            folder = self.root / f"invalid-environment-{index}"
            folder.mkdir(mode=0o700)
            with (
                self.subTest(value=value),
                patch.object(empirical.subprocess, "Popen") as spawn,
                self.assertRaises(ValueError),
            ):
                empirical.run_private(
                    [sys.executable, "-c", "raise SystemExit(0)"],
                    folder,
                    "invalid",
                    5,
                    child_environment=value,
                )
            self.assertEqual(spawn.call_count, 0, "invalid override reached process creation")
            self.assertTrue(dict(os.environ) == before, "invalid override changed parent state")

    def test_child_environment_preserves_nonzero_failure_and_parent_state(self):
        folder, controller = self.start("environment-nonzero")
        self.finish(folder, controller, "ValueError", "failed", 7)
        self.assertEqual(
            json.loads((folder / "outer-environment.json").read_text()), {"unchanged": True}
        )

    def test_child_environment_preserves_timeout_and_descendant_cleanup(self):
        folder, controller = self.start("environment-timeout")
        self.wait_for(folder / "ready", controller)
        self.finish(folder, controller, "TimeoutExpired", "timed_out", -signal.SIGKILL)
        self.assertEqual(
            json.loads((folder / "outer-environment.json").read_text()), {"unchanged": True}
        )
        self.assert_group_stopped(folder)


if __name__ == "__main__":
    unittest.main()
