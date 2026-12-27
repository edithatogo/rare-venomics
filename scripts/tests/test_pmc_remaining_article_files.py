"""Synthetic article objects only; no live provider requests or publication."""

import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bronze_study_check as study
import yaml

ROOT = Path(__file__).resolve().parents[2]


def encoded(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()


def md5(data):
    return hashlib.md5(data, usedforsecurity=False).hexdigest()


class ArticleQualificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "receipt.json"
        self.contract = json.loads((ROOT / study.ARTICLE_CONTRACT).read_bytes())
        self.group = self.contract["groups"][0]
        self.payloads = {"first.pdf": b"synthetic opaque PDF"}
        self.images = {"image.png": b"synthetic image"}
        self.metadata_path = self.root / "article.json"
        self.listing_path = self.root / "listing.xml"
        self.rebuild()

    def rebuild(self):
        version = self.group["version"]
        base = "s3://" + study.ARTICLE_BUCKET + "/" + version + "/"
        media = {**self.payloads, **self.images}
        self.metadata = {
            "pmcid": self.group["pmcid"],
            "version": 1,
            "doi": self.group["doi"],
            "license_code": "CC BY",
            "is_pmc_openaccess": True,
            "is_manuscript": False,
            "is_retracted": False,
            "xml_url": base + version + ".xml?md5=" + "0" * 32,
            "text_url": base + version + ".txt?md5=" + "1" * 32,
            "pdf_url": base + version + ".pdf?md5=" + "2" * 32,
            "media_urls": [base + name + "?md5=" + md5(data) for name, data in media.items()],
        }
        self.group["media_count"] = len(media)
        self.group["image_count"] = len(self.images)
        self.group["original_count"] = len(self.payloads)
        self.group["original_bytes"] = sum(map(len, self.payloads.values()))
        extensions = {}
        for name in self.payloads:
            kind = Path(name).suffix
            extensions[kind] = extensions.get(kind, 0) + 1
        self.group["extensions"] = extensions
        self.refresh_metadata()
        self.listed = {version + "/" + version + suffix: 1 for suffix in (".xml", ".txt", ".pdf")}
        self.listed[version + "/" + version + ".json"] = len(self.metadata_raw)
        self.listed.update({version + "/" + name: len(data) for name, data in media.items()})
        self.refresh_listing()

    def refresh_metadata(self):
        self.metadata_raw = encoded(self.metadata)
        self.group["metadata_sha256"] = study.acq.digest(self.metadata_raw)
        self.metadata_path.write_bytes(self.metadata_raw)
        if hasattr(self, "listed"):
            version = self.group["version"]
            self.listed[version + "/" + version + ".json"] = len(self.metadata_raw)
            self.refresh_listing()

    def refresh_listing(self):
        entries = "".join(
            f"<Contents><Key>{escape(key)}</Key><Size>{size}</Size>"
            '<ETag>"not-a-checksum-2"</ETag></Contents>'
            for key, size in self.listed.items()
        )
        self.listing_raw = (
            '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
            "<Name>pmc-oa-opendata</Name>"
            f"<Prefix>{self.group['version']}/</Prefix>"
            "<MaxKeys>500</MaxKeys>"
            f"<KeyCount>{len(self.listed)}</KeyCount>"
            "<IsTruncated>false</IsTruncated>"
            f"{entries}</ListBucketResult>"
        ).encode()
        self.listing_path.write_bytes(self.listing_raw)

    def select(self):
        return study.article_selection(
            self.metadata_path, self.listing_path, self.group, self.contract
        )

    def run_article(self, *, guard=None, change=None):
        requests = []

        def download(source, path, batch, *, observations):
            self.assertEqual(batch.batch_id, "pmc-remaining-article-files")
            self.assertEqual(batch.adapter, "fixed-version")
            self.assertIsNone(source.expected_sha256)
            requests.append(source.url)
            if source.url == self.group["metadata_url"]:
                data = self.metadata_raw
            elif source.url == self.group["listing_url"]:
                data = self.listing_raw
            else:
                self.assertTrue(source.url.startswith(study.ARTICLE_ORIGIN))
                data = self.payloads[source.name]
            observation = {"number": 1, "received_bytes": 0}
            observations.append(observation)
            try:
                if change is not None:
                    data = change(source, path, data)
                path.write_bytes(data)
                return source.url
            finally:
                observation["received_bytes"] = path.stat().st_size if path.exists() else 0

        with (
            patch.object(study, "article_contract", return_value=self.contract),
            patch.object(study.pmc, "require_source", side_effect=guard) as checked,
            patch.object(study.subprocess, "run"),
            patch.object(study.subprocess, "check_output", return_value="b" * 40),
            patch.object(study.acq, "download", side_effect=download),
        ):
            code = study.main(
                [
                    "--source-revision",
                    "a" * 40,
                    "--batch",
                    "a0",
                    "--receipt",
                    str(self.output),
                ]
            )
        return code, json.loads(self.output.read_bytes()), checked, requests

    def test_real_contract_joins_all_four_frozen_nonhuman_article_groups(self):
        with patch.object(study.acq, "download") as download:
            contract = study.article_contract()
        download.assert_not_called()
        self.assertEqual([g["original_count"] for g in contract["groups"]], [13, 14, 4, 3])
        self.assertEqual(sum(g["original_bytes"] for g in contract["groups"]), 12_037_762)
        self.assertEqual(contract["limits"]["original_retries"], 1)
        self.assertEqual(contract["limits"]["qualification_timeout_seconds"], 900)
        self.assertFalse(contract["publication"])
        self.assertFalse(contract["complete_source_backup"])

    def test_selection_excludes_images_and_core_objects_and_uses_explicit_md5(self):
        sources, rows = self.select()
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0].name, "first.pdf")
        self.assertEqual(sources[0].expected_bytes, len(self.payloads["first.pdf"]))
        self.assertEqual(sources[0].publisher_md5, md5(self.payloads["first.pdf"]))
        self.assertIsNone(sources[0].expected_sha256)
        self.assertEqual(rows[0]["provider_checksum_algorithm"], "MD5")
        self.assertEqual(rows[0]["listing_etag_uninterpreted"], '"not-a-checksum-2"')
        self.assertNotIn("first.pdf", json.dumps(rows))
        self.assertFalse(sources[0].url.endswith("?md5=" + sources[0].publisher_md5))

    def test_declarations_reject_other_buckets_versions_and_ambiguous_md5(self):
        base = "s3://pmc-oa-opendata/" + self.group["version"] + "/first.pdf"
        for url in (
            base,
            base + "?md5=no",
            base + "?md5=" + "a" * 32 + "&md5=" + "b" * 32,
            base.replace("s3:", "ftp:") + "?md5=" + "a" * 32,
            base.replace("pmc-oa-opendata", "other-bucket") + "?md5=" + "a" * 32,
            base.replace(".1/", ".2/") + "?md5=" + "a" * 32,
            base.replace("first.pdf", "%2e%2e/other.pdf") + "?md5=" + "a" * 32,
            base + "?md5=" + "a" * 32 + "#fragment",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                study.article_declaration(url, self.group["version"])

    def test_raw_metadata_hash_is_checked_before_json_selection(self):
        self.metadata_path.write_bytes(b"{not-json")
        with self.assertRaises(ValueError):
            self.select()

    def test_identity_licence_and_open_status_are_each_required(self):
        old = copy.deepcopy(self.metadata)
        for key, value in (
            ("pmcid", "PMC999"),
            ("version", True),
            ("doi", "10.1/other"),
            ("license_code", "CC BY-NC"),
            ("is_pmc_openaccess", False),
            ("is_manuscript", True),
            ("is_retracted", True),
        ):
            with self.subTest(key=key):
                self.metadata = {**old, key: value}
                self.refresh_metadata()
                with self.assertRaises(ValueError):
                    self.select()

    def test_duplicate_and_nonfinite_metadata_are_rejected(self):
        for raw in (
            self.metadata_raw.replace(b"{", b'{"pmcid":"duplicate",', 1),
            self.metadata_raw.replace(b"{", b'{"unbounded":NaN,', 1),
        ):
            with self.subTest(raw=raw[:30]):
                self.group["metadata_sha256"] = study.acq.digest(raw)
                self.metadata_path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    self.select()

    def test_listing_requires_complete_unique_versioned_rows(self):
        old = self.listing_raw
        for raw in (
            old.replace(b"<IsTruncated>false", b"<IsTruncated>true"),
            old.replace(b"<MaxKeys>500", b"<MaxKeys>499"),
            old.replace(b"<Name>pmc-oa-opendata", b"<Name>different"),
            old.replace(b"<Size>1</Size>", b"<Size>-1</Size>", 1),
            old.replace(b"<KeyCount>6", b"<KeyCount>7"),
            old.replace(b"<Prefix>", b"<Prefix>other/", 1),
            b'<!DOCTYPE x [<!ENTITY e "x">]>' + old,
        ):
            with self.subTest(raw=raw[:60]), self.assertRaises(ValueError):
                study.article_listing(raw, self.group)

    def test_listing_and_media_must_have_one_to_one_complete_membership(self):
        version = self.group["version"]
        original = dict(self.listed)
        for update in ("extra", "missing", "duplicate_media", "wrong_total"):
            with self.subTest(update=update):
                self.listed = dict(original)
                self.rebuild()
                if update == "extra":
                    self.listed[version + "/unknown.bin"] = 1
                elif update == "missing":
                    del self.listed[version + "/first.pdf"]
                elif update == "duplicate_media":
                    self.metadata["media_urls"][1] = self.metadata["media_urls"][0]
                    self.refresh_metadata()
                else:
                    self.listed[version + "/first.pdf"] += 1
                self.refresh_listing()
                with self.assertRaises(ValueError):
                    self.select()

    def test_success_uses_real_selection_measurement_and_opaque_pdf_review(self):
        code, report, checked, requests = self.run_article()
        self.assertEqual(code, 0)
        self.assertEqual(checked.call_count, 2)
        self.assertEqual(len(requests), 3)
        self.assertEqual(report["verified_count"], 1)
        self.assertEqual(report["unattempted_count"], 0)
        self.assertEqual(report["byte_verified_count"], 1)
        self.assertEqual(report["source_bindings_before"], report["source_bindings_after"])
        self.assertEqual(
            report["files"][0]["observation"]["sha256"],
            study.acq.digest(self.payloads["first.pdf"]),
        )
        self.assertEqual(report["files"][0]["document_review"]["container"], "opaque_pdf")
        self.assertTrue(report["temporary_originals_cleanup_complete"])
        self.assertTrue(report["temporary_metadata_cleanup_complete"])
        for key in (
            "raw_retained",
            "publication",
            "disclosure_approved",
            "scientific_admission",
            "complete_dataset_backup",
            "contents_reviewed",
        ):
            self.assertFalse(report[key])
        self.assertFalse(list(self.root.glob("fixed-article-*")))

    def test_metadata_drift_prevents_even_the_listing_and_all_original_requests(self):
        self.metadata_raw += b" "
        code, report, _, requests = self.run_article()
        self.assertEqual(code, 1)
        self.assertEqual(requests, [self.group["metadata_url"]])
        self.assertEqual(report["metadata"][0]["status"], "incomplete")
        self.assertEqual(report["metadata"][1]["status"], "unattempted")
        self.assertFalse(report["selection_validated"])
        self.assertEqual(report["unattempted_count"], 1)
        self.assertFalse(report["payloads_downloaded"])
        self.assertTrue(report["temporary_metadata_cleanup_complete"])

    def test_one_md5_failure_retains_the_other_independent_success(self):
        self.payloads["second.pdf"] = b"another opaque PDF"
        self.rebuild()

        def change(source, _path, data):
            return b"x" * len(data) if source.name == "first.pdf" else data

        code, report, _, _ = self.run_article(change=change)
        self.assertEqual(code, 1)
        self.assertEqual([row["status"] for row in report["files"]], ["incomplete", "verified"])
        self.assertEqual(report["files"][0]["failure_type"], "StudyDigestMismatch")
        self.assertEqual(report["verified_count"], 1)
        self.assertEqual(report["original_transferred_bytes"], self.group["original_bytes"])
        self.assertTrue(report["temporary_originals_cleanup_complete"])

    def test_short_original_is_retained_as_a_size_failure(self):
        def change(source, _path, data):
            return data[:-1] if source.name == "first.pdf" else data

        code, report, _, _ = self.run_article(change=change)
        self.assertEqual(code, 1)
        self.assertEqual(report["files"][0]["failure_type"], "StudySizeMismatch")
        self.assertEqual(
            report["files"][0]["file_bytes_at_cleanup"], len(self.payloads["first.pdf"]) - 1
        )
        self.assertFalse(report["files"][0]["bytes_verified"])
        self.assertTrue(report["temporary_originals_cleanup_complete"])

    def test_actual_metadata_alarm_keeps_unattempted_originals_and_restores_handler(self):
        previous = study.signal.getsignal(study.signal.SIGALRM)

        def slow(source, _path, data):
            if source.url == self.group["metadata_url"]:
                study.time.sleep(0.1)
            return data

        with patch.dict(study.ARTICLE_LIMITS, {"metadata_timeout_seconds": 0.02}):
            code, report, _, requests = self.run_article(change=slow)
        self.assertEqual(code, 1)
        self.assertEqual(len(requests), 1)
        self.assertEqual(report["metadata_failure_type"], "ArticleDeadline")
        self.assertEqual(report["unattempted_count"], 1)
        self.assertTrue(report["temporary_metadata_cleanup_complete"])
        self.assertEqual(study.signal.getitimer(study.signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(study.signal.getsignal(study.signal.SIGALRM), previous)

    def test_actual_original_alarm_retains_partial_outcome_and_cleans(self):
        self.payloads["second.pdf"] = b"another opaque PDF"
        self.rebuild()

        def slow(source, path, data):
            if source.name == "first.pdf":
                path.write_bytes(data[:3])
                study.time.sleep(0.1)
            return data

        with patch.dict(study.ARTICLE_LIMITS, {"max_original_timeout_seconds": 0.02}):
            code, report, _, _ = self.run_article(change=slow)
        self.assertEqual(code, 1)
        self.assertEqual(report["files"][0]["failure_type"], "ArticleDeadline")
        self.assertEqual(report["files"][0]["file_bytes_at_cleanup"], 3)
        self.assertEqual(report["files"][1]["status"], "verified")
        self.assertTrue(report["temporary_originals_cleanup_complete"])
        self.assertFalse(report["raw_retained"])

    def test_total_budget_preserves_later_files_as_unattempted(self):
        self.payloads["second.pdf"] = b"another opaque PDF"
        self.rebuild()
        clock = [0.0]

        def exhaust(source, _path, data):
            if source.name == "first.pdf":
                clock[0] = 901.0
            return data

        with patch.object(study.time, "monotonic", side_effect=lambda: clock[0]):
            code, report, _, _ = self.run_article(change=exhaust)
        self.assertEqual(code, 1)
        self.assertEqual(report["failure_type"], "ArticleDeadline")
        self.assertEqual([row["status"] for row in report["files"]], ["verified", "unattempted"])
        self.assertEqual(report["unattempted_count"], 1)
        self.assertTrue(report["temporary_originals_cleanup_complete"])

    def test_after_main_failure_preserves_verified_bytes_without_aggregate_success(self):
        code, report, checked, _ = self.run_article(guard=[None, ValueError("main advanced")])
        self.assertEqual(code, 1)
        self.assertEqual(checked.call_count, 2)
        self.assertEqual(report["verified_count"], 1)
        self.assertFalse(report["source_after_validated"])
        self.assertEqual(report["source_after_failure_type"], "ValueError")
        self.assertEqual(report["status"], "incomplete")

    def test_changed_source_bytes_are_detected_after_the_transfer(self):
        name = "scripts/bronze_study_check.py"
        copy_path = self.root / "source-copy.py"
        copy_path.write_bytes((ROOT / name).read_bytes())
        original = study.acq.local_path

        def local(root, relative):
            if root == study.ROOT and relative == name:
                return copy_path
            return original(root, relative)

        def alter(source, _path, data):
            if source.name == "first.pdf":
                copy_path.write_bytes(b"changed synthetic source")
            return data

        with patch.object(study.acq, "local_path", side_effect=local):
            code, report, _, _ = self.run_article(change=alter)
        self.assertEqual(code, 1)
        self.assertEqual(report["verified_count"], 1)
        self.assertNotEqual(report["source_bindings_before"], report["source_bindings_after"])
        self.assertFalse(report["source_after_validated"])

    def test_cleanup_failure_prevents_acceptance_even_if_final_directory_removal_succeeds(self):
        original = Path.unlink

        def unlink(path, *args, **kwargs):
            if path.name.startswith("original-"):
                raise OSError("synthetic cleanup failure")
            return original(path, *args, **kwargs)

        with patch.object(Path, "unlink", unlink):
            code, report, _, _ = self.run_article()
        self.assertEqual(code, 1)
        self.assertEqual(report["verified_count"], 1)
        self.assertFalse(report["temporary_originals_cleanup_complete"])
        self.assertFalse(report["files"][0]["cleanup_complete"])
        self.assertFalse(report["raw_retained"])

    def test_existing_alarm_is_not_replaced_or_disabled(self):
        study.signal.setitimer(study.signal.ITIMER_REAL, 30)
        try:
            code, report, checked, requests = self.run_article()
            self.assertEqual(code, 1)
            checked.assert_not_called()
            self.assertFalse(requests)
            self.assertGreater(study.signal.getitimer(study.signal.ITIMER_REAL)[0], 0)
            self.assertFalse(report["source_before_validated"])
        finally:
            study.signal.setitimer(study.signal.ITIMER_REAL, 0)

    def test_existing_transport_retries_without_range_and_rejects_route_changes(self):
        source = self.select()[0][0]
        batch = study.acq.Batch(
            "pmc-remaining-article-files",
            "fixed-version",
            study.ARTICLE_CONTRACT,
            study.ARTICLE_CONTRACT_SHA256,
            study.ARTICLE_CONTRACT_SHA256,
            (source,),
            {"timeout_seconds": 180, "retries": 1},
        )
        target = self.root / "transport"
        observations = []

        class Response(io.BytesIO):
            def geturl(self):
                return source.url

            def getcode(self):
                return 200

        opener = Mock()
        opener.open.side_effect = [OSError("synthetic retry"), Response(self.payloads[source.name])]
        with patch.object(study.acq.urllib.request, "build_opener", return_value=opener) as build:
            study.acq.download(source, target, batch, observations=observations)
        self.assertIsInstance(build.call_args.args[0], study.acq.NoRedirect)
        self.assertEqual([c.args[0] for c in opener.open.call_args_list], [source.url, source.url])
        self.assertEqual([row["number"] for row in observations], [1, 2])
        self.assertEqual(
            [row["received_bytes"] for row in observations], [0, len(self.payloads[source.name])]
        )
        self.assertEqual(target.read_bytes(), self.payloads[source.name])

        class ChangedRoute(Response):
            def geturl(self):
                return "https://example.invalid/changed"

        opener.open.side_effect = [ChangedRoute(b"")]
        with (
            patch.object(study.acq.urllib.request, "build_opener", return_value=opener),
            self.assertRaises(ValueError),
        ):
            study.acq.download(source, target, batch)

    def test_office_measurement_and_indicator_counts_keep_values_private(self):
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w") as archive:
            archive.writestr("[Content_Types].xml", b"<Types/>")
            archive.writestr(
                "word/document.xml", b"<p>contact@example.invalid Copyright file:///home/a</p>"
            )
        self.payloads = {"notes.docx": raw.getvalue()}
        self.rebuild()
        code, report, _, _ = self.run_article()
        self.assertEqual(code, 0)
        entry = report["files"][0]
        self.assertGreater(entry["observation"]["screen"]["email_markers"], 0)
        self.assertGreater(entry["observation"]["screen"]["notice_markers"], 0)
        self.assertGreater(entry["document_review"]["parts_with_file_uri"], 0)
        self.assertFalse(entry["document_review"]["contents_reviewed"])
        self.assertNotIn("contact@example.invalid", json.dumps(report))
        self.assertNotIn("notes.docx", json.dumps(report))

    def test_zip_crc_is_streamed_without_extraction_or_content_clearance(self):
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("nested/data.bin", b"payload")
            archive.comment = b"unreviewed comment"
        path = self.root / "object.zip"
        path.write_bytes(raw.getvalue())
        with patch.object(zipfile.ZipFile, "extractall") as extract:
            result = study.article_document_review(path, ".zip")
        extract.assert_not_called()
        self.assertTrue(result["crc_complete"])
        self.assertEqual(result["member_bytes_processed"], 7)
        self.assertFalse(result["contents_reviewed"])
        self.assertFalse(result["container_comments_reviewed"])
        self.assertEqual(result["archive_comment_bytes"], len(b"unreviewed comment"))
        path.write_bytes(raw.getvalue().replace(b"payload", b"badload"))
        with self.assertRaises(zipfile.BadZipFile):
            study.article_document_review(path, ".zip")

    def test_zip_member_paths_and_expansion_bound_are_required(self):
        path = self.root / "object.zip"
        for name in ("../outside", "/absolute", "C:drive", "a\\b"):
            with self.subTest(name=name):
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr(name, b"x")
                with self.assertRaises(ValueError):
                    study.article_document_review(path, ".zip")
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("bounded", b"1234")
        with (
            patch.dict(study.ARTICLE_LIMITS, {"max_expanded_bytes": 3}),
            self.assertRaises(ValueError),
        ):
            study.article_document_review(path, ".zip")

    def test_insufficient_space_prevents_metadata_and_payload_requests(self):
        with patch.object(study.shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
            code, report, _, requests = self.run_article()
        self.assertEqual(code, 1)
        self.assertFalse(requests)
        self.assertFalse(report["selection_validated"])
        self.assertFalse(report["payloads_downloaded"])
        self.assertEqual(report["unattempted_count"], 1)

    def test_manual_article_selector_is_finite_default_off_and_uses_existing_job(self):
        text = (ROOT / study.pmc.WORKFLOW_PATH).read_text()
        workflow = yaml.safe_load(text)
        triggers = workflow.get("on") or workflow[True]
        inputs = triggers["workflow_dispatch"]["inputs"]
        field = inputs["qualify_remaining_article_files"]
        self.assertEqual(field["type"], "choice")
        self.assertEqual(field["default"], "disabled")
        self.assertEqual(field["options"], ["disabled", "all", "0", "1", "2", "3"])
        self.assertLessEqual(len(inputs), 25)
        self.assertNotIn("qualify_remaining_article_files", triggers["workflow_call"]["inputs"])
        job = text.split("\n  public-study-check:\n", 1)[1]
        for selection, value in (
            ("all", '["a0", "a1", "a2", "a3"]'),
            ("0", '["a0"]'),
            ("1", '["a1"]'),
            ("2", '["a2"]'),
            ("3", '["a3"]'),
        ):
            self.assertIn(
                f"inputs.qualify_remaining_article_files == '{selection}' && '{value}'", job
            )
        for value in (
            "github.ref == 'refs/heads/main'",
            "max-parallel: 2",
            "fail-fast: false",
            "timeout-minutes: 55",
            'case "$ARTICLE_FILES" in disabled|all|0|1|2|3)',
            '"$ZIP_MEMBERS" != "disabled" || "$VERIFY_STUDY" == "true" || '
            '"$RETRY_STUDY" == "true"',
            "inputs.review_mtbls9306_zip_members == 'all'",
            "needs.discovery-intake",
            "path: ${{ runner.temp }}/study-receipt.json",
            "if: always()",
        ):
            self.assertIn(value, job)
        self.assertEqual(job.count("path:"), 1)
        for selector in ("a0", "a1", "a2", "a3"):
            with patch.object(study, "article_main", return_value=0) as main:
                self.assertEqual(
                    study.main(
                        [
                            "--source-revision",
                            "a" * 40,
                            "--batch",
                            selector,
                            "--receipt",
                            str(self.output),
                        ]
                    ),
                    0,
                )
                self.assertEqual(main.call_args.args[0].batch, selector)
