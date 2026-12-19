#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic transport tests; no network or native reference execution."""

from __future__ import annotations

import errno
import hashlib
import io
import os
import socket
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay_technical_array_repair as replay

PAYLOAD = b"abc"
PIN: replay.Record = {"bytes": 3, "sha256": hashlib.sha256(PAYLOAD).hexdigest()}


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
