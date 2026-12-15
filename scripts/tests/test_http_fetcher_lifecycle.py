"""Invented HTTP responses exercise transport cleanup without network access."""

from __future__ import annotations

import hashlib
import io
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t02_regional_covariance_audit as t02
import t05_multiomics_reconcile as t05
import v01_literature_audit as v01


class HttpFetcherLifecycleTests(unittest.TestCase):
    def test_error_response_is_closed_after_retaining_its_result(self) -> None:
        for module in (t02, t05, v01):
            with self.subTest(module=module.__name__):
                body = b"invented unavailable response"
                error = urllib.error.HTTPError(
                    "https://example.invalid/fixture", 404, "Not Found", {}, io.BytesIO(body)
                )
                self.addCleanup(error.close)
                with patch("urllib.request.urlopen", side_effect=error):
                    result = module.default_fetcher("https://example.invalid/fixture")
                self.assertEqual(result.status, 404)
                self.assertEqual(result.body, body)
                self.assertEqual(result.sha256, hashlib.sha256(body).hexdigest())
                self.assertTrue(error.closed)

    def test_error_response_is_closed_when_reading_raises(self) -> None:
        for module in (t02, t05, v01):
            with self.subTest(module=module.__name__):
                error = urllib.error.HTTPError(
                    "https://example.invalid/fixture", 404, "Not Found", {}, io.BytesIO(b"x")
                )
                self.addCleanup(error.close)
                with (
                    patch("urllib.request.urlopen", side_effect=error),
                    patch.object(error, "read", side_effect=OSError("invented read failure")),
                    self.assertRaisesRegex(OSError, "invented read failure"),
                ):
                    module.default_fetcher("https://example.invalid/fixture")
                self.assertTrue(error.closed)


if __name__ == "__main__":
    unittest.main()
