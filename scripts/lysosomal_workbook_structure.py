"""Inspect exact, public engineered-model XLSX sources without evaluating formulas.

This is a bounded structural receipt, not an assay parser or scientific QC.
Use the standard-library ZIP/XML readers instead of adding a spreadsheet runtime
for this administrative check. No raw cell values or formula text are exported.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"
MAX_EXPANDED = 512 * 1024 * 1024
MAX_CELLS = 20_000_000
MODEL_GENES = frozenset(
    "ASAH1 ATP13A2 CLN3 CLN5 CLN6 CLN8 CTSD CTSF DNAJC5 GAA GBA1 GRN HEXA "
    "HEXB LIPA MCOLN1 MFSD8 NPC1 NPC2 PSAP PPT1 SMPD1 TPP1 IDUA IDS SGSH "
    "NAGLU HGSNAT GNS GALNS GLB1 ARSB GUSB HYAL1 GNPTAB GNPTG MAN2B1 "
    "CTNS LAMP2 GALC ARSA SUMF1".split()
)
HEADER_FIELDS = {
    "gene": "gene",
    "genes": "gene",
    "gene name": "gene",
    "gene names": "gene",
    "gene symbol": "gene",
    "protein": "protein",
    "proteins": "protein",
    "protein id": "protein",
    "protein ids": "protein",
    "uniprot": "protein",
    "uniprot id": "protein",
    "lipid": "lipid",
    "lipid species": "lipid",
    "genotype": "genotype",
    "cell line": "cell_line",
    "cell lines": "cell_line",
    "cellosaurus": "cellosaurus",
    "cellosaurus id": "cellosaurus",
    "clone": "clone",
    "condition": "condition",
    "sample": "sample",
    "sample id": "sample",
    "replicate": "replicate",
    "biological replicate": "replicate",
    "day": "time",
    "time point": "time",
    "abundance": "abundance",
    "intensity": "abundance",
    "log2 fold change": "effect",
    "log2fc": "effect",
    "fold change": "effect",
    "p value": "p_value",
    "adjusted p value": "adjusted_p_value",
    "fdr": "adjusted_p_value",
}
Record = dict[str, object]


def xml(book: zipfile.ZipFile, name: str) -> ET.Element:
    """Resolve only a named internal ZIP member."""
    try:
        data = book.read(name)
    except KeyError as exc:
        raise ValueError("missing workbook XML member") from exc
    if len(data) > MAX_EXPANDED or b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ValueError("unsupported XML document declaration or size")
    return ET.fromstring(data)


def sheet_targets(book: zipfile.ZipFile) -> list[tuple[str, str, str]]:
    workbook = xml(book, "xl/workbook.xml")
    rels = xml(book, "xl/_rels/workbook.xml.rels")
    relations: dict[str, ET.Element] = {}
    for item in rels.findall(PKG + "Relationship"):
        key = item.get("Id", "")
        if not key or key in relations:
            raise ValueError("invalid or duplicate relationship ID")
        relations[key] = item
    result: list[tuple[str, str, str]] = []
    for sheet in workbook.findall(NS + "sheets/" + NS + "sheet"):
        name = sheet.get("name", "")
        rel = relations.get(sheet.get(REL + "id", ""))
        if (
            not name
            or len(name) > 31
            or rel is None
            or rel.get("TargetMode", "Internal") != "Internal"
            or rel.get("Type") != REL[1:-1] + "/worksheet"
        ):
            raise ValueError("unsupported sheet or relationship")
        target = rel.get("Target", "")
        target = target.removeprefix("/") if target.startswith("/") else "xl/" + target
        if not re.fullmatch(r"xl/worksheets/[A-Za-z0-9_.-]+\.xml", target):
            raise ValueError("worksheet target outside permitted internal paths")
        if target not in book.namelist() or any(row[2] == target for row in result):
            raise ValueError("missing or duplicate sheet target")
        result.append((name, sheet.get("state", "visible"), target))
    if not result:
        raise ValueError("workbook has no supported worksheets")
    return result


def cell_text(cell: ET.Element, strings: list[str]) -> str:
    kind = cell.get("t", "n")
    if kind == "inlineStr":
        return "".join(node.text or "" for node in cell.iter(NS + "t"))
    value = cell.findtext(NS + "v", "")
    if kind == "s":
        if not re.fullmatch(r"[0-9]+", value) or int(value) >= len(strings):
            raise ValueError("invalid shared string reference")
        return strings[int(value)]
    return value if kind == "str" else ""


def inspect_sheet(
    book: zipfile.ZipFile,
    name: str,
    state: str,
    target: str,
    strings: list[str],
    *,
    model_identity_scan: bool,
) -> Record:
    # The exact source bytes and expanded-size budget were verified before this call.
    # Streaming avoids loading every numeric cell of a large processed matrix.
    dimension: str | None = None
    rows = cells = width = formulas = errors = numeric = text = other = 0
    signals: list[dict[str, str]] = []
    identities: list[Record] = []
    with book.open(target) as stream:
        for _, node in ET.iterparse(stream, events=("end",)):
            if node.tag == NS + "dimension":
                ref = node.get("ref", "")
                if re.fullmatch(r"[A-Z]{1,3}[0-9]+(?::[A-Z]{1,3}[0-9]+)?", ref):
                    dimension = ref
            if node.tag != NS + "row":
                continue
            row_ref = node.get("r", "")
            if not re.fullmatch(r"[1-9][0-9]*", row_ref):
                raise ValueError("missing or invalid worksheet row reference")
            row_number = int(row_ref)
            count = 0
            genes: set[str] = set()
            cellosaurus: set[str] = set()
            for cell in node.findall(NS + "c"):
                formula = cell.find(NS + "f") is not None
                value = cell.find(NS + "v")
                inline = cell.find(NS + "is")
                if not formula and value is None and inline is None:
                    continue
                count += 1
                kind = cell.get("t", "n")
                formulas += int(formula)
                if kind == "e":
                    errors += 1
                elif kind == "n":
                    numeric += 1
                elif kind in {"s", "str", "inlineStr"}:
                    text += 1
                    label = cell_text(cell, strings)
                    if row_number <= 8:
                        field = HEADER_FIELDS.get(" ".join(label.casefold().split()))
                        address = cell.get("r", "")
                        if field and re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]*", address):
                            signals.append({"cell": address, "field": field})
                    if model_identity_scan:
                        # Co-location only, not a gene-to-cell-line identity assertion.
                        genes.update(
                            item
                            for item in re.findall(r"\b[A-Z][A-Z0-9]{2,9}\b", label)
                            if item in MODEL_GENES
                        )
                        cellosaurus.update(re.findall(r"\bCVCL_[A-Z0-9]{4}\b", label))
                else:
                    other += 1
            rows += int(count > 0)
            cells += count
            width = max(width, count)
            if cells > MAX_CELLS:
                raise ValueError("worksheet populated-cell budget exceeded")
            if model_identity_scan and (genes or cellosaurus):
                identities.append(
                    {
                        "row": row_number,
                        "gene_labels": sorted(genes),
                        "cellosaurus_ids": sorted(cellosaurus),
                    }
                )
                if len(identities) > 10_000:
                    raise ValueError("model-reference row budget exceeded")
            node.clear()
    return {
        "name": name,
        "state": state,
        "declared_dimension": dimension,
        "xml_bytes": book.getinfo(target).file_size,
        "observed_nonempty_rows": rows,
        "observed_nonempty_cells": cells,
        "max_nonempty_cells_per_row": width,
        "numeric_cells": numeric,
        "text_cells": text,
        "other_cells": other,
        "formula_cells": formulas,
        "error_cells": errors,
        "header_signals": signals,
        "model_identity_rows": identities,
    }


def inspect_workbook(path: Path, *, model_identity_scan: bool = False) -> Record:
    """Return structural evidence and controlled labels, never evaluated data."""
    with zipfile.ZipFile(path) as book:
        names = book.namelist()
        expanded = sum(info.file_size for info in book.infolist())
        if len(names) != len(set(names)) or expanded > MAX_EXPANDED:
            raise ValueError("duplicate ZIP members or expanded-size budget exceeded")
        targets = sheet_targets(book)
        strings = (
            [
                "".join(node.text or "" for node in item.iter(NS + "t"))
                for item in xml(book, "xl/sharedStrings.xml").findall(NS + "si")
            ]
            if "xl/sharedStrings.xml" in names
            else []
        )
        sheets = [
            inspect_sheet(
                book, name, state, target, strings, model_identity_scan=model_identity_scan
            )
            for name, state, target in targets
        ]
    return {"sheet_count": len(sheets), "expanded_bytes": expanded, "sheets": sheets}
