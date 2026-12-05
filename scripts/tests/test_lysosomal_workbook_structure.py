"""Synthetic workbook-structure fixtures: no original source cells."""

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lysosomal_workbook_structure as structure
from lysosomal_workbook_structure import inspect_workbook

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"


def fixture(path, *, target="worksheets/sheet1.xml", mode="", strings=True, duplicate=False):
    with zipfile.ZipFile(path, "w") as book:
        book.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{NS}" xmlns:r="{REL}"><sheets>'
            '<sheet name="Model fixtures" sheetId="1" r:id="rId1"/>'
            "</sheets></workbook>",
        )
        book.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{PKG}"><Relationship Id="rId1" '
            f'Type="{REL}/worksheet" Target="{target}" {mode}/></Relationships>',
        )
        if strings:
            book.writestr(
                "xl/sharedStrings.xml",
                f'<sst xmlns="{NS}"><si><t>Gene symbol</t></si><si><t>ASAH1</t></si>'
                '<si><t>CVCL_AAAA</t></si><si><t>unexported shaped text</t></si></sst>',
            )
        book.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{NS}"><dimension ref="A1:E2"/><sheetData>'
            '<row r="1"><c r="A1" t="s"><v>0</v></c>'
            '<c r="B1" t="inlineStr"><is><t>Cell line</t></is></c>'
            '<c r="C1" t="s"><v>3</v></c></row>'
            '<row r="2"><c r="A2" t="s"><v>1</v></c>'
            '<c r="B2" t="s"><v>2</v></c><c r="C2"><v>2.5</v></c>'
            '<c r="D2"><f>1+1</f><v>2</v></c><c r="E2" t="e"><v>#N/A</v></c>'
            "</row></sheetData></worksheet>",
        )
        if duplicate:
            book.writestr("xl/workbook.xml", "<invalid/>")


def rewrite_members(path, replacements):
    """Replace only explicitly selected synthetic package members."""
    with zipfile.ZipFile(path) as book:
        members = {name: book.read(name) for name in book.namelist()}
    for name, replacement in replacements.items():
        if replacement is None:
            members.pop(name, None)
        else:
            members[name] = replacement.encode("utf-8")
    with zipfile.ZipFile(path, "w") as book:
        for name, value in members.items():
            book.writestr(name, value)


def worksheet(rows, dimension="A1:E10"):
    return (
        f'<worksheet xmlns="{NS}"><dimension ref="{dimension}"/><sheetData>'
        + rows
        + "</sheetData></worksheet>"
    )


def workbook(sheets):
    return f'<workbook xmlns="{NS}" xmlns:r="{REL}"><sheets>{sheets}</sheets></workbook>'


def relationships(entries):
    return f'<Relationships xmlns="{PKG}">{entries}</Relationships>'


class WorkbookStructure(unittest.TestCase):
    def test_counts_and_minimised_model_identity_signals(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.xlsx"
            fixture(path)
            result = inspect_workbook(path, model_identity_scan=True)
            self.assertEqual(result["sheet_count"], 1)
            sheet = result["sheets"][0]
            self.assertEqual(sheet["name"], "Model fixtures")
            self.assertEqual(sheet["declared_dimension"], "A1:E2")
            self.assertEqual(sheet["observed_nonempty_rows"], 2)
            self.assertEqual(sheet["observed_nonempty_cells"], 8)
            self.assertEqual(sheet["max_nonempty_cells_per_row"], 5)
            self.assertEqual(sheet["formula_cells"], 1)
            self.assertEqual(sheet["error_cells"], 1)
            self.assertEqual(
                sheet["header_signals"],
                [
                    {"cell": "A1", "field": "gene"},
                    {"cell": "B1", "field": "cell_line"},
                ],
            )
            self.assertEqual(
                sheet["model_identity_rows"],
                [
                    {"row": 2, "gene_labels": ["ASAH1"], "cellosaurus_ids": ["CVCL_AAAA"]},
                ],
            )
            self.assertNotIn("unexported shaped text", json.dumps(result))
            self.assertNotIn("1+1", json.dumps(result))
            without = inspect_workbook(path, model_identity_scan=False)
            self.assertEqual(without["sheets"][0]["model_identity_rows"], [])

    def test_external_traversal_and_missing_shared_strings_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.xlsx"
            for kwargs in (
                {"target": "../other.xml"},
                {"target": "https://invalid.example", "mode": 'TargetMode="External"'},
                {"strings": False},
            ):
                with self.subTest(kwargs=kwargs):
                    fixture(path, **kwargs)
                    with self.assertRaises(ValueError):
                        inspect_workbook(path, model_identity_scan=True)

    def test_duplicate_zip_members_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.xlsx"
            with self.assertWarns(UserWarning):
                fixture(path, duplicate=True)
            with self.assertRaises(ValueError):
                inspect_workbook(path)


    def test_missing_xml_and_unsupported_declarations(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.xlsx"
            for replacement, message in (
                (None, "missing workbook XML member"),
                ('<!DOCTYPE workbook []><workbook/>', "unsupported XML document"),
                ('<!ENTITY x "synthetic"><workbook/>', "unsupported XML document"),
            ):
                with self.subTest(message=message):
                    fixture(path)
                    rewrite_members(path, {"xl/workbook.xml": replacement})
                    with self.assertRaisesRegex(ValueError, message):
                        inspect_workbook(path)

    def test_invalid_relationship_and_sheet_identity(self):
        entry = f'<Relationship Id="rId1" Type="{REL}/worksheet" Target="worksheets/sheet1.xml"/>'
        missing_id = entry.replace(' Id="rId1"', "")
        sheet = '<sheet name="First" sheetId="1" r:id="rId1"/>'
        duplicate = sheet + '<sheet name="Second" sheetId="2" r:id="rId1"/>'
        cases = [
            (
                {"xl/_rels/workbook.xml.rels": relationships(entry + entry)},
                "invalid or duplicate relationship ID",
            ),
            (
                {"xl/_rels/workbook.xml.rels": relationships(missing_id)},
                "invalid or duplicate relationship ID",
            ),
            ({"xl/worksheets/sheet1.xml": None}, "missing or duplicate sheet target"),
            ({"xl/workbook.xml": workbook(duplicate)}, "missing or duplicate sheet target"),
            ({"xl/workbook.xml": workbook("")}, "no supported worksheets"),
            (
                {"xl/workbook.xml": workbook(sheet.replace("rId1", "missing"))},
                "unsupported sheet or relationship",
            ),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.xlsx"
            for replacements, message in cases:
                with self.subTest(message=message):
                    fixture(path)
                    rewrite_members(path, replacements)
                    with self.assertRaisesRegex(ValueError, message):
                        inspect_workbook(path)

    def test_sparse_cells_cached_text_and_non_numeric_kinds(self):
        rows = (
            '<row r="1"><c r="A1" t="str"><v>Gene symbol</v></c>'
            '<c r="B1" t="b"><v>1</v></c><c r="C1"/></row>'
            '<row r="2"><c r="A2"/></row>'
            '<row r="9"><c r="A9" t="str"><v>ASAH1</v></c>'
            '<c r="B9" t="inlineStr"><is><t>CVCL_AAAA</t></is></c>'
            '<c r="C9" t="str"><v>Gene symbol</v></c>'
            '<c r="D9"><v>0</v></c></row>'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.xlsx"
            fixture(path, target="/xl/worksheets/sheet1.xml", strings=False)
            rewrite_members(
                path,
                {"xl/worksheets/sheet1.xml": worksheet(rows, dimension="invalid")},
            )
            sheet = inspect_workbook(path, model_identity_scan=True)["sheets"][0]
            self.assertIsNone(sheet["declared_dimension"])
            self.assertEqual(sheet["observed_nonempty_rows"], 2)
            self.assertEqual(sheet["observed_nonempty_cells"], 6)
            self.assertEqual(sheet["numeric_cells"], 1)
            self.assertEqual(sheet["text_cells"], 4)
            self.assertEqual(sheet["other_cells"], 1)
            self.assertEqual(sheet["header_signals"], [{"cell": "A1", "field": "gene"}])
            self.assertEqual(
                sheet["model_identity_rows"],
                [{"row": 9, "gene_labels": ["ASAH1"], "cellosaurus_ids": ["CVCL_AAAA"]}],
            )

    def test_invalid_row_and_shared_string_indices(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.xlsx"
            cases = [
                ('<row r="0"><c r="A1"><v>1</v></c></row>', "invalid worksheet row"),
                (
                    '<row r="1"><c r="A1" t="s"><v>999</v></c></row>',
                    "invalid shared string reference",
                ),
                (
                    '<row r="1"><c r="A1" t="s"><v>-1</v></c></row>',
                    "invalid shared string reference",
                ),
            ]
            for rows, message in cases:
                with self.subTest(message=message):
                    fixture(path)
                    rewrite_members(path, {"xl/worksheets/sheet1.xml": worksheet(rows)})
                    with self.assertRaisesRegex(ValueError, message):
                        inspect_workbook(path)

    def test_workbook_and_populated_cell_budgets(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.xlsx"
            fixture(path)
            with (
                patch.object(structure, "MAX_EXPANDED", 1),
                self.assertRaisesRegex(ValueError, "expanded-size budget"),
            ):
                inspect_workbook(path)
            with (
                patch.object(structure, "MAX_CELLS", 7),
                self.assertRaisesRegex(ValueError, "populated-cell budget"),
            ):
                inspect_workbook(path)
            rows = "".join(
                f'<row r="{i}"><c r="A{i}" t="str"><v>ASAH1</v></c></row>'
                for i in range(1, 10_002)
            )
            rewrite_members(path, {"xl/worksheets/sheet1.xml": worksheet(rows)})
            with self.assertRaisesRegex(ValueError, "model-reference row budget"):
                inspect_workbook(path, model_identity_scan=True)


if __name__ == "__main__":
    unittest.main()
