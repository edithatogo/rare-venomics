"""Qualify the pinned 2018 Bothrops supplements without biological inference.

Original workbooks stay outside the repository. Reuse the received bounded
OOXML reader, retain every Table 2 feature and measurement block in memory,
and emit source-quality metadata only. No sequence values are exported.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from collections import Counter
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PREFIX = "1-s2.0-S1874391918301398-"
SOURCES = {
    "mmc5.xlsx": (76278, "1d468e4d883ae79a3f5a2f1c325187957c917763844b04ccb4c1d7152cb54d31"),
    "mmc6.xlsx": (37208, "fc463d72e350927337fb5013fb87733e4460cff8404ba72884d41221f686e530"),
    "mmc7.xlsx": (1540760, "2f8f0946c46b881ab5c06375e508f053b0324f30378acc106cf3e0a727ee1836"),
}
HELPERS = {
    "scripts/lysosomal_workbook_design.py": "8b293d18b1a255bb9094bdcafc12cea9081d16945188878d602a3a3db53ea283",
    "scripts/lysosomal_workbook_structure.py": "60ac73dc82996aa21ed2e9db371d116760d01cd2792170deddfcab4b43df63da",
}
ANIMALS = ("ATXF24", "ATXF30", "ATXF31", "ATXO15", "ATXO16")
BLOCKS = (
    ("rna_expected_count", 3),
    ("rna_tmm_fpkm", 8),
    ("protein_normalized_total_spectra", 13),
    ("protein_exclusive_spectra", 18),
)
GROUP_STARTS = {
    5: "BPP",
    18: "CRISP",
    19: "CTL",
    74: "HYAL",
    75: "KUNITZ",
    78: "LAAO",
    80: "NGF",
    81: "NUC",
    82: "PDE",
    83: "PLA2",
    89: "SVMP_I",
    95: "SVMP_II",
    103: "SVMP_III",
    131: "SVSP",
    151: "VEGF",
    156: "WAP",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def canonical_digest(value):
    encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def load_helpers(repo):
    for relative, expected in HELPERS.items():
        if digest(repo / relative) != expected:
            raise ValueError("received workbook reader identity changed")
    sys.path.insert(0, str(repo / "scripts"))
    from lysosomal_workbook_design import iter_rows, prepare

    return iter_rows, prepare


def verify_sources(source_root):
    result = {}
    for suffix, (size, expected) in SOURCES.items():
        path = source_root / (PREFIX + suffix)
        actual = digest(path)
        if path.stat().st_size != size or actual != expected:
            raise ValueError("source size or SHA-256 differs from the qualified input")
        result[suffix] = {"size_bytes": size, "sha256": actual}
    return result


def token(values, column, kind=None):
    if column not in values:
        raise ValueError("required source cell missing")
    actual_kind, value, formula = values[column]
    if formula is not None or value is None or (kind and actual_kind != kind):
        raise ValueError("unexpected source value type or formula")
    return value


def number(values, column):
    value = Fraction(token(values, column, "n"))
    if value < 0:
        raise ValueError("negative source abundance")
    return value


def table2(source_root, iter_rows, prepare):
    """Return all source-reported values; callers own scientific admission."""
    with zipfile.ZipFile(source_root / (PREFIX + "mmc6.xlsx")) as book:
        sheets, strings = prepare(book)
        if list(sheets) != ["Plan1"]:
            raise ValueError("unexpected abundance worksheet")
        rows = dict(iter_rows(book, sheets["Plan1"], strings))
    if list(rows) != list(range(1, 157)):
        raise ValueError("abundance row axis differs")
    for _, start in BLOCKS:
        if tuple(token(rows[4], start + i, "text") for i in range(5)) != ANIMALS:
            raise ValueError("animal axis missing, reordered or duplicated")
    features = []
    current_group = None
    group_sizes = Counter()
    denominators = Counter()
    numeric_types = {}
    value_axis = []
    for row in range(5, 157):
        cells = rows[row]
        if row in GROUP_STARTS:
            token(cells, 1, "text")
            current_group = GROUP_STARTS[row]
        elif 1 in cells:
            raise ValueError("unexpected source family boundary")
        feature = token(cells, 2, "text")
        values = {key: tuple(number(cells, start + i) for i in range(5)) for key, start in BLOCKS}
        if set(cells) - set(range(1, 23)):
            raise ValueError("unexpected source column")
        features.append(
            {"source_row": row, "feature": feature, "family": current_group, "values": values}
        )
        group_sizes[current_group] += 1
        for value in values["protein_exclusive_spectra"]:
            denominators[str(value.denominator)] += 1
        value_axis.append(
            [feature, current_group, [[str(value) for value in values[key]] for key, _ in BLOCKS]]
        )
    if len({r["feature"] for r in features}) != 152:
        raise ValueError("duplicate or missing source feature")
    for key, _ in BLOCKS:
        values = [v for feature in features for v in feature["values"][key]]
        numeric_types[key] = {
            "finite_nonnegative_cells": len(values),
            "missing_cells": 0,
            "noninteger_cells": sum(v.denominator != 1 for v in values),
        }
    metadata = {
        "sheet": "Plan1",
        "feature_rows": 152,
        "animal_columns_per_block": 5,
        "measurement_blocks": numeric_types,
        "all_numeric_cells": 3040,
        "animal_axis": list(ANIMALS),
        "family_feature_counts": dict(group_sizes),
        "exclusive_value_denominators": dict(sorted(denominators.items())),
        "source_value_axis_sha256": canonical_digest(value_axis),
        "positive_exclusive_feature_count": sum(
            any(v > 0 for v in row["values"]["protein_exclusive_spectra"]) for row in features
        ),
        "fractional_value_interpretation": "Retained exactly; no averaging rule inferred.",
    }
    return features, metadata


def table1_axis(source_root, iter_rows, prepare, features):
    with zipfile.ZipFile(source_root / (PREFIX + "mmc5.xlsx")) as book:
        sheets, strings = prepare(book)
        if len(sheets) != 1:
            raise ValueError("unexpected annotation worksheet count")
        rows = dict(iter_rows(book, next(iter(sheets.values())), strings))
        identifiers = [token(rows[row], 2, "text") for row in range(4, 156)]
    return {
        "feature_rows": len(identifiers),
        "feature_order_exactly_matches_table2": identifiers == [r["feature"] for r in features],
        "sequence_values_exported": False,
    }


def table3_audit(source_root, iter_rows, prepare, features):
    sample_rows = Counter()
    probabilities = Counter()
    flags = []
    aliases = []
    expected_samples = {
        animal.removeprefix("ATX") + "_Rep_" + rep for animal in ANIMALS for rep in ("03", "04")
    }
    with zipfile.ZipFile(source_root / (PREFIX + "mmc7.xlsx")) as book:
        sheets, strings = prepare(book)
        if next(iter(sheets)) != "Index":
            raise ValueError("peptide workbook index missing")
        index = dict(iter_rows(book, sheets["Index"], strings))
        caption = token(index[1], 1, "text")
        names = list(sheets)[1:]
        index_names = [token(index[row], 1, "text") for row in range(3, 97)]
        if names != index_names or len(set(names)) != 94:
            raise ValueError("peptide sheet names and index disagree")
        header_digest = None
        for name in names:
            rows = iter_rows(book, sheets[name], strings)
            row_number, header = next(rows)
            current = canonical_digest([token(header, i, "text") for i in range(1, 10)])
            if row_number != 1 or (header_digest and current != header_digest):
                raise ValueError("inconsistent peptide header")
            header_digest = current
            if name.startswith("BATXPI"):
                aliases.append(
                    {
                        "table3_sheet": name,
                        "candidate_table2_entry": name.replace("BATXPI", "BATXSVMPI", 1),
                    }
                )
            for row_number, cells in rows:
                sample = token(cells, 1, "text")
                if sample not in expected_samples:
                    raise ValueError("unrecognised peptide sample label")
                sample_rows[sample] += 1
                kind, raw, formula = cells[3]
                if formula is not None or raw is None:
                    raise ValueError("missing peptide probability")
                if kind == "text" and re.fullmatch(r"[0-9.]+%", raw):
                    probability = Fraction(raw[:-1]) / 100
                elif kind == "n":
                    probability = Fraction(raw)
                else:
                    raise ValueError("unexpected peptide probability encoding")
                if not 0 <= probability <= 1:
                    raise ValueError("peptide probability outside unit interval")
                probabilities[str(probability)] += 1
                if probability <= Fraction(99, 100):
                    flags.append(
                        {"sheet": name, "cell": f"C{row_number}", "probability": str(probability)}
                    )
    renamed = {r["table3_sheet"]: r["candidate_table2_entry"] for r in aliases}
    reconciled = {renamed.get(name, name) for name in names}
    positive = {
        r["feature"]
        for r in features
        if any(v > 0 for v in r["values"]["protein_exclusive_spectra"])
    }
    all_features = {r["feature"] for r in features}
    return {
        "feature_sheets": len(names),
        "index_agrees_with_sheet_axis": True,
        "peptide_rows": sum(sample_rows.values()),
        "sample_label_rows": dict(sorted(sample_rows.items())),
        "distinct_technical_labels": len(sample_rows),
        "caption_mentions_pooling": "pooled" in caption,
        "caption_mentions_86_isoforms": "86 isoforms" in caption,
        "caption_mentions_representative_spectra": "representative spectrum" in caption,
        "caption_sha256": hashlib.sha256(caption.encode()).hexdigest(),
        "header_axis_sha256": header_digest,
        "exact_table2_feature_matches": len(set(names) & all_features),
        "candidate_namespace_aliases": aliases,
        "candidate_aliases_resolve_to_table2": reconciled <= all_features,
        "table2_positive_without_candidate_table3_match": sorted(positive - reconciled),
        "table3_candidate_match_without_positive_table2_value": sorted(reconciled - positive),
        "probability_histogram_exact_rational": dict(sorted(probabilities.items())),
        "literal_probability_at_or_below_99_percent": flags,
        "source_threshold_discrepancy_count": len(flags),
        "row_count_is_abundance": False,
        "interpretation": "Caption, namespace and probability checks; no independent FDR estimation.",
    }


def qualify(source_root, repo):
    identities = verify_sources(source_root)
    iter_rows, prepare = load_helpers(repo)
    features, abundance = table2(source_root, iter_rows, prepare)
    annotation = table1_axis(source_root, iter_rows, prepare, features)
    if not annotation["feature_order_exactly_matches_table2"]:
        raise ValueError("annotation and abundance feature axes differ")
    return {
        "schema_version": 1,
        "status": "source_reported_quantitative_table_recovered_with_explicit_conflicts",
        "sources": identities,
        "received_helpers": HELPERS,
        "table1": annotation,
        "table2": abundance,
        "table3": table3_audit(source_root, iter_rows, prepare, features),
        "biological_outcome_analysis_executed": False,
        "technical_aggregation_reconstructed": False,
        "raw_sequences_or_measurement_matrix_exported": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    args = parser.parse_args()
    result = qualify(args.source_root.resolve(), args.repo_root.resolve())
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
