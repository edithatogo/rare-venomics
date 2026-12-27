"""Offline controls for fixed announcement and HEAD metadata; no original payload fixtures."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from email.message import Message
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import proteomexchange_source_inventory as px

REVISION = "a" * 40
# Public, invented strings detect accidental disclosure; these are not credentials or source files.
SYNTHETIC_OPAQUE_MARKER = "SYNTHETIC-NONCREDENTIAL-FILE"
SYNTHETIC_CONTACT = "synthetic-person@example.invalid"


def fixture_rows():
    rows = []
    for index in range(1, 34):
        is_raw = index <= 32
        filename = f"{SYNTHETIC_OPAQUE_MARKER}-{index}." + ("raw" if is_raw else "msf")
        rows.append(
            {
                "id": f"FILE_{index}",
                "name": filename,
                "cv_accession": "MS:1002846" if is_raw else "MS:1002849",
                "cv_name": "Associated raw file URI" if is_raw else "Search engine output file URI",
                "uri": px.LOCATOR_PREFIX + filename,
            }
        )
    return rows


def declaration_digest(rows):
    ordered = sorted(rows, key=lambda item: item["id"])
    raw = json.dumps(
        ordered, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def fixture_xml(rows=None, *, supplied=True):
    if rows is None:
        rows = fixture_rows()
    root = ET.Element(
        "ProteomeXchangeDataset",
        {
            "id": px.PROJECT,
            "formatVersion": "1.4.0",
            px.XML_SCHEMA_ATTRIBUTE: "proteomeXchange-1.4.0.xsd",
        },
    )
    summary = ET.SubElement(
        root,
        "DatasetSummary",
        {"hostingRepository": "iProX", "announceDate": "2023-02-21", "title": "Invented fixture"},
    )
    ET.SubElement(summary, "Description").text = SYNTHETIC_OPAQUE_MARKER
    identifiers = ET.SubElement(root, "DatasetIdentifierList")
    for accession, name, value in (
        ("MS:1001919", "ProteomeXchange accession number", px.PROJECT),
        ("MS:1002836", "iProX dataset identifier", px.PROVIDER_PROJECT),
    ):
        item = ET.SubElement(identifiers, "DatasetIdentifier")
        ET.SubElement(
            item, "cvParam", {"cvRef": "MS", "accession": accession, "name": name, "value": value}
        )
    contacts = ET.SubElement(root, "ContactList")
    ET.SubElement(contacts, "Contact", {"id": "invented-contact"}).text = SYNTHETIC_CONTACT
    if supplied:
        listing = ET.SubElement(root, "DatasetFileList")
        for row in rows:
            entry = ET.SubElement(listing, "DatasetFile", {"id": row["id"], "name": row["name"]})
            ET.SubElement(
                entry,
                "cvParam",
                {
                    "cvRef": "MS",
                    "accession": row["cv_accession"],
                    "name": row["cv_name"],
                    "value": row["uri"],
                },
            )
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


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
        "GITHUB_RUN_ID": "1234",
        "GITHUB_RUN_ATTEMPT": "2",
    }


class AnnouncementParserTests(unittest.TestCase):
    def setUp(self):
        self.expected = declaration_digest(fixture_rows())
        self.pin = patch.object(px, "OBSERVED_DECLARATIONS_SHA256", self.expected)
        self.pin.start()
        self.addCleanup(self.pin.stop)

    def test_exact_announcement_projection_keeps_only_opaque_file_metadata(self):
        value = px.parse_report(fixture_xml())
        self.assertEqual(value["announcement_file_list_status"], "present")
        self.assertEqual(value["declared_file_count"], 33)
        self.assertEqual(value["declared_category_counts"], {"RAW": 32, "SEARCH": 1})
        self.assertEqual(value["declaration_projection_sha256"], self.expected)
        self.assertTrue(value["matches_observed_declarations"])
        self.assertEqual(len({row["file_id"] for row in value["files"]}), 33)
        by_id = {row["file_id"]: row for row in value["files"]}
        for row in fixture_rows():
            opaque = hashlib.sha256(
                ("proteomexchange-provider-locator\0" + row["uri"]).encode()
            ).hexdigest()
            item = by_id[opaque]
            self.assertIsNone(item["provider_declared_size_bytes"])
            self.assertIsNone(item["provider_declared_checksum"])
            self.assertIsNone(item["provider_declared_checksum_algorithm"])
            self.assertIsNone(item["provider_file_version"])
            self.assertFalse(item["raw_bytes_verified"])
        serialized = json.dumps(value)
        for marker in (SYNTHETIC_OPAQUE_MARKER, SYNTHETIC_CONTACT, "download.iprox.org", "FILE_1"):
            self.assertNotIn(marker, serialized)

    def test_declaration_order_is_canonical_without_rewriting_uri_values(self):
        reversed_rows = list(reversed(fixture_rows()))
        self.assertEqual(
            px.parse_report(fixture_xml(reversed_rows)), px.parse_report(fixture_xml())
        )
        changed = fixture_rows()
        changed[0]["uri"] = changed[0]["uri"].replace("http://", "https://")
        with self.assertRaisesRegex(ValueError, "namespace"):
            px.parse_report(fixture_xml(changed))

    def test_missing_file_list_is_unknown_and_present_empty_is_malformed(self):
        value = px.parse_report(fixture_xml(supplied=False))
        self.assertEqual(value["announcement_file_list_status"], "undeclared")
        for key in ("declared_file_count", "declared_category_counts", "files"):
            self.assertIsNone(value[key])
        self.assertIsNone(value["declaration_projection_sha256"])
        self.assertFalse(value["matches_observed_declarations"])
        with self.assertRaisesRegex(ValueError, "present announcement file list is empty"):
            px.parse_report(fixture_xml([]))

    def test_fixed_project_repository_date_format_and_schema_are_required(self):
        changes = (
            ("root", "id", "PXD000001"),
            ("root", "id", px.ANNOUNCEMENT),
            ("root", "formatVersion", "1.5.0"),
            ("root", px.XML_SCHEMA_ATTRIBUTE, "https://foreign.invalid/schema"),
            ("summary", "hostingRepository", "PRIDE"),
            ("summary", "announceDate", "2023-02-20"),
        )
        for target, key, value in changes:
            root = ET.fromstring(fixture_xml())
            element = root if target == "root" else root.find("./DatasetSummary")
            element.set(key, value)
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                px.parse_report(ET.tostring(root))

    def test_identifiers_are_exact_unique_and_complete(self):
        for change in ("missing", "duplicate", "wrong-ipx", "wrong-pxd", "term", "name"):
            root = ET.fromstring(fixture_xml())
            identifiers = root.find("./DatasetIdentifierList")
            if change == "missing":
                identifiers.remove(identifiers[1])
            elif change == "duplicate":
                identifiers.append(copy.deepcopy(identifiers[1]))
            else:
                cv = identifiers[1 if change == "wrong-ipx" else 0][0]
                key = "accession" if change == "term" else "name" if change == "name" else "value"
                cv.set(key, "different")
            with self.subTest(change=change), self.assertRaises(ValueError):
                px.parse_report(ET.tostring(root))

    def test_selected_containers_cannot_be_duplicated(self):
        for name in ("DatasetSummary", "DatasetIdentifierList", "DatasetFileList"):
            root = ET.fromstring(fixture_xml())
            root.append(copy.deepcopy(root.find("./" + name)))
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "ambiguous"):
                px.parse_report(ET.tostring(root))

    def test_complete_expected_entry_and_category_denominators_are_required(self):
        for change in ("missing", "extra", "wrong-id", "wrong-category"):
            rows = fixture_rows()
            if change == "missing":
                rows.pop()
            elif change == "extra":
                rows.append(copy.deepcopy(rows[0]))
            elif change == "wrong-id":
                rows[0]["id"] = "FILE_34"
            else:
                rows[-1]["cv_accession"] = rows[0]["cv_accession"]
                rows[-1]["cv_name"] = rows[0]["cv_name"]
            with self.subTest(change=change), self.assertRaises(ValueError):
                px.parse_report(fixture_xml(rows))

    def test_unique_ids_names_and_locator_identities_are_required(self):
        for change in ("id", "name", "uri", "name-and-uri"):
            rows = fixture_rows()
            keys = ("name", "uri") if change == "name-and-uri" else (change,)
            for key in keys:
                rows[1][key] = rows[0][key]
            with self.subTest(change=change), self.assertRaises(ValueError):
                px.parse_report(fixture_xml(rows))

    def test_file_cv_structure_and_exact_terms_are_required(self):
        for change in ("child", "duplicate-cv", "cvref", "name", "term", "attribute"):
            root = ET.fromstring(fixture_xml())
            entry = root.find("./DatasetFileList/DatasetFile")
            cv = entry[0]
            if change == "child":
                ET.SubElement(cv, "cvParam")
            elif change == "duplicate-cv":
                entry.append(copy.deepcopy(cv))
            else:
                key = {
                    "cvref": "cvRef",
                    "name": "name",
                    "term": "accession",
                    "attribute": "extra",
                }[change]
                cv.set(key, "different")
            with self.subTest(change=change), self.assertRaises(ValueError):
                px.parse_report(ET.tostring(root))

    def test_host_project_path_and_unambiguous_literal_locator_are_required(self):
        original = fixture_rows()[0]["uri"]
        locators = (
            original.replace("download.iprox.org", "foreign.invalid"),
            original.replace("download.iprox.org", "download.iprox.org:80"),
            original.replace("download.iprox.org", "user@download.iprox.org"),
            original.replace("IPX0005955001", "IPX0005955002"),
            original.replace("IPX0005955000", "IPX0018067000"),
            original + "?value=1",
            original + "#fragment",
            original.replace("/SYNTHETIC", "/../SYNTHETIC"),
            original.replace("FILE", "%46ILE"),
            original.replace("http://", "file://"),
            original.replace("http://", "//"),
            original.replace("download.iprox.org/", "download.iprox.org\\"),
        )
        for locator in locators:
            rows = fixture_rows()
            rows[0]["uri"] = locator
            with self.subTest(locator=locator), self.assertRaises(ValueError):
                px.parse_report(fixture_xml(rows))
        for filename in ("", ".", "..", "../a", "a/b", "a\\b", "a%20b", "a b"):
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                px.file_identity(px.LOCATOR_PREFIX + filename, filename)

    def test_changed_valid_membership_fails_the_rendered_projection_pin(self):
        rows = fixture_rows()
        rows[0]["name"] = "different-valid-name.raw"
        rows[0]["uri"] = px.LOCATOR_PREFIX + rows[0]["name"]
        with self.assertRaisesRegex(ValueError, "membership differs"):
            px.parse_report(fixture_xml(rows))
        with patch.object(px, "OBSERVED_DECLARATIONS_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "membership differs"):
                px.parse_report(fixture_xml())

    def test_invented_fixture_is_not_the_original_observed_provider_response(self):
        self.pin.stop()
        self.assertEqual(
            px.OBSERVED_DECLARATIONS_SHA256,
            "790b23bb4092a01b540f435a373026d68f29444358714afa9277f80e5bec7093",
        )
        self.assertNotEqual(self.expected, px.OBSERVED_DECLARATIONS_SHA256)
        with self.assertRaisesRegex(ValueError, "membership differs"):
            px.parse_report(fixture_xml())

    def test_malformed_truncated_and_entity_xml_are_rejected_before_projection(self):
        original = fixture_xml()
        cases = (
            b"",
            b"<html>not metadata</html>",
            original[:-20],
            original + b"\x00",
            original + b"\xff",
            b'<!DOCTYPE data SYSTEM "https://foreign.invalid/never-fetch">' + original,
            b'<!ENTITY fixture "invented">' + original,
            b"<!doctype data>" + original,
        )
        for raw in cases:
            with self.subTest(prefix=raw[:20]), self.assertRaises((ValueError, UnicodeError)):
                px.parse_report(raw)

    def test_fixed_byte_element_depth_and_field_limits_are_enforced(self):
        for key, value in (
            ("max_object_bytes", 1),
            ("max_xml_elements", 2),
            ("max_xml_depth", 2),
            ("max_locator_chars", 5),
            ("max_filename_chars", 5),
        ):
            with (
                self.subTest(key=key),
                patch.dict(px.LIMITS, {key: value}),
                self.assertRaises(ValueError),
            ):
                px.parse_report(fixture_xml())


class AnnouncementSourceTests(unittest.TestCase):
    def test_real_locked_contract_has_no_original_byte_or_rights_claim(self):
        value = px.source_identity(px.ROOT)
        self.assertEqual({row["path"] for row in value["files"]}, set(px.CODE))
        contract = json.loads((px.ROOT / px.CONTRACT_PATH).read_text())
        self.assertIsNone(contract["spec"]["original_response_sha256"])
        self.assertIsNone(contract["spec"]["original_response_size_bytes"])
        self.assertEqual(contract["spec"]["announcement_request_identity"], "PXD040300.0-1")
        self.assertEqual(contract["spec"]["xml_format_version"], "1.4.0")
        self.assertFalse(contract["receiving"]["hosted_original_response_observed"])
        self.assertFalse(contract["receiving"]["current_repository_inventory_complete"])
        self.assertFalse(contract["receiving"]["publication_authorized"])

    def test_contract_rejects_bool_float_scope_and_projection_pin_changes(self):
        original = json.loads((px.ROOT / px.CONTRACT_PATH).read_text())
        for change in ("schema-bool", "schema-float", "count", "url", "digest", "raw-hash"):
            changed = copy.deepcopy(original)
            if change.startswith("schema"):
                changed["schema_version"] = True if change.endswith("bool") else 1.0
            else:
                key, value = {
                    "count": ("observed_declared_file_count", 33.0),
                    "url": ("request_url", px.REQUEST_URL + "&arbitrary=1"),
                    "digest": ("rendered_declaration_projection_sha256", "0" * 64),
                    "raw-hash": ("original_response_sha256", "0" * 64),
                }[change]
                changed["spec"][key] = value
            with (
                self.subTest(change=change),
                patch.object(px.acquisition, "record", return_value=changed),
                self.assertRaisesRegex(ValueError, "fixed announcement contract differs"),
            ):
                px.source_identity(px.ROOT)

    def test_current_manual_main_and_complete_tracked_source_closure_are_required(self):
        with (
            patch.dict(os.environ, context(), clear=True),
            patch.object(px.platform, "python_version", return_value="3.15.2"),
            patch.object(
                px.subprocess,
                "check_output",
                side_effect=[REVISION + "\n", REVISION + "\trefs/heads/main\n"],
            ) as read,
            patch.object(px.subprocess, "run") as run,
        ):
            px.require_source(px.ROOT, REVISION)
        self.assertEqual(read.call_count, 2)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args_list[0].args[0][-len(px.CODE) :], list(px.CODE))
        for call in run.call_args_list:
            self.assertTrue(call.kwargs["check"])
            self.assertTrue(call.kwargs["capture_output"])

    def test_foreign_events_repositories_runtime_and_run_identity_are_rejected(self):
        changes = (
            ("GITHUB_EVENT_NAME", "pull_request"),
            ("GITHUB_REF", "refs/heads/other"),
            ("GITHUB_REPOSITORY", "other/project"),
            ("GITHUB_REPOSITORY_ID", "1"),
            ("GITHUB_WORKFLOW_REF", px.REPOSITORY + "/other@refs/heads/main"),
            ("RUNNER_ENVIRONMENT", "self-hosted"),
            ("GITHUB_RUN_ID", "0"),
            ("GITHUB_RUN_ATTEMPT", "1.0"),
        )
        for key, value in changes:
            environment = context()
            environment[key] = value
            with (
                self.subTest(key=key),
                patch.dict(os.environ, environment, clear=True),
                patch.object(px.platform, "python_version", return_value="3.15.2"),
                patch.object(px.subprocess, "check_output") as read,
                self.assertRaises(ValueError),
            ):
                px.require_source(px.ROOT, REVISION)
            read.assert_not_called()
        with (
            patch.dict(os.environ, context(), clear=True),
            patch.object(px.platform, "python_version", return_value="3.12.16"),
            self.assertRaises(ValueError),
        ):
            px.require_source(px.ROOT, REVISION)

    def test_stale_main_failed_git_and_untracked_or_dirty_code_are_rejected(self):
        for changed in (
            ["b" * 40, REVISION + "\trefs/heads/main"],
            [REVISION, "b" * 40 + "\trefs/heads/main"],
            subprocess.CalledProcessError(1, ["git"]),
        ):
            with (
                self.subTest(changed=changed),
                patch.dict(os.environ, context(), clear=True),
                patch.object(px.platform, "python_version", return_value="3.15.2"),
                patch.object(px.subprocess, "check_output", side_effect=changed),
                self.assertRaises((ValueError, subprocess.CalledProcessError)),
            ):
                px.require_source(px.ROOT, REVISION)
        for failures in (
            [subprocess.CalledProcessError(1, ["git"])],
            [None, subprocess.CalledProcessError(1, ["git"])],
        ):
            with (
                self.subTest(failures=len(failures)),
                patch.dict(os.environ, context(), clear=True),
                patch.object(px.platform, "python_version", return_value="3.15.2"),
                patch.object(
                    px.subprocess,
                    "check_output",
                    side_effect=[REVISION, REVISION + "\trefs/heads/main"],
                ),
                patch.object(px.subprocess, "run", side_effect=failures),
                self.assertRaises(subprocess.CalledProcessError),
            ):
                px.require_source(px.ROOT, REVISION)

    def test_foreign_loaded_code_and_wrong_root_fail_before_git(self):
        with patch.object(px.subprocess, "check_output") as read:
            with self.assertRaises(ValueError):
                px.require_source(px.ROOT.parent, REVISION)
            with patch.object(px.acquisition, "__file__", "/outside/acquisition_batch.py"):
                with self.assertRaises(ValueError):
                    px.require_source(px.ROOT, REVISION)
            with self.assertRaises(ValueError):
                px.require_source(px.ROOT, "not-a-revision")
        read.assert_not_called()


class AnnouncementReceivingTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="announcement fixture ")
        self.addCleanup(self.directory.cleanup)
        self.base = Path(self.directory.name).resolve()
        self.work = self.base / "private work"
        self.destination = self.base / "receipt.json"
        self.args = [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(self.destination),
        ]
        self.raw = fixture_xml()
        self.pin = patch.object(
            px, "OBSERVED_DECLARATIONS_SHA256", declaration_digest(fixture_rows())
        )
        self.pin.start()
        self.addCleanup(self.pin.stop)
        self.environment = patch.dict(os.environ, context(), clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def run_main(self, *, download=None, source_checks=None):
        def write_fixture(source, target, batch):
            self.assertEqual(source.url, px.REQUEST_URL)
            self.assertEqual(source.accession, px.PROJECT)
            self.assertEqual(batch.adapter, "proteomexchange-announcement")
            self.assertIsNone(source.expected_bytes)
            self.assertIsNone(source.expected_sha256)
            self.assertEqual(batch.limits, px.LIMITS)
            self.assertNotEqual(source.url, fixture_rows()[0]["uri"])
            target.write_bytes(self.raw)

        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(px, "require_source", side_effect=source_checks) as source_guard,
            patch.object(px, "source_identity", return_value={"contract_sha256": "a" * 64}),
            patch.object(
                px.acquisition, "download", side_effect=download or write_fixture
            ) as downloader,
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            status = px.main(self.args)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")
        return status, source_guard, downloader

    def test_one_metadata_request_actual_byte_hash_and_ephemeral_opaque_receipt(self):
        status, source_guard, downloader = self.run_main()
        self.assertEqual(status, 0)
        self.assertEqual(source_guard.call_count, 2)
        downloader.assert_called_once()
        self.assertFalse(self.work.exists())
        receipt = json.loads(self.destination.read_text())
        self.assertEqual(receipt["status"], "announcement_metadata_received")
        self.assertEqual(
            receipt["metadata_response"]["sha256"], hashlib.sha256(self.raw).hexdigest()
        )
        self.assertEqual(receipt["metadata_response"]["size_bytes"], len(self.raw))
        self.assertNotEqual(
            receipt["metadata_response"]["sha256"],
            receipt["announcement_declarations"]["declaration_projection_sha256"],
        )
        self.assertIsNone(receipt["current_source_file_denominator"])
        self.assertIsNone(receipt["licence"])
        for key in (
            "publication",
            "scientific_admission",
            "production_accepted",
            "raw_metadata_retained",
            "current_repository_inventory_complete",
            "provider_file_paths_retained",
            "provider_names_contacts_and_descriptions_retained",
        ):
            self.assertFalse(receipt[key])
        self.assertEqual(receipt["raw_files_downloaded"], 0)
        serialized = self.destination.read_text()
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, serialized)
        self.assertNotIn(SYNTHETIC_CONTACT, serialized)
        self.assertNotIn("download.iprox.org", serialized)
        payload_hash = receipt.pop("payload_sha256")
        self.assertEqual(payload_hash, hashlib.sha256(px.canonical(receipt)).hexdigest())

    def test_absent_declarations_fail_with_unknown_denominator_and_no_zero_inventory(self):
        self.raw = fixture_xml(supplied=False)
        status, _, downloader = self.run_main()
        self.assertEqual(status, 1)
        downloader.assert_called_once()
        receipt = json.loads(self.destination.read_text())
        self.assertEqual(receipt["status"], "failed")
        self.assertIsNone(receipt["announcement_declarations"]["declared_file_count"])
        self.assertIsNone(receipt["announcement_declarations"]["files"])
        self.assertFalse(self.work.exists())

    def test_download_and_parse_failures_never_disclose_provider_values(self):
        for failure in ("download", "parse"):
            with self.subTest(failure=failure):
                self.destination.unlink(missing_ok=True)

                def bad_download(_source, target, _batch, selected=failure):
                    target.write_bytes(self.raw)
                    if selected == "download":
                        raise OSError(SYNTHETIC_OPAQUE_MARKER + SYNTHETIC_CONTACT)
                    target.write_bytes(b"<invalid>" + SYNTHETIC_OPAQUE_MARKER.encode())

                status, _, _ = self.run_main(download=bad_download)
                self.assertEqual(status, 1)
                receipt_text = self.destination.read_text()
                self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, receipt_text)
                self.assertNotIn(SYNTHETIC_CONTACT, receipt_text)
                self.assertEqual(json.loads(receipt_text)["status"], "failed")
                self.assertFalse(self.work.exists())

    def test_source_advance_after_receiving_prevents_success_and_still_cleans(self):
        status, source_guard, _ = self.run_main(source_checks=[None, ValueError("main advanced")])
        self.assertEqual(status, 1)
        self.assertEqual(source_guard.call_count, 2)
        self.assertFalse(self.work.exists())
        receipt = json.loads(self.destination.read_text())
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["announcement_declarations"]["declared_file_count"], 33)

    def test_initial_source_rejection_does_not_acquire_any_metadata(self):
        status, _, downloader = self.run_main(source_checks=ValueError("not current main"))
        self.assertEqual(status, 1)
        downloader.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_redirect_uses_existing_no_redirect_policy_without_following_data_uris(self):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return None

            def geturl(self):
                return fixture_rows()[0]["uri"]

            def getcode(self):
                return 200

            def read(self, _size):
                raise AssertionError("foreign response must not be read")

        class Opener:
            def open(self, url, **_kwargs):
                self.url = url
                return Response()

        opener = Opener()
        real_download = px.acquisition.download
        with patch.object(
            px.acquisition.urllib.request, "build_opener", return_value=opener
        ) as build:
            status, _, downloader = self.run_main(download=real_download)
        self.assertEqual(status, 1)
        downloader.assert_called_once()
        self.assertEqual(opener.url, px.REQUEST_URL)
        self.assertIsInstance(build.call_args.args[0], px.acquisition.NoRedirect)
        self.assertIsNone(
            build.call_args.args[0].redirect_request(
                None, None, 302, "", {}, "https://other.invalid"
            )
        )
        self.assertFalse(self.work.exists())

    def test_work_and_receipt_must_be_new_separate_external_canonical_paths(self):
        self.work.mkdir()
        status, _, downloader = self.run_main()
        self.assertEqual(status, 1)
        downloader.assert_not_called()
        self.work.rmdir()
        self.destination.write_text("existing")
        status, _, downloader = self.run_main()
        self.assertEqual(status, 1)
        downloader.assert_not_called()
        self.assertEqual(self.destination.read_text(), "existing")
        self.destination.unlink()
        with patch.object(px, "ROOT", self.base), self.assertRaises(ValueError):
            px.new_external(self.work)
        same = self.args.copy()
        same[-1] = str(self.work)
        with patch.object(px.acquisition, "download") as downloader:
            self.assertEqual(px.main(same), 1)
        downloader.assert_not_called()
        alias = self.base / "alias"
        alias.symlink_to(self.base, target_is_directory=True)
        with self.assertRaises(ValueError):
            px.new_external(alias / "new")

    def test_competing_receipt_is_preserved_and_private_work_is_cleaned(self):
        def download(_source, target, _batch):
            target.write_bytes(self.raw)
            self.destination.write_text("competing receipt")

        status, _, _ = self.run_main(download=download)
        self.assertEqual(status, 1)
        self.assertEqual(self.destination.read_text(), "competing receipt")
        self.assertFalse(self.work.exists())

    def test_parent_symlink_changed_during_receiving_prevents_receipt_write(self):
        parent = self.base / "receipt parent"
        parent.mkdir()
        outside = self.base / "outside"
        outside.mkdir()
        self.destination = parent / "receipt.json"
        self.args[-1] = str(self.destination)

        def download(_source, target, _batch):
            target.write_bytes(self.raw)
            parent.rmdir()
            parent.symlink_to(outside, target_is_directory=True)

        status, _, _ = self.run_main(download=download)
        self.assertEqual(status, 1)
        self.assertFalse((outside / "receipt.json").exists())
        self.assertFalse(self.work.exists())

    def test_exclusive_final_open_rejects_a_race_after_the_last_path_check(self):
        real = px.new_external

        def checked(path):
            resolved = real(path)
            resolved.write_text("racing receipt")
            return resolved

        with patch.object(px, "new_external", side_effect=checked):
            with self.assertRaises(FileExistsError):
                px.write_receipt(self.destination, {"status": "fixture"})
        self.assertEqual(self.destination.read_text(), "racing receipt")

    def test_residual_work_or_cleanup_error_is_failed_receiving(self):
        for failure in ("residual", "exception"):
            with self.subTest(failure=failure):
                self.destination.unlink(missing_ok=True)
                effect = OSError("synthetic cleanup failure") if failure == "exception" else None
                with patch.object(px.shutil, "rmtree", side_effect=effect):
                    status, _, _ = self.run_main()
                self.assertEqual(status, 1)
                receipt = json.loads(self.destination.read_text())
                self.assertEqual(receipt["status"], "failed")
                self.assertTrue(receipt["raw_metadata_retained"])
                self.assertTrue(receipt["cleanup_failed"])
                for child in self.work.iterdir():
                    child.unlink()
                self.work.rmdir()

    def test_receipt_budget_is_checked_before_creating_output(self):
        with (
            patch.dict(px.LIMITS, {"max_receipt_bytes": 1}),
            self.assertRaises(ValueError),
        ):
            px.write_receipt(self.destination, {"status": "fixture"})
        self.assertFalse(self.destination.exists())


def iprox_fixture():
    """Construct metadata from reviewed public fields; this is not a wire-byte fixture."""
    review = json.loads((px.ROOT / px.IPROX_REVIEW_PATH).read_text())
    files = []
    for row in review["inventory"]["files"]:
        if row["category"] == "XML":
            continue
        term = "MS:1002846" if row["category"] == "RAW" else "MS:1002849"
        files.append(
            {
                "accession": term,
                "name": px.CATEGORIES[term][0],
                "value": review["inventory"]["original_https_prefix"] + row["filename"],
            }
        )
    return {
        "accession": {
            "accession": "MS:1001919",
            "name": "ProteomeXchange accession number",
            "value": px.PROJECT,
        },
        "datasetLink": {
            "accession": "MS:1002837",
            "name": "iProX dataset URI",
            "value": "https://www.iprox.org/page/project.html?id=IPX0005955000",
        },
        "species": [
            {"accession": "MS:1001469", "name": "Mus <genus>"},
            {"accession": "MS:1001467", "name": "10088"},
        ],
        "dataFiles": files,
        "contacts": [{"name": SYNTHETIC_CONTACT}],
    }


class IproxHeadResponse:
    def __init__(self, url, headers=None, status=200):
        self.url = url
        self.status = status
        self.headers = Message()
        values = headers if headers is not None else [("Content-Length", "100")]
        for name, value in values:
            self.headers[name] = value
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.closed = True

    def geturl(self):
        return self.url

    def getcode(self):
        return self.status

    def getheader(self, name, default=None):
        return self.headers.get(name, default)

    def read(self, *_):
        raise AssertionError("HEAD must never read an original response body")


class IproxMetadataTests(unittest.TestCase):
    def test_real_review_and_contract_bind_current_https_metadata_without_pin_substitution(self):
        identity = px.iprox_source_identity(px.ROOT)
        self.assertEqual(
            {row["path"] for row in identity["files"]}, set(px.CODE + px.IPROX_EXTRA_CODE)
        )
        self.assertEqual(
            identity["source_review_sha256"],
            hashlib.sha256((px.ROOT / px.IPROX_REVIEW_PATH).read_bytes()).hexdigest(),
        )
        rows = px.parse_iprox_report(json.dumps(iprox_fixture()).encode())
        self.assertEqual(len(rows), 33)
        self.assertEqual(
            hashlib.sha256(px.canonical(rows)).hexdigest(), px.IPROX_DECLARATIONS_SHA256
        )
        self.assertTrue(all(row["value"].startswith("https://") for row in rows))
        value = iprox_fixture()
        value["dataFiles"].reverse()
        self.assertEqual(px.parse_iprox_report(json.dumps(value).encode()), rows)
        contract = json.loads((px.ROOT / px.IPROX_CONTRACT_PATH).read_text())
        self.assertFalse(contract["receiving"]["hosted_metadata_observed"])
        self.assertFalse(contract["spec"]["original_body_reads"])

    def test_foreign_project_human_taxonomy_http_route_and_membership_drift_are_rejected(self):
        for change in (
            "project",
            "provider",
            "human",
            "http",
            "host",
            "path",
            "query",
            "filename",
            "category",
            "extra-field",
            "count",
            "duplicate",
        ):
            value = iprox_fixture()
            first = value["dataFiles"][0]
            if change == "project":
                value["accession"]["value"] = "PXD999999"
            elif change == "provider":
                value["datasetLink"]["value"] += "&unreviewed=1"
            elif change == "human":
                value["species"][1]["name"] = "9606"
            elif change == "http":
                first["value"] = first["value"].replace("https://", "http://")
            elif change == "host":
                first["value"] = first["value"].replace("download.iprox.org", "example.invalid")
            elif change == "path":
                first["value"] = first["value"].replace("IPX0005955001", "IPX0005955002")
            elif change == "query":
                first["value"] += "?unreviewed=1"
            elif change == "filename":
                first["value"] += ".changed"
            elif change == "category":
                first["accession"] = "MS:1002846"
                first["name"] = px.CATEGORIES["MS:1002846"][0]
            elif change == "extra-field":
                first["checksum"] = "0" * 32
            elif change == "count":
                value["dataFiles"].pop()
            else:
                value["dataFiles"][-1] = first
            with self.subTest(change=change), self.assertRaises(ValueError):
                px.parse_iprox_report(json.dumps(value).encode())

    def test_extra_source_paths_are_tracked_under_the_original_current_main_guard(self):
        with (
            patch.object(px, "require_source") as guard,
            patch.object(px.subprocess, "run") as run,
        ):
            px.require_iprox_source(px.ROOT, REVISION)
        guard.assert_called_once_with(px.ROOT, REVISION)
        self.assertEqual(
            run.call_args.args[0][-len(px.IPROX_EXTRA_CODE) :], list(px.IPROX_EXTRA_CODE)
        )
        self.assertTrue(run.call_args.kwargs["check"])

    def test_fixed_header_contract_and_review_digest_cannot_be_replaced(self):
        real_record = px.acquisition.record

        def changed_contract(path, **kwargs):
            value = real_record(path, **kwargs)
            if path == px.ROOT / px.IPROX_CONTRACT_PATH:
                value["spec"]["original_get_fallback"] = True
            return value

        with (
            patch.object(px.acquisition, "record", side_effect=changed_contract),
            self.assertRaisesRegex(ValueError, "fixed iProX header contract"),
        ):
            px.iprox_source_identity(px.ROOT)
        with (
            patch.object(px, "IPROX_REVIEW_SHA256", "0" * 64),
            self.assertRaises(ValueError),
        ):
            px.iprox_source_identity(px.ROOT)

    def test_head_reads_no_body_and_does_not_promote_etag_or_md5_headers(self):
        row = iprox_fixture()["dataFiles"][0]
        response = IproxHeadResponse(
            row["value"],
            [
                ("Content-Length", "6670000000"),
                ("Content-Type", "application/octet-stream"),
                ("ETag", '"' + "a" * 32 + '"'),
                ("Content-MD5", "not-qualified-by-this-receiver"),
            ],
        )
        opener = Mock()
        opener.open.return_value = response
        observation = px.iprox_header_observation(row)
        with patch.object(px.urllib.request, "build_opener", return_value=opener) as builder:
            px.head_iprox_object(row, observation)
        self.assertIsInstance(builder.call_args.args[0], px.acquisition.NoRedirect)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.method, "HEAD")
        self.assertEqual(request.full_url, row["value"])
        self.assertEqual(request.get_header("Accept-encoding"), "identity")
        self.assertEqual(observation["provider_declared_size_bytes"], 6670000000)
        self.assertFalse(observation["within_release_size_limit"])
        self.assertTrue(observation["prior_display_oversize_hold"])
        self.assertTrue(observation["head_checksum_header_present"])
        self.assertIsNone(observation["provider_declared_checksum"])
        self.assertIsNone(observation["provider_declared_checksum_algorithm"])
        self.assertFalse(observation["raw_bytes_verified"])
        self.assertFalse(observation["original_body_read"])
        self.assertTrue(response.closed)

    def test_missing_ambiguous_encoded_or_html_size_headers_remain_held(self):
        row = iprox_fixture()["dataFiles"][1]
        cases = (
            [],
            [("Content-Length", "0")],
            [("Content-Length", "-1")],
            [("Content-Length", "1.0")],
            [("Content-Length", "10, 10")],
            [("Content-Length", "18446744073709551615")],
            [("Content-Length", "10"), ("Content-Length", "10")],
            [("Content-Length", "10"), ("Transfer-Encoding", "chunked")],
            [("Content-Length", "10"), ("Content-Encoding", "gzip")],
            [("Content-Length", "10"), ("Content-Type", "text/html; charset=utf-8")],
        )
        for headers in cases:
            response = IproxHeadResponse(row["value"], headers)
            opener = Mock()
            opener.open.return_value = response
            observation = px.iprox_header_observation(row)
            with (
                self.subTest(headers=headers),
                patch.object(px.urllib.request, "build_opener", return_value=opener),
            ):
                px.head_iprox_object(row, observation)
            self.assertEqual(observation["status"], "held")
            self.assertIsNone(observation["provider_declared_size_bytes"])
            self.assertTrue(response.closed)

    def test_http_failure_or_changed_response_has_no_get_retry_or_exception_disclosure(self):
        row = iprox_fixture()["dataFiles"][0]
        for status in (301, 403, 405, 429, 503):
            body = io.BytesIO(SYNTHETIC_CONTACT.encode())
            error = px.urllib.error.HTTPError(
                row["value"], status, SYNTHETIC_OPAQUE_MARKER, {}, body
            )
            opener = Mock()
            opener.open.side_effect = error
            observation = px.iprox_header_observation(row)
            with patch.object(px.urllib.request, "build_opener", return_value=opener):
                px.head_iprox_object(row, observation)
            opener.open.assert_called_once()
            self.assertEqual(opener.open.call_args.args[0].method, "HEAD")
            self.assertEqual(observation["head_http_status"], status)
            self.assertEqual(observation["status"], "held")
            self.assertTrue(body.closed)
            self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, json.dumps(observation))
            self.assertNotIn(SYNTHETIC_CONTACT, json.dumps(observation))
        for response in (
            IproxHeadResponse("https://example.invalid/elsewhere"),
            IproxHeadResponse(row["value"], status=206),
        ):
            opener = Mock()
            opener.open.return_value = response
            observation = px.iprox_header_observation(row)
            with patch.object(px.urllib.request, "build_opener", return_value=opener):
                px.head_iprox_object(row, observation)
            self.assertEqual(observation["status"], "held")

    def test_small_search_head_declaration_does_not_clear_the_prior_oversize_hold(self):
        row = iprox_fixture()["dataFiles"][0]
        opener = Mock()
        opener.open.return_value = IproxHeadResponse(row["value"])
        observation = px.iprox_header_observation(row)
        with patch.object(px.urllib.request, "build_opener", return_value=opener):
            px.head_iprox_object(row, observation)
        self.assertEqual(observation["status"], "head_size_received")
        self.assertTrue(observation["prior_display_oversize_hold"])
        self.assertTrue(observation["prior_display_size_conflict"])


class IproxReceivingTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="iprox header fixture ")
        self.addCleanup(self.directory.cleanup)
        self.base = Path(self.directory.name).resolve()
        self.work = self.base / "metadata work"
        self.destination = self.base / "receipt.json"
        self.args = [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(self.destination),
            "--inspect-iprox-file-headers",
        ]
        self.raw = json.dumps(iprox_fixture()).encode()
        self.environment = patch.dict(os.environ, context(), clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def run_main(self, *, download=None, head=None, source_checks=None):
        def write_fixture(source, target, batch, *, observations):
            self.assertEqual(source.url, px.IPROX_API_URL)
            self.assertEqual(batch.adapter, "iprox-headers-metadata")
            self.assertEqual(batch.limits["retries"], 0)
            observations.append({"number": 1, "received_bytes": len(self.raw)})
            target.write_bytes(self.raw)

        def response(request, **_):
            self.assertEqual(request.method, "HEAD")
            size = "6670000000" if request.full_url.endswith(".msf") else "100"
            return IproxHeadResponse(
                request.full_url,
                [("Content-Length", size), ("Content-Type", "application/octet-stream")],
            )

        opener = Mock()
        opener.open.side_effect = head or response
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(px, "require_iprox_source", side_effect=source_checks) as guard,
            patch.object(px, "iprox_source_identity", return_value={"contract_sha256": "a" * 64}),
            patch.object(
                px.acquisition, "download", side_effect=download or write_fixture
            ) as downloader,
            patch.object(px.urllib.request, "build_opener", return_value=opener),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = px.main(self.args)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")
        return result, guard, downloader, opener

    def test_real_entry_point_receives_33_sizes_with_no_payload_and_cleans_metadata(self):
        result, guard, downloader, opener = self.run_main()
        self.assertEqual(result, 0)
        self.assertEqual(guard.call_count, 2)
        downloader.assert_called_once()
        self.assertEqual(opener.open.call_count, 33)
        self.assertFalse(self.work.exists())
        receipt = json.loads(self.destination.read_text())
        self.assertEqual(receipt["status"], "metadata_headers_received")
        self.assertEqual(receipt["head_requests"], 33)
        self.assertEqual(receipt["metadata_get_requests"], 1)
        self.assertEqual(receipt["received_size_count"], 33)
        self.assertEqual(receipt["exact_declared_original_bytes"], 6670003200)
        self.assertEqual(receipt["raw_files_downloaded"], 0)
        self.assertEqual(receipt["original_payload_bytes_read"], 0)
        self.assertFalse(receipt["current_repository_inventory_complete"])
        self.assertFalse(receipt["complete_dataset_backup"])
        self.assertFalse(receipt["publication"])
        self.assertFalse(receipt["scientific_admission"])
        self.assertTrue(receipt["search_display_oversize_hold"])
        self.assertEqual(receipt["licence"], "CC-BY-4.0")
        self.assertEqual(
            receipt["metadata_response"]["sha256"], hashlib.sha256(self.raw).hexdigest()
        )
        self.assertNotEqual(
            receipt["metadata_response"]["sha256"], receipt["declaration_projection_sha256"]
        )
        serialized = self.destination.read_text()
        for marker in (SYNTHETIC_CONTACT, "download.iprox.org", "P20190500590_F8.msf"):
            self.assertNotIn(marker, serialized)
        payload = receipt.pop("payload_sha256")
        self.assertEqual(payload, hashlib.sha256(px.canonical(receipt)).hexdigest())

    def test_one_failed_head_keeps_other_sizes_and_null_complete_total(self):
        requests = []

        def head(request, **_):
            requests.append(request)
            if len(requests) == 1:
                raise px.urllib.error.HTTPError(request.full_url, 405, "fixture", {}, None)
            return IproxHeadResponse(request.full_url)

        result, _, _, opener = self.run_main(head=head)
        self.assertEqual(result, 1)
        self.assertEqual(opener.open.call_count, 33)
        self.assertTrue(all(request.method == "HEAD" for request in requests))
        receipt = json.loads(self.destination.read_text())
        self.assertEqual(receipt["status"], "metadata_headers_partial")
        self.assertEqual(receipt["received_size_count"], 32)
        self.assertEqual(receipt["held_size_count"], 1)
        self.assertEqual(receipt["known_declared_bytes_sum"], 3200)
        self.assertIsNone(receipt["exact_declared_original_bytes"])
        self.assertFalse(self.work.exists())

    def test_source_change_or_api_drift_fails_without_hidden_head_requests(self):
        value = iprox_fixture()
        value["species"][1]["name"] = "9606"
        self.raw = json.dumps(value).encode()
        result, guard, _, opener = self.run_main()
        self.assertEqual(result, 1)
        self.assertEqual(guard.call_count, 1)
        opener.open.assert_not_called()
        receipt = json.loads(self.destination.read_text())
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["head_requests"], 0)
        self.assertIsNone(receipt["exact_declared_original_bytes"])
        self.assertFalse(self.work.exists())

    def test_initial_and_final_current_main_failures_preserve_the_boundary(self):
        result, _, downloader, opener = self.run_main(source_checks=ValueError("source changed"))
        self.assertEqual(result, 1)
        downloader.assert_not_called()
        opener.open.assert_not_called()
        self.destination.unlink()
        result, guard, _, opener = self.run_main(
            source_checks=[None, ValueError("source advanced")]
        )
        self.assertEqual(result, 1)
        self.assertEqual(guard.call_count, 2)
        self.assertEqual(opener.open.call_count, 33)
        receipt = json.loads(self.destination.read_text())
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["head_requests"], 33)
        self.assertFalse(self.work.exists())

    def test_total_budget_keeps_every_unattempted_row_explicit(self):
        with patch.dict(px.IPROX_LIMITS, {"total_timeout_seconds": 0}):
            result, _, _, opener = self.run_main()
        self.assertEqual(result, 1)
        opener.open.assert_not_called()
        receipt = json.loads(self.destination.read_text())
        self.assertEqual(len(receipt["files"]), 33)
        self.assertEqual(receipt["unattempted_file_count"], 33)
        self.assertEqual(receipt["held_size_count"], 33)
        self.assertIsNone(receipt["exact_declared_original_bytes"])
        self.assertTrue(all(row["failure_type"] == "TotalTimeBudget" for row in receipt["files"]))

    def test_actual_head_alarm_preserves_partial_results_and_restores_handler(self):
        previous = px.signal.getsignal(px.signal.SIGALRM)
        requests = []

        def slow_first(request, **_):
            requests.append(request)
            if len(requests) == 1:
                px.time.sleep(0.2)
            return IproxHeadResponse(request.full_url)

        with patch.dict(px.IPROX_LIMITS, {"head_timeout_seconds": 0.05}):
            result, _, _, opener = self.run_main(head=slow_first)
        self.assertEqual(result, 1)
        self.assertEqual(opener.open.call_count, 33)
        receipt = json.loads(self.destination.read_text())
        self.assertEqual(receipt["received_size_count"], 32)
        self.assertEqual(receipt["files"][0]["failure_type"], "TimeoutError")
        self.assertEqual(px.signal.getitimer(px.signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(px.signal.getsignal(px.signal.SIGALRM), previous)

    def test_actual_metadata_alarm_prevents_heads_and_still_cleans(self):
        previous = px.signal.getsignal(px.signal.SIGALRM)

        def slow_metadata(_source, _target, _batch, *, observations):
            observations.append({"number": 1, "received_bytes": 0})
            px.time.sleep(0.2)

        with patch.dict(px.IPROX_LIMITS, {"timeout_seconds": 0.05}):
            result, _, _, opener = self.run_main(download=slow_metadata)
        self.assertEqual(result, 1)
        opener.open.assert_not_called()
        receipt = json.loads(self.destination.read_text())
        self.assertEqual(receipt["failure_type"], "TimeoutError")
        self.assertEqual(receipt["metadata_get_requests"], 1)
        self.assertFalse(self.work.exists())
        self.assertEqual(px.signal.getitimer(px.signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(px.signal.getsignal(px.signal.SIGALRM), previous)

    def test_cleanup_failure_prevents_success_and_existing_receipt_is_untouched(self):
        with patch.object(px.shutil, "rmtree", side_effect=OSError("fixture cleanup failed")):
            result, _, _, _ = self.run_main()
        self.assertEqual(result, 1)
        receipt = json.loads(self.destination.read_text())
        self.assertTrue(receipt["raw_metadata_retained"])
        self.assertTrue(receipt["cleanup_failed"])
        self.assertEqual(receipt["status"], "failed")
        retained = self.destination.read_bytes()
        result, _, downloader, opener = self.run_main()
        self.assertEqual(result, 1)
        downloader.assert_not_called()
        opener.open.assert_not_called()
        self.assertEqual(self.destination.read_bytes(), retained)


MASSIVE_SYNTHETIC_RENDERER = """var downloadColumnHandler = {
    render: function() { return "SYNTHETIC-RENDERER"; },
    sort: plainSorter,
    filter: plainFilter
};"""


def massive_fixture():
    contract = copy.deepcopy(px.load_massive_contract(px.ROOT))
    contract["spec"]["renderer_sha256"] = hashlib.sha256(
        "\n".join(line.strip() for line in MASSIVE_SYNTHETIC_RENDERER.splitlines()).encode()
    ).hexdigest()
    tables = []
    for selected in contract["spec"]["sources"]:
        rows = []
        projected = []
        for index, original in enumerate(selected["files"]):
            collection = original["collection"]
            name = f"{SYNTHETIC_OPAQUE_MARKER}-{index}.raw"
            descriptor = f"f.{selected['provider_id']}/{collection}/{name}"
            size = original["declared_bytes"]
            rows.append(
                {
                    "last_used_millis": 1,
                    "size_MB": size / (1024 * 1024),
                    "descendant_files": 0,
                    "size": size,
                    "attachment": "",
                    "file_descriptor": descriptor,
                    "last_used": "synthetic metadata observation",
                    "name": name,
                    "collection": collection,
                    "relative_path": collection,
                    "type": "File",
                }
            )
            route = (
                "https://massive.ucsd.edu/ProteoSAFe/DownloadResultFile?file="
                + px.quote(descriptor, safe="~()*!.'-")
                + "&forceDownload=true"
                if size <= 104_857_600
                else None
            )
            projected.append(
                {
                    "opaque_id": hashlib.sha256(
                        (
                            "massive-listed-file\0" + selected["provider_id"] + "\0" + descriptor
                        ).encode()
                    ).hexdigest(),
                    "collection_id": hashlib.sha256(
                        (
                            "massive-collection\0" + selected["provider_id"] + "\0" + collection
                        ).encode()
                    ).hexdigest(),
                    "collection": collection,
                    "declared_bytes": size,
                    "filename_sha256": hashlib.sha256(name.encode()).hexdigest(),
                    "relative_path_sha256": hashlib.sha256(collection.encode()).hexdigest(),
                    "https_route_sha256": (
                        hashlib.sha256(route.encode()).hexdigest() if route is not None else None
                    ),
                }
            )
        selected["files"] = sorted(projected, key=lambda row: row["opaque_id"])
        tables.append(
            {
                "compliance_threshold": "synthetic compliance metadata",
                "total_rows": len(rows),
                "inactive_threshold": "synthetic inactivity metadata",
                "source": "ProteoSAFe",
                "row_data": rows,
            }
        )
    return contract, tables


def massive_html(selected, table, *, renderer=MASSIVE_SYNTHETIC_RENDERER):
    body = json.dumps(table, separators=(",", ":"), ensure_ascii=True)
    return (
        "<html><h1>MassIVE " + selected["provider_id"] + " Files</h1>"
        '<input id="ftpLink" value="' + selected["ftp_root"] + '">'
        "<p>" + SYNTHETIC_CONTACT + "</p><script>\n"
        "var dataset_files = " + body + ";\n" + renderer + "\n</script></html>"
    ).encode()


class MassiveMetadataParserTests(unittest.TestCase):
    def setUp(self):
        self.contract, self.tables = massive_fixture()
        self.spec = self.contract["spec"]
        self.selected = self.spec["sources"][0]

    def parse(self, table=None, *, selected=None, raw=None):
        selected = self.selected if selected is None else selected
        table = self.tables[0] if table is None else table
        raw = massive_html(selected, table) if raw is None else raw
        return px.parse_massive_report(raw, selected, self.spec)

    def test_both_exact_inventories_project_only_opaque_metadata(self):
        counts = []
        for selected, table in zip(self.spec["sources"], self.tables, strict=True):
            value = self.parse(table, selected=selected)
            counts.append((value["declared_file_count"], value["https_route_count"]))
            self.assertEqual(value["declared_bytes"], selected["expected_declared_bytes"])
            self.assertEqual(
                [row["opaque_id"] for row in value["files"]],
                [row["opaque_id"] for row in selected["files"]],
            )
            for row in value["files"]:
                for key in ("provider_checksum", "provider_checksum_algorithm", "original_sha256"):
                    self.assertIsNone(row[key])
                for key in (
                    "transport_qualified",
                    "contents_reviewed",
                    "disclosure_approved",
                    "publication",
                ):
                    self.assertFalse(row[key])
            serialized = json.dumps(value)
            for marker in (SYNTHETIC_OPAQUE_MARKER, SYNTHETIC_CONTACT, "DownloadResultFile"):
                self.assertNotIn(marker, serialized)
            self.assertFalse(value["full_source_backup_complete"])
        self.assertEqual(counts, [(8, 6), (19, 1)])

    def test_retained_oversize_object_has_no_invented_https_route(self):
        value = self.parse()
        oversized = [row for row in value["files"] if row["over_release_budget"]]
        self.assertEqual(len(oversized), 1)
        self.assertEqual(oversized[0]["declared_bytes"], 4_625_825_721)
        self.assertIsNone(oversized[0]["https_route_sha256"])
        self.assertEqual(value["https_route_unresolved_count"], 2)
        in_bound = [row for row in value["files"] if not row["over_release_budget"]]
        self.assertEqual(sum(row["declared_bytes"] for row in in_bound), 971_411_510)
        missing = [row for row in in_bound if row["https_route_sha256"] is None]
        self.assertEqual([row["declared_bytes"] for row in missing], [951_355_096])

    def test_provider_row_order_and_dynamic_usage_metadata_do_not_change_identity(self):
        changed = copy.deepcopy(self.tables[0])
        changed["row_data"].reverse()
        changed["compliance_threshold"] = "another observation"
        for row in changed["row_data"]:
            row["last_used_millis"] = 1000
            row["last_used"] = "another last-use label"
        self.assertEqual(self.parse(), self.parse(changed))

    def test_page_heading_ftp_identity_and_closed_elements_are_required(self):
        raw = massive_html(self.selected, self.tables[0])
        changes = (
            raw.replace(b"MassIVE MSV000096324 Files", b"MassIVE MSV000000001 Files"),
            raw.replace(b"ftp://massive-ftp.ucsd.edu/v07/", b"ftp://foreign.invalid/v07/"),
            raw.replace(b"</h1>", b""),
            raw.replace(b"</script>", b""),
            raw.replace(b"</html>", b'<input id="ftpLink" value="duplicate"></html>'),
        )
        for changed in changes:
            with self.subTest(raw_bytes=len(changed)), self.assertRaises(ValueError):
                self.parse(raw=changed)

    def test_literal_and_renderer_must_be_unique_and_pinned(self):
        raw = massive_html(self.selected, self.tables[0])
        changes = (
            raw.replace(b"var dataset_files =", b"var unrelated ="),
            raw.replace(b"</script>", b"\nvar dataset_files = {};\n</script>"),
            raw.replace(b"SYNTHETIC-RENDERER", b"changed-renderer"),
            raw.replace(b"</script>", b"\n" + MASSIVE_SYNTHETIC_RENDERER.encode() + b"\n</script>"),
        )
        for changed in changes:
            with self.subTest(raw_bytes=len(changed)), self.assertRaises(ValueError):
                self.parse(raw=changed)

    def test_renderer_interior_string_whitespace_is_not_normalized_away(self):
        raw = massive_html(self.selected, self.tables[0])
        with self.assertRaisesRegex(ValueError, "renderer"):
            self.parse(raw=raw.replace(b"SYNTHETIC-RENDERER", b"SYNTHETIC- RENDERER"))

    def test_json_duplicate_fields_nonfinite_values_and_nonliteral_expressions_fail(self):
        raw = massive_html(self.selected, self.tables[0])
        changes = (
            raw.replace(b'"source":"ProteoSAFe"', b'"source":"wrong","source":"ProteoSAFe"'),
            raw.replace(b'"last_used_millis":1', b'"last_used_millis":NaN', 1),
            raw.replace(b'"last_used_millis":1', b'"last_used_millis":Infinity', 1),
            raw.replace(b"var dataset_files = {", b"var dataset_files = function(){"),
            raw.replace(b"};\nvar downloadColumnHandler", b"} + {};\nvar downloadColumnHandler"),
        )
        for changed in changes:
            with self.subTest(raw_bytes=len(changed)), self.assertRaises((ValueError, TypeError)):
                self.parse(raw=changed)

    def test_metadata_and_row_schemas_require_exact_count_types_and_known_fields(self):
        changes = (
            lambda table: table.update(total_rows=True),
            lambda table: table.update(total_rows=7),
            lambda table: table.update(source="foreign"),
            lambda table: table.update(row_data={}),
            lambda table: table.update(unreviewed_checksum_algorithm="MD5"),
            lambda table: table["row_data"][0].update(checksum="a" * 32),
            lambda table: table["row_data"][0].update(size=True),
            lambda table: table["row_data"][0].update(size=0),
            lambda table: table["row_data"][0].update(type="Directory"),
            lambda table: table["row_data"][0].update(descendant_files=1),
            lambda table: table["row_data"][0].update(attachment="other"),
            lambda table: table["row_data"][0].update(size_MB=float("inf")),
            lambda table: table["row_data"].__setitem__(0, []),
        )
        for change in changes:
            changed = copy.deepcopy(self.tables[0])
            change(changed)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.parse(changed)

    def test_complete_membership_size_category_and_route_projection_are_compared(self):
        changes = (
            lambda table: table["row_data"].__setitem__(0, table["row_data"][1]),
            lambda table: table["row_data"][0].update(size=425),
            lambda table: table["row_data"][0].update(collection="another"),
            lambda table: table["row_data"][0].update(name="other.raw"),
            lambda table: table["row_data"][0].update(relative_path="../raw"),
            lambda table: table["row_data"][0].update(file_descriptor="f.MSV000000001/raw/a"),
        )
        for change in changes:
            changed = copy.deepcopy(self.tables[0])
            change(changed)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.parse(changed)
        selected = copy.deepcopy(self.selected)
        selected["files"][0]["https_route_sha256"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.parse(selected=selected)

    def test_parser_byte_tag_and_script_limits_are_bounded(self):
        with self.assertRaisesRegex(ValueError, "byte budget"):
            self.parse(raw=b"x" * (px.MASSIVE_LIMITS["max_object_bytes"] + 1))
        with patch.dict(px.MASSIVE_LIMITS, {"max_html_tags": 1}):
            with self.assertRaisesRegex(ValueError, "tag budget"):
                self.parse()
        with patch.dict(px.MASSIVE_LIMITS, {"max_inline_scripts": 0}):
            with self.assertRaisesRegex(ValueError, "script budget"):
                self.parse()
        with self.assertRaises(UnicodeDecodeError):
            self.parse(raw=b"\xff")


class MassiveMetadataSourceTests(unittest.TestCase):
    def test_actual_fixed_contract_and_source_closure_are_read_without_substitution(self):
        contract = px.load_massive_contract(px.ROOT)
        self.assertEqual(contract["inventory_id"], px.MASSIVE_INVENTORY_ID)
        self.assertEqual(
            hashlib.sha256((px.ROOT / px.MASSIVE_CONTRACT_PATH).read_bytes()).hexdigest(),
            px.MASSIVE_CONTRACT_SHA256,
        )
        identity = px.massive_source_identity(px.ROOT)
        self.assertEqual(identity["contract_sha256"], px.MASSIVE_CONTRACT_SHA256)
        self.assertEqual(
            {row["path"] for row in identity["files"]},
            set(px.CODE) | set(px.MASSIVE_EXTRA_CODE),
        )
        self.assertEqual(len(identity["files"]), len(px.CODE) + len(px.MASSIVE_EXTRA_CODE))
        self.assertEqual(sum(row["expected_file_count"] for row in contract["spec"]["sources"]), 27)

    def test_contract_pin_rejects_rebinding_before_any_provider_request(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / px.MASSIVE_CONTRACT_PATH
            target.parent.mkdir(parents=True)
            body = json.loads((px.ROOT / px.MASSIVE_CONTRACT_PATH).read_text())
            body["spec"]["sources"][0]["provider_task"] = "a" * 32
            target.write_text(json.dumps(body))
            with self.assertRaises(ValueError):
                px.load_massive_contract(root)

    def test_extra_tracking_guard_keeps_the_existing_source_guard(self):
        with (
            patch.object(px, "require_source") as current,
            patch.object(px.subprocess, "run") as tracked,
        ):
            px.require_massive_source(px.ROOT, REVISION)
        current.assert_called_once_with(px.ROOT, REVISION)
        self.assertEqual(
            tracked.call_args.args[0],
            [
                "git",
                "-C",
                str(px.ROOT),
                "ls-files",
                "--error-unmatch",
                "--",
                *px.MASSIVE_EXTRA_CODE,
            ],
        )
        self.assertTrue(tracked.call_args.kwargs["check"])

    def test_manual_selector_reuses_the_same_fixed_read_only_job(self):
        workflow = (px.ROOT / px.WORKFLOW_PATH).read_text()
        dispatch = workflow.split("  workflow_dispatch:\n", 1)[1].split("\npermissions:", 1)[0]
        call = workflow.split("  workflow_call:\n", 1)[1].split("  workflow_dispatch:\n", 1)[0]
        selected = px.re.split(
            r"\n      [a-z0-9_]+:\n",
            dispatch.split("      inspect_massive_source_metadata:\n", 1)[1],
            maxsplit=1,
        )[0]
        self.assertIn("type: boolean", selected)
        self.assertIn("default: false", selected)
        self.assertNotIn("inspect_massive_source_metadata", call)
        self.assertLessEqual(len(px.re.findall(r"(?m)^      [a-z0-9_]+:$", dispatch)), 25)
        self.assertEqual(workflow.count("\n  proteomexchange-source-metadata:\n"), 1)
        job = workflow.split("  proteomexchange-source-metadata:\n", 1)[1].split(
            "\n  public-study-check:\n", 1
        )[0]
        for required in (
            "inputs.inspect_massive_source_metadata",
            "github.repository_id == '1467227964'",
            "github.ref == 'refs/heads/main'",
            "github.event_name == 'workflow_dispatch'",
            "timeout-minutes: 15",
            "contents: read",
            "persist-credentials: false",
            "submodules: false",
            'if [[ "$source_metadata_modes" != "1" ]]',
            "source_metadata_args+=(--inspect-massive-file-metadata)",
            "python scripts/proteomexchange_source_inventory.py",
            "if: always()",
            "retention-days: 14",
        ):
            self.assertIn(required, job)
        for forbidden in ("contents: write", "HF_TOKEN", "--url", "--upload", "curl ", "wget "):
            self.assertNotIn(forbidden, job)


class MassiveBodyResponse:
    def __init__(self, url, raw, *, status=200, slow=False):
        self.url, self.status, self.slow = url, status, slow
        self.body = io.BytesIO(raw)
        self.length = len(raw)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.body.close()

    def geturl(self):
        return self.url

    def getcode(self):
        return self.status

    def getheader(self, name):
        return str(self.length) if name == "Content-Length" else None

    def read(self, size):
        if self.slow:
            px.time.sleep(0.2)
        return self.body.read(size)


class MassiveMetadataMainTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.parent = Path(self.temporary.name)
        self.work = self.parent / "work"
        self.destination = self.parent / "receipt.json"
        self.contract, self.tables = massive_fixture()
        self.sources = self.contract["spec"]["sources"]
        self.args = [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(self.destination),
            "--inspect-massive-file-metadata",
        ]

    def run_main(self, *, source_checks=None, open_body=None):
        requests = []

        def receive(url, **_kwargs):
            self.assertIsInstance(url, str)
            requests.append(url)
            selected_index = next(
                index for index, row in enumerate(self.sources) if row["metadata_url"] == url
            )
            if open_body is not None:
                return open_body(url, selected_index)
            return MassiveBodyResponse(
                url, massive_html(self.sources[selected_index], self.tables[selected_index])
            )

        opener = Mock()
        opener.open.side_effect = receive
        with (
            patch.dict(os.environ, context(), clear=True),
            patch.object(px, "require_massive_source", side_effect=source_checks) as guard,
            patch.object(px, "load_massive_contract", return_value=self.contract),
            patch.object(
                px,
                "massive_source_identity",
                return_value={"contract_sha256": "c" * 64, "files": []},
            ),
            patch.object(
                px.acquisition.urllib.request, "build_opener", return_value=opener
            ) as build,
        ):
            result = px.main(self.args)
        return result, guard, requests, build

    def receipt(self):
        return json.loads(self.destination.read_text())

    def test_real_acquisition_helper_makes_only_two_fixed_metadata_requests(self):
        result, guard, requests, build = self.run_main()
        self.assertEqual(result, 0)
        self.assertEqual(guard.call_count, 2)
        self.assertEqual(requests, [row["metadata_url"] for row in self.sources])
        self.assertEqual(build.call_count, 2)
        self.assertTrue(
            all(
                isinstance(call.args[0], px.acquisition.NoRedirect)
                for call in build.call_args_list
            )
        )
        receipt = self.receipt()
        self.assertEqual(receipt["status"], "metadata_inventory_received")
        self.assertEqual(receipt["metadata_get_requests"], 2)
        self.assertEqual(receipt["metadata_pages_received"], 2)
        self.assertEqual(receipt["unattempted_pages"], 0)
        self.assertEqual(
            sum(row["inventory"]["declared_file_count"] for row in receipt["records"]), 27
        )
        for row in receipt["records"]:
            self.assertEqual(row["metadata_transport"][0]["number"], 1)
            self.assertEqual(
                row["metadata_transport"][0]["received_bytes"],
                row["metadata_response"]["size_bytes"],
            )
            self.assertEqual(len(row["metadata_transport"]), 1)
            self.assertFalse(row["raw_metadata_retained_after_page_cleanup"])
        self.assertFalse(self.work.exists())
        self.assertFalse(receipt["raw_metadata_retained"])
        for key in ("head_requests", "original_requests", "original_payload_bytes_read"):
            self.assertEqual(receipt[key], 0)
        for key in (
            "contents_reviewed",
            "disclosure_approved",
            "publication",
            "scientific_admission",
        ):
            self.assertFalse(receipt[key])
        encoded = self.destination.read_text()
        for marker in (SYNTHETIC_OPAQUE_MARKER, SYNTHETIC_CONTACT, "DownloadResultFile"):
            self.assertNotIn(marker, encoded)
        checksum = receipt.pop("payload_sha256")
        self.assertEqual(checksum, hashlib.sha256(px.canonical(receipt)).hexdigest())

    def test_http_failure_keeps_the_second_page_and_one_attempt_per_page(self):
        def response(url, index):
            if index == 0:
                raise px.urllib.error.HTTPError(url, 503, "synthetic failure", {}, None)
            return MassiveBodyResponse(url, massive_html(self.sources[index], self.tables[index]))

        result, _, requests, _ = self.run_main(open_body=response)
        receipt = self.receipt()
        self.assertEqual(result, 1)
        self.assertEqual(len(requests), 2)
        self.assertEqual(receipt["metadata_pages_received"], 1)
        self.assertEqual(receipt["records"][0]["http_status"], 503)
        self.assertEqual(receipt["records"][1]["status"], "metadata_received")
        self.assertEqual(receipt["metadata_get_requests"], 2)
        self.assertFalse(self.work.exists())

    def test_metadata_drift_retains_actual_body_identity_without_file_credit(self):
        self.tables[0]["row_data"][0]["size"] += 1
        result, _, requests, _ = self.run_main()
        receipt = self.receipt()
        self.assertEqual(result, 1)
        self.assertEqual(len(requests), 2)
        self.assertIsNotNone(receipt["records"][0]["metadata_response"])
        self.assertIsNone(receipt["records"][0]["inventory"])
        self.assertEqual(receipt["records"][0]["status"], "held")
        self.assertEqual(receipt["records"][1]["status"], "metadata_received")

    def test_redirected_response_cannot_become_a_received_inventory(self):
        def response(_url, index):
            return MassiveBodyResponse(
                "https://foreign.invalid/page",
                massive_html(self.sources[index], self.tables[index]),
            )

        result, _, requests, _ = self.run_main(open_body=response)
        self.assertEqual(result, 1)
        self.assertEqual(len(requests), 2)
        self.assertEqual(self.receipt()["metadata_pages_received"], 0)
        self.assertTrue(all(row["inventory"] is None for row in self.receipt()["records"]))

    def test_current_main_checks_prevent_initial_requests_and_final_acceptance(self):
        result, _, requests, _ = self.run_main(source_checks=ValueError("source differs"))
        self.assertEqual(result, 1)
        self.assertEqual(requests, [])
        self.assertEqual(self.receipt()["metadata_get_requests"], 0)
        self.destination.unlink()
        result, guard, requests, _ = self.run_main(
            source_checks=[None, ValueError("source advanced")]
        )
        self.assertEqual(result, 1)
        self.assertEqual(guard.call_count, 2)
        self.assertEqual(len(requests), 2)
        self.assertEqual(self.receipt()["status"], "failed")
        self.assertEqual(self.receipt()["metadata_pages_received"], 2)
        self.assertFalse(self.work.exists())

    def test_real_short_page_alarm_keeps_partial_evidence_and_restores_timer(self):
        previous = px.signal.getsignal(px.signal.SIGALRM)

        def response(url, index):
            return MassiveBodyResponse(
                url, massive_html(self.sources[index], self.tables[index]), slow=index == 0
            )

        with patch.dict(px.MASSIVE_LIMITS, {"timeout_seconds": 0.05}):
            result, _, requests, _ = self.run_main(open_body=response)
        self.assertEqual(result, 1)
        self.assertEqual(len(requests), 2)
        self.assertEqual(self.receipt()["records"][0]["failure_type"], "TimeoutError")
        self.assertEqual(self.receipt()["metadata_pages_received"], 1)
        self.assertFalse(self.work.exists())
        self.assertEqual(px.signal.getitimer(px.signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(px.signal.getsignal(px.signal.SIGALRM), previous)

    def test_expired_total_budget_and_low_disk_leave_explicit_unattempted_pages(self):
        with patch.dict(px.MASSIVE_LIMITS, {"total_timeout_seconds": 0}):
            result, _, requests, _ = self.run_main()
        self.assertEqual(result, 1)
        self.assertEqual(requests, [])
        self.assertEqual(self.receipt()["unattempted_pages"], 2)
        self.assertTrue(
            all(row["failure_type"] == "TotalTimeBudget" for row in self.receipt()["records"])
        )
        self.destination.unlink()
        with patch.object(px.shutil, "disk_usage", return_value=Mock(free=0)):
            result, _, requests, _ = self.run_main()
        self.assertEqual(result, 1)
        self.assertEqual(requests, [])
        self.assertEqual(self.receipt()["unattempted_pages"], 2)
        self.assertEqual(self.receipt()["metadata_get_requests"], 0)

    def test_cleanup_failure_prevents_success_and_existing_receipt_is_preserved(self):
        with patch.object(px.shutil, "rmtree", side_effect=OSError("synthetic cleanup failure")):
            result, _, _, _ = self.run_main()
        self.assertEqual(result, 1)
        self.assertTrue(self.receipt()["cleanup_failed"])
        self.assertTrue(self.receipt()["raw_metadata_retained"])
        before = self.destination.read_bytes()
        result, _, requests, _ = self.run_main()
        self.assertEqual(result, 1)
        self.assertEqual(requests, [])
        self.assertEqual(self.destination.read_bytes(), before)

    def test_cli_modes_are_exclusive_without_calling_either_receiver(self):
        with (
            patch.object(px, "iprox_main") as iprox,
            patch.object(px, "massive_main") as massive,
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as error,
        ):
            px.main(self.args + ["--inspect-iprox-file-headers"])
        self.assertEqual(error.exception.code, 2)
        iprox.assert_not_called()
        massive.assert_not_called()


if __name__ == "__main__":
    unittest.main()
