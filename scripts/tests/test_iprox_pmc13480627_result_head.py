"""Synthetic controls for one fixed iProX result HEAD; no original body fixtures."""

from __future__ import annotations

import copy
import io
import json
import os
import shutil
import signal
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import proteomexchange_source_inventory as px
import test_iprox_pmc13480627_metadata as metadata_fixture
import test_proteomexchange_source_inventory as header_fixture

REVISION = "b" * 40
MARKER = "SYNTHETIC-HEADER-VALUE"


def fixture():
    metadata, value = metadata_fixture.fixture()
    contract = copy.deepcopy(px.load_iprox_pmc_result_contract(px.ROOT))
    return metadata, value, contract


class IproxResultHeadContractTests(unittest.TestCase):
    def test_fixed_contract_and_complete_source_binding_keep_the_two_other_holds(self):
        contract = px.load_iprox_pmc_result_contract(px.ROOT)
        spec = contract["spec"]
        self.assertEqual(spec["selected_declaration"]["value"], px.IPROX_PMC_RESULT_URI)
        self.assertEqual(spec["selected_declaration"]["accession"], "MS:1002849")
        self.assertEqual(spec["selected_file_id"], px.IPROX_PMC_RESULT_FILE_ID)
        self.assertEqual(spec["selected_head_count"], 1)
        self.assertEqual(spec["head_method"], "HEAD")
        self.assertEqual(spec["head_real_alarm_seconds"], 10)
        self.assertEqual(spec["head_timeout_seconds"], 10)
        self.assertEqual(spec["head_retries"], 0)
        self.assertFalse(spec["prior_result_display_oversize_hold"])
        self.assertTrue(spec["raw_original_display_oversize_hold"])
        self.assertIsNone(spec["ui_xml_original_locator"])
        self.assertFalse(spec["original_body_requests"])
        self.assertFalse(spec["get_fallback"])
        self.assertFalse(spec["redirects"])
        identity = px.iprox_pmc_result_source_identity(px.ROOT)
        self.assertEqual(identity["contract_sha256"], px.IPROX_PMC_CONTRACT_SHA256)
        self.assertEqual(
            identity["result_head_contract_sha256"], px.IPROX_PMC_RESULT_CONTRACT_SHA256
        )
        self.assertEqual(identity["selected_result_file_id"], px.IPROX_PMC_RESULT_FILE_ID)
        self.assertEqual(
            {row["path"] for row in identity["files"]},
            {*px.CODE, *px.IPROX_PMC_EXTRA_CODE, *px.IPROX_PMC_RESULT_EXTRA_CODE},
        )
        self.assertEqual(len(identity["files"]), 18)

    def test_changed_head_contract_fails_before_any_request(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / px.IPROX_PMC_RESULT_CONTRACT_PATH
            target.parent.mkdir(parents=True)
            original = (px.ROOT / px.IPROX_PMC_RESULT_CONTRACT_PATH).read_bytes()
            target.write_bytes(original.replace(b"result.zip", b"adjacent.zip", 1))
            with self.assertRaises(ValueError):
                px.load_iprox_pmc_result_contract(root)

    def test_extra_tracking_uses_the_unchanged_current_main_guard(self):
        with (
            patch.object(px, "require_iprox_pmc_source") as prior,
            patch.object(px.subprocess, "run") as process,
        ):
            px.require_iprox_pmc_result_source(px.ROOT, REVISION)
        prior.assert_called_once_with(px.ROOT, REVISION)
        self.assertEqual(
            process.call_args.args[0],
            [
                "git",
                "-C",
                str(px.ROOT),
                "ls-files",
                "--error-unmatch",
                "--",
                *px.IPROX_PMC_RESULT_EXTRA_CODE,
            ],
        )
        self.assertEqual(process.call_args.kwargs["timeout"], 30)
        self.assertTrue(process.call_args.kwargs["check"])

    def test_old_pxd040300_search_display_hold_and_conflict_behavior_stay_intact(self):
        row = {
            "accession": "MS:1002849",
            "name": "Search engine output file URI",
            "value": px.IPROX_LOCATOR_PREFIX + "synthetic-search.msf",
        }
        observation = px.iprox_header_observation(row)
        self.assertTrue(observation["prior_display_oversize_hold"])
        response = header_fixture.IproxHeadResponse(row["value"])
        with patch.object(
            px.urllib.request, "build_opener", return_value=Mock(open=Mock(return_value=response))
        ):
            px.head_iprox_object(row, observation)
        self.assertEqual(observation["status"], "head_size_received")
        self.assertTrue(observation["prior_display_size_conflict"])
        self.assertFalse(observation["raw_bytes_verified"])
        self.assertFalse(observation["original_body_read"])
        self.assertTrue(response.closed)

    def test_result_head_requires_the_received_metadata_identity(self):
        metadata, value, contract = fixture()
        parsed = px.parse_iprox_pmc_metadata(px.canonical(value), metadata)
        receipt = {
            "metadata": {"status": "metadata_received", "project_metadata": parsed},
            "result_head": {"head_requests": 0},
        }
        for change in ("status", "file_id", "category"):
            changed = copy.deepcopy(receipt)
            if change == "status":
                changed["metadata"]["status"] = "held"
            else:
                row = next(
                    row
                    for row in changed["metadata"]["project_metadata"]["files"]
                    if row["category"] == "SEARCH"
                )
                row[change] = "unmatched"
            with (
                self.subTest(change=change),
                patch.object(px, "head_iprox_object") as head,
                self.assertRaises(ValueError),
            ):
                px.receive_iprox_pmc_result_head(changed, contract)
            head.assert_not_called()


class IproxResultHeadMainTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        self.work = self.folder / "work"
        self.receipt = self.folder / "receipt.json"
        self.metadata, self.value, self.contract = fixture()
        self.metadata_raw = px.canonical(self.value)
        self.head_headers = [("Content-Length", "6790000"), ("Content-Type", "application/zip")]
        self.head_url = px.IPROX_PMC_RESULT_URI
        self.head_status = 200
        self.head_error = None
        self.metadata_error = None
        self.metadata_slow = False
        self.head_delay = 0
        self.requests = []
        self.head_responses = []
        self.args = [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(self.receipt),
            "--inspect-iprox-pmc13480627-result-head",
        ]

    def open(self, request, timeout):
        method = "GET" if isinstance(request, str) else request.get_method()
        url = request if isinstance(request, str) else request.full_url
        self.requests.append((method, url, timeout))
        if method == "GET":
            self.assertEqual(url, px.IPROX_PMC_API_URL)
            if self.metadata_error is not None:
                raise self.metadata_error
            return metadata_fixture.MetadataResponse(
                url, self.metadata_raw, slow=self.metadata_slow
            )
        self.assertEqual(method, "HEAD")
        self.assertEqual(url, px.IPROX_PMC_RESULT_URI)
        self.assertEqual(request.get_header("Accept-encoding"), "identity")
        if self.head_delay:
            time.sleep(self.head_delay)
        if self.head_error is not None:
            raise self.head_error
        response = header_fixture.IproxHeadResponse(
            self.head_url, self.head_headers, self.head_status
        )
        self.head_responses.append(response)
        return response

    def run_case(self, *, guards=None, free=10_000_000_000):
        identity = {
            "files": [],
            "contract_sha256": px.IPROX_PMC_CONTRACT_SHA256,
            "result_head_contract_sha256": px.IPROX_PMC_RESULT_CONTRACT_SHA256,
        }
        environment = metadata_fixture.context()
        environment["GITHUB_SHA"] = REVISION
        with (
            patch.object(px, "load_iprox_pmc_contract", return_value=self.metadata),
            patch.object(px, "load_iprox_pmc_result_contract", return_value=self.contract),
            patch.object(px, "iprox_pmc_result_source_identity", return_value=identity),
            patch.object(px, "require_iprox_pmc_result_source", side_effect=guards) as guard,
            patch.object(
                px.urllib.request, "build_opener", return_value=Mock(open=self.open)
            ) as opener,
            patch.object(px.shutil, "disk_usage", return_value=SimpleNamespace(free=free)),
            patch.dict(os.environ, environment, clear=False),
        ):
            code = px.main(self.args)
        result = json.loads(self.receipt.read_bytes()) if self.receipt.exists() else None
        return code, result, guard, opener

    def reset_receipt(self):
        if self.receipt.exists():
            self.receipt.unlink()
        self.requests.clear()
        self.head_responses.clear()

    def test_one_fixed_get_then_one_body_free_head_records_only_declared_size(self):
        self.head_headers.extend([("ETag", MARKER), ("Content-MD5", MARKER)])
        code, result, guard, opener = self.run_case()
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "result_head_metadata_received")
        self.assertEqual(
            [(method, url) for method, url, _ in self.requests],
            [("GET", px.IPROX_PMC_API_URL), ("HEAD", px.IPROX_PMC_RESULT_URI)],
        )
        self.assertEqual(self.requests[-1][2], 10)
        self.assertEqual(guard.call_count, 2)
        self.assertTrue(result["source_before_validated"])
        self.assertTrue(result["source_after_validated"])
        self.assertEqual(result["metadata_get_requests"], 1)
        self.assertEqual(result["head_requests"], 1)
        self.assertEqual(result["original_requests"], 0)
        self.assertEqual(result["original_payload_bytes_read"], 0)
        self.assertEqual(result["raw_original_head_requests"], 0)
        head = result["result_head"]
        self.assertEqual(head["file_id"], px.IPROX_PMC_RESULT_FILE_ID)
        self.assertEqual(head["category"], "SEARCH")
        self.assertEqual(head["provider_declared_size_bytes"], 6_790_000)
        self.assertEqual(head["size_source"], "HEAD_Content-Length")
        self.assertTrue(head["within_release_size_limit"])
        self.assertFalse(head["prior_display_oversize_hold"])
        self.assertNotIn("prior_display_size_conflict", head)
        self.assertTrue(head["etag_present"])
        self.assertTrue(head["head_checksum_header_present"])
        self.assertIsNone(head["provider_declared_checksum"])
        self.assertIsNone(head["provider_declared_checksum_algorithm"])
        self.assertFalse(head["raw_bytes_verified"])
        self.assertFalse(head["original_body_read"])
        self.assertTrue(self.head_responses[0].closed)
        self.assertTrue(
            all(
                isinstance(call.args[0], px.acquisition.NoRedirect)
                for call in opener.call_args_list
            )
        )
        for field in (
            "raw_original_oversize_hold_preserved",
            "unlocated_subproject_xml_hold_preserved",
            "instrument_discrepancy_preserved",
            "result_original_byte_qualification_pending",
        ):
            self.assertTrue(result[field])
        self.assertIsNone(result["ui_xml_original_locator"])
        for field in (
            "raw_metadata_retained",
            "provider_checksums_qualified",
            "contents_reviewed",
            "publication",
            "disclosure_approved",
            "scientific_admission",
            "production_accepted",
            "complete_dataset_backup",
        ):
            self.assertFalse(result[field])
        serialized = json.dumps(result)
        for marker in (
            MARKER,
            metadata_fixture.MARKER,
            metadata_fixture.CONTACT,
            px.IPROX_PMC_RESULT_URI,
        ):
            self.assertNotIn(marker, serialized)
        self.assertFalse(self.work.exists())

    def test_missing_ambiguous_encoded_or_html_head_lengths_remain_unknown(self):
        cases = (
            [],
            [("Content-Length", "0")],
            [("Content-Length", "-1")],
            [("Content-Length", "123x")],
            [("Content-Length", "9223372036854775808")],
            [("Content-Length", "100"), ("Content-Length", "100")],
            [("Content-Length", "100"), ("Transfer-Encoding", "chunked")],
            [("Content-Length", "100"), ("Content-Encoding", "gzip")],
            [("Content-Length", "100"), ("Content-Type", "text/html")],
            [("Content-Length", "100"), ("Content-Type", "application/xhtml+xml")],
        )
        for headers in cases:
            with self.subTest(headers=headers):
                self.reset_receipt()
                self.head_headers = headers
                code, result, _, _ = self.run_case()
                self.assertEqual(code, 1)
                self.assertEqual(result["head_requests"], 1)
                self.assertEqual(result["result_head"]["status"], "held")
                self.assertIsNone(result["result_head"]["provider_declared_size_bytes"])
                self.assertIsNone(result["result_head"]["within_release_size_limit"])
                self.assertFalse(result["result_head_size_received"])
                self.assertEqual(len(self.requests), 2)
                self.assertFalse(self.work.exists())
                self.assertTrue(self.head_responses[0].closed)

    def test_http_redirect_and_changed_response_have_no_get_fallback_or_body_read(self):
        for status in (302, 404, 405, 503):
            with self.subTest(status=status):
                self.reset_receipt()
                self.head_error = px.urllib.error.HTTPError(
                    px.IPROX_PMC_RESULT_URI, status, MARKER, None, None
                )
                code, result, _, _ = self.run_case()
                self.assertEqual(code, 1)
                self.assertEqual(result["head_requests"], 1)
                self.assertEqual(result["result_head"]["head_http_status"], status)
                self.assertIsNone(result["result_head"]["provider_declared_size_bytes"])
                self.assertEqual([method for method, _, _ in self.requests], ["GET", "HEAD"])
                self.assertNotIn(MARKER, json.dumps(result))
        self.head_error = None
        for route, status in (
            ("https://foreign.invalid/response", 200),
            (px.IPROX_PMC_RESULT_URI + "?changed=1", 200),
            (px.IPROX_PMC_RESULT_URI, 206),
        ):
            with self.subTest(status=status, route_changed=route != px.IPROX_PMC_RESULT_URI):
                self.reset_receipt()
                self.head_url, self.head_status = route, status
                code, result, _, _ = self.run_case()
                self.assertEqual(code, 1)
                self.assertIsNone(result["result_head"]["provider_declared_size_bytes"])
                self.assertEqual(len(self.requests), 2)
                self.assertTrue(self.head_responses[0].closed)
                self.assertNotIn("foreign.invalid", json.dumps(result))

    def test_failed_metadata_never_reaches_the_head_or_any_original(self):
        self.metadata_error = px.urllib.error.HTTPError(
            px.IPROX_PMC_API_URL, 503, MARKER, None, None
        )
        code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["metadata_get_requests"], 1)
        self.assertEqual(result["head_requests"], 0)
        self.assertEqual(result["result_head"]["status"], "unattempted")
        self.assertEqual(result["result_head"]["failure_type"], "MetadataNotReceived")
        self.assertEqual([method for method, _, _ in self.requests], ["GET"])
        self.assertNotIn(MARKER, json.dumps(result))
        self.assertFalse(self.work.exists())

    def test_changed_project_or_result_declaration_prevents_the_head(self):
        for change in ("accession", "result"):
            with self.subTest(change=change):
                self.reset_receipt()
                value = copy.deepcopy(self.value)
                if change == "accession":
                    value["accession"] = "PXD000000"
                else:
                    selected = next(
                        row for row in value["dataFiles"] if row["accession"] == "MS:1002849"
                    )
                    selected["value"] = px.IPROX_PMC_RESULT_URI + "?unreviewed=1"
                self.metadata_raw = px.canonical(value)
                code, result, _, _ = self.run_case()
                self.assertEqual(code, 1)
                self.assertEqual(result["metadata"]["status"], "held")
                self.assertIsNone(result["metadata"]["project_metadata"])
                self.assertEqual(
                    result["metadata"]["metadata_response"]["sha256"],
                    px.acquisition.digest(self.metadata_raw),
                )
                self.assertEqual(result["head_requests"], 0)
                self.assertEqual([method for method, _, _ in self.requests], ["GET"])
                self.assertFalse(self.work.exists())

    def test_current_main_before_and_after_failures_keep_observed_outcomes_distinct(self):
        code, result, guard, _ = self.run_case(guards=ValueError(MARKER))
        self.assertEqual(code, 1)
        self.assertEqual(guard.call_count, 1)
        self.assertFalse(result["source_before_validated"])
        self.assertFalse(result["source_after_validated"])
        self.assertIsNone(result["result_head"])
        self.assertEqual(self.requests, [])
        self.assertNotIn(MARKER, json.dumps(result))
        self.reset_receipt()
        code, result, guard, _ = self.run_case(guards=[None, ValueError(MARKER)])
        self.assertEqual(code, 1)
        self.assertEqual(guard.call_count, 2)
        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["source_before_validated"])
        self.assertFalse(result["source_after_validated"])
        self.assertTrue(result["result_head_size_received"])
        self.assertEqual(result["result_head"]["provider_declared_size_bytes"], 6_790_000)
        self.assertEqual(len(self.requests), 2)
        self.assertFalse(result["result_head"]["raw_bytes_verified"])
        self.assertFalse(self.work.exists())
        self.assertNotIn(MARKER, json.dumps(result))

    @unittest.skipUnless(hasattr(signal, "setitimer"), "real alarm requires POSIX")
    def test_real_head_alarm_stops_the_request_and_restores_the_handler(self):
        previous = signal.getsignal(signal.SIGALRM)
        self.head_delay = 0.2
        self.contract["spec"]["head_real_alarm_seconds"] = 0.05
        code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["head_requests"], 1)
        self.assertEqual(result["result_head"]["failure_type"], "TimeoutError")
        self.assertIsNone(result["result_head"]["provider_declared_size_bytes"])
        self.assertFalse(result["result_head_size_received"])
        self.assertEqual([method for method, _, _ in self.requests], ["GET", "HEAD"])
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(signal.getsignal(signal.SIGALRM), previous)
        self.assertFalse(self.work.exists())

    @unittest.skipUnless(hasattr(signal, "setitimer"), "real alarm requires POSIX")
    def test_real_metadata_alarm_prevents_the_head_and_restores_the_handler(self):
        previous = signal.getsignal(signal.SIGALRM)
        self.metadata_slow = True
        with patch.dict(px.IPROX_PMC_LIMITS, {"timeout_seconds": 0.05}):
            code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["metadata"]["failure_type"], "TimeoutError")
        self.assertEqual(result["head_requests"], 0)
        self.assertEqual([method for method, _, _ in self.requests], ["GET"])
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(signal.getsignal(signal.SIGALRM), previous)
        self.assertFalse(self.work.exists())

    def test_insufficient_disk_prevents_metadata_and_head_requests(self):
        code, result, _, _ = self.run_case(free=0)
        self.assertEqual(code, 1)
        self.assertEqual(result["metadata"]["failure_type"], "ValueError")
        self.assertEqual(result["metadata_get_requests"], 0)
        self.assertEqual(result["head_requests"], 0)
        self.assertEqual(self.requests, [])
        self.assertFalse(self.work.exists())

    def test_page_cleanup_failure_prevents_head_and_outer_cleanup_removes_metadata(self):
        original_unlink = Path.unlink

        def unlink(path, *args, **kwargs):
            if path.name == "iprox-project-metadata.json" and path.exists():
                raise OSError(MARKER)
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", unlink):
            code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["metadata"]["status"], "held")
        self.assertTrue(result["metadata"]["cleanup_failed"])
        self.assertTrue(result["metadata"]["raw_metadata_retained_after_page_cleanup"])
        self.assertEqual(result["head_requests"], 0)
        self.assertEqual([method for method, _, _ in self.requests], ["GET"])
        self.assertFalse(result["raw_metadata_retained"])
        self.assertFalse(self.work.exists())
        self.assertNotIn(MARKER, json.dumps(result))

    def test_outer_cleanup_failure_and_existing_paths_preserve_the_actual_receipt(self):
        with patch.object(px.shutil, "rmtree", side_effect=OSError(MARKER)):
            code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["cleanup_failed"])
        self.assertTrue(result["raw_metadata_retained"])
        self.assertTrue(result["result_head_size_received"])
        self.assertEqual(result["result_head"]["provider_declared_size_bytes"], 6_790_000)
        self.assertFalse(result["result_head"]["raw_bytes_verified"])
        self.assertNotIn(MARKER, json.dumps(result))
        self.assertTrue(self.work.exists())
        marker = self.work / "outside-owner.txt"
        marker.write_text(MARKER)
        before = self.receipt.read_bytes()
        self.requests.clear()
        code, _, guard, _ = self.run_case()
        self.assertEqual(code, 1)
        guard.assert_not_called()
        self.assertEqual(self.requests, [])
        self.assertEqual(marker.read_text(), MARKER)
        self.assertEqual(self.receipt.read_bytes(), before)
        shutil.rmtree(self.work)
        code, _, guard, _ = self.run_case()
        self.assertEqual(code, 1)
        guard.assert_not_called()
        self.assertEqual(self.requests, [])
        self.assertEqual(self.receipt.read_bytes(), before)

    def test_large_result_header_is_received_without_acquisition_or_size_promotion(self):
        self.head_headers = [("Content-Length", "5000000000")]
        code, result, _, _ = self.run_case()
        self.assertEqual(code, 0)
        self.assertTrue(result["result_head_size_received"])
        self.assertEqual(result["result_head"]["provider_declared_size_bytes"], 5_000_000_000)
        self.assertFalse(result["result_head"]["within_release_size_limit"])
        self.assertFalse(result["result_head"]["prior_display_oversize_hold"])
        self.assertNotIn("prior_display_size_conflict", result["result_head"])
        self.assertTrue(result["raw_original_oversize_hold_preserved"])
        self.assertTrue(result["unlocated_subproject_xml_hold_preserved"])
        self.assertTrue(result["result_original_byte_qualification_pending"])
        self.assertFalse(result["provider_checksums_qualified"])
        self.assertFalse(result["publication"])
        self.assertFalse(result["complete_dataset_backup"])
        self.assertEqual(result["original_requests"], 0)

    def test_default_and_other_fixed_modes_do_not_dispatch_this_head(self):
        with (
            patch.object(px, "iprox_pmc_result_main") as head,
            patch.object(px, "require_source", side_effect=ValueError(MARKER)),
        ):
            self.assertEqual(px.main(self.args[:-1]), 1)
        head.assert_not_called()
        self.assertEqual(self.requests, [])
        with (
            patch.object(px, "iprox_pmc_result_main") as head,
            patch.object(px, "iprox_pmc_main", return_value=0) as metadata,
        ):
            self.assertEqual(px.main([*self.args[:-1], "--inspect-iprox-pmc13480627-metadata"]), 0)
        metadata.assert_called_once()
        head.assert_not_called()
        for option in (
            "--inspect-iprox-file-headers",
            "--inspect-massive-file-metadata",
            "--inspect-iprox-pmc13480627-metadata",
            "--qualify-massive-known-originals",
        ):
            with (
                self.subTest(option=option),
                patch.object(px, "iprox_pmc_result_main") as head,
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as failure,
            ):
                px.main([*self.args, option])
            self.assertEqual(failure.exception.code, 2)
            head.assert_not_called()

    def test_workflow_is_manual_default_off_current_main_and_receipt_only(self):
        workflow = (px.ROOT / ".github/workflows/reusable-discovery-intake.yml").read_text()
        workflow_call = workflow.split("  workflow_dispatch:", 1)[0]
        self.assertNotIn("inspect_iprox_pmc13480627_result_head", workflow_call)
        declaration = workflow.split("      inspect_iprox_pmc13480627_result_head:", 1)[1]
        declaration = declaration.split("      qualify_massive_known_originals:", 1)[0]
        self.assertIn("type: boolean", declaration)
        self.assertIn("default: false", declaration)
        job = workflow.split("  proteomexchange-source-metadata:", 1)[1]
        job = job.split("  public-study-check:", 1)[0]
        for marker in (
            "inputs.inspect_iprox_pmc13480627_result_head",
            "github.event_name == 'workflow_dispatch'",
            "github.ref == 'refs/heads/main'",
            "github.repository_id == '1467227964'",
            'test "$bronze_current_main_revision" = "$GITHUB_SHA"',
            "INSPECT_IPROX_PMC_RESULT_HEAD:",
            '"$QUALIFY_MASSIVE_ORIGINALS" "$INSPECT_IPROX_PMC_RESULT_HEAD"; do',
            "--inspect-iprox-pmc13480627-result-head",
            'if [[ "$source_metadata_modes" != "1" ]]',
            "timeout-minutes: 15",
            "if: always()",
            "path: ${{ runner.temp }}/proteomexchange-source-inventory-receipt.json",
        ):
            self.assertIn(marker, job)
        self.assertIn("      inspect_investigation_contacts:", workflow)
        self.assertIn("      review_mtbls9306_zip_members:", workflow)
        self.assertIn("      qualify_remaining_article_files:", workflow)
        self.assertNotIn("path: ${{ runner.temp }}/proteomexchange-source-inventory-work", job)


if __name__ == "__main__":
    unittest.main()
