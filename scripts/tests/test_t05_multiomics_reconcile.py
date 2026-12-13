"""Offline unit tests for T05 Sotos and ADNP reconciliation."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t05_multiomics_reconcile as t05


def make_result(url: str, body_bytes: bytes, status: int = 200) -> t05.FetchResult:
    return t05.FetchResult(
        url=url,
        status=status,
        body=body_bytes,
        sha256=hashlib.sha256(body_bytes).hexdigest(),
        fetched_at_utc="2026-12-13T01:45:00+00:00",
    )


class T05ReconcileTests(unittest.TestCase):
    def _fake_fetcher(self, url: str) -> t05.FetchResult:
        if "geo/query/acc.cgi" in url:
            if "GSE191276" in url:
                txt = "^SAMPLE = GSM1\n!Sample_relation = BioSample: https://www.ncbi.nlm.nih.gov/biosample/SAMN1\n"
            elif "GSE191274" in url:
                txt = "^SAMPLE = GSM2\n!Sample_relation = BioSample: https://www.ncbi.nlm.nih.gov/biosample/SAMN2\n"
            else:
                txt = "^SAMPLE = GSM3\n!Sample_relation = BioSample: https://www.ncbi.nlm.nih.gov/biosample/SAMN3\n"
            return make_result(url, txt.encode("utf-8"))
        if "ols4/api/search" in url:
            docs = [
                {
                    "obo_id": obo_id,
                    "label": query,
                    "iri": f"http://purl.obolibrary.org/obo/{obo_id.replace(':', '_')}",
                }
                for _, query, obo_id in t05.OLS_QUERIES
            ]
            return make_result(url, json.dumps({"response": {"docs": docs}}).encode("utf-8"))
        if "reactome.org" in url:
            return make_result(
                url,
                json.dumps(
                    {
                        "results": [
                            {
                                "entries": [
                                    {"stId": "R-HSA-4839726", "name": "Chromatin organization"}
                                ]
                            }
                        ]
                    }
                ).encode("utf-8"),
            )
        raise AssertionError(f"Unexpected URL: {url}")

    def test_reconciliation_and_main(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            out_dir = root / "out"
            with patch.object(t05, "default_fetcher", side_effect=self._fake_fetcher):
                rc = t05.main(["--root", str(root), "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            pairing = json.loads(
                (out_dir / "pairing-reconciliation.json").read_text(encoding="utf-8")
            )
            self.assertEqual(pairing["cohorts"][0]["shared_biosample_count"], 0)
            self.assertEqual(pairing["cohorts"][1]["shared_biosample_count"], 1)

    def test_rejects_empty_geo_soft_and_unmatched_ols_and_http_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            bad = lambda u: make_result(u, b"{}", status=503)  # noqa: E731
            with self.assertRaises(RuntimeError):
                t05.run_reconciliation(root, out_dir=root / "out", fetcher=bad)

            def empty_geo(url: str) -> t05.FetchResult:
                if "geo/query/acc.cgi" in url:
                    return make_result(url, b"<html>error</html>", status=200)
                return self._fake_fetcher(url)

            with self.assertRaisesRegex(RuntimeError, "zero \\^SAMPLE records"):
                t05.run_reconciliation(root, out_dir=root / "out", fetcher=empty_geo)

            def wrong_ols(url: str) -> t05.FetchResult:
                if "ols4/api/search" in url:
                    return make_result(
                        url,
                        json.dumps(
                            {
                                "response": {
                                    "docs": [
                                        {"obo_id": "WRONG:1", "label": "bad", "iri": "http://x"}
                                    ]
                                }
                            }
                        ).encode("utf-8"),
                    )
                return self._fake_fetcher(url)

            with self.assertRaisesRegex(RuntimeError, "did not return expected ontology term"):
                t05.run_reconciliation(root, out_dir=root / "out", fetcher=wrong_ols)

            for needle in ("ols4/api/search", "reactome.org"):

                def fail_at(url: str, target: str = needle) -> t05.FetchResult:
                    if target in url:
                        return make_result(url, b"{}", status=502)
                    return self._fake_fetcher(url)

                with self.subTest(needle=needle), self.assertRaises(RuntimeError):
                    t05.run_reconciliation(root, out_dir=root / "out", fetcher=fail_at)

        resp = MagicMock()
        resp.read.return_value = b"{}"
        resp.status = 200
        cm = MagicMock()
        cm.__enter__.return_value = resp
        cm.__exit__.return_value = False
        with patch.object(t05.urllib.request, "urlopen", return_value=cm):
            self.assertEqual(t05.default_fetcher("https://example.invalid/ok").status, 200)

        http_err = urllib.error.HTTPError(
            "https://example.invalid/err", 404, "Not Found", {}, io.BytesIO(b"nope")
        )
        with patch.object(t05.urllib.request, "urlopen", side_effect=http_err):
            self.assertEqual(t05.default_fetcher("https://example.invalid/err").status, 404)


if __name__ == "__main__":
    unittest.main()
