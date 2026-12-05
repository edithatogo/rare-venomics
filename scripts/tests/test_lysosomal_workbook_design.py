"""Synthetic design reconciliation: no original sample identifiers or molecular values."""

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lysosomal_workbook_design import audit_design, compare_workbooks
from test_lysosomal_workbook_structure import NS, REL, relationships, workbook, worksheet


def cell(address, value):
    return f'<c r="{address}" t="inlineStr"><is><t>{value}</t></is></c>'


def row(number, *cells):
    return f'<row r="{number}">' + "".join(cells) + "</row>"


def model_workbook(path, *, modified=False, duplicate=False, bad_header=False):
    sheets = {
        "PhenoData": (
            row(1, cell("A1", "sample" if not bad_header else "unknown"), cell("C1", "genotype"))
            + row(2, cell("A2", "synthetic-A"), cell("C2", "ASAH1"))
            + row(3, cell("A3", "synthetic-B"), cell("C3", "control"))
            + row(4, cell("A4", "synthetic-A" if duplicate else "synthetic-C"))
        ),
        "LSD Proteome": (
            row(1, cell("A1", "protein"), cell("B1", "synthetic-A"), cell("C1", "synthetic-B"))
            + row(2, cell("A2", "protein-1"), '<c r="B2"><v>1.0</v></c>',
                  '<c r="C2"><v>3</v></c>' if modified else '<c r="C2"><v>2</v></c>')
            + row(3, '<c r="B3" t="e"><v>#N/A</v></c>')
            + (row(4, '<c r="B4"><v>8</v></c>') if modified else "")
        ),
        "LSD Lipidome": (
            row(1, cell("A1", "lipid"), cell("B1", "synthetic-B"), cell("C1", "synthetic-C"))
            + row(2, cell("A2", "lipid-1"), '<c r="B2"><f>1+1</f><v>2</v></c>')
        ),
    }
    with zipfile.ZipFile(path, "w") as book:
        book.writestr(
            "xl/workbook.xml",
            workbook("".join(
                f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>'
                for i, name in enumerate(sheets, 1)
            )),
        )
        book.writestr(
            "xl/_rels/workbook.xml.rels",
            relationships("".join(
                f'<Relationship Id="rId{i}" Type="{REL}/worksheet" Target="worksheets/sheet{i}.xml"/>'
                for i in range(1, len(sheets) + 1)
            )),
        )
        for i, data in enumerate(sheets.values(), 1):
            book.writestr(f"xl/worksheets/sheet{i}.xml", worksheet(data))


class WorkbookDesign(unittest.TestCase):
    def test_exact_coordinate_comparison_and_unpaired_cells(self):
        with tempfile.TemporaryDirectory() as directory:
            left, right = Path(directory) / "a.xlsx", Path(directory) / "b.xlsx"
            model_workbook(left)
            model_workbook(right, modified=True)
            receipt = compare_workbooks(left, right)
            self.assertTrue(receipt["same_sheet_names"])
            by_name = {s["sheet"]: s for s in receipt["sheets"]}
            self.assertEqual(by_name["PhenoData"]["different_cells"], 0)
            self.assertEqual(by_name["LSD Proteome"]["different_cells"], 1)
            self.assertEqual(by_name["LSD Proteome"]["right_only_cells"], 1)
            self.assertEqual(by_name["LSD Proteome"]["left_only_cells"], 0)
            self.assertFalse(receipt["same_logical_cells"])
            self.assertTrue(compare_workbooks(left, left)["same_logical_cells"])
            self.assertEqual(
                compare_workbooks(right, left)["sheets"][2]["left_only_cells"], 1
            )
            self.assertNotIn("synthetic-A", repr(receipt))

    def test_axis_overlap_does_not_establish_independent_replicates(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.xlsx"
            model_workbook(path)
            result = audit_design(path)
            self.assertEqual(result["phenotype"]["unique_keys"], 3)
            self.assertEqual(result["phenotype"]["duplicate_key_rows"], 0)
            self.assertEqual(result["phenotype"]["genotype_present_rows"], 2)
            self.assertEqual(result["axes"]["LSD Proteome"]["distinct_matched_keys"], 2)
            self.assertEqual(result["axes"]["LSD Lipidome"]["distinct_matched_keys"], 2)
            self.assertEqual(result["cross_modality_key_overlap"], 1)
            self.assertFalse(result["scientific_admission"])
            self.assertIsNone(result["independent_culture_count"])
            self.assertNotIn("synthetic-B", repr(result))

    def test_duplicate_keys_hold_and_wrong_pheno_header_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.xlsx"
            model_workbook(path, duplicate=True)
            receipt = audit_design(path)
            self.assertEqual(receipt["phenotype"]["duplicate_key_rows"], 1)
            self.assertFalse(receipt["phenotype"]["unique_key_axis"])
            model_workbook(path, bad_header=True)
            with self.assertRaisesRegex(ValueError, "phenotype header"):
                audit_design(path)


if __name__ == "__main__":
    unittest.main()
