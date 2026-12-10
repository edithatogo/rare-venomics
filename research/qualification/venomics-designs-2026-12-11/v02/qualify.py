"""Replay source-bound animal measurement QC; emit no animal abundance rows.

Uses the repository's bounded, formula-aware XLSX reader. This is structural
qualification, not a clinical analysis, raw-spectrum reprocessing or N1 freeze.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]

MANIFEST = ROOT / "research/releases/2026-12-11-v02-animal-originals/manifest.json"
ANIMALS = (3, 5, 8, 9, 10, 13, 15, 18, 24, 25, 27, 28, 30, 32)
GROUPS = (
    ("CRISP", (5,), 6),
    ("CTL", tuple(range(8, 44)), 44),
    ("HYAL", (46,), 46),
    ("LAAO", (48, 49), 50),
    ("NGF", (52,), 52),
    ("NUC", (54,), 54),
    ("PDE", (56,), 56),
    ("PLA2", tuple(range(58, 63)), 63),
    ("SVMP - I", (65, 66), 67),
    ("SVMP - II", tuple(range(68, 74)), 74),
    ("SVMP - III", tuple(range(75, 96)), 96),
    ("SVSP", tuple(range(99, 113)), 113),
    ("VEGF", (115, 116), 117),
)
SINGLETONS = {46: "BATXHYAL1", 52: "BATXNGF1", 54: "BATXNUC1", 56: "BATXPDE1"}
TOLERANCE = Decimal("1e-9")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def sample_key(value):
    """Only the observed alias is corrected; unfamiliar identifiers fail closed."""
    value = "BATX_5" if value == "BBATX_5" else value
    if value.strip() == "Control":
        return "Control"
    if value not in {f"BATX_{n}" for n in ANIMALS}:
        raise ValueError("unknown animal column")
    return value


def isoform_key(value):
    match = re.fullmatch(r"(BATX[A-Z]+)([0-9]+)", value)
    if match is None:
        raise ValueError("unknown isoform label")
    return match[1] + str(int(match[2]))


def numeric(cell):
    if cell is None or cell[0] != "n" or cell[1] is None:
        raise ValueError("missing or nonnumeric measurement")
    value = Decimal(cell[1])
    if not value.is_finite() or value < 0:
        raise ValueError("nonfinite or negative measurement")
    return value


def within(actual, expected):
    if abs(actual - expected) > TOLERANCE:
        raise ValueError("measurement identity mismatch")


def qualify(sources):
    sys.path.insert(0, str(ROOT / "scripts"))
    from lysosomal_workbook_design import iter_rows, prepare

    manifest = json.loads(MANIFEST.read_text())
    checked = []
    for item in manifest["objects"]:
        if item["kind"] != "external_source":
            continue
        relative = Path(item["path_in_repo"]).relative_to("bronze/venomics")
        path = sources / relative
        observed = digest(path)
        if observed != item["sha256"] or path.stat().st_size != item["size_bytes"]:
            raise ValueError("original bytes differ from received manifest")
        checked.append({"path": str(relative), "sha256": observed, "bytes": path.stat().st_size})
    if len(checked) != 33:
        raise ValueError("unexpected source family")

    with zipfile.ZipFile(sources / "bothrops-pairs/pntd.0008299.s001.xlsx") as book:
        sheets, strings = prepare(book)
        if list(sheets) != ["Planilha1"]:
            raise ValueError("unexpected S1 sheet")
        rows = dict(iter_rows(book, sheets["Planilha1"], strings))
    with zipfile.ZipFile(sources / "bothrops-pairs/pntd.0008299.s002.xlsx") as book:
        sheets, _ = prepare(book)
        peptide_sheets = set(sheets) - {"Index"}

    expected = [f"BATX_{n}" for n in ANIMALS] + ["Control"]
    aliases = []
    for row in (4, 122):
        for start in (2, 18):
            observed = [rows[row][c][1] for c in range(start, start + 15)]
            if [sample_key(x) for x in observed] != expected:
                raise ValueError("sample axis mismatch")
            aliases.extend(
                {"row": row, "column": start + i, "source": x, "canonical": "BATX_5"}
                for i, x in enumerate(observed)
                if x == "BBATX_5"
            )

    isoforms = []
    for _, indices, _ in GROUPS:
        for row in indices:
            isoforms.append(SINGLETONS.get(row) or isoform_key(rows[row][1][1]))
    if len(isoforms) != len(set(isoforms)) or set(isoforms) != peptide_sheets:
        raise ValueError("S1/S2 isoform identities differ")

    metrics = {}
    for name, start, closure in (("total_spectra", 2, 6000), ("exclusive_unique_spectra", 18, 730)):
        columns = range(start, start + 14)
        grouping_deltas = []
        repeated_deltas = []
        closure_deltas = []
        for index, (family, indices, total) in enumerate(GROUPS):
            if rows[123 + index][1][1] != family:
                raise ValueError("family label mismatch")
            for col in columns:
                summed = sum(numeric(rows[r].get(col)) for r in indices)
                published = numeric(rows[total].get(col))
                within(summed, published)
                grouping_deltas.append(abs(summed - published))
                repeated = numeric(rows[123 + index].get(col))
                within(published, repeated)
                repeated_deltas.append(abs(published - repeated))
        for col in columns:
            total = sum(numeric(rows[r].get(col)) for _, _, r in GROUPS)
            within(total, Decimal(closure))
            closure_deltas.append(abs(total - Decimal(closure)))
            within(numeric(rows[97].get(col)), sum(numeric(rows[r].get(col)) for r in (67, 74, 96)))
        family_cells = [numeric(rows[r].get(c)) for _, _, r in GROUPS for c in columns]
        isoform_cells = [
            numeric(rows[r].get(c)) for _, indices, _ in GROUPS for r in indices for c in columns
        ]
        metrics[name] = {
            "animal_columns": 14,
            "family_subclass_rows": 13,
            "family_cells": len(family_cells),
            "family_zero_cells": sum(x == 0 for x in family_cells),
            "isoform_rows": len(isoforms),
            "isoform_cells": len(isoform_cells),
            "isoform_zero_cells": sum(x == 0 for x in isoform_cells),
            "missing_or_nonfinite_or_negative_cells": 0,
            "published_closure": closure,
            "maximum_isoform_to_family_difference": str(max(grouping_deltas)),
            "maximum_repeated_family_difference": str(max(repeated_deltas)),
            "maximum_closure_difference": str(max(closure_deltas)),
        }
    return {
        "schema_version": 1,
        "scope": "Exact original identity, animal axes and measurement qualification; no inference",
        "source_manifest_sha256": digest(MANIFEST),
        "immutable_hf_revision": "5d6bc611a16e39b061c670f60611a05a3b187afe",
        "original_objects_verified": len(checked),
        "original_bytes_verified": sum(x["bytes"] for x in checked),
        "originals": checked,
        "sample_aliases": aliases,
        "unique_animal_ids": expected[:-1],
        "excluded_column": "Control: inconsistent individual/pool description; no independent comparator",
        "s1_isoforms": len(isoforms),
        "s2_isoform_sheets": len(peptide_sheets),
        "s2_caption_reported_isoforms": 92,
        "s1_s2_isoform_sets_equal": True,
        "metrics": metrics,
        "formula_policy": "Read source cached values; never evaluate workbook formulas or source scripts",
        "measurement_limits": [
            "Normalised spectral counts are closed assay proxies, not mass fraction or absolute concentration",
            "Family and isoform tables are alternative summaries of the same measurements, not extra animals",
            "Technical duplicate LC-MS runs have no separate run axis in S1; biological variance cannot be separated from assay error",
            "SVMP Total row 97 duplicates three subclasses; never include both in a closure",
            "Zero means no assigned spectral signal under this workflow, not proven biological absence",
        ],
        "scientific_fit_executed": False,
    }


def self_check():
    assert sample_key("BBATX_5") == "BATX_5"
    assert isoform_key("BATXCTL09") == "BATXCTL9"
    for operation in (
        lambda: sample_key("BBATX_8"),
        lambda: numeric(("n", "NaN", None)),
        lambda: numeric(("n", "-1", None)),
        lambda: within(Decimal(1), Decimal(2)),
    ):
        try:
            operation()
        except ValueError:
            pass
        else:
            raise AssertionError("malformed source accepted")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    self_check()
    result = qualify(args.sources)
    result["replay_sha256"] = digest(Path(__file__))
    result["shared_reader_sha256"] = digest(ROOT / "scripts/lysosomal_workbook_design.py")
    result["shared_structure_sha256"] = digest(ROOT / "scripts/lysosomal_workbook_structure.py")
    result["python_version"] = sys.version
    result["self_check"] = "passed"
    args.out.write_text(json.dumps(result, indent=2) + "\n")
