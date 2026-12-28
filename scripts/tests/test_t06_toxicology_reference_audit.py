"""Offline unit tests for T06 toxicology and PGx reference audit."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
import unittest
import urllib.parse
from dataclasses import replace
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


T06_ENDPOINTS = {
    ("rest.uniprot.org", "/uniprotkb/search"): "uniprot",
    ("eutils.ncbi.nlm.nih.gov", "/entrez/eutils/esearch.fcgi"): "clinvar",
    ("reactome.org", "/ContentService/search/query"): "reactome",
    ("www.ebi.ac.uk", "/chembl/api/data/molecule/search.json"): "chembl",
    ("api.fda.gov", "/drug/label.json"): "openfda",
}


def _fixture_endpoint(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    endpoint = T06_ENDPOINTS.get((parsed.netloc, parsed.path))
    if parsed.scheme != "https" or parsed.fragment or endpoint is None:
        raise AssertionError(f"Unexpected URL: {url}")
    return endpoint


class T06ToxicologyAuditTests(unittest.TestCase):
    def _fake_fetcher(self, url: str) -> t06.FetchResult:
        endpoint = _fixture_endpoint(url)
        if endpoint == "uniprot":
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["query"][0]
            gene = re.search(r"gene_exact:([^)]*)", query).group(1)
            return make_result(
                url,
                {
                    "results": [
                        {
                            "primaryAccession": "P00734",
                            "entryType": "UniProtKB reviewed (Swiss-Prot)",
                            "organism": {"taxonId": 9606},
                            "genes": [{"geneName": {"value": gene}}],
                        }
                    ]
                },
            )
        if endpoint == "clinvar":
            return make_result(url, {"esearchresult": {"count": "12"}})
        if endpoint == "reactome":
            return make_result(
                url, {"results": [{"entries": [{"stId": "R-HSA-140877", "name": "Coagulation"}]}]}
            )
        if endpoint == "chembl":
            return make_result(url, {"molecules": [{"molecule_chembl_id": "CHEMBL679"}]})
        if endpoint == "openfda":
            return make_result(url, {"meta": {"results": {"total": 42}}})
        raise AssertionError(f"Unexpected URL: {url}")

    def test_fixture_rejects_unrecognized_routes(self):
        for url in (
            "http://api.fda.gov/drug/label.json",
            "https://api.fda.gov/unknown",
            "https://example.invalid/fixture?provider=reactome.org",
        ):
            with self.subTest(url=url), self.assertRaises(AssertionError):
                self._fake_fetcher(url)

    def test_fixture_routes_match_exact_provider_paths(self):
        for (host, path), expected in T06_ENDPOINTS.items():
            self.assertEqual(_fixture_endpoint(f"https://{host}{path}"), expected)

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
            payload = json.loads((out_dir / "toxicology-pgx-reference.json").read_text())
            self.assertEqual(payload["schema_version"], 2)
            self.assertEqual(
                payload["panel_genes"][0]["uniprot_human_reviewed_primary_gene_accessions"],
                ["P00734"],
            )
            self.assertNotIn("genes anchored", (out_dir / "README.md").read_text())

    def test_noncanonical_clinvar_and_fda_counts_are_not_coerced_or_defaulted(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bad_values = (12.9, True, False, -1, None, "01", "-1", "+1", "1.0", " 1", {}, [])
            for needle in ("clinvar", "openfda"):
                for value in bad_values:

                    def fetch(url, needle=needle, value=value):
                        if _fixture_endpoint(url) != needle:
                            return self._fake_fetcher(url)
                        payload = (
                            {"esearchresult": {"count": value}}
                            if needle == "clinvar"
                            else {"meta": {"results": {"total": value}}}
                        )
                        return make_result(url, payload)

                    with self.subTest(provider=needle, value=value), self.assertRaises(ValueError):
                        t06.run_toxicology_audit(root, out_dir=root / "out", fetcher=fetch)
                    self.assertFalse((root / "out").exists())

    def test_missing_error_and_malformed_provider_shapes_fail_closed(self):
        fixtures = (
            ("uniprot", {}),
            ("uniprot", {"results": None}),
            ("uniprot", {"results": [{}]}),
            ("clinvar", {}),
            ("clinvar", {"esearchresult": {}}),
            (
                "clinvar",
                {"esearchresult": {"count": "12", "errorlist": {"FieldNotFound": "bad"}}},
            ),
            (
                "clinvar",
                {"esearchresult": {"count": "12", "ERROR": "some error"}},
            ),
            (
                "clinvar",
                {"esearchresult": {"count": "12", "error": "some error"}},
            ),
            ("reactome", {}),
            ("reactome", {"results": [{}]}),
            ("reactome", {"results": [{"entries": [{"stId": "R-MMU-1", "name": "Mouse"}]}]}),
            ("chembl", {}),
            ("chembl", {"molecules": [{}]}),
            ("chembl", {"molecules": [{"molecule_chembl_id": "not-an-id"}]}),
            ("openfda", {}),
            ("openfda", {"meta": {"results": {}}}),
            ("openfda", {"error": {"message": "No results"}}),
        )
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for needle, payload in fixtures:

                def fetch(url, needle=needle, payload=payload):
                    return (
                        make_result(url, payload)
                        if _fixture_endpoint(url) == needle
                        else self._fake_fetcher(url)
                    )

                with self.subTest(provider=needle, payload=payload), self.assertRaises(ValueError):
                    t06.run_toxicology_audit(root, out_dir=root / "out", fetcher=fetch)

    def test_empty_results_and_canonical_zero_are_valid_observations(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def fetch(url):
                endpoint = _fixture_endpoint(url)
                if endpoint in ("uniprot", "reactome"):
                    return make_result(url, {"results": []})
                if endpoint == "clinvar":
                    return make_result(url, {"esearchresult": {"count": "0"}})
                if endpoint == "chembl":
                    return make_result(url, {"molecules": []})
                if endpoint == "openfda":
                    return make_result(url, {"meta": {"results": {"total": 0}}})
                raise AssertionError(f"Unexpected endpoint: {endpoint}")

            t06.run_toxicology_audit(root, out_dir=root / "out", fetcher=fetch)
            data = json.loads((root / "out/toxicology-pgx-reference.json").read_text())
            self.assertEqual(data["openfda_epinephrine_label_total"], 0)
            self.assertEqual(data["panel_genes"][0]["uniprot_search_hits"], [])
            self.assertEqual(data["panel_genes"][0]["clinvar_pathogenic_query_count"], 0)

    def test_primary_gene_identity_does_not_follow_a_synonym_match(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def fetch(url):
                query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("query", [""])[
                    0
                ]
                if "gene_exact:F10)" in query:
                    common = {
                        "entryType": "UniProtKB reviewed (Swiss-Prot)",
                        "organism": {"taxonId": 9606},
                    }
                    return make_result(
                        url,
                        {
                            "results": [
                                {
                                    **common,
                                    "primaryAccession": "P00742",
                                    "genes": [{"geneName": {"value": "F10"}}],
                                },
                                {
                                    **common,
                                    "primaryAccession": "Q9BQ89",
                                    "genes": [
                                        {
                                            "geneName": {"value": "FAM110A"},
                                            "synonyms": [{"value": "F10"}],
                                        }
                                    ],
                                },
                                {"primaryAccession": "P00001"},
                            ]
                        },
                    )
                return self._fake_fetcher(url)

            t06.run_toxicology_audit(root, out_dir=root / "out", fetcher=fetch)
            data = json.loads((root / "out/toxicology-pgx-reference.json").read_text())
            row = next(row for row in data["panel_genes"] if row["gene"] == "F10")
            self.assertEqual(row["uniprot_human_reviewed_primary_gene_accessions"], ["P00742"])
            self.assertEqual(
                [hit["gene_identity_status"] for hit in row["uniprot_search_hits"]],
                ["primary_exact_match", "synonym_only_match", "unresolved"],
            )
            self.assertEqual(row["uniprot_search_hits"][1]["primary_gene_names"], ["FAM110A"])
            self.assertEqual(row["uniprot_search_hits"][2]["source_scope_status"], "unresolved")

    def test_wrong_taxon_or_unreviewed_hit_is_not_a_human_reviewed_anchor(self):
        for taxon, entry_type in (
            (10090, "UniProtKB reviewed (Swiss-Prot)"),
            (9606, "UniProtKB unreviewed (TrEMBL)"),
        ):
            payload = {
                "results": [
                    {
                        "primaryAccession": "P00742",
                        "organism": {"taxonId": taxon},
                        "entryType": entry_type,
                        "genes": [{"geneName": {"value": "F10"}}],
                    }
                ]
            }
            hits = t06._uniprot_hits(payload, "F10")
            self.assertEqual(hits[0]["source_scope_status"], "outside_query_scope")
            self.assertEqual(
                t06._uniprot_hits(payload, "KIT")[0]["gene_identity_status"], "no_gene_match"
            )
        for change in (
            {"organism": {"taxonId": True}},
            {"primaryAccession": "invalid accession"},
            {"genes": None},
        ):
            bad = {"results": [{**payload["results"][0], **change}]}
            with self.assertRaises(ValueError):
                t06._uniprot_hits(bad, "F10")
        for rows in (payload["results"] * 2, payload["results"] * 4):
            with self.assertRaises(ValueError):
                t06._uniprot_hits({"results": rows}, "F10")

    def test_response_bytes_request_identity_and_timestamp_are_verified(self):
        changes = (
            {"sha256": "0" * 64},
            {"url": "https://example.invalid/wrong"},
            {"status": True},
            {"fetched_at_utc": "2026-01-01"},
            {"fetched_at_utc": "2999-01-01T00:00:00Z"},
            {"body": b""},
            {"body": b"x" * (t06.MAX_RESPONSE_BYTES + 1)},
        )
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for change in changes:

                def fetch(url, change=change):
                    return replace(self._fake_fetcher(url), **change)

                with self.subTest(change=list(change)), self.assertRaises(ValueError):
                    t06.run_toxicology_audit(root, out_dir=root / "out", fetcher=fetch)
            for body in (b"[]", b'{"results":[],"results":[]}', b'{"ERROR":"unavailable"}'):

                def fetch(url, body=body):
                    return replace(
                        self._fake_fetcher(url), body=body, sha256=hashlib.sha256(body).hexdigest()
                    )

                with self.subTest(body=body), self.assertRaises(ValueError):
                    t06.run_toxicology_audit(root, out_dir=root / "out", fetcher=fetch)
            responses = []

            def valid(url):
                result = self._fake_fetcher(url)
                responses.append(result)
                return result

            t06.run_toxicology_audit(root, out_dir=root / "out", fetcher=valid)
            provenance = json.loads((root / "out/provenance.json").read_text())
            self.assertEqual(len(responses), 29)
            for record, response in zip(provenance["requests"], responses, strict=True):
                self.assertEqual(record["sha256"], hashlib.sha256(response.body).hexdigest())
                self.assertEqual(record["bytes"], len(response.body))

    def test_existing_or_linked_output_is_rejected_before_any_fetch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            out = root / "out"
            out.mkdir()
            (out / "README.md").write_text("Historical evidence.\n")
            alias = root / "alias"
            alias.symlink_to(out, target_is_directory=True)
            for target in (out, alias, alias / "new"):
                with patch.object(t06, "default_fetcher") as fetch, self.assertRaises(ValueError):
                    t06.run_toxicology_audit(root, out_dir=target)
                fetch.assert_not_called()
            self.assertEqual((out / "README.md").read_text(), "Historical evidence.\n")

    def test_http_error_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            bad = lambda u: make_result(u, {"err": 1}, status=500)  # noqa: E731
            with self.assertRaises(RuntimeError):
                t06.run_toxicology_audit(root, out_dir=root / "out", fetcher=bad)

    def test_clinvar_reactome_chembl_openfda_error_branches_and_default_fetcher(self):
        import io
        import urllib.error
        from unittest.mock import MagicMock

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            def fail_at(needle):
                def _f(url):
                    if _fixture_endpoint(url) == needle:
                        return make_result(url, {"err": 1}, status=502)
                    return self._fake_fetcher(url)

                return _f

            for needle in ("clinvar", "reactome", "chembl", "openfda"):
                with self.subTest(needle=needle), self.assertRaises(RuntimeError):
                    t06.run_toxicology_audit(root, out_dir=root / "out", fetcher=fail_at(needle))

        resp = MagicMock()
        resp.read.return_value = b"{}"
        resp.status = 200
        cm = MagicMock()
        cm.__enter__.return_value = resp
        cm.__exit__.return_value = False
        with patch.object(t06.urllib.request, "urlopen", return_value=cm):
            ok_res = t06.default_fetcher("https://example.invalid/ok")
            self.assertEqual(ok_res.status, 200)

        http_err = urllib.error.HTTPError(
            "https://example.invalid/err", 404, "Not Found", {}, io.BytesIO(b"nope")
        )
        with http_err, patch.object(t06.urllib.request, "urlopen", side_effect=http_err):
            err_res = t06.default_fetcher("https://example.invalid/err")
            self.assertEqual(err_res.status, 404)
            self.assertEqual(err_res.body, b"nope")
            self.assertEqual(err_res.sha256, hashlib.sha256(b"nope").hexdigest())
        self.assertTrue(http_err.closed)


if __name__ == "__main__":
    unittest.main()
