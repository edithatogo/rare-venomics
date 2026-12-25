"""Synthetic, bounded intake regressions without OCR weights or PDF utilities."""

from __future__ import annotations

import copy
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import document_intake as intake


class IntakeFixture(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="document-intake-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.serial = 0

    def source(self, filename="native.pdf", **changes):
        path = self.root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        content = intake.synthetic_pdf() if path.suffix.lower() == ".pdf" else b"invented,data\n"
        path.write_bytes(content)
        row = {
            "id": filename.replace(".", "-").replace("/", "-").lower(),
            "path": filename,
            "size_bytes": len(content),
            "sha256": intake.sha256(path),
            "eligibility": "synthetic",
            "rights_evidence": "Invented document for an executable regression.",
            "pages": [1],
            "reference_literals": ["SYN-001", "0.005", "mg/mL"],
        }
        row.update(changes)
        return row

    def manifest(self, rows=None, value=None, raw=None):
        path = self.root / "manifest.json"
        if raw is None:
            value = value if value is not None else {"schema_version": 1, "sources": rows}
            raw = json.dumps(value)
        path.write_text(raw, encoding="utf-8")
        return path, intake.sha256(path)

    def destination(self):
        self.serial += 1
        return self.root / f"result-{self.serial}"

    def qualify(self, rows, **kwargs):
        path, digest = self.manifest(rows)
        return intake.qualify(path, digest, self.destination(), **kwargs)

    @staticmethod
    def extraction(text="SYN-001 0.005 mg/mL"):
        return {
            "text": text,
            "regions": [],
            "tables": [],
            "adequacy": "requires_source_review",
        }


class ManifestTests(IntakeFixture):
    def test_exact_pinned_sources_and_page_budget_are_retained(self):
        rows = [
            self.source(pages=[1, 2, 3]),
            self.source("scan.png", eligibility="approved-public"),
            self.source("native.csv", reference_literals=[]),
        ]
        path, digest = self.manifest(rows)
        manifest, accepted = intake.load_manifest(path, digest)
        self.assertEqual(manifest["sources"], rows)
        self.assertEqual(accepted, rows)
        self.assertEqual(sum(len(row["pages"]) for row in accepted), 5)

    def test_manifest_pin_rejects_changes_before_source_processing(self):
        path, digest = self.manifest([self.source()])
        path.write_text(path.read_text() + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            intake.load_manifest(path, digest)
        for pin in ("0" * 64, "bad", "A" * 64):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                intake.load_manifest(path, pin)

    def test_source_pin_and_declared_size_are_both_required(self):
        original = self.source()
        for change in (
            {"sha256": "0" * 64},
            {"sha256": "bad"},
            {"sha256": 123},
            {"size_bytes": original["size_bytes"] + 1},
            {"size_bytes": 0},
            {"size_bytes": -1},
            {"size_bytes": True},
            {"size_bytes": 1.5},
            {"size_bytes": intake.MAX_BYTES + 1},
        ):
            with self.subTest(change=change):
                path, digest = self.manifest([dict(original, **change)])
                with self.assertRaises(ValueError):
                    intake.load_manifest(path, digest)
        source = self.root / original["path"]
        source.write_bytes(b"!" + source.read_bytes()[1:])
        path, digest = self.manifest([original])
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            intake.load_manifest(path, digest)

    def test_schema_and_source_inventory_are_strict(self):
        row = self.source()
        for value in (
            {},
            {"schema_version": 2, "sources": [row]},
            {"schema_version": True, "sources": [row]},
            {"schema_version": 1, "sources": [row], "extra": False},
            {"schema_version": 1, "sources": []},
            {"schema_version": 1, "sources": [row] * 6},
            {"schema_version": 1, "sources": {}},
            {"schema_version": 1, "sources": [None]},
            {"schema_version": 1, "sources": [dict(row, extra="not allowed")]},
            {"schema_version": 1, "sources": [{k: v for k, v in row.items() if k != "pages"}]},
            {"schema_version": 1, "sources": [row, row]},
        ):
            with self.subTest(value=value):
                path, digest = self.manifest(value=value)
                with self.assertRaises(ValueError):
                    intake.load_manifest(path, digest)

    def test_source_identifiers_rights_and_public_eligibility(self):
        row = self.source()
        invalid = {
            "id": ["", "Uppercase", "../outside", "a" * 61, 1],
            "eligibility": ["private", "unknown", None],
            "rights_evidence": ["", " \t ", "x" * 501, None],
        }
        for key, values in invalid.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    path, digest = self.manifest([dict(row, **{key: value})])
                    with self.assertRaises(ValueError):
                        intake.load_manifest(path, digest)

    def test_path_escape_url_unsupported_format_and_missing_files(self):
        row = self.source()
        for name in (
            "../outside.pdf",
            str(self.root / "native.pdf"),
            "https://example.invalid/input.pdf",
            "space name.pdf",
            "script.sh",
            "absent.pdf",
            None,
        ):
            with self.subTest(name=name):
                path, digest = self.manifest([dict(row, path=name)])
                with self.assertRaises((ValueError, OSError)):
                    intake.load_manifest(path, digest)

    def test_symlink_sources_parent_directories_and_manifest_are_rejected(self):
        row = self.source()
        (self.root / "alias.pdf").symlink_to(self.root / "native.pdf")
        nested = self.source("nested/source.pdf")
        (self.root / "alias-dir").symlink_to(self.root / "nested", target_is_directory=True)
        for source in (dict(row, path="alias.pdf"), dict(nested, path="alias-dir/source.pdf")):
            path, digest = self.manifest([source])
            with self.assertRaisesRegex(ValueError, "symlink"):
                intake.load_manifest(path, digest)
        path, digest = self.manifest([row])
        alias = self.root / "manifest-alias.json"
        alias.symlink_to(path)
        with self.assertRaises(ValueError):
            intake.load_manifest(alias, digest)
        (self.root / "directory.pdf").mkdir()
        path, digest = self.manifest([dict(row, path="directory.pdf")])
        with self.assertRaises(ValueError):
            intake.load_manifest(path, digest)

    def test_page_and_literal_constraints(self):
        row = self.source()
        invalid = {
            "pages": [None, [], [1] * 6, [0], [10001], [True], [1.0], [1, 1]],
            "reference_literals": [None, ["x"] * 101, [""], ["x" * 201], [1], ["x", "x"]],
        }
        for key, values in invalid.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    path, digest = self.manifest([dict(row, **{key: value})])
                    with self.assertRaises(ValueError):
                        intake.load_manifest(path, digest)
        path, digest = self.manifest([self.source("scan.png", pages=[2])])
        with self.assertRaisesRegex(ValueError, "one logical page"):
            intake.load_manifest(path, digest)
        rows = [dict(row, pages=[1, 2, 3]), self.source("second.pdf", pages=[1, 2, 3])]
        path, digest = self.manifest(rows)
        with self.assertRaisesRegex(ValueError, "page budget"):
            intake.load_manifest(path, digest)

    def test_duplicate_json_keys_nonfinite_numbers_and_nonobjects_are_rejected(self):
        for raw in (
            '{"schema_version":1,"schema_version":1,"sources":[]}',
            '{"outer":{"key":1,"key":2}}',
            '{"value":NaN}',
            '{"value":Infinity}',
            '{"value":-Infinity}',
            "[]",
            "null",
            "{",
        ):
            with self.subTest(raw=raw):
                path, _ = self.manifest(raw=raw)
                with self.assertRaises(ValueError):
                    intake.read_json(path)
        path, _ = self.manifest(raw=" " * (2 * 1024 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "bounded"):
            intake.read_json(path)

    def test_json_writer_roundtrip_rejects_nonfinite_values(self):
        path = self.root / "receipt.json"
        intake.write_json(path, {"text": "μg/mL", "score": None})
        self.assertEqual(intake.read_json(path), {"text": "μg/mL", "score": None})
        with self.assertRaises(ValueError):
            intake.write_json(path, {"score": float("nan")})


class LiteralMetricsTests(unittest.TestCase):
    def test_attached_signs_identifiers_and_unit_continuations_are_not_exact_literals(self):
        for observed, expected in (
            ("-0.005", "0.005"),
            ("+0.005", "0.005"),
            ("−12.50", "12.50"),
            ("0.005%", "0.005"),
            ("mg/mL/h", "mg/mL"),
            ("ng/mL/day", "ng/mL"),
            ("prefix-SYN-001", "SYN-001"),
            ("SYN-001-extra", "SYN-001"),
        ):
            with self.subTest(observed=observed):
                self.assertEqual(intake.literal_metrics(observed, [expected])["matched"], 0)
        self.assertEqual(intake.literal_metrics("(0.005); mg/mL", ["0.005", "mg/mL"])["matched"], 2)

    def test_exact_literals_keep_decimal_precision_case_and_units(self):
        expected = ["SYN-001", "0.005", "12.50", "mg/mL", "μg/mL"]
        result = intake.literal_metrics("SYN-001 0.0050 12.5 mg/ml ug/mL", expected)
        self.assertEqual(result["matched"], 1)
        self.assertEqual(result["missing"], ["0.005", "12.50", "mg/mL", "μg/mL"])
        self.assertEqual(result["expected"], 5)
        self.assertFalse(result["table_relationships_scored"])
        self.assertFalse(result["scientific_accuracy_qualified"])

    def test_substrings_do_not_count_as_exact_identifiers_or_values(self):
        result = intake.literal_metrics(
            "XSYN-001 SYN-0012 10.005 0.0050 mg/mL2", ["SYN-001", "0.005", "mg/mL"]
        )
        self.assertEqual(result["matched"], 0)
        self.assertEqual(result["missing"], ["SYN-001", "0.005", "mg/mL"])

    def test_literal_presence_has_no_table_association_or_occurrence_count(self):
        expected = ["SYN-001", "0.005", "mg/mL"]
        result = intake.literal_metrics("mg/mL\nSYN-001 SYN-001\n0.005", expected)
        self.assertEqual(result["matched"], 3)
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["metric"], "exact_literal_presence")
        self.assertIsNone(intake.literal_metrics("some unscored text", []))


class NativeExtractionTests(IntakeFixture):
    @staticmethod
    def word(text="SYN-001", **changes):
        attributes = {"xMin": "10", "yMin": "20", "xMax": "30", "yMax": "40"}
        attributes.update(changes)
        rendered = " ".join(f'{key}="{value}"' for key, value in attributes.items())
        return f"<word {rendered}>{text}</word>"

    @staticmethod
    def xml(words="", width="100", height="200"):
        return (
            '<html xmlns="http://www.w3.org/1999/xhtml"><body><doc>'
            f'<page width="{width}" height="{height}"><flow><block><line>'
            f"{words}</line></block></flow></page></doc></body></html>"
        )

    def test_xml_preserves_reading_order_and_normalized_page_provenance(self):
        words = (
            self.word() + "<note>ignored</note>" + self.word("<b>mg</b>/mL", xMin="40", xMax="60")
        )
        content = self.xml(words).replace(
            "</line>", "</line><line>" + self.word("0.005") + "</line>", 1
        )
        result = intake.parse_native(content, 7)
        self.assertEqual(result["text"], "SYN-001 mg/mL\n0.005")
        self.assertEqual(result["regions"][0]["bbox"], [0.1, 0.1, 0.3, 0.2])
        self.assertEqual([region["page"] for region in result["regions"]], [7, 7, 7])
        self.assertEqual(result["regions"][0]["coordinate_system"], "normalized-top-left")
        self.assertEqual(result["tables"], [])
        self.assertEqual(result["adequacy"], "requires_source_review")

    def test_empty_native_text_remains_available_for_ocr_routing(self):
        result = intake.parse_native(self.xml(), 1)
        self.assertEqual(result["text"], "")
        self.assertEqual(result["regions"], [])

    def test_native_xml_rejects_entities_malformed_xml_and_wrong_page_count(self):
        valid = self.xml(self.word())
        for content in (
            "<html/>",
            valid.replace("</doc>", '<page width="100" height="200"/></doc>'),
            "<unclosed>",
            "<!DOCTYPE x [<!ENTITY e 'value'>]>" + valid,
        ):
            with self.subTest(content=content), self.assertRaises((ValueError, ET.ParseError)):
                intake.parse_native(content, 1)

    def test_native_xml_rejects_invalid_dimensions_and_missing_attributes(self):
        for width, height in (("0", "200"), ("-1", "200"), ("nan", "200"), ("100", "inf")):
            with self.subTest(width=width, height=height), self.assertRaises(ValueError):
                intake.parse_native(self.xml(self.word(), width, height), 1)
        with self.assertRaises(KeyError):
            intake.parse_native(self.xml(self.word()).replace(' width="100"', ""), 1)
        with self.assertRaises(KeyError):
            intake.parse_native(self.xml(self.word()).replace(' xMin="10"', ""), 1)

    def test_native_xml_rejects_out_of_bounds_nonfinite_and_reversed_words(self):
        for changes in (
            {"xMin": "-1"},
            {"xMax": "101"},
            {"yMax": "201"},
            {"xMin": "nan"},
            {"yMin": "inf"},
            {"xMin": "31"},
            {"yMin": "41"},
            {"xMin": "not-a-number"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                intake.parse_native(self.xml(self.word(**changes)), 1)

    def test_native_wrapper_preserves_selected_page_and_reduces_execution_metadata(self):
        source = self.root / self.source()["path"]

        def extraction(argv, directory, outputs=(), timeout=45):
            self.assertEqual(argv[0], "pdftotext")
            self.assertEqual(argv[argv.index("-f") + 1], "7")
            self.assertEqual(argv[argv.index("-l") + 1], "7")
            self.assertEqual(argv[-2], str(source))
            self.assertEqual(timeout, 45)
            outputs[0].write_text(self.xml(self.word()), encoding="utf-8")
            return {
                "exit_code": 0,
                "reason": "complete",
                "elapsed_seconds": 0.1,
                "stdout": "raw tool output",
                "stderr": "raw diagnostics",
            }

        with mock.patch.object(intake, "execute", side_effect=extraction):
            result = intake.native_page(source, 7, self.root)
        self.assertEqual(result["regions"][0]["page"], 7)
        self.assertEqual(
            result["execution"], {"exit_code": 0, "reason": "complete", "elapsed_seconds": 0.1}
        )

    def test_render_wrapper_bounds_resolution_and_one_selected_page(self):
        source = self.root / self.source()["path"]

        def rendering(argv, directory, outputs=(), timeout=45):
            self.assertEqual(argv[0], "pdftoppm")
            self.assertEqual(argv[argv.index("-f") + 1], "3")
            self.assertEqual(argv[argv.index("-l") + 1], "3")
            self.assertEqual(argv[argv.index("-scale-to") + 1], "1024")
            self.assertIn("-singlefile", argv)
            self.assertEqual(argv[-2], str(source))
            self.assertEqual(outputs, (directory / "raster.png",))
            outputs[0].write_bytes(b"synthetic raster")
            return {"exit_code": 0, "reason": "complete"}

        with mock.patch.object(intake, "execute", side_effect=rendering):
            output = intake.render_page(source, 3, self.root)
        self.assertEqual(output.read_bytes(), b"synthetic raster")


class ModelReceiptTests(IntakeFixture):
    def valid_result(self):
        return {
            "schema_version": 1,
            "backend": "docling",
            "status": "complete",
            "truncated": False,
            "metrics": {"truncated": False},
            "model_identity": {"input_sha256": self.source("scan.png")["sha256"]},
            "text": "SYN-001 0.005 mg/mL",
            "regions": [
                {
                    "page": 1,
                    "text": "SYN-001",
                    "bbox": [0.1, 0.2, 0.3, 0.4],
                    "coordinate_system": "normalized_top_left",
                }
            ],
            "tables": [],
        }

    @staticmethod
    def valid_table():
        return {
            "page": 1,
            "bbox": [0.1, 0.2, 0.7, 0.8],
            "coordinate_system": "normalized_top_left",
            "num_rows": 2,
            "num_cols": 2,
            "cells": [
                {
                    "start_row": 0,
                    "end_row": 2,
                    "row_span": 2,
                    "start_col": 0,
                    "end_col": 2,
                    "col_span": 2,
                    "text": "SYN-001",
                    "row_header": False,
                    "column_header": True,
                }
            ],
        }

    def run_model(self, value):
        source = self.root / self.source("scan.png")["path"]

        def model_execution(argv, directory, outputs=(), timeout=45):
            self.assertEqual(argv[0], str(self.root / "runtime-python"))
            self.assertEqual(argv[argv.index("--backend") + 1], "docling")
            self.assertEqual(argv[argv.index("--input") + 1], str(source))
            self.assertEqual(timeout, 600)
            outputs[0].write_text(json.dumps(value), encoding="utf-8")
            return {
                "exit_code": 0,
                "reason": "complete",
                "elapsed_seconds": 0.2,
                "stdout": "raw output",
                "stderr": "raw diagnostics",
            }

        with mock.patch.object(intake, "execute", side_effect=model_execution):
            return intake.model_page(
                source, "docling", self.root / "runtime-python", self.root / "cache", self.root, 4
            )

    def test_model_receipt_binds_input_hash_and_original_selected_page(self):
        result = self.run_model(self.valid_result())
        self.assertEqual(result["regions"][0]["page"], 4)
        self.assertEqual(result["input_sha256"], intake.sha256(self.root / "scan.png"))
        self.assertEqual(result["adequacy"], "requires_source_review")
        self.assertNotIn("stdout", result["execution"])
        self.assertNotIn("stderr", result["execution"])

    def test_model_receipt_rejects_wrong_identity_failure_and_truncation(self):
        for change in (
            {"schema_version": 2},
            {"schema_version": True},
            {"backend": "paddle"},
            {"text": None},
            {"regions": {}},
            {"regions": ["invalid"]},
            {"regions": [{"page": 2}]},
            {"regions": [{"page": True}]},
            {"regions": [{}]},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_model(dict(self.valid_result(), **change))

    def test_failed_or_truncated_model_receipts_preserve_backend_evidence(self):
        for change in (
            {"status": "failed"},
            {"truncated": True},
            {"metrics": {"truncated": True}},
        ):
            with self.subTest(change=change), self.assertRaises(intake.ExecutionError) as raised:
                self.run_model(dict(self.valid_result(), **change))
            self.assertIn("backend_result", raised.exception.detail)
            self.assertEqual(raised.exception.detail["backend_result"]["backend"], "docling")

    def test_ocr_page_identity_requires_an_integer_even_with_valid_regions(self):
        for page in (True, 1.0, 0, 2):
            value = self.valid_result()
            value["regions"][0]["page"] = page
            with self.subTest(page=page), self.assertRaises(ValueError):
                self.run_model(value)

    def test_nonzero_backend_retains_a_written_failure_receipt(self):
        source = self.root / self.source("scan.png")["path"]
        backend_result = dict(self.valid_result(), status="failed")
        failure = intake.ExecutionError(
            {"reason": "nonzero_exit", "exit_code": 7, "elapsed_seconds": 0.1}
        )

        def failed_model(argv, directory, outputs=(), timeout=45):
            outputs[0].write_text(json.dumps(backend_result), encoding="utf-8")
            raise failure

        with (
            mock.patch.object(intake, "execute", side_effect=failed_model),
            self.assertRaises(intake.ExecutionError) as raised,
        ):
            intake.model_page(
                source, "docling", self.root / "runtime", self.root / "cache", self.root, 1
            )
        self.assertEqual(raised.exception.detail["backend_result"], backend_result)
        self.assertEqual(raised.exception.detail["exit_code"], 7)

    def test_model_receipt_rejects_nonfinite_or_out_of_bounds_coordinates(self):
        for box in (
            [float("nan"), 0.2, 0.3, 0.4],
            [-0.1, 0.2, 0.3, 0.4],
            [0.1, 0.2, 1.1, 0.4],
            [0.7, 0.2, 0.3, 0.4],
            [0.1, 0.9, 0.3, 0.4],
            [0.1, 0.2, 0.3],
            [True, 0.2, 0.3, 0.4],
        ):
            value = copy.deepcopy(self.valid_result())
            value["regions"][0]["bbox"] = box
            with self.subTest(box=box), self.assertRaises(ValueError):
                self.run_model(value)

    def test_model_process_failure_keeps_its_original_execution_receipt(self):
        source = self.root / self.source("scan.png")["path"]
        failure = intake.ExecutionError(
            {"reason": "timeout", "exit_code": -9, "elapsed_seconds": 600.0}
        )
        with (
            mock.patch.object(intake, "execute", side_effect=failure),
            self.assertRaises(intake.ExecutionError) as raised,
        ):
            intake.model_page(
                source, "paddle", self.root / "runtime", self.root / "cache", self.root, 1
            )
        self.assertIs(raised.exception, failure)

    def test_table_page_mapping_and_malformed_table_receipts(self):
        table = self.valid_table()
        result = self.run_model(dict(self.valid_result(), tables=[table]))
        self.assertEqual(result["tables"][0]["page"], 4)
        self.assertNotIn("text", result["tables"][0])
        for change in (
            {"tables": {}},
            {"tables": [None]},
            {"tables": [dict(table, page=True)]},
            {"tables": [dict(table, page=2)]},
            {"metrics": []},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_model(dict(self.valid_result(), **change))

    def test_complete_result_requires_input_identity_and_explicit_truncation_evidence(self):
        for change in (
            {"model_identity": None},
            {"model_identity": {}},
            {"model_identity": {"input_sha256": "0" * 64}},
            {"metrics": {}},
            {"metrics": {"truncated": None}},
            {"metrics": {"truncated": 0}},
            {"metrics": {"truncated": "false"}},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_model(dict(self.valid_result(), **change))
        for missing in ("model_identity", "metrics"):
            result = self.valid_result()
            del result[missing]
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                self.run_model(result)

    def test_table_dimensions_and_cell_inventory_are_required_and_bounded(self):
        for key in ("num_rows", "num_cols"):
            for dimension in (None, True, 1.0, 0, -1, 10001):
                with self.subTest(key=key, dimension=dimension), self.assertRaises(ValueError):
                    intake.validate_table(dict(self.valid_table(), **{key: dimension}))
        for cells in (None, {}, [], [None], ["invalid"]):
            with self.subTest(cells=cells), self.assertRaises(ValueError):
                intake.validate_table(dict(self.valid_table(), cells=cells))
        table = self.valid_table()
        table["num_rows"] = table["num_cols"] = 10000
        intake.validate_table(table)

    def test_table_cell_spans_header_types_text_and_optional_geometry(self):
        table = self.valid_table()
        cell = table["cells"][0]
        for axis in ("row", "col"):
            for change in (
                {f"start_{axis}": True},
                {f"end_{axis}": 2.0},
                {f"{axis}_span": None},
                {f"start_{axis}": -1},
                {f"start_{axis}": 2},
                {f"end_{axis}": 3},
                {f"{axis}_span": 1},
            ):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    intake.validate_table(dict(table, cells=[dict(cell, **change)]))
        for change in (
            {"text": None},
            {"row_header": 0},
            {"column_header": "true"},
            {"bbox": [0, 0, 1, 1]},
            {"bbox": [0, 0, 2, 1], "coordinate_system": "normalized_top_left"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                intake.validate_table(dict(table, cells=[dict(cell, **change)]))
        positioned = dict(cell, bbox=[0.1, 0.2, 0.7, 0.8], coordinate_system="normalized_top_left")
        intake.validate_table(dict(table, cells=[positioned]))
        intake.validate_table(dict(table, cells=[dict(cell, bbox=None)]))

    def test_region_text_and_coordinate_system_must_be_explicit(self):
        region = self.valid_result()["regions"][0]
        for change in (
            {"text": None},
            {"coordinate_system": "pixels"},
            {"bbox": None},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                intake.validate_region(dict(region, **change))

    def test_nonzero_backend_with_malformed_json_keeps_the_failure_state(self):
        source = self.root / self.source("scan.png")["path"]
        failure = intake.ExecutionError(
            {"reason": "nonzero_exit", "exit_code": 9, "elapsed_seconds": 0.1}
        )

        def failed_model(argv, directory, outputs=(), timeout=45):
            outputs[0].write_text("{", encoding="utf-8")
            raise failure

        with (
            mock.patch.object(intake, "execute", side_effect=failed_model),
            self.assertRaises(intake.ExecutionError) as raised,
        ):
            intake.model_page(
                source, "docling", self.root / "runtime", self.root / "cache", self.root, 1
            )
        self.assertTrue(raised.exception.detail["backend_result_invalid"])
        self.assertEqual(raised.exception.detail["exit_code"], 9)


class RoutingTests(IntakeFixture):
    def test_native_pdf_scan_and_structured_file_have_distinct_receipts(self):
        rows = [self.source(), self.source("scan.png"), self.source("native.csv")]
        path, digest = self.manifest(rows)
        output = self.destination()
        with (
            mock.patch.object(intake, "native_page", return_value=self.extraction()),
            mock.patch.object(intake, "model_page") as model,
        ):
            result = intake.qualify(path, digest, output)
        model.assert_not_called()
        self.assertEqual(result, intake.read_json(output / "receipt.json"))
        self.assertEqual(result["status"], "completed_with_abstention")
        self.assertEqual(result["abstained_pages"], 1)
        self.assertEqual(result["failed_sources"], 0)
        self.assertFalse(result["scientific_qualification"])
        self.assertEqual(result["issue_actions"], [])
        pdf, scan, table = result["sources"]
        self.assertEqual(pdf["pages"][0]["status"], "native_extracted")
        self.assertEqual(pdf["pages"][0]["literal_metrics"]["matched"], 3)
        self.assertEqual(pdf["pages"][0]["routing_signals"], ["source_review_required"])
        self.assertEqual(scan["pages"][0]["status"], "ocr_required")
        self.assertNotIn("extraction", scan["pages"][0])
        self.assertEqual(table["status"], "native_handler")
        self.assertEqual(table["pages"], [])
        self.assertEqual(table["routing_signals"], ["use_existing_native_reader"])

    def test_native_text_has_priority_even_when_ocr_was_selected(self):
        with (
            mock.patch.object(intake, "native_page", return_value=self.extraction()),
            mock.patch.object(intake, "render_page") as render,
            mock.patch.object(intake, "model_page") as model,
        ):
            result = self.qualify(
                [self.source()],
                backend="docling",
                runtime_python=self.root / "runtime",
                cache=self.root / "cache",
            )
        render.assert_not_called()
        model.assert_not_called()
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["sources"][0]["pages"][0]["status"], "native_extracted")

    def test_blank_pdf_and_png_use_ocr_with_original_page_numbers(self):
        rows = [self.source(pages=[4]), self.source("scan.png")]
        raster = self.root / "render.png"
        raster.write_bytes(b"synthetic raster")

        def render_snapshot(source, page, work):
            self.assertNotEqual(source, self.root / "native.pdf")
            self.assertEqual(source.read_bytes(), (self.root / "native.pdf").read_bytes())
            self.assertEqual(page, 4)
            return raster

        def recognize_snapshot(source, backend, runtime, cache, work, page, tesseract_psm=3):
            if page == 1:
                self.assertNotEqual(source, self.root / "scan.png")
                self.assertEqual(source.read_bytes(), (self.root / "scan.png").read_bytes())
            return self.extraction()

        with (
            mock.patch.object(intake, "native_page", return_value=self.extraction(" \n")),
            mock.patch.object(intake, "render_page", side_effect=render_snapshot) as render,
            mock.patch.object(intake, "model_page", side_effect=recognize_snapshot) as model,
        ):
            result = self.qualify(
                rows,
                backend="paddle",
                runtime_python=self.root / "runtime",
                cache=self.root / "cache",
            )
        self.assertEqual(render.call_count, 1)
        self.assertEqual(render.call_args.args[1], 4)
        self.assertEqual(model.call_count, 2)
        self.assertEqual(model.call_args_list[0].args[0], raster)
        self.assertEqual(model.call_args_list[0].args[5], 4)
        self.assertEqual(model.call_args_list[1].args[5], 1)
        self.assertEqual(model.call_args_list[0].args[-1], 3)
        self.assertEqual(model.call_args_list[1].args[-1], 3)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(
            [row["pages"][0]["status"] for row in result["sources"]],
            ["ocr_extracted", "ocr_extracted"],
        )

    def test_all_supported_structured_formats_skip_ocr(self):
        rows = [self.source("input" + suffix) for suffix in sorted(intake.STRUCTURED)]
        with (
            mock.patch.object(intake, "native_page") as native,
            mock.patch.object(intake, "model_page") as model,
        ):
            result = self.qualify(rows)
        native.assert_not_called()
        model.assert_not_called()
        self.assertEqual(result["status"], "complete")
        self.assertTrue(all(row["status"] == "native_handler" for row in result["sources"]))

    def test_errors_are_retained_per_page_and_do_not_erase_later_success(self):
        errors = [
            intake.ExecutionError({"reason": "timeout", "exit_code": -9, "elapsed_seconds": 45.1}),
            FileNotFoundError("native parser unavailable"),
            ValueError("invalid selected page"),
            KeyError("width"),
            ET.ParseError("malformed native output"),
        ]
        row = self.source(pages=[1, 2])
        for error in errors:
            with (
                self.subTest(error=type(error).__name__),
                mock.patch.object(intake, "native_page", side_effect=[error, self.extraction()]),
            ):
                result = self.qualify([row])
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["failed_sources"], 1)
            first, second = result["sources"][0]["pages"]
            self.assertEqual(first["error_type"], type(error).__name__)
            self.assertEqual(second["status"], "native_extracted")
            if isinstance(error, intake.ExecutionError):
                self.assertEqual(first["failure"], error.detail)
            else:
                self.assertIsInstance(first["failure"], str)

    def test_failure_status_takes_precedence_over_another_pages_abstention(self):
        rows = [self.source(), self.source("scan.png")]
        with mock.patch.object(intake, "native_page", side_effect=ValueError("bad PDF")):
            result = self.qualify(rows)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failed_sources"], 1)
        self.assertEqual(result["abstained_pages"], 1)

    def test_unscored_extraction_remains_explicitly_unscored(self):
        with mock.patch.object(intake, "native_page", return_value=self.extraction()):
            result = self.qualify([self.source(reference_literals=[])])
        self.assertIsNone(result["sources"][0]["pages"][0]["literal_metrics"])

    def test_invalid_backend_missing_runtime_and_output_reuse_fail_before_execution(self):
        row = self.source()
        path, digest = self.manifest([row])
        output = self.destination()
        for backend, runtime, cache in (
            ("unknown", None, None),
            ("docling", None, None),
            ("paddle", self.root / "runtime", None),
            ("paddle", None, self.root / "cache"),
        ):
            with self.subTest(backend=backend), self.assertRaises(ValueError):
                intake.qualify(path, digest, output, backend, runtime, cache)
            self.assertFalse(output.exists())
        output.mkdir()
        marker = output / "receipt.json"
        marker.write_text("existing evidence", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            intake.qualify(path, digest, output)
        self.assertEqual(marker.read_text(), "existing evidence")


class SubprocessTests(IntakeFixture):
    def test_arguments_are_literal_and_no_shell_is_used(self):
        arguments = ["$(unexpanded)", "semi;colon", "a value with spaces"]
        result = intake.execute(
            [sys.executable, "-c", "import json,sys; print(json.dumps(sys.argv[1:]))", *arguments],
            self.root,
        )
        self.assertEqual(json.loads(result["stdout"]), arguments)
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["reason"], "complete")
        self.assertGreaterEqual(result["elapsed_seconds"], 0)

    def test_nonzero_exit_is_not_returned_as_a_successful_extraction(self):
        with self.assertRaises(intake.ExecutionError) as raised:
            intake.execute(
                [
                    sys.executable,
                    "-c",
                    "import sys; print('started'); print('backend failed', file=sys.stderr); "
                    "raise SystemExit(7)",
                ],
                self.root,
            )
        detail = raised.exception.detail
        self.assertEqual(detail["exit_code"], 7)
        self.assertEqual(detail["reason"], "nonzero_exit")
        self.assertEqual(detail["stdout"], "started\n")
        self.assertEqual(detail["stderr"], "backend failed\n")
        self.assertFalse(detail["stdout_truncated"])
        self.assertFalse(detail["stderr_truncated"])

    def test_timeout_terminates_and_records_the_process(self):
        with self.assertRaises(intake.ExecutionError) as raised:
            intake.execute(
                [sys.executable, "-c", "import time; time.sleep(10)"], self.root, timeout=0.1
            )
        self.assertEqual(raised.exception.detail["reason"], "timeout")
        self.assertNotEqual(raised.exception.detail["exit_code"], 0)
        self.assertIn("stdout", raised.exception.detail)
        self.assertIn("stderr", raised.exception.detail)

    def test_stdout_limit_is_enforced_while_a_child_is_still_running(self):
        code = "import sys,time; sys.stdout.write('x'*4096); sys.stdout.flush(); time.sleep(10)"
        with (
            mock.patch.object(intake, "MAX_OUTPUT", 128),
            self.assertRaises(intake.ExecutionError) as raised,
        ):
            intake.execute([sys.executable, "-c", code], self.root, timeout=5)
        self.assertEqual(raised.exception.detail["reason"], "output_limit")
        self.assertEqual(raised.exception.detail["stdout"], "x" * 128)
        self.assertTrue(raised.exception.detail["stdout_truncated"])
        self.assertFalse(raised.exception.detail["stderr_truncated"])

    def test_failed_native_and_ocr_diagnostics_survive_in_receipt(self):
        execute = intake.execute

        def failed_child(argv, directory, outputs=(), timeout=45):
            return execute(
                [
                    sys.executable,
                    "-c",
                    "import os; os.write(1,b'begin'); os.write(2,b'failed\\xff'); "
                    "raise SystemExit(7)",
                ],
                directory,
                outputs,
                timeout,
            )

        for filename, backend in (("native.pdf", "native"), ("scan.png", "docling")):
            with (
                self.subTest(backend=backend),
                mock.patch.object(intake, "execute", side_effect=failed_child),
            ):
                row = self.source(filename)
                path, digest = self.manifest([row])
                destination = self.destination()
                intake.qualify(path, digest, destination, backend, Path(sys.executable), self.root)
                receipt = intake.read_json(destination / "receipt.json")
                failure = receipt["sources"][0]["pages"][0]["failure"]
                self.assertEqual(receipt["status"], "failed")
                self.assertEqual(failure["stdout"], "begin")
                self.assertEqual(failure["stderr"], "failed\ufffd")
                self.assertEqual(failure["exit_code"], 7)
                self.assertFalse(failure["stderr_truncated"])

    def test_generated_file_limit_is_enforced_even_on_a_fast_successful_exit(self):
        output = self.root / "generated.json"
        code = "from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(b'x'*4096)"
        with (
            mock.patch.object(intake, "MAX_OUTPUT", 128),
            self.assertRaises(intake.ExecutionError) as raised,
        ):
            intake.execute(
                [sys.executable, "-c", code, str(output)], self.root, (output,), timeout=5
            )
        self.assertEqual(raised.exception.detail["reason"], "output_limit")
        self.assertGreater(output.stat().st_size, 128)

    def test_missing_tool_and_non_utf8_diagnostics_remain_observable(self):
        with self.assertRaises(FileNotFoundError):
            intake.execute([str(self.root / "absent-executable")], self.root)
        result = intake.execute(
            [sys.executable, "-c", "import os; os.write(1,b'\\xff'); os.write(2,b'notice')"],
            self.root,
        )
        self.assertEqual(result["stdout"], "\ufffd")
        self.assertEqual(result["stderr"], "notice")


class FixtureAndCliTests(IntakeFixture):
    @staticmethod
    def mock_raster(source, page, work):
        raster = work / "raster.png"
        raster.write_bytes(b"synthetic-raster-control")
        return raster

    @staticmethod
    def invoke(argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = intake.main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def arguments(self, manifest, digest, output):
        return [
            "qualify",
            "--manifest",
            str(manifest),
            "--manifest-sha256",
            digest,
            "--output-dir",
            str(output),
        ]

    def test_synthetic_pdf_is_deterministic_and_its_xref_points_to_real_objects(self):
        pdf = intake.synthetic_pdf()
        self.assertEqual(pdf, intake.synthetic_pdf())
        self.assertTrue(pdf.startswith(b"%PDF-1.4\n"))
        self.assertTrue(pdf.endswith(b"%%EOF\n"))
        for literal in intake.LITERALS:
            self.assertIn(literal.encode("ascii"), pdf)
        xref = int(pdf.rsplit(b"startxref\n", 1)[1].splitlines()[0])
        self.assertEqual(pdf[xref : xref + 4], b"xref")
        entries = pdf[xref:].splitlines()[3:8]
        self.assertEqual(len(entries), 5)
        for index, line in enumerate(entries, 1):
            offset = int(line[:10])
            self.assertTrue(pdf[offset:].startswith(f"{index} 0 obj\n".encode()))

    def test_fixture_contains_pinned_invented_controls_without_model_requirements(self):
        destination = self.destination()
        with mock.patch.object(intake, "render_page", side_effect=self.mock_raster):
            result = intake.fixture(destination)
        path = Path(result["manifest_path"])
        _, rows = intake.load_manifest(path, result["sha256"])
        self.assertEqual([row["path"] for row in rows], ["native.pdf", "scan.png", "native.csv"])
        self.assertTrue(all(row["eligibility"] == "synthetic" for row in rows))
        self.assertEqual(rows[-1]["reference_literals"], [])
        self.assertEqual((destination / "scan.png").read_bytes(), b"synthetic-raster-control")
        with self.assertRaises(FileExistsError):
            intake.fixture(destination)

    def test_fixture_cli_prints_the_actual_manifest_pin(self):
        destination = self.destination()
        with mock.patch.object(intake, "render_page", side_effect=self.mock_raster):
            code, stdout, stderr = self.invoke(["fixture", "--output-dir", str(destination)])
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        value = json.loads(stdout)
        self.assertEqual(value["sha256"], intake.sha256(Path(value["manifest_path"])))

    def test_cli_success_abstention_and_failure_have_distinct_statuses(self):
        for filename, error, expected_code, expected_status in (
            ("native.csv", None, 0, "complete"),
            ("scan.png", None, 0, "completed_with_abstention"),
            ("native.pdf", ValueError("invalid document"), 1, "failed"),
        ):
            with self.subTest(filename=filename):
                path, digest = self.manifest([self.source(filename)])
                with mock.patch.object(intake, "native_page", side_effect=error):
                    code, stdout, stderr = self.invoke(
                        self.arguments(path, digest, self.destination())
                    )
                self.assertEqual(code, expected_code)
                self.assertEqual(json.loads(stdout)["status"], expected_status)
                self.assertEqual(stderr, "")

    def test_cli_optional_runtime_arguments_reach_the_ocr_adapter(self):
        path, digest = self.manifest([self.source("scan.png")])
        arguments = self.arguments(path, digest, self.destination()) + [
            "--backend",
            "paddle",
            "--runtime-python",
            str(self.root / "runtime"),
            "--cache-dir",
            str(self.root / "cache"),
        ]
        with mock.patch.object(intake, "model_page", return_value=self.extraction()) as model:
            code, stdout, stderr = self.invoke(arguments)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout)["status"], "complete")
        self.assertEqual(stderr, "")
        self.assertEqual(
            model.call_args.args[1:4], ("paddle", self.root / "runtime", self.root / "cache")
        )

    def test_cli_reports_pin_and_runtime_errors_without_creating_a_success_receipt(self):
        path, digest = self.manifest([self.source()])
        for arguments in (
            self.arguments(path, "0" * 64, self.destination()),
            self.arguments(path, digest, self.destination()) + ["--backend", "docling"],
        ):
            with self.subTest(arguments=arguments):
                code, stdout, stderr = self.invoke(arguments)
                self.assertEqual(code, 1)
                self.assertEqual(stdout, "")
                self.assertIn("Document intake failed:", stderr)

    def test_cli_does_not_resolve_away_a_manifest_symlink(self):
        path, digest = self.manifest([self.source("native.csv")])
        alias = self.root / "alias-manifest.json"
        alias.symlink_to(path)
        output = self.destination()
        code, stdout, stderr = self.invoke(self.arguments(alias, digest, output))
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertIn("Document intake failed:", stderr)
        self.assertFalse(output.exists())

    def test_cli_reports_fixture_process_and_filesystem_errors(self):
        for error in (
            OSError("filesystem unavailable"),
            intake.ExecutionError({"reason": "timeout", "exit_code": -9}),
        ):
            with (
                self.subTest(error=type(error).__name__),
                mock.patch.object(intake, "fixture", side_effect=error),
            ):
                code, stdout, stderr = self.invoke(
                    ["fixture", "--output-dir", str(self.destination())]
                )
            self.assertEqual(code, 1)
            self.assertEqual(stdout, "")
            self.assertIn("Document intake failed:", stderr)

    def test_cli_requires_a_known_command_and_mandatory_arguments(self):
        for arguments in ([], ["unknown"], ["qualify"]):
            with (
                self.subTest(arguments=arguments),
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as raised,
            ):
                intake.main(arguments)
            self.assertEqual(raised.exception.code, 2)


class SyntheticAcceptanceTests(IntakeFixture):
    """Receipt acceptance regressions; mocked extraction is never neural execution."""

    @staticmethod
    def table():
        rows = [
            ["Specimen", "Abundance", "Unit"],
            ["SYN-001", "0.005", "mg/mL"],
            ["SYN-002", "12.50", "ng/mL"],
        ]
        return {
            "page": 1,
            "bbox": [0, 0, 1, 1],
            "coordinate_system": "normalized_top_left",
            "num_rows": 3,
            "num_cols": 3,
            "cells": [
                {
                    "text": text,
                    "start_row": row,
                    "end_row": row + 1,
                    "start_col": column,
                    "end_col": column + 1,
                    "row_span": 1,
                    "col_span": 1,
                    "bbox": None,
                    "coordinate_system": "normalized_top_left",
                    "column_header": row == 0,
                    "row_header": False,
                }
                for row, values in enumerate(rows)
                for column, text in enumerate(values)
            ],
        }

    def attempt(self, backend="native", text=None, tables=None, tesseract_psm=3):
        """Use the real intake envelope with an explicitly synthetic model double."""
        with mock.patch.object(intake, "render_page", side_effect=FixtureAndCliTests.mock_raster):
            fixture = intake.fixture(self.destination())
        manifest = Path(fixture["manifest_path"])
        native = self.extraction(" ".join(intake.LITERALS))
        native["execution"] = {
            "exit_code": 0,
            "reason": "complete",
            "elapsed_seconds": 0.01,
        }

        def fake_model(source, selected_backend, *_args, **_kwargs):
            input_hash = intake.sha256(source)
            identity = {"input_sha256": input_hash}
            if selected_backend == "docling":
                dpi = 400 if tesseract_psm == 11 else 216
                identity["ocr"] = {
                    "psm": tesseract_psm,
                    "mode": "full_page",
                    "scale": dpi / 72,
                    "embed_render_dpi": True,
                    "render_dpi": dpi,
                }
            return {
                "schema_version": 1,
                "backend": selected_backend,
                "status": "complete",
                "text": " ".join(intake.LITERALS) if text is None else text,
                "regions": [],
                "tables": (
                    ([self.table()] if selected_backend == "docling" else [])
                    if tables is None
                    else tables
                ),
                "model_identity": identity,
                "input_sha256": input_hash,
                "error": None,
                "metrics": {
                    "truncated": False,
                    "tokens": None,
                    "elapsed_seconds": 0.02,
                    "peak_rss_kib": 100,
                },
                "execution": {"exit_code": 0, "reason": "complete", "elapsed_seconds": 0.03},
                "adequacy": "requires_source_review",
            }

        output = self.destination()
        with (
            mock.patch.object(intake, "native_page", return_value=native),
            mock.patch.object(intake, "model_page", side_effect=fake_model),
        ):
            intake.qualify(
                manifest,
                fixture["sha256"],
                output,
                backend,
                Path(sys.executable),
                self.root / "unused-model-cache",
                tesseract_psm=tesseract_psm,
            )
        return manifest, fixture["sha256"], output / "receipt.json"

    def evaluate(self, attempt, backend="native", tesseract_psm=3, output=None):
        manifest, manifest_sha, receipt = attempt
        return intake.evaluate_synthetic(
            manifest,
            manifest_sha,
            receipt,
            intake.sha256(receipt),
            self.destination().with_suffix(".json") if output is None else output,
            backend,
            tesseract_psm,
        )

    @staticmethod
    def alter(attempt, change):
        receipt = attempt[2]
        value = intake.read_json(receipt)
        change(value)
        intake.write_json(receipt, value)

    @staticmethod
    def raster(value):
        return next(
            source["pages"][0]
            for source in value["sources"]
            if source["source"]["id"] == "scan-png"
        )

    def assert_failed_quality(self, result):
        self.assertEqual(result["status"], "failed")
        self.assertIs(result["accepted"], False)
        self.assertTrue(result["failed_checks"])
        self.assertTrue(any(check["passed"] is False for check in result["checks"]))
        self.assertIs(result["scientific_qualification"], False)
        self.assertEqual(result["issue_actions"], [])

    def test_native_abstention_and_optional_model_acceptance_are_separate(self):
        for backend, psm in (("native", 3), ("docling", 3), ("docling", 11), ("paddle", 3)):
            with self.subTest(backend=backend, psm=psm):
                attempt = self.attempt(backend, tesseract_psm=psm)
                output = self.destination().with_suffix(".json")
                result = self.evaluate(attempt, backend, psm, output)
                self.assertEqual(result, intake.read_json(output))
                self.assertEqual(result["schema_version"], 1)
                self.assertEqual(result["purpose"], "document-intake-synthetic-acceptance")
                self.assertEqual(result["status"], "passed")
                self.assertIs(result["accepted"], True)
                self.assertEqual(result["failed_checks"], [])
                self.assertIs(result["scientific_qualification"], False)
                self.assertEqual(result["issue_actions"], [])
                controls = {control["id"]: control for control in result["controls"]}
                self.assertEqual(set(controls), {"native-pdf", "scan-png", "native-csv"})
                self.assertEqual(controls["native-pdf"]["literal_metrics"]["matched"], 6)
                if backend != "native":
                    self.assertEqual(controls["scan-png"]["literal_metrics"]["matched"], 6)

    def test_signed_values_and_extended_units_do_not_pass_text_only_acceptance(self):
        for text in (
            "SYN-001 -0.005 mg/mL SYN-002 12.50 ng/mL",
            "SYN-001 0.005 mg/mL/h SYN-002 12.50 ng/mL/day",
        ):
            with self.subTest(text=text):
                attempt = self.attempt("paddle", text=text)
                self.assert_failed_quality(self.evaluate(attempt, "paddle"))

    def test_observed_isyn_prefix_failure_is_rejected_without_rewriting_evidence(self):
        attempt = self.attempt("docling", text="ISYN-001 0.005 mg/mL ISYN-002 12.50 ng/mL")
        original = attempt[2].read_bytes()
        result = self.evaluate(attempt, "docling")
        self.assert_failed_quality(result)
        scan = next(control for control in result["controls"] if control["id"] == "scan-png")
        self.assertEqual(scan["literal_metrics"]["matched"], 4)
        self.assertEqual(scan["literal_metrics"]["missing"], ["SYN-001", "SYN-002"])
        self.assertEqual(attempt[2].read_bytes(), original)

    def test_forged_perfect_counts_do_not_hide_empty_or_inexact_text(self):
        for text in ("", "SYN-001 0.005 mg/mL SYN-002 12.5 ng/mL"):
            with self.subTest(text=text):
                attempt = self.attempt("docling", text=text)
                self.alter(
                    attempt,
                    lambda value: self.raster(value).update(
                        literal_metrics=intake.literal_metrics(
                            " ".join(intake.LITERALS), intake.LITERALS
                        )
                    ),
                )
                self.assert_failed_quality(self.evaluate(attempt, "docling"))

    def test_valid_backend_failure_and_truncation_remain_failed_assessments(self):
        for failure in ("truncated", "failed"):
            with self.subTest(failure=failure):
                attempt = self.attempt("docling")

                def change(value, failure=failure):
                    scan = self.raster(value)
                    if failure == "truncated":
                        scan["extraction"]["metrics"]["truncated"] = True
                    else:
                        scan.clear()
                        scan.update(page=1, status="failed", failure={"reason": "timeout"})
                        value["sources"][1]["status"] = "failed"
                        value.update(status="failed", failed_sources=1)

                self.alter(attempt, change)
                original = attempt[2].read_bytes()
                self.assert_failed_quality(self.evaluate(attempt, "docling"))
                self.assertEqual(attempt[2].read_bytes(), original)

    def test_model_abstention_is_not_accepted_as_native_abstention(self):
        attempt = self.attempt("docling")

        def change(value):
            scan = self.raster(value)
            scan.clear()
            scan.update(page=1, status="ocr_required", abstention="no_ocr_backend_selected")
            value.update(status="completed_with_abstention", abstained_pages=1)

        self.alter(attempt, change)
        self.assert_failed_quality(self.evaluate(attempt, "docling"))

    def test_source_code_backend_and_page_identity_changes_are_invalid(self):
        changes = (
            lambda value: value.update(manifest_sha256="0" * 64),
            lambda value: value.update(code_sha256="0" * 64),
            lambda value: value.update(backend="paddle"),
            lambda value: value["sources"][0]["source"].update(sha256="0" * 64),
            lambda value: value["sources"].pop(),
            lambda value: value["sources"].append(copy.deepcopy(value["sources"][0])),
            lambda value: self.raster(value).update(page=2),
            lambda value: self.raster(value)["extraction"].update(input_sha256="0" * 64),
            lambda value: self.raster(value)["extraction"]["model_identity"].update(
                input_sha256="0" * 64
            ),
            lambda value: self.raster(value)["extraction"]["model_identity"]["ocr"].update(psm=11),
        )
        for index, change in enumerate(changes):
            with self.subTest(change=index):
                attempt = self.attempt("docling")
                self.alter(attempt, change)
                with self.assertRaises(ValueError):
                    self.evaluate(attempt, "docling")

    def test_sparse_ocr_rejects_stale_or_inconsistent_render_settings(self):
        for settings in (
            {"render_dpi": 216, "scale": 3},
            {"scale": 3},
            {"render_dpi": 216},
            {"mode": "auto"},
            {"embed_render_dpi": False},
        ):
            with self.subTest(settings=settings):
                attempt = self.attempt("docling", tesseract_psm=11)

                def change(value, settings=settings):
                    self.raster(value)["extraction"]["model_identity"]["ocr"].update(settings)

                self.alter(attempt, change)
                with self.assertRaisesRegex(ValueError, "render"):
                    self.evaluate(attempt, "docling", tesseract_psm=11)

    def test_boolean_schema_counts_and_authority_changes_are_invalid(self):
        for key, value in (
            ("schema_version", True),
            ("failed_sources", False),
            ("abstained_pages", False),
            ("scientific_qualification", True),
            ("issue_actions", ["label"]),
        ):
            with self.subTest(key=key):
                attempt = self.attempt("docling")
                self.alter(attempt, lambda data, key=key, value=value: data.update({key: value}))
                with self.assertRaises(ValueError):
                    self.evaluate(attempt, "docling")

    def test_manifest_and_receipt_pins_cannot_be_replaced_by_valid_json(self):
        manifest, manifest_sha, receipt = self.attempt("docling")
        for source_pin, receipt_pin in (
            ("0" * 64, intake.sha256(receipt)),
            (manifest_sha, "0" * 64),
        ):
            with self.subTest(source_pin=source_pin, receipt_pin=receipt_pin):
                with self.assertRaises(ValueError):
                    intake.evaluate_synthetic(
                        manifest,
                        source_pin,
                        receipt,
                        receipt_pin,
                        self.destination().with_suffix(".json"),
                        "docling",
                    )

    def test_table_cells_and_header_markers_have_separate_outcomes(self):
        table = self.table()
        exact = intake.synthetic_table_metrics([table])
        self.assertEqual(exact["status"], "scored")
        self.assertIs(exact["structure_matched"], True)
        self.assertEqual(exact["cells_expected"], 9)
        self.assertEqual(exact["cells_matched"], 9)
        self.assertEqual(exact["headers_expected"], 3)
        self.assertEqual(exact["headers_matched"], 3)
        self.assertIs(exact["header_flags_accepted"], True)
        self.assertIs(exact["cell_relationships_accepted"], True)
        for cell in table["cells"]:
            cell["column_header"] = False
        result = intake.synthetic_table_metrics([table])
        self.assertEqual(result["cells_matched"], 9)
        self.assertIs(result["cell_relationships_accepted"], True)
        self.assertEqual(result["headers_matched"], 0)
        self.assertIs(result["header_flags_accepted"], False)
        self.assertIs(
            self.evaluate(self.attempt("docling", tables=[table]), "docling")["accepted"], True
        )

    def test_swapped_numeric_cells_fail_despite_complete_literal_recovery(self):
        table = self.table()
        table["cells"][4]["text"], table["cells"][7]["text"] = (
            table["cells"][7]["text"],
            table["cells"][4]["text"],
        )
        measured = intake.synthetic_table_metrics([table])
        self.assertEqual(measured["cells_matched"], 7)
        self.assertIs(measured["cell_relationships_accepted"], False)
        self.assert_failed_quality(
            self.evaluate(self.attempt("docling", tables=[table]), "docling")
        )

    def test_missing_duplicate_or_malformed_table_cells_never_pass(self):
        unmeasured = intake.synthetic_table_metrics([])
        self.assertEqual(unmeasured["status"], "unmeasured")
        self.assertIs(unmeasured["cell_relationships_accepted"], False)
        self.assert_failed_quality(self.evaluate(self.attempt("docling", tables=[]), "docling"))
        duplicate = self.table()
        duplicate["cells"][-1] = copy.deepcopy(duplicate["cells"][0])
        malformed = self.table()
        malformed["cells"][4]["end_col"] = 20
        for table in (duplicate, malformed):
            with self.subTest(table=table):
                measured = intake.synthetic_table_metrics([table])
                self.assertIs(measured["cell_relationships_accepted"], False)

    def test_existing_evaluation_cannot_be_overwritten(self):
        attempt = self.attempt()
        output = self.destination().with_suffix(".json")
        output.write_text("existing assessment", encoding="utf-8")
        with self.assertRaises((ValueError, OSError)):
            self.evaluate(attempt, output=output)
        self.assertEqual(output.read_text(), "existing assessment")

    def test_evaluation_requires_the_complete_unchanged_synthetic_reference(self):
        changes = (
            lambda value: value["sources"].pop(),
            lambda value: value["sources"][0].update(id="substitute-pdf"),
            lambda value: value["sources"][0].update(reference_literals=intake.LITERALS[:-1]),
            lambda value: value["sources"][0].update(eligibility="approved-public"),
            lambda value: value["sources"][0].update(pages=[1, 2]),
        )
        for index, change in enumerate(changes):
            with self.subTest(change=index):
                manifest, _, receipt = self.attempt("docling")
                value = intake.read_json(manifest)
                change(value)
                intake.write_json(manifest, value)
                attempt = (manifest, intake.sha256(manifest), receipt)
                output = self.destination().with_suffix(".json")
                with self.assertRaisesRegex(ValueError, "controls|identity or reference"):
                    self.evaluate(attempt, "docling", output=output)
                self.assertFalse(output.exists())

    def test_malformed_source_and_page_envelopes_cannot_be_scored(self):
        changes = (
            lambda value: value.update(sources={}),
            lambda value: value["sources"].__setitem__(0, None),
            lambda value: value["sources"][0].update(source=[]),
            lambda value: value["sources"].__setitem__(2, copy.deepcopy(value["sources"][0])),
            lambda value: value["sources"][0]["source"].update(id="unknown-document"),
            lambda value: value["sources"][0].update(pages=[]),
            lambda value: value["sources"][0].update(pages=[None]),
            lambda value: value["sources"][0].update(pages=[{"page": True}]),
            lambda value: value["sources"][0].update(pages=[{"page": 1}, {"page": 1}]),
        )
        for index, change in enumerate(changes):
            with self.subTest(change=index):
                attempt = self.attempt("docling")
                self.alter(attempt, change)
                original = attempt[2].read_bytes()
                output = self.destination().with_suffix(".json")
                with self.assertRaises(ValueError):
                    self.evaluate(attempt, "docling", output=output)
                self.assertFalse(output.exists())
                self.assertEqual(attempt[2].read_bytes(), original)

    def test_malformed_extraction_metadata_is_not_a_quality_measurement(self):
        changes = (
            lambda value: value.update(tesseract_psm=11),
            lambda value: self.raster(value).update(extraction=[]),
            lambda value: self.raster(value)["extraction"].update(text=6),
            lambda value: self.raster(value)["extraction"].update(execution=[]),
            lambda value: self.raster(value)["extraction"].update(model_identity=None),
            lambda value: self.raster(value)["extraction"].update(metrics=[]),
            lambda value: self.raster(value)["extraction"]["model_identity"].update(ocr=[]),
        )
        for index, change in enumerate(changes):
            with self.subTest(change=index):
                attempt = self.attempt("docling")
                self.alter(attempt, change)
                output = self.destination().with_suffix(".json")
                with self.assertRaises(ValueError):
                    self.evaluate(attempt, "docling", output=output)
                self.assertFalse(output.exists())

    def test_empty_and_oversized_receipts_are_rejected_before_scoring(self):
        for empty in (True, False):
            with self.subTest(empty=empty):
                attempt = self.attempt("docling")
                if empty:
                    attempt[2].write_bytes(b"")
                    limit = intake.MAX_BYTES
                else:
                    limit = attempt[2].stat().st_size - 1
                    manifest = intake.read_json(attempt[0])
                    self.assertGreater(limit, max(row["size_bytes"] for row in manifest["sources"]))
                with (
                    mock.patch.object(intake, "MAX_BYTES", limit),
                    self.assertRaisesRegex(ValueError, "receipt exceeds byte limit"),
                ):
                    self.evaluate(attempt, "docling")

    def test_public_entry_points_reject_unsupported_backend_and_psm(self):
        attempt = self.attempt()
        manifest, manifest_sha, receipt = attempt
        for backend, psm in (("unknown", 3), ("native", 6), ("docling", True), ("paddle", 3.0)):
            with self.subTest(backend=backend, psm=psm):
                output = self.destination()
                with self.assertRaises(ValueError):
                    intake.qualify(
                        manifest,
                        manifest_sha,
                        output,
                        backend,
                        Path(sys.executable),
                        self.root / "unused-cache",
                        psm,
                    )
                self.assertFalse(output.exists())
                assessment = self.destination().with_suffix(".json")
                with self.assertRaises(ValueError):
                    intake.evaluate_synthetic(
                        manifest,
                        manifest_sha,
                        receipt,
                        intake.sha256(receipt),
                        assessment,
                        backend,
                        psm,
                    )
                self.assertFalse(assessment.exists())

    def test_table_metric_requires_an_object_on_the_original_page(self):
        for tables in (
            None,
            {},
            [None],
            [dict(self.table(), page=True)],
            [dict(self.table(), page=2)],
        ):
            with self.subTest(tables=tables):
                result = intake.synthetic_table_metrics(tables)
                self.assertEqual(result["status"], "invalid")
                self.assertIs(result["structure_matched"], False)
                self.assertIs(result["cell_relationships_accepted"], False)
                self.assertIs(result["header_flags_accepted"], False)

    def test_report_only_changes_quality_exit_status_but_never_invalid_identity(self):
        attempt = self.attempt("docling", text="ISYN-001 0.005 mg/mL ISYN-002 12.50 ng/mL")
        manifest, manifest_sha, receipt = attempt
        for report_only, expected_code in ((False, 1), (True, 0)):
            with self.subTest(report_only=report_only):
                output = self.destination().with_suffix(".json")
                arguments = [
                    "evaluate-synthetic",
                    "--manifest",
                    str(manifest),
                    "--manifest-sha256",
                    manifest_sha,
                    "--receipt",
                    str(receipt),
                    "--receipt-sha256",
                    intake.sha256(receipt),
                    "--output",
                    str(output),
                    "--backend",
                    "docling",
                    "--tesseract-psm",
                    "3",
                ]
                if report_only:
                    arguments.append("--report-only")
                code, _, _ = FixtureAndCliTests.invoke(arguments)
                self.assertEqual(code, expected_code)
                self.assert_failed_quality(intake.read_json(output))
        arguments[arguments.index("--receipt-sha256") + 1] = "0" * 64
        arguments[arguments.index("--output") + 1] = str(self.destination().with_suffix(".json"))
        code, _, _ = FixtureAndCliTests.invoke(arguments)
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
