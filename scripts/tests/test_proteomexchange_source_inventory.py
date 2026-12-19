"""Offline controls for one real announcement contract; all XML fixtures are invented."""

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
from pathlib import Path
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
