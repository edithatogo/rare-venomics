"""Offline unit tests for V01 literature audit and synthetic stress suite."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import v01_literature_audit as v01


def make_result(url: str, payload: dict[str, object], status: int = 200) -> v01.FetchResult:
    body = json.dumps(payload).encode("utf-8")
    return v01.FetchResult(
        url=url,
        status=status,
        body=body,
        sha256=hashlib.sha256(body).hexdigest(),
        fetched_at_utc="2026-12-13T01:45:00+00:00",
    )


class V01LiteratureAuditTests(unittest.TestCase):
    def test_closed_synthetic_grammar_rejects_unsupported_feature_scope(self):
        prefix = "Synthetic note: confirmed Carukia barnesi sting 15 min prior"
        positive = prefix + " with severe back pain and diaphoresis."
        self.assertEqual(v01.classify_synthetic_note(positive), "synthetic_feature_pattern_match")
        self.assertEqual(
            v01.classify_synthetic_note("  " + positive.upper() + "  "),
            "synthetic_feature_pattern_match",
        )
        unsupported = [
            prefix + ".",
            prefix + " with no symptoms.",
            prefix + " with severe back pain.",
            prefix + " with diaphoresis.",
            prefix + " with no severe back pain and no diaphoresis.",
            prefix + " with a history of severe back pain and diaphoresis.",
            prefix + " with mother reporting severe back pain and diaphoresis in herself.",
            positive + " These features were denied on review.",
            positive.replace("15 min", "-15 min"),
            positive.replace("confirmed", "possible"),
        ]
        for text in unsupported:
            with self.subTest(text=text):
                self.assertEqual(v01.classify_synthetic_note(text), "abstain")

    def test_wrong_assertion_is_counted_after_the_independent_decision(self):
        with patch.object(
            v01, "classify_synthetic_note", return_value="synthetic_feature_pattern_match"
        ):
            result = v01.evaluate_synthetic_stress_cases()
        self.assertEqual(result["unsupported_issued_assertions"], 9)
        self.assertEqual(result["passed_cases"], 1)

    def _fake_fetcher(self, url: str) -> v01.FetchResult:
        if "europepmc" in url:
            return make_result(
                url,
                {
                    "resultList": {
                        "result": [
                            {
                                "pmid": "11111111",
                                "pmcid": "PMC111",
                                "doi": "10.1000/irukandji",
                                "title": "Irukandji surveillance",
                                "journalTitle": "Toxicon",
                                "pubYear": "2024",
                                "isOpenAccess": "Y",
                            }
                        ]
                    }
                },
            )
        if "esearch.fcgi" in url:
            return make_result(url, {"esearchresult": {"count": "15"}})
        raise AssertionError(f"Unexpected URL: {url}")

    def test_synthetic_stress_and_main(self):
        stress = v01.evaluate_synthetic_stress_cases()
        self.assertEqual(stress["passed_cases"], stress["total_cases"])
        self.assertEqual(stress["unsupported_issued_assertions"], 0)
        self.assertFalse(stress["production_extractor_validation"])
        self.assertFalse(stress["clinical_diagnosis"])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            out_dir = root / "out"
            with patch.object(v01, "default_fetcher", side_effect=self._fake_fetcher):
                rc = v01.main(["--root", str(root), "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "literature-inventory.json").is_file())
            self.assertTrue((out_dir / "synthetic-stress-results.json").is_file())
            self.assertTrue((out_dir / "README.md").is_file())
            inventory = json.loads((out_dir / "literature-inventory.json").read_text())
            self.assertFalse(inventory["systematic_review"])
            self.assertFalse(inventory["novelty_established"])
            for group in inventory["queries"]:
                self.assertEqual(group["pages_requested"], 1)
                self.assertFalse(group["relevance_screened"])
                self.assertFalse(group["followed_next_cursor"])

    def test_http_errors_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            bad = lambda u: make_result(u, {"err": 1}, status=500)  # noqa: E731
            with self.assertRaises(RuntimeError):
                v01.run_v01_audit(root, out_dir=root / "out", fetcher=bad)

    def test_pubmed_error_and_default_fetcher_and_unsupported_assertion(self):
        import io
        import urllib.error
        from unittest.mock import MagicMock

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            def fail_pubmed(url):
                if "esearch.fcgi" in url:
                    return make_result(url, {"err": 1}, status=502)
                return self._fake_fetcher(url)

            with self.assertRaises(RuntimeError):
                v01.run_v01_audit(root, out_dir=root / "out", fetcher=fail_pubmed)

        resp = MagicMock()
        resp.read.return_value = b"{}"
        resp.status = 200
        cm = MagicMock()
        cm.__enter__.return_value = resp
        cm.__exit__.return_value = False
        with patch.object(v01.urllib.request, "urlopen", return_value=cm):
            self.assertEqual(v01.default_fetcher("https://example.invalid/ok").status, 200)

        http_err = urllib.error.HTTPError(
            "https://example.invalid/err", 404, "Not Found", {}, io.BytesIO(b"nope")
        )
        with patch.object(v01.urllib.request, "urlopen", side_effect=http_err):
            self.assertEqual(v01.default_fetcher("https://example.invalid/err").status, 404)


if __name__ == "__main__":
    unittest.main()
