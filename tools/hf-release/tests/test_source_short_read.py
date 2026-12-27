"""Synthetic HTTP responses exercise the verified downloader and existing retry loop."""

import hashlib
import io
import json
import sys
import tempfile
import unittest
from http.client import IncompleteRead
from pathlib import Path
from unittest.mock import call, patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
import pipeline as transport  # noqa: E402

pub = transport.pub
for module, name in ((transport, "pipeline.py"), (pub, "publisher.py")):
    source = getattr(module, "__file__", None)
    if source is None or Path(source).resolve() != BASE / name:
        raise ImportError("short-read tests imported a different source path")


class Response(io.BytesIO):
    status = 200

    def __init__(self, body, declared_length):
        super().__init__(body)
        self.headers = {}
        if declared_length is not None:
            self.headers["Content-Length"] = declared_length


class SourceShortReadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "synthetic.tar"
        self.part = self.root / "synthetic.tar.part"
        self.data = b"synthetic complete original bytes\n"
        self.row = {
            "kind": "source_archive",
            "accession": "GSE97362",
            "source_url": (
                "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/"
                "GSE97362/suppl/GSE97362_RAW.tar"
            ),
            "cache_path": "synthetic.tar",
            "path_in_repo": "bronze/synthetic.tar",
            "size_bytes": len(self.data),
            "sha256": hashlib.sha256(self.data).hexdigest(),
            "redistribution_basis": "Synthetic regression fixture",
        }

    def response(self, body):
        return Response(body, str(len(self.data)))

    def assert_redacted(self, receipt):
        encoded = json.dumps(receipt)
        self.assertNotIn(self.row["source_url"], encoded)
        self.assertNotIn(self.data.decode().strip(), encoded)
        for attempt in receipt["source_fetches"][0]["attempts"]:
            self.assertNotIn("message", attempt)
            self.assertNotIn("partial", attempt)

    def assert_nonretryable(self, response):
        receipt = {}
        with (
            patch.object(pub, "build_opener") as factory,
            patch.object(transport.time, "sleep") as sleep,
        ):
            factory.return_value.open.return_value = response
            with self.assertRaises(pub.ReleaseError):
                transport.fetch_source(self.path, self.row, receipt)
            factory.return_value.open.assert_called_once()
            sleep.assert_not_called()
        self.assertTrue(response.closed)
        self.assertFalse(self.part.exists())
        self.assertFalse(self.path.exists())
        attempts = receipt["source_fetches"][0]["attempts"]
        self.assertEqual(len(attempts), 1)
        self.assertFalse(attempts[0]["retry_scheduled"])
        self.assert_redacted(receipt)

    def test_declared_short_read_closes_and_cleans_only_owned_partial(self):
        unrelated = self.root / "unrelated.part"
        unrelated.write_bytes(b"retained")
        response = self.response(self.data[:8])
        with patch.object(pub, "build_opener") as factory:
            factory.return_value.open.return_value = response
            with self.assertRaises(IncompleteRead) as raised:
                pub.fetch_archive(self.path, self.row)
        self.assertEqual(raised.exception.partial, b"")
        self.assertEqual(raised.exception.expected, len(self.data) - 8)
        self.assertTrue(response.closed)
        self.assertFalse(self.part.exists())
        self.assertFalse(self.path.exists())
        self.assertEqual(unrelated.read_bytes(), b"retained")

    def test_short_read_restarts_and_verifies_complete_second_response(self):
        short = self.response(self.data[:8])
        complete = self.response(self.data)
        receipt = {}
        with (
            patch.object(pub, "build_opener") as factory,
            patch.object(transport.time, "sleep") as sleep,
        ):
            factory.return_value.open.side_effect = [short, complete]
            self.assertTrue(transport.fetch_source(self.path, self.row, receipt))
            self.assertEqual(factory.return_value.open.call_count, 2)
            for invocation in factory.return_value.open.call_args_list:
                request = invocation.args[0]
                self.assertEqual(request.full_url, self.row["source_url"])
                self.assertFalse(request.has_header("Range"))
                self.assertEqual(invocation.kwargs, {"timeout": 90})
            sleep.assert_called_once_with(1)
        self.assertTrue(short.closed and complete.closed)
        self.assertEqual(self.path.read_bytes(), self.data)
        self.assertFalse(self.part.exists())
        attempts = receipt["source_fetches"][0]["attempts"]
        self.assertEqual(attempts[0]["failure_type"], "IncompleteRead")
        self.assertTrue(attempts[0]["retry_scheduled"])
        self.assertEqual(attempts[1]["status"], "verified")
        self.assert_redacted(receipt)

    def test_repeated_short_reads_stop_at_existing_three_attempt_limit(self):
        responses = [self.response(self.data[:8]) for _ in range(3)]
        receipt = {}
        with (
            patch.object(pub, "build_opener") as factory,
            patch.object(transport.time, "sleep") as sleep,
        ):
            factory.return_value.open.side_effect = responses
            with self.assertRaises(IncompleteRead):
                transport.fetch_source(self.path, self.row, receipt)
            self.assertEqual(factory.return_value.open.call_count, 3)
            self.assertEqual(sleep.call_args_list, [call(1), call(2)])
        self.assertEqual(transport.SOURCE_FETCH_ATTEMPTS, 3)
        attempts = receipt["source_fetches"][0]["attempts"]
        self.assertEqual([a["retry_scheduled"] for a in attempts], [True, True, False])
        self.assertTrue(all(response.closed for response in responses))
        self.assertFalse(self.part.exists())
        self.assertFalse(self.path.exists())
        self.assert_redacted(receipt)

    def test_complete_wrong_hash_remains_nonretryable(self):
        self.assert_nonretryable(self.response(b"x" * len(self.data)))

    def test_oversized_response_remains_nonretryable(self):
        self.assert_nonretryable(self.response(self.data + b"unexpected"))

    def test_missing_or_conflicting_content_length_stays_nonretryable(self):
        for declared in (None, str(len(self.data) - 1), "invalid"):
            with self.subTest(declared=declared):
                self.assert_nonretryable(Response(self.data[:8], declared))

    def test_preexisting_mismatched_cache_is_untouched(self):
        self.path.write_bytes(b"retained mismatched cache")
        receipt = {}
        with (
            patch.object(pub, "build_opener") as factory,
            patch.object(transport.time, "sleep") as sleep,
        ):
            with self.assertRaises(pub.ReleaseError):
                transport.fetch_source(self.path, self.row, receipt)
            factory.assert_not_called()
            sleep.assert_not_called()
        self.assertEqual(self.path.read_bytes(), b"retained mismatched cache")
        self.assertFalse(self.part.exists())
        self.assertFalse(receipt["source_fetches"][0]["attempts"][0]["retry_scheduled"])


if __name__ == "__main__":
    unittest.main()
