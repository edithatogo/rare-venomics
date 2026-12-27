"""Offline controls for the fixed public Queensland aggregate source."""

from __future__ import annotations

import contextlib
import io
import json
import os
import runpy
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qisu_public_source as q

HOSTED = dict(
    GITHUB_ACTIONS="true",
    GITHUB_REPOSITORY="edithatogo/rare-venomics",
    GITHUB_REPOSITORY_ID="1467227964",
    GITHUB_EVENT_NAME="workflow_dispatch",
    GITHUB_REF="refs/heads/main",
    GITHUB_REF_PROTECTED="true",
    GITHUB_WORKFLOW_REF="edithatogo/rare-venomics/.github/workflows/v01-public-source.yml@refs/heads/main",
    GITHUB_SHA="1" * 40,
    GITHUB_RUN_ID="5",
    GITHUB_RUN_ATTEMPT="2",
)


def declarations():
    resource = dict(
        id=q.RESOURCE,
        package_id=q.PACKAGE,
        state="active",
        url=q.URLS["original"],
        format="XLSX",
        cache_url=q.URLS["cache"],
    )
    package = dict(
        id=q.PACKAGE,
        name=q.SLUG,
        state="active",
        private=False,
        version="1.0",
        license_id="cc-by",
        license_title="Creative Commons Attribution 3.0 Australia",
        license_url="https://creativecommons.org/licenses/by/3.0/au/",
        resources=[resource.copy()],
    )
    return package, resource


def observed_declarations():
    """Relevant public CKAN fields from held hosted run 52092916707."""
    resource = dict(
        id="0bb0a37b-dd5f-4a00-9c74-c40946b27953",
        package_id="cff87ca5-be36-4284-b4ae-bb08176d61e3",
        state="active",
        url="http://www.health.qld.gov.au/opendata/docs/injury-presentations-report-99to13.xlsx",
        format="XLSX",
        cache_url=None,
        archiver={
            "url_redirected_to": (
                "https://www.health.qld.gov.au/__data/assets/excel_doc/0027/437832/"
                "injury-presentations-report-99to13.xlsx"
            ),
            "cache_url": (
                "https://www.data.qld.gov.au/dataset/cff87ca5-be36-4284-b4ae-bb08176d61e3/"
                "resource/0bb0a37b-dd5f-4a00-9c74-c40946b27953/archive/"
                "injury-presentations-report-99to13.xlsx"
            ),
            "size": 13167,
            "hash": "5fa6492d69ead0939ba38300ce25d8856125c7d4",
        },
    )
    package = dict(
        id="cff87ca5-be36-4284-b4ae-bb08176d61e3",
        name="injury-presentations-from-queensland-injury-surveillance-unit",
        state="active",
        private=False,
        version="1.0",
        license_id="CC-BY-3.0",
        license_title="Creative Commons Attribution 3.0",
        license_url="https://creativecommons.org/licenses/by/3.0/au/",
        resources=[resource | {"archiver": resource["archiver"].copy()}],
    )
    return package, resource


def workbook(*, additions=None, delete=None, sheet=None) -> bytes:
    ns = q.NS[1:-1]
    rel = q.PKG[1:-1]
    doc = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rows = (
        sheet
        or """
    <c r="A1" t="s"><v>0</v></c><c r="B1" t="inlineStr"><is><t>0-4 years</t></is></c>
    <c r="C1" t="str"><v>All_ages</v></c>
    <c r="D1"><v>11998877</v></c><c r="E1" t="str"><v>private example</v></c>
    <c r="F1" t="str"><v>&lt;5</v></c><c r="G1"><f>not evaluated</f><v>777</v></c>
    <c r="H1" t="e"><v>#NULL!</v></c><c r="I1" t="b"><v>1</v></c>
    <c r="J1" t="str"><v>..</v></c><c r="K1"/><c r="L1" t="str"/>
    <c r="M1"><v>1.02</v></c><c r="N1" t="str"><v>Copyright attribution</v></c>
    <c r="O1" t="str"><v>frequency</v></c>"""
    )
    files = {
        "[Content_Types].xml": "<Types/>",
        "xl/workbook.xml": f'<workbook xmlns="{ns}" xmlns:r="{doc}"><sheets><sheet name="test-only-name" r:id="s1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{rel}"><Relationship Id="s1" Type="{doc}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{ns}"><sheetData><row r="1">{rows}</row></sheetData></worksheet>',
        "xl/sharedStrings.xml": f'<sst xmlns="{ns}"><si><t>Nature of injury</t></si></sst>',
        **(additions or {}),
    }
    if delete:
        del files[delete]
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, value in files.items():
            archive.writestr(zipfile.ZipInfo(name), value)
    return stream.getvalue()


class SourceTests(unittest.TestCase):
    def test_binding_and_provider_guards(self):
        q.checked_census()
        with patch.object(q, "CENSUS_SHA256", "0" * 64), self.assertRaises(ValueError):
            q.checked_census()
        with (
            patch.object(
                q.acquisition,
                "record",
                return_value={"records": [{"id": q.SOURCE, "provider": "other"}]},
            ),
            self.assertRaises(ValueError),
        ):
            q.checked_census()
        with patch.dict(os.environ, HOSTED, clear=True):
            self.assertEqual(
                q.identity(), {"source_revision": "1" * 40, "run_id": "5", "attempt": "2"}
            )
            for key in HOSTED:
                with (
                    self.subTest(key=key),
                    patch.dict(os.environ, {key: ""}),
                    self.assertRaises(ValueError),
                ):
                    q.identity()

    def test_declarations_are_source_specific(self):
        package, row = declarations()
        self.assertIs(q.review_metadata(package, row)["catalogue_cc_by_3_0_matched"], True)
        for changes in (
            {"resources": None},
            {"resources": [row, row]},
            {"resources": [None]},
            {"private": True},
            {"id": "other"},
            {"state": "deleted"},
            {"version": "2.0"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                q.review_metadata(package | changes, row)
        for changes in (
            {"package_id": "other"},
            {"format": "xlsm"},
            {"url": q.URLS["cache"]},
            {"id": "inactive"},
            {"state": "deleted"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                q.review_metadata(package, row | changes)
        for changes in (
            {"license_id": "different"},
            {"license_title": "Not for public use"},
            {"license_url": "https://example.invalid/"},
        ):
            self.assertFalse(
                q.review_metadata(package | changes, row)["catalogue_cc_by_3_0_matched"]
            )
            self.assertFalse(
                q.review_metadata(package, row | changes)["catalogue_cc_by_3_0_matched"]
            )

    def test_observed_metadata_preserves_fixed_downloads_and_holds(self):
        package, resource = observed_declarations()
        result, calls = self.run_review(
            {
                "package": json.dumps({"success": True, "result": package}).encode(),
                "resource": json.dumps({"success": True, "result": resource}).encode(),
                "original": OSError("offline"),
                "cache": OSError("offline"),
            }
        )
        self.assertEqual(calls, ["package", "resource", "original", "cache"])
        self.assertEqual(result["status"], "held")
        self.assertEqual(result["reason"], "source_or_cache_unavailable")
        meta = result["metadata"]
        self.assertIs(meta["catalogue_cc_by_3_0_matched"], True)
        self.assertEqual(meta["catalogue_license_id"], "CC-BY-3.0")
        self.assertEqual(meta["cache_package_declaration"], "absent")
        self.assertEqual(meta["cache_resource_declaration"], "absent")
        for key in (
            "source_inventory_complete",
            "archive_complete",
            "clinical_inference",
            "publication",
            "scientific_admission",
            "raw_payload_retained",
            "rights_cleared_for_publication",
            "workbook_specific_rights_reviewed",
            "fixed_18_denominator_changed",
        ):
            self.assertIs(result[key], False)
        self.assertIs(meta["workbook_specific_rights_reviewed"], False)

    def test_historical_locator_requires_matching_archive_declarations(self):
        for field in ("package", "resource"):
            for changes in (
                {"url": q.URLS["original"]},
                {"archiver": None},
                {"archiver": []},
                {"archiver": {}},
                {"archiver": {"url_redirected_to": None}},
                {"archiver": {"url_redirected_to": q.URLS["cache"]}},
                {"archiver": {"url_redirected_to": "https://example.invalid/source.xlsx"}},
            ):
                package, resource = observed_declarations()
                row = package["resources"][0] if field == "package" else resource
                row.update(changes)
                with self.subTest(field=field, changes=changes):
                    result, calls = self.run_review(
                        {
                            "package": json.dumps({"success": True, "result": package}).encode(),
                            "resource": json.dumps({"success": True, "result": resource}).encode(),
                        }
                    )
                    self.assertEqual(result["reason"], "different_or_unresolved_edition")
                    self.assertEqual(calls, ["package", "resource"])
                    for key in ("original", "cache"):
                        self.assertEqual(result["requests"][key]["state"], "not_requested")
            package, resource = observed_declarations()
            row = package["resources"][0] if field == "package" else resource
            row.pop("archiver")
            with self.subTest(field=field, missing_archiver=True), self.assertRaises(ValueError):
                q.review_metadata(package, resource)
        package, resource = observed_declarations()
        for row in (package["resources"][0], resource):
            row["url"] = "https://example.invalid/injury-presentations-report-99to13.xlsx"
        with self.assertRaises(ValueError):
            q.review_metadata(package, resource)

    def test_direct_original_rejects_conflicting_archive_target(self):
        for field in ("package", "resource"):
            package, resource = declarations()
            row = package["resources"][0] if field == "package" else resource
            row["archiver"] = {"url_redirected_to": "https://example.invalid/source.xlsx"}
            with self.subTest(field=field), self.assertRaises(ValueError):
                q.review_metadata(package, resource)
        package, resource = observed_declarations()
        for row in (package["resources"][0], resource):
            row["url"] = q.URLS["original"]
        self.assertTrue(q.review_metadata(package, resource)["catalogue_cc_by_3_0_matched"])

    def test_observed_license_alias_preserves_strict_declarations(self):
        for changes in (
            {"license_id": "CC-BY"},
            {"license_id": "Cc-By-3.0"},
            {"license_id": "CC-BY-4.0"},
            {"license_title": "Creative Commons Attribution 4.0"},
            {"license_url": "https://creativecommons.org/licenses/by/4.0/au/"},
        ):
            package, resource = observed_declarations()
            package.update(changes)
            with self.subTest(changes=changes):
                result, calls = self.run_review(
                    {
                        "package": json.dumps({"success": True, "result": package}).encode(),
                        "resource": json.dumps({"success": True, "result": resource}).encode(),
                    }
                )
                self.assertEqual(result["reason"], "catalogue_rights_unconfirmed")
                self.assertEqual(calls, ["package", "resource"])
        for field in ("package", "resource"):
            package, resource = observed_declarations()
            row = package["resources"][0] if field == "package" else resource
            row["license_id"] = "cc-by-3.0"
            with self.subTest(field=field):
                self.assertFalse(
                    q.review_metadata(package, resource)["catalogue_cc_by_3_0_matched"]
                )

    def test_inventory(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "source.xlsx"
            path.write_bytes(workbook())
            info = q.inventory(path)
            self.assertEqual(info["sheet_count"], 1)
            self.assertEqual(len(info["members"]), 5)
            (sheet,) = info["sheets"]
            self.assertEqual(info["stored_cells"], 15)
            self.assertEqual(sum(sheet["kinds"].values()), 15)
            self.assertEqual(
                list(sheet["coordinates"].values()),
                [
                    "nature_of_injury_label",
                    "possible_age_band",
                    "total_label",
                    "nonnegative_integer",
                    "other_text",
                    "possible_suppression",
                    "formula_unevaluated",
                    "error",
                    "other",
                    "ambiguous_missing",
                    "blank",
                    "blank",
                    "other_numeric",
                    "terms_notice",
                    "count_label",
                ],
            )
            self.assertNotRegex(
                json.dumps(info), "private example|11998877|not evaluated|test-only-name"
            )
            for values in [{"MAX_CELLS": 5}, {"MAX_EXPANDED": 50}, {"MAX_WORKBOOK": 3}]:
                with patch.multiple(q, **values), self.assertRaises(ValueError):
                    q.inventory(path)

    def test_structural_holds(self):
        objects = [
            workbook(delete="[Content_Types].xml"),
            workbook(additions={"xl/x.bin": b"abc"}),
            workbook(additions={"xl/s.xml": b"<x>\x00</x>"}),
            workbook(additions={"[Content_Types].xml": "<macroEnabled/>"}),
            workbook(additions={"xl/worksheets/sheet2.xml": "<worksheet/>"}),
            workbook(
                additions={
                    "_rels/.rels": f'<Relationships xmlns="{q.PKG[1:-1]}"><Relationship TargetMode="External"/></Relationships>'
                }
            ),
            workbook(sheet="<c/>"),
            workbook(sheet='<c r="A1"/><c r="A1"/>'),
            workbook(sheet=" "),
            workbook(
                additions={
                    "xl/workbook.xml": f'<workbook xmlns="{q.NS[1:-1]}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="test" state="unknown" r:id="s1"/></sheets></workbook>'
                }
            ),
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "source.xlsx"
            for index, data in enumerate(objects):
                path.write_bytes(data)
                with self.subTest(index=index), self.assertRaises(ValueError):
                    q.inventory(path)

    def run_review(self, overrides=None, *, cli=False):
        package, resource = declarations()
        book = workbook()
        records = {
            "package": json.dumps({"success": True, "result": package}).encode(),
            "resource": json.dumps({"success": True, "result": resource}).encode(),
            "original": book,
            "cache": book,
        }
        records.update(overrides or {})
        calls = []

        def fixture(source, path, batch):
            calls.append(source.name)
            self.assertEqual(source.url, q.URLS[source.name])
            self.assertEqual(batch.limits["retries"], 0)
            content = records[source.name]
            if isinstance(content, Exception):
                raise content
            if content is None:
                return "https://example.invalid/"
            path.write_bytes(content)
            return source.url

        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(q.acquisition, "download", side_effect=fixture),
            patch.object(q, "HISTORICAL_BYTES", len(book)),
        ):
            if not cli:
                return q.observe(Path(temp)), calls
            receipt = Path(temp) / "review.json"
            with (
                patch.dict(os.environ, HOSTED, clear=True),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                args = ["--output", str(receipt)]
                self.assertEqual(q.main(args), 0)
                with self.assertRaises(ValueError):
                    q.main(args)
                self.assertEqual([receipt], list(Path(temp).iterdir()))
                return json.loads(receipt.read_bytes()), calls

    def test_receipt_and_output_boundaries(self):
        result, calls = self.run_review(cli=True)
        self.assertEqual(calls, ["package", "resource", "original", "cache"])
        self.assertEqual(result["status"], "inventory_only")
        self.assertTrue(result["original_cache_byte_equality"])
        self.assertEqual(result["requests"]["cache"]["inventory"]["stored_cells"], 15)
        self.assertEqual(result["run_id"], "5")
        for key in (
            "source_inventory_complete",
            "archive_complete",
            "clinical_inference",
            "publication",
            "scientific_admission",
            "raw_payload_retained",
            "rights_cleared_for_publication",
            "workbook_specific_rights_reviewed",
            "fixed_18_denominator_changed",
        ):
            self.assertIs(result[key], False)
        self.assertNotRegex(json.dumps(result), "11998877|private example|test-only-name")
        with (
            patch.object(sys, "argv", [q.__file__]),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            runpy.run_path(q.__file__, run_name="__main__")

    def test_request_failures_are_distinct(self):
        for failure, state in [
            (
                urllib.error.HTTPError(q.URLS["original"], 403, "blocked", {}, io.BytesIO()),
                "http_failure",
            ),
            (OSError("offline"), "unavailable"),
            (None, "unexpected_source"),
            (b"<html/>", "unexpected_source"),
        ]:
            result, calls = self.run_review({"original": failure})
            self.assertEqual(len(calls), 4)
            self.assertEqual(result["requests"]["original"]["state"], state)
            self.assertEqual(result["requests"]["cache"]["state"], "observed")
            # An HTTP 200 with a non-workbook still gives a comparable digest.
            self.assertIs(
                result["original_cache_byte_equality"],
                False if isinstance(failure, bytes) else None,
            )
            self.assertEqual(result["status"], "held")
        different, _ = self.run_review({"cache": workbook(sheet='<c r="B2"/>')})
        self.assertFalse(different["original_cache_byte_equality"])
        self.assertEqual(different["reason"], "different_source_or_cache_edition")

    def test_no_workbook_on_ambiguous_or_missing_metadata(self):
        pkg, _ = declarations()
        for content, reason in [
            (b"{}", "metadata_unavailable"),
            (
                json.dumps({"success": True, "result": pkg | {"private": True}}).encode(),
                "different_or_unresolved_edition",
            ),
            (
                json.dumps({"success": True, "result": pkg | {"license_id": "changed"}}).encode(),
                "catalogue_rights_unconfirmed",
            ),
        ]:
            result, calls = self.run_review({"package": content})
            self.assertEqual(result["reason"], reason)
            self.assertEqual(calls, ["package", "resource"])
            self.assertEqual(result["requests"]["original"]["state"], "not_requested")
            self.assertEqual(result["requests"]["cache"]["state"], "not_requested")

    def test_historical_cache_missing_and_conflicting_endorsements(self):
        for field in ("package", "resource", "neither"):
            package, resource = declarations()
            package["resources"][0]["cache_url"] = None
            resource.pop("cache_url")
            if field == "package":
                package["resources"][0]["cache_url"] = "https://example.invalid/alternate"
                resource["cache_url"] = q.URLS["cache"]
            if field == "resource":
                resource["cache_url"] = "https://example.invalid/alternate"
                package["resources"][0]["cache_url"] = q.URLS["cache"]
            result, calls = self.run_review(
                {
                    "package": json.dumps({"success": True, "result": package}).encode(),
                    "resource": json.dumps({"success": True, "result": resource}).encode(),
                }
            )
            self.assertNotIn("example.invalid", json.dumps(result))
            meta = result["metadata"]
            self.assertEqual(meta["cache_reference_basis"], "issue_461_historical_portal_listing")
            if field == "neither":
                self.assertIn("cache", calls)
                self.assertEqual(meta["cache_resource_declaration"], "absent")
                self.assertEqual(meta["cache_package_declaration"], "absent")
            else:
                self.assertNotIn("cache", calls)
                self.assertEqual(result["reason"], "cache_declaration_conflict")
                self.assertTrue(meta["cache_conflict"])
                self.assertEqual(result["status"], "held")

    def test_transfer_comparison_is_independent_of_parsing(self):
        unsupported = workbook(additions={"xl/component.bin": b"unsupported"})
        changed = workbook(sheet='<c r="B2"/>')
        for data, reason in (
            (unsupported, "workbook_structure_unresolved"),
            (changed, "different_source_or_cache_edition"),
        ):
            result, _ = self.run_review({"original": data, "cache": data})
            self.assertIs(result["original_cache_byte_equality"], True)
            self.assertEqual(result["reason"], reason)
            self.assertEqual(result["status"], "held")
            self.assertIs(result["requests"]["original"]["historical_size_agrees"], False)

    def test_reader_exceptions_do_not_disclose_values_or_abort_later_inspections(self):
        malformed = workbook(
            additions={"xl/text.xml": b'<?xml version="1.0" encoding="not-real"?><x/>'}
        )
        result, calls = self.run_review({"original": malformed})
        self.assertEqual(calls[-1], "cache")
        self.assertEqual(result["requests"]["original"]["state"], "unexpected_source")
        self.assertEqual(result["requests"]["cache"]["state"], "observed")
        healthy = self.run_review()[0]["requests"]["original"]["inventory"]
        for error in [q.zlib.error, LookupError, EOFError]:
            err = io.StringIO()
            with (
                patch.object(q, "inventory", side_effect=[error("private fixture"), healthy]),
                contextlib.redirect_stderr(err),
            ):
                result, calls = self.run_review(cli=True)
            self.assertEqual(calls[-1], "cache")
            self.assertEqual(result["reason"], "workbook_structure_unresolved")
            self.assertEqual(result["requests"]["original"]["state"], "unexpected_source")
            self.assertEqual(result["requests"]["cache"]["state"], "observed")
            self.assertNotIn("private fixture", json.dumps(result) + err.getvalue())
