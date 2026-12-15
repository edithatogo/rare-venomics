"""Offline unit tests for T02 regional covariance calibration and KMT2D audit."""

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
from fractions import Fraction
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t02_regional_covariance_audit as t02


def make_result(url: str, payload: dict[str, object], status: int = 200) -> t02.FetchResult:
    body = json.dumps(payload).encode("utf-8")
    return t02.FetchResult(
        url=url,
        status=status,
        body=body,
        sha256=hashlib.sha256(body).hexdigest(),
        fetched_at_utc="2026-12-13T04:58:00+00:00",
    )


class T02RegionalCovarianceTests(unittest.TestCase):
    def _fake_fetcher(self, url: str) -> t02.FetchResult:
        if urllib.parse.urlparse(url).hostname == "rest.uniprot.org":
            gene = next(symbol for symbol in t02.COMPASS_GENES if symbol in url)
            return make_result(
                url,
                {
                    "results": [
                        {
                            "primaryAccession": "O14686",
                            "entryType": "UniProtKB reviewed (Swiss-Prot)",
                            "organism": {"taxonId": 9606},
                            "genes": [{"geneName": {"value": gene}}],
                        }
                    ]
                },
            )
        if "ols4/api/search" in url:
            docs = [
                {
                    "obo_id": obo_id,
                    "label": query,
                    "iri": f"http://purl.obolibrary.org/obo/{obo_id.replace(':', '_')}",
                }
                for _, query, obo_id in t02.OLS_QUERIES
            ]
            return make_result(url, {"response": {"docs": docs}})
        if urllib.parse.urlparse(url).hostname == "reactome.org":
            return make_result(
                url,
                {
                    "results": [
                        {"entries": [{"stId": "R-HSA-4839726", "name": "Chromatin organization"}]}
                    ]
                },
            )
        raise AssertionError(f"Unexpected URL: {url}")

    def test_covariance_calibration_and_main_live_mock(self):
        cal = t02.evaluate_covariance_calibration()
        indep = next(s for s in cal["scenarios"] if s["probe_count"] == 5 and s["ar1_rho"] == 0.0)
        corr = next(s for s in cal["scenarios"] if s["probe_count"] == 5 and s["ar1_rho"] == 0.85)
        self.assertAlmostEqual(indep["variance_inflation_ratio"], 1.0)
        self.assertGreater(corr["variance_inflation_ratio"], 2.0)
        self.assertLess(corr["brown_effective_df"], indep["brown_effective_df"])

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            out_dir = root / "out"
            with patch.object(t02, "default_fetcher", side_effect=self._fake_fetcher):
                rc = t02.main(["--root", str(root), "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "covariance-calibration.json").is_file())
            self.assertTrue((out_dir / "kmt2d-pathway-reference.json").is_file())
            self.assertTrue((out_dir / "README.md").is_file())
            prov = json.loads((out_dir / "provenance.json").read_text(encoding="utf-8"))
            for req in prov["requests"]:
                snap_file = out_dir / req["snapshot"]
                self.assertTrue(snap_file.is_file())
                self.assertEqual(hashlib.sha256(snap_file.read_bytes()).hexdigest(), req["sha256"])

    def test_full_grid_against_exact_lag_multiplicities(self):
        rows = t02.evaluate_covariance_calibration()["scenarios"]
        grid = {(k, rho) for k in (3, 5, 10) for rho in (0.0, 0.3, 0.6, 0.85)}
        self.assertEqual(len(rows), len(grid))
        self.assertEqual({(r["probe_count"], r["ar1_rho"]) for r in rows}, grid)
        for row in rows:
            k = int(row["probe_count"])
            rho = Fraction(str(row["ar1_rho"]))
            variance = Fraction(4 * k)
            for lag in range(1, k):
                x = rho**lag
                variance += (k - lag) * x * (3263 + x * (710 + 27 * x)) / 500
            scale = variance / (4 * k)
            for field, expected in (
                ("var_brown", variance),
                ("variance_inflation_ratio", scale),
                ("brown_scale_c", scale),
                ("brown_effective_df", 2 * k / scale),
            ):
                self.assertAlmostEqual(row[field], float(expected), delta=0.000000501)

    def test_replay_and_preserve_existing_freeze(self):
        source = t02.ROOT / t02.OUT_DIR_DEFAULT
        requests = json.loads((source / "provenance.json").read_bytes())["requests"]
        responses = {
            r["url"]: t02.FetchResult(
                r["url"],
                r["status"],
                (source / r["snapshot"]).read_bytes(),
                r["sha256"],
                r["fetched_at_utc"],
            )
            for r in requests
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            out = root / "result"
            t02.run_t02_audit(root, out_dir=out, fetcher=responses.__getitem__)
            with self.assertRaises(FileExistsError):
                t02.run_t02_audit(root, out_dir=out, fetcher=self._fake_fetcher)
            for name in (
                "covariance-calibration.json",
                "kmt2d-pathway-reference.json",
                "provenance.json",
                *(r["snapshot"] for r in requests),
            ):
                self.assertEqual((out / name).read_bytes(), (source / name).read_bytes())

    def test_invalid_response_leaves_no_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for field in ("url", "digest", "synonym"):

                def invalid(url: str, mode: str = field) -> t02.FetchResult:
                    result = self._fake_fetcher(url)
                    if mode == "url":
                        return replace(result, url="wrong")
                    if mode == "digest":
                        return replace(result, sha256="../wrong")
                    data = json.loads(result.body)
                    data["results"][0]["genes"] = [{"synonyms": [{"value": "KMT2D"}]}]
                    return make_result(url, data)

                with self.subTest(field=field), self.assertRaises((RuntimeError, ValueError)):
                    t02.run_t02_audit(root, out_dir=root / "out", fetcher=invalid)
                self.assertEqual(list(root.iterdir()), [])

    def test_fail_closed_guards_and_default_fetcher(self):
        with self.assertRaises(ValueError):
            t02.brown_fisher_covariance(-0.1)
        with self.assertRaises(ValueError):
            t02.brown_fisher_covariance(1.1)

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            for needle in ("rest.uniprot.org", "ols4/api/search", "reactome.org"):

                def fail_http(url: str, target: str = needle) -> t02.FetchResult:
                    if target in url:
                        return make_result(url, {"err": 1}, status=503)
                    return self._fake_fetcher(url)

                with self.subTest(needle=needle), self.assertRaises(RuntimeError):
                    t02.run_t02_audit(root, out_dir=root / "out", fetcher=fail_http)

            def empty_uniprot(url: str) -> t02.FetchResult:
                if urllib.parse.urlparse(url).hostname == "rest.uniprot.org":
                    return make_result(url, {"results": []})
                return self._fake_fetcher(url)

            with self.assertRaisesRegex(RuntimeError, "zero reviewed"):
                t02.run_t02_audit(root, out_dir=root / "out", fetcher=empty_uniprot)

            def bad_ols(url: str) -> t02.FetchResult:
                if "ols4/api/search" in url:
                    return make_result(
                        url,
                        {
                            "response": {
                                "docs": [{"obo_id": "BAD:1", "label": "x", "iri": "http://x"}]
                            }
                        },
                    )
                return self._fake_fetcher(url)

            with self.assertRaisesRegex(RuntimeError, "OLS4 missing"):
                t02.run_t02_audit(root, out_dir=root / "out", fetcher=bad_ols)

            def empty_reactome(url: str) -> t02.FetchResult:
                if urllib.parse.urlparse(url).hostname == "reactome.org":
                    return make_result(url, {"results": []})
                return self._fake_fetcher(url)

            with self.assertRaisesRegex(RuntimeError, "Reactome returned zero"):
                t02.run_t02_audit(root, out_dir=root / "out", fetcher=empty_reactome)

        resp = MagicMock()
        resp.read.return_value = b"{}"
        resp.status = 200
        cm = MagicMock()
        cm.__enter__.return_value = resp
        cm.__exit__.return_value = False
        with patch.object(t02.urllib.request, "urlopen", return_value=cm):
            self.assertEqual(t02.default_fetcher("https://example.invalid/ok").status, 200)

        http_err = urllib.error.HTTPError(
            "https://example.invalid/err", 404, "Not Found", {}, io.BytesIO(b"nope")
        )
        with patch.object(t02.urllib.request, "urlopen", side_effect=http_err):
            self.assertEqual(t02.default_fetcher("https://example.invalid/err").status, 404)


if __name__ == "__main__":
    unittest.main()
