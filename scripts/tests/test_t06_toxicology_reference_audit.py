"""Offline unit tests for T06 toxicology and PGx reference audit."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t06_toxicology_reference_audit as t06


def make_result(url: str, payload: dict[str, object], status: int = 200) -> t06.FetchResult:
    body = json.dumps(payload).encode("utf-8")
    return t06.FetchResult(
        url=url,
        status=status,
        body=body,
        sha256=hashlib.sha256(body).hexdigest(),
        fetched_at_utc="2026-12-13T01:45:00+00:00",
    )


class T06ToxicologyAuditTests(unittest.TestCase):
    def _fake_fetcher(self, url: str) -> t06.FetchResult:
        if "rest.uniprot.org" in url:
            return make_result(url, {"results": [{"primaryAccession": "P00734"}]})
        if "esearch.fcgi" in url:
            return make_result(url, {"esearchresult": {"count": "12"}})
        if "reactome.org" in url:
            return make_result(
                url, {"results": [{"entries": [{"stId": "R-HSA-140877", "name": "Coagulation"}]}]}
            )
        if "chembl" in url:
            return make_result(url, {"molecules": [{"molecule_chembl_id": "CHEMBL679"}]})
        if "api.fda.gov" in url:
            return make_result(url, {"meta": {"results": {"total": 42}}})
        raise AssertionError(f"Unexpected URL: {url}")

    def test_run_toxicology_audit_and_main(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            out_dir = root / "out"
            with patch.object(t06, "default_fetcher", side_effect=self._fake_fetcher):
                rc = t06.main(["--root", str(root), "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "toxicology-pgx-reference.json").is_file())
            self.assertTrue((out_dir / "vit-synthetic-controls-receipt.json").is_file())
            self.assertTrue((out_dir / "README.md").is_file())

    def test_http_error_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            bad = lambda u: make_result(u, {"err": 1}, status=500)  # noqa: E731
            with self.assertRaises(RuntimeError):
                t06.run_toxicology_audit(root, out_dir=root / "out", fetcher=bad)


if __name__ == "__main__":
    unittest.main()
