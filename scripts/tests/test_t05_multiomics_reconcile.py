"""Offline unit tests for T05 Sotos and ADNP reconciliation."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
            return make_result(
                url,
                json.dumps(
                    {
                        "response": {
                            "docs": [
                                {
                                    "obo_id": "MONDO:0007184",
                                    "label": "Sotos syndrome",
                                    "iri": "http://purl.obolibrary.org/obo/MONDO_0007184",
                                }
                            ]
                        }
                    }
                ).encode("utf-8"),
            )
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

    def test_http_errors_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            bad = lambda u: make_result(u, b"{}", status=503)  # noqa: E731
            with self.assertRaises(RuntimeError):
                t05.run_reconciliation(root, out_dir=root / "out", fetcher=bad)


if __name__ == "__main__":
    unittest.main()
