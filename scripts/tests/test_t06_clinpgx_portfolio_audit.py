"""Offline unit tests for T06 ClinPGx and clinical toxicology portfolio audit."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from dataclasses import replace
from email.message import Message
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t06_clinpgx_portfolio_audit as t06


def make_result(url: str, payload: object, status: int = 200) -> t06.FetchResult:
    body = json.dumps(payload).encode("utf-8")
    return t06.FetchResult(
        url=url,
        status=status,
        body=body,
        sha256=hashlib.sha256(body).hexdigest(),
        fetched_at_utc="2026-12-13T06:00:00+00:00",
    )


def fake_cpic_genes() -> list[dict[str, object]]:
    return [
        {
            "symbol": sym,
            "hgncid": f"HGNC:{100 + idx}",
            "ncbiid": str(200 + idx),
            "clinpgxid": f"PA{300 + idx}",
            "ensemblid": f"ENSG0000000{idx:04d}",
            "lookupmethod": "PHENOTYPE",
            "version": 100 + idx,
        }
        for idx, sym in enumerate(t06.CPIC_GENE_SYMBOLS)
    ]


def fake_cpic_guidelines() -> list[dict[str, object]]:
    return [
        {
            "id": 100409,
            "name": "CFTR and Ivacaftor",
            "url": "https://www.clinpgx.org/guideline/PA166251449",
        },
        {
            "id": 100410,
            "name": "CYP2C19 and Voriconazole",
            "url": "https://www.clinpgx.org/guideline/PA166251456",
        },
    ]


def fake_toxprot() -> dict[str, object]:
    return {
        "results": [
            {
                "primaryAccession": "O34344",
                "uniProtkbId": "SDPC_BACSU",
                "entryType": "UniProtKB reviewed (Swiss-Prot)",
                "organism": {"scientificName": "Bacillus subtilis", "taxonId": 224308},
                "proteinDescription": {
                    "recommendedName": {"fullName": {"value": "Sporulation delaying protein C"}}
                },
            }
        ]
    }


class T06ClinPGxPortfolioAuditTests(unittest.TestCase):
    def _make_fetcher(self, *, gtopdb_status: int = 401) -> t06.Fetcher:
        def fetch(url: str) -> t06.FetchResult:
            if "api.cpicpgx.org/v1/gene" in url:
                return make_result(url, fake_cpic_genes())
            if "api.cpicpgx.org/v1/guideline" in url:
                return make_result(url, fake_cpic_guidelines())
            if urllib.parse.urlparse(url).hostname == "rest.uniprot.org":
                return make_result(url, fake_toxprot())
            if urllib.parse.urlparse(url).hostname == "www.guidetopharmacology.org":
                if gtopdb_status == 200:
                    return make_result(
                        url,
                        [{"targetId": 578, "name": "Nav1.7", "type": "VGIC"}],
                        status=200,
                    )
                if gtopdb_status == 401:
                    return make_result(
                        url,
                        {"message": "API key is missing."},
                        status=401,
                    )
                return make_result(url, {"message": "Server busy"}, status=gtopdb_status)
            raise AssertionError(f"Unexpected URL: {url}")

        return fetch

    def test_happy_path_with_gtopdb_401_and_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            out_dir = root / "out"
            with patch.object(
                t06, "default_fetcher", side_effect=self._make_fetcher(gtopdb_status=401)
            ):
                rc = t06.main(["--root", str(root), "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            audit = json.loads((out_dir / "portfolio-audit.json").read_text(encoding="utf-8"))
            prov = json.loads((out_dir / "provenance.json").read_text(encoding="utf-8"))
            readme = (out_dir / "README.md").read_text(encoding="utf-8")

            self.assertEqual(audit["issue_ref"], "#117")
            self.assertEqual(audit["tox_prot_api"]["query"], t06.TOXPROT_QUERY)
            self.assertIn("does not promote T06.pgx_reference", audit["scope"])
            self.assertEqual(audit["summary"]["cpic_genes_returned"], 10)
            self.assertEqual(audit["summary"]["cpic_guidelines_returned"], 2)
            self.assertEqual(audit["summary"]["toxprot_entries_returned"], 1)
            self.assertEqual(audit["summary"]["gtopdb_queries_logged"], 5)
            self.assertEqual(audit["summary"]["gtopdb_available_count"], 0)
            self.assertEqual(audit["summary"]["disposition_matrix_entries"], 18)
            self.assertEqual(len(prov["requests"]), 8)
            for req in prov["requests"]:
                self.assertTrue((out_dir / req["snapshot"]).is_file())
            self.assertIn("does not promote", readme)

            # Refuse overwrite unless --overwrite is passed
            with patch.object(
                t06, "default_fetcher", side_effect=self._make_fetcher(gtopdb_status=401)
            ):
                with self.assertRaises(FileExistsError):
                    t06.run_clinpgx_portfolio_audit(root, out_dir=out_dir, overwrite=False)

            # Allow overwrite and switch to GtoPdb 200
            with patch.object(
                t06, "default_fetcher", side_effect=self._make_fetcher(gtopdb_status=200)
            ):
                summary = t06.run_clinpgx_portfolio_audit(root, out_dir=out_dir, overwrite=True)
            self.assertEqual(summary["gtopdb_queries"], 5)
            audit2 = json.loads((out_dir / "portfolio-audit.json").read_text(encoding="utf-8"))
            self.assertEqual(audit2["summary"]["gtopdb_available_count"], 5)

    def test_gtopdb_non_401_error_status(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            out_dir = root / "out"
            summary = t06.run_clinpgx_portfolio_audit(
                root, out_dir=out_dir, fetcher=self._make_fetcher(gtopdb_status=503)
            )
            self.assertEqual(summary["gtopdb_queries"], 5)
            audit = json.loads((out_dir / "portfolio-audit.json").read_text(encoding="utf-8"))
            self.assertEqual(
                audit["gtopdb_api"]["results"][0]["disposition"], "unavailable_http_503"
            )

    def test_gtopdb_html_503_non_json_body(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            out_dir = root / "out"
            base_fetch = self._make_fetcher(gtopdb_status=401)
            seen_urls: list[str] = []

            def html_503_fetch(url: str) -> t06.FetchResult:
                seen_urls.append(url)
                if urllib.parse.urlparse(url).hostname == "www.guidetopharmacology.org":
                    body = b"<html><body><h1>503 Service Unavailable</h1></body></html>"
                    return t06.FetchResult(
                        url=url,
                        status=503,
                        body=body,
                        sha256=hashlib.sha256(body).hexdigest(),
                        fetched_at_utc="2026-12-13T06:00:00+00:00",
                    )
                return base_fetch(url)

            summary = t06.run_clinpgx_portfolio_audit(root, out_dir=out_dir, fetcher=html_503_fetch)
            self.assertEqual(summary["gtopdb_queries"], 5)
            self.assertTrue(any("taxonomy_id%3A33208" in u for u in seen_urls))
            audit = json.loads((out_dir / "portfolio-audit.json").read_text(encoding="utf-8"))
            self.assertEqual(audit["summary"]["gtopdb_available_count"], 0)
            for row in audit["gtopdb_api"]["results"]:
                self.assertEqual(row["http_status"], 503)
                self.assertEqual(row["api_message"], "")
                self.assertEqual(row["disposition"], "unavailable_http_503")

    def test_gtopdb_non_dict_error_body_and_non_string_message(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            out_dir = root / "out"
            base_fetch = self._make_fetcher(gtopdb_status=401)

            def custom_fetch(url: str) -> t06.FetchResult:
                if urllib.parse.urlparse(url).hostname == "www.guidetopharmacology.org":
                    if "SCN9A" in url:
                        return make_result(url, ["unexpected"], status=429)
                    return make_result(url, {"message": 123}, status=500)
                return base_fetch(url)

            t06.run_clinpgx_portfolio_audit(root, out_dir=out_dir, fetcher=custom_fetch)
            audit = json.loads((out_dir / "portfolio-audit.json").read_text(encoding="utf-8"))
            self.assertEqual(audit["gtopdb_api"]["results"][0]["api_message"], "")
            self.assertEqual(audit["gtopdb_api"]["results"][1]["api_message"], "")

    def test_all_18_issue_117_resources_present(self) -> None:
        expected = {
            "ClinPGx/PharmGKB",
            "PharmCAT",
            "CPIC",
            "PharmDOG",
            "GSI",
            "PharmVar",
            "ClinGen/ClinVar",
            "regulatory/guideline sources",
            "CTD",
            "T3DB",
            "Tox-Prot",
            "VenomZone",
            "ConoServer",
            "ArachnoServer",
            "VenomsBase",
            "IUPHAR/GtoPdb",
            "gnomAD",
            "Open TG-GATEs",
        }
        actual = {entry["resource"] for entry in t06.SOURCE_DISPOSITION_MATRIX}
        self.assertEqual(actual, expected)

    def test_fail_closed_guards(self) -> None:
        base_fetch = self._make_fetcher(gtopdb_status=401)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            # Non-200 on core CPIC fails closed
            def cpic_fail(url: str) -> t06.FetchResult:
                if "api.cpicpgx.org/v1/gene" in url:
                    return make_result(url, {"message": "bad"}, status=400)
                return base_fetch(url)

            with self.assertRaises(RuntimeError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "d1", fetcher=cpic_fail)

            # Empty CPIC gene list fails closed
            def cpic_empty(url: str) -> t06.FetchResult:
                if "api.cpicpgx.org/v1/gene" in url:
                    return make_result(url, [])
                return base_fetch(url)

            with self.assertRaises(ValueError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "d2", fetcher=cpic_empty)

            # Missing expected CPIC symbol fails closed
            def cpic_missing_sym(url: str) -> t06.FetchResult:
                if "api.cpicpgx.org/v1/gene" in url:
                    return make_result(url, fake_cpic_genes()[:-1])
                return base_fetch(url)

            with self.assertRaises(ValueError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "d3", fetcher=cpic_missing_sym)

            # Empty Tox-Prot results fails closed
            def tox_empty(url: str) -> t06.FetchResult:
                if urllib.parse.urlparse(url).hostname == "rest.uniprot.org":
                    return make_result(url, {"results": []})
                return base_fetch(url)

            with self.assertRaises(ValueError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "d4", fetcher=tox_empty)

            # Empty guidelines fails closed
            def guide_empty(url: str) -> t06.FetchResult:
                if "api.cpicpgx.org/v1/guideline" in url:
                    return make_result(url, [])
                return base_fetch(url)

            with self.assertRaises(ValueError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "d5", fetcher=guide_empty)

            # Error key in JSON object fails closed
            def tox_error_key(url: str) -> t06.FetchResult:
                if urllib.parse.urlparse(url).hostname == "rest.uniprot.org":
                    return make_result(url, {"error": "bad query"})
                return base_fetch(url)

            with self.assertRaises(ValueError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "d6", fetcher=tox_error_key)

    def test_response_integrity_and_parsing_edge_cases(self) -> None:
        base_fetch = self._make_fetcher(gtopdb_status=401)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            # URL mismatch
            def bad_url(url: str) -> t06.FetchResult:
                return replace(base_fetch(url), url="https://evil.example/")

            with self.assertRaises(ValueError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "i1", fetcher=bad_url)

            # Oversized body
            def too_big(url: str) -> t06.FetchResult:
                res = base_fetch(url)
                big = b"x" * (t06.MAX_RESPONSE_BYTES + 1)
                return replace(res, body=big, sha256=hashlib.sha256(big).hexdigest())

            with self.assertRaises(ValueError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "i2", fetcher=too_big)

            # Digest mismatch
            def bad_sha(url: str) -> t06.FetchResult:
                return replace(base_fetch(url), sha256="0" * 64)

            with self.assertRaises(ValueError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "i3", fetcher=bad_sha)

            # Future timestamp
            def future_ts(url: str) -> t06.FetchResult:
                return replace(base_fetch(url), fetched_at_utc="2099-01-01T00:00:00+00:00")

            with self.assertRaises(ValueError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "i4", fetcher=future_ts)

            # Duplicate JSON key
            def dup_key(url: str) -> t06.FetchResult:
                if urllib.parse.urlparse(url).hostname == "rest.uniprot.org":
                    raw = b'{"results": [], "results": []}'
                    return t06.FetchResult(
                        url=url,
                        status=200,
                        body=raw,
                        sha256=hashlib.sha256(raw).hexdigest(),
                        fetched_at_utc="2026-12-13T06:00:00+00:00",
                    )
                return base_fetch(url)

            with self.assertRaises(ValueError):
                t06.run_clinpgx_portfolio_audit(root, out_dir=root / "i5", fetcher=dup_key)

            # Invalid guideline id / url, invalid toxprot taxonId, blank text, non-dict, non-list
            with self.assertRaises(ValueError):
                t06._extract_cpic_guidelines([{"id": 0, "name": "x", "url": "https://x"}])
            with self.assertRaises(ValueError):
                t06._extract_cpic_guidelines([{"id": 1, "name": "x", "url": "http://x"}])
            with self.assertRaises(ValueError):
                t06._extract_toxprot_entries(
                    {"results": [{"organism": {"taxonId": -1}, "proteinDescription": {}}]}
                )
            with self.assertRaises(ValueError):
                t06._text("   ")
            with self.assertRaises(ValueError):
                t06._object([])
            with self.assertRaises(ValueError):
                t06._list({})

    def test_symlink_guard_and_snapshot_collision_guard(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            real_dir = root / "real"
            real_dir.mkdir()
            link_dir = root / "link"
            link_dir.symlink_to(real_dir)
            with self.assertRaises(ValueError):
                t06._prepare_output_dir(link_dir, overwrite=False)

            out_dir = root / "snaptest"
            out_dir.mkdir()
            res = make_result("https://example.org/a", {"ok": True})
            snap_dir = out_dir / "snapshots"
            snap_dir.mkdir()
            (snap_dir / f"{res.sha256}.json").write_bytes(b"corrupted")
            with self.assertRaises(ValueError):
                t06._fetch_and_snapshot(lambda _u: res, res.url, "test", out_dir, [])

    def test_default_fetcher_200_and_http_error(self) -> None:
        class FakeResp:
            status = 200

            def __enter__(self) -> FakeResp:
                return self

            def __exit__(self, *_args: object) -> None:
                return None

            def read(self, _n: int = -1) -> bytes:
                return b'{"ok":true}'

        with patch("urllib.request.urlopen", return_value=FakeResp()):
            res = t06.default_fetcher("https://example.org/ok")
        self.assertEqual(res.status, 200)
        self.assertEqual(res.body, b'{"ok":true}')

        err = urllib.error.HTTPError(
            "https://example.org/err",
            401,
            "Unauthorized",
            Message(),
            io.BytesIO(b'{"message":"API key is missing."}'),
        )
        with patch("urllib.request.urlopen", side_effect=err):
            res_err = t06.default_fetcher("https://example.org/err")
        self.assertEqual(res_err.status, 401)
        self.assertEqual(res_err.body, b'{"message":"API key is missing."}')


if __name__ == "__main__":
    unittest.main()
