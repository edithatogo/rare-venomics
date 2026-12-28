"""Synthetic controls for seven fixed MassIVE originals; no provider payload fixtures."""

from __future__ import annotations

import copy
import hashlib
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
import test_proteomexchange_source_inventory as metadata_fixture

REVISION = "a" * 40
LABEL = "SYNTHETIC-ORIGINAL"
CONTACT = "synthetic-contact@example.invalid"


def fixture():
    metadata, tables = metadata_fixture.massive_fixture()
    original = copy.deepcopy(px.load_massive_original_contract(px.ROOT))
    bodies = {}
    selected_rows = []
    for source, table in zip(metadata["spec"]["sources"], tables, strict=True):
        projected = []
        for index, row in enumerate(table["row_data"]):
            body = b""
            if row["size"] <= metadata["spec"]["provider_web_download_limit_bytes"]:
                is_xml = row["collection"] == "ccms_parameters"
                name = f"{LABEL}-{index}" + (".xml" if is_xml else ".tsv")
                row["name"] = name
                row["file_descriptor"] = f"f.{source['provider_id']}/{row['relative_path']}/{name}"
                body = (
                    b"<parameters><parameter>synthetic</parameter></parameters>\n"
                    if is_xml
                    else b"feature\tvalue\nsynthetic\t1\n"
                )
                row["size"] = len(body)
                row["size_MB"] = len(body) / (1024 * 1024)
            route = (
                "https://massive.ucsd.edu/ProteoSAFe/DownloadResultFile?file="
                + px.quote(row["file_descriptor"], safe="~()*!.'-")
                + "&forceDownload=true"
                if row["size"] <= metadata["spec"]["provider_web_download_limit_bytes"]
                else None
            )
            opaque = px.massive_opaque(
                "massive-listed-file", source["provider_id"], row["file_descriptor"]
            )
            projected_row = {
                "opaque_id": opaque,
                "collection_id": px.massive_opaque(
                    "massive-collection", source["provider_id"], row["collection"]
                ),
                "collection": row["collection"],
                "declared_bytes": row["size"],
                "filename_sha256": hashlib.sha256(row["name"].encode()).hexdigest(),
                "relative_path_sha256": hashlib.sha256(row["relative_path"].encode()).hexdigest(),
                "https_route_sha256": (
                    hashlib.sha256(route.encode()).hexdigest() if route is not None else None
                ),
            }
            projected.append(projected_row)
            if route is not None:
                bodies[route] = body
        source["files"] = sorted(projected, key=lambda row: row["opaque_id"])
        source["expected_declared_bytes"] = sum(row["declared_bytes"] for row in projected)
        for row in source["files"]:
            if row["https_route_sha256"] is not None:
                selected_rows.append(
                    {
                        "source_id": source["source_id"],
                        "provider_id": source["provider_id"],
                        "opaque_id": row["opaque_id"],
                        "collection_id": row["collection_id"],
                        "collection": row["collection"],
                        "expected_bytes": row["declared_bytes"],
                        "https_route_sha256": row["https_route_sha256"],
                        "filename_sha256": row["filename_sha256"],
                        "relative_path_sha256": row["relative_path_sha256"],
                    }
                )
    original["spec"]["selection"] = selected_rows
    original["spec"]["expected_original_bytes"] = sum(
        row["expected_bytes"] for row in selected_rows
    )
    original["spec"]["selection_sha256"] = hashlib.sha256(px.canonical(selected_rows)).hexdigest()
    return metadata, tables, original, bodies


def context():
    return {
        "GITHUB_ACTIONS": "true",
        "RUNNER_ENVIRONMENT": "github-hosted",
        "RUNNER_OS": "Linux",
        "GITHUB_REPOSITORY": px.REPOSITORY,
        "GITHUB_REPOSITORY_ID": "1467227964",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": REVISION,
        "GITHUB_WORKFLOW_REF": f"{px.REPOSITORY}/{px.WORKFLOW_PATH}@refs/heads/main",
        "GITHUB_RUN_ID": "4321",
        "GITHUB_RUN_ATTEMPT": "1",
    }


class MassiveOriginalContractTests(unittest.TestCase):
    def test_fixed_seven_rows_close_against_complete_metadata_and_keep_twenty_holds(self):
        contract = px.load_massive_original_contract(px.ROOT)
        metadata = px.load_massive_contract(px.ROOT)
        rows = contract["spec"]["selection"]
        self.assertEqual(len(rows), 7)
        self.assertEqual(sum(row["expected_bytes"] for row in rows), 20_062_108)
        self.assertEqual(
            [
                sum(row["source_id"] == source for row in rows)
                for source in ("PXD057613", "PMC9503785")
            ],
            [6, 1],
        )
        full = [row for source in metadata["spec"]["sources"] for row in source["files"]]
        self.assertEqual(len(full), 27)
        self.assertEqual(sum(row["https_route_sha256"] is None for row in full), 20)
        self.assertEqual(
            {row["opaque_id"] for row in rows},
            {row["opaque_id"] for row in full if row["https_route_sha256"] is not None},
        )
        identity = px.massive_original_source_identity(px.ROOT)
        self.assertEqual(identity["contract_sha256"], px.MASSIVE_CONTRACT_SHA256)
        self.assertEqual(identity["originals_contract_sha256"], px.MASSIVE_ORIGINAL_CONTRACT_SHA256)
        self.assertEqual(
            {row["path"] for row in identity["files"]},
            {*px.CODE, *px.MASSIVE_EXTRA_CODE, *px.MASSIVE_ORIGINAL_EXTRA_CODE},
        )
        self.assertEqual(len(identity["files"]), 18)
        self.assertIsNone(contract["spec"]["provider_native_checksums"])
        self.assertIsNone(contract["spec"]["provider_native_checksum_algorithm"])
        for field in ("publication", "scientific_admission", "disclosure_approved"):
            self.assertFalse(contract["spec"][field])

    def test_contract_edits_are_rejected_before_metadata_or_original_requests(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / px.MASSIVE_ORIGINAL_CONTRACT_PATH
            target.parent.mkdir(parents=True)
            original = (px.ROOT / px.MASSIVE_ORIGINAL_CONTRACT_PATH).read_bytes()
            target.write_bytes(original.replace(b"20062108", b"20062109", 1))
            with self.assertRaises(ValueError):
                px.load_massive_original_contract(root)

    def test_mode_specific_tracking_extends_the_existing_current_main_guard(self):
        with (
            patch.object(px, "require_massive_source") as prior,
            patch.object(px.subprocess, "run") as process,
        ):
            px.require_massive_original_source(px.ROOT, REVISION)
        prior.assert_called_once_with(px.ROOT, REVISION)
        command = process.call_args.args[0]
        self.assertEqual(command[:5], ["git", "-C", str(px.ROOT), "ls-files", "--error-unmatch"])
        self.assertEqual(command[6:], list(px.MASSIVE_ORIGINAL_EXTRA_CODE))
        self.assertTrue(process.call_args.kwargs["check"])
        self.assertEqual(process.call_args.kwargs["timeout"], 30)

    def test_routes_require_full_membership_and_never_recover_the_unlinked_twenty(self):
        metadata, tables, contract, bodies = fixture()
        routes = {}
        for source, table in zip(metadata["spec"]["sources"], tables, strict=True):
            result = px.massive_original_routes(
                metadata_fixture.massive_html(source, table), source, metadata["spec"]
            )
            routes.update(result)
        self.assertEqual(set(route for route, _ in routes.values()), set(bodies))
        self.assertEqual(set(routes), {row["opaque_id"] for row in contract["spec"]["selection"]})
        self.assertEqual({kind for _, kind in routes.values()}, {".xml", ".tsv"})
        source, table = metadata["spec"]["sources"][0], copy.deepcopy(tables[0])
        table["row_data"][-1]["size"] += 1
        with self.assertRaises(ValueError):
            px.massive_original_routes(
                metadata_fixture.massive_html(source, table), source, metadata["spec"]
            )

    def test_real_descriptor_changes_and_adjacent_provider_paths_are_rejected(self):
        metadata, tables, _, _ = fixture()
        source = metadata["spec"]["sources"][0]
        for field, value in (
            ("file_descriptor", "f.MSV000000001/ccms_parameters/params.xml"),
            ("name", "changed.xml"),
            ("relative_path", "ccms_parameters/.."),
            ("collection", "raw"),
        ):
            changed = copy.deepcopy(tables[0])
            changed["row_data"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                px.massive_original_routes(
                    metadata_fixture.massive_html(source, changed), source, metadata["spec"]
                )


class MassiveOriginalIndicatorTests(unittest.TestCase):
    def inspect(self, body, kind):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "opaque-original.bin"
            path.write_bytes(body)
            return px.inspect_massive_original(path, kind)

    def test_xml_and_text_reuse_indicators_without_emitting_values_or_clearance(self):
        xml = (
            '<parameters contact="' + CONTACT + '">'
            "<parameter>copyright; file:///home/synthetic</parameter></parameters>"
        ).encode()
        result = self.inspect(xml, ".xml")
        self.assertTrue(result["xml_structure_parsed"])
        self.assertTrue(result["xml_structure_valid"])
        self.assertEqual(result["xml_elements"], 2)
        self.assertEqual(result["xml_attributes"], 1)
        self.assertGreater(result["indicators"]["email_markers"], 0)
        self.assertGreater(result["indicators"]["notice_markers"], 0)
        self.assertGreater(result["indicators"]["local_paths"], 0)
        text = self.inspect(("contact\tvalue\n" + CONTACT + "\t1\n").encode(), ".tsv")
        self.assertGreater(text["indicators"]["email_markers"], 0)
        for record in (result, text):
            serialized = json.dumps(record)
            self.assertNotIn(CONTACT, serialized)
            self.assertNotIn("home/synthetic", serialized)
            self.assertFalse(record["contents_reviewed"])
            self.assertFalse(record["disclosure_approved"])
            self.assertFalse(record["publication"])
            self.assertFalse(record["full_scientific_format_validated"])

    def test_unparsed_xml_and_unknown_descriptor_formats_remain_explicit(self):
        cases = (
            (b"<broken>", "xml_parse_failed"),
            (b'<!DOCTYPE x [<!ENTITY e "synthetic">]><x>&e;</x>', "xml_declaration_not_supported"),
            (b"<x>" + b" " * 1_048_576 + b"</x>", "xml_byte_bound"),
        )
        for body, reason in cases:
            with self.subTest(reason=reason):
                result = self.inspect(body, ".xml")
                self.assertFalse(result["xml_structure_parsed"])
                self.assertEqual(result["unparsed_reason"], reason)
        with patch.dict(px.MASSIVE_ORIGINAL_LIMITS, {"max_xml_elements": 1}):
            bounded = self.inspect(b"<x><y/></x>", ".xml")
        self.assertEqual(bounded["unparsed_reason"], "xml_structure_bound")
        opaque = self.inspect(b"\x00\x01invented opaque bytes", ".raw")
        self.assertEqual(opaque["container"], "opaque")
        self.assertFalse(opaque["descriptor_format_supported"])
        self.assertFalse(opaque["contents_reviewed"])

    def test_existing_document_and_zip_review_functions_are_reused_by_known_kind(self):
        with (
            patch.object(px.study, "inspect_document", return_value={"members": 2}) as document,
            patch.object(px.study, "document_review", return_value={"contact_fields": 1}) as extra,
        ):
            result = self.inspect(b"invented document", ".xlsx")
            self.assertEqual(result["indicators"], {"members": 2})
            self.assertEqual(result["additional_indicators"], {"contact_fields": 1})
            self.assertEqual(document.call_args.args[1], ".xlsx")
            self.assertEqual(extra.call_args.args[1], ".xlsx")
        with patch.object(
            px.study, "document_review", return_value={"directory_supported": False}
        ) as directory:
            result = self.inspect(b"invented archive", ".zip")
        self.assertEqual(directory.call_args.args[1], ".zip")
        self.assertFalse(result["indicators"]["directory_supported"])
        self.assertFalse(result["contents_reviewed"])


class OriginalResponse:
    def __init__(self, url, body, *, effective=None, delay=0):
        self.url = url
        self.effective = url if effective is None else effective
        self.body = io.BytesIO(body)
        self.length = len(body)
        self.delay = delay

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.body.close()

    def geturl(self):
        return self.effective

    def getcode(self):
        return 200

    def getheader(self, name):
        return str(self.length) if name == "Content-Length" else None

    def read(self, amount):
        if self.delay:
            time.sleep(self.delay)
        return self.body.read(amount)


class MassiveOriginalMainTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        self.work = self.folder / "work"
        self.receipt = self.folder / "receipt.json"
        self.metadata, self.tables, self.contract, self.bodies = fixture()
        self.pages = {
            source["metadata_url"]: metadata_fixture.massive_html(source, table)
            for source, table in zip(self.metadata["spec"]["sources"], self.tables, strict=True)
        }
        self.requests = []
        self.overrides = {}
        self.original_urls = {hashlib.sha256(url.encode()).hexdigest(): url for url in self.bodies}
        self.args = [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(self.receipt),
            "--qualify-massive-known-originals",
        ]

    def open(self, request, timeout):
        url = request if isinstance(request, str) else request.full_url
        method = "GET" if isinstance(request, str) else request.get_method()
        self.requests.append((url, method, timeout))
        self.assertEqual(method, "GET")
        if not isinstance(request, str):
            self.assertFalse(request.has_header("Range"))
        if url in self.overrides:
            value = self.overrides[url]
            if isinstance(value, Exception):
                raise value
            return value(url) if callable(value) else OriginalResponse(url, value)
        body = self.pages.get(url, self.bodies.get(url))
        self.assertIsNotNone(
            body, "only reviewed metadata and validated original routes are allowed"
        )
        return OriginalResponse(url, body)

    def run_case(self, *, guards=None, disk=None):
        identity = {
            "files": [],
            "contract_sha256": px.MASSIVE_CONTRACT_SHA256,
            "originals_contract_sha256": px.MASSIVE_ORIGINAL_CONTRACT_SHA256,
        }
        opener = Mock(open=self.open)
        with (
            patch.object(px, "load_massive_contract", return_value=self.metadata),
            patch.object(px, "load_massive_original_contract", return_value=self.contract),
            patch.object(px, "massive_original_source_identity", return_value=identity),
            patch.object(px, "require_massive_original_source", side_effect=guards) as guard,
            patch.object(
                px.acquisition.urllib.request, "build_opener", return_value=opener
            ) as build,
            patch.object(
                px.shutil,
                "disk_usage",
                side_effect=disk,
                return_value=SimpleNamespace(free=10_000_000_000),
            ),
            patch.dict(os.environ, context(), clear=False),
        ):
            code = px.main(self.args)
        result = json.loads(self.receipt.read_bytes()) if self.receipt.exists() else None
        return code, result, guard, build

    def first_original(self):
        return self.original_urls[self.contract["spec"]["selection"][0]["https_route_sha256"]]

    def test_real_helper_makes_two_metadata_then_seven_exact_original_gets_and_cleans(self):
        code, result, guard, build = self.run_case()
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "known_original_bytes_received")
        self.assertEqual(guard.call_count, 2)
        self.assertTrue(result["source_before_validated"])
        self.assertTrue(result["source_after_validated"])
        self.assertEqual([url for url, _, _ in self.requests[:2]], list(self.pages))
        self.assertEqual({url for url, _, _ in self.requests[2:]}, set(self.bodies))
        self.assertEqual(len(self.requests), 9)
        self.assertEqual(result["metadata_get_requests"], 2)
        self.assertEqual(result["original_requests"], 7)
        self.assertEqual(result["head_requests"], 0)
        self.assertEqual(result["byte_qualified_count"], 7)
        self.assertEqual(result["unattempted_originals"], 0)
        self.assertEqual(
            result["byte_qualified_bytes"], sum(len(body) for body in self.bodies.values())
        )
        self.assertEqual(result["original_payload_bytes_read"], result["byte_qualified_bytes"])
        for row in result["files"]:
            url = self.original_urls[row["https_route_sha256"]]
            self.assertEqual(row["observed_sha256"], hashlib.sha256(self.bodies[url]).hexdigest())
            self.assertEqual(row["observed_bytes"], len(self.bodies[url]))
            self.assertTrue(row["exact_declared_size_matched"])
            self.assertEqual(row["status"], "byte_qualified")
            self.assertEqual(len(row["transport"]), 1)
            self.assertIsNone(row["provider_checksum"])
            self.assertIsNone(row["provider_checksum_algorithm"])
            self.assertFalse(row["provider_integrity_verified"])
            self.assertFalse(row["disclosure_approved"])
            self.assertFalse(row["original_retained_after_object_cleanup"])
        self.assertTrue(
            all(
                isinstance(call.args[0], px.acquisition.NoRedirect) for call in build.call_args_list
            )
        )
        self.assertFalse(self.work.exists())
        serialized = json.dumps(result)
        for marker in (LABEL, metadata_fixture.SYNTHETIC_CONTACT, "DownloadResultFile"):
            self.assertNotIn(marker, serialized)
        for field in (
            "raw_metadata_retained",
            "raw_originals_retained",
            "contents_reviewed",
            "publication",
            "disclosure_approved",
            "scientific_admission",
            "complete_dataset_backup",
            "provider_checksums_qualified",
        ):
            self.assertFalse(result[field])

    def test_short_original_keeps_its_actual_measurement_and_the_other_six(self):
        url = self.first_original()
        self.overrides[url] = self.bodies[url][:-1]
        code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["byte_qualified_count"], 6)
        self.assertEqual(result["original_requests"], 7)
        failed = result["files"][0]
        self.assertEqual(failed["status"], "held")
        self.assertEqual(failed["observed_bytes"], len(self.bodies[url]) - 1)
        self.assertEqual(
            failed["observed_sha256"], hashlib.sha256(self.bodies[url][:-1]).hexdigest()
        )
        self.assertFalse(failed["exact_declared_size_matched"])
        self.assertFalse(self.work.exists())

    def test_http_and_redirect_failures_have_one_attempt_and_no_fallback(self):
        for failure in ("http", "redirect"):
            with self.subTest(failure=failure):
                if self.receipt.exists():
                    self.receipt.unlink()
                self.requests.clear()
                url = self.first_original()
                self.overrides[url] = (
                    px.urllib.error.HTTPError(url, 503, LABEL, None, None)
                    if failure == "http"
                    else lambda value: OriginalResponse(
                        value, self.bodies[value], effective="https://foreign.invalid/original"
                    )
                )
                code, result, _, _ = self.run_case()
                self.assertEqual(code, 1)
                self.assertEqual(result["byte_qualified_count"], 6)
                self.assertEqual(result["original_requests"], 7)
                self.assertEqual(sum(request[0] == url for request in self.requests), 1)
                self.assertEqual(len(result["files"][0]["transport"]), 1)
                self.assertNotIn(LABEL, json.dumps(result))
                self.assertNotIn("foreign.invalid", json.dumps(result))

    def test_one_metadata_failure_blocks_all_originals_and_keeps_the_other_page(self):
        url = next(iter(self.pages))
        self.overrides[url] = px.urllib.error.HTTPError(url, 503, LABEL, None, None)
        code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["metadata_pages_received"], 1)
        self.assertEqual(result["metadata_get_requests"], 2)
        self.assertEqual(result["original_requests"], 0)
        self.assertEqual(result["unattempted_originals"], 7)
        self.assertEqual(result["byte_qualified_count"], 0)
        self.assertEqual([url for url, _, _ in self.requests], list(self.pages))
        self.assertEqual(
            [row["opaque_id"] for row in result["files"]],
            [row["opaque_id"] for row in self.contract["spec"]["selection"]],
        )
        self.assertTrue(all(row["transport"] == [] for row in result["files"]))
        self.assertTrue(
            all(row["failure_type"] == "MetadataNotReceived" for row in result["files"])
        )
        self.assertFalse(self.work.exists())

    def test_changed_complete_metadata_is_held_before_any_original_request(self):
        url = next(iter(self.pages))
        self.overrides[url] = self.pages[url].replace(b'"type":"File"', b'"type":"Changed"', 1)
        code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["original_requests"], 0)
        self.assertEqual(result["unattempted_originals"], 7)
        self.assertIsNotNone(result["records"][0]["metadata_response"])
        self.assertIsNone(result["records"][0]["inventory"])
        self.assertFalse(self.work.exists())

    def test_before_and_after_main_failures_never_become_source_acceptance(self):
        code, result, guard, _ = self.run_case(guards=ValueError("synthetic source changed"))
        self.assertEqual(code, 1)
        self.assertEqual(guard.call_count, 1)
        self.assertEqual(self.requests, [])
        self.assertFalse(result["source_before_validated"])
        self.assertEqual(result["original_requests"], 0)
        self.receipt.unlink()
        code, result, guard, _ = self.run_case(guards=[None, ValueError("synthetic final change")])
        self.assertEqual(code, 1)
        self.assertEqual(guard.call_count, 2)
        self.assertEqual(result["byte_qualified_count"], 7)
        self.assertFalse(result["source_after_validated"])
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("synthetic final change", json.dumps(result))
        self.assertFalse(self.work.exists())

    def test_original_disk_and_expired_budget_preserve_zero_request_observations(self):
        calls = 0

        def disk(_work):
            nonlocal calls
            calls += 1
            return SimpleNamespace(free=0 if calls == 3 else 10_000_000_000)

        code, result, _, _ = self.run_case(disk=disk)
        self.assertEqual(code, 1)
        self.assertEqual(result["byte_qualified_count"], 6)
        self.assertEqual(result["original_requests"], 6)
        self.assertEqual(result["unattempted_originals"], 1)
        self.assertEqual(result["files"][0]["transport"], [])
        self.receipt.unlink()
        self.requests.clear()
        with patch.dict(px.MASSIVE_ORIGINAL_LIMITS, {"total_timeout_seconds": -1}):
            code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["metadata_pages_received"], 2)
        self.assertEqual(result["original_requests"], 0)
        self.assertTrue(all(row["failure_type"] == "TotalTimeBudget" for row in result["files"]))
        self.assertEqual(len(self.requests), 2)
        self.assertFalse(self.work.exists())

    @unittest.skipUnless(hasattr(signal, "setitimer"), "requires the Linux alarm")
    def test_real_original_alarm_keeps_other_files_and_restores_signal_state(self):
        previous = signal.getsignal(signal.SIGALRM)
        url = self.first_original()
        self.overrides[url] = lambda value: OriginalResponse(value, self.bodies[value], delay=0.2)
        with patch.dict(px.MASSIVE_ORIGINAL_LIMITS, {"timeout_seconds": 0.05}):
            code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["byte_qualified_count"], 6)
        self.assertEqual(result["original_requests"], 7)
        self.assertEqual(result["files"][0]["status"], "held")
        self.assertEqual(signal.getsignal(signal.SIGALRM), previous)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertFalse(self.work.exists())

    def test_per_object_cleanup_failure_cannot_keep_qualification_credit(self):
        unlink = Path.unlink

        def fail_owned(path, *args, **kwargs):
            if path.name == "massive-original-0.bin" and path.exists():
                raise OSError("synthetic cleanup failure")
            return unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_owned):
            code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["byte_qualified_count"], 6)
        self.assertEqual(result["files"][0]["status"], "held")
        self.assertTrue(result["files"][0]["original_retained_after_object_cleanup"])
        self.assertTrue(result["files"][0]["exact_declared_size_matched"])
        self.assertFalse(result["raw_originals_retained"])
        self.assertFalse(self.work.exists())

    def test_outer_cleanup_failure_and_preexisting_paths_never_report_success(self):
        with patch.object(px.shutil, "rmtree", side_effect=OSError("synthetic cleanup")):
            code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertEqual(result["byte_qualified_count"], 7)
        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["raw_originals_retained"])
        shutil.rmtree(self.work)
        self.receipt.unlink()
        self.work.mkdir()
        sentinel = self.work / "sentinel"
        sentinel.write_text("owned by another caller")
        self.requests.clear()
        code, result, _, _ = self.run_case()
        self.assertEqual(code, 1)
        self.assertIsNone(result)
        self.assertEqual(self.requests, [])
        self.assertEqual(sentinel.read_text(), "owned by another caller")
        shutil.rmtree(self.work)
        self.receipt.write_text("existing receipt")
        with patch.object(px, "require_massive_original_source") as guard:
            code = px.main(self.args)
        self.assertEqual(code, 1)
        guard.assert_not_called()
        self.assertEqual(self.receipt.read_text(), "existing receipt")

    def test_xml_unparsed_status_never_implies_disclosure_or_provider_integrity(self):
        row = next(
            row
            for row in self.contract["spec"]["selection"]
            if row["collection"] == "ccms_parameters"
        )
        url = self.original_urls[row["https_route_sha256"]]
        self.overrides[url] = b"<broken>" + b" " * (len(self.bodies[url]) - len(b"<broken>"))
        code, result, _, _ = self.run_case()
        self.assertEqual(code, 0)
        measured = next(item for item in result["files"] if item["opaque_id"] == row["opaque_id"])
        self.assertEqual(measured["status"], "byte_qualified")
        self.assertFalse(measured["document_indicators"]["xml_structure_valid"])
        self.assertEqual(measured["document_indicators"]["unparsed_reason"], "xml_parse_failed")
        self.assertFalse(measured["provider_integrity_verified"])
        self.assertFalse(measured["contents_reviewed"])
        self.assertFalse(measured["disclosure_approved"])
        self.assertTrue(result["file_specific_disclosure_review_required"])

    def test_the_original_mode_is_default_off_and_exclusive_with_each_prior_mode(self):
        with patch.object(px, "massive_original_main") as original:
            with (
                patch.object(px, "require_source", side_effect=ValueError("stopped")),
                patch.object(px, "write_receipt"),
            ):
                self.assertEqual(px.main(self.args[:-1]), 1)
            original.assert_not_called()
        for flag in (
            "--inspect-iprox-file-headers",
            "--inspect-massive-file-metadata",
            "--inspect-iprox-pmc13480627-metadata",
        ):
            with (
                self.subTest(flag=flag),
                patch.object(px, "massive_original_main") as original,
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                px.main(self.args + [flag])
            original.assert_not_called()

    def test_one_finite_workflow_input_preserves_manual_context_and_receipt_only_upload(self):
        workflow = (px.ROOT / px.WORKFLOW_PATH).read_text()
        call = workflow.split("  workflow_call:\n", 1)[1].split("  workflow_dispatch:\n", 1)[0]
        dispatch = workflow.split("  workflow_dispatch:\n", 1)[1].split("\npermissions:", 1)[0]
        block = px.re.split(
            r"\n      [a-z0-9_]+:\n",
            dispatch.split("      qualify_massive_known_originals:\n", 1)[1],
            maxsplit=1,
        )[0]
        self.assertIn("type: boolean", block)
        self.assertIn("default: false", block)
        self.assertNotIn("qualify_massive_known_originals", call)
        self.assertLessEqual(len(px.re.findall(r"(?m)^      [a-z0-9_]+:$", dispatch)), 25)
        job = workflow.split("  proteomexchange-source-metadata:\n", 1)[1].split(
            "\n  public-study-check:\n", 1
        )[0]
        for required in (
            "inputs.qualify_massive_known_originals",
            "github.repository_id == '1467227964'",
            "github.ref == 'refs/heads/main'",
            "github.event_name == 'workflow_dispatch'",
            "timeout-minutes: 15",
            "contents: read",
            "persist-credentials: false",
            "submodules: false",
            '"$QUALIFY_MASSIVE_ORIGINALS"',
            'if [[ "$source_metadata_modes" != "1" ]]',
            "source_metadata_args+=(--qualify-massive-known-originals)",
            "if: always()",
            "retention-days: 14",
        ):
            self.assertIn(required, job)
        for forbidden in ("contents: write", "HF_TOKEN", "--url", "--upload", "curl ", "wget "):
            self.assertNotIn(forbidden, job)
        for retained in ("review_mtbls9306_zip_members", "qualify_remaining_article_files"):
            self.assertIn(retained, workflow)


if __name__ == "__main__":
    unittest.main()
