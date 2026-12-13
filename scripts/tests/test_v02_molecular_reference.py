"""Offline unit tests for V02 molecular reference audit."""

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


def seed_received_pins(root: Path) -> None:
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
    rec_p.write_text(
        json.dumps({"morbakka": {"chr8_accession": "BK067252.1", "chr8_length_bp": 2195}}),
        encoding="utf-8",
    )


class V02MolecularReferenceTests(unittest.TestCase):
    def _fake_fetcher(self, url: str) -> v02.FetchResult:
        if "rest.uniprot.org" in url and "taxonomy_id%3A6137" in url:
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
        if "rest.uniprot.org" in url:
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
        if "esearch.fcgi" in url:
            ids = ["1", "2"] if "Morbakka" in url and "nuccore" in url else []
            return make_result(url, {"esearchresult": {"count": str(len(ids)), "idlist": ids}})
        if "esummary.fcgi" in url:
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
        if "europepmc" in url:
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

    def test_run_audit_writes_expected_artifacts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            seed_received_pins(root)
            csv_path = root / "bothrops.csv"
            csv_path.write_text("endpoint,group\nbleeding,PLA2\nbleeding,SVSP\n", encoding="utf-8")
            out_dir = root / "out"
            summary = v02.run_audit(
                root, bothrops_csv=csv_path, out_dir=out_dir, fetcher=self._fake_fetcher
            )
            self.assertEqual(summary["families_audited"], 2)
            self.assertEqual(summary["pins_checked"], 2)
            readme = (out_dir / "README.md").read_text(encoding="utf-8")
            self.assertIn("2/2", readme)
            self.assertIn("Complete Morbakka nuccore search: True", readme)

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
                "rest.uniprot.org",
                "esearch.fcgi",
                "esummary.fcgi",
                "europepmc",
                "taxonomy_id%3A6137",
            ):

                def fail_at(url: str, target: str = needle) -> v02.FetchResult:
                    if target in url:
                        return make_result(url, {"error": "down"}, status=503)
                    return self._fake_fetcher(url)

                with self.subTest(needle=needle), self.assertRaises(RuntimeError):
                    if needle == "rest.uniprot.org":
                        v02.query_bothrops_references(["PLA2"], fail_at, [])
                    else:
                        v02.query_morbakka_cubozoa_audit(fail_at, [], {"PV987723.2": 1021})

        # Incomplete search & 702bp branches
        def incomplete(url: str) -> v02.FetchResult:
            if "esearch.fcgi" in url and "Morbakka" in url and "nuccore" in url:
                return make_result(url, {"esearchresult": {"count": "10", "idlist": ["1"]}})
            return self._fake_fetcher(url)

        rep = v02.query_morbakka_cubozoa_audit(incomplete, [], {"PV987723.2": 1021})
        self.assertFalse(rep["complete_nuccore_search"])
        self.assertIn("not retrieved", rep["resolution_note"])

        rep_mismatch = v02.query_morbakka_cubozoa_audit(self._fake_fetcher, [], {"MISSING.1": 100})
        self.assertIn("mismatches remain", rep_mismatch["resolution_note"])

        def found_702(url: str) -> v02.FetchResult:
            if "esummary.fcgi" in url:
                return make_result(
                    url,
                    {"result": {"1": {"accessionversion": "X1", "title": "t", "slen": 702}}},
                )
            return self._fake_fetcher(url)

        rep_702 = v02.query_morbakka_cubozoa_audit(found_702, [], {"X1": 702})
        self.assertTrue(rep_702["morbakka_702bp_public_record_found"])

    def test_main_and_default_fetcher_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            seed_received_pins(root)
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
        with patch.object(v02.urllib.request, "urlopen", side_effect=http_err):
            self.assertEqual(v02.default_fetcher("https://example.invalid/err").status, 404)


if __name__ == "__main__":
    unittest.main()
