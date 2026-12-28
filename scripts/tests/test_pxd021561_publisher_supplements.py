"""Invented payloads for the two fixed publisher identities; no network requests."""

import copy
import hashlib
import io
import json
import signal
import sys
import tempfile
import time
import unittest
import urllib.error
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bronze_study_check as study
import yaml

ROOT = Path(__file__).resolve().parents[2]


def encoded(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()


def md5(raw):
    return hashlib.md5(raw, usedforsecurity=False).hexdigest()


def workbook(size):
    def build(padding):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr("[Content_Types].xml", b"<Types/>")
            archive.writestr("xl/workbook.xml", b"<workbook/>")
            archive.writestr("xl/worksheets/sheet1.xml", b"<worksheet/>")
            archive.writestr("synthetic-padding.bin", padding)
        return stream.getvalue()

    baseline = build(b"")
    return build(b" " * (size - len(baseline)))


class Response(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self.url = url

    def geturl(self):
        return self.url

    def getcode(self):
        return 200

    def getheader(self, _name):
        return None


class PublisherSupplementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "source"
        self.root.mkdir()
        self.output = Path(self.temp.name) / "receipt.json"
        self.contract = json.loads((ROOT / study.ACS_CONTRACT).read_bytes())
        self.payloads = [
            b"%PDF synthetic\n" + b" " * (648_653 - len(b"%PDF synthetic\n")),
            workbook(776_051),
        ]
        for binding in self.contract["upstream_bindings"]:
            target = self.root / binding["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / binding["path"]).read_bytes())
        metadata_binding = self.contract["upstream_bindings"][1]
        metadata_path = self.root / metadata_binding["path"]
        retained = json.loads(metadata_path.read_bytes())
        for index, selected in enumerate(self.contract["objects"]):
            checksum = md5(self.payloads[index])
            original = selected["identity"]["files"][0]
            original.update(supplied_md5=checksum, computed_md5=checksum)
            row = retained["pxd021561_publisher_originals"][index]["files"][0]
            row.update(supplied_md5=checksum, provider_computed_md5=checksum)
        raw = encoded(retained)
        metadata_path.write_bytes(raw)
        metadata_binding.update(size_bytes=len(raw), sha256=study.acq.digest(raw))
        self.metadata = [copy.deepcopy(row["identity"]) for row in self.contract["objects"]]
        fixed = (
            "scripts/bronze_study_check.py",
            "scripts/tests/test_bronze_study_check.py",
            "scripts/tests/test_pxd021561_publisher_supplements.py",
            "scripts/acquisition_batch.py",
            "scripts/pmc_supplement_members.py",
            "tools/hf-release/pyproject.toml",
            "tools/hf-release/uv.lock",
            study.pmc.WORKFLOW_PATH,
        )
        for name in fixed:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        self.requests = []
        self.handlers = []
        self.original_calls = 0
        self.original_effect = None
        self.metadata_effect = None
        self.source_effect = None
        self.free = 10_000_000_000
        self.refresh_contract()

    def refresh_contract(self):
        raw = encoded(self.contract)
        path = self.root / study.ACS_CONTRACT
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        self.contract_digest = study.acq.digest(raw)

    def open(self, request, timeout):
        self.assertGreater(timeout, 0)
        url = request if isinstance(request, str) else request.full_url
        self.assertIsInstance(request, str)
        self.requests.append(url)
        for index, selected in enumerate(self.contract["objects"]):
            if url == selected["metadata_url"]:
                if self.metadata_effect is not None:
                    return self.metadata_effect(index, url)
                return Response(encoded(self.metadata[index]), url)
            if url == selected["identity"]["files"][0]["download_url"]:
                self.original_calls += 1
                if self.original_effect is not None:
                    return self.original_effect(index, url)
                return Response(self.payloads[index], url)
        self.fail("A request escaped the fixed metadata and original routes")

    def opener(self, handler):
        self.handlers.append(handler)
        return SimpleNamespace(open=self.open)

    def run_mode(self, *, batch="acs021561"):
        self.output.unlink(missing_ok=True)
        args = SimpleNamespace(batch=batch, source_revision="1" * 40, receipt=self.output)
        with (
            patch.object(study, "ROOT", self.root),
            patch.object(study, "ACS_CONTRACT_SHA256", self.contract_digest),
            patch.object(study.pmc, "require_source", side_effect=self.source_effect) as source,
            patch.object(study.subprocess, "run"),
            patch.object(study.subprocess, "check_output", return_value="2" * 40 + "\n"),
            patch.object(study.shutil, "disk_usage", return_value=SimpleNamespace(free=self.free)),
            patch.object(study.acq.urllib.request, "build_opener", side_effect=self.opener),
            patch.dict(study.os.environ, {"GITHUB_RUN_ID": "42", "GITHUB_RUN_ATTEMPT": "1"}),
        ):
            result = study.acs_supplement_main(args)
        report = json.loads(self.output.read_bytes())
        self.assertEqual(list(self.output.parent.glob("fixed-publisher-*")), [])
        return result, report, source.call_count

    def test_actual_contract_matches_both_retained_primary_metadata_records(self):
        actual = study.acs_supplement_contract()
        self.assertEqual(actual["selected_count"], 2)
        self.assertEqual(actual["selected_bytes"], 1_424_704)
        self.assertEqual(
            [row["provider_file_id"] for row in actual["objects"]], [25965725, 25965728]
        )
        self.assertEqual(actual["rights"]["declared_license"], "CC BY-NC 4.0")
        self.assertIs(actual["rights"]["deposit_license_applies"], False)

    def test_real_helper_measures_both_invented_originals_after_both_metadata(self):
        result, report, source_calls = self.run_mode()
        self.assertEqual(result, 0)
        self.assertEqual(source_calls, 2)
        self.assertEqual(report["verified_count"], 2)
        self.assertEqual(report["original_transferred_bytes"], 1_424_704)
        self.assertEqual(
            self.requests[:2], [row["metadata_url"] for row in self.contract["objects"]]
        )
        self.assertEqual(len(self.requests), 4)
        self.assertTrue(all(type(handler) is study.acq.NoRedirect for handler in self.handlers))
        for index, row in enumerate(report["files"]):
            self.assertEqual(row["observation"]["sha256"], study.acq.digest(self.payloads[index]))
            self.assertEqual(row["observation"]["size_bytes"], len(self.payloads[index]))
            self.assertEqual(row["declared_license"], "CC BY-NC 4.0")
            self.assertTrue(row["bytes_verified"])
            self.assertTrue(row["cleanup_complete"])
        self.assertEqual(report["source_bindings_before"], report["source_bindings_after"])
        self.assertEqual(report["source_tree"], "2" * 40)
        self.assertEqual(report["files"][0]["document_review"]["container"], "opaque_pdf")
        self.assertFalse(report["files"][0]["document_review"]["decoded"])
        self.assertEqual(report["files"][1]["document_review"]["media_not_reviewed"], 0)
        for key in (
            "publication",
            "disclosure_approved",
            "public_copy_approved",
            "scientific_admission",
            "complete_dataset_backup",
            "contents_reviewed",
            "raw_retained",
        ):
            self.assertIs(report[key], False)
        raw = encoded(report)
        self.assertNotIn(b"ndownloader.figshare.com", raw)
        self.assertNotIn(b"pr0c00737_si_", raw)

    def test_metadata_license_version_and_file_identity_changes_hold_both_originals(self):
        saved = copy.deepcopy(self.metadata)
        changes = (
            ("version", 2),
            ("is_public", False),
            ("is_embargoed", True),
            ("resource_doi", "10.0/another"),
            ("license", {"name": "CC0"}),
            ("files", []),
        )
        for key, value in changes:
            with self.subTest(key=key):
                self.metadata = copy.deepcopy(saved)
                self.metadata[1][key] = value
                self.original_calls = 0
                result, report, _ = self.run_mode()
                self.assertEqual(result, 1)
                self.assertFalse(report["selection_validated"])
                self.assertEqual(self.original_calls, 0)
                self.assertEqual(report["unattempted_count"], 2)
                self.assertTrue(report["temporary_metadata_cleanup_complete"])

    def test_unrelated_metadata_counters_do_not_change_the_fixed_identity(self):
        self.metadata[0]["download_count"] = 100
        self.metadata[0]["unselected_author_text"] = "never emitted"
        result, report, _ = self.run_mode()
        self.assertEqual(result, 0)
        self.assertNotIn("never emitted", json.dumps(report))

    def test_declared_route_change_is_held_before_any_original_request(self):
        self.metadata[0]["files"][0]["download_url"] += "?different"
        result, report, _ = self.run_mode()
        self.assertEqual(result, 1)
        self.assertEqual(self.original_calls, 0)
        self.assertFalse(report["selection_validated"])

    def test_short_original_does_not_erase_the_other_file_success(self):
        self.original_effect = lambda index, url: Response(
            self.payloads[index][:-1] if index == 0 else self.payloads[index], url
        )
        result, report, _ = self.run_mode()
        self.assertEqual(result, 1)
        self.assertEqual([row["status"] for row in report["files"]], ["incomplete", "verified"])
        self.assertEqual(report["files"][0]["failure_type"], "StudySizeMismatch")
        self.assertEqual(report["files"][0]["file_bytes_at_cleanup"], 648_652)
        self.assertEqual(report["verified_count"], 1)

    def test_declared_md5_mismatch_is_distinct_from_size_verification(self):
        self.original_effect = lambda index, url: Response(
            b"!" + self.payloads[index][1:] if index == 0 else self.payloads[index], url
        )
        result, report, _ = self.run_mode()
        self.assertEqual(result, 1)
        self.assertEqual(report["files"][0]["failure_type"], "StudyDigestMismatch")
        self.assertFalse(report["files"][0]["bytes_verified"])
        self.assertEqual(report["files"][1]["status"], "verified")

    def test_redirect_is_a_numeric_hold_without_a_destination_request(self):
        redirects = []

        def original(index, url):
            if index == 0:
                error = urllib.error.HTTPError(
                    url,
                    302,
                    "not emitted",
                    {"Location": "https://example.invalid/unfollowed"},
                    None,
                )
                self.addCleanup(error.close)
                redirects.append(error)
                raise error
            return Response(self.payloads[index], url)

        self.original_effect = original
        result, report, _ = self.run_mode()
        self.assertEqual(result, 1)
        first, second = report["files"]
        self.assertEqual(len(redirects), study.ACS_LIMITS["original_retries"] + 1)
        self.assertTrue(all(error.closed for error in redirects))
        self.assertEqual(first["http_status"], 302)
        self.assertTrue(first["redirect_held"])
        self.assertEqual(first["transferred_bytes"], 0)
        self.assertEqual(len(first["attempts"]), study.ACS_LIMITS["original_retries"] + 1)
        self.assertEqual(second["status"], "verified")
        self.assertEqual(report["redirects_followed"], 0)
        self.assertNotIn("example.invalid", json.dumps(report))
        handler = study.acq.NoRedirect()
        self.assertIsNone(
            handler.redirect_request(None, None, 302, "", {}, "https://example.invalid")
        )

    def test_partial_transport_retry_counts_both_attempts_without_range(self):
        failed = False

        class Partial(Response):
            def read(self, size=-1):
                if self.tell():
                    raise OSError("synthetic connection ended")
                return super().read(17)

        def original(index, url):
            nonlocal failed
            if index == 0 and not failed:
                failed = True
                return Partial(self.payloads[index], url)
            return Response(self.payloads[index], url)

        self.original_effect = original
        result, report, _ = self.run_mode()
        self.assertEqual(result, 0)
        self.assertEqual(
            [row["received_bytes"] for row in report["files"][0]["attempts"]], [17, 648_653]
        )
        self.assertEqual(report["original_transferred_bytes"], 1_424_721)

    def test_metadata_failure_never_requests_either_original(self):
        def metadata(index, url):
            if index:
                raise urllib.error.URLError("synthetic metadata unavailable")
            return Response(encoded(self.metadata[index]), url)

        self.metadata_effect = metadata
        result, report, _ = self.run_mode()
        self.assertEqual(result, 1)
        self.assertEqual(self.original_calls, 0)
        self.assertEqual(report["unattempted_count"], 2)
        self.assertTrue(report["temporary_metadata_cleanup_complete"])

    def test_source_before_and_after_failures_receive_separate_outcomes(self):
        for failure_call in (0, 1):
            with self.subTest(failure_call=failure_call):
                calls = 0

                def source(_root, _revision, *, stop=failure_call):
                    nonlocal calls
                    current = calls
                    calls += 1
                    if current == stop:
                        raise ValueError("synthetic source check changed")

                self.source_effect = source
                self.original_calls = 0
                result, report, _ = self.run_mode()
                self.assertEqual(result, 1)
                self.assertFalse(report["source_after_validated"])
                self.assertEqual(self.original_calls, 0 if failure_call == 0 else 2)

    def test_mid_request_source_file_change_is_rejected_after_byte_qualification(self):
        def original(index, url):
            if index == 0:
                target = self.root / "scripts/acquisition_batch.py"
                target.write_bytes(target.read_bytes() + b"\n")
            return Response(self.payloads[index], url)

        self.original_effect = original
        result, report, _ = self.run_mode()
        self.assertEqual(result, 1)
        self.assertEqual(report["byte_verified_count"], 2)
        self.assertNotEqual(report["source_bindings_before"], report["source_bindings_after"])
        self.assertFalse(report["source_after_validated"])

    def test_reserve_failure_prevents_metadata_and_original_requests(self):
        self.free = study.ACS_LIMITS["reserve_bytes"]
        result, report, _ = self.run_mode()
        self.assertEqual(result, 1)
        self.assertEqual(self.requests, [])
        self.assertFalse(report["payloads_downloaded"])

    def test_real_outer_alarm_is_not_retried_and_restores_handler(self):
        original_handler = signal.getsignal(signal.SIGALRM)

        class Interrupted(Response):
            def read(self, size=-1):
                if not self.tell():
                    return super().read(19)
                signal.setitimer(signal.ITIMER_REAL, 0.005)
                time.sleep(0.03)
                raise AssertionError("outer alarm did not interrupt the response")

        self.original_effect = lambda index, url: (
            Interrupted(self.payloads[index], url)
            if index == 0
            else Response(self.payloads[index], url)
        )
        result, report, _ = self.run_mode()
        self.assertEqual(result, 1)
        self.assertEqual(report["files"][0]["failure_type"], "ArticleDeadline")
        self.assertEqual(report["files"][0]["transferred_bytes"], 19)
        self.assertEqual(len(report["files"][0]["attempts"]), 1)
        self.assertEqual(report["files"][1]["status"], "verified")
        self.assertEqual(signal.getsignal(signal.SIGALRM), original_handler)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertTrue(report["temporary_originals_cleanup_complete"])

    def test_an_existing_alarm_is_preserved_and_no_source_is_requested(self):
        original_handler = signal.getsignal(signal.SIGALRM)
        signal.setitimer(signal.ITIMER_REAL, 10)
        try:
            result, report, _ = self.run_mode()
            self.assertEqual(result, 1)
            self.assertEqual(self.requests, [])
            self.assertFalse(report["source_before_validated"])
            self.assertEqual(signal.getsignal(signal.SIGALRM), original_handler)
            self.assertGreater(signal.getitimer(signal.ITIMER_REAL)[0], 0)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)

    def test_cleanup_failure_prevents_qualification_even_after_measured_success(self):
        original_unlink = Path.unlink

        def unlink(path, *args, **kwargs):
            if path.name == "original-0" and path.exists():
                raise OSError("synthetic cleanup failure")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", unlink):
            result, report, _ = self.run_mode()
        self.assertEqual(result, 1)
        self.assertFalse(report["temporary_originals_cleanup_complete"])
        self.assertEqual(report["verified_count"], 1)
        self.assertEqual(report["unattempted_count"], 1)

    def test_unknown_batch_and_cli_routing_leave_prior_modes_unchanged(self):
        result, report, _ = self.run_mode(batch="acs021562")
        self.assertEqual(result, 1)
        self.assertEqual(self.requests, [])
        self.assertEqual(report["verified_count"], 0)
        arguments = ["--source-revision", "1" * 40, "--receipt", str(self.output)]
        with patch.object(study, "acs_supplement_main", return_value=7) as selected:
            self.assertEqual(study.main([*arguments, "--batch", "acs021561"]), 7)
            self.assertEqual(selected.call_args.args[0].batch, "acs021561")
        with patch.object(study, "article_main", return_value=8) as previous:
            self.assertEqual(study.main([*arguments, "--batch", "a0"]), 8)
            self.assertEqual(previous.call_args.args[0].batch, "a0")

    def test_one_default_false_workflow_input_preserves_finite_study_modes(self):
        raw = (ROOT / study.pmc.WORKFLOW_PATH).read_text()
        workflow = yaml.safe_load(raw)
        trigger = workflow.get("on", workflow.get(True))
        inputs = trigger["workflow_dispatch"]["inputs"]
        self.assertEqual(len(inputs), 25)
        self.assertEqual(
            inputs["qualify_pxd021561_supplements"],
            {
                "description": "Qualify two fixed ACS publisher originals; redirects remain held",
                "required": False,
                "type": "boolean",
                "default": False,
            },
        )
        self.assertNotIn("qualify_pxd021561_supplements", trigger["workflow_call"]["inputs"])
        job = raw.split("\n  public-study-check:\n", 1)[1]
        self.assertIn("inputs.qualify_pxd021561_supplements && '[\"acs021561\"]'", job)
        for selector in (
            "inspect_investigation_contacts",
            "qualify_remaining_article_files",
            "review_mtbls9306_zip_members",
        ):
            self.assertIn("inputs." + selector, job)
        self.assertIn('if [[ "$ACS_SUPPLEMENTS" == "true" && (', job)
        self.assertIn("fail-fast: false", job)
        self.assertIn("max-parallel: 2", job)
        self.assertIn("github.ref == 'refs/heads/main'", job)


if __name__ == "__main__":
    unittest.main()
