"""Compare pinned engineered-model XLSX values and sample axes without exporting cells.

Logical equality is coordinate-, value-type- and formula/cache-sensitive, but
does not assert formatting, numeric equivalence after rounding, or biological
independence. Reuse the existing bounded workbook structure helpers.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from collections.abc import Iterator
from heapq import merge
from itertools import groupby, islice
from pathlib import Path

from lysosomal_workbook_structure import MAX_CELLS, MAX_EXPANDED, NS, cell_text, sheet_targets, xml

Formula = tuple[tuple[tuple[str, str], ...], str | None] | None
Cell = tuple[str, str | None, Formula]
Row = tuple[int, dict[int, Cell]]
Entry = tuple[tuple[int, int], int, Cell]
MATRICES = ("LSD Proteome", "LSD Lipidome")


def prepare(book: zipfile.ZipFile) -> tuple[dict[str, str], list[str]]:
    names = book.namelist()
    if len(names) != len(set(names)) or sum(v.file_size for v in book.infolist()) > MAX_EXPANDED:
        raise ValueError("duplicate ZIP members or expanded-size budget exceeded")
    targets = sheet_targets(book)
    sheets = {name: target for name, _, target in targets}
    if len(sheets) != len(targets):
        raise ValueError("duplicate worksheet name")
    strings = (
        [
            "".join(t.text or "" for t in si.iter(NS + "t"))
            for si in xml(book, "xl/sharedStrings.xml").findall(NS + "si")
        ]
        if "xl/sharedStrings.xml" in names
        else []
    )
    return sheets, strings


def iter_rows(book: zipfile.ZipFile, target: str, strings: list[str]) -> Iterator[Row]:
    """Stream ordered populated cells; reject malformed or duplicate coordinates."""
    last_row = total = 0
    with book.open(target) as stream:
        for _, node in ET.iterparse(stream, events=("end",)):
            if node.tag != NS + "row":
                continue
            row_ref = node.get("r", "")
            if not re.fullmatch(r"[1-9][0-9]*", row_ref) or int(row_ref) <= last_row:
                raise ValueError("invalid or unordered row coordinate")
            number = int(row_ref)
            last_row = number
            values: dict[int, Cell] = {}
            previous = 0
            for item in node.findall(NS + "c"):
                f = item.find(NS + "f")
                v = item.find(NS + "v")
                inline = item.find(NS + "is")
                if f is None and v is None and inline is None:
                    continue
                address = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]*)", item.get("r", ""))
                if address is None or int(address.group(2)) != number:
                    raise ValueError("invalid cell coordinate")
                column = 0
                for letter in address.group(1):
                    column = 26 * column + ord(letter) - ord("A") + 1
                if column <= previous:
                    raise ValueError("duplicate or unordered cell coordinate")
                previous = column
                kind = item.get("t", "n")
                value = v.text if v is not None else None
                if kind in {"s", "str", "inlineStr"}:
                    value = cell_text(item, strings)
                    kind = "text"
                formula: Formula = (
                    (tuple(sorted(f.attrib.items())), f.text) if f is not None else None
                )
                values[column] = (kind, value, formula)
                total += 1
                if total > MAX_CELLS:
                    raise ValueError("populated-cell budget exceeded")
            node.clear()
            if values:
                yield number, values


def entries(rows: Iterator[Row], side: int) -> Iterator[Entry]:
    for number, values in rows:
        for column, token in values.items():
            yield (number, column), side, token


def compare_rows(left: Iterator[Row], right: Iterator[Row]) -> dict[str, int]:
    counts = {"equal_cells": 0, "different_cells": 0, "left_only_cells": 0, "right_only_cells": 0}
    ordered = merge(entries(left, 0), entries(right, 1), key=lambda item: item[0])
    for _, group in groupby(ordered, key=lambda item: item[0]):
        pair = list(group)
        if len(pair) == 1:
            counts["left_only_cells" if pair[0][1] == 0 else "right_only_cells"] += 1
        else:
            counts["equal_cells" if pair[0][2] == pair[1][2] else "different_cells"] += 1
    return counts


def compare_workbooks(left: Path, right: Path) -> dict[str, object]:
    with zipfile.ZipFile(left) as a, zipfile.ZipFile(right) as b:
        sheets_a, strings_a = prepare(a)
        sheets_b, strings_b = prepare(b)
        rows: list[dict[str, object]] = []
        same = sheets_a.keys() == sheets_b.keys()
        for name in sorted(sheets_a.keys() & sheets_b.keys()):
            counts = compare_rows(
                iter_rows(a, sheets_a[name], strings_a),
                iter_rows(b, sheets_b[name], strings_b),
            )
            rows.append({"sheet": name, **counts})
            same = same and not any(
                counts[key] for key in ("different_cells", "left_only_cells", "right_only_cells")
            )
        return {
            "same_sheet_names": sheets_a.keys() == sheets_b.keys(),
            "same_logical_cells": same,
            "left_only_sheets": sorted(sheets_a.keys() - sheets_b.keys()),
            "right_only_sheets": sorted(sheets_b.keys() - sheets_a.keys()),
            "sheets": rows,
        }


def literal(cell: Cell | None) -> str | None:
    if cell is None:
        return None
    kind, value, formula = cell
    return value if kind == "text" and formula is None and value and value.strip() else None


def matrix_axis(rows: Iterator[Row], keys: set[str]) -> tuple[dict[str, object], set[str] | None]:
    candidates: list[tuple[int, list[str], int]] = []
    for number, values in rows:
        if number > 8:
            break
        matched = [
            value
            for token in values.values()
            if (value := literal(token)) is not None and value in keys
        ]
        candidates.append((number, matched, len(values)))
    best = max((len(set(matches)) for _, matches, _ in candidates), default=0)
    winners = [item for item in candidates if len(set(item[1])) == best and best > 0]
    if len(winners) != 1:
        return {
            "status": "ambiguous_header" if winners else "no_matching_header",
            "header_row": None,
            "distinct_matched_keys": best,
        }, None
    number, matched, width = winners[0]
    observed = set(matched)
    return {
        "status": "unique_best_header",
        "header_row": number,
        "distinct_matched_keys": len(observed),
        "duplicate_match_columns": len(matched) - len(observed),
        "nonmatching_populated_columns": width - len(matched),
        "phenotype_keys_absent_from_header": len(keys - observed),
    }, observed


def audit_design(path: Path) -> dict[str, object]:
    """Audit declared text-key overlap only; never infer culture or donor counts."""
    with zipfile.ZipFile(path) as book:
        sheets, strings = prepare(book)
        if not {"PhenoData", *MATRICES}.issubset(sheets):
            raise ValueError("required source sheets absent")
        pheno = dict(islice(iter_rows(book, sheets["PhenoData"], strings), 10_001))
        if len(pheno) > 10_000:
            raise ValueError("phenotype row budget exceeded")
        header = pheno.pop(1, {})
        if (literal(header.get(1)) or "").casefold() != "sample" or (
            literal(header.get(3)) or ""
        ).casefold() != "genotype":
            raise ValueError("unexpected phenotype header")
        keys = [key for values in pheno.values() if (key := literal(values.get(1))) is not None]
        key_set = set(keys)
        genotype = Counter(
            label for values in pheno.values() if (label := literal(values.get(3))) is not None
        )
        axes: dict[str, dict[str, object]] = {}
        matched: list[set[str] | None] = []
        for name in MATRICES:
            axis, selected = matrix_axis(iter_rows(book, sheets[name], strings), key_set)
            axes[name] = axis
            matched.append(selected)
        a, b = matched
        return {
            "phenotype": {
                "populated_data_rows": len(pheno),
                "unique_keys": len(key_set),
                "duplicate_key_rows": len(keys) - len(key_set),
                "missing_key_rows": len(pheno) - len(keys),
                "unique_key_axis": bool(keys) and len(key_set) == len(pheno),
                "genotype_present_rows": sum(genotype.values()),
                "distinct_declared_genotype_labels": len(genotype),
            },
            "axes": axes,
            "cross_modality_key_overlap": len(a & b) if a is not None and b is not None else None,
            "independent_culture_count": None,
            "scientific_admission": False,
        }
