#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic transport tests; no network or native reference execution."""

from __future__ import annotations

import errno
import hashlib
import io
import json
import os
import socket
import sys
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay_technical_array_repair as replay

PAYLOAD = b"abc"
PIN: replay.Record = {"bytes": 3, "sha256": hashlib.sha256(PAYLOAD).hexdigest()}


@unittest.skipUnless(sys.platform == "linux", "Linux resource accounting")
class TechnicalCommandAccountingTests(unittest.TestCase):
    def test_direct_child_and_serial_wait_counters_remain_separate(self):
        rows: list[replay.Record] = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "out"
            replay.run_command(
                [sys.executable, "-I", "-S", "-c", "import os; print(os.getpid())"],
                root,
                output,
                rows,
                "invented",
                time.monotonic() + 30,
            )
            self.assertEqual(rows[0]["child_pid"], int(output.read_text()))
            self.assertEqual(rows[0]["stdout"]["sha256"], replay.digest(output))
            self.assertEqual(rows[0]["stderr"]["sha256"], hashlib.sha256(b"").hexdigest())
            self.assertNotEqual(rows[0]["child_pid"], os.getpid())
            self.assertEqual(rows[0]["parent_pid"], os.getpid())
            self.assertEqual(rows[0]["command_index"], 0)
            self.assertEqual(rows[0]["status"], "passed")
            counters = rows[0]["resource_observation"]
            self.assertIn("waited", counters["scope"])
            self.assertFalse(counters["performance_acceptance"])
            self.assertNotIn(directory, json.dumps(rows))
            with self.assertRaisesRegex(ValueError, "producer failed"):
                replay.run_command(
                    [sys.executable, "-I", "-S", "-c", "raise SystemExit(5)"],
                    root,
                    root / "failure",
                    rows,
                    "invented",
                    time.monotonic() + 30,
                )
            self.assertEqual(rows[1]["command_index"], 1)
            self.assertEqual(rows[1]["returncode"], 5)
            self.assertIsInstance(rows[1]["child_pid"], int)
            self.assertEqual(rows[1]["status"], "failed")
            self.assertFalse(rows[1]["resource_observation"]["performance_acceptance"])

    def test_timeout_records_the_reaped_exit_and_preserves_failure(self):
        rows: list[replay.Record] = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(replay.subprocess.TimeoutExpired):
                replay.run_command(
                    [sys.executable, "-I", "-S", "-c", "import time; time.sleep(30)"],
                    root,
                    root / "timeout",
                    rows,
                    "invented",
                    time.monotonic() + 0.35,
                )
            (row,) = rows
            self.assertEqual(row["status"], "timeout")
            self.assertEqual(row["returncode"], -replay.signal.SIGKILL)
            self.assertIsInstance(row["child_pid"], int)
            self.assertFalse(row["resource_observation"]["performance_acceptance"])
            with self.assertRaises(ChildProcessError):
                os.waitpid(row["child_pid"], os.WNOHANG)

    def test_unconfirmed_wait_cannot_supply_child_counters(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows: list[replay.Record] = []
            with (
                patch.object(replay.subprocess, "Popen") as spawn,
                patch.object(replay.os, "killpg") as stop,
                self.assertRaises(TimeoutError),
            ):
                child = spawn.return_value
                child.pid = 1234
                child.returncode = None
                child.wait.side_effect = [TimeoutError(), TimeoutError()]
                replay.run_command(
                    [sys.executable], root, root / "out", rows, "invented", time.monotonic() + 30
                )
            stop.assert_called_once_with(1234, replay.signal.SIGKILL)
            (row,) = rows
            self.assertEqual(row["status"], "timeout")
            self.assertIsNone(row["resource_observation"])
            self.assertIsNone(row["returncode"])

    def test_inconsistent_wait_result_cannot_establish_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows: list[replay.Record] = []
            with (
                patch.object(replay.subprocess, "Popen") as spawn,
                self.assertRaisesRegex(ValueError, "child accounting failed"),
            ):
                child = spawn.return_value
                child.pid = 1234
                child.returncode = None
                child.wait.return_value = 0
                replay.run_command(
                    [sys.executable], root, root / "out", rows, "invented", time.monotonic() + 30
                )
            self.assertEqual(rows[0]["status"], "failed")
            self.assertIsNone(rows[0]["resource_observation"])

    def test_output_hashing_does_not_extend_the_command_timer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows: list[replay.Record] = []
            clock = {"now": 5.0}
            original = hashlib.file_digest

            def read_log(*args):
                clock["now"] = 20.0
                return original(*args)

            def finish(**_kwargs):
                clock["now"] = 9.0
                return 0

            with (
                patch.object(replay.subprocess, "Popen") as spawn,
                patch.object(replay.time, "monotonic", side_effect=lambda: clock["now"]),
                patch.object(replay.hashlib, "file_digest", side_effect=read_log),
            ):
                child = spawn.return_value
                child.pid = 1234
                child.returncode = 0
                child.wait.side_effect = finish
                replay.run_command([sys.executable], root, root / "out", rows, "invented", 50)
            self.assertEqual(rows[0]["elapsed_seconds"], 4.0)

    def test_stale_output_cannot_be_claimed_on_exclusive_open_failure(self):
        for key, name in (("stdout", "out"), ("stderr", "out.stderr")):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as directory:
                rows: list[replay.Record] = []
                root = Path(directory)
                stale = root / name
                stale.write_bytes(b"previous run")
                with self.assertRaises(FileExistsError):
                    replay.run_command(
                        [sys.executable],
                        root,
                        root / "out",
                        rows,
                        "invented",
                        time.monotonic() + 30,
                    )
                self.assertEqual(stale.read_bytes(), b"previous run")
                self.assertNotIn(key, rows[0])
                self.assertIsNone(rows[0]["child_pid"])
                self.assertIsNone(rows[0]["resource_observation"])

    def test_invalid_child_counters_preserve_exit_and_original_failure(self):
        sample = dict(ru_utime=1.0, ru_stime=0.5, ru_inblock=1, ru_oublock=3, ru_maxrss=2)
        for code, delta in (
            (0, {"ru_stime": 0.0}),
            (0, {"ru_utime": float("nan")}),
            (0, {"ru_oublock": 4.5}),
            (0, {"ru_maxrss": 1}),
            (4, {"ru_inblock": False}),
        ):
            with self.subTest(code=code, delta=delta), tempfile.TemporaryDirectory() as directory:
                rows: list[replay.Record] = []
                root = Path(directory)
                with (
                    patch.object(
                        replay.resource,
                        "getrusage",
                        side_effect=[
                            SimpleNamespace(**sample),
                            SimpleNamespace(**(sample | delta)),
                        ],
                    ),
                    self.assertRaisesRegex(ValueError, "producer failed" if code else "accounting"),
                ):
                    replay.run_command(
                        [sys.executable, "-I", "-S", "-c", f"raise SystemExit({code})"],
                        root,
                        root / "out",
                        rows,
                        "invented",
                        time.monotonic() + 30,
                    )
                (row,) = rows
                self.assertEqual(row["returncode"], code)
                self.assertEqual(row["status"], "failed")
                self.assertIsNone(row["resource_observation"])
                self.assertEqual(row["accounting_error_type"], "ValueError")
                json.dumps(row, allow_nan=False)

    def test_profile_failure_keeps_primary_evidence_for_all_outcomes(self):
        for status in ("failed", "held", "passed"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                receipt = {"status": status, "platforms": {"case": {"status": status}}}
                exception = OSError if status == "failed" else None
                if exception:
                    receipt["error_type"] = exception.__name__
                with patch.object(replay.profiling, "PythonProfile") as fake:
                    fake.return_value.__exit__.side_effect = ValueError("invalid counter")
                    replay.finish_receipt(
                        root, receipt, time.monotonic(), fake.return_value, exception
                    )
                    fake.return_value.__exit__.assert_called_once_with(exception, None, None)
                recorded = json.loads((root / "receipt.json").read_text())
                self.assertEqual(recorded["platforms"], receipt["platforms"])
                self.assertEqual(recorded["status"], "held" if status == "held" else "failed")
                self.assertEqual(recorded["profile_error_type"], "ValueError")
                self.assertEqual(recorded["replay_status"], status)
                self.assertNotIn("python_profile_sha256", recorded)
                self.assertEqual(recorded.get("error_type"), "OSError" if exception else None)

    def test_main_keeps_failure_receipt_with_and_without_profiling(self):
        for profiles in (False, True):
            with self.subTest(profiles=profiles), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                for filename in (
                    "scripts/performance_profile.py",
                    "scripts/tests/performance_reference_profile.R",
                    "research/contracts/performance-workloads-v1.json",
                ):
                    path = root / filename
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("fixture")
                output = root / "artifacts" / "run"
                argv = ["--output", str(output)]
                for name in ("rscript", "r-source", "native-source", "c-adapter", "rust-adapter"):
                    argv.extend(["--" + name, "missing"])
                if profiles:
                    argv.append("--profiles")
                with (
                    patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "R_LIBS_USER": ""}),
                    patch.object(replay, "ROOT", root),
                    patch.object(replay.signal, "signal"),
                    patch.object(replay.signal, "setitimer"),
                    patch.object(replay, "replay_platform") as run,
                    patch("sys.stdout", io.StringIO()),
                ):
                    self.assertEqual(replay.main(argv), 1)
                    run.assert_not_called()
                doc = json.loads((output / "receipt.json").read_text())
                self.assertEqual(doc["status"], "failed")
                self.assertEqual(doc["error_type"], "ValueError")
                self.assertIn("R_LIBS_USER", doc["error"])
                self.assertEqual(doc["resource_schema_version"], 2)
                self.assertIn("reap the direct child", doc["limits"]["subprocess_cleanup"])
                self.assertFalse(doc["scientific_admission"])
                self.assertFalse(doc["parity_accepted"])
                self.assertEqual("python_profile_sha256" in doc, profiles)
                if profiles:
                    report = json.loads((output / "python-profile.json").read_text())
                    self.assertEqual(report["exception_type"], doc["error_type"])
                    self.assertEqual(report["process_id"], doc["process_id"])

    def test_held_replay_is_not_a_python_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "python-profile.json"
            profile = replay.profiling.PythonProfile(path)
            finish = replay.finish_receipt
            profile.__enter__()
            finish(root, {"status": "held"}, time.monotonic(), profile, None)
            doc = json.loads((root / "receipt.json").read_text())
            self.assertEqual(doc["status"], "held")
            self.assertEqual(doc["python_profile_sha256"], replay.digest(path))
            self.assertIsNone(json.loads(path.read_text())["exception_type"])

    def test_output_read_errors_do_not_mask_the_original_exit(self):
        for code in (0, 7):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as directory:
                rows: list[replay.Record] = []
                root = Path(directory)
                with (
                    patch.object(replay.hashlib, "file_digest", side_effect=[OSError, MemoryError]),
                    self.assertRaisesRegex(
                        ValueError, "producer failed" if code else "output accounting"
                    ),
                ):
                    replay.run_command(
                        [sys.executable, "-I", "-S", "-c", f"raise SystemExit({code})"],
                        root,
                        root / "out",
                        rows,
                        "invented",
                        time.monotonic() + 30,
                    )
                (row,) = rows
                self.assertEqual(row["status"], "failed")
                self.assertEqual(row["returncode"], code)
                self.assertNotIn("stdout", row)
                self.assertNotIn("stderr", row)
                self.assertCountEqual(row["output_accounting_errors"], ("stdout", "stderr"))
                self.assertCountEqual(
                    row["output_accounting_errors"].values(), ("OSError", "MemoryError")
                )

    def test_streamed_logs_match_bytes_and_keep_their_open_file_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            row: replay.Record = {}
            target = root / "out"
            data = b"fixture" * 65536
            with replay.command_log(row, "stdout", target) as stream:
                stream.write(data)
                target.rename(root / "original")
                target.write_bytes(b"replacement")
            self.assertEqual(
                row["stdout"], {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            )

    def test_failed_spawn_cannot_claim_child_counters(self):
        rows: list[replay.Record] = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(replay.subprocess, "Popen", side_effect=OSError),
                self.assertRaises(OSError),
            ):
                replay.run_command(
                    [sys.executable], root, root / "out", rows, "invented", time.monotonic() + 30
                )
            self.assertEqual(rows[0]["status"], "failed")
            self.assertIsNone(rows[0]["child_pid"])
            self.assertIsNone(rows[0]["resource_observation"])


class TechnicalReplayTransportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.target = Path(self.temporary.name) / "invented.idat"
        self.source = replay.acquisition.Source(
            "invented",
            "invented.idat",
            "https://example.invalid/invented.idat",
            PIN["bytes"],
            PIN["sha256"],
        )
        self.batch = replay.acquisition.Batch(
            "invented",
            "test-only",
            "invented-ledger",
            "0" * 64,
            "1" * 64,
            (self.source,),
            {"max_object_bytes": 100, "timeout_seconds": 120, "retries": 0},
        )
        self.evidence: list[replay.Record] = []
        self.clock = 0.0
        timer = patch.object(replay.time, "monotonic", side_effect=lambda: self.clock)
        sleeper = patch.object(replay.time, "sleep", side_effect=self.advance)
        timer.start()
        self.sleep = sleeper.start()
        self.addCleanup(timer.stop)
        self.addCleanup(sleeper.stop)

    def advance(self, seconds: float) -> None:
        self.clock += seconds

    def receive(self, deadline: float = 30.0) -> None:
        replay.download_with_receipt(
            self.source,
            self.target,
            self.batch,
            PIN,
            self.evidence,
            deadline,
        )

    def succeed(self, source, target, batch) -> None:
        self.assertEqual(source, self.source)
        self.assertFalse(target.exists())
        self.assertEqual(batch.sources, (self.source,))
        self.assertEqual(batch.limits["retries"], 0)
        self.assertGreaterEqual(batch.limits["timeout_seconds"], 1)
        self.assertLessEqual(batch.limits["timeout_seconds"], 120)
        target.write_bytes(PAYLOAD)

    def test_first_attempt_keeps_exact_source_and_identity(self) -> None:
        with patch.object(replay.acquisition, "download", side_effect=self.succeed) as download:
            self.receive()
        self.assertEqual(download.call_count, 1)
        self.sleep.assert_not_called()
        row = self.evidence[0]
        self.assertEqual(row["source_url"], self.source.url)
        self.assertEqual(row["expected_sha256"], PIN["sha256"])
        self.assertFalse(row["mirror_used"])
        self.assertEqual(row["status"], "passed")
        self.assertEqual(len(row["attempts"]), 1)
        self.assertEqual(row["attempts"][0]["observed_bytes"], 3)
        self.assertEqual(row["attempts"][0]["observed_sha256"], PIN["sha256"])

    def test_transient_failure_is_retained_before_success(self) -> None:
        calls = 0

        def transport(source, target, batch) -> None:
            nonlocal calls
            calls += 1
            if calls == 1:
                target.write_bytes(b"a")
                raise urllib.error.URLError(
                    ConnectionRefusedError(errno.ECONNREFUSED, "invented refusal")
                )
            self.succeed(source, target, batch)

        with patch.object(replay.acquisition, "download", side_effect=transport):
            self.receive()
        row = self.evidence[0]
        self.assertEqual(row["status"], "passed")
        self.assertEqual(len(row["attempts"]), 2)
        failed, succeeded = row["attempts"]
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["error_type"], "URLError")
        self.assertEqual(failed["reason_type"], "ConnectionRefusedError")
        self.assertEqual(failed["errno"], errno.ECONNREFUSED)
        self.assertTrue(failed["retryable"])
        self.assertEqual(failed["observed_bytes"], 1)
        self.assertEqual(failed["observed_sha256"], hashlib.sha256(b"a").hexdigest())
        self.assertEqual(failed["retry_delay_seconds"], 1)
        self.assertEqual(succeeded["status"], "passed")
        self.assertEqual(succeeded["observed_sha256"], PIN["sha256"])
        self.sleep.assert_called_once_with(1)

    def test_repeated_refusal_has_three_attempts_and_bounded_delays(self) -> None:
        failure = urllib.error.URLError(ConnectionRefusedError(errno.ECONNREFUSED, "refused"))
        with (
            patch.object(replay.acquisition, "download", side_effect=failure) as download,
            self.assertRaises(urllib.error.URLError),
        ):
            self.receive(deadline=10.0)
        self.assertEqual(download.call_count, 3)
        self.assertEqual(self.sleep.call_args_list, [call(1), call(2)])
        attempts = self.evidence[0]["attempts"]
        self.assertEqual([item["number"] for item in attempts], [1, 2, 3])
        self.assertEqual([item["timeout_seconds"] for item in attempts], [10, 9, 7])
        self.assertTrue(all(item["status"] == "failed" for item in attempts))
        self.assertEqual(self.evidence[0]["status"], "failed")
        self.assertFalse(self.target.exists())

    def test_changed_identity_is_permanent_and_partial_file_is_removed(self) -> None:
        for payload in (b"bad", b"ab", b"abcd"):
            with self.subTest(payload=payload):
                self.evidence.clear()

                def changed(_source, target, _batch, payload=payload) -> None:
                    target.write_bytes(payload)

                with (
                    patch.object(replay.acquisition, "download", side_effect=changed) as download,
                    self.assertRaises(ValueError),
                ):
                    self.receive()
                self.assertEqual(download.call_count, 1)
                self.assertFalse(self.target.exists())
                failed = self.evidence[0]["attempts"][0]
                self.assertFalse(failed["retryable"])
                self.assertEqual(failed["error_type"], "ValueError")
                self.assertEqual(failed["observed_bytes"], len(payload))
                if len(payload) > PIN["bytes"]:
                    self.assertEqual(failed["identity_status"], "unavailable")
                    self.assertNotIn("observed_sha256", failed)
                else:
                    self.assertEqual(failed["observed_sha256"], hashlib.sha256(payload).hexdigest())
        self.sleep.assert_not_called()

    def test_redirect_and_permanent_http_errors_are_not_retried(self) -> None:
        for status in (301, 302, 400, 401, 403, 404):
            with self.subTest(status=status):
                self.evidence.clear()
                failure = urllib.error.HTTPError(
                    self.source.url, status, "invented response", None, None
                )
                with (
                    patch.object(replay.acquisition, "download", side_effect=failure) as download,
                    self.assertRaises(urllib.error.HTTPError),
                ):
                    self.receive()
                self.assertEqual(download.call_count, 1)
                failed = self.evidence[0]["attempts"][0]
                self.assertFalse(failed["retryable"])
                self.assertEqual(failed["http_status"], status)
        self.sleep.assert_not_called()

    def test_local_permission_failure_is_not_retried(self) -> None:
        failure = PermissionError(errno.EACCES, "invented local permission failure")
        with (
            patch.object(replay.acquisition, "download", side_effect=failure) as download,
            self.assertRaises(PermissionError),
        ):
            self.receive()
        self.assertEqual(download.call_count, 1)
        self.assertFalse(self.evidence[0]["attempts"][0]["retryable"])
        self.sleep.assert_not_called()

    def test_transient_http_error_remains_visible_after_success(self) -> None:
        failure = urllib.error.HTTPError(
            self.source.url, 503, "invented temporary response", None, None
        )
        calls = 0

        def transport(source, target, batch) -> None:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise failure
            self.succeed(source, target, batch)

        with patch.object(replay.acquisition, "download", side_effect=transport):
            self.receive()
        self.assertEqual(self.evidence[0]["attempts"][0]["http_status"], 503)
        self.assertEqual(self.evidence[0]["attempts"][0]["status"], "failed")
        self.assertEqual(self.evidence[0]["attempts"][1]["status"], "passed")

    def test_outer_deadline_prevents_starting_or_waiting_for_more_attempts(self) -> None:
        with (
            patch.object(replay.acquisition, "download") as download,
            self.assertRaises(TimeoutError),
        ):
            self.receive(deadline=0.5)
        download.assert_not_called()
        self.assertEqual(self.evidence[0]["attempts"], [])
        self.assertEqual(self.evidence[0]["failure_reason"], "download_budget_exhausted")

        self.evidence.clear()
        failure = urllib.error.URLError(ConnectionRefusedError(errno.ECONNREFUSED, "refused"))
        with (
            patch.object(replay.acquisition, "download", side_effect=failure) as download,
            self.assertRaises(urllib.error.URLError),
        ):
            self.receive(deadline=1.5)
        self.assertEqual(download.call_count, 1)
        self.assertEqual(self.evidence[0]["attempts"][0]["timeout_seconds"], 1)
        self.assertEqual(self.evidence[0]["failure_reason"], "download_budget_exhausted")
        self.sleep.assert_not_called()

    def test_time_spent_in_transfer_uses_the_same_total_budget(self) -> None:
        def exhausted(_source, _target, _batch) -> None:
            self.clock = 120.0
            raise urllib.error.URLError(TimeoutError("invented transfer timeout"))

        with (
            patch.object(replay.acquisition, "download", side_effect=exhausted) as download,
            self.assertRaises(urllib.error.URLError),
        ):
            self.receive(deadline=1000.0)
        self.assertEqual(download.call_count, 1)
        self.assertEqual(self.evidence[0]["elapsed_seconds"], 120.0)
        self.assertEqual(self.evidence[0]["failure_reason"], "download_budget_exhausted")
        self.sleep.assert_not_called()

    def test_valid_bytes_arriving_after_shared_deadline_are_not_accepted(self) -> None:
        def late(source, target, batch) -> None:
            self.succeed(source, target, batch)
            self.clock = 120.0

        with (
            patch.object(replay.acquisition, "download", side_effect=late) as download,
            self.assertRaises(ValueError),
        ):
            self.receive(deadline=1000.0)
        self.assertEqual(download.call_count, 1)
        self.assertEqual(self.evidence[0]["status"], "failed")
        self.assertEqual(self.evidence[0]["attempts"][0]["observed_sha256"], PIN["sha256"])
        self.assertFalse(self.target.exists())
        self.sleep.assert_not_called()

    def test_evidence_hashing_streams_with_bounded_read_sizes(self) -> None:
        payload = b"x" * (replay.IDENTITY_CHUNK_BYTES + 7)
        self.target.write_bytes(payload)
        observation: replay.Record = {}
        original_read = os.read
        with patch.object(replay.os, "read", wraps=original_read) as read:
            self.assertTrue(
                replay.record_downloaded_identity(self.target, observation, len(payload))
            )
        self.assertGreaterEqual(read.call_count, 2)
        self.assertTrue(
            all(0 < item.args[1] <= replay.IDENTITY_CHUNK_BYTES for item in read.call_args_list)
        )
        self.assertEqual(observation["identity_status"], "available")
        self.assertEqual(observation["observed_bytes"], len(payload))
        self.assertEqual(observation["observed_sha256"], hashlib.sha256(payload).hexdigest())

    def test_failure_identity_rejects_symlink_and_linked_ancestry_without_reads(self) -> None:
        root = Path(self.temporary.name)
        external = root / "external"
        external.write_bytes(PAYLOAD)
        self.target.symlink_to(external)
        leaf: replay.Record = {}
        with patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read:
            self.assertFalse(replay.record_downloaded_identity(self.target, leaf, 3))
        read.assert_not_called()
        self.assertEqual(leaf["identity_status"], "unavailable")
        self.assertNotIn("observed_sha256", leaf)
        self.assertTrue(replay.remove_download_partial(self.target, leaf))
        self.assertFalse(self.target.is_symlink())
        self.assertEqual(external.read_bytes(), PAYLOAD)

        outside = root / "outside"
        outside.mkdir()
        (outside / "payload").write_bytes(PAYLOAD)
        linked = root / "linked"
        linked.symlink_to(outside, target_is_directory=True)
        ancestry: replay.Record = {}
        with patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read:
            self.assertFalse(replay.record_downloaded_identity(linked / "payload", ancestry, 3))
        read.assert_not_called()
        self.assertFalse(replay.remove_download_partial(linked / "payload", ancestry))
        self.assertEqual(ancestry["cleanup_status"], "failed")
        self.assertEqual((outside / "payload").read_bytes(), PAYLOAD)

    def test_nonregular_and_hardlinked_targets_are_not_hashed(self) -> None:
        self.target.mkdir()
        directory: replay.Record = {}
        with patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read:
            self.assertFalse(replay.record_downloaded_identity(self.target, directory, 3))
        read.assert_not_called()
        self.assertNotIn("observed_sha256", directory)
        self.target.rmdir()

        os.mkfifo(self.target)
        fifo: replay.Record = {}
        with patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read:
            self.assertFalse(replay.record_downloaded_identity(self.target, fifo, 3))
        read.assert_not_called()
        self.assertTrue(replay.remove_download_partial(self.target, fifo))

        external = Path(self.temporary.name) / "hardlink-source"
        external.write_bytes(PAYLOAD)
        os.link(external, self.target)
        linked: replay.Record = {}
        with patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read:
            self.assertFalse(replay.record_downloaded_identity(self.target, linked, 3))
        read.assert_not_called()
        self.assertTrue(replay.remove_download_partial(self.target, linked))
        self.assertEqual(external.read_bytes(), PAYLOAD)

    def test_oversize_evidence_is_rejected_before_hash_or_read(self) -> None:
        self.target.write_bytes(b"abcd")
        observation: replay.Record = {}
        with (
            patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read,
            patch.object(replay.hashlib, "sha256") as checksum,
        ):
            self.assertFalse(replay.record_downloaded_identity(self.target, observation, 3))
        read.assert_not_called()
        checksum.assert_not_called()
        self.assertEqual(observation["identity_status"], "unavailable")
        self.assertEqual(observation["observed_bytes"], 4)
        self.assertNotIn("observed_sha256", observation)
        self.assertTrue(replay.remove_download_partial(self.target, observation))

    def test_capture_hash_failure_keeps_original_error_and_removes_every_partial(self) -> None:
        original = urllib.error.URLError(ConnectionRefusedError(errno.ECONNREFUSED, "refused"))

        def partial(_source, target, _batch) -> None:
            self.assertFalse(target.exists())
            target.write_bytes(b"a")
            raise original

        with (
            patch.object(replay.acquisition, "download", side_effect=partial) as download,
            patch.object(
                replay.hashlib,
                "sha256",
                side_effect=RuntimeError("invented hash failure"),
            ),
            self.assertRaises(urllib.error.URLError) as caught,
        ):
            self.receive()
        self.assertIs(caught.exception, original)
        self.assertEqual(download.call_count, 3)
        self.assertFalse(self.target.exists())
        for attempt in self.evidence[0]["attempts"]:
            self.assertEqual(attempt["error_type"], "URLError")
            self.assertEqual(attempt["errno"], errno.ECONNREFUSED)
            self.assertTrue(attempt["retryable"])
            self.assertEqual(attempt["identity_status"], "unavailable")
            self.assertEqual(attempt["identity_error_type"], "RuntimeError")
            self.assertNotIn("observed_sha256", attempt)
            self.assertEqual(attempt["cleanup_status"], "removed")

    def test_capture_read_failure_prevents_acceptance_and_removes_partial(self) -> None:
        with (
            patch.object(replay.acquisition, "download", side_effect=self.succeed) as download,
            patch.object(
                replay.os,
                "read",
                side_effect=OSError(errno.EIO, "invented read failure"),
            ),
            self.assertRaises(ValueError),
        ):
            self.receive()
        self.assertEqual(download.call_count, 1)
        self.assertFalse(self.target.exists())
        attempt = self.evidence[0]["attempts"][0]
        self.assertEqual(attempt["status"], "failed")
        self.assertFalse(attempt["retryable"])
        self.assertEqual(attempt["identity_status"], "unavailable")
        self.assertEqual(attempt["identity_errno"], errno.EIO)
        self.assertEqual(attempt["cleanup_status"], "removed")
        self.sleep.assert_not_called()

    def test_http_response_is_closed_before_retry_and_final_failure(self) -> None:
        for status in (503, 403):
            with self.subTest(status=status):
                self.evidence.clear()
                self.target.unlink(missing_ok=True)
                body = io.BytesIO(b"invented response")
                original = urllib.error.HTTPError(self.source.url, status, "response", None, body)
                calls = 0

                def transport(source, target, batch, original=original, body=body) -> None:
                    nonlocal calls
                    calls += 1
                    if calls == 1:
                        raise original
                    self.assertTrue(body.closed)
                    self.succeed(source, target, batch)

                with patch.object(replay.acquisition, "download", side_effect=transport):
                    if status == 503:
                        self.receive()
                    else:
                        with self.assertRaises(urllib.error.HTTPError) as caught:
                            self.receive()
                        self.assertIs(caught.exception, original)
                self.assertTrue(body.closed)
                attempt = self.evidence[0]["attempts"][0]
                self.assertEqual(attempt["http_status"], status)
                self.assertEqual(attempt["response_close_status"], "closed")
                self.assertEqual(attempt["cleanup_status"], "absent")
                self.assertEqual(calls, 2 if status == 503 else 1)

    def test_response_close_failure_preserves_original_transport_classification(self) -> None:
        class BrokenClose(io.BytesIO):
            def close(self) -> None:
                if not self.closed:
                    super().close()
                    raise OSError(errno.EIO, "invented close failure")

        for status in (403, 503):
            with self.subTest(status=status):
                self.evidence.clear()
                body = BrokenClose(b"invented response")
                original = urllib.error.HTTPError(self.source.url, status, "response", None, body)
                with (
                    patch.object(replay.acquisition, "download", side_effect=original) as download,
                    self.assertRaises(urllib.error.HTTPError) as caught,
                ):
                    self.receive()
                self.assertIs(caught.exception, original)
                self.assertTrue(body.closed)
                self.assertEqual(download.call_count, 1)
                self.assertEqual(self.evidence[0]["status"], "failed")
                attempt = self.evidence[0]["attempts"][0]
                self.assertEqual(attempt["error_type"], "HTTPError")
                self.assertEqual(attempt["http_status"], status)
                self.assertEqual(attempt["retryable"], status == 503)
                self.assertEqual(attempt["response_close_status"], "failed")
                self.assertEqual(attempt["response_close_error_type"], "OSError")
                self.assertEqual(attempt["cleanup_status"], "absent")
                self.assertEqual(attempt["retry_stopped"], "response_close_failed")
                self.sleep.assert_not_called()

    def test_retry_classification_rejects_permanent_dns_and_integrity_errors(self) -> None:
        for error in (
            TimeoutError("timeout"),
            urllib.error.URLError(socket.gaierror(socket.EAI_AGAIN, "temporary")),
            urllib.error.URLError(OSError(errno.ENETUNREACH, "unreachable")),
        ):
            with self.subTest(error=type(error).__name__):
                self.assertTrue(replay.retryable_transport_error(error))
        for error in (
            ValueError("identity mismatch"),
            urllib.error.URLError(socket.gaierror(socket.EAI_NONAME, "unknown name")),
            urllib.error.URLError("unclassified reason"),
        ):
            with self.subTest(error=type(error).__name__):
                self.assertFalse(replay.retryable_transport_error(error))


if __name__ == "__main__":
    unittest.main()
