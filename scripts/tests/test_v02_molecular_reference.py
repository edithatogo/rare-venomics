"""Offline unit tests for V02 molecular reference audit."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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


class V02MolecularReferenceTests(unittest.TestCase):
    def _fake_fetcher(self, url: str) -> v02.FetchResult:
        if "rest.uniprot.org" in url and "taxonomy_id:6137" in url:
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
            csv_path = root / "bothrops.csv"
            csv_path.write_text("endpoint,group\nbleeding,PLA2\nbleeding,SVSP\n", encoding="utf-8")
            out_dir = root / "out"
            summary = v02.run_audit(
                root, bothrops_csv=csv_path, out_dir=out_dir, fetcher=self._fake_fetcher
            )
            self.assertEqual(summary["families_audited"], 2)
            self.assertTrue((out_dir / "bothrops-toxin-reference.json").is_file())
            self.assertTrue((out_dir / "morbakka-cubozoa-audit.json").is_file())
            self.assertTrue((out_dir / "provenance.json").is_file())
            readme = (out_dir / "README.md").read_text(encoding="utf-8")
            self.assertIn("2/16", readme)
            self.assertIn("False", readme)

    def test_empty_csv_and_unmapped_family_and_http_errors_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            empty_csv = root / "empty.csv"
            empty_csv.write_text("endpoint,group\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                v02.load_bothrops_families(empty_csv)

            with self.assertRaises(ValueError):
                v02.query_bothrops_references(["UNKNOWN_TOXIN"], self._fake_fetcher, [])

            bad = lambda u: make_result(u, {"error": "down"}, status=503)  # noqa: E731
            with self.assertRaises(RuntimeError):
                v02.query_bothrops_references(["PLA2"], bad, [])
            with self.assertRaises(RuntimeError):
                v02.query_morbakka_cubozoa_audit(bad, [])

    def test_main_and_default_fetcher_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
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
            self.assertTrue((out_dir / "README.md").is_file())


if __name__ == "__main__":
    unittest.main()
