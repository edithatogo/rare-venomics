"""Synthetic objects only. Never contact a study or article provider during tests."""

import hashlib
import http.client
import json
import os
import sys
import tempfile
import unittest
import zipfile
import zlib
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bronze_study_check as study

ROOT = Path(__file__).resolve().parents[2]


def example(data=b"placeholder", name="example.txt"):
    return study.StudyFile(
        "study", name, "https://example.invalid/" + name, len(data), study.acq.digest(data)
    )


class StudyPlanTests(unittest.TestCase):
    def test_reader_and_workflow_cover_exactly_the_same_edition(self):
        plan = study.plan()
        self.assertEqual(len(plan), 17)
        self.assertEqual([len(plan[0]), sum(f.expected_bytes for f in plan[0])], [4, 9755582])
        self.assertTrue(all(f.url.startswith(study.PMC) and f.publisher_md5 for f in plan[0]))
        files = [f for group in plan[1:] for f in group]
        self.assertEqual(len(set(f.url for f in files)), 248)
        self.assertEqual(len(set(f.expected_sha256 for f in files)), 242)
        for accession, n, size in (("MTBLS9306", 70, 6383401400), ("MTBLS5430", 178, 51492653451)):
            selected = [f for f in files if f.accession == accession]
            self.assertEqual(len(selected), n)
            self.assertEqual(sum(f.expected_bytes for f in selected), size)
            self.assertTrue(all(f.url.startswith(study.BASE + accession + "/") for f in selected))
        for batch in plan:
            self.assertLessEqual(sum(item.expected_bytes for item in batch), 4_000_000_000)
            self.assertEqual(len({item.accession for item in batch}), 1)
        workflow = (ROOT / study.pmc.WORKFLOW_PATH).read_text()
        inputs, job = workflow.split("\n  public-study-check:\n")
        self.assertNotIn("verify_public_study_files", inputs.split("  workflow_dispatch:")[0])
        for value in [
            "github.event_name == 'workflow_dispatch'",
            "inputs.verify_public_study_files",
            "github.repository == 'edithatogo/rare-venomics'",
            "github.repository_id == '1467227964'",
            "github.ref == 'refs/heads/main'",
            "contents: read",
            "persist-credentials: false",
            "submodules: false",
            "ref: ${{ github.sha }}",
            "max-parallel: 2",
            "fail-fast: false",
            "batch: " + str(list(range(len(plan)))),
            "path: ${{ runner.temp }}/study-receipt.json",
            "if-no-files-found: error",
            "retention-days: 14",
        ]:
            self.assertIn(value, job)
        for token in ["secrets.", "id-token", "write", "upload-folder", "actions/cache"]:
            self.assertNotIn(token, job)
        self.assertEqual(job.count("path:"), 1)

    def test_source_review_accounts_for_the_fixed_register_without_granting_credit(self):
        path = ROOT / study.pmc.DIRECTORY / "administrative-review-2026-12-26.json"
        audit = study.acq.record(path)
        sources = {}
        for item in audit["bindings"]:
            payload = study.acq.record(
                study.acq.local_path(ROOT, item["path"]), expected_digest=item["sha256"]
            )
            sources[Path(item["path"]).name] = payload
        frozen = [r["source_id"] for r in sources["sources.json"]["records"]]
        self.assertEqual(len(set(frozen)), 18)
        rows = audit["records"]
        self.assertEqual([r["source_id"] for r in rows], frozen)
        self.assertFalse(audit["whole_archive_complete"])
        self.assertEqual(audit["new_transfer_credit"], 0)
        self.assertFalse(audit["scientific_admission"])
        old = {r["source_id"]: r for r in sources["coverage-2026-12-25.json"]["records"]}
        articles = {
            r["source_id"]: r for r in sources["article-listings-2026-12-25.json"]["records"]
        }
        self.assertEqual(sum(r["registered_supplements"] for r in rows), 8)
        self.assertEqual(sum("project_terms" in r for r in rows), 7)
        for r in rows:
            key = r["source_id"]
            expected = (
                "partially_archived"
                if old[key]["files"]
                else ("rights_hold" if old[key]["state"] == "rights_hold" else "inventory_pending")
            )
            self.assertEqual(r["status"], expected)
            self.assertFalse(r["complete_source_inventory"])
            self.assertIsNone(r["whole_source_files"])
            self.assertEqual(r["registered_supplements"], len(old[key]["files"]))
            self.assertEqual(r["published_non_image_count"], articles[key].get("non_image_media"))
            self.assertEqual(
                r["additional_declared_media"], articles[key].get("unqualified_media_count")
            )
            if "project_terms" in r:
                self.assertEqual(r["project_terms"]["matched_accession"], key)
                self.assertEqual(r["project_terms"]["status"], 200)
            if key in study.STUDIES:
                info = r["current_deposit"]
                self.assertEqual((info["count"], info["declared_bytes"]), study.STUDIES[key])

    def test_plan_rejects_rebound_members_even_with_a_new_file_pin(self):
        for key, change in [
            ("article", lambda d: d["supplements"].pop()),
            ("article", lambda d: d["supplements"][0].update(licence="unknown")),
            ("index", lambda d: d["studies"].reverse()),
            ("index", lambda d: d["studies"][0].update(provider_revision=3)),
            ("index", lambda d: d["studies"][0]["files"].pop()),
            ("index", lambda d: d["studies"][0]["files"][0].update(file="%2e%2e/b")),
            ("index", lambda d: d["studies"][0]["files"][0].update(file="//x.invalid/")),
            ("index", lambda d: d["studies"][0]["files"][0].update(size_bytes=500_000_001)),
        ]:
            with self.subTest(change=change):
                docs = json.loads((ROOT / study.ARTICLE).read_bytes())
                index = json.loads((ROOT / study.INDEX).read_bytes())
                change(index if key == "index" else docs)
                with (
                    patch.object(study.acq, "record", side_effect=[docs, index]),
                    self.assertRaises(ValueError),
                ):
                    study.plan()
        with patch.object(study, "INDEX_DIGEST", "b" * 64), self.assertRaises(ValueError):
            study.plan()


class StudyCheckTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.path = self.folder / "document"
        free = patch.object(
            study.shutil, "disk_usage", return_value=SimpleNamespace(free=5 * 10**9)
        )
        self.space = free.start()
        self.addCleanup(free.stop)

    def test_counts_without_content(self):
        payload = b"no redistribution email@invalid.example copyright file:///example"
        item = example(payload)
        md5 = hashlib.md5(payload, usedforsecurity=False).hexdigest()
        receipt = {}
        with patch.object(
            study.acq, "download", side_effect=lambda _source, p, _batch: p.write_bytes(payload)
        ):
            self.assertTrue(
                study.check(
                    [
                        item,
                        replace(item, expected_sha256=None, publisher_md5=md5),
                        example(payload, "sample.raw"),
                    ],
                    self.folder,
                    receipt,
                )
            )
        self.assertEqual(list(self.folder.iterdir()), [])
        row, second, opaque = receipt["attempts"]
        self.assertEqual(row["sha256"], item.expected_sha256)
        self.assertEqual(row, second)
        self.assertEqual(
            row["screen"],
            dict(
                container="text",
                email_markers=1,
                local_paths=1,
                notice_markers=2,
                restricted_markers=1,
            ),
        )
        self.assertFalse(opaque["screen"]["contents_reviewed"])
        for text in ["example", "email@", "copyright", item.url, md5]:
            self.assertNotIn(text, json.dumps(receipt))

    def test_failures_leave_no_file_and_next_receipt_survives(self):
        source = example()

        def retrieve(s, p, _):
            self.assertFalse(p.exists())
            p.write_bytes(b"placeholder")
            if s.name == "short.txt":
                raise http.client.IncompleteRead(b"not retained")

        result = {}
        with patch.object(study.acq, "download", side_effect=retrieve):
            self.assertFalse(
                study.check(
                    [
                        replace(source, name="short.txt"),
                        replace(source, expected_bytes=22),
                        replace(source, expected_sha256="f" * 64),
                        replace(source, expected_sha256=None, publisher_md5="0" * 32),
                        replace(source, name="bad.docx"),
                        source,
                    ],
                    self.folder,
                    result,
                )
            )
        self.assertEqual([r["status"] for r in result["attempts"]], ["failed"] * 5 + ["verified"])
        self.assertNotIn("not retained", json.dumps(result))
        self.assertEqual(list(self.folder.iterdir()), [])
        self.space.return_value = SimpleNamespace(free=study.RESERVE)
        with patch.object(study.acq, "download") as download:
            self.assertFalse(study.check([source], self.folder, {}))
            download.assert_not_called()

    def test_document_codec_failure_does_not_stop_the_batch(self):
        with zipfile.ZipFile(self.path, "w", compression=zipfile.ZIP_LZMA) as archive:
            archive.writestr("[Content_Types].xml", b"")
            archive.writestr("word/document.xml", b"text")
        with self.assertRaisesRegex(ValueError, "unsupported"):
            study.inspect_document(self.path, ".docx")
        data = b"placeholder"
        report = {}
        with (
            patch.object(study.acq, "download", side_effect=lambda _s, p, _b: p.write_bytes(data)),
            patch.object(study, "inspect_document", side_effect=zlib.error("private detail")),
        ):
            self.assertFalse(
                study.check(
                    [example(), example(data, "sample.docx"), example(data, "next.txt")],
                    self.folder,
                    report,
                )
            )
        entries = report["attempts"]
        self.assertEqual([e["status"] for e in entries], ["verified", "failed", "verified"])
        self.assertNotIn("private detail", json.dumps(report))
        self.assertNotIn("sha256", entries[1])
        self.assertFalse((self.folder / "temporary-object").exists())

    def test_administrative_document_indicators_across_xml_runs(self):
        with zipfile.ZipFile(self.path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", b"")
            archive.writestr("xl/workbook.xml", b"<sheet state='veryHidden'/>")
            archive.writestr("xl/comments1.xml", b"<t>do not dis</t><t>tribute</t>")
            archive.writestr("xl/sharedStrings.xml", b"<t>Restricted to research use only</t>")
            archive.writestr("xl/part.rels", b"<Relationship TargetMode = 'External'/>")
        report = study.inspect_document(self.path, ".xlsx")
        for label in ("hidden_sheets", "comment_parts", "external_relationships"):
            self.assertEqual(report[label], 1)
        self.assertEqual(report["restricted_markers"], 3)
        self.assertNotIn("research use", json.dumps(report))

    def test_document_check(self):
        with zipfile.ZipFile(self.path, "w") as f:
            f.writestr("[Content_Types].xml", b"")
            f.writestr("word/document.xml", b"license")
            f.writestr("word/media/image1.png", b"opaque")
            f.writestr("word/foo.rels", b'TargetMode="External"')
        data = self.path.read_bytes()
        report = {}
        with patch.object(
            study.acq, "download", side_effect=lambda _source, p, _batch: p.write_bytes(data)
        ):
            self.assertTrue(study.check([example(data, "article.docx")], self.folder, report))
        counts = report["attempts"][0]["screen"]
        self.assertEqual(counts["members"], 4)
        for field in ("embedded_media", "notice_markers", "external_relationships"):
            self.assertEqual(counts[field], 1)
        with self.assertRaises(ValueError):
            study.inspect_document(self.path, ".xlsx")
        for extra in ["word/vbaProject.bin", "../part", "xl/embeddings/object", "XL/WORKBOOK.XML"]:
            with zipfile.ZipFile(self.path, "w") as f:
                f.writestr("[Content_Types].xml", b"")
                f.writestr("xl/workbook.xml", b"")
                f.writestr(extra, b"")
            with self.assertRaises(ValueError):
                study.inspect_document(self.path, ".xlsx")

    def test_main_guards_and_new_receipt_only(self):
        receipt = self.folder / "receipt.json"
        argv = ["--source-revision", "1" * 40, "--receipt", str(receipt), "--batch"]
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(ValueError):
            study.main([*argv, "0"])
        with (
            patch.dict(os.environ, {"GITHUB_RUN_ID": "4", "GITHUB_RUN_ATTEMPT": "2"}),
            patch.object(study.pmc, "require_source") as guard,
            patch.object(study.subprocess, "run"),
            patch.object(study, "check", side_effect=[True, False]),
        ):
            with self.assertRaises(ValueError):
                study.main([*argv, "-1"])
            guard.reset_mock()
            for expected in [0, 1]:
                self.assertEqual(study.main([*argv, "0"]), expected)
                report = json.loads(receipt.read_bytes())
                self.assertEqual(report["batch_count"], 17)
                self.assertEqual(report["status"], "incomplete" if expected else "verified")
                self.assertFalse(
                    any(
                        report[k]
                        for k in (
                            "publication",
                            "scientific_admission",
                            "disclosure_approved",
                            "raw_retained",
                        )
                    )
                )
                with self.assertRaises(ValueError):
                    study.main([*argv, "0"])
                receipt.unlink()
            self.assertEqual(guard.call_count, 6)
