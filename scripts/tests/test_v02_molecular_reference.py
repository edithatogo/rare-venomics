"""Offline unit tests for V02 molecular reference audit."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import v02_molecular_reference as v02


def make_result(url: str, payload: dict[str, object], status: int = 200) -> v02.FetchResult:
    body = json.dumps(payload).encode("utf-8")
    return v02.FetchResult(
        url=url,
        status=status,
        body=body,
        sha256=hashlib.sha256(body).hexdigest(),
        fetched_at_utc="2026-12-13T01:45:00+00:00",
    )


def seed_received_pins(root: Path) -> Path:
    audit_p = root / v02.MORBAKKA_AUDIT_REL
    audit_p.parent.mkdir(parents=True, exist_ok=True)
    audit_p.write_text(
        json.dumps(
            {
                "genbank_feature_inventory": [
                    {"version": "PV987723.1", "length_bp": 1021},
                    {"version": "PV987723.2", "length_bp": 1021},
                ]
            }
        ),
        encoding="utf-8",
    )
    rec_p = root / v02.SCIENTIFIC_RECEIVING_REL
    rec_p.parent.mkdir(parents=True, exist_ok=True)
    source = {"sha256": "a" * 64, "bytes": 100, "versions": ["BK067252.1"]}
    comparison = {
        "source_input_pins": [source],
        "tpa_reference": {"BK067252.1": {"version": "BK067252.1", "length_bp": 2195}},
    }
    raw = json.dumps(comparison).encode()
    comparison_path = root / "comparison.json"
    comparison_path.write_bytes(raw)
    rec_p.write_text(
        json.dumps(
            {
                "morbakka": {
                    "tpa_versions": ["BK067252.1"],
                    "records": 2,
                    "received_pv_total_bp": 1021,
                    "tpa_total_bp": 2195,
                    "tpa_source_sha256": source["sha256"],
                    "tpa_source_bytes": source["bytes"],
                    "result": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
                }
            }
        ),
        encoding="utf-8",
    )
    return comparison_path


V02_ENDPOINTS = {
    ("rest.uniprot.org", "/uniprotkb/search"): "uniprot",
    ("eutils.ncbi.nlm.nih.gov", "/entrez/eutils/esearch.fcgi"): "ncbi-search",
    ("eutils.ncbi.nlm.nih.gov", "/entrez/eutils/esummary.fcgi"): "ncbi-summary",
    ("www.ebi.ac.uk", "/europepmc/webservices/rest/search"): "europepmc",
}


def _fixture_endpoint(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    endpoint = V02_ENDPOINTS.get((parsed.netloc, parsed.path))
    if parsed.scheme != "https" or parsed.fragment or endpoint is None:
        raise AssertionError(f"Unexpected URL: {url}")
    if endpoint == "uniprot":
        query = urllib.parse.parse_qs(parsed.query)
        if query.get("query") == ["(taxonomy_id:6137) AND (reviewed:true)"]:
            return "cubozoa"
    return endpoint


def _morbakka_nuccore_query(url: str) -> bool:
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    return query.get("term") == ['"Morbakka"[Organism]'] and query.get("db") == ["nuccore"]


class V02MolecularReferenceTests(unittest.TestCase):
    def _fake_fetcher(self, url: str) -> v02.FetchResult:
        endpoint = _fixture_endpoint(url)
        if endpoint == "cubozoa":
            return make_result(
                url,
                {
                    "results": [
                        {
                            "primaryAccession": "Q9GV72",
                            "organism": {"scientificName": "Chironex fleckeri"},
                            "proteinDescription": {
                                "recommendedName": {"fullName": {"value": "Toxin CfTX-1"}}
                            },
                            "sequence": {"length": 455},
                            "uniProtKBCrossReferences": [
                                {"database": "InterPro", "id": "IPR019253"},
                                {"database": "AlphaFoldDB", "id": "Q9GV72"},
                            ],
                        }
                    ]
                },
            )
        if endpoint == "uniprot":
            return make_result(
                url,
                {
                    "results": [
                        {
                            "primaryAccession": "P0C7B0",
                            "organism": {"scientificName": "Bothrops jararaca"},
                            "proteinDescription": {
                                "recommendedName": {"fullName": {"value": "Venom factor"}}
                            },
                            "sequence": {"length": 210},
                            "uniProtKBCrossReferences": [
                                {"database": "InterPro", "id": "IPR001211"},
                                {"database": "PDB", "id": "1XYZ"},
                            ],
                        }
                    ]
                },
            )
        if endpoint == "ncbi-search":
            ids = ["1", "2"] if _morbakka_nuccore_query(url) else []
            return make_result(url, {"esearchresult": {"count": str(len(ids)), "idlist": ids}})
        if endpoint == "ncbi-summary":
            return make_result(
                url,
                {
                    "result": {
                        "1": {
                            "accessionversion": "PV987723.2",
                            "title": "Morbakka virulens",
                            "slen": 1021,
                        },
                        "2": {
                            "accessionversion": "BK067252.1",
                            "title": "Morbakka virulens cob",
                            "slen": 2195,
                        },
                    }
                },
            )
        if endpoint == "europepmc":
            return make_result(
                url,
                {
                    "resultList": {
                        "result": [
                            {
                                "pmid": "12345678",
                                "pmcid": "PMC1234",
                                "doi": "10.1000/test",
                                "title": "Morbakka mitogenome",
                                "pubYear": "2025",
                            }
                        ]
                    }
                },
            )
        raise AssertionError(f"Unexpected URL: {url}")

    def test_fixture_rejects_unrecognized_routes(self):
        for url in (
            "http://rest.uniprot.org/uniprotkb/search",
            "https://rest.uniprot.org/unknown",
            "https://example.invalid/fixture?provider=rest.uniprot.org",
        ):
            with self.subTest(url=url), self.assertRaises(AssertionError):
                self._fake_fetcher(url)

    def test_fixture_routes_match_exact_provider_paths(self):
        for (host, path), expected in V02_ENDPOINTS.items():
            self.assertEqual(_fixture_endpoint(f"https://{host}{path}"), expected)
        query = urllib.parse.urlencode({"query": "(taxonomy_id:6137) AND (reviewed:true)"})
        self.assertEqual(
            _fixture_endpoint(f"https://rest.uniprot.org/uniprotkb/search?{query}"), "cubozoa"
        )

    def test_run_audit_writes_expected_artifacts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            comparison_path = seed_received_pins(root)
            csv_path = root / "bothrops.csv"
            csv_path.write_text("endpoint,group\nbleeding,PLA2\nbleeding,SVSP\n", encoding="utf-8")
            out_dir = root / "out"
            summary = v02.run_audit(
                root,
                bothrops_csv=csv_path,
                out_dir=out_dir,
                fetcher=self._fake_fetcher,
                received_comparison=comparison_path,
            )
            self.assertEqual(summary["families_audited"], 2)
            self.assertEqual(summary["pins_checked"], 2)
            readme = (out_dir / "README.md").read_text(encoding="utf-8")
            self.assertIn("2/2", readme)
            self.assertIn("matches the recorded Morbakka query total: True", readme)

    def test_resolution_note_variants_and_error_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            with self.assertRaises(ValueError):
                v02.load_received_morbakka_pins(root)

            empty_csv = root / "empty.csv"
            empty_csv.write_text("endpoint,group\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                v02.load_bothrops_families(empty_csv)
            with self.assertRaises(ValueError):
                v02.query_bothrops_references(["UNKNOWN_TOXIN"], self._fake_fetcher, [])

            for needle in (
                "uniprot",
                "ncbi-search",
                "ncbi-summary",
                "europepmc",
                "cubozoa",
            ):

                def fail_at(url: str, target: str = needle) -> v02.FetchResult:
                    if _fixture_endpoint(url) == target:
                        return make_result(url, {"error": "down"}, status=503)
                    return self._fake_fetcher(url)

                with self.subTest(needle=needle), self.assertRaises(RuntimeError):
                    if needle == "uniprot":
                        v02.query_bothrops_references(["PLA2"], fail_at, [])
                    else:
                        v02.query_morbakka_cubozoa_audit(fail_at, [], {"PV987723.2": 1021})

        # Incomplete search & 702bp branches
        def incomplete(url: str) -> v02.FetchResult:
            if _fixture_endpoint(url) == "ncbi-search" and _morbakka_nuccore_query(url):
                return make_result(url, {"esearchresult": {"count": "10", "idlist": ["1"]}})
            return self._fake_fetcher(url)

        rep = v02.query_morbakka_cubozoa_audit(incomplete, [], {"PV987723.2": 1021})
        self.assertFalse(rep["morbakka_query_record_count_complete"])
        self.assertIn("not retrieved", rep["resolution_note"])

        rep_mismatch = v02.query_morbakka_cubozoa_audit(self._fake_fetcher, [], {"MISSING1.1": 100})
        self.assertEqual(
            rep_mismatch["pinned_accession_reconciliation"]["MISSING1.1"]["length_comparison"],
            "mismatch_or_missing",
        )

        def found_702(url: str) -> v02.FetchResult:
            if _fixture_endpoint(url) == "ncbi-summary":
                return make_result(
                    url,
                    {"result": {"1": {"accessionversion": "X1.1", "title": "t", "slen": 702}}},
                )
            return self._fake_fetcher(url)

        rep_702 = v02.query_morbakka_cubozoa_audit(found_702, [], {"X1.1": 702})
        self.assertTrue(rep_702["morbakka_702bp_whole_record_observed"])

    def test_real_received_inventory_retains_all_sixteen_without_private_output(self):
        pins = v02.load_received_morbakka_pins(v02.ROOT)
        self.assertEqual(len(pins), 16)
        self.assertEqual(
            {v for v in pins if v.startswith("BK")}, {f"BK067{n}.1" for n in range(245, 253)}
        )
        self.assertEqual(sum(n is None for n in pins.values()), 8)
        self.assertEqual(pins["PV987723.2"], 1021)
        self.assertNotIn("PV987723.1", pins)

    def test_missing_expected_lengths_remain_unknown(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            seed_received_pins(root)
            pins = v02.load_received_morbakka_pins(root)
            report = v02.query_morbakka_cubozoa_audit(self._fake_fetcher, [], pins)
            bk = report["pinned_accession_reconciliation"]["BK067252.1"]
            self.assertTrue(bk["version_observed"])
            self.assertIsNone(bk["matches_pin"])
            self.assertEqual(bk["observed_bp"], 2195)
            self.assertEqual(bk["length_comparison"], "unavailable_expected_length")
            self.assertIn("1 expected lengths unavailable", report["resolution_note"])

    def test_original_comparison_digest_rejects_changed_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            comparison = seed_received_pins(root)
            comparison.write_bytes(comparison.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "bytes differ"):
                v02.load_received_morbakka_pins(root, received_comparison=comparison)

    def test_received_inventory_rejects_omitted_duplicate_and_malformed_records(self):
        changes = [
            ("tpa_versions", []),
            ("tpa_versions", ["BK067252.1"] * 2),
            ("tpa_versions", ["PV987723.2"]),
            ("tpa_versions", ["not-versioned"]),
            ("records", 16),
            ("received_pv_total_bp", 0),
            ("records", True),
        ]
        for key, value in changes:
            with self.subTest(key=key, value=value), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                seed_received_pins(root)
                path = root / v02.SCIENTIFIC_RECEIVING_REL
                obj = json.loads(path.read_text())
                obj["morbakka"][key] = value
                path.write_text(json.dumps(obj))
                with self.assertRaises(ValueError):
                    v02.load_received_morbakka_pins(root)
        for change in ("duplicate", "version", "length"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                seed_received_pins(root)
                path = root / v02.MORBAKKA_AUDIT_REL
                obj = json.loads(path.read_text())
                rows = obj["genbank_feature_inventory"]
                if change == "duplicate":
                    rows.append(rows[0])
                elif change == "version":
                    rows[0]["version"] = "PV987723.bad"
                else:
                    rows[0]["length_bp"] = True
                path.write_text(json.dumps(obj))
                with self.assertRaises(ValueError):
                    v02.load_received_morbakka_pins(root)

    def test_rebound_comparison_still_requires_source_identity_and_total(self):
        for change in ("source", "set", "key", "length", "total"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                comparison = seed_received_pins(root)
                obj = json.loads(comparison.read_text())
                if change == "source":
                    obj["source_input_pins"][0]["sha256"] = "b" * 64
                elif change == "set":
                    obj["tpa_reference"]["BK067251.1"] = obj["tpa_reference"]["BK067252.1"]
                elif change == "key":
                    obj["tpa_reference"]["BK067252.1"]["version"] = "BK067251.1"
                elif change == "length":
                    obj["tpa_reference"]["BK067252.1"]["length_bp"] = 0
                else:
                    obj["tpa_reference"]["BK067252.1"]["length_bp"] = 2194
                raw = json.dumps(obj).encode()
                comparison.write_bytes(raw)
                path = root / v02.SCIENTIFIC_RECEIVING_REL
                rec = json.loads(path.read_text())
                rec["morbakka"]["result"] = {
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
                path.write_text(json.dumps(rec))
                with self.assertRaises(ValueError):
                    v02.load_received_morbakka_pins(root, received_comparison=comparison)

    def test_record_count_is_not_database_or_feature_absence(self):
        row = {"uid": "1", "accession_version": "EXAMPLE1.1", "slen": 1000}
        rep = v02.reconcile_morbakka_records([row], 1, {"EXAMPLE1.1": 1000})
        self.assertTrue(rep["morbakka_query_record_count_complete"])
        self.assertIsNone(rep["morbakka_query_id_coverage_verified"])
        self.assertFalse(rep["cited_702bp_identity_resolved"])
        self.assertFalse(rep["feature_or_subsequence_absence_established"])
        self.assertNotIn("exists in NCBI", rep["resolution_note"])
        rep = v02.reconcile_morbakka_records([row], 2, {"EXAMPLE1.1": 1000}, search_ids=["1", "2"])
        self.assertFalse(rep["morbakka_query_id_coverage_verified"])
        self.assertIn("1 of 2", rep["resolution_note"])

    def test_duplicate_missing_and_excess_query_identities_cannot_prove_coverage(self):
        row = {"uid": "1", "accession_version": "EXAMPLE1.1", "slen": 1000}
        variants = [
            ([row, row], 2, None),
            ([row], 0, None),
            ([{**row, "slen": None}], 1, None),
            ([row], -1, None),
            ([row], True, None),
            ([row], 1, ["1", "1"]),
            ([row], 1, ["2"]),
        ]
        for rows, count, ids in variants:
            with self.subTest(rows=rows, count=count, ids=ids), self.assertRaises(ValueError):
                v02.reconcile_morbakka_records(rows, count, {"EXAMPLE1.1": 1000}, search_ids=ids)
        with self.assertRaises(ValueError):
            v02.reconcile_morbakka_records([row], 1, {})

        def duplicated_search(url):
            if _fixture_endpoint(url) == "ncbi-search":
                return make_result(url, {"esearchresult": {"count": "2", "idlist": ["1", "1"]}})
            return self._fake_fetcher(url)

        with self.assertRaises(ValueError):
            v02.query_morbakka_cubozoa_audit(duplicated_search, [], {"EXAMPLE1.1": 1000})

    def test_adapter_does_not_coerce_invalid_query_counts_or_lengths(self):
        for value in (True, False, 1.75, -1, "1.0", "01", None):

            def bad_count(url, value=value):
                if _fixture_endpoint(url) == "ncbi-search":
                    return make_result(url, {"esearchresult": {"count": value, "idlist": ["1"]}})
                return self._fake_fetcher(url)

            with self.subTest(count=value), self.assertRaises(ValueError):
                v02.query_morbakka_cubozoa_audit(bad_count, [], {"PV987723.2": 1021})
        for value in (True, 1000.75, 0, "1000", None):

            def bad_length(url, value=value):
                if _fixture_endpoint(url) == "ncbi-summary":
                    return make_result(
                        url, {"result": {"1": {"accessionversion": "PV987723.2", "slen": value}}}
                    )
                return self._fake_fetcher(url)

            with self.subTest(length=value), self.assertRaises(ValueError):
                v02.query_morbakka_cubozoa_audit(bad_length, [], {"PV987723.2": 1000})
        self.assertEqual(v02._query_count(0), 0)
        self.assertEqual(v02._query_count("45"), 45)

    def test_adapter_requires_uid_identity_and_string_uid_list(self):
        def wrong_uid(url):
            if _fixture_endpoint(url) == "ncbi-summary":
                return make_result(
                    url,
                    {
                        "result": {
                            "1": {"uid": "99", "accessionversion": "PV987723.2", "slen": 1021}
                        }
                    },
                )
            return self._fake_fetcher(url)

        with self.assertRaisesRegex(ValueError, "UID differs"):
            v02.query_morbakka_cubozoa_audit(wrong_uid, [], {"PV987723.2": 1021})
        for ids in ([True], [1], [""], ["0"], ["1.5"], "1"):

            def bad_ids(url, ids=ids):
                if _fixture_endpoint(url) == "ncbi-search":
                    return make_result(url, {"esearchresult": {"count": "1", "idlist": ids}})
                return self._fake_fetcher(url)

            with self.subTest(ids=ids), self.assertRaises(ValueError):
                v02.query_morbakka_cubozoa_audit(bad_ids, [], {"PV987723.2": 1021})

    def test_receipt_binds_consumed_bytes_when_path_changes_during_requests(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            comparison = seed_received_pins(root)
            original = comparison.read_bytes()
            csv_path = root / "bothrops.csv"
            csv_path.write_text("group\nPLA2\n")

            def mutate_after_validation(url):
                comparison.write_bytes(original + b" ")
                return self._fake_fetcher(url)

            v02.run_audit(
                root,
                bothrops_csv=csv_path,
                out_dir=root / "out",
                fetcher=mutate_after_validation,
                received_comparison=comparison,
            )
            report = json.loads((root / "out/morbakka-cubozoa-audit.json").read_text())
            received = report["received_inputs"][-1]
            self.assertEqual(received["sha256"], hashlib.sha256(original).hexdigest())
            self.assertEqual(received["bytes"], len(original))
            self.assertNotEqual(
                hashlib.sha256(comparison.read_bytes()).hexdigest(), received["sha256"]
            )

    def test_existing_output_is_preserved_before_any_request(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "out"
            output.mkdir()
            (output / "README.md").write_text("original evidence")
            fetcher = MagicMock()
            with self.assertRaisesRegex(ValueError, "fresh output"):
                v02.run_audit(
                    root, bothrops_csv=root / "missing.csv", out_dir=output, fetcher=fetcher
                )
            fetcher.assert_not_called()
            self.assertEqual((output / "README.md").read_text(), "original evidence")

    def test_main_and_default_fetcher_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            comparison_path = seed_received_pins(root)
            csv_path = root / "bothrops.csv"
            csv_path.write_text("endpoint,group\nbleeding,CRISP\n", encoding="utf-8")
            out_dir = root / "out"
            with patch.object(v02, "default_fetcher", side_effect=self._fake_fetcher):
                rc = v02.main(
                    [
                        "--root",
                        str(root),
                        "--bothrops-csv",
                        str(csv_path),
                        "--out-dir",
                        str(out_dir),
                        "--received-comparison",
                        str(comparison_path),
                    ]
                )
            self.assertEqual(rc, 0)

        resp = MagicMock()
        resp.read.return_value = b"{}"
        resp.status = 200
        cm = MagicMock()
        cm.__enter__.return_value = resp
        cm.__exit__.return_value = False
        with patch.object(v02.urllib.request, "urlopen", return_value=cm):
            self.assertEqual(v02.default_fetcher("https://example.invalid/ok").status, 200)

        http_err = urllib.error.HTTPError(
            "https://example.invalid/err", 404, "Not Found", {}, io.BytesIO(b"nope")
        )
        with http_err, patch.object(v02.urllib.request, "urlopen", side_effect=http_err):
            err_res = v02.default_fetcher("https://example.invalid/err")
            self.assertEqual(err_res.status, 404)
            self.assertEqual(err_res.body, b"nope")
            self.assertEqual(err_res.sha256, hashlib.sha256(b"nope").hexdigest())
        self.assertTrue(http_err.closed)


if __name__ == "__main__":
    unittest.main()
