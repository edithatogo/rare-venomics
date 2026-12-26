"""Network-free synthetic T01 source and receipt regressions."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lysosomal_metadata_preflight as preflight


class MetadataPreflight(unittest.TestCase):
    def test_nonnegative_counts_and_strict_uid_identity(self):
        self.assertEqual(
            preflight.esearch({"esearchresult": {"count": "1", "idlist": ["7"]}}), (1, ["7"])
        )
        for count, ids in [
            ("-1", []),
            ("0", ["1"]),
            ("2", ["1", "1"]),
            ("1", [1]),
            ("1", ["a"]),
            (1.5, ["1"]),
            ("1", "7"),
        ]:
            with self.subTest(count=count, ids=ids), self.assertRaises(ValueError):
                preflight.esearch({"esearchresult": {"count": count, "idlist": ids}})
        with self.assertRaises(ValueError):
            preflight.esearch({"esearchresult": {"count": "0", "idlist": [], "errorlist": {}}})
        # Warnings/errors must not be interpreted as an empty successful search.

    def test_summary_and_omics_parser(self):
        self.assertEqual(
            preflight.summary_accessions(
                {
                    "result": {
                        "uids": ["7", "8"],
                        "7": {"entrytype": "GSE", "accession": "GSE1"},
                        "8": {"entrytype": "GDS"},
                    }
                },
                ["7", "8"],
            ),
            ["GSE1"],
        )
        with self.assertRaises(ValueError):
            preflight.summary_accessions({"result": {"uids": ["8"]}}, ["7"])
        hit = {"source": "geo", "id": "GSE1", "description": "not exported"}
        self.assertEqual(
            preflight.omics_page({"count": 1, "datasets": [hit]}, 10),
            (1, [{"source": "geo", "accession": "GSE1"}]),
        )
        for payload in [
            {"count": 2, "datasets": [hit]},
            {"count": 2, "datasets": [hit, hit]},
            {"count": "1", "datasets": [hit]},
            {"count": 1, "datasets": [{"source": "geo", "id": "https://invalid.example"}]},
        ]:
            with self.assertRaises(ValueError):
                preflight.omics_page(payload, 10)

    def test_project_declarations_and_licence_are_not_bytes_or_rights(self):
        self.assertEqual(
            preflight.geo_file_declarations(
                "^SERIES = GSE1\n!Series_supplementary_file = NONE", "GSE1"
            ),
            0,
        )
        with self.assertRaises(ValueError):
            preflight.geo_file_declarations("^SERIES = GSE2", "GSE1")
        rows = [
            {
                "projectAccessions": ["PXD1"],
                "fileName": "synthetic",
                "fileSizeBytes": 7,
                "checksum": "fixture",
                "fileCategory": {"value": "RAW"},
            }
        ]
        self.assertEqual(
            preflight.pride_file_declarations(rows, "PXD1"),
            {
                "declared_files": 1,
                "with_size": 1,
                "with_source_checksum": 1,
                "category_counts": {"RAW": 1},
            },
        )
        for rows_bad in [
            None,
            rows * 2,
            [{"projectAccessions": ["PXD2"], "fileName": "synthetic"}],
        ]:
            with self.assertRaises(ValueError):
                preflight.pride_file_declarations(rows_bad, "PXD1")
        self.assertEqual(preflight.explicit_license({"id": "cc-by-4.0"}), "CC-BY-4.0")
        self.assertIsNone(preflight.explicit_license("unrecognised"))
        self.assertIsNone(preflight.explicit_license(None))

    def test_retry_only_failed_search_requests_and_keep_the_attempts(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            seed, query, out = (root / n for n in ("seed", "query", "out"))
            seed.write_text('{"datasets":[]}')
            statuses = [
                ("ncbi-gds", [500, 500, 500, 200]),
                ("omicsdi", [404, 404, 404, 200]),
                ("ncbi-gds", [404]),
                ("omicsdi", [403]),
                ("omicsdi", [500]),
                ("omicsdi", [404] * 4),
            ]
            # The first six rows spend nine retries. Only seven remain
            # for the last four pages, including a partial retry sequence.
            statuses.extend([("omicsdi", [404] * n) for n in (4, 4, 2, 1)])

            def respond(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                path = Path(args[args.index("--output") + 1])
                self.assertFalse(path.exists())
                if args[-1].startswith(preflight.ZENODO):
                    code = 200
                    data = json.dumps({"id": args[-1].split("/")[-1], "metadata": {}, "files": []})
                else:
                    code = next(codes)
                    data = "unusable prior reply"
                    if code == 200:
                        data = (
                            '{"count":0,"datasets":[]}'
                            if args[-1].startswith(preflight.OMICS)
                            else '{"esearchresult":{"count":"0","idlist":[]}}'
                        )
                path.write_text(data)
                return subprocess.CompletedProcess(args, 0 if code == 200 else 22, str(code))

            for pages, result in ((statuses[:2], 0), (statuses, 2)):
                codes = iter(code for _, expected in pages for code in expected)
                queries = [
                    {"id": str(i), "source": src, "query": f"fixture-{i}", "max_records": 1}
                    for i, (src, _) in enumerate(pages)
                ]
                query.write_text(json.dumps({"queries": queries}))
                with (
                    patch.object(preflight, "SEED", seed),
                    patch.object(preflight, "QUERY", query),
                    patch.object(preflight.subprocess, "check_output", return_value="fixture"),
                    patch.object(preflight.subprocess, "run", side_effect=respond),
                    patch.object(preflight.time, "sleep") as pause,
                ):
                    self.assertEqual(preflight.run(out), result)
                report = json.loads(out.read_text())
                self.assertEqual(report["verified_file_declarations"], len(report["records"]))
                self.assertEqual(report["verified_search_pages"], 2)
                self.assertEqual(report["search_pages_failed"], len(pages) - 2)
                self.assertTrue(all(len(row["requests"]) == 1 for row in report["records"]))
                calls = pause.call_args_list[len(report["records"]) :]
                waits = [p.args[0] for p in calls]
                self.assertEqual(waits[:8], [0.45, 1, 2, 4, 0.45, 40, 40, 40])
                self.assertEqual(waits.count(0.45), len(pages))
                self.assertEqual(waits.count(40), 3 if result == 0 else 13)
                for row, (_, expected) in zip(report["searches"], pages, strict=True):
                    history = row["requests"]
                    self.assertEqual(len({x["url"] for x in history}), 1)
                    self.assertEqual([int(x["http_status"]) for x in history], expected)
                    self.assertEqual(row["status"] == "held", expected[-1] != 200)
                    for response in history:
                        self.assertEqual("sha256" in response, response["http_status"] == "200")

    def test_end_to_end_receipt_preserves_partial_failure(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            seed = root / "seeds.json"
            query = root / "query.json"
            out = root / "receipt.json"
            seed.write_text(
                json.dumps(
                    {
                        "datasets": [
                            {"accession": "GSE1", "scientific_admission": "held"},
                            {"accession": "GSE2", "scientific_admission": "held"},
                            {"accession": "PXD1", "scientific_admission": "held"},
                            {"accession": "PXD2", "scientific_admission": "held"},
                        ]
                    }
                )
            )
            query.write_text(
                json.dumps(
                    {
                        "queries": [
                            {
                                "id": "geo-test",
                                "source": "ncbi-gds",
                                "query": "synthetic",
                                "max_records": 1,
                            },
                            {
                                "id": "omics-test",
                                "source": "omicsdi",
                                "query": "synthetic",
                                "max_records": 1,
                            },
                            {
                                "id": "unsupported",
                                "source": "other",
                                "query": "synthetic",
                                "max_records": 1,
                            },
                            {
                                "id": "invalid-cap",
                                "source": "omicsdi",
                                "query": "synthetic",
                                "max_records": 101,
                            },
                            {
                                "id": "geo-empty",
                                "source": "ncbi-gds",
                                "query": "empty",
                                "max_records": 1,
                            },
                            {
                                "id": "geo-incomplete",
                                "source": "ncbi-gds",
                                "query": "incomplete",
                                "max_records": 1,
                            },
                        ]
                    }
                )
            )

            def fake_curl(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                url = urlsplit(args[-1])
                self.assertIn(url.hostname, preflight.ALLOWED)
                self.assertNotIn("--location", args)
                out_path = Path(args[args.index("--output") + 1])
                if url.hostname == "www.ncbi.nlm.nih.gov":
                    if parse_qs(url.query).get("acc") == ["GSE2"]:
                        return subprocess.CompletedProcess(args, 22, stdout="404", stderr="")
                    data = "^SERIES = GSE1\n!Series_supplementary_file = NONE\n"
                elif url.path.endswith("/PXD2"):
                    data = json.dumps({"accession": "PXD3"})
                elif url.path.endswith("/PXD1"):
                    data = json.dumps({"accession": "PXD1", "license": "cc-by-4.0"})
                elif url.path.endswith("/files/all"):
                    data = json.dumps(
                        [
                            {
                                "projectAccessions": ["PXD1"],
                                "fileName": "fixture",
                                "fileCategory": {"value": "RAW"},
                            }
                        ]
                    )
                elif url.hostname == "zenodo.org":
                    identifier = url.path.rsplit("/", 1)[1]
                    data = json.dumps(
                        {
                            "id": int(identifier),
                            "metadata": {"license": {"id": "cc-by-4.0"}},
                            "files": [{"size": 7, "checksum": "fixture"}],
                        }
                    )
                elif url.path.endswith("esearch.fcgi"):
                    self.assertEqual(parse_qs(url.query)["retmax"], ["1"])
                    term = parse_qs(url.query)["term"]
                    if term == ["empty"]:
                        data = json.dumps({"esearchresult": {"count": "0", "idlist": []}})
                    elif term == ["incomplete"]:
                        data = json.dumps({"esearchresult": {"count": "1", "idlist": []}})
                    else:
                        data = json.dumps({"esearchresult": {"count": "2", "idlist": ["7"]}})
                elif url.path.endswith("esummary.fcgi"):
                    data = json.dumps(
                        {"result": {"uids": ["7"], "7": {"entrytype": "GSE", "accession": "GSE1"}}}
                    )
                elif url.hostname == "www.omicsdi.org":
                    data = json.dumps({"count": 1, "datasets": [{"source": "geo", "id": "GSE1"}]})
                else:
                    self.fail("unexpected source")
                out_path.write_text(data, encoding="utf-8")
                return subprocess.CompletedProcess(args, 0, stdout="200", stderr="")

            with (
                patch.object(preflight, "SEED", seed),
                patch.object(preflight, "QUERY", query),
                patch.object(
                    preflight.subprocess, "check_output", return_value="synthetic-revision"
                ),
                patch.object(preflight.subprocess, "run", side_effect=fake_curl),
                patch.object(preflight.time, "sleep"),
            ):
                self.assertEqual(preflight.main(["--output", str(out)]), 2)
            report = json.loads(out.read_text())
            self.assertFalse(report["scientific_admission"])
            self.assertEqual(report["actual_molecular_file_downloads"], 0)
            self.assertEqual(report["verified_file_declarations"], 5)
            self.assertEqual(len(report["records"]), 7)
            self.assertEqual(sum(row["status"] == "held" for row in report["records"]), 2)
            self.assertEqual(report["verified_search_pages"], 3)
            self.assertEqual(report["search_pages_failed"], 3)
            self.assertEqual(report["search_pages_truncated"], 1)
            self.assertTrue(all(not row["file_bytes_verified"] for row in report["records"]))
            self.assertNotIn('"fileName"', out.read_text())

            seed.write_text(
                json.dumps(
                    {"datasets": [{"accession": "GSE1", "scientific_admission": "admitted"}]}
                )
            )
            with (
                patch.object(preflight, "SEED", seed),
                patch.object(preflight, "QUERY", query),
                patch.object(preflight.subprocess, "run") as transport,
                self.assertRaises(ValueError),
            ):
                preflight.run(out)
            transport.assert_not_called()


if __name__ == "__main__":
    unittest.main()
