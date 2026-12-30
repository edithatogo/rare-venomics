"""Exercise the read-only publisher prerequisite without network or provider access."""

import io
import json
import os
import runpy
import signal
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import publisher_gate_wait as wait
from test_publisher_strict_gate import SHA, context, payload, run_record

ROOT = Path(__file__).resolve().parents[2]
gate = wait.gate
LOCAL = ["git", "rev-parse", "HEAD"]
REMOTE = ["git", "ls-remote", "--exit-code", "origin", "refs/heads/main"]
CI = [
    "gh",
    "api",
    f"repos/{gate.REPOSITORY}/actions/workflows/ci.yml/runs?head_sha={SHA}&event=push&per_page=20",
]


def failure(cmd, status):
    message = (
        f"fatal: unable to access 'private': The requested URL returned error: {status}\n"
        if cmd == REMOTE
        else f"gh: private response (HTTP {status})"
    )
    return subprocess.CalledProcessError(128 if cmd == REMOTE else 1, cmd, stderr=message)


class PublisherReadTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, context(), clear=True))
        self.sleep = self.enterContext(patch.object(gate.time, "sleep"))
        self.clock = self.enterContext(patch.object(gate.time, "monotonic", return_value=100.0))
        self.run = self.enterContext(patch.object(gate.subprocess, "run"))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        self.remote = f"{SHA}\trefs/heads/main\n"
        self.valid = json.dumps(payload(run_record()))

    def queue(self, *actions):
        self.run.side_effect = [
            subprocess.CompletedProcess([], 0, stdout=action) if isinstance(action, str) else action
            for action in actions
        ]

    def test_recognises_only_known_service_statuses(self):
        for cmd, label in ((REMOTE, "remote main"), (CI, "Strict CI")):
            for status in (500, 502, 503, 504):
                self.assertEqual(wait.transient_read(failure(cmd, status), SHA), label)
            for status in (301, 400, 401, 403, 404, 408, 429, 501, 505):
                self.assertIsNone(wait.transient_read(failure(cmd, status), SHA))
        for cmd, code, msg in (
            (CI, 1, "gh: HTTP 503: busy"),
            (CI, 1, "HTTP 502: busy"),
            (REMOTE, 128, "remote: Service Unavailable\n" + failure(REMOTE, 503).stderr),
        ):
            self.assertIsNotNone(
                wait.transient_read(subprocess.CalledProcessError(code, cmd, stderr=msg), SHA)
            )

    def test_wrong_command_mixed_status_and_other_client_are_terminal(self):
        for error in (
            subprocess.TimeoutExpired(LOCAL, 30),
            subprocess.TimeoutExpired(CI[:-1] + ["unrelated"], 30),
            subprocess.TimeoutExpired(REMOTE[:-1] + ["refs/heads/other"], 30),
            subprocess.CalledProcessError(128, CI, stderr=failure(REMOTE, 503).stderr),
            subprocess.CalledProcessError(1, REMOTE, stderr=failure(CI, 503).stderr),
            subprocess.CalledProcessError(1, CI, stderr="gh: HTTP 403: forbidden (HTTP 503)"),
            subprocess.CalledProcessError(1, CI, stderr="HTTP 502: HTTP 429: later"),
            subprocess.CalledProcessError(1, CI, stderr="sensitive text\nHTTP 503: broken"),
            subprocess.CalledProcessError(
                128, REMOTE, stderr="remote: denied\n" + failure(REMOTE, 503).stderr
            ),
            subprocess.CalledProcessError(1, CI),
            subprocess.CalledProcessError(2, REMOTE),
        ):
            with (
                self.subTest(kind=type(error)),
                patch.object(gate, "wait_for_strict", side_effect=error) as check,
            ):
                with self.assertRaises(type(error)):
                    wait.prerequisite(SHA)
                check.assert_called_once_with(SHA)
                self.sleep.assert_not_called()

    def test_recovery_rechecks_the_full_gate_after_each_interruption(self):
        self.queue(
            SHA,
            failure(REMOTE, 503),
            SHA,
            self.remote,
            subprocess.TimeoutExpired(CI, 30),
            SHA,
            self.remote,
            self.valid,
            SHA,
            self.remote,
        )
        result = wait.prerequisite(SHA)
        self.assertEqual(result["strict_run_id"], 10)
        self.assertEqual(result["polls"], 1)
        self.assertFalse(result["scientific_admission"])
        self.assertEqual(self.sleep.call_args_list, [call(2), call(5)])
        self.assertEqual(
            [c.args[0] for c in self.run.call_args_list],
            [LOCAL, REMOTE, LOCAL, REMOTE, CI, LOCAL, REMOTE, CI, LOCAL, REMOTE],
        )
        self.assertNotIn("private", self.output.getvalue())

    def test_source_changes_during_recovery_prevent_a_pass(self):
        self.queue(
            SHA,
            self.remote,
            self.valid,
            SHA,
            subprocess.TimeoutExpired(REMOTE, 30),
            SHA,
            f"{'b' * 40}\trefs/heads/main",
        )
        with self.assertRaisesRegex(gate.GateError, "no longer current"):
            wait.prerequisite(SHA)
        self.sleep.assert_called_once_with(2)
        self.assertEqual(self.run.call_count, 7)

    def test_terminal_answers_do_not_repeat(self):
        for data, exception in (
            ("{", json.JSONDecodeError),
            (failure(CI, 403), subprocess.CalledProcessError),
            (json.dumps(payload(run_record(conclusion="failure"))), gate.GateError),
            (json.dumps(payload(run_record(head_sha="b" * 40))), gate.GateError),
        ):
            with self.subTest(kind=exception):
                self.queue(SHA, self.remote, data)
                with self.assertRaises(exception):
                    wait.prerequisite(SHA)
                self.assertEqual(self.run.call_count, 3)
                self.sleep.assert_not_called()
                self.run.reset_mock()

    def test_deadline_applies_before_start_before_sleep_and_after_the_final_read(self):
        finish = 100.0 + gate.WAIT_SECONDS
        with patch.object(gate, "wait_for_strict", return_value={"status": "passed"}) as check:
            self.clock.side_effect = (100, finish)
            with self.assertRaisesRegex(gate.GateError, "timed out"):
                wait.prerequisite(SHA)
            check.assert_not_called()
            for extra in (-0.0004, 0, 0.002):
                self.clock.side_effect = (100, 100, finish + extra)
                if extra < 0:
                    self.assertEqual(
                        wait.prerequisite(SHA)["elapsed_seconds"], round(finish + extra - 100, 3)
                    )
                else:
                    with self.assertRaisesRegex(gate.GateError, "timed out"):
                        wait.prerequisite(SHA)
            self.clock.side_effect = (100, 100, finish - 2)
            check.side_effect = failure(CI, 503)
            with self.assertRaisesRegex(gate.GateError, "timed out"):
                wait.prerequisite(SHA)
            self.sleep.assert_not_called()

    def test_exhaustion_records_no_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gate.json"
            self.queue(*([SHA, self.remote, failure(CI, 503)] * 3))
            result = wait.main(["--source-revision", SHA, "--receipt", str(path)])
            self.assertEqual(result, 1)
            receipt = json.loads(path.read_bytes())
            self.assertEqual(receipt["status"], "failed")
            self.assertEqual(receipt["failure_type"], "CalledProcessError")
            self.assertFalse(receipt["scientific_admission"])
            self.assertNotIn("private", self.output.getvalue() + path.read_text())
            self.assertEqual(self.sleep.call_args_list, [call(2), call(5)])
            self.assertEqual(self.run.call_count, 9)

    def test_single_alarm_covers_full_original_gate_even_while_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gate.json"
            original = signal.getsignal(signal.SIGALRM)

            def interrupt(*_, **_kwargs):
                signal.raise_signal(signal.SIGALRM)

            self.run.side_effect = interrupt
            self.assertEqual(wait.main(["--source-revision", SHA, "--receipt", str(path)]), 1)
            self.assertEqual(json.loads(path.read_bytes())["reason"], "Strict CI wait timed out")
            self.assertIs(signal.getsignal(signal.SIGALRM), original)
            self.assertEqual(signal.alarm(0), 0)

    def test_command_line_uses_the_original_gate_and_success_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "gate.json"
            self.queue(SHA, self.remote, self.valid, SHA, self.remote)
            with (
                patch.object(
                    sys, "argv", [wait.__file__, "--source-revision", SHA, "--receipt", str(path)]
                ),
                self.assertRaises(SystemExit) as result,
            ):
                runpy.run_path(wait.__file__, run_name="__main__")
            self.assertEqual(result.exception.code, 0)
            self.queue(SHA, self.remote, self.valid, SHA, self.remote)
            self.assertEqual(json.loads(path.read_bytes()), gate.wait_for_strict(SHA))

    def test_only_read_only_prerequisite_uses_recovery(self):
        workflow = (ROOT / ".github/workflows/publish-hf.yml").read_text()
        job = workflow.split("\n  strict-gate:\n", 1)[1].split("\n  catalogue-discovery:\n", 1)[0]
        wrapper = "uv run --no-project --python 3.15.2 python scripts/publisher_gate_wait.py"
        self.assertEqual(workflow.count("publisher_gate_wait.py"), 1)
        self.assertIn(wrapper, job)
        self.assertNotIn("id-token:", job)
        self.assertNotIn("secrets.", job)
        self.assertIn("actions: read", job)
